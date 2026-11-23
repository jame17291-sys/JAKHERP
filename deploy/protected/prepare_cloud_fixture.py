"""Prepare only fixed public dummy input outside the container build context.

Standalone so the owner can paste this into Cloud Shell without the ERP repo.
No cloud calls, credentials, arbitrary source paths or paid resources.
"""
import hashlib
from pathlib import Path


def prepare(root):
    root = Path(root)
    author = root / 'author'
    image = root / 'image'
    author.mkdir(mode=0o700, parents=True, exist_ok=True)
    image.mkdir(mode=0o700, parents=True, exist_ok=True)
    payload = b'"""Public synthetic fixture; not JAKH ERP code."""\nVALUE = 47\n'
    expected = '72a667a22184badb444a779d0919c14f5ab93c12e5ae7b4eb0c9604f6ad5e334'
    if hashlib.sha256(payload).hexdigest() != expected:
        raise SystemExit('STOP: dummy program fingerprint mismatch.')
    files = {'fixture.py': payload, 'aad.txt': b'jakh-public-fixture-v1:973623904233'}
    for name, content in files.items():
        target = author / name
        if target.is_symlink():
            raise SystemExit('STOP: unexpected symbolic link.')
        if target.exists():
            if target.read_bytes() != content:
                raise SystemExit('STOP: existing test input differs; nothing overwritten.')
        else:
            with target.open('xb') as stream:
                stream.write(content)
            target.chmod(0o600)
    print('Public dummy program prepared and fingerprint verified.')
    print('Plaintext is in the author folder, outside the image folder.')
    print('No key version, encryption operation or server was started.')


if __name__ == '__main__':
    prepare(Path.home() / 'jakh-protection-fixture-261119')
