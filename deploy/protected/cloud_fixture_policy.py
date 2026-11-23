"""Exact native WIF policy for the one public fixture, not general ERP enrollment."""
import json
import re

DIGEST = 'sha256:9b2c07a61cf60ff5097bf8bf1f4024b6477e1aae2464d9fb902b9c23a3ed9686'
ARGV = ['/usr/local/bin/python3', '-I', '-B', '/opt/protection/launcher.py']
SERVICE_ACCOUNT = 'fixture-workload@jakh-protection-test-261119.iam.gserviceaccount.com'


def with_runtime_hostnames(condition,hostname='jakh-protection-fixture'):
    """Account for Google's measured HOSTNAME without accepting arbitrary env.

    Google go-tpm-tools launcher/container_spec.go appends HOSTNAME=os.Hostname()
    and container_runner.go measures the complete process environment. Permit
    only the fixed test VM's short/global/zonal names; every other key/value and
    all non-environment clauses remain exact. This is not a wildcard exception.
    """
    matches = list(re.finditer(r'assertion\.submods\.container\.env == (\{[^{}]*\})(?= &&)', condition))
    if len(matches) != 1:
        raise ValueError('unexpected_environment_clause')
    match = matches[0]
    environment = json.loads(match.group(1))
    if (not isinstance(environment, dict) or not environment
            or not set(environment) <= {'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256'}
            or environment.get('PYTHON_VERSION') != '3.12.14'):
        raise ValueError('unexpected_image_environment')
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,61}[a-z0-9]',hostname):
        raise ValueError('unexpected_instance_hostname')
    profiles = [{**environment, 'HOSTNAME': value} for value in (
        hostname,
        hostname + '.c.jakh-protection-test-261119.internal',
        hostname + '.us-central1-c.c.jakh-protection-test-261119.internal')]
    replacement = 'assertion.submods.container.env in ' + json.dumps(profiles, sort_keys=True)
    result = condition[:match.start()] + replacement + condition[match.end():]
    if len(result) > 4096:
        raise ValueError('unexpected_fixture_policy_size')
    return result


def with_empty_override_encodings(condition):
    """No override means absent/null/empty; nonempty values always stay denied.

    Effective argv/environment are independently pinned, and the image's launch
    labels forbid operator overrides. This normalizes only semantically empty
    optional fields; it never ignores effective settings or accepts an override.
    """
    for field, empty in [('cmd_override', '[]'), ('env_override', '{}')]:
        claim = 'assertion.submods.container.' + field
        original = claim + ' == ' + empty
        if condition.count(original) != 1:
            raise ValueError('unexpected_override_clause')
        condition = condition.replace(original, '(!has(' + claim + ') || '
            + claim + ' == null || ' + original + ')')
    if len(condition) > 4096:
        raise ValueError('unexpected_fixture_policy_size')
    return condition


def make_condition(config):
    if (config.get('User') != '65532:65532' or config.get('Entrypoint') != ARGV
            or config.get('Cmd', []) != []):
        raise ValueError('unexpected_fixture_config')
    environment = {}
    for entry in config.get('Env', []):
        name, sep, value = entry.partition('=')
        if (not sep or name in environment or name not in {
                'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256'}):
            raise ValueError('unexpected_fixture_environment')
        environment[name] = value
    if environment.get('PYTHON_VERSION') != '3.12.14' or not environment.get('PATH'):
        raise ValueError('unexpected_fixture_base')
    equal = [
        ('swname', 'CONFIDENTIAL_SPACE'), ('dbgstat', 'disabled-since-boot'),
        ('secboot', True), ('hwmodel', 'GCP_INTEL_TDX'), ('swversion', ['261100']),
        ('google_service_accounts', [SERVICE_ACCOUNT]),
        ('submods.gce.project_id', 'jakh-protection-test-261119'),
        ('submods.gce.project_number', '973623904233'),
        ('submods.gce.instance_id', 'NOT-ENROLLED'),
        ('submods.gce.instance_name', 'jakh-protection-fixture'),
        ('submods.gce.zone', 'us-central1-c'),
        ('submods.container.image_digest', DIGEST),
        ('submods.container.args', ARGV), ('submods.container.env', environment),
        ('submods.container.cmd_override', []), ('submods.container.env_override', {}),
        ('submods.container.restart_policy', 'Never'),
        ('submods.confidential_space.monitoring_enabled', {'memory': False}),
    ]
    clauses = ['assertion.'+field+' == '+json.dumps(value, sort_keys=True)
               for field, value in equal]
    clauses += ["'USABLE' in assertion.submods.confidential_space.support_attributes",
                "'STABLE' in assertion.submods.confidential_space.support_attributes",
                "!('EXPERIMENTAL' in assertion.submods.confidential_space.support_attributes)"]
    condition = ' && '.join(clauses)
    if len(condition) > 4096 or condition.count('NOT-ENROLLED') != 1:
        raise ValueError('unexpected_fixture_policy_size')
    return with_empty_override_encodings(with_runtime_hostnames(condition))
