"""Independent, scoped log checks for an internal actual-code hardware run.

Inputs must come from authenticated Cloud Logging reads in the stated projects,
not user-submitted JSON or workload output files. These predicates do not sign
or authenticate arbitrary JSON. A customer project log writer cannot provide
the separate author-project audit used by the collector.
"""
from dataclasses import dataclass
from datetime import datetime,timedelta
import json
import re
import urllib.parse
from . import host_proof

PROJECT='jakh-protection-test-261119'
AUTHOR='jakh-protection-keys-261119'
AUTHOR_NUMBER='862604638262'
ZONE='us-central1-c'


def instant(value):
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.utcoffset()!=timedelta(0):raise ValueError('utc_timestamp_required')
    return result


@dataclass(frozen=True)
class Run:
    instance_id:str
    pool:str
    key_version:str
    source_commit:str
    result_sha256:str
    encrypted_python_files:int
    started_utc:str
    deadline_utc:str
    run_nonce:str
    bundle_sha256:str
    kind:str='component'

    def __post_init__(self):
        if (not re.fullmatch(r'[1-9][0-9]{0,24}',self.instance_id)
            or not re.fullmatch(r'jakh-erp-host-eval-[a-z0-9-]{1,35}',self.pool)
            or not re.fullmatch(r'projects/'+AUTHOR+r'/locations/global/keyRings/'
                +re.escape(self.pool)+r'/cryptoKeys/source-unlock/cryptoKeyVersions/1',self.key_version)
            or not re.fullmatch(r'[0-9a-f]{40}',self.source_commit)
            or not re.fullmatch(r'[0-9a-f]{64}',self.result_sha256)
            or any(not re.fullmatch(r'[0-9a-f]{64}',value) for value in (self.run_nonce,self.bundle_sha256))
                or type(self.encrypted_python_files) is not int or not 1<=self.encrypted_python_files<=10000
                or self.kind not in ('component', 'protected_upgrade')):
            raise ValueError('invalid_hardware_run_scope')
        start,end=instant(self.started_utc),instant(self.deadline_utc)
        if not start<end<=start+timedelta(minutes=30):raise ValueError('bounded_run_window_required')

    @property
    def subject(self):
        return ('principal://iam.googleapis.com/projects/'+AUTHOR_NUMBER+'/locations/global/'
            'workloadIdentityPools/'+self.pool+'/subject/erp-eval::973623904233::'+self.instance_id)


def within(entry,run):
    try:return instant(run.started_utc)<=instant(entry['timestamp'])<=instant(run.deadline_utc)
    except (ValueError,KeyError,TypeError,AttributeError):return False


def author_decryption(entry,run):
    try:
        audit=entry['protoPayload'];resources=(run.key_version,run.key_version.rsplit('/cryptoKeyVersions/',1)[0])
        return (entry.get('logName')=='projects/'+AUTHOR+'/logs/cloudaudit.googleapis.com%2Fdata_access'
            and within(entry,run) and audit.get('@type')=='type.googleapis.com/google.cloud.audit.AuditLog'
            and audit.get('serviceName')=='cloudkms.googleapis.com'
            and audit.get('methodName') in ('AsymmetricDecrypt','google.cloud.kms.v1.KeyManagementService.AsymmetricDecrypt')
            # Asymmetric decryption names a version explicitly. Do not accept
            # key-level evidence that cannot distinguish version1 from2.
            and audit.get('resourceName')==run.key_version
            and type(audit.get('status',{}).get('code',0)) is int and audit.get('status',{}).get('code',0)==0
            and urllib.parse.unquote(audit.get('authenticationInfo',{}).get('principalSubject',''))==run.subject
            and any(row.get('permission')=='cloudkms.cryptoKeyVersions.useToDecrypt'
                and row.get('granted') is True and row.get('resource') in resources
                for row in audit.get('authorizationInfo',[])))
    except (KeyError,TypeError,AttributeError):return False


def workload_payloads(entry,run):
    if not within(entry,run):return []
    resource=entry.get('resource',{})
    if not isinstance(resource,dict):return []
    labels=resource.get('labels',{})
    if not isinstance(labels,dict):return []
    if (entry.get('logName')!='projects/'+PROJECT+'/logs/confidential-space-launcher'
        or resource.get('type')!='gce_instance' or labels.get('project_id')!=PROJECT
        or labels.get('zone')!=ZONE or str(labels.get('instance_id'))!=run.instance_id):return []
    structured=entry.get('jsonPayload',{})
    candidates=[structured] if isinstance(structured,dict) else []
    texts=[entry.get('textPayload')]
    if isinstance(structured,dict):texts.extend(structured.get(k) for k in ('message','MESSAGE'))
    decoder=json.JSONDecoder()
    for text in texts:
        if not isinstance(text,str) or len(text)>65536:continue
        for line in text.splitlines():
            start=line.find('{')
            if start<0:continue
            try:value,_=decoder.raw_decode(line[start:])
            except ValueError:continue
            if isinstance(value,dict):candidates.append(value)
    return candidates


def workload_results(entry,run):
    event = 'protected_erp_upgrade_verified' if run.kind == 'protected_upgrade' else 'actual_erp_component_unlocked'
    return [value for value in workload_payloads(entry,run) if value.get('event')==event
        and value.get('source_commit')==run.source_commit
        and value.get('result_sha256')==run.result_sha256
        and type(value.get('encrypted_python_files')) is int
        and value['encrypted_python_files']==run.encrypted_python_files
        and value.get('full_erp_runtime_tested') is False
        and value.get('customer_erp_accepted') is False]


def workload_success(entry,run):
    return bool(workload_results(entry,run))


def decide(run,workload_entries,author_entries,*,author_bundle_key=None):
    candidates=[value for row in workload_entries for value in workload_results(row,run)]
    workload=bool(candidates)
    author=any(author_decryption(row,run) for row in author_entries)
    scope=host_proof.fields(instance_id=run.instance_id,run_nonce=run.run_nonce,
        bundle_sha256=run.bundle_sha256,source_commit=run.source_commit,
        result_sha256=run.result_sha256,encrypted_python_files=run.encrypted_python_files)
    authenticated=False
    for candidate in candidates:
        proof=candidate.get('result_proof')
        if (isinstance(proof,dict) and set(proof)=={'instance_id','run_nonce','bundle_sha256','hmac_sha256'}
            and all(proof.get(key)==scope[key] for key in ('instance_id','run_nonce','bundle_sha256'))
            and host_proof.verify(author_bundle_key,scope,proof.get('hmac_sha256'))):
            authenticated=True
    return {'actual_component_workload_result_seen':workload,'independent_author_decryption_seen':author,
        'actual_component_unlock_evidence_matched':workload and author,
        'authenticated_component_result_seen':authenticated,
        'authenticated_component_and_author_evidence_matched':authenticated and author,
        # The separate controller must also verify the measured image, VM and
        # WIF policy. Matching log records alone does not establish those facts.
        'hardware_policy_verification_required':True,'hardware_unlock_accepted':False,
        'host_owner_extraction_resistance_accepted':False,'full_erp_runtime_accepted':False,
        'customer_distribution_approved':False}
