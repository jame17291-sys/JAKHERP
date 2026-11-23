"""Short actual API probe as a separate Owner of the disposable hosting project.

Never starts compute or changes the author project. No account keys are created.
The temporary principal is removed in finally. This verifies authority isolation,
not hardware extraction resistance or an unlock positive control.
"""
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import subprocess
import time
import urllib.error
import urllib.request

PROJECT='jakh-protection-test-261119'
AUTHOR='jakh-protection-keys-261119'
HUMAN='jame17291@gmail.com'
ACCOUNT='jakh-owner-probe-261123b@'+PROJECT+'.iam.gserviceaccount.com'
KEY='projects/'+AUTHOR+'/locations/global/keyRings/jakh-erp-host-eval-s4721b/cryptoKeys/source-unlock'


def gcloud(*args, allow_failure=False):
    p=subprocess.run(['gcloud',*args,'--quiet','--format=json'],capture_output=True,text=True,timeout=65)
    if p.returncode:
        if allow_failure: return None
        raise RuntimeError('cloud_command_failed:'+':'.join(args[:2]))
    return json.loads(p.stdout) if p.stdout.strip() else None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError('unexpected_api_redirect')


def api(token,url,body=None):
    raw=None if body is None else json.dumps(body).encode()
    req=urllib.request.Request(url,data=raw,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as response:
            return response.status,json.load(response)
    except urllib.error.HTTPError as error:
        return error.code,json.loads(error.read())


def main():
    if socket.gethostname()=='instance-20261015-185136':
        raise RuntimeError('never_run_on_live_host')
    for project,number in ((PROJECT,'973623904233'),(AUTHOR,'862604638262')):
        value=gcloud('projects','describe',project)
        if str(value.get('projectNumber'))!=number: raise RuntimeError('project_mismatch')
    current=subprocess.check_output(['gcloud','config','get-value','account'],stderr=subprocess.DEVNULL,text=True).strip()
    if current!=HUMAN: raise RuntimeError('unexpected_operator')
    version=gcloud('kms','keys','versions','describe','1','--key=source-unlock',
                   '--keyring=jakh-erp-host-eval-s4721b','--location=global','--project='+AUTHOR)
    if version.get('name')!=KEY+'/cryptoKeyVersions/1': raise RuntimeError('author_key_identity_mismatch')
    if gcloud('iam','service-accounts','describe',ACCOUNT,'--project='+PROJECT,allow_failure=True) is not None:
        raise RuntimeError('temporary_identity_already_exists')
    report={'scope':'actual-separate-host-project-owner-api-check','compute_started':False,
            'author_project_changed':False,'hardware_extraction_tested':False,
            'customer_distribution_approved':False,'started_utc':datetime.now(timezone.utc).isoformat()}
    report['existing_author_key_state']=version.get('state')
    created=granted=False
    try:
        gcloud('iam','service-accounts','create','jakh-owner-probe-261123b','--project='+PROJECT)
        created=True
        expiry=(datetime.now(timezone.utc)+timedelta(minutes=10)).strftime('%Y-%m-%dT%H:%M:%SZ')
        gcloud('iam','service-accounts','add-iam-policy-binding',ACCOUNT,'--project='+PROJECT,
               '--member=user:'+HUMAN,'--role=roles/iam.serviceAccountTokenCreator',
               '--condition=expression=request.time < timestamp("'+expiry+'"),title=ten-minute-owner-probe')
        gcloud('projects','add-iam-policy-binding',PROJECT,'--member=serviceAccount:'+ACCOUNT,
               '--role=roles/owner','--condition=None')
        granted=True
        report['owner_role_read_back']=any(b.get('role')=='roles/owner' and 'serviceAccount:'+ACCOUNT in b.get('members',[])
            for b in gcloud('projects','get-iam-policy',PROJECT).get('bindings',[]))
        token=None
        for attempt in range(25):
            p=subprocess.run(['gcloud','auth','print-access-token','--impersonate-service-account='+ACCOUNT,
                              '--project='+PROJECT,'--billing-project='+PROJECT],capture_output=True,text=True,timeout=40)
            if not p.returncode:
                token=p.stdout.strip();break
            report['token_failure_flags']={name:name in p.stderr for name in (
                'PERMISSION_DENIED','SERVICE_DISABLED','iam.serviceAccounts.getAccessToken',
                'iamcredentials.googleapis.com','NOT_FOUND','INVALID_ARGUMENT','ACCESS_TOKEN_SCOPE_INSUFFICIENT')}
            time.sleep(3)
        if not token: raise RuntimeError('temporary_owner_token_unavailable')
        hosting=['resourcemanager.projects.getIamPolicy','resourcemanager.projects.setIamPolicy',
                 'compute.instances.setMetadata','compute.disks.createSnapshot']
        status,value=api(token,'https://cloudresourcemanager.googleapis.com/v1/projects/'+PROJECT+':testIamPermissions',{'permissions':hosting})
        report['hosting_owner_permissions_confirmed']=status==200 and set(value.get('permissions',[]))==set(hosting)
        requested=['resourcemanager.projects.getIamPolicy','resourcemanager.projects.setIamPolicy']
        status,value=api(token,'https://cloudresourcemanager.googleapis.com/v1/projects/'+AUTHOR+':testIamPermissions',{'permissions':requested})
        report['author_project_policy_permissions_absent']=status==200 and not value.get('permissions')
        status,value=api(token,'https://cloudkms.googleapis.com/v1/'+KEY+':testIamPermissions',
            {'permissions':['cloudkms.cryptoKeyVersions.useToDecrypt','cloudkms.cryptoKeys.setIamPolicy']})
        report['author_key_permissions_absent']=status==200 and not value.get('permissions')
        status,value=api(token,'https://cloudkms.googleapis.com/v1/'+KEY+'/cryptoKeyVersions/1:asymmetricDecrypt',
            {'ciphertext':base64.b64encode(bytes(384)).decode()})
        error=value.get('error',{})
        report['decrypt_request_http_status']=status
        report['decrypt_denied_for_specific_key_permission']=(status==403 and error.get('status')=='PERMISSION_DENIED'
            and 'cloudkms.cryptoKeyVersions.useToDecrypt' in error.get('message',''))
        # Intentionally no source key, customer data or real ciphertext is sent.
        report['ciphertext_is_synthetic_zero_bytes']=True
        report['positive_unlock_control_run']=False
    except Exception as error:
        report['failure_type']=type(error).__name__
        if isinstance(error,RuntimeError): report['failure_stage']=str(error)
    finally:
        if granted:
            try:
                gcloud('projects','remove-iam-policy-binding',PROJECT,'--member=serviceAccount:'+ACCOUNT,
                       '--role=roles/owner','--condition=None')
                report['temporary_owner_grant_removed']=not any('serviceAccount:'+ACCOUNT in b.get('members',[])
                    for b in gcloud('projects','get-iam-policy',PROJECT).get('bindings',[]))
            except Exception as error: report['grant_cleanup_failure']=type(error).__name__
        if created:
            try:
                gcloud('iam','service-accounts','delete',ACCOUNT,'--project='+PROJECT)
                report['temporary_account_deleted']=True
            except Exception as error: report['account_cleanup_failure']=type(error).__name__
        report['finished_utc']=datetime.now(timezone.utc).isoformat()
        report['all_checks_passed']=all(report.get(k) is True for k in (
            'owner_role_read_back','hosting_owner_permissions_confirmed','author_project_policy_permissions_absent',
            'author_key_permissions_absent','decrypt_denied_for_specific_key_permission',
            'temporary_owner_grant_removed','temporary_account_deleted'))
        path=Path.home()/'jakh-owner-isolation-261123.json'
        path.write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__': main()
