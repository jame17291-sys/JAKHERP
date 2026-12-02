"""Upgrade two disposable copies of the stopped, marked quarterly fixtures.

Usage: native-python tests/rehearse_r47_wps.py --fixture-work PRIVATE_FIXTURE_WORK
The fixture work must contain the reviewed quarterly runner and its accepted
synthetic-only receipt. No HTTP server, cloud service or live database is used.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--fixture-work', type=Path, required=True)
args = parser.parse_args()
runner = runpy.run_path(str(args.fixture_work/'verify-two-installation-quarterly-rollout.py'))
receipt = json.loads((runner['ROOT']/'receipt.json').read_text())
assert receipt['synthetic_only'] and receipt['passed'] and receipt['test_processes_stopped']
os.umask(0o077)
os.environ['DYLD_LIBRARY_PATH'] = str(runner['PG']/'lib')
root = Path(tempfile.mkdtemp(prefix='r47-wps-synthetic-', dir=args.fixture_work))
source = Path(__file__).resolve().parents[1]
fingerprint = hashlib.sha256()
for path in sorted((source/'addons').rglob('*')):
    if path.is_file() and '__pycache__' not in path.parts:
        fingerprint.update(str(path.relative_to(source)).encode()+b'\0'+path.read_bytes())
_, base, _, modules = runner['release_info']()
candidate = ('R47-WPS-candidate', 'sha256:'+fingerprint.hexdigest(), base[2], base[3],
             (base[4][0], source/'addons'), runner['source_versions'](source/'addons'))
upgrades = sorted(name for name, version in candidate[5].items() if base[5].get(name) != version)
assert set(upgrades) <= {'jakh_resources', 'jakh_mcp'}
results = []
for tenant in ('quarterly-pilot', 'quarterly-second'):
    # Names come from the accepted receipt, not arbitrary external destinations.
    storage = root/tenant
    runner['copy_storage'](runner['ROOT']/tenant, storage)
    instance = runner['Instance']('wps-'+tenant, storage, *runner['lookup_ports']()[:2], base)
    try:
        print('Checking synthetic installation: '+tenant, flush=True)
        instance.start_database()
        marker = instance.seed(base)
        columns, previous = instance.check(base, marker, modules)
        instance.run('wps-module-upgrade', candidate, '-u', ','.join(upgrades), '--stop-after-init')
        _, updated = instance.check(candidate, marker, modules, columns)
        assert previous == updated
        result = instance.run('wps-native-checks', candidate,
                              code=(source/'tests/native_r47_wps_cases.py').read_text(), shell=True)
        assert 'R47_WPS_NATIVE_PASSED' in result
        results.append({'installation':tenant, 'passed':True, 'business_changes_rolled_back':True,
                        'database_and_attachment_preserved':True})
    finally:
        instance.stop()
    assert instance.pg('status').returncode == 3
evidence = {'synthetic_only':True, 'addons_sha256':fingerprint.hexdigest(), 'installations':results,
            'test_processes_stopped':True, 'live_demo_contacted':False,
            'provider_contacted':False, 'production_wps_accepted':False}
(root/'receipt.json').write_text(json.dumps(evidence, indent=2)+'\n')
print(json.dumps(dict(evidence, private_receipt=str(root/'receipt.json')), indent=2))
