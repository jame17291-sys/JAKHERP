"""Exact test-project TDX authorization for the measured serving images."""
import json
import re

from .cloud_fixture_policy import with_empty_override_encodings
from .host_image_settings import LABELS
from .prepare_serving import ARGV

PROJECT = 'jakh-protection-test-261119'


def condition(config, digests, instances):
    if (config.get('User') != '65532:65532' or config.get('Entrypoint') != ARGV
            or config.get('Cmd') not in (None, []) or config.get('WorkingDir') != '/opt/jakh-serving'
            or config.get('Volumes') or config.get('ExposedPorts') != {'8443/tcp': {}}
            or {k: v for k, v in (config.get('Labels') or {}).items() if k.startswith('tee.launch_policy.')} != LABELS):
        raise ValueError('unexpected_serving_image_configuration')
    if (not 1 <= len(digests) <= 2 or any(not re.fullmatch(r'sha256:[0-9a-f]{64}', d) for d in digests)
            or len(instances) != 2):
        raise ValueError('explicit_serving_images_and_two_instances_required')
    environment = {}
    for item in config.get('Env', []):
        name, sep, value = item.partition('=')
        if not sep or name in environment or name not in {'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256'}:
            raise ValueError('unexpected_serving_environment')
        environment[name] = value
    if environment.get('PYTHON_VERSION') != '3.12.14' or not environment.get('PATH'):
        raise ValueError('unexpected_serving_base')
    claims = {'swname': 'CONFIDENTIAL_SPACE', 'dbgstat': 'disabled-since-boot', 'secboot': True,
        'hwmodel': 'GCP_INTEL_TDX', 'swversion': ['261100'], 'submods.gce.project_id': PROJECT,
        'submods.gce.project_number': '973623904233', 'submods.gce.zone': 'us-central1-c',
        'submods.container.args': ARGV, 'submods.container.cmd_override': [],
        'submods.container.env_override': {}, 'submods.container.restart_policy': 'Never',
        'submods.confidential_space.monitoring_enabled': {'memory': False}}
    parts = ['assertion.' + name + ' == ' + json.dumps(value, sort_keys=True) for name, value in claims.items()]
    parts.append('assertion.submods.container.image_digest in ' + json.dumps(sorted(digests)))
    pairs, hostnames = [], []
    for row in instances:
        if (set(row) != {'name', 'id', 'account'}
                or not re.fullmatch(r'jakh-erp-eval-[a-z0-9-]{1,35}', row['name'])
                or not re.fullmatch(r'[1-9][0-9]{0,24}', row['id'])
                or not re.fullmatch(r'erp-eval-[a-z0-9-]{1,20}@' + re.escape(PROJECT) + r'\.iam\.gserviceaccount\.com', row['account'])):
            raise ValueError('exact_serving_instance_identity_required')
        pairs.append('(' + ' && '.join('assertion.' + k + ' == ' + json.dumps(v) for k, v in (
            ('submods.gce.instance_id', row['id']), ('submods.gce.instance_name', row['name']),
            ('google_service_accounts', [row['account']]))) + ')')
        hostnames.extend([row['name'], row['name'] + '.c.' + PROJECT + '.internal',
                          row['name'] + '.us-central1-c.c.' + PROJECT + '.internal'])
    if len({row['id'] for row in instances}) != 2 or len({row['account'] for row in instances}) != 2:
        raise ValueError('independent_serving_identities_required')
    parts.append('(' + ' || '.join(pairs) + ')')
    env = 'assertion.submods.container.env'
    parts.append(env + '.size() == ' + str(len(environment) + 1))
    parts.extend(env + '[' + json.dumps(k) + '] == ' + json.dumps(v) for k, v in environment.items())
    parts.append(env + '["HOSTNAME"] in ' + json.dumps(hostnames))
    parts.extend(["'USABLE' in assertion.submods.confidential_space.support_attributes",
                  "'STABLE' in assertion.submods.confidential_space.support_attributes",
                  "!('EXPERIMENTAL' in assertion.submods.confidential_space.support_attributes)"])
    result = with_empty_override_encodings(' && '.join(parts))
    if len(result) > 4096:
        raise ValueError('serving_policy_too_large')
    return result
