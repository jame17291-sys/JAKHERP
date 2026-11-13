"""Owner-run, read-only R25 capacity and external-grant inventory.

No services, databases, files, grants or cloud resources are changed. Container
configuration and record values are captured privately in memory, never printed.
"""
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import subprocess

FOLDERS = ('public-r21-live-0d480002286d', 'public-r22-live-b2d28c152157',
           'public-r23-live-085b6f24fe7d')
PARENT = 'jakh-demo-r25-live'
IMAGE = 'sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408'


def run(*args):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if result.returncode:
        raise RuntimeError('Read-only inventory command failed; raw output withheld')
    return result.stdout.decode()


def referenced(path, containers):
    for item in containers:
        for mount in item.get('Mounts', []):
            if mount.get('Source'):
                source = Path(mount['Source']).resolve()
                if source == path or path in source.parents or source in path.parents:
                    return True
        if str(path) in json.dumps({k: item.get(k) for k in ('Path', 'Args', 'Config')}):
            return True
    return False


def allocated_bytes(path):
    # du does not follow nested symlinks; no private filenames are emitted.
    return int(run('du', '-sx', '--block-size=1', str(path)).split()[0])


def inspect():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    home = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases'
    ids = run('docker', 'ps', '-aq').split()
    containers = json.loads(run('docker', 'inspect', *ids)) if ids else []
    parent = next(c for c in containers if c['Name'] == '/' + PARENT)
    if parent['Image'] != IMAGE or not parent['State']['Running']:
        raise RuntimeError('Exact running R25 parent required')
    inventory = []
    for folder in FOLDERS:
        root = home / folder
        row = {'folder': folder, 'present': root.exists()}
        if root.exists():
            if root.is_symlink() or root.resolve() != root or root.stat().st_mode & 0o077:
                raise RuntimeError('Private ordinary release directory required')
            state = json.loads((root / 'state.private.json').read_text())
            row['state'] = {key: state.get(key) for key in (
                'source', 'committed', 'database_changed', 'original_stopped',
                'rolled_back', 'parent_app', 'parent_image', 'bucket')}
            row['copies'] = []
            for name in ('sandbox', 'preflight-before'):
                path = root / name
                if path.exists():
                    ordinary = path.is_dir() and not path.is_symlink() and path.resolve() == path
                    row['copies'].append({'name': name, 'ordinary': ordinary,
                        'container_referenced': referenced(path, containers),
                        'allocated_bytes': allocated_bytes(path) if ordinary else None})
        inventory.append(row)
    db = next(c for c in containers if c['Name'] == '/jakh-access-presets-r1-a4-working-db')
    environment = dict(v.split('=', 1) for v in db['Config']['Env'] if '=' in v)
    sql = """BEGIN READ ONLY;
SELECT json_build_object(
 'active_external_users', (SELECT count(*) FROM res_users WHERE active AND share),
 'active_memberships', (SELECT count(*) FROM jakh_project_party_member WHERE state='active'),
 'active_external_users_without_current_membership', (SELECT count(*) FROM res_users u
   WHERE u.active AND u.share AND NOT EXISTS (
     SELECT 1 FROM jakh_project_party_member m JOIN jakh_project_party p ON p.id=m.party_id
     WHERE m.user_id=u.id AND m.state='active' AND p.state='active'
       AND (m.date_from IS NULL OR m.date_from<=CURRENT_DATE)
       AND (m.date_to IS NULL OR m.date_to>=CURRENT_DATE)
       AND (p.date_from IS NULL OR p.date_from<=CURRENT_DATE)
       AND (p.date_to IS NULL OR p.date_to>=CURRENT_DATE))));
ROLLBACK;"""
    query = subprocess.run(['docker', 'exec', '-i', db['Id'], 'psql', '-XqAt',
        '-v', 'ON_ERROR_STOP=1', '-U', environment.get('POSTGRES_USER', 'postgres'), '-d', 'jakh_prod'],
        input=sql, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if query.returncode:
        raise RuntimeError('Read-only membership inventory failed; raw output withheld')
    return {'stage': 'combined-release-readiness', 'exact_r25_running': True,
        'free_bytes': shutil.disk_usage(home).free, 'retired_rehearsals': inventory,
        'external_scope_counts': json.loads(query.stdout.strip()),
        'changes_performed': False, 'record_values_printed': False}


if __name__ == '__main__':
    try:
        print(json.dumps(inspect(), indent=2))
    except Exception as error:
        print(json.dumps({'stage': 'combined-release-readiness', 'error_type': type(error).__name__,
                          'changes_performed': False, 'raw_output_withheld': True}))
        raise SystemExit(1)
