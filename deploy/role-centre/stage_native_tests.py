"""Stage only the two role-centre test modules for a private native test runner."""
import argparse
import hashlib
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
MANIFEST = '5bd168e42d4b2d3543b4cbffaef2df2ce1a73ac6c460fffa342914f71e08ccf3'
# The input digests bind the exact historical tests. The outputs are test fixtures only.
TESTS = {
    'addons/jakh_branding/tests/test_branding.py': (
        '3ddcc10c289a13520e7d58ad915b4de96bb66549d4bbfbbadb71d2595c84e561',
        '0f0cdbe963a8c447d53f9946cbab06e62a1ea0b82d46ad49acc5c4bb50f3045a'),
    'addons/jakh_operations/tests/test_pdf_renderer.py': (
        '7f662d8df510b7d8edc9854e7f3a6fba9eba884f4ed2330deae79d1b6925e3d3',
        '1388b7770c08d9e12610b07f20799df78a3a5ffd0fa49011b89e9a988aedc2df'),
}


def checked(root, name, digest):
    path = root / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError('Expected a regular unlinked input ' + name)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected content ' + name)
    return data


def stage(runtime, output):
    runtime = runtime.resolve(strict=True)
    if output.is_symlink() or output.resolve().is_relative_to(runtime):
        raise ValueError('Choose a new test directory outside the runtime')
    output = output.resolve()
    checked(runtime, 'runtime-manifest.json', MANIFEST)
    inputs = {name: checked(runtime, name, before) for name, (before, _) in TESTS.items()}
    output.mkdir(mode=0o700)
    for name, data in inputs.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
    subprocess.run(['git', 'apply', '--whitespace=error', str(HERE / 'native-tests.patch')],
                   cwd=output, check=True)
    if {p.relative_to(output).as_posix() for p in output.rglob('*') if not p.is_dir()} != TESTS.keys():
        raise ValueError('Unexpected test files')
    for name, (_, after) in TESTS.items():
        compile(checked(output, name, after), name, 'exec')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True, help='Verified, unmodified runtime')
    parser.add_argument('--output', type=Path, required=True, help='New directory outside the runtime and Git checkout')
    args = parser.parse_args()
    stage(args.runtime, args.output)
    print('Two test modules prepared. The original runtime is unchanged.')
