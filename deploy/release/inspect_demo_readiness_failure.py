"""Read the exact R30 operations-example rehearsal failure; do not retry maintenance."""
import json
import configparser
import os
from pathlib import Path
import pwd
import re
import socket
import shutil
import subprocess

FOLDER = 'public-r30-live-05deb0c32637'
LOG = 'operation-ebb45aee4bba40debe51263105963b2b.private.log'
SOURCE = '8b845fa888dc5222f65533358b309f7fbff3dd97'
SAFE_MESSAGES = {
    'permission denied for schema public',
    'The demo charge may include only the newly created project timesheet.',
    'Measured timesheet source/amount did not reconcile.',
    'Native stock movements require completed source and return evidence.',
    'The retained fictional project-manager employee is required.',
    'The retained fictional presenter employee is required.',
    'The installed annual-leave type is required.',
    'A real retained store is required.',
    'A configured material purchase expense account is required.',
    'Broad native form coverage required',
    'Window action missing browser views',
    'Use the normal platform owner for the selected demo company.',
    'This completion applies only to the retained marked sales demo.',
    'Stop HTTP, cron and all other database clients first.',
    'Saved demo completion differs; inspect rather than recreate or overwrite it.',
    'Sample provenance differs; inspect instead of reseeding.',
    'Native activity completion produced no report evidence.',
    'Existing account identity, credentials or company access changed.',
    'Demo feature flags changed access to protected business models.',
    'Existing posted accounting or project-control facts changed.',
    'Offline preparation queued mail; transaction must roll back.',
}


def summarize(text):
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line == 'Traceback (most recent call last):']
    tail = lines[starts[max(0, len(starts)-3)]:] if starts else lines[-80:]
    frames = []
    errors = []
    for line in tail:
        frame = re.match(r'^\s*File "([^"]+)", line (\d+), in ([A-Za-z_<>][A-Za-z0-9_<>.]*)$', line)
        if frame:
            frames.append({'file': Path(frame[1]).name, 'line': int(frame[2]), 'function': frame[3]})
        error = re.match(r'^([A-Za-z_][\w.]*(?:Error|Exception)|AssertionError|StopIteration|psycopg2\.errors\.[A-Za-z_][A-Za-z0-9_]*)(?::\s*(.*))?$', line)
        if error:
            kind, message = error[1].rsplit('.', 1)[-1], error[2] or ''
            safe = None
            if message in SAFE_MESSAGES:
                safe = message
            elif re.fullmatch(r"External ID not found in the system: (?:base|web|mail|product|project|stock)\.[A-Za-z_][A-Za-z0-9_]*", message):
                safe = message
            elif re.fullmatch(r"No module named '[A-Za-z_][A-Za-z0-9_.]*'", message):
                safe = message
            elif match := re.match(r"cannot import name '([A-Za-z_][A-Za-z0-9_]*)' from '([A-Za-z_][A-Za-z0-9_.]*)'", message):
                safe = 'Cannot import software symbol %s from %s' % match.groups()
            elif re.fullmatch(r"'[A-Za-z_][A-Za-z0-9_.]*' object has no attribute '[A-Za-z_][A-Za-z0-9_]*'", message):
                safe = message
            errors.append({'type': kind, 'reason': safe or 'Message withheld; software frames reported without record values'})
    return {'traceback_found': bool(starts), 'exceptions': errors[-3:], 'software_frames': frames[-18:],
            'raw_log_or_record_values_printed': False}


def main():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases' / FOLDER
    if root.is_symlink() or root.resolve() != root or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private release folder required')
    state = json.loads((root / 'state.private.json').read_text())
    if (state.get('source') != SOURCE or state.get('committed') or state.get('database_changed')
            or state.get('original_stopped') or state.get('parent_app') not in ('jakh-demo-r29-live',)):
        raise RuntimeError('Recorded failure differs; inspect its existing job before any retry')
    path = root / LOG
    if path.is_symlink() or path.stat().st_size > 4_000_000:
        raise RuntimeError('Ordinary bounded diagnostic log required')
    result = summarize(path.read_text(errors='replace'))
    clone=root/'sandbox'
    image_check=subprocess.run(['docker','image','inspect',state['image']],capture_output=True,text=True,timeout=30)
    result['retained_rehearsal']={
        'postgres_directory_present':(clone/'pg').is_dir(),
        'application_data_directory_present':(clone/'data').is_dir(),
        'configuration_present':(clone/'clone.conf').is_file(),
        'candidate_image_present':image_check.returncode==0,
        'free_bytes':shutil.disk_usage(root).free,
    }
    answer = subprocess.run(['docker', 'inspect', state['parent_app']], capture_output=True, text=True, timeout=30)
    if answer.returncode:
        raise RuntimeError('Could not read original parent status')
    parent = json.loads(answer.stdout)[0]
    # Configuration/role identifiers stay private; only compare their identities.
    controls=[row['Source'] for row in parent['Mounts'] if row['Destination']=='/run/control/clone.conf' and not row.get('RW')]
    if len(controls)!=1:
        raise RuntimeError('One read-only parent application configuration required')
    parser=configparser.ConfigParser(interpolation=None);parser.read(controls[0])
    app_role=parser['options']['db_user']
    answer=subprocess.run(['docker','inspect','jakh-access-presets-r1-a4-working-db'],capture_output=True,text=True,timeout=30,check=True)
    database=json.loads(answer.stdout)[0]
    creators=[v.split('=',1)[1] for v in database['Config']['Env'] if v.startswith('POSTGRES_USER=')]
    if len(creators)!=1:
        raise RuntimeError('One recorded database creator required')
    result['application_role_differs_from_probe_creator']=app_role!=creators[0]
    # Aggregate prerequisites only. Names, IDs and business values never leave SQL.
    sql = """BEGIN READ ONLY;
WITH m AS (SELECT value::jsonb AS v FROM ir_config_parameter WHERE key='jakh.sales_demo.manifest'),
p AS (SELECT (v->>'company_id')::integer AS company,
 (SELECT id FROM res_users WHERE login=v#>>'{people,project_manager}') AS manager,
 (SELECT res_id FROM ir_model_data WHERE module='base' AND name='user_admin' AND model='res.users') AS presenter FROM m)
SELECT json_build_object(
 'project_manager_employee_present',EXISTS(SELECT 1 FROM hr_employee e,p WHERE e.company_id=p.company AND e.user_id=p.manager AND e.active),
 'presenter_employee_present',EXISTS(SELECT 1 FROM hr_employee e,p WHERE e.company_id=p.company AND e.user_id=p.presenter AND e.active),
 'annual_leave_type_present',EXISTS(SELECT 1 FROM hr_work_entry_type WHERE code='016.00'),
 'company_store_present',EXISTS(SELECT 1 FROM stock_warehouse w,p WHERE w.company_id=p.company),
 'purchase_expense_account_present',EXISTS(SELECT 1 FROM account_journal j,p WHERE j.company_id=p.company AND j.type='purchase' AND j.default_account_id IS NOT NULL));
ROLLBACK;"""
    answer=subprocess.run(['docker','exec','-i','jakh-access-presets-r1-a4-working-db','sh','-eu','-c',
        'exec psql -XqAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d jakh_prod'],
        input=sql,capture_output=True,text=True,timeout=30)
    if answer.returncode:
        raise RuntimeError('Read-only aggregate prerequisite check failed; no raw SQL output printed')
    result['remaining_demo_prerequisites']=json.loads(answer.stdout.strip())
    result.update(stage='isolated-demo-readiness-failure', source=SOURCE,
                  original_parent_running=bool(parent['State']['Running'] and parent['Image']==state['parent_image']),
                  public_services_changed=False, operation_retried=False)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('DEMO READINESS FAILURE REVIEW STOPPED: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
