"""Prepare disposable operator resources for the two-installation rehearsal."""
import argparse
from datetime import datetime, timezone, timedelta
import json
import socket

from .cloud_host_policy import condition
from .cloud_host_run_scope import HostRunScope, AUDIENCE, ISSUER, REGION, SUBJECT_MAPPING
from .cloud_run_erp_component import OWNER
from .cloud_run_positive_fixture import gcloud, resource
from .host_evidence import AUTHOR, AUTHOR_NUMBER, PROJECT, instant


def verify_owner():
    if (socket.gethostname() == 'instance-20261015-185136'
            or gcloud('config', 'get-value', 'account').stdout.strip() != OWNER):
        raise RuntimeError('expected_simulation_cloud_shell')
    for project, number in ((PROJECT, '973623904233'), (AUTHOR, AUTHOR_NUMBER)):
        row = resource('projects', 'describe', project)
        if row.get('lifecycleState') != 'ACTIVE' or str(row.get('projectNumber')) != number:
            raise RuntimeError('unexpected_test_project')


def prepare_operator(scope, bucket):
    if bucket != 'jakh-quarterly-sim-261121-' + scope.suffix + '-973623904233':
        raise RuntimeError('unexpected_synthetic_storage_bucket')
    args = ['--project='+PROJECT]
    now = datetime.now(timezone.utc)
    expiry = (now + timedelta(hours=2)).isoformat(timespec='seconds').replace('+00:00','Z')
    condition = f"title={scope.instance},expression=request.time < timestamp('{expiry}')"
    compute = resource('compute','instances','list',*args)
    if any(row.get('name') in (scope.instance, scope.instance+'-unapproved') for row in compute):
        raise RuntimeError('already_existing_test_server')
    gcloud('compute','networks','create',scope.instance,'--subnet-mode=custom',*args)
    gcloud('compute','networks','subnets','create',scope.instance,'--network='+scope.instance,'--region='+REGION,
           '--range=10.47.8.0/28','--enable-private-ip-google-access',*args)
    gcloud('artifacts','repositories','create',scope.instance,'--repository-format=docker','--location='+REGION,*args)
    gcloud('storage','buckets','create','gs://'+bucket,'--location='+REGION,'--uniform-bucket-level-access',
           '--public-access-prevention',*args)
    gcloud('iam','service-accounts','create',scope.account.split('@')[0],*args)
    member = '--member=serviceAccount:'+scope.account
    for role in ('roles/confidentialcomputing.workloadUser','roles/logging.logWriter'):
        gcloud('projects','add-iam-policy-binding',PROJECT,member,'--role='+role,'--condition='+condition)
    for role, prefix in (('roles/storage.objectViewer',''),('roles/storage.objectCreator','after/')):
        restriction = condition + (
            f" && resource.name.startsWith('projects/_/buckets/{bucket}/objects/{prefix}')" if prefix else '')
        gcloud('storage','buckets','add-iam-policy-binding','gs://'+bucket,member,
               '--role='+role,'--condition='+restriction,*args)
    # Repository-level time conditions are rejected by Artifact Registry.
    # This dedicated account can read only the one encrypted rehearsal repository.
    gcloud('artifacts','repositories','add-iam-policy-binding',scope.instance,'--location='+REGION,member,
           '--role=roles/artifactregistry.reader','--condition=None',*args)
    print(json.dumps({'operator_resources_prepared':True,'timed_iam_expires_utc':expiry,
                      'repository_reader_removal_required':True,'server_started':False}))


def prepare_provider(scope, config):
    if not instant(scope.started_utc) <= datetime.now(timezone.utc) < instant(scope.deadline_utc):
        raise RuntimeError('signed_cloud_window_unavailable')
    verify_owner()
    args = ['--location=global','--project='+AUTHOR]
    rule = condition(config,digest=scope.digest,instance_name=scope.instance,workload_account=scope.account)
    gcloud('iam','workload-identity-pools','create',scope.ring,'--display-name="Isolated quarterly rehearsal"',*args)
    mapping = ','.join(k+'='+v for k,v in SUBJECT_MAPPING.items())
    gcloud('iam','workload-identity-pools','providers','create-oidc','attestation',
           '--workload-identity-pool='+scope.ring,'--issuer-uri='+ISSUER,'--allowed-audiences='+AUDIENCE,
           '--attribute-mapping='+mapping,'--attribute-condition='+rule,'--disabled',*args)
    print(json.dumps({'author_provider_prepared':True,'provider_disabled':True,'server_started':False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan',type=argparse.FileType())
    parser.add_argument('phase',choices=['check','operator','provider'])
    parameters = parser.parse_args()
    plan = json.load(parameters.plan)
    scope = HostRunScope(**plan['scope'])
    verify_owner()
    if parameters.phase == 'operator':
        prepare_operator(scope,plan['spec']['bucket'])
    elif parameters.phase == 'provider':
        prepare_provider(scope,plan['image_config'])
    else:
        print(json.dumps({'test_project_identity_verified':True,'server_started':False}))


if __name__ == '__main__':
    main()
