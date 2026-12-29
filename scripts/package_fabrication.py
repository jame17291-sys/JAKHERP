"""Make the server package of the ERP with the optional fabrication module. Local files only: nothing is sent or installed.

    python3 -B scripts/package_fabrication.py VERIFIED_SOURCE_DIR OUTPUT_DIR

The package is the complete build context of deploy/Dockerfile for customers who chose fabrication:
- the maintained addons with the fabrication addon beside them, registered as in the tested local builds;
- the module inventory of the standard edition plus native manufacturing and the addon;
- the scripts that the image build and the container start need, and nothing else;
- PACKAGE.json (versions, inventory, engine archive to use), SHA256SUMS and INSTALL.md.
The standard edition is not changed by it. A customer without fabrication keeps the standard image.
The same source always gives the same bytes, so two people can compare one number.
"""
import argparse
import ast
import gzip
import io
import json
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_lean_runtime import dependency_closure, discover_addons, validate_module_exclusions  # noqa: E402
from manufacturing_pilot import pilot_profile  # noqa: E402
from stage_fabrication import stage  # noqa: E402

ADDON = 'jakh_manufacturing'
PILOT = Path('scripts/pilot_addons') / ADDON
# Started by the image build, the container or the owner. What these import comes along.
ENTRIES = ('install_rtlcss', 'prepare_source', 'build_clean_runtime', 'runtime_config', 'runtime_bootstrap', 'bootstrap_owner', 'customer_product')
DEPLOY = ('Dockerfile', 'Dockerfile.dockerignore', 'compose.yaml', 'container_entrypoint.py', 'db-entrypoint.sh', 'init-customer.sh',
          'init-customer.sql', 'requirements-jakh.lock.txt', 'rtlcss', 'pdf')
SKIP = shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo', '.DS_Store', '*.log')


def script_closure(entries, folder=ROOT / 'scripts'):
    """These scripts and every script of ours that they import."""
    found, waiting = set(), list(entries)
    while waiting:
        name = waiting.pop()
        if name in found:
            continue
        found.add(name)
        for node in ast.walk(ast.parse((folder / (name + '.py')).read_text())):
            names = [node.module] if isinstance(node, ast.ImportFrom) else [item.name for item in node.names] if isinstance(node, ast.Import) else []
            waiting.extend(item for item in names if item and (folder / (item + '.py')).is_file())
    return sorted(found)


def published_only(folder):
    """Refuse a file that Git would ignore: databases, private settings and local output never enter a package."""
    paths = [path.relative_to(ROOT).as_posix() for path in sorted(folder.rglob('*')) if path.is_file() and '__pycache__' not in path.parts
             and path.name != '.DS_Store']
    found = subprocess.run(['git', '-C', str(ROOT), 'check-ignore', '--stdin'], input='\n'.join(paths), capture_output=True, text=True)
    if found.returncode not in (0, 1) or found.stdout.strip():
        raise ValueError('Unexpected private or generated files: ' + (found.stdout or found.stderr)[:400])


def fabrication_profile(source, addons):
    """The standard inventory, native manufacturing and the addon, with every dependency checked."""
    standard = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())
    modules = discover_addons([source / 'odoo/addons', addons])
    without = {name: value for name, value in modules.items() if name != ADDON}
    profile = pilot_profile(standard, without)
    profile['installedModules'] = sorted({*profile['installedModules'], ADDON})
    profile['basis'] = 'Standard edition with the optional fabrication workshop. For customers who chose it.'
    if dependency_closure(profile['installedModules'], modules) != set(profile['installedModules']):
        raise ValueError('The fabrication inventory is not complete')
    validate_module_exclusions(profile, set(profile['installedModules']))
    return standard, profile


def assemble(source, target):
    """Write the package folder. Returns its description."""
    source = Path(source).resolve(strict=True)
    lock = json.loads((ROOT / 'vendor.lock.json').read_text())['odoo']
    if source.name != lock['archiveRoot']:
        raise ValueError('Use the extracted source named in vendor.lock.json')
    for folder in (ROOT / 'addons', ROOT / PILOT, ROOT / 'deploy'):
        published_only(folder)
    target.mkdir()
    shutil.copytree(ROOT / 'addons', target / 'addons', ignore=SKIP)
    stage(target / 'addons')
    shutil.copytree(ROOT / PILOT, target / 'addons' / ADDON, ignore=SKIP)
    standard, profile = fabrication_profile(source, target / 'addons')
    (target / 'deploy').mkdir()
    for name in DEPLOY:
        origin = ROOT / 'deploy' / name
        (shutil.copytree if origin.is_dir() else shutil.copyfile)(origin, target / 'deploy' / name, **({'ignore': SKIP} if origin.is_dir() else {}))
    (target / 'deploy/runtime-modules.json').write_text(json.dumps(profile, indent=2) + '\n')
    (target / 'scripts').mkdir()
    scripts = script_closure(ENTRIES)
    for name in scripts:
        shutil.copyfile(ROOT / 'scripts' / (name + '.py'), target / 'scripts' / (name + '.py'))
    for name in ('LICENSE', 'COPYRIGHT', 'vendor.lock.json'):
        shutil.copyfile(ROOT / name, target / name)
    shutil.copyfile(ROOT / 'handover/manufacturing-pilot/INSTALL.md', target / 'INSTALL.md')
    versions = {path.parent.name: ast.literal_eval(path.read_text())['version'] for path in sorted((target / 'addons').glob('*/__manifest__.py'))}
    about = {
        'schema': 1, 'package': 'jakh-erp-fabrication', 'version': versions[ADDON], 'addons': versions,
        'engine': {key: lock[key] for key in ('version', 'url', 'sha256', 'bytes')},
        'basedOnCommit': subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip(),
        'modules': profile['installedModules'], 'addedToStandard': sorted(set(profile['installedModules']) - set(standard['installedModules'])),
        'languages': profile['languages'], 'scripts': scripts,
        'status': 'Prepared locally. Not deployed, not published and not a release until the owner approves it.'}
    (target / 'PACKAGE.json').write_text(json.dumps(about, indent=2, ensure_ascii=False) + '\n')
    files = sorted(path for path in target.rglob('*') if path.is_file())
    if any(path.is_symlink() for path in target.rglob('*')):
        raise ValueError('A package contains ordinary files only')
    (target / 'SHA256SUMS').write_text(''.join(f'{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(target).as_posix()}\n' for path in files))
    return about


def archive(folder, output):
    """One tar.gz with fixed order, owners, times and permissions."""
    with output.open('xb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0, compresslevel=9) as packed, \
            tarfile.open(fileobj=packed, mode='w', format=tarfile.PAX_FORMAT) as bundle:
        for path in sorted(folder.rglob('*')):
            if not path.is_file():
                continue
            data, item = path.read_bytes(), tarfile.TarInfo(f'{folder.name}/{path.relative_to(folder).as_posix()}')
            item.size, item.mode = len(data), 0o755 if path.suffix == '.sh' else 0o644
            bundle.addfile(item, io.BytesIO(data))
    return sha256(output.read_bytes()).hexdigest()


def verify(folder):
    """Every listed file is present and unchanged, and nothing else is there."""
    listed = {}
    for line in (folder / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split('  ', 1)
        listed[name] = digest
    found = {path.relative_to(folder).as_posix(): path for path in folder.rglob('*') if not path.is_dir() and '__pycache__' not in path.parts}
    found.pop('SHA256SUMS')
    if set(found) != set(listed):
        raise ValueError('Files differ from the list: ' + ', '.join(sorted(set(found) ^ set(listed))[:10]))
    changed = [name for name, path in found.items() if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != listed[name]]
    if changed:
        raise ValueError('Changed files: ' + ', '.join(sorted(changed)[:10]))
    return len(listed)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('source', type=Path, help='Engine source extracted by prepare_source.py')
    parser.add_argument('output', type=Path, help='Existing folder outside the checkout')
    args = parser.parse_args()
    output = args.output.resolve(strict=True)
    if output.is_relative_to(ROOT):
        parser.error('Keep packages outside the checkout')
    with tempfile.TemporaryDirectory(dir=output) as directory:
        version = ast.literal_eval((ROOT / PILOT / '__manifest__.py').read_text())['version']
        folder = Path(directory) / f'jakh-erp-fabrication-{version}'
        about = assemble(args.source, folder)
        count = verify(folder)
        target = output / (folder.name + '.tar.gz')
        digest = archive(folder, target)
    Path(str(target) + '.sha256').write_text(f'{digest}  {target.name}\n')
    print(json.dumps({'package': str(target), 'sha256': digest, 'files': count, 'bytes': target.stat().st_size, 'version': about['version'],
                      'addedToStandard': about['addedToStandard']}, indent=2))


if __name__ == '__main__':
    main()
