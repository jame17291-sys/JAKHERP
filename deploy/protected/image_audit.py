"""Inspect every layer of a Docker-save archive, including deleted lower files.

This conservative path detector is a preflight, not proof of source secrecy.
Never extracts members and never prints file contents or configuration values.
Unknown/OCI archive layouts are refused, rather than treated as clean.
"""
import argparse
import json
from pathlib import PurePosixPath
import tarfile

from .bundle import Refused

MAX_MEMBERS = 200000
MAX_LAYER_BYTES = 8 * 1024 ** 3


def safe_path(name):
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or '\x00' in name:
        raise Refused('invalid_image_member_path')
    return path.as_posix()


def audit_docker_save(path):
    findings, total = [], 0
    try:
        with tarfile.open(path, 'r:*') as outer:
            members = {}
            for member in outer:
                if len(members) >= MAX_MEMBERS:
                    raise Refused('oversized_image_archive')
                name = safe_path(member.name)
                if name in members:
                    raise Refused('duplicate_image_member')
                members[name] = member
            def metadata(name):
                member = members.get(safe_path(name))
                if member is None or not member.isfile() or member.size > 1024 * 1024:
                    raise Refused('invalid_docker_metadata')
                return json.load(outer.extractfile(member))
            manifest = metadata('manifest.json')
            if not isinstance(manifest, list) or len(manifest) != 1:
                raise Refused('one_docker_image_required')
            entry = manifest[0]
            layers = entry['Layers']
            if not isinstance(layers, list) or not layers or len(layers) > 500 or len(layers) != len(set(layers)):
                raise Refused('invalid_layer_inventory')
            config = metadata(entry['Config'])
            for item in config.get('config', {}).get('Env', []):
                name, sep, value = item.partition('=')
                if not sep:
                    raise Refused('invalid_image_environment')
                if value and any(word in name.upper() for word in ('PASSWORD', 'SECRET', 'TOKEN', 'PRIVATE_KEY', 'UNLOCK_KEY')):
                    findings.append({'layer': None, 'path': 'image-config', 'reason': 'secret_named_environment_value'})
            for number, layer in enumerate(layers):
                member = members.get(safe_path(layer))
                if member is None or not member.isfile() or member.size > MAX_LAYER_BYTES:
                    raise Refused('invalid_layer')
                with tarfile.open(fileobj=outer.extractfile(member), mode='r|*') as inner:
                    expanded = 0
                    for item in inner:
                        total += 1
                        expanded += item.size
                        if total > MAX_MEMBERS or expanded > MAX_LAYER_BYTES:
                            raise Refused('oversized_layer_inventory')
                        name = safe_path(item.name)
                        parts = PurePosixPath(name).parts
                        sensitive_addon = any(p.startswith('jakh_') and p != 'jakh_erp' for p in parts)
                        if (item.isfile() or item.issym() or item.islnk()) and (sensitive_addon
                                or name.startswith('opt/jakh/scripts/')
                                or name.startswith('opt/jakh-overlay-stage/')):
                            findings.append({'layer': number, 'path': name, 'reason': 'known_jakh_source_or_staging_path'})
    except Refused:
        raise
    except (tarfile.TarError, KeyError, TypeError, ValueError, AttributeError):
        raise Refused('unsupported_or_malformed_docker_save') from None
    return {'format': 'docker-save', 'layers_checked': len(layers), 'members_checked': total,
            'findings': findings, 'known_leak_preflight_passed': not findings,
            'distribution_or_confidential_hardware_accepted': False,
            'limit': 'Known paths/config names only; relocated, embedded, compiled or content-level leaks require further review.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('docker_save_archive')
    args = parser.parse_args()
    try:
        result = audit_docker_save(args.docker_save_archive)
    except Refused as error:
        print(json.dumps({'known_leak_preflight_passed': False, 'reason': str(error)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result['known_leak_preflight_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
