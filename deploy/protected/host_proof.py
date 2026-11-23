"""Authenticate a component-result statement without exporting its AES key.

Not attestation or proof against code execution inside the trusted process. The
caller must independently verify Google policy/measurement and author KMS audit.
The nonce, bundle, calculation, release and exact VM are all bound to prevent
copying a prior run's statement into a customer-controlled success log.
"""
import hashlib
import hmac
import json
import re

PREFIX=b'jakh-internal-host-result-v1\0'


def fields(*,instance_id,run_nonce,bundle_sha256,source_commit,result_sha256,encrypted_python_files):
    if (not isinstance(instance_id,str) or not re.fullmatch(r'[1-9][0-9]{0,24}',instance_id)
        or any(not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{64}',value)
            for value in (run_nonce,bundle_sha256,result_sha256))
        or not isinstance(source_commit,str) or not re.fullmatch(r'[0-9a-f]{40}',source_commit)
        or type(encrypted_python_files) is not int or not 1<=encrypted_python_files<=10000):
        raise ValueError('invalid_result_proof_scope')
    return dict(instance_id=instance_id,run_nonce=run_nonce,bundle_sha256=bundle_sha256,
        source_commit=source_commit,result_sha256=result_sha256,encrypted_python_files=encrypted_python_files)


def make(key,scope):
    if not isinstance(key,bytes) or len(key)!=32:raise ValueError('private_bundle_key_required')
    checked=fields(**scope)
    payload=json.dumps(checked,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hmac.new(key,PREFIX+payload,hashlib.sha256).hexdigest()


def verify(key,scope,tag):
    if not isinstance(tag,str) or not re.fullmatch(r'[0-9a-f]{64}',tag):return False
    try:return hmac.compare_digest(make(key,scope),tag)
    except (ValueError,TypeError):return False
