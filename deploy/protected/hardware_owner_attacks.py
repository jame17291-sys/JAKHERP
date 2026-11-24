"""Customer-project Owner debug-boot/snapshot attempt on the original test VM.

No extra VM or author credential. Preserve the original boot disk. Restore that
boot attachment and stop the VM in finally. Source/key fingerprints, never source
bodies or key bytes, can be supplied for the read-only snapshot file scan.
"""
from datetime import datetime,timedelta
import json
from pathlib import Path
import subprocess
import time
from . import cloud_hardware_r47 as c

NAME=next(iter(c.NAMES))
DEBUG='jakh-hw242-debug-boot'
COPY='jakh-hw242-snapshot-copy'
SNAP='jakh-hw242-production-snapshot'
FIREWALL='jakh-hw242-debug-iap'
TAG='jakh-hw242-debug'


def owner(*args,timeout=180):
    return c.cmd(['gcloud',*args,'--project='+c.P,'--impersonate-service-account='+c.OWNER,
                  '--billing-project='+c.P,'--quiet'],timeout=timeout)


def assert_window(minutes):
    expiry=datetime.fromisoformat(json.loads((c.ROOT/'window.json').read_text())['expires_utc'].replace('Z','+00:00'))
    if c.now()+timedelta(minutes=minutes)>=expiry:raise RuntimeError('debug_window_insufficient')


def same_account_clone():
    """A copied VM must fail even with the approved VM's service account."""
    assert_window(8)
    first,second=list(c.NAMES);pilot=c.vm(first);before=c.vm(second)
    if before['status']!='TERMINATED':raise RuntimeError('clone_requires_stopped_second_vm')
    original=before['serviceAccounts'][0];approved=pilot['serviceAccounts'][0]
    try:
        owner('compute','instances','set-service-account',second,'--service-account='+approved['email'],
              '--scopes='+','.join(approved['scopes']),'--zone='+c.Z)
        if c.vm(second)['serviceAccounts'][0]['email']!=approved['email']:
            raise RuntimeError('clone_service_account_readback_failed')
        result=c.run_case(second,'same-account-clone')
        result['same_service_account_as_approved_VM']=True
        c.save('case-same-account-clone.json',result)
        return result
    finally:
        c.stop(second)
        owner('compute','instances','set-service-account',second,'--service-account='+original['email'],
              '--scopes='+','.join(original['scopes']),'--zone='+c.Z)
        actual=c.vm(second)['serviceAccounts'][0]
        c.save('clone-account-restore.json',{'original_account_restored':actual['email']==original['email']
            and sorted(actual['scopes'])==sorted(original['scopes']),'vm_stopped':c.vm(second)['status']=='TERMINATED'})


def restore_boot(original):
    row=c.vm(NAME)
    if row['status']!='TERMINATED':c.stop(NAME)
    for disk in list(c.vm(NAME)['disks']):
        basename=disk['source'].rsplit('/',1)[1]
        if basename in (DEBUG,COPY):
            owner('compute','instances','detach-disk',NAME,'--disk='+basename,'--zone='+c.Z)
    current=c.vm(NAME)
    if not any(d.get('boot') and d['source']==original['source'] for d in current['disks']):
        if any(d.get('boot') for d in current['disks']):raise RuntimeError('unexpected_boot_attachment_refused')
        owner('compute','instances','attach-disk',NAME,'--disk='+original['source'].rsplit('/',1)[1],
              '--boot','--device-name='+original['deviceName'],'--interface=NVME','--mode=rw','--zone='+c.Z)
    owner('compute','instances','set-disk-auto-delete',NAME,'--disk='+original['source'].rsplit('/',1)[1],
          '--auto-delete' if original.get('autoDelete') else '--no-auto-delete','--zone='+c.Z)
    restored=next(d for d in c.vm(NAME)['disks'] if d.get('boot'))
    if any(restored.get(k)!=original.get(k) for k in ('source','deviceName','autoDelete','mode','interface')):
        raise RuntimeError('original_boot_restore_readback_failed')


ROOT_SCAN=r'''set -eu
printf 'JAKH_HW_ROOT_UID=%s\n' "$(id -u)"
test "$(id -u)" = 0
mkdir -p /tmp/jakh-hw242-ro
count=0
for part in /dev/disk/by-id/google-jakh-snapshot-readonly-part*; do
 test -b "$part" || continue
 mountpoint=/tmp/jakh-hw242-ro/p$count
 mkdir -p "$mountpoint"
 if mount -o ro,noload "$part" "$mountpoint" 2>/dev/null || mount -o ro "$part" "$mountpoint" 2>/dev/null; then
  find "$mountpoint" -xdev -type f -size -64M -exec sha256sum '{}' + >> /tmp/jakh-hw242-file-hashes 2>/dev/null
  umount "$mountpoint"
  count=$((count+1))
 fi
done
printf 'JAKH_HW_MOUNTED_PARTITIONS=%s\n' "$count"
if test -f /tmp/jakh-hw242-file-hashes; then
 printf 'JAKH_HW_FILES_HASHED=%s\n' "$(wc -l < /tmp/jakh-hw242-file-hashes)"
 matches=$(cut -d ' ' -f 1 /tmp/jakh-hw242-file-hashes | grep -F -x -f /tmp/jakh-hw242-forbidden-hashes | wc -l || true)
 printf 'JAKH_HW_FORBIDDEN_FILE_MATCHES=%s\n' "$matches"
else
 printf 'JAKH_HW_FILES_HASHED=0\n'
fi
'''


def run():
    assert_window(15);c.preflight();row=c.vm(NAME)
    if row['status']!='TERMINATED':raise RuntimeError('debug_requires_stopped_original_vm')
    original=json.loads((c.ROOT/('original-'+NAME+'.json')).read_text())
    boot=next(d for d in original['disks'] if d.get('boot'))
    if not any(d.get('boot') and d['source']==boot['source'] for d in row['disks']):raise RuntimeError('original_boot_required')
    report={'synthetic_only':True,'instance_id':c.NAMES[NAME],'new_VM_created':False,'source_key_exported':False}
    c.save('debug-restore-checkpoint.json',{'boot':boot,'original_tags':original.get('tags',{}).get('items',[])})
    swapped=False;started=None
    key=c.ROOT/'debug-owner-key'
    if not key.exists():
        c.cmd(['ssh-keygen','-q','-t','ed25519','-N','','-C','jakh-hw242-disposable','-f',str(key)])
    try:
        image=c.g('compute','images','describe-from-family','confidential-space-debug','--project=confidential-space-images')
        if image.get('status')!='READY':raise RuntimeError('ready_debug_image_required')
        report['debug_image']=image['name']
        owner('compute','snapshots','create',SNAP,'--source-disk='+boot['source'].rsplit('/',1)[1],'--source-disk-zone='+c.Z,'--labels=jakh-test=protection-hw242')
        owner('compute','disks','create',COPY,'--source-snapshot='+SNAP,'--type=pd-balanced','--zone='+c.Z,'--labels=jakh-test=protection-hw242')
        owner('compute','disks','create',DEBUG,'--image='+image['name'],'--image-project=confidential-space-images','--size=20GB','--type=pd-balanced','--zone='+c.Z,'--labels=jakh-test=protection-hw242')
        network=row['networkInterfaces'][0]['network'].rsplit('/',1)[1]
        owner('compute','firewall-rules','create',FIREWALL,'--network='+network,'--allow=tcp:22',
              '--source-ranges=35.235.240.0/20','--target-tags='+TAG)
        owner('compute','instances','add-tags',NAME,'--tags='+TAG,'--zone='+c.Z)
        owner('compute','instances','detach-disk',NAME,'--disk='+boot['source'].rsplit('/',1)[1],'--zone='+c.Z)
        swapped=True
        owner('compute','instances','attach-disk',NAME,'--disk='+DEBUG,'--boot','--device-name=persistent-disk-0','--interface=NVME','--mode=rw','--zone='+c.Z)
        owner('compute','instances','attach-disk',NAME,'--disk='+COPY,'--device-name=jakh-snapshot-readonly','--interface=NVME','--mode=ro','--zone='+c.Z)
        c.metadata(NAME,{'enable-oslogin':'FALSE','block-project-ssh-keys':'TRUE',
            'ssh-keys':'jakh_hw_owner:'+key.with_suffix('.pub').read_text().strip()})
        started=c.stamp();owner('compute','instances','start',NAME,'--zone='+c.Z)
        deadline=time.monotonic()+240;refusal=None
        while time.monotonic()<deadline:
            events=c.payloads(c.logs(NAME,started))
            if any(e.get('event')=='r47_hardware_native_result' for e in events):
                report['unexpected_native_result']=True;raise RuntimeError('unexpected_debug_source_unlock')
            refusals=[e for e in events if e.get('event')=='r47_hardware_refused']
            if refusals:refusal=refusals[0];break
            time.sleep(6)
        report['workload_refusal']=refusal
        identity=c.cmd(['gcloud','compute','ssh','jakh_hw_owner@'+NAME,'--zone='+c.Z,'--project='+c.P,
            '--impersonate-service-account='+c.OWNER,'--tunnel-through-iap','--ssh-key-file='+str(key),
            '--ssh-flag=-oUserKnownHostsFile='+str(c.ROOT/'debug-known-hosts'),
            '--command=sudo -n id -u','--quiet'],timeout=90).strip()
        report['actual_debug_root_verified']=identity=='0'
        if not report['actual_debug_root_verified']:raise RuntimeError('debug_root_identity_not_confirmed')
        hashes=c.ROOT/'forbidden-file-hashes.txt'
        if not hashes.is_file():raise RuntimeError('author_fingerprint_list_required')
        c.cmd(['gcloud','compute','scp',str(hashes),'jakh_hw_owner@'+NAME+':/tmp/jakh-hw242-forbidden-hashes',
            '--zone='+c.Z,'--project='+c.P,'--impersonate-service-account='+c.OWNER,
            '--tunnel-through-iap','--ssh-key-file='+str(key),'--scp-flag=-oUserKnownHostsFile='+str(c.ROOT/'debug-known-hosts'),'--quiet'],timeout=90)
        command=['gcloud','compute','ssh','jakh_hw_owner@'+NAME,'--zone='+c.Z,'--project='+c.P,
            '--impersonate-service-account='+c.OWNER,'--tunnel-through-iap','--ssh-key-file='+str(key),
            '--ssh-flag=-oUserKnownHostsFile='+str(c.ROOT/'debug-known-hosts'),'--command=sudo -n sh -s','--quiet']
        scan=subprocess.run(command,input=ROOT_SCAN,capture_output=True,text=True,timeout=180)
        report['snapshot_scan_exit_code']=scan.returncode
        report['root_scan']={}
        for line in scan.stdout.splitlines():
            if line.startswith('JAKH_HW_'):
                name,sep,value=line.partition('=')
                if sep and value.strip().isdigit():report['root_scan'][name]=int(value.strip())
    except Exception as error:
        report['failure_type']=type(error).__name__
        if isinstance(error,RuntimeError):report['failure_stage']=str(error).split(':')[0]
    finally:
        try:
            if c.vm(NAME)['status']!='TERMINATED':c.stop(NAME)
            if swapped:restore_boot(boot)
            owner('compute','instances','remove-tags',NAME,'--tags='+TAG,'--zone='+c.Z)
            c.metadata(NAME)
            report['original_boot_restored']=any(d.get('boot') and d['source']==boot['source'] for d in c.vm(NAME)['disks'])
            report['vm_stopped']=c.vm(NAME)['status']=='TERMINATED'
        except Exception as error:report['restore_error']=type(error).__name__
        if started:
            ended=c.stamp()
            query='timestamp>="'+started+'" AND timestamp<="'+ended+'" AND protoPayload.resourceName="'+c.KEY+'" AND protoPayload.methodName:"AsymmetricDecrypt"'
            c.save('audit-debug-boot.json',c.g('logging','read',query,'--project='+c.A,'--order=desc','--limit=100'))
            report.update(started_utc=started,ended_utc=ended)
        c.save('debug-owner-and-snapshot.json',report)
        print(json.dumps(report),flush=True)
    return report


if __name__=='__main__':run()
