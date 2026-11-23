"""Read-only prerequisite check for a NEW actual-code hosting-owner evaluation.

Creates no resources, enables no APIs, changes no IAM, and never prints tokens,
billing identifiers, policies or arbitrary cloud error responses.
"""
import json
import socket
import subprocess

PROJECT='jakh-protection-test-261119'
AUTHOR='jakh-protection-keys-261119'


def cloud(*args):
    result=subprocess.run(['gcloud',*args,'--format=json','--quiet'],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=60)
    if result.returncode:
        raise RuntimeError('read_only_cloud_check_failed: '+' '.join(args[:2]))
    return json.loads(result.stdout)


def main():
    if socket.gethostname()=='instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    report={'read_only':True,'new_resources_created':False,'new_charges_started_by_check':False,
            'customer_erp_accepted':False,'projects':{}}
    for project,number in ((PROJECT,'973623904233'),(AUTHOR,'862604638262')):
        value=cloud('projects','describe',project)
        if str(value.get('projectNumber'))!=number or value.get('lifecycleState')!='ACTIVE':
            raise RuntimeError('Unexpected test-project identity or state.')
        billing=cloud('billing','projects','describe',project)
        report['projects'][project]={'identity_verified':True,'billing_enabled':billing.get('billingEnabled') is True}
    instances=cloud('compute','instances','list','--project='+PROJECT)
    disks=cloud('compute','disks','list','--project='+PROJECT)
    report['test_project_instances']=[{'name':row['name'],'status':row['status']} for row in instances]
    report['test_project_disks']=[{'name':row['name'],'size_gb':row.get('sizeGb')} for row in disks]
    image=cloud('compute','images','describe-from-family','confidential-space','--project=confidential-space-images')
    report['production_confidential_space_image']={k:image.get(k) for k in ('name','id','status')}
    region=cloud('compute','regions','describe','us-central1','--project='+PROJECT)
    report['c3_cpu_quota']=[{k:q.get(k) for k in ('metric','limit','usage')}
        for q in region.get('quotas',[]) if q.get('metric')=='C3_CPUS']
    # Old key belongs to the retired dummy test. Observe only; never restore,
    # enable, rotate, reuse or reschedule its destruction for this new test.
    retired=cloud('kms','keys','versions','describe','1','--key=fixture',
        '--keyring=jakh-protection','--location=global','--project='+AUTHOR)
    report['retired_dummy_key']={k:retired.get(k) for k in ('state','destroyTime')}
    docker=subprocess.run(['docker','version','--format','{{.Server.Version}}'],
        capture_output=True,text=True,timeout=30)
    report['docker_ready']=docker.returncode==0
    report['empty_compute_inventory']=not instances and not disks
    report['ready_for_next_preparation_step']=(report['docker_ready'] and report['empty_compute_inventory']
        and all(row['billing_enabled'] for row in report['projects'].values()))
    print(json.dumps(report,indent=2),flush=True)
    print('No VM started. Do not rerun the retired dummy-test launchers.',flush=True)


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        # Fixed family names above may be printed; Google response bodies may not.
        message=str(error) if isinstance(error,RuntimeError) else type(error).__name__
        print('STOP: '+message,flush=True)
        raise SystemExit(1)
