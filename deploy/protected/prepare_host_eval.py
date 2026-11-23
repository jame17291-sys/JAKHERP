"""Prepare a NEW encrypted actual-code bundle for internal host-owner tests.

This is a component-extraction target, not the full ERP container. It never
changes the retired public fixture. Fresh AES/signing test keys stay in the
private author directory; a customer/project-owner package gets neither key.
Cloud key wrapping, image build, attested unlock and owner attacks remain
separate steps. Do not deploy this directory as a customer runtime.
"""
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import distribution, erp_vault


def write_new(path, raw):
    with path.open('xb') as stream:
        path.chmod(0o600)
        stream.write(raw)


def prepare(repository,destination):
    repository=Path(repository).resolve(strict=True)
    destination=Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError('new_host_evaluation_directory_required')
    if not destination.parent.resolve(strict=True).is_relative_to(repository/'work'):
        raise ValueError('isolated_internal_work_directory_required')
    report,contents=distribution.inspect(repository)
    signer=Ed25519PrivateKey.generate()
    bundle,key=erp_vault.seal(report,contents,signer,'internal-cloud-host-evaluation')
    destination.mkdir(mode=0o700)
    private=destination/'author-private';private.mkdir(mode=0o700)
    package=destination/'operator-package';package.mkdir(mode=0o700)
    write_new(private/'bundle-key.bin',key)
    write_new(private/'signer.bin',signer.private_bytes(serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw,serialization.NoEncryption()))
    write_new(package/'release-public-key.bin',signer.public_key().public_bytes(
        serialization.Encoding.Raw,serialization.PublicFormat.Raw))
    write_new(package/'expected-manifest.json',erp_vault.canonical(bundle['manifest'])+b'\n')
    write_new(package/'erp.bundle.json',erp_vault.canonical(bundle)+b'\n')
    secret_keys=(key,(private/'signer.bin').read_bytes())
    private_hashes={hashlib.sha256(contents[row['path']]).hexdigest()
        for row in report['files'] if row['lane'] in ('backend_candidate','acceptance_only')
        and row['path'].endswith('.py')}
    for path in package.iterdir():
        raw=path.read_bytes()
        if any(secret in raw for secret in secret_keys) or hashlib.sha256(raw).hexdigest() in private_hashes:
            raise ValueError('operator_package_private_material_refused')
    receipt={'schema':1,'scope':'internal-actual-code-host-owner-component-test-preparation',
        'source_commit':report['source_commit'],'encrypted_python_files':bundle['manifest']['module_count'],
        'new_author_keys_created':True,'raw_private_keys_in_operator_package':False,
        'private_python_full_files_in_operator_package':False,
        'operator_package_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in package.iterdir()},
        'cloud_key_wrapped':False,'container_built':False,'cloud_vm_started':False,
        'hardware_unlock_tested':False,'host_owner_extraction_tested':False,
        'full_erp_runtime_tested':False,'customer_distribution_approved':False}
    write_new(destination/'preparation-receipt.json',json.dumps(receipt,indent=2).encode()+b'\n')
    return receipt
