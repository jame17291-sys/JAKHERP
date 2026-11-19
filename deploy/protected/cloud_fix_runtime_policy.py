"""Correct the disabled fixture policy's runtime environment, without a VM.

Google launcher adds HOSTNAME and measures process env. All non-environment
guards remain literal, and only this VM's canonical names are allowed. Optional
override fields accept only semantically empty encodings. No image/key grant
changes. Preserve v2 and original policy; prepare a SHA-pinned v3 controller.
"""
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path.home() / 'jakh-protection-fixture-261119/author'
SCRIPT_SHA = '0471eb91a6431730cb848d47cb44f133fdd94764478dbd67b933ffe4bd5b8463'
POLICY_SHA = 'd6f950c97832c90f5c7a341d9aff5b9511e125ba21c43671d5a6e217d1c17a10'


def main():
    script = ROOT / 'run-positive-v2.py'
    policy_path = ROOT / 'fixture-policy.cel'
    if script.is_symlink() or policy_path.is_symlink():
        raise SystemExit('STOP: unexpected symbolic link.')
    source = script.read_text()
    template = policy_path.read_text()
    if hashlib.sha256(source.encode()).hexdigest() != SCRIPT_SHA:
        raise SystemExit('STOP: v2 launcher fingerprint mismatch.')
    if hashlib.sha256(template.encode()).hexdigest() != POLICY_SHA:
        raise SystemExit('STOP: original policy fingerprint mismatch.')
    runner = runpy.run_path(str(script))
    current = runner['provider']()
    if (current.get('disabled') is not True
            or current.get('attributeCondition') != template.replace('NOT-ENROLLED', '993658184651725390')):
        raise SystemExit('STOP: current disabled policy differs from the last test.')
    if runner['resource']('compute', 'instances', 'list', '--project=jakh-protection-test-261119'):
        raise SystemExit('STOP: a server exists; no policy changed.')
    matches = list(re.finditer(r'assertion\.submods\.container\.env == (\{[^{}]*\})(?= &&)', template))
    if len(matches) != 1:
        raise SystemExit('STOP: unexpected environment clause.')
    match = matches[0]
    environment = json.loads(match.group(1))
    allowed = {'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256'}
    if (not set(environment) <= allowed or environment.get('PYTHON_VERSION') != '3.12.14'):
        raise SystemExit('STOP: unexpected base environment.')
    name = 'jakh-protection-fixture'
    profiles = [{**environment, 'HOSTNAME': hostname} for hostname in (
        name, name+'.c.jakh-protection-test-261119.internal',
        name+'.us-central1-c.c.jakh-protection-test-261119.internal')]
    replacement = 'assertion.submods.container.env in ' + json.dumps(profiles, sort_keys=True)
    updated = template[:match.start()] + replacement + template[match.end():]
    for field, empty in [('cmd_override', '[]'), ('env_override', '{}')]:
        claim = 'assertion.submods.container.' + field
        old = claim + ' == ' + empty
        if updated.count(old) != 1:
            raise SystemExit('STOP: unexpected override clause.')
        updated = updated.replace(old, '(!has('+claim+') || '+claim+' == null || '+old+')')
    if len(updated) > 4096 or updated.count('NOT-ENROLLED') != 1:
        raise SystemExit('STOP: unexpected policy size or enrollment state.')
    policy_sha = hashlib.sha256(updated.encode()).hexdigest()
    needle = "POLICY_SHA = '" + POLICY_SHA + "'"
    if source.count(needle) != 1:
        raise SystemExit('STOP: unexpected controller policy pin.')
    new_source = source.replace(needle, "POLICY_SHA = '"+policy_sha+"'")
    compile(new_source, 'run-positive-v3.py', 'exec')
    files = [(ROOT/'fixture-policy-before-hostname.cel', template),
             (ROOT/'fixture-policy-v3.cel', updated),
             (ROOT/'run-positive-v3.py', new_source)]
    for path, data in files:
        if path.is_symlink() or (path.exists() and path.read_text() != data):
            raise SystemExit('STOP: existing repair file differs; nothing overwritten.')
    for path, data in files:
        if not path.exists():
            with path.open('x') as stream:
                stream.write(data)
            path.chmod(0o600)
    confirmed = runner['update_provider'](updated, disabled=True)
    if confirmed.get('disabled') is not True or confirmed.get('attributeCondition') != updated:
        raise SystemExit('STOP: disabled policy confirmation failed.')
    policy_path.write_text(updated)
    print('Corrected policy accepted by Google; verification remains disabled.')
    print('Policy fingerprint:', policy_sha)
    print('V3 launcher fingerprint:', hashlib.sha256(new_source.encode()).hexdigest())
    print('No server started. Image and key permissions were not changed.')


if __name__ == '__main__':
    main()
