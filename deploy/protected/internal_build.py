"""Build separated actual-source inputs for a private, offline ERP rehearsal.

Never a customer/production build. Existing licences are retained. No plaintext
candidate backend or test key enters public/. Private keys are for this local
rehearsal only; a hardware build requires an independent attested key service.
"""
import ast
import hashlib
import json
import os
import re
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


def build(repository, native_package, destination, *, commit='HEAD', bundle_target='internal-offline-erp',
          encrypt_adapted=False):
    native_package, destination = Path(native_package), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('new_internal_build_directory_required')
    if native_package.name not in ('odoo', 'jakh_erp'):
        raise ValueError('unknown_native_package_name')
    report,contents=distribution.inspect(repository, commit)
    destination.mkdir(mode=0o700)
    public=destination/'public';public.mkdir()
    private=destination/'private';private.mkdir(mode=0o700)
    authority=destination/'authority';authority.mkdir(mode=0o700)
    runtime=public/'runtime';runtime.mkdir()
    framework = runtime / native_package.name
    patch_receipt = native_patch.prepare(native_package, framework)
    if native_package.name == 'jakh_erp':
        shutil.copytree(native_package.parent / 'odoo', runtime / 'odoo')
    # Lean native packages retain inert original module identities and a small
    # set of source-hashed images needed by base XML during fresh initialization.
    # Validate their provenance and non-executable shape before copying. This
    # directory is never added to the serving addon path.
    bootstrap = native_package.parent.parent / 'bootstrap_addons'
    bootstrap_receipt = None
    initialization_modules = list(report['modules'])
    if bootstrap.exists() or bootstrap.is_symlink():
        import importlib.util
        spec = importlib.util.spec_from_file_location('jakh_build_bootstrap',
            Path(repository) / 'scripts/runtime_bootstrap.py')
        validator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validator)
        validator.validate_bootstrap_metadata(bootstrap.parent, required=True)
        native_manifest = json.loads((bootstrap.parent/'runtime-manifest.json').read_text())
        initialization_modules = native_manifest['includedModules']
        if (not isinstance(initialization_modules, list)
                or len(initialization_modules) != len(set(initialization_modules))
                or not set(report['modules']).issubset(initialization_modules)
                or any(not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_]*', name)
                       for name in initialization_modules)):
            raise ValueError('invalid_selected_initialization_modules')
        shutil.copytree(bootstrap, public/'bootstrap_addons')
        bootstrap_receipt = {
            str(p.relative_to(public/'bootstrap_addons')): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (public/'bootstrap_addons').rglob('*') if p.is_file()}
    helpers=runtime/'jakh_runtime_protection';helpers.mkdir()
    here=Path(__file__).parent
    for source,target in [('runtime_hooks.py','__init__.py'),('execution_policy.py','execution_policy.py'),
        ('secure_files.py','secure_files.py'),('erp_vault.py','erp_vault.py'),('distribution.py','distribution.py'),
        ('upgrade_plan.py','upgrade_plan.py')]:
        shutil.copyfile(here/source,helpers/target)
    addons=public/'addons';addons.mkdir()
    if type(encrypt_adapted) is not bool:
        raise ValueError('explicit_internal_adapted_scope_required')
    protected_lanes = ('backend_candidate', 'acceptance_only', 'upstream_adapted') if encrypt_adapted else ('backend_candidate', 'acceptance_only')
    encrypted_paths=set()
    for row in report['files']:
        relative=Path(row['path'])
        if relative.parts[0]=='addons':
            target=public/relative
        else:
            target=public/'licences'/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        encrypted = row['lane'] in protected_lanes and relative.suffix=='.py'
        if encrypted: encrypted_paths.add(row['path'])
        target.write_bytes(STUB if encrypted else contents[row['path']])
        if encrypted and row['lane'] == 'upstream_adapted':
            # Preserve the complete licensed source outside the operator's
            # internal test input. This is not clearance to withhold it from
            # recipients entitled to source or modification/relinking rights.
            offer = authority/'adapted-source'/relative
            offer.parent.mkdir(parents=True, exist_ok=True)
            offer.write_bytes(contents[row['path']])
    signer=Ed25519PrivateKey.generate()
    bundle,key=erp_vault.seal(report,contents,signer,bundle_target,include_adapted=encrypt_adapted)
    signing_key = signer.private_bytes(serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw, serialization.NoEncryption())
    private_file(private/'bundle-key.bin',key)
    private_file(private/'release-signer.bin',signing_key)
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
            if (match and bootstrap_receipt is not None
                    and path.is_relative_to(public/'bootstrap_addons')
                    and path.name == '__init__.py' and raw == b''):
                # Validator requires these discovery sentinels to be empty.
                # An empty file contains no executable source to disclose.
                match = False
            if match and path.is_relative_to(framework):
                relative=path.relative_to(framework)
                if public_import_overlap(raw,native_package/relative):
                    overlaps.append({'path':str(relative),'sha256':hashlib.sha256(raw).hexdigest()})
                    match=False
            if match or key in raw or signing_key in raw:
                raise ValueError('plaintext_or_key_reached_public_build')
    receipt={'schema':1,'purpose':'internal-real-erp-security-evaluation',
        'customer_distribution_approved':False,'source_commit':report['source_commit'],
        'source_boundary':report['lanes'],'module_count':len(report['modules']),
        'bundle_target':bundle_target,'framework_package':native_package.name,
        'encrypted_python_files':len(encrypted_paths),'encrypted_import_entries':bundle['manifest']['module_count'],
        'native_patch':patch_receipt,'public_tree_private_source_hashes_absent':True,
        'raw_encryption_key_in_public_tree':False,'raw_signing_key_in_public_tree':False,
        'hardware_key_release_used':False,
        'full_erp_started':False,'copyright_or_licences_changed':False}
    receipt['initialization_only_metadata'] = bootstrap_receipt
    receipt['initialization_modules'] = sorted(initialization_modules)
    receipt['adapted_backend_encrypted_for_internal_evaluation_only'] = encrypt_adapted
    receipt['adapted_source_offer_retained_by_author'] = encrypt_adapted
    receipt['reviewed_identical_upstream_import_only_files']=overlaps
    (destination/'distribution.json').write_text(json.dumps(report,indent=2)+'\n')
    (destination/'build-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    # Explicit deny-by-default context for any later internal container build.
    (destination/'.dockerignore').write_text('*\n!public/\n!public/**\n')
    return receipt
