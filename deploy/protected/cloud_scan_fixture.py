"""Standalone fixed-fixture layer preflight; never extracts or executes files.

Known markers only, not proof against all source/secret leaks or host attacks.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

PUBLIC_LIBRARY = 'usr/lib/x86_64-linux-gnu/libgnutls.so.30.34.3'
PUBLIC_LIBRARY_SHA256 = '779b25d20249988bea2c1aa6bbeb218f5ae7ea8a9d30ce4f54ea37372965cc4b'
# Owner compared both files in network-disabled containers to the vendor-locked
# immutable public Python base. Upstream GnuTLS publishes library self-test keys.
# Exception is exact path, layer 0 and complete-file digest, not a marker bypass.


def scan(archive):
    # These are scanner signatures, not credentials. Compose labels so the
    # source-publication check does not mistake its own signatures for keys.
    needles = [b'"""Public synthetic fixture; not JAKH ERP code."""\nVALUE = 47\n']
    needles += [b'-----BEGIN ' + kind + b'PRIVATE KEY-----' for kind in (b'', b'RSA ', b'EC ')]
    overlap = max(map(len, needles)) - 1
    count = total = regular = 0
    reviewed_public_matches = []
    def stop(reason):
        raise SystemExit('STOP: ' + reason)
    def safe(name):
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name:
            stop('unexpected archive path.')
        return path
    with tarfile.open(archive, 'r:*') as outer:
        def metadata(name):
            safe(name)
            member = outer.getmember(name)
            if not member.isfile() or member.size > 1024 * 1024:
                stop('unexpected image metadata.')
            return json.load(outer.extractfile(member))
        manifest = metadata('manifest.json')
        if not isinstance(manifest, list) or len(manifest) != 1:
            stop('expected exactly one platform image.')
        entry = manifest[0]
        layers = entry['Layers']
        if not isinstance(layers, list) or not 1 <= len(layers) <= 100 or len(layers) != len(set(layers)):
            stop('unexpected layer inventory.')
        config = metadata(entry['Config'])['config']
        if config.get('User') != '65532:65532':
            stop('unexpected image user.')
        if config.get('Entrypoint') != ['/usr/local/bin/python3', '-I', '-B', '/opt/protection/launcher.py']:
            stop('unexpected image entrypoint.')
        for env in config.get('Env', []):
            name, sep, value = env.partition('=')
            if not sep or (value and any(word in name.upper() for word in ('PASSWORD', 'SECRET', 'TOKEN', 'PRIVATE_KEY'))):
                stop('unexpected credential-named image environment.')
        for number, layer in enumerate(layers):
            safe(layer)
            member = outer.getmember(layer)
            if not member.isfile() or member.size > 1024**3:
                stop('unexpected layer size or format.')
            with tarfile.open(fileobj=outer.extractfile(member), mode='r|*') as inner:
                for item in inner:
                    count += 1
                    total += item.size
                    if count > 200000 or total > 1024**3:
                        stop('image exceeds this small test inspection limit.')
                    path = safe(item.name)
                    if any(part.startswith('jakh_') for part in path.parts) or str(path).startswith(('opt/jakh/', 'opt/jakh-overlay-stage/')):
                        stop('known JAKH source path found in an image layer.')
                    if not item.isfile():
                        continue
                    regular += 1
                    stream = inner.extractfile(item)
                    tail = b''
                    digest = hashlib.sha256()
                    matches = set()
                    while True:
                        chunk = stream.read(1024 * 1024)
                        if not chunk:
                            break
                        digest.update(chunk)
                        data = tail + chunk
                        matches.update(i for i, needle in enumerate(needles) if needle in data)
                        tail = data[-overlap:]
                    if matches:
                        if (0 in matches or number != 0 or str(path) != PUBLIC_LIBRARY
                                or digest.hexdigest() != PUBLIC_LIBRARY_SHA256):
                            stop('unreviewed plaintext dummy program or private-key marker found in an image layer.')
                        reviewed_public_matches.append({'layer': number, 'path': str(path),
                            'sha256': digest.hexdigest(), 'marker_categories': len(matches)})
    result = {'layers_checked': len(layers), 'regular_files_checked': regular,
              'plaintext_fixture_and_unreviewed_known_leak_markers_absent': True,
              'reviewed_unchanged_public_base_library_matches': reviewed_public_matches,
              'hardware_or_customer_erp_accepted': False}
    print(json.dumps(result, sort_keys=True))
    return result


if __name__ == '__main__':
    scan(Path.home() / 'jakh-protection-fixture-261119' / 'author' / 'image-audit.tar')
