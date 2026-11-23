"""Internal host-evaluation envelope: public RSA key wraps the local AES key.

No raw author signing/AES key goes to the simulated customer project. This is
separate from the retired symmetric public fixture and not distribution approval.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import stat

from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa

AUTHOR='jakh-protection-keys-261119'
RETIRED_RING='jakh-erp-host-eval-261120'
PURPOSE='jakh-internal-host-eval-key-v1'


def authority_for(ring):
    """Resolve the paired ring and federation pool in JAKH's test project."""
    if (not isinstance(ring,str) or ring == RETIRED_RING
        or not re.fullmatch(r'jakh-erp-host-eval-[a-z0-9-]{1,35}',ring)):
        raise ValueError('invalid_host_evaluation_ring')
    version=f'projects/{AUTHOR}/locations/global/keyRings/{ring}/cryptoKeys/source-unlock/cryptoKeyVersions/1'
    provider=f'//iam.googleapis.com/projects/862604638262/locations/global/workloadIdentityPools/{ring}/providers/attestation'
    return version,provider


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def make_envelope(aes_key,bundle_bytes,public_key,*,ring):
    if not isinstance(aes_key,bytes) or len(aes_key)!=32:
        raise ValueError('invalid_bundle_key')
    if not isinstance(public_key,rsa.RSAPublicKey) or public_key.key_size!=3072 or public_key.public_numbers().e!=65537:
        raise ValueError('approved_rsa3072_key_required')
    plain=canonical({'schema':1,'purpose':PURPOSE,'key':base64.b64encode(aes_key).decode(),
        'bundle_sha256':hashlib.sha256(bundle_bytes).hexdigest()})
    if len(plain)>318:raise ValueError('oaep_payload_limit')
    ciphertext=public_key.encrypt(plain,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
    version,provider=authority_for(ring)
    return {'schema':1,'purpose':PURPOSE,'key_version':version,'provider':provider,
        'ciphertext':base64.b64encode(ciphertext).decode()}


def recover_response(response,bundle_bytes):
    try:
        raw=base64.b64decode(response['plaintext'],validate=True)
        if len(raw)>318:raise ValueError()
        value=json.loads(raw)
        if (set(value)!={'schema','purpose','key','bundle_sha256'} or value['schema']!=1
            or value['purpose']!=PURPOSE or value['bundle_sha256']!=hashlib.sha256(bundle_bytes).hexdigest()):
            raise ValueError()
        key=base64.b64decode(value['key'],validate=True)
        if len(key)!=32:raise ValueError()
        return key
    except (ValueError,KeyError,TypeError):
        raise ValueError('key_envelope_response_refused') from None


def wrap_files(evaluation,public_response,*,ring):
    evaluation=Path(evaluation)
    response=json.loads(Path(public_response).read_text())
    version,_=authority_for(ring)
    if (response.get('name')!=version or response.get('algorithm')!='RSA_DECRYPT_OAEP_3072_SHA256'
        or response.get('protectionLevel')!='SOFTWARE'):
        raise ValueError('unexpected_author_public_key')
    public=serialization.load_pem_public_key(response['pem'].encode())
    key_file=evaluation/'author-private/bundle-key.bin'
    info=key_file.lstat()
    if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode)&0o077:
        raise ValueError('private_author_key_file_required')
    package=evaluation/'operator-package'
    envelope=make_envelope(key_file.read_bytes(),(package/'erp.bundle.json').read_bytes(),public,ring=ring)
    target=package/'wrapped-key.json'
    with target.open('xb') as stream:stream.write(canonical(envelope)+b'\n')
    return {'wrapped_key_created':True,'raw_key_uploaded':False,
        'key_version':version,'author_public_key_sha256':hashlib.sha256(response['pem'].encode()).hexdigest()}
