"""Author-laptop validation of the current native hardware result.

Read audit inputs directly with author-project Cloud Logging credentials. This
module authenticates the measured workload statement; it does not certify all
extraction paths, the measured-image policy, or customer distribution rights.
Never send the bundle key to the cloud collector.
"""
from datetime import datetime,timezone
import hashlib
import re
import urllib.parse

from .erp_vault import canonical
from .host_proof import fields,verify

AUTHOR='jakh-protection-keys-261119'
SOURCE='ea6c41f41738f29331c0fe416fff4900af089e43'
RING='jakh-erp-host-eval-hw241'
KEY=f'projects/{AUTHOR}/locations/global/keyRings/{RING}/cryptoKeys/source-unlock/cryptoKeyVersions/1'
PILOT='7556242752672651460'
SUBJECT=f'principal://iam.googleapis.com/projects/862604638262/locations/global/workloadIdentityPools/{RING}/subject/fixture::973623904233::{PILOT}'


def instant(value):
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.utcoffset()!=timezone.utc.utcoffset(result):raise ValueError('UTC_required')
    return result


def author_decryption(entry,start,end):
    try:
        audit=entry['protoPayload'];status=audit.get('status',{}).get('code',0)
        return (entry['logName']==f'projects/{AUTHOR}/logs/cloudaudit.googleapis.com%2Fdata_access'
            and start<=instant(entry['timestamp'])<=end
            and audit.get('@type')=='type.googleapis.com/google.cloud.audit.AuditLog'
            and audit.get('serviceName')=='cloudkms.googleapis.com'
            and audit.get('methodName') in ('AsymmetricDecrypt','google.cloud.kms.v1.KeyManagementService.AsymmetricDecrypt')
            and audit.get('resourceName')==KEY and type(status) is int and status==0
            and urllib.parse.unquote(audit.get('authenticationInfo',{}).get('principalSubject',''))==SUBJECT
            and any(row.get('permission')=='cloudkms.cryptoKeyVersions.useToDecrypt'
                and row.get('granted') is True and row.get('resource') in (KEY,KEY.rsplit('/cryptoKeyVersions/',1)[0])
                for row in audit.get('authorizationInfo',[])))
    except (KeyError,TypeError,ValueError,AttributeError):return False


def verify_positive(report,audits,*,bundle_key,bundle_sha256,run_nonce,seen_tokens):
    """Fail closed; caller persists seen_tokens only after a verified result."""
    try:
        start,end=instant(report['started_utc']),instant(report['ended_utc'])
        if not 0<(end-start).total_seconds()<=1800:raise ValueError()
        event=report['observed']['native_result'];result=event['result'];proof=event['result_proof']
        token_hash=result['attestation_sha256'];issued=result['attestation_issued_at']
        checks=result['checks']
        scope=fields(instance_id=PILOT,run_nonce=run_nonce,bundle_sha256=bundle_sha256,
            source_commit=SOURCE,result_sha256=hashlib.sha256(canonical(result)).hexdigest(),encrypted_python_files=475)
        if not (report['instance_id']==PILOT and report['positive_case'] is True and report['vm_stopped'] is True
            and event['event']=='r47_hardware_native_result' and event['instance_id']==PILOT
            and event['source_commit']==SOURCE and type(event['encrypted_python_files']) is int and event['encrypted_python_files']==475
            and event['result_sha256']==scope['result_sha256']
            and set(proof)==set(scope)|{'hmac_sha256'} and all(proof[k]==v for k,v in scope.items())
            and verify(bundle_key,scope,proof['hmac_sha256'])
            and isinstance(checks,dict) and len(checks)>=20 and all(value is True for value in checks.values())
            and result['all_checks_passed'] is True and type(result['installed_modules']) is int and result['installed_modules']==166
            and result['synthetic_only'] is True and result['http_listener_started'] is False
            and result['database_stopped'] is True
            and type(issued) is int and start.timestamp()<=issued<=end.timestamp()
            and start<=instant(result['completed_utc'])<=end
            and isinstance(token_hash,str) and re.fullmatch('[0-9a-f]{64}',token_hash)
            and token_hash not in seen_tokens and any(author_decryption(a,start,end) for a in audits)):
            raise ValueError()
    except (KeyError,TypeError,ValueError,AttributeError):
        raise ValueError('hardware_positive_not_verified') from None
    seen_tokens.add(token_hash)
    return {'native_hardware_result_authenticated':True,'encrypted_python_files':475,
        'installed_modules':166,'source_commit':SOURCE,'per_boot_replay_guard_verified':True,
        'independent_author_decrypt_verified':True,'all_extraction_paths_accepted':False,
        'customer_distribution_approved':False,'full_https_serving_accepted':False}
