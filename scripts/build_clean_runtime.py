"""Build one verified JAKH source runtime from the pinned official archive.

All thirteen JAKH addons and the required native engine are assembled together.
Unused native app code is omitted, not disabled by deleting shared models.
No database, private configuration, environment or existing runtime is touched.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from build_lean_runtime import build_runtime
from build_framework_fork import build_framework_fork, verify_runtime
from prepare_source import extract_verified

PACKAGE = Path(__file__).resolve().parents[1]


def build_clean_runtime(archive, destination, *, profile_path=None, custom_addons=None):
    profile_path = Path(profile_path or PACKAGE / 'deploy/runtime-modules.json')
    custom_addons = Path(custom_addons or PACKAGE / 'addons').resolve(strict=True)
    profile_bytes = profile_path.read_bytes()
    profile = json.loads(profile_bytes)
    if not profile.get('excludedOptionalModules'):
        raise ValueError('A clean build requires the reviewed optional-module exclusion policy')
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('Clean runtime destination must be NEW; existing files are never replaced')
    destination = destination.parent.resolve(strict=True) / destination.name
    if destination.is_relative_to(custom_addons) or custom_addons.is_relative_to(destination):
        raise ValueError('Clean runtime output must not overlap maintained addons')
    spec = json.loads((PACKAGE / 'vendor.lock.json').read_text())['odoo']
    # Keep intermediates separate; only verified, complete source is copied out.
    # Context cleanup removes our temporary extraction, never the input archive.
    with tempfile.TemporaryDirectory(prefix='jakh-clean-build-', dir=destination.parent) as temporary:
        temporary = Path(temporary)
        source = extract_verified(archive, temporary / 'source', spec)
        lean = build_runtime(source, custom_addons, profile, temporary / 'lean')
        canonical = temporary / 'canonical'
        build_framework_fork(temporary / 'lean', canonical)
        manifest, _ = verify_runtime(canonical)
        included = set(manifest['includedModules'])
        if included.intersection(profile['excludedOptionalModules']):
            raise ValueError('Excluded optional app code reached the final runtime')
        receipt = {
            'schema': 1, 'vendorVersion': spec['version'], 'vendorArchiveSha256': spec['sha256'],
            'vendorCorrections': {entry['path']: entry['sha256'] for entry in spec.get('corrections', [])},
            'profileSha256': hashlib.sha256(profile_bytes).hexdigest(),
            'includedModules': sorted(included), 'omittedModuleCount': len(manifest['omittedModules']),
            'excludedOptionalModules': profile['excludedOptionalModules'],
            'nativeTestFixtures': manifest.get('testSupport', []),
            'sourceBytes': lean['sourceBytes'], 'leanPayloadBytes': lean['runtimePayloadBytes'],
            'canonicalPackage': 'vendor/jakh_erp', 'legacyImportCompatibility': True,
            'initializationMetadata': 'Inert descriptors, required image assets and notices only; not app code.',
            'scope': 'Source assembly only. Database, filestore and production deployment are separate.'}
        content = (json.dumps(receipt, indent=2) + '\n').encode()
        receipt_name = 'clean-build-receipt.json'
        (canonical / receipt_name).write_bytes(content)
        manifest['files'].append({'path': receipt_name, 'bytes': len(content),
                                  'sha256': hashlib.sha256(content).hexdigest()})
        manifest['files'].sort(key=lambda entry: entry['path'])
        manifest['runtimePayloadBytes'] = sum(entry['bytes'] for entry in manifest['files'])
        manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
        manifest['cleanBuildReceipt'] = receipt_name
        (canonical / 'runtime-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        verify_runtime(canonical)
        # copytree refuses an existing path, including a path created mid-build.
        shutil.copytree(canonical, destination)
    verify_runtime(destination)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True, help='Pinned official archive; hash checked before extraction')
    parser.add_argument('--destination', type=Path, required=True, help='New output directory for the complete clean runtime')
    parser.add_argument('--profile', type=Path, default=PACKAGE / 'deploy/runtime-modules.json')
    args = parser.parse_args()
    receipt = build_clean_runtime(args.archive, args.destination, profile_path=args.profile)
    print(json.dumps({key: receipt[key] for key in ('vendorVersion', 'sourceBytes', 'leanPayloadBytes', 'omittedModuleCount')}, indent=2))
    print('Operational modules retained: ' + str(len(receipt['includedModules'])))
    print('Verified clean runtime: ' + str(args.destination.absolute()))


if __name__ == '__main__':
    main()
