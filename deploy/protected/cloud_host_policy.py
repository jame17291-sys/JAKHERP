"""Build the exact author-side policy for one disposable component-test VM."""

import json
import re

from .cloud_fixture_policy import with_empty_override_encodings, with_runtime_hostnames
from .host_evidence import PROJECT, ZONE
from .host_image_settings import ARGV, LABELS

ENVIRONMENT_KEYS = {'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256'}


def condition(config, *, digest, instance_name, workload_account, instance_id=None):
    """Use a disabled provider until the exact newly created VM ID is known.

    The returned condition grants nothing on its own. The caller must verify the
    approved image digest and instance settings independently before enabling it.
    """
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', digest):
        raise ValueError('exact_image_manifest_digest_required')
    if not re.fullmatch(r'jakh-erp-eval-[a-z0-9-]{1,35}', instance_name):
        raise ValueError('internal_test_instance_name_required')
    if not re.fullmatch(r'erp-eval-[a-z0-9-]{1,20}@' + re.escape(PROJECT) + r'\.iam\.gserviceaccount\.com', workload_account):
        raise ValueError('dedicated_test_workload_account_required')
    if instance_id is not None and not re.fullmatch(r'[1-9][0-9]{0,24}', instance_id):
        raise ValueError('exact_compute_instance_id_required')
    if (config.get('User') != '65532:65532' or config.get('Entrypoint') != ARGV
        or config.get('Cmd') not in (None, []) or config.get('WorkingDir') != '/opt/jakh-eval'
        or config.get('Volumes') or config.get('ExposedPorts')):
        raise ValueError('unexpected_component_image_configuration')
    labels = config.get('Labels') or {}
    if {k: v for k, v in labels.items() if k.startswith('tee.launch_policy.')} != LABELS:
        raise ValueError('unexpected_component_launch_labels')
    environment = {}
    for entry in config.get('Env', []):
        name, separator, value = entry.partition('=')
        if not separator or name in environment or name not in ENVIRONMENT_KEYS:
            raise ValueError('unexpected_component_image_environment')
        environment[name] = value
    if environment.get('PYTHON_VERSION') != '3.12.14' or not environment.get('PATH'):
        raise ValueError('unexpected_component_base_image')

    claims = {
        'swname': 'CONFIDENTIAL_SPACE', 'dbgstat': 'disabled-since-boot',
        'secboot': True, 'hwmodel': 'GCP_INTEL_TDX', 'swversion': ['261100'],
        'google_service_accounts': [workload_account],
        'submods.gce.project_id': PROJECT, 'submods.gce.project_number': '973623904233',
        'submods.gce.instance_id': instance_id if instance_id is not None else 'NOT-ENROLLED',
        'submods.gce.instance_name': instance_name, 'submods.gce.zone': ZONE,
        'submods.container.image_digest': digest, 'submods.container.args': ARGV,
        'submods.container.env': environment, 'submods.container.cmd_override': [],
        'submods.container.env_override': {}, 'submods.container.restart_policy': 'Never',
        'submods.confidential_space.monitoring_enabled': {'memory': False},
    }
    predicates = [f'assertion.{name} == {json.dumps(value, sort_keys=True)}' for name, value in claims.items()]
    predicates += [
        "'USABLE' in assertion.submods.confidential_space.support_attributes",
        "'STABLE' in assertion.submods.confidential_space.support_attributes",
        "!('EXPERIMENTAL' in assertion.submods.confidential_space.support_attributes)",
    ]
    return with_empty_override_encodings(with_runtime_hostnames(' && '.join(predicates), instance_name))
