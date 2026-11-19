"""OFFLINE INTERNAL TEST ONLY: unlock this machine's private synthetic build.

Local key files intentionally make this unsuitable for customer deployment.
No HTTP, scheduler, populated customer target or arbitrary CLI flags are accepted.
Hardware-attested startup is a separate, unaccepted deployment requirement.
"""
import argparse
import configparser
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from . import erp_vault


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--initialize', action='store_true')
    parser.add_argument('--policy', type=Path)
    args = parser.parse_args()
    build = args.build.resolve(strict=True)
    root = args.staging.resolve(strict=True)
    work = Path(__file__).resolve().parents[2]/'work'
    if any(not path.is_relative_to(work.resolve()) for path in (build, root)):
        raise ValueError('internal_workspace_only')
    marker = json.loads((root/'staging.json').read_text())
    if marker.get('marker') != 'jakh-isolated-native-staging-v1' or marker.get('root') != str(root):
        raise ValueError('isolated_synthetic_marker_required')
    receipt = json.loads((build/'build-receipt.json').read_text())
    if receipt.get('customer_distribution_approved') is not False:
        raise ValueError('internal_evaluation_only')
    customer = marker['customers']['a']
    config = configparser.ConfigParser(interpolation=None)
    config.read(customer['config'])
    expected = [build/'public/runtime/odoo/addons', build/'public/addons']
    if config['options']['addons_path'].split(',') != list(map(str,expected)):
        raise ValueError('only_separated_test_addons_allowed')
    if args.initialize and customer['initialized']:
        raise ValueError('fresh_synthetic_initialization_only')
    if os.environ.get('JAKH_PROTECTED_REQUIRED') == '1':
        raise ValueError('offline_trusted_builder_only')
    sys.path.insert(0,str(build/'public/runtime'))
    bundle = json.loads((build/'public/erp.bundle.json').read_text())
    manifest = json.loads((build/'authority/expected-manifest.json').read_text())
    key = (build/'private/bundle-key.bin').read_bytes()
    signer = Ed25519PublicKey.from_public_bytes((build/'authority/release-public-key.bin').read_bytes())
    vault = erp_vault.unlock(bundle,key,signer,manifest,build/'public/addons')
    sys.meta_path.insert(0,vault)
    # The shell test configures its signed policy before exercising hostile DB
    # changes. This trusted initialization process cannot serve any requests.
    import jakh_runtime_protection
    jakh_runtime_protection._vault = vault
    if args.policy:
        policy=args.policy.resolve(strict=True)
        if not policy.is_relative_to(build/'authority'):
            raise ValueError('separate_build_authority_policy_required')
        jakh_runtime_protection.configure(json.loads(policy.read_text()),signer,
                                         manifest['source_commit'],vault)
        os.environ['JAKH_PROTECTED_REQUIRED']='1'
    import odoo.cli
    command = ['odoo'] if args.initialize else ['odoo','shell','--shell-interface=python']
    command += ['-c',customer['config'],'-d',customer['database'],'--no-http',
                '--max-cron-threads=0','--without-demo']
    if args.initialize:
        modules=json.loads((build/'distribution.json').read_text())['modules']
        command += ['--stop-after-init','-i',','.join(sorted(modules))]
    sys.argv = command
    odoo.cli.main()


if __name__ == '__main__':
    main()
