"""Package reviewed public inputs only for a future INTERNAL hardware rehearsal.

This is not a serving image, cloud launcher or customer distribution approval.
Raw bundle/signing keys and the author's adapted source offer stay outside it.
"""
import base64
import hashlib
import json
from pathlib import Path
import tarfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .erp_vault import canonical
from .execution_policy import Policy
from .prepare_serving import validate_serving_backend


def prepare(build, destination):
    build=Path(build).resolve(strict=True);destination=Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('new_operator_payload_required')
    receipt=json.loads((build/'build-receipt.json').read_bytes())
    if receipt.get('customer_distribution_approved') is not False:
        raise ValueError('internal_evaluation_only')
    count=validate_serving_backend(build,receipt)
    manifest=json.loads((build/'authority/expected-manifest.json').read_bytes())
    bundle=json.loads((build/'public/erp.bundle.json').read_bytes())
    signer=Ed25519PublicKey.from_public_bytes((build/'authority/release-public-key.bin').read_bytes())
    signed={k:bundle[k] for k in ('manifest','nonce','ciphertext')}
    signer.verify(base64.b64decode(bundle['signature'],validate=True),canonical(signed))
    if manifest!=bundle['manifest'] or manifest['module_count']!=count:
        raise ValueError('operator_payload_manifest_mismatch')
    Policy.verified(json.loads((build/'authority/runtime-policy.json').read_bytes()),signer,manifest['source_commit'])
    paths={}
    public=build/'public'
    if public.is_symlink(): raise ValueError('operator_payload_symlink_refused')
    for path in public.rglob('*'):
        if path.is_symlink(): raise ValueError('operator_payload_symlink_refused')
        if path.is_file(): paths[path.relative_to(build).as_posix()]=path
        elif not path.is_dir(): raise ValueError('operator_payload_special_file_refused')
    for name in ('expected-manifest.json','release-public-key.bin','runtime-policy.json'):
        path=build/'authority'/name
        if path.is_symlink() or not path.is_file(): raise ValueError('operator_authority_file_refused')
        paths[name]=path
    paths['build-receipt.json']=build/'build-receipt.json'
    keys=[(build/'private'/name).read_bytes() for name in ('bundle-key.bin','release-signer.bin')]
    needles=[form for key in keys for form in (key,key.hex().encode(),base64.b64encode(key))]
    expected={}
    with tarfile.open(destination,'x:gz',format=tarfile.PAX_FORMAT) as archive:
        destination.chmod(0o600)
        for name,path in sorted(paths.items()):
            raw=path.read_bytes()
            if any(needle in raw for needle in needles):
                raise ValueError('operator_payload_private_key_refused')
            expected[name]=hashlib.sha256(raw).hexdigest()
            archive.add(path,arcname=name,recursive=False)
    # Read back the exact compressed transfer artifact, not only its inputs.
    actual={}
    with tarfile.open(destination,'r:gz') as archive:
        for member in archive:
            if not member.isfile() or member.name not in expected or member.name in actual:
                raise ValueError('operator_archive_inventory_mismatch')
            raw=archive.extractfile(member).read()
            if any(needle in raw for needle in needles): raise ValueError('operator_archive_private_key_refused')
            actual[member.name]=hashlib.sha256(raw).hexdigest()
    if actual!=expected: raise ValueError('operator_archive_content_mismatch')
    result={'schema':1,'scope':'prepared-public-inputs-for-internal-hardware-test',
            'source_commit':manifest['source_commit'],'encrypted_python_files':count,
            'archive_sha256':hashlib.file_digest(destination.open('rb'),'sha256').hexdigest(),
            'archive_bytes':destination.stat().st_size,'archive_files_verified':len(actual),
            'private_raw_hex_base64_key_forms_absent':True,'author_adapted_source_offer_included':False,
            'cloud_uploaded':False,'serving_image_built':False,'latest_hardware_extraction_tested':False,
            'customer_distribution_approved':False}
    destination.with_suffix(destination.suffix+'.json').write_text(json.dumps(result,indent=2)+'\n')
    return result
