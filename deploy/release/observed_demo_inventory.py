#!/usr/bin/env python3
"""Read-only, secret-free inventory for an authorized JAKH server operator.

Run ON the documented VM, never through an agent access path that was rejected.
No backup, installation, database upgrade, seeding or cutover is performed.
Keep the output private; host paths and container identities are operational facts.
"""
import datetime
import json
from pathlib import Path
import shutil
import socket
import subprocess

EXPECTED_HOST = 'instance-20261015-185136'
ROOT = Path(__file__).resolve().parents[2]
INSPECT = ('{"id":{{json .Id}},"name":{{json .Name}},"image":{{json .Image}},'
           '"running":{{json .State.Running}},"mounts":{{json .Mounts}},'
           '"networks":{{json .NetworkSettings.Networks}},'
           '"compose_project":{{json (index .Config.Labels "com.docker.compose.project")}},'
           '"compose_dir":{{json (index .Config.Labels "com.docker.compose.project.working_dir")}},'
           '"compose_files":{{json (index .Config.Labels "com.docker.compose.project.config_files")}}}')


def run(*args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=45)
    if result.returncode:
        # stderr from an unexpected server command must not leak private settings.
        raise RuntimeError('Read-only command failed: ' + ' '.join(args[:3]))
    return result.stdout.strip()


def inspect(name):
    value = json.loads(run('docker', 'inspect', '--format', INSPECT, name))
    # Network names, addresses and aliases suffice; omit arbitrary driver options.
    value['networks'] = {key: {'address': row.get('IPAddress'), 'aliases': row.get('Aliases') or []}
                         for key, row in value['networks'].items()}
    value['mounts'] = [{key: row.get(key) for key in ('Type', 'Name', 'Source', 'Destination', 'RW')}
                       for row in value['mounts']]
    return value


def select_demo(containers, record):
    candidates = [row for row in containers if row['running']
                  and record['app_network'] in row['networks']
                  and record['app_alias'] in row['networks'][record['app_network']]['aliases']
                  and any(mount.get('Name') == record['data_volume'] for mount in row['mounts'])]
    if len(candidates) != 1:
        raise RuntimeError('Expected exactly one running demo application on its recorded network and data volume')
    return candidates[0]


def collect():
    if socket.gethostname().split('.')[0] != EXPECTED_HOST:
        raise RuntimeError('Wrong host: this inventory is limited to the recorded JAKH VM')
    record = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())
    names = run('docker', 'ps', '--filter', 'status=running', '--format', '{{.Names}}').splitlines()
    rows = [inspect(name) for name in names]
    application = select_demo(rows, record)
    by_name = {row['name'].lstrip('/'): row for row in rows}
    required = [record['db_container'], record['website_container'], record['gateway_container']]
    if not all(name in by_name for name in required):
        raise RuntimeError('A recorded database, website or gateway is not running')
    database = record['db_container']
    # Read only the database role variable, never docker inspect's entire Env.
    role = run('docker', 'exec', database, 'sh', '-c', 'printf %s "$POSTGRES_USER"')
    if not role or '\n' in role:
        raise RuntimeError('Could not identify the database role')
    query = """BEGIN READ ONLY;
SELECT json_build_object(
 'installed_modules',(SELECT json_agg(json_build_object('name',name,'version',latest_version) ORDER BY name)
                      FROM ir_module_module WHERE state='installed'),
 'pending_modules',(SELECT json_agg(name ORDER BY name) FROM ir_module_module WHERE state IN ('to install','to upgrade','to remove')),
 'demonstration_flag',(SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'),
 'sales_manifest_present',EXISTS(SELECT 1 FROM ir_config_parameter WHERE key='jakh.sales_demo.manifest'),
 'coverage_manifest_present',EXISTS(SELECT 1 FROM ir_config_parameter WHERE key='jakh.sales_demo.coverage.v1'),
 'users',(SELECT count(*) FROM res_users),
 'companies',(SELECT count(*) FROM res_company),
 'journal_entries',(SELECT count(*) FROM account_move),
 'journal_lines',(SELECT count(*) FROM account_move_line));
COMMIT;"""
    facts = json.loads(run('docker', 'exec', database, 'psql', '-X', '-q', '-U', role,
                           '-d', record['database'], '-v', 'ON_ERROR_STOP=1', '-Atc', query))
    disk = shutil.disk_usage('/')
    return {'schema': 1, 'observed_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'hostname': EXPECTED_HOST, 'read_only': True, 'backup_or_cutover_performed': False,
            'disk_free_bytes': disk.free, 'application': application,
            'database': by_name[database], 'database_inventory': facts,
            'website': by_name[record['website_container']],
            'gateway': by_name[record['gateway_container']]}


if __name__ == '__main__':
    try:
        print(json.dumps(collect(), indent=2))
    except Exception as error:
        raise SystemExit('INVENTORY STOPPED: ' + str(error))
