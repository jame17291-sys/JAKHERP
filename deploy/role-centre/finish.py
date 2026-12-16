"""Build a local candidate, flatten Docker's empty WORKDIR layer and prove the result."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'release'))
import flatten_image as flat


def run(args, input=None, timeout=1800):
    return subprocess.check_output(args, input=input, timeout=timeout)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def exists(tag):
    return bool(run(['docker', 'image', 'ls', '-q', '--no-trunc', '--filter', 'reference=' + tag]).strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', required=True, type=Path)
    parser.add_argument('--arch', required=True, choices=('amd64', 'arm64'))
    parser.add_argument('--output', required=True, type=Path, help='New private output directory on local disk')
    parser.add_argument('--run', default=secrets.token_hex(12), help='Unique 24-character lowercase hexadecimal build ID')
    args = parser.parse_args()
    require(re.fullmatch('[a-f0-9]{24}', args.run), 'Invalid local build ID')
    source = 'jakh-role-builder:' + args.run
    target = 'jakh-rehearsal:' + args.run
    require(not exists(source) and not exists(target), 'Use new local tags')
    context = args.context.resolve(strict=True)
    require((context / 'Dockerfile').read_bytes() == (HERE / 'Dockerfile').read_bytes(), 'Unexpected build recipe')
    output = args.output.absolute()
    require(not output.resolve().is_relative_to(context), 'Keep output outside the build context')
    output.mkdir(mode=0o700)
    require(shutil.disk_usage(output).free > 7 * 1024**3, 'Insufficient local space for build proof')
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        folder = Path(scratch)
        iid = folder / 'iid'
        subprocess.run(['docker', 'buildx', 'build', '--load', '--platform', 'linux/' + args.arch,
                        '--progress=plain', '--iidfile', iid, '-t', source, str(context)], check=True)
        parent = run(['docker', 'image', 'inspect', '-f', '{{.Id}}', source]).decode().strip()
        require(parent == iid.read_text().strip() and re.fullmatch('sha256:[a-f0-9]{64}', parent),
                'BuildKit ID mismatch')
        saved, layer = folder / 'build.tar', folder / 'layer.tar'
        subprocess.run(['docker', 'image', 'save', '-o', saved, parent], check=True)
        result = flat.merge(saved, layer, folder)
        original, diff_id = result['parent_config'], result['diff_id']
        require('sha256:' + hashlib.sha256(original).hexdigest() == parent, 'Wrong build configuration')
        config = flat.flat_config(original, diff_id, parent)
        require(flat.same_configuration(original, config), 'Configuration changed')
        require(json.loads(config)['architecture'] == args.arch, 'Wrong built platform')
        image = 'sha256:' + hashlib.sha256(config).hexdigest()
        require(not exists(target), 'Destination appeared during build')
        archive = output / (args.run + '.tar')
        with archive.open('xb') as stream:
            flat.write_archive(stream, config, diff_id, layer, target)
        subprocess.run(['docker', 'image', 'load', '-i', archive], check=True)
        require(run(['docker', 'image', 'inspect', '-f', '{{.Id}}', target]).decode().strip() == image,
                'Loaded image ID differs')
        proof = flat.prove(run, parent, image, diff_id)
        with archive.open('rb') as stream:
            proof['archive_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
        proof.update(archive_bytes=archive.stat().st_size, tag=target, architecture=args.arch)
        (output / 'proof.json').write_text(json.dumps(proof, indent=2) + '\n')
        print(json.dumps({k: proof[k] for k in ('image', 'architecture', 'tag', 'layers',
                                                'paths_compared', 'configuration_identical', 'files_identical')}))


if __name__ == '__main__':
    main()
