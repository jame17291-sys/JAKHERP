"""Build separated actual-source inputs for a private, offline ERP rehearsal.

Never a customer/production build. Existing licences are retained. No plaintext
candidate backend or test key enters public/. Private keys are for this local
rehearsal only; a hardware build requires an independent attested key service.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from . import distribution, erp_vault, native_patch


STUB = b'# JAKH internal security evaluation: executable source is in the signed encrypted bundle.\n'


def private_file(path, value):
    with path.open('xb') as stream:
        path.chmod(0o600);stream.write(value)


def public_import_overlap(raw, original):
    """Allow only empty/import boilerplate identical at its upstream path.

    An empty __init__ or `from . import models` also exists upstream. It is
    not private business logic. Never exempt executable bodies or whole dirs.
    """
    if not original.is_file() or original.is_symlink() or original.read_bytes() != raw:
        return False
    try:
        return all(isinstance(node,(ast.Import,ast.ImportFrom)) for node in ast.parse(raw).body)
    except (SyntaxError, ValueError):
        return False


def build(repository, native_package, destination):
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('new_internal_build_directory_required')
    report,contents=distribution.inspect(repository)
    destination.mkdir(mode=0o700)
    public=destination/'public';public.mkdir()
    private=destination/'private';private.mkdir(mode=0o700)
    authority=destination/'authority';authority.mkdir(mode=0o700)
    runtime=public/'runtime';runtime.mkdir()
    patch_receipt=native_patch.prepare(native_package,runtime/'odoo')
    helpers=runtime/'jakh_runtime_protection';helpers.mkdir()
    here=Path(__file__).parent
    for source,target in [('runtime_hooks.py','__init__.py'),('execution_policy.py','execution_policy.py'),
        ('secure_files.py','secure_files.py'),('erp_vault.py','erp_vault.py'),('distribution.py','distribution.py')]:
        shutil.copyfile(here/source,helpers/target)
    addons=public/'addons';addons.mkdir()
    encrypted_paths=set()
    for row in report['files']:
        relative=Path(row['path'])
        if relative.parts[0]=='addons':
            target=public/relative
        else:
            target=public/'licences'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        encrypted = row['lane'] in ('backend_candidate','acceptance_only') and relative.suffix=='.py'
        if encrypted: encrypted_paths.add(row['path'])
        target.write_bytes(STUB if encrypted else contents[row['path']])
    signer=Ed25519PrivateKey.generate()
    bundle,key=erp_vault.seal(report,contents,signer,'internal-offline-erp')
    private_file(private/'bundle-key.bin',key)
    private_file(private/'release-signer.bin',signer.private_bytes(serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw,serialization.NoEncryption()))
    private_file(authority/'release-public-key.bin',signer.public_key().public_bytes(
        serialization.Encoding.Raw,serialization.PublicFormat.Raw))
    (authority/'expected-manifest.json').write_text(json.dumps(bundle['manifest'],indent=2)+'\n')
    (public/'erp.bundle.json').write_text(json.dumps(bundle,separators=(',',':'))+'\n')
    # Audit the whole public build tree by complete content hash, not merely
    # the expected private paths. No input file is silently dropped.
    protected_hashes={row['sha256'] for row in report['files'] if row['path'] in encrypted_paths}
    overlaps=[]
    for path in public.rglob('*'):
        if path.is_symlink():
            raise ValueError('public_build_symlink_refused')
        if path.is_file():
            raw=path.read_bytes()
            match=hashlib.sha256(raw).hexdigest() in protected_hashes
            if match and path.is_relative_to(runtime/'odoo'):
                relative=path.relative_to(runtime/'odoo')
                if public_import_overlap(raw,Path(native_package)/relative):
                    overlaps.append({'path':str(relative),'sha256':hashlib.sha256(raw).hexdigest()})
                    match=False
            if match or key in raw:
                raise ValueError('plaintext_or_key_reached_public_build')
    receipt={'schema':1,'purpose':'internal-real-erp-security-evaluation',
        'customer_distribution_approved':False,'source_commit':report['source_commit'],
        'source_boundary':report['lanes'],'module_count':len(report['modules']),
        'encrypted_python_files':len(encrypted_paths),'encrypted_import_entries':bundle['manifest']['module_count'],
        'native_patch':patch_receipt,'public_tree_private_source_hashes_absent':True,
        'raw_encryption_key_in_public_tree':False,'hardware_key_release_used':False,
        'full_erp_started':False,'copyright_or_licences_changed':False}
    receipt['reviewed_identical_upstream_import_only_files']=overlaps
    (destination/'distribution.json').write_text(json.dumps(report,indent=2)+'\n')
    (destination/'build-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    # Explicit deny-by-default context for any later internal container build.
    (destination/'.dockerignore').write_text('*\n!public/\n!public/**\n')
    return receipt
