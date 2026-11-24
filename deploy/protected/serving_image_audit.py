"""Author-side audit of the exact serving image's Docker-save export.

Private key needles stay on the author's machine. Inspect every referenced
layer, including files later replaced or hidden. This is a bounded source/key
content audit, not proof against every runtime source-extraction technique.
"""
import ast
import base64
from contextlib import closing
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

from .prepare_serving import ARGV
from .host_image_settings import LABELS
from .host_image_settings import ARGV as HARDWARE_ARGV


class Refused(ValueError):
    pass


# Debian uses a literal escaped hyphen in this POSIX systemd unit filename.
# It is still scanned normally, and its reviewed content must match exactly.
PUBLIC_ESCAPED_UNITS = {
    r'usr/lib/systemd/system/system-systemd\x2dcryptsetup.slice':
        '2136146f9e0019eb33c68c84b7db3160f9a430fd9b497b58a5396e24226a2417',
}


def safe(name):
    value = PurePosixPath(name)
    if (value.is_absolute() or '..' in value.parts or '\x00' in name
            or ('\\' in name and name not in PUBLIC_ESCAPED_UNITS)):
        raise Refused('unsafe_image_archive_path')
    return value.as_posix()


class DigestReader:
    def __init__(self, stream):
        self.stream, self.digest = stream, hashlib.sha256()

    def read(self, size=-1):
        data = self.stream.read(size)
        self.digest.update(data)
        return data


def nontrivial_sources(contents):
    result = []
    for name, raw in contents.items():
        if not raw.strip():
            continue
        # An empty/import-only package initializer exposes no private body.
        if name.endswith('/__init__.py') and all(isinstance(n, (ast.Import, ast.ImportFrom))
                                                  for n in ast.parse(raw).body):
            continue
        result.append(raw)
    return result


def audit(archive, registry_manifest, *, expected_digest, expected_image_id, expected_files,
          protected_sources, private_keys, embedded_markers=(), image_profile='serving'):
    if image_profile not in ('serving','internal-headless-hardware'):
        raise Refused('unknown_image_audit_profile')
    payload_root='opt/jakh-serving' if image_profile=='serving' else 'opt/jakh-eval'
    argv=ARGV if image_profile=='serving' else HARDWARE_ARGV
    ports={'8443/tcp':{}} if image_profile=='serving' else None
    if any(not re.fullmatch(r'sha256:[0-9a-f]{64}', d) for d in (expected_digest, expected_image_id)):
        raise Refused('exact_serving_image_identity_required')
    registry_raw = Path(registry_manifest).read_bytes()
    if 'sha256:' + hashlib.sha256(registry_raw).hexdigest() != expected_digest:
        raise Refused('registry_manifest_digest_mismatch')
    registry = json.loads(registry_raw)
    if registry.get('config', {}).get('digest') != expected_image_id or 'manifests' in registry:
        raise Refused('selected_linux_amd64_registry_manifest_required')
    hashes = {hashlib.sha256(raw).digest() for raw in nontrivial_sources(protected_sources)}
    if not private_keys or any(not isinstance(key, bytes) or len(key) != 32 for key in private_keys):
        raise Refused('author_local_private_key_needles_required')
    needles = [form for key in private_keys for form in (key, base64.b64encode(key), key.hex().encode())]
    needles.extend(embedded_markers)
    overlap = max(map(len, needles)) - 1
    members = regular = 0
    found = set()
    with tarfile.open(archive, 'r:*') as outer:
        entries = outer.getmembers()
        if len(entries) > 1000 or len({safe(m.name) for m in entries}) != len(entries):
            raise Refused('unexpected_serving_archive_inventory')
        def metadata(name):
            item = outer.getmember(safe(name))
            if not item.isfile() or item.size > 2 * 1024 * 1024:
                raise Refused('invalid_serving_image_metadata')
            return outer.extractfile(item).read()
        manifest = json.loads(metadata('manifest.json'))
        if not isinstance(manifest, list) or len(manifest) != 1:
            raise Refused('single_platform_docker_export_required')
        entry = manifest[0]
        config_raw = metadata(entry['Config'])
        if 'sha256:' + hashlib.sha256(config_raw).hexdigest() != expected_image_id:
            raise Refused('exported_image_config_digest_mismatch')
        config = json.loads(config_raw)
        c = config.get('config', {})
        if ((config.get('os'), config.get('architecture')) != ('linux', 'amd64')
                or c.get('User') != '65532:65532' or c.get('Entrypoint') != argv
                or c.get('Cmd') not in (None, []) or c.get('WorkingDir') != '/'+payload_root
                or c.get('ExposedPorts') != ports or c.get('Volumes')
                or {k: v for k, v in (c.get('Labels') or {}).items() if k.startswith('tee.launch_policy.')} != LABELS):
            raise Refused('exported_serving_configuration_refused')
        for item in c.get('Env', []):
            key, sep, value = item.partition('=')
            if not sep or (value and any(w in key.upper() for w in ('PASSWORD', 'SECRET', 'TOKEN', 'PRIVATE_KEY', 'UNLOCK_KEY'))):
                raise Refused('credential_named_image_environment_refused')
        if any(n in config_raw for n in needles):
            raise Refused('private_material_in_image_config')
        layers = entry['Layers']
        diff_ids = config.get('rootfs', {}).get('diff_ids', [])
        if (not 1 <= len(layers) <= 100 or len(layers) != len(set(layers))
                or len(layers) != len(diff_ids) or len(layers) != len(registry.get('layers', []))):
            raise Refused('serving_layer_inventory_mismatch')
        for number, name in enumerate(layers):
            previous_payload = found.copy()
            item = outer.getmember(safe(name))
            if not item.isfile() or item.size > 8 * 1024**3:
                raise Refused('unsupported_serving_layer')
            with closing(outer.extractfile(item)) as raw:
                compressed = raw.read(2) == b'\x1f\x8b'
                raw.seek(0)
                reader = DigestReader(gzip.GzipFile(fileobj=raw) if compressed else raw)
                with tarfile.open(fileobj=reader, mode='r|') as layer:
                    for member in layer:
                        path = safe(member.name)
                        members += 1
                        if members > 300000 or member.size > 512 * 1024 * 1024:
                            raise Refused('serving_layer_inspection_limit')
                        if (member.isfile() or member.issym() or member.islnk()) and path.startswith(payload_root+'/'):
                            # Classic Docker COPY marks these newly populated
                            # directories opaque. Permit only empty metadata
                            # before any measured payload existed beneath it.
                            opaque = path in {
                                payload_root+'/.wh..wh..opq',
                                payload_root+'/release/.wh..wh..opq',
                                payload_root+'/jakh_eval/.wh..wh..opq',
                            }
                            prefix = str(PurePosixPath(path).parent) + '/'
                            if opaque and (not member.isfile() or member.size
                                           or any(p.startswith(prefix) for p in previous_payload)):
                                raise Refused('serving_payload_opaque_marker_refused')
                            if not member.isfile() or (path not in expected_files and not opaque):
                                raise Refused('unapproved_serving_payload_file')
                        if not member.isfile():
                            continue
                        regular += 1
                        digest, tail = hashlib.sha256(), b''
                        stream = layer.extractfile(member)
                        while True:
                            chunk = stream.read(1024 * 1024)
                            if not chunk:
                                break
                            digest.update(chunk)
                            data = tail + chunk
                            if any(needle in data for needle in needles):
                                raise Refused('private_key_or_selected_source_fragment_in_layer')
                            tail = data[-overlap:]
                        value = digest.digest()
                        if path in PUBLIC_ESCAPED_UNITS and digest.hexdigest() != PUBLIC_ESCAPED_UNITS[path]:
                            raise Refused('reviewed_public_systemd_unit_changed')
                        if value in hashes:
                            raise Refused('original_protected_source_in_layer')
                        if path in expected_files:
                            if digest.hexdigest() != expected_files[path]:
                                raise Refused('measured_serving_payload_changed')
                            found.add(path)
                # Include tar padding/end blocks in the uncompressed digest.
                while reader.read(1024 * 1024):
                    pass
                if 'sha256:' + reader.digest.hexdigest() != diff_ids[number]:
                    raise Refused('exported_serving_layer_diff_id_mismatch')
        if found != set(expected_files):
            raise Refused('missing_expected_serving_payload')
    return {'passed': True, 'image_profile':image_profile,'registry_digest': expected_digest, 'image_config_digest': expected_image_id,
            'layers_checked': len(layers), 'members_checked': members, 'regular_files_checked': regular,
            'expected_payload_files_matched': len(found), 'nontrivial_protected_source_hashes_checked': len(hashes),
            'private_key_forms_checked': len(private_keys) * 3, 'selected_source_fragments_checked': len(embedded_markers),
            'all_uncompressed_layer_digests_verified': True, 'hidden_lower_layers_checked': True,
            'hardware_or_commercial_acceptance': False}
