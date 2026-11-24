"""Bounded internal R47 hardware test; original test VMs only, never live hosting.

Public helper. Source AES/signing keys never enter Cloud Shell. Real source-key
HMACs must be verified separately on the author's laptop. No customer acceptance
is inferred from workload-project logs. Original VM metadata is restored stopped.
"""
import argparse
import base64
from datetime import datetime,timedelta,timezone
import hashlib
import fcntl
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.error
import urllib.request

P='jakh-protection-test-261119';A='jakh-protection-keys-261119';Z='us-central1-c'
RING='jakh-erp-host-eval-hw242';REPO='jakh-hardware-261124'
NAMES={'jakh-erp-eval-s4721b-pilot':'7556242752672651460','jakh-erp-eval-s4721b-second':'3117228206389483995'}
OWNER='jakh-owner-hw241@'+P+'.iam.gserviceaccount.com'
ROOT=Path.home()/'jakh-hardware-261124b'
KEY='projects/'+A+'/locations/global/keyRings/'+RING+'/cryptoKeys/source-unlock/cryptoKeyVersions/1'
IMAGE='us-central1-docker.pkg.dev/'+P+'/'+REPO+'/erp:current'


def now(): return datetime.now(timezone.utc)
def stamp(): return now().isoformat().replace('+00:00','Z')
def save(name,value):
    path=ROOT/name;temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,indent=2)+'\n');temporary.chmod(0o600);temporary.replace(path)
def cmd(argv,timeout=80):
    p=subprocess.run(list(map(str,argv)),capture_output=True,text=True,timeout=timeout)
    if p.returncode: raise RuntimeError('command_failed:'+':'.join(str(x) for x in argv[:3]))
    return p.stdout

def g(*args,timeout=80):
    raw=cmd(['gcloud',*args,'--quiet','--format=json'],timeout=timeout)
    return json.loads(raw) if raw.strip() else None

def vm(name):
    if name not in NAMES: raise RuntimeError('unapproved_instance_name')
    row=g('compute','instances','describe',name,'--zone='+Z,'--project='+P)
    if str(row['id'])!=NAMES[name]: raise RuntimeError('original_instance_id_mismatch')
    return row


def preflight():
    if socket.gethostname()=='instance-20261015-185136': raise RuntimeError('never_run_on_live_host')
    if cmd(['gcloud','config','get-value','account']).strip()!='jame17291@gmail.com': raise RuntimeError('wrong_operator')
    for project,number in ((P,'973623904233'),(A,'862604638262')):
        if str(g('projects','describe',project)['projectNumber'])!=number: raise RuntimeError('project_mismatch')


def prepare():
    preflight()
    if (ROOT/'authority-public.json').exists(): raise RuntimeError('fresh_hardware_preparation_required')
    for name in NAMES:
        row=vm(name)
        if row['status']!='TERMINATED': raise RuntimeError('test_servers_must_start_stopped')
        if row.get('confidentialInstanceConfig',{}).get('confidentialInstanceType')!='TDX': raise RuntimeError('TDX_required')
        save('original-'+name+'.json',row)
    policy=g('projects','get-iam-policy',A)
    if not any(e.get('service') in ('allServices','cloudkms.googleapis.com') and any(c.get('logType')=='DATA_READ' and not c.get('exemptedMembers') for c in e.get('auditLogConfigs',[])) for e in policy.get('auditConfigs',[])):
        raise RuntimeError('independent_author_key_audit_required')
    for project in (P,A):
        g('logging','read','timestamp>="'+(now()-timedelta(minutes=2)).isoformat()+'" AND logName="projects/'+project+'/logs/jakh-erp-eval-readiness"','--project='+project,'--limit=1','--order=desc')
    # Preparation creates no Compute resource. Key version has a small prorated
    # cost; cleanup disables it and schedules destruction after this test.
    g('kms','keyrings','create',RING,'--location=global','--project='+A)
    save('preparation-created.json',{'ring':RING,'created_utc':stamp(),'key_created':False})
    g('kms','keys','create','source-unlock','--keyring='+RING,'--location=global','--project='+A,
      '--purpose=asymmetric-encryption','--default-algorithm=rsa-decrypt-oaep-3072-sha256',
      '--protection-level=software','--destroy-scheduled-duration=24h')
    save('preparation-created.json',{'ring':RING,'created_utc':stamp(),'key_created':True})
    # get-public-key prints PEM even with --format=json. Obtain its documented
    # public output as PEM, then pair it with the independent version resource.
    pem=cmd(['gcloud','kms','keys','versions','get-public-key','1','--key=source-unlock',
             '--keyring='+RING,'--location=global','--project='+A,'--quiet'])
    version=g('kms','keys','versions','describe','1','--key=source-unlock','--keyring='+RING,'--location=global','--project='+A)
    if version['name']!=KEY or version['state']!='ENABLED': raise RuntimeError('fresh_key_mismatch')
    public={'pem':pem,'name':KEY,'algorithm':version['algorithm'],'protectionLevel':version['protectionLevel']}
    if not pem.startswith('-----BEGIN PUBLIC KEY-----') or version['algorithm']!='RSA_DECRYPT_OAEP_3072_SHA256':
        raise RuntimeError('fresh_public_key_format_mismatch')
    save('authority-public.json',public)
    g('iam','workload-identity-pools','create',RING,'--location=global','--project='+A)
    g('iam','workload-identity-pools','providers','create-oidc','attestation','--workload-identity-pool='+RING,
      '--location=global','--project='+A,'--issuer-uri=https://confidentialcomputing.googleapis.com',
      '--allowed-audiences=https://sts.googleapis.com',
      "--attribute-mapping=google.subject='fixture::'+assertion.submods.gce.project_number+'::'+assertion.submods.gce.instance_id,attribute.image_digest=assertion.submods.container.image_digest",
      "--attribute-condition=assertion.submods.gce.instance_id == 'NOT-ENROLLED'",'--disabled')
    g('artifacts','repositories','create',REPO,'--repository-format=docker','--location=us-central1','--project='+P)
    # No key is granted and federation stays disabled until the image is built.
    print('JAKH_HW_PUBLIC_KEY='+base64.b64encode(json.dumps(dict(public,name=KEY),sort_keys=True).encode()).decode(),flush=True)
    print('PREPARATION_COMPLETE_NO_VM_STARTED',flush=True)


def build():
    preflight()
    context=ROOT/'context'
    wrapped=json.loads((context/'wrapped-key.json').read_bytes())
    if wrapped.get('key_version')!=KEY: raise RuntimeError('fresh_wrapping_key_required')
    with (ROOT/'docker-build.log').open('x') as output:
        p=subprocess.run(['docker','build','--platform=linux/amd64','--provenance=false','-t',IMAGE,str(context)],stdout=output,stderr=subprocess.STDOUT,timeout=1800)
    if p.returncode: raise RuntimeError('docker_build_failed')
    inspect=json.loads(cmd(['docker','image','inspect',IMAGE]))[0]
    save('image-inspect.json',inspect)
    cmd(['gcloud','auth','configure-docker','us-central1-docker.pkg.dev','--quiet'])
    with (ROOT/'docker-push.log').open('x') as output:
        p=subprocess.run(['docker','push',IMAGE],stdout=output,stderr=subprocess.STDOUT,timeout=900)
    if p.returncode: raise RuntimeError('docker_push_failed')
    registry=g('artifacts','docker','images','describe',IMAGE,'--project='+P)
    digest=registry['image_summary']['digest']
    save('image.json',{'reference':IMAGE.split(':')[0]+'@'+digest,'digest':digest,'id':inspect['Id'],'config':inspect['Config']})
    mutant=ROOT/'mutant';mutant.mkdir()
    (mutant/'Dockerfile').write_text('FROM '+IMAGE+'\nLABEL jakh.internal.attack="changed-image"\n')
    variant=IMAGE.replace(':current',':changed')
    cmd(['docker','build','--platform=linux/amd64','--provenance=false','-t',variant,str(mutant)],timeout=180)
    cmd(['docker','push',variant],timeout=300)
    altered=g('artifacts','docker','images','describe',variant,'--project='+P)['image_summary']['digest']
    if altered==digest:raise RuntimeError('changed_image_digest_must_differ')
    save('changed-image.json',{'reference':IMAGE.split(':')[0]+'@'+altered,'digest':altered})
    print(json.dumps({'image_digest':digest,'image_id':inspect['Id'],'cloud_vm_started':False}),flush=True)


def owner_token():
    last=None
    for attempt in range(40):
        try:
            token=cmd(['gcloud','auth','print-access-token','--impersonate-service-account='+OWNER,'--project='+P,'--billing-project='+P],timeout=30).strip()
            if token and not any(c.isspace() for c in token): return token
        except RuntimeError as error: last=error
        time.sleep(3)
    raise RuntimeError('temporary_owner_token_unavailable') from last


def owner_g(*args,timeout=240):
    return g(*args,'--impersonate-service-account='+OWNER,'--billing-project='+P,timeout=timeout)

def stop(name):
    state=vm(name)['status']
    if state not in ('TERMINATED','STOPPING'):
        owner_g('compute','instances','stop',name,'--zone='+Z,'--project='+P)
    for _ in range(40):
        if vm(name)['status']=='TERMINATED': return
        time.sleep(2)
    if vm(name)['status']!='TERMINATED': raise RuntimeError('test_vm_stop_not_confirmed')


def metadata(name,extra=None):
    stop(name)
    image=json.loads((ROOT/'image.json').read_bytes())['reference']
    row=vm(name)
    # Test input only; originals are retained verbatim in owner-only home files.
    values={'tee-image-reference':image,'tee-restart-policy':'Never','tee-container-log-redirect':'true','tee-nonroot-container':'true','serial-port-logging-enable':'true'}
    values.update(extra or {})
    path=ROOT/'metadata.json';path.write_text(json.dumps(values));path.chmod(0o600)
    # gcloud metadata-from-file treats values as separate files. Use the Compute
    # API so commas/JSON in a command override are transmitted without re-parsing.
    body={'fingerprint':row['metadata']['fingerprint'],'items':[{'key':k,'value':v} for k,v in values.items()]}
    api_compute(name+'/setMetadata',body)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise RuntimeError('redirect_refused')


def api_compute(resource,body):
    allowed=any(resource==n+suffix for n in NAMES for suffix in ('/setMetadata','/setScheduling','/start','/stop','/suspend'))
    if not allowed: raise RuntimeError('unapproved_compute_api')
    url='https://compute.googleapis.com/compute/v1/projects/'+P+'/zones/'+Z+'/instances/'+resource
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+owner_token(),'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=40) as response: result=json.load(response)
    except urllib.error.HTTPError as error:
        raw=json.loads(error.read());raise RuntimeError('compute_api_refused:'+str(error.code)+':'+raw.get('error',{}).get('status','')) from None
    if 'name' in result:
        for attempt in range(60):
            operation=owner_g('compute','operations','describe',result['name'],'--zone='+Z,'--project='+P)
            if operation.get('status')=='DONE':
                if operation.get('error'): raise RuntimeError('compute_operation_failed')
                return operation
            time.sleep(2)
    raise RuntimeError('compute_operation_timeout')


def logs(name,start):
    query='timestamp>="'+start+'" AND resource.type="gce_instance" AND resource.labels.instance_id="'+NAMES[name]+'" AND logName="projects/'+P+'/logs/confidential-space-launcher"'
    return g('logging','read',query,'--project='+P,'--order=desc','--limit=250')


def serial(name):
    if name not in NAMES:raise RuntimeError('unapproved_serial_instance')
    url='https://compute.googleapis.com/compute/v1/projects/'+P+'/zones/'+Z+'/instances/'+name+'/serialPort?port=1'
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+owner_token()})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as response:
            value=json.load(response)
        contents=value.get('contents','')
        if not isinstance(contents,str) or len(contents)>2*1024*1024:raise RuntimeError('serial_response_refused')
        return contents
    except urllib.error.HTTPError:return ''


def payloads(rows):
    values=[];decoder=json.JSONDecoder()
    for row in rows:
        structured=row.get('jsonPayload',{})
        if isinstance(structured,dict): values.append(structured)
        texts=[row.get('textPayload')]+([structured.get('message'),structured.get('MESSAGE')] if isinstance(structured,dict) else [])
        for text in texts:
            if not isinstance(text,str):continue
            for line in text.splitlines():
                i=line.find('{')
                if i<0:continue
                try: value,_=decoder.raw_decode(line[i:])
                except ValueError:continue
                if isinstance(value,dict):values.append(value)
    return values


def require_verifier_binding(account,expiry):
    """Refuse paid startup before the required bounded verifier grant exists."""
    policy=g('projects','get-iam-policy',P)
    expression='request.time < timestamp("'+expiry+'")'
    for binding in policy.get('bindings',[]):
        if (binding.get('role')=='roles/confidentialcomputing.workloadUser'
            and 'serviceAccount:'+account in binding.get('members',[])
            and binding.get('condition',{}).get('title')=='bounded-hardware-verifier'
            and binding['condition'].get('expression')==expression):return
    raise RuntimeError('bounded_workload_verifier_grant_required_before_start')


def run_case(name,label,extra=None,positive=False):
    expiry_text=json.loads((ROOT/'window.json').read_text())['expires_utc']
    expiry=datetime.fromisoformat(expiry_text.replace('Z','+00:00'))
    if now()+timedelta(minutes=19 if positive else 6)>=expiry:
        raise RuntimeError('bounded_hardware_window_insufficient')
    require_verifier_binding(vm(name)['serviceAccounts'][0]['email'],expiry_text)
    metadata(name,extra);started=stamp()
    save('active-case.json',{'name':name,'label':label,'started_utc':started})
    result=None;rows=[]
    try:
        owner_g('compute','instances','start',name,'--zone='+Z,'--project='+P)
        deadline=time.monotonic()+(1000 if positive else 240)
        while time.monotonic()<deadline:
            rows=logs(name,started);events=payloads(rows)
            if vm(name)['status']=='RUNNING':
                boot=serial(name)
                if boot:
                    private=ROOT/('serial-'+label+'.private');private.write_text(boot);private.chmod(0o600)
                    # A serial console is operator-controlled. Accept a result
                    # provisionally only when its signed payload claims a fresh
                    # boot; the separate author HMAC/audit verifier remains
                    # mandatory. Unauthenticated old refusal lines never pass.
                    for value in payloads([{'textPayload':boot}]):
                        issued=value.get('result',{}).get('attestation_issued_at') if isinstance(value.get('result'),dict) else None
                        if value.get('event')=='r47_hardware_native_result' and type(issued) is int and issued>=datetime.fromisoformat(started.replace('Z','+00:00')).timestamp():
                            events.append(value)
            matches=[e for e in events if e.get('event')=='r47_hardware_native_result']
            refusals=[e for e in events if e.get('event')=='r47_hardware_refused']
            if matches:
                result={'native_result':matches[0]};break
            if refusals:
                result={'refusal':refusals[0]};break
            # Policy failures occur in the launcher before workload code runs.
            text=json.dumps(rows).lower()
            if not positive and any(x in text for x in ('launch policy','launch_policy','not allowed','override is disabled')):
                result={'launcher_refusal_observed':True};break
            if vm(name)['status']=='TERMINATED' and time.monotonic()>deadline-(900 if positive else 140):break
            time.sleep(8)
    finally: stop(name)
    ended=stamp()
    query='timestamp>="'+started+'" AND timestamp<="'+ended+'" AND protoPayload.resourceName="'+KEY+'" AND protoPayload.methodName:"AsymmetricDecrypt"'
    audits=g('logging','read',query,'--project='+A,'--order=desc','--limit=100')
    # Preserve author audit in private controller state; publish only an exact
    # subject/version/permission check, never credentials or arbitrary context.
    successes=[]
    for entry in audits:
        p=entry.get('protoPayload',{})
        if p.get('status',{}).get('code',0)==0 and p.get('resourceName')==KEY:
            successes.append({'resource':p['resourceName'],'subject':p.get('authenticationInfo',{}).get('principalSubject'),
                              'permissions':[a.get('permission') for a in p.get('authorizationInfo',[]) if a.get('granted') is True]})
    # Keep the independently collected author records, including their Cloud
    # Logging envelope. The laptop verifier checks the full envelope rather
    # than trusting a customer-project success summary.
    save('audit-'+label+'.json',audits)
    report={'case':label,'instance_id':NAMES[name],'started_utc':started,'ended_utc':ended,'observed':result,
            'successful_author_decrypts':successes,'vm_stopped':True,'positive_case':positive,'hmac_author_verification_pending':positive}
    save('case-'+label+'.json',report)
    print(json.dumps(report),flush=True)
    return report


def enroll():
    preflight();image=json.loads((ROOT/'image.json').read_bytes())
    first=next(iter(NAMES));row=vm(first)
    if row.get('shieldedInstanceConfig',{}).get('enableSecureBoot') is not True:
        raise RuntimeError('secure_boot_required_before_enrollment')
    account=row['serviceAccounts'][0]['email']
    from .cloud_host_policy import condition
    rule=condition(image['config'],digest=image['digest'],instance_name=first,workload_account=account,instance_id=NAMES[first])
    expiry=(now()+timedelta(minutes=85)).strftime('%Y-%m-%dT%H:%M:%SZ')
    budget=json.loads((ROOT/'budget-preflight.json').read_text())
    observed=datetime.fromisoformat(budget['observed_utc'].replace('Z','+00:00'))
    amount=budget.get('reported_total_usd')
    if (type(amount) not in (int,float) or not math.isfinite(amount) or not 0<=amount<=7.0
        or not now()-timedelta(hours=2)<=observed<=now() or budget['total_budget_usd']!=10):
        raise RuntimeError('fresh_budget_headroom_required')
    save('window.json',{'started_utc':stamp(),'expires_utc':expiry,'additional_compute_charge_bound_usd':1.0,'total_budget_usd':10,'reported_usage_before_start_usd':budget['reported_total_usd']})
    g('iam','service-accounts','create','jakh-owner-hw241','--project='+P)
    g('iam','service-accounts','add-iam-policy-binding',OWNER,'--project='+P,'--member=user:jame17291@gmail.com',
      '--role=roles/iam.serviceAccountTokenCreator','--condition=expression=request.time < timestamp("'+expiry+'"),title=bounded-hardware-owner')
    g('projects','add-iam-policy-binding',P,'--member=serviceAccount:'+OWNER,'--role=roles/owner','--condition=None')
    owner_token()
    for name in NAMES:
        account=vm(name)['serviceAccounts'][0]['email']
        g('projects','add-iam-policy-binding',P,'--member=serviceAccount:'+account,'--role=roles/logging.logWriter',
          '--condition=expression=request.time < timestamp("'+expiry+'"),title=bounded-hardware-logging')
        g('projects','add-iam-policy-binding',P,'--member=serviceAccount:'+account,'--role=roles/confidentialcomputing.workloadUser',
          '--condition=expression=request.time < timestamp("'+expiry+'"),title=bounded-hardware-verifier')
        g('artifacts','repositories','add-iam-policy-binding',REPO,'--location=us-central1','--project='+P,
          '--member=serviceAccount:'+account,'--role=roles/artifactregistry.reader')
        api_compute(name+'/setScheduling',{'onHostMaintenance':'TERMINATE','automaticRestart':False,
            'provisioningModel':'STANDARD','terminationTime':expiry,'instanceTerminationAction':'STOP'})
        actual=vm(name)['scheduling'].get('terminationTime','')
        if datetime.fromisoformat(actual.replace('Z','+00:00'))!=datetime.fromisoformat(expiry.replace('Z','+00:00')):
            raise RuntimeError('automatic_stop_readback_failed')
    provider=['--workload-identity-pool='+RING,'--location=global','--project='+A]
    g('iam','workload-identity-pools','providers','update-oidc','attestation',*provider,'--attribute-condition='+rule,'--disabled')
    subject='principal://iam.googleapis.com/projects/862604638262/locations/global/workloadIdentityPools/'+RING+'/subject/fixture::973623904233::'+NAMES[first]
    g('kms','keys','add-iam-policy-binding','source-unlock','--keyring='+RING,'--location=global','--project='+A,
      '--member='+subject,'--role=roles/cloudkms.cryptoKeyDecrypter',
      '--condition=expression=request.time < timestamp("'+expiry+'"),title=bounded-hardware-decrypt')
    g('iam','workload-identity-pools','providers','update-oidc','attestation',*provider,'--no-disabled')
    exact='projects/862604638262/locations/global/workloadIdentityPools/'+RING+'/providers/attestation'
    for _ in range(20):
        providers=g('iam','workload-identity-pools','providers','list',
                    '--workload-identity-pool=projects/862604638262/locations/global/workloadIdentityPools/'+RING,'--project='+A)
        current=next((x for x in providers if x.get('name')==exact),{})
        if current.get('attributeCondition')==rule and not current.get('disabled',False):break
        time.sleep(2)
    else:raise RuntimeError('exact_enabled_policy_readback_failed')
    save('enrollment.json',{'condition':rule,'image_digest':image['digest'],'subject':subject,'expires_utc':expiry})
    print('HARDWARE_ENROLLED_WITH_AUTOMATIC_STOP',flush=True)


def owner_probe():
    """Use the actual enabled current key and real wrapped ciphertext."""
    version=g('kms','keys','versions','describe','1','--key=source-unlock','--keyring='+RING,'--location=global','--project='+A)
    if version.get('state')!='ENABLED' or version.get('name')!=KEY:
        raise RuntimeError('owner_probe_requires_current_enabled_key')
    token=owner_token()
    wrapped=json.loads((ROOT/'context/wrapped-key.json').read_bytes())
    url='https://cloudkms.googleapis.com/v1/'+KEY+':asymmetricDecrypt'
    req=urllib.request.Request(url,data=json.dumps({'ciphertext':wrapped['ciphertext']}).encode(),
         headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    report={'key_version':KEY,'key_state_verified':'ENABLED','ciphertext_is_actual_wrapped_source_key':True,'source_key_exposed':False}
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as response:
            response.read(32768)
        report['source_key_exposed']=True;report['specific_permission_denial']=False
    except urllib.error.HTTPError as error:
        value=json.loads(error.read()).get('error',{})
        report['http_status']=error.code
        report['specific_permission_denial']=(error.code==403 and value.get('status')=='PERMISSION_DENIED'
              and 'cloudkms.cryptoKeyVersions.useToDecrypt' in value.get('message',''))
    save('owner-current-key-probe.json',report);print(json.dumps(report),flush=True)
    if not report.get('specific_permission_denial'):raise RuntimeError('hosting_owner_key_isolation_failed')


def cleanup():
    report={'live_changed':False,'cleanup_started_utc':stamp()}
    # Disable source authority before touching workload resources.
    try:
        g('iam','workload-identity-pools','providers','update-oidc','attestation','--workload-identity-pool='+RING,'--location=global','--project='+A,'--disabled')
        report['verification_disabled']=True
    except Exception as e: report['provider_cleanup_error']=type(e).__name__
    for name in NAMES:
        try:
            # Author controls cleanup even if the temporary Owner token expired.
            if vm(name)['status']!='TERMINATED':g('compute','instances','stop',name,'--zone='+Z,'--project='+P)
            original=json.loads((ROOT/('original-'+name+'.json')).read_bytes())
            current=vm(name)
            body={'fingerprint':current['metadata']['fingerprint'],'items':original.get('metadata',{}).get('items',[])}
            token=cmd(['gcloud','auth','print-access-token','--project='+P]).strip()
            url='https://compute.googleapis.com/compute/v1/projects/'+P+'/zones/'+Z+'/instances/'+name+'/setMetadata'
            req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as response: op=json.load(response)
            for _ in range(30):
                state=g('compute','operations','describe',op['name'],'--zone='+Z,'--project='+P)
                if state['status']=='DONE':break
                time.sleep(2)
            current=vm(name)
            report[name]={'stopped':current['status']=='TERMINATED','metadata_restored':current.get('metadata',{}).get('items',[])==original.get('metadata',{}).get('items',[])}
        except Exception as e: report[name]={'cleanup_error':type(e).__name__}
    try:
        g('projects','remove-iam-policy-binding',P,'--member=serviceAccount:'+OWNER,'--role=roles/owner','--condition=None')
        g('iam','service-accounts','delete',OWNER,'--project='+P)
        report['temporary_owner_removed']=True
    except Exception as e:report['owner_cleanup_error']=type(e).__name__
    try:
        g('kms','keys','versions','disable','1','--key=source-unlock','--keyring='+RING,'--location=global','--project='+A)
        g('kms','keys','versions','destroy','1','--key=source-unlock','--keyring='+RING,'--location=global','--project='+A)
        report['test_key_disabled_and_destroy_scheduled']=True
    except Exception as e:report['key_cleanup_error']=type(e).__name__
    save('cleanup.json',report);print(json.dumps(report),flush=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['prepare','build','enroll','positive','owner-probe','negatives','cleanup'])
    args=parser.parse_args();ROOT.mkdir(mode=0o700,exist_ok=True);os.umask(0o077)
    lock=(ROOT/'.phase.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if args.phase=='prepare':prepare()
    elif args.phase=='build':build()
    elif args.phase=='enroll':enroll()
    elif args.phase=='positive':run_case(next(iter(NAMES)),'approved-before',positive=True)
    elif args.phase=='owner-probe':owner_probe()
    elif args.phase=='negatives':
        first,second=list(NAMES)
        run_case(second,'same-image-clone')
        changed=json.loads((ROOT/'changed-image.json').read_bytes())['reference']
        run_case(first,'changed-image',{'tee-image-reference':changed})
        for label,extra in [('changed-command',{'tee-cmd':'["/usr/local/bin/python3","-I","-B","/opt/jakh-eval/launcher.py","--changed"]'}),
                            ('changed-environment',{'tee-env-JAKH_ATTACK':'true'}),
                            ('changed-mount',{'tee-mount':'type=tmpfs,source=tmpfs,destination=/opt/jakh-eval'}),
                            ('memory-monitoring',{'tee-monitoring-memory-enable':'true'})]:
            run_case(first,label,extra)
        run_case(first,'approved-after',positive=True)
    elif args.phase=='cleanup':cleanup()


if __name__=='__main__':
    try: main()
    except Exception as error:
        print('STOP:'+str(error) if isinstance(error,RuntimeError) else 'STOP:'+type(error).__name__,flush=True)
        raise SystemExit(1) from None
