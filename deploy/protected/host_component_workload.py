"""Actual-source Confidential Space component test, not a full ERP server.

Only measured image inputs and Google STS/KMS are consumed. There is no metadata
OAuth fallback, arbitrary program/endpoint, shell, HTTP listener or key export.
Runtime evidence must be corroborated by independent author-project KMS audit.
"""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import resource
import time
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from . import erp_vault,host_key_wrap as wrap,host_proof

STS='https://sts.googleapis.com/v1/token'
KMS_PREFIX='https://cloudkms.googleapis.com/v1/'
TOKEN=Path('/run/container_launcher/attestation_verifier_claims_token')
INPUT={'unit_count':2,'lines':[{'id':'synthetic-line-a','code':'A','description':'Synthetic works',
                             'uom':'m3','quantity':3,'unit_cost':100}]}


class Refused(Exception):
    def __init__(self,stage,status=None):
        self.stage,self.status=stage,status
        super().__init__(stage)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise Refused('redirect_refused')


def request(url,body,token=None,form=False):
    if url != STS and not re.fullmatch(re.escape(KMS_PREFIX+'projects/'+wrap.AUTHOR+
            '/locations/global/keyRings/')+r'jakh-erp-host-eval-[a-z0-9-]{1,35}'
            +r'/cryptoKeys/source-unlock/cryptoKeyVersions/1:asymmetricDecrypt',url):
        raise Refused('unapproved_endpoint')
    headers={'Content-Type':'application/x-www-form-urlencoded' if form else 'application/json'}
    if token:headers['Authorization']='Bearer '+token
    data=urllib.parse.urlencode(body).encode() if form else wrap.canonical(body)
    try:
        req=urllib.request.Request(url,data=data,headers=headers,method='POST')
        with urllib.request.build_opener(NoRedirect).open(req,timeout=15) as response:
            raw=response.read(65537)
        if len(raw)>65536:raise Refused('response_size_refused')
        result=json.loads(raw)
        if not isinstance(result,dict):raise Refused('response_format_refused')
        return result
    except urllib.error.HTTPError as error:
        raise Refused('federation_refused' if url==STS else 'key_decryption_refused',error.code) from None
    except (urllib.error.URLError,OSError,ValueError):raise Refused('network_or_response_refused') from None


def read(path,maximum):
    with Path(path).open('rb') as stream:raw=stream.read(maximum+1)
    if len(raw)>maximum:raise Refused('image_input_size_refused')
    return raw


def unlock_once(directory='/opt/jakh-eval',token_file=TOKEN):
    directory=Path(directory)
    try:
        bundle_raw=read(directory/'erp.bundle.json',erp_vault.MAX_BYTES*2)
        spec=json.loads(read(directory/'spec.json',8192))
        envelope=json.loads(read(directory/'wrapped-key.json',8192))
        manifest=json.loads(read(directory/'expected-manifest.json',8192))
        version,provider=wrap.authority_for(spec['authority_ring'])
        if (set(spec)!={'bundle_sha256','expected_result_sha256','run_nonce','authority_ring'}
            or spec['bundle_sha256']!=hashlib.sha256(bundle_raw).hexdigest()
            or set(envelope)!={'schema','purpose','key_version','provider','ciphertext'}
            or envelope['schema']!=1 or envelope['purpose']!=wrap.PURPOSE
            or envelope['key_version']!=version or envelope['provider']!=provider
            or len(base64.b64decode(envelope['ciphertext'],validate=True))!=384
            or manifest.get('target')!='internal-cloud-host-evaluation'):
            raise Refused('image_input_refused')
        signer=Ed25519PublicKey.from_public_bytes(read(directory/'release-public-key.bin',32))
    except Refused:raise
    except (ValueError,KeyError,TypeError,OSError):raise Refused('image_input_refused') from None
    try:
        attestation=read(token_file,32768).decode().strip()
        if attestation.count('.')!=2:raise Refused('launcher_token_refused')
    except OSError:raise Refused('launcher_token_unavailable') from None
    access=request(STS,{'grant_type':'urn:ietf:params:oauth:grant-type:token-exchange',
        'audience':provider,'scope':'https://www.googleapis.com/auth/cloud-platform',
        'requested_token_type':'urn:ietf:params:oauth:token-type:access_token',
        'subject_token_type':'urn:ietf:params:oauth:token-type:jwt','subject_token':attestation},form=True)
    token=access.get('access_token')
    if (not isinstance(token,str) or not 1<=len(token)<=16384
        or any(c.isspace() or ord(c)<32 for c in token) or access.get('token_type')!='Bearer'):
        raise Refused('federated_token_refused')
    response=request(KMS_PREFIX+version+':asymmetricDecrypt',{'ciphertext':envelope['ciphertext']},token=token)
    try:
        key=wrap.recover_response(response,bundle_raw)
        vault=erp_vault.unlock(json.loads(bundle_raw),key,signer,manifest,directory/'public-addons')
        module=importlib.util.module_from_spec(vault.find_spec('jakh_estimate.services.costing'))
        vault.exec_module(module)
        value=module.json_value(module.calculate_estimate(INPUT))
        digest=hashlib.sha256(wrap.canonical(value)).hexdigest()
        if digest!=spec['expected_result_sha256']:raise Refused('actual_calculation_mismatch')
        if not module.calculate_estimate.__code__.co_filename.startswith('<jakh-protected:'):
            raise Refused('protected_import_refused')
        # This is identity extraction only, AFTER Google STS and KMS accepted
        # the same JWT. Local parsing never authorizes key release.
        payload=attestation.split('.')[1]
        claims=json.loads(base64.urlsafe_b64decode(payload+'='*(-len(payload)%4)))
        gce=claims['submods']['gce']
        if str(gce['project_number'])!='973623904233':raise Refused('proof_identity_refused')
        scope=host_proof.fields(instance_id=str(gce['instance_id']),run_nonce=spec['run_nonce'],
            bundle_sha256=spec['bundle_sha256'],source_commit=manifest['source_commit'],
            result_sha256=digest,encrypted_python_files=manifest['module_count'])
        proof={k:scope[k] for k in ('instance_id','run_nonce','bundle_sha256')}
        proof['hmac_sha256']=host_proof.make(key,scope)
    except Refused:raise
    except Exception:raise Refused('source_unlock_or_execution_refused') from None
    return {'event':'actual_erp_component_unlocked','source_commit':manifest['source_commit'],
        'encrypted_python_files':manifest['module_count'],'result_sha256':digest,
        'result_proof':proof,
        'full_erp_runtime_tested':False,'customer_erp_accepted':False}


def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    deadline=time.monotonic()+600
    error=Refused('not_started')
    while time.monotonic()<deadline:
        try:
            print(json.dumps(unlock_once(),sort_keys=True),flush=True)
            return 0
        except Refused as current:
            error=current
            if current.stage not in ('federation_refused','key_decryption_refused','launcher_token_unavailable'):
                break
            time.sleep(5)
        except Exception:
            error=Refused('unexpected_failure');break
    print(json.dumps({'event':'actual_erp_component_refused','stage':error.stage,'http_status':error.status,
                     'customer_erp_accepted':False},sort_keys=True),flush=True)
    return 1
