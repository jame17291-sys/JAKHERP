#!/usr/bin/env python3
"""Daily off-VM backups of the live JAKH ERP, and a monthly restore test.

Run as root on the VM (systemd timers installed by `install`):
    jakh_backup.py install --bucket gs://NAME   write config, units and alert settings
    jakh_backup.py run       online pg_dump, then a filestore archive, upload to a
                             new dated folder in the bucket (never overwrites)
    jakh_backup.py verify    download the newest backup, check hashes, restore it
                             into a throwaway PostgreSQL (no network) and count rows
                             (--backup STAMP: that one instead of the newest). Putting a
                             backup back into a running customer system is
                             deploy/release/tenant.py restore
    jakh_backup.py status    print the newest local and remote backups
With --tenant NAME (deploy/tenants/NAME.json, plan step 2) every command works on that
customer system instead: its own configuration, local copies, bucket folder
(gs://BUCKET/NAME/daily/...) and timers (jakh-backup@NAME, jakh-backup-verify@NAME).
`install` then reads the database container, database and data volume from the record
and needs --alert-key-file when the host runs no JAKH website. Without --tenant, the
original jakh.net installation is used unchanged.

The ERP keeps running: pg_dump takes a consistent snapshot, and the filestore is
archived afterwards, so it can only hold extra files, never miss referenced
ones. Old backups expire through the bucket's lifecycle rule; the VM's
identity can create and read objects but not delete them. Failures are emailed
through Brevo with the website's key. Nothing secret is printed.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
import re
import urllib.request

CONFIG = Path('/etc/jakh-backup/config.json')
ALERT_KEY = Path('/etc/jakh-backup/brevo.key')
LOCAL = Path('/var/backups/jakh')
KEEP_LOCAL = 2
INSTALL_DIR = Path('/opt/jakh-backup')
DEFAULTS = {'db_container': 'jakh-access-presets-r1-a4-working-db', 'database': 'jakh_prod',
            'data_volume': 'jakh-access-presets-r1-a4-working-data', 'website_container': 'jakh-public-website-1',
            'sender': 'notifications@jakh.net'}
TENANT = re.compile(r'[a-z][a-z0-9-]{1,30}')
# Only folders named like a backup are ever listed or pruned (customer systems have their own sub-folders).
STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{6}Z')
TENANT_UNITS = {
    'jakh-backup@.service': '[Unit]\nDescription=JAKH ERP off-VM backup (%%i)\nAfter=docker.service\n\n[Service]\nType=oneshot\n'
                            'ExecStart=/usr/bin/python3 %s/jakh_backup.py --tenant %%i run\nNice=10\n' % INSTALL_DIR,
    'jakh-backup@.timer': '[Unit]\nDescription=Daily JAKH ERP backup (%i)\n\n[Timer]\nOnCalendar=*-*-* 02:50:00 UTC\n'
                          'RandomizedDelaySec=20m\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n',
    'jakh-backup-verify@.service': '[Unit]\nDescription=JAKH ERP backup restore test (%%i)\nAfter=docker.service\n\n[Service]\n'
                                   'Type=oneshot\nExecStart=/usr/bin/python3 %s/jakh_backup.py --tenant %%i verify\nNice=10\n' % INSTALL_DIR,
    'jakh-backup-verify@.timer': '[Unit]\nDescription=Monthly JAKH ERP restore test (%i)\n\n[Timer]\n'
                                 'OnCalendar=*-*-03 04:30:00 UTC\nRandomizedDelaySec=60m\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n',
}
UNITS = {
    'jakh-backup.service': '[Unit]\nDescription=JAKH ERP off-VM backup\nAfter=docker.service\n\n[Service]\nType=oneshot\n'
                           'ExecStart=/usr/bin/python3 %s/jakh_backup.py run\nNice=10\n' % INSTALL_DIR,
    'jakh-backup.timer': '[Unit]\nDescription=Daily JAKH ERP backup\n\n[Timer]\nOnCalendar=*-*-* 02:30:00 UTC\n'
                         'RandomizedDelaySec=10m\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n',
    'jakh-backup-verify.service': '[Unit]\nDescription=JAKH ERP backup restore test\nAfter=docker.service\n\n[Service]\n'
                                  'Type=oneshot\nExecStart=/usr/bin/python3 %s/jakh_backup.py verify\nNice=10\n' % INSTALL_DIR,
    'jakh-backup-verify.timer': '[Unit]\nDescription=Monthly JAKH ERP restore test\n\n[Timer]\n'
                                'OnCalendar=*-*-03 03:30:00 UTC\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n',
}


class Failed(RuntimeError):
    pass


def run(*args, stdout=None, timeout=3600, check=True):
    result = subprocess.run([str(arg) for arg in args], stdout=stdout or subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout)
    if check and result.returncode != 0:
        tail = result.stderr.decode(errors='replace').strip().splitlines()[-3:]
        raise Failed('%s failed (%s): %s' % (' '.join(map(str, args[:3])), result.returncode, ' / '.join(tail)))
    return result


def out(*args, **kwargs):
    return run(*args, **kwargs).stdout.decode().strip()


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def config_path(tenant=None):
    if tenant is None:
        return CONFIG
    if not TENANT.fullmatch(tenant):
        raise Failed('Invalid tenant name')
    return CONFIG.parent / 'tenants' / ('%s.json' % tenant)


def load_config(tenant=None):
    path = config_path(tenant)
    if not path.is_file():
        raise Failed('Not installed: run "jakh_backup.py %sinstall --bucket gs://NAME" first'
                     % ('--tenant %s ' % tenant if tenant else ''))
    return {**DEFAULTS, **json.loads(path.read_text())}


def local_dir(config):
    """Local copies: the original folder for jakh.net, a sub-folder per customer system."""
    return LOCAL / config['tenant'] if config.get('tenant') else LOCAL


def remote_root(config):
    bucket = config['bucket'].rstrip('/')
    return '%s/%s' % (bucket, config['tenant']) if config.get('tenant') else bucket


def db_user_and_image(config):
    info = json.loads(out('docker', 'inspect', config['db_container']))[0]
    env = dict(item.split('=', 1) for item in info['Config']['Env'])
    return env['POSTGRES_USER'], info['Image']


def gcloud(*args, **kwargs):
    return run('gcloud', 'storage', *args, **kwargs)


def alert(config, subject, text):
    """Email the owner through Brevo; never raises (the timer's exit status remains)."""
    try:
        key = Path(config.get('alert_key_path') or ALERT_KEY).read_text().strip()
        body = json.dumps({'sender': {'email': config['sender'], 'name': 'JAKH backups'},
                           'to': [{'email': config['alert_to']}], 'subject': subject, 'textContent': text}).encode()
        request = urllib.request.Request('https://api.brevo.com/v3/smtp/email', data=body, method='POST', headers={
            'api-key': key, 'content-type': 'application/json', 'accept': 'application/json'})
        urllib.request.urlopen(request, timeout=20).read()
    except Exception as error:  # noqa: BLE001 - alerting must not mask the original failure
        print('alert email failed: %s' % type(error).__name__, file=sys.stderr)


def backup(config):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H%M%SZ')
    local = local_dir(config)
    local.mkdir(mode=0o700, parents=True, exist_ok=True)
    work = local / stamp
    work.mkdir(mode=0o700)
    user, image = db_user_and_image(config)
    with open(work / 'jakh_prod.dump', 'wb') as stream:
        run('docker', 'exec', config['db_container'], 'pg_dump', '-U', user, '-Fc', config['database'], stdout=stream)
    run('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data:ro' % config['data_volume'], '-v', '%s:/backup' % work,
        '--entrypoint', 'tar', image, '-C', '/data', '-czf', '/backup/data.tar.gz', '.')
    entries = out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/backup:ro' % work, '--entrypoint', 'pg_restore',
                  image, '--list', '/backup/jakh_prod.dump')
    manifest = {'created': stamp, 'database': config['database'],
                'dump_entries': len([line for line in entries.splitlines() if line and not line.startswith(';')]),
                'files': {name: {'sha256': file_sha(work / name), 'bytes': (work / name).stat().st_size}
                          for name in ('jakh_prod.dump', 'data.tar.gz')}}
    if manifest['dump_entries'] < 100 or manifest['files']['jakh_prod.dump']['bytes'] < 1_000_000:
        raise Failed('The database dump looks incomplete')
    (work / 'manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')
    destination = '%s/daily/%s/' % (remote_root(config), stamp)
    gcloud('cp', work / 'jakh_prod.dump', work / 'data.tar.gz', work / 'manifest.json', destination)
    listed = out('gcloud', 'storage', 'ls', '-l', destination)
    for name, details in manifest['files'].items():
        if not any(line.split()[0] == str(details['bytes']) and line.endswith('/' + name) for line in listed.splitlines() if line.split()):
            raise Failed('Uploaded %s does not match its size' % name)
    for old in sorted(path for path in local.iterdir() if path.is_dir() and STAMP.fullmatch(path.name))[:-KEEP_LOCAL]:
        shutil.rmtree(old)
    return {'stamp': stamp, 'destination': destination, **{k: v for k, v in manifest.items() if k != 'files'},
            'bytes': {name: details['bytes'] for name, details in manifest['files'].items()}}


def newest_remote(config):
    folders = [line for line in out('gcloud', 'storage', 'ls', remote_root(config) + '/daily/').splitlines() if line.endswith('/')]
    if not folders:
        raise Failed('No backups in the bucket')
    return sorted(folders)[-1]


def remote_folder(config, stamp=None):
    """The bucket folder of one backup, the newest without a stamp."""
    if not stamp:
        return newest_remote(config)
    if not STAMP.fullmatch(stamp):
        raise Failed('A backup is named like 2027-01-31T025000Z')
    return '%s/daily/%s/' % (remote_root(config), stamp)


def fetch(folder, work):
    """Download one backup into ``work`` and check it against its recorded hashes. Returns its manifest."""
    gcloud('cp', folder + '*', work)
    manifest = json.loads((work / 'manifest.json').read_text())
    for file_name, details in manifest['files'].items():
        if file_sha(work / file_name) != details['sha256']:
            raise Failed('Downloaded %s does not match its recorded hash' % file_name)
    return manifest


def verify(config, stamp=None, query=None):
    """Restore the newest remote backup, or the one named, into a disposable, network-less PostgreSQL. The answer to ``query``
    there, one string a line, comes back as 'lines'."""
    folder = remote_folder(config, stamp)
    work = local_dir(config) / 'verify'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(mode=0o700, parents=True)
    name = 'jakh-backup-verify' + ('-' + config['tenant'] if config.get('tenant') else '')
    user, image = db_user_and_image(config)
    run('docker', 'rm', '-f', name, check=False)
    try:
        fetch(folder, work)
        run('docker', 'run', '-d', '--name', name, '--network', 'none', '--tmpfs', '/var/lib/postgresql/data',
            '-e', 'POSTGRES_USER=' + user, '-e', 'POSTGRES_PASSWORD=' + secrets.token_urlsafe(24),
            '-e', 'POSTGRES_DB=' + config['database'], '-v', '%s:/backup:ro' % work, image)
        # The image runs a temporary server during initialisation and restarts
        # once; wait for the end of initialisation, then for readiness.
        for _attempt in range(90):
            logs = run('docker', 'logs', name, check=False)
            initialised = b'init process complete' in logs.stdout + logs.stderr
            if initialised and run('docker', 'exec', name, 'pg_isready', '-U', user, '-d', config['database'],
                                   check=False).returncode == 0:
                break
            time.sleep(2)
        else:
            raise Failed('The disposable PostgreSQL did not start')
        run('docker', 'exec', name, 'pg_restore', '-U', user, '-d', config['database'], '--no-owner', '--exit-on-error',
            '/backup/jakh_prod.dump', timeout=3600)
        counts = out('docker', 'exec', name, 'psql', '-U', user, '-d', config['database'], '-Atc',
                     "select (select count(*) from res_users), (select count(*) from res_company), "
                     "(select count(*) from ir_module_module where state = 'installed'), "
                     "(select count(*) from ir_attachment)")
        users, companies, modules, attachments = (int(value) for value in counts.split('|'))
        lines = {'lines': out('docker', 'exec', name, 'psql', '-U', user, '-d', config['database'], '-Atc', query).splitlines()} if query else {}
        files = int(out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/backup:ro' % work, '--entrypoint', 'sh',
                        image, '-c', 'tar -tzf /backup/data.tar.gz | wc -l'))
        if users < 2 or companies < 1 or modules < 50 or files < 2:
            raise Failed('The restored copy looks incomplete')
        return {'restored': folder.rstrip('/').rsplit('/', 1)[-1], 'users': users, 'companies': companies,
                'installed_modules': modules, 'attachments': attachments, 'filestore_entries': files, **lines}
    finally:
        run('docker', 'rm', '-f', name, check=False)
        shutil.rmtree(work, ignore_errors=True)


def tenant_record(name):
    """The customer system's record, read from the reviewed checkout this script runs from."""
    path = Path(__file__).resolve().parents[1] / 'release' / 'tenant_records.py'
    if not path.is_file():
        raise Failed('Run "install --tenant" from the reviewed checkout (deploy/offsite/jakh_backup.py)')
    import importlib.util
    spec = importlib.util.spec_from_file_location('jakh_tenant_records_for_backup', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        module.load_all()
        return module.load(name)
    except module.RecordError as error:
        raise Failed('Tenant record: %s' % error)


def install_tenant(name, bucket, alert_key_file=None):
    """Backups for one customer system: its own config, local folder, bucket folder and timers."""
    if not bucket.startswith('gs://'):
        raise Failed('The bucket must look like gs://NAME')
    record = tenant_record(name)
    config = {**DEFAULTS, 'tenant': name, 'bucket': bucket.rstrip('/'), 'db_container': record['db_container'],
              'database': record['database'], 'data_volume': record['data_volume'],
              'website_container': record['website_container']}
    key_path = CONFIG.parent / ('alert-%s.key' % name)
    if alert_key_file:
        key = Path(alert_key_file).read_text().strip()
    elif record['website_container']:
        labels = json.loads(out('docker', 'inspect', record['website_container']))[0]['Config']['Labels']
        brevo_env = Path(labels['com.docker.compose.project.working_dir']) / 'brevo.env'
        key = next(line.split('=', 1)[1] for line in brevo_env.read_text().splitlines() if line.startswith('BREVO_API_KEY='))
    else:
        raise Failed('This host runs no JAKH website: pass --alert-key-file with the Brevo key for alerts')
    if len(key) < 20 or any(c.isspace() for c in key):
        raise Failed('The alert key does not look like a Brevo API key')
    user, _image = db_user_and_image(config)
    # The system's owner account (base.user_admin, which tenant.py enrols), whatever its login: a
    # record may name the owner by reference only (tenant_records.WEBSITE_RECIPIENT).
    owner_email = out('docker', 'exec', config['db_container'], 'psql', '-U', user, '-d', config['database'], '-Atc',
                      "select p.email from res_users u join res_partner p on p.id = u.partner_id where u.id = "
                      "(select res_id from ir_model_data where module = 'base' and name = 'user_admin')")
    if '@' not in owner_email:
        raise Failed("The system's owner account has no email address for alerts")
    path = config_path(name)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    key_path.write_text(key + '\n')
    os.chmod(key_path, 0o600)
    path.write_text(json.dumps({**config, 'alert_to': owner_email, 'alert_key_path': str(key_path)}, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    INSTALL_DIR.mkdir(mode=0o755, exist_ok=True)
    shutil.copyfile(__file__, INSTALL_DIR / 'jakh_backup.py')
    os.chmod(INSTALL_DIR / 'jakh_backup.py', 0o755)
    for unit, text in TENANT_UNITS.items():
        Path('/etc/systemd/system', unit).write_text(text)
    run('systemctl', 'daemon-reload')
    run('systemctl', 'enable', '--now', 'jakh-backup@%s.timer' % name, 'jakh-backup-verify@%s.timer' % name)
    return {'installed': True, 'tenant': name, 'bucket': remote_root(config), 'alerts_configured': True,
            'next_runs': out('systemctl', 'list-timers', 'jakh-backup*%s*' % name, '--no-pager').splitlines()[1:3]}


def install(bucket):
    if not bucket.startswith('gs://'):
        raise Failed('The bucket must look like gs://NAME')
    config = {**DEFAULTS, 'bucket': bucket.rstrip('/')}
    labels = json.loads(out('docker', 'inspect', config['website_container']))[0]['Config']['Labels']
    brevo_env = Path(labels['com.docker.compose.project.working_dir']) / 'brevo.env'
    key = next(line.split('=', 1)[1] for line in brevo_env.read_text().splitlines() if line.startswith('BREVO_API_KEY='))
    user, _image = db_user_and_image(config)
    owner_email = out('docker', 'exec', config['db_container'], 'psql', '-U', user, '-d', config['database'], '-Atc',
                      "select p.email from res_users u join res_partner p on p.id = u.partner_id where u.login = 'admin'")
    if '@' not in owner_email:
        raise Failed('The ERP admin account has no email address for alerts')
    CONFIG.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ALERT_KEY.write_text(key + '\n')
    os.chmod(ALERT_KEY, 0o600)
    CONFIG.write_text(json.dumps({**config, 'alert_to': owner_email}, indent=1, sort_keys=True) + '\n')
    os.chmod(CONFIG, 0o600)
    INSTALL_DIR.mkdir(mode=0o755, exist_ok=True)
    shutil.copyfile(__file__, INSTALL_DIR / 'jakh_backup.py')
    os.chmod(INSTALL_DIR / 'jakh_backup.py', 0o755)
    for name, text in UNITS.items():
        Path('/etc/systemd/system', name).write_text(text)
    run('systemctl', 'daemon-reload')
    run('systemctl', 'enable', '--now', 'jakh-backup.timer', 'jakh-backup-verify.timer')
    return {'installed': True, 'bucket': config['bucket'], 'alerts_configured': True,
            'next_runs': out('systemctl', 'list-timers', 'jakh-backup*', '--no-pager').splitlines()[1:3]}


def status(config):
    folder = local_dir(config)
    local = sorted(path.name for path in folder.iterdir() if path.is_dir() and STAMP.fullmatch(path.name)) if folder.is_dir() else []
    return {'local': local, 'newest_remote': newest_remote(config)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('install', 'run', 'verify', 'status'))
    parser.add_argument('--bucket')
    parser.add_argument('--tenant', help='a customer system (deploy/tenants/NAME.json); omit for the original jakh.net install')
    parser.add_argument('--backup', help='verify: the backup to test, named as in the bucket; the newest when omitted')
    parser.add_argument('--alert-key-file', help='install --tenant on a host without the JAKH website: the Brevo key file')
    args = parser.parse_args()
    if os.geteuid() != 0:
        sys.exit('Run as root')
    config = None
    try:
        if args.command == 'install':
            result = (install_tenant(args.tenant, args.bucket or '', args.alert_key_file) if args.tenant
                      else install(args.bucket or ''))
        else:
            config = load_config(args.tenant)
            result = verify(config, args.backup) if args.command == 'verify' else {'run': backup, 'status': status}[args.command](config)
        print(json.dumps({'ok': True, 'command': args.command, **result}, indent=1, sort_keys=True))
        if args.command == 'verify':
            alert(config, 'JAKH backup restore test passed',
                  'The off-VM backup of %(restored)s restored cleanly: %(users)s users, %(companies)s companies, '
                  '%(installed_modules)s installed modules, %(filestore_entries)s filestore entries.' % result)
    except Exception as error:  # noqa: BLE001 - report every failure, then exit non-zero
        message = str(error) if isinstance(error, Failed) else type(error).__name__
        print(json.dumps({'ok': False, 'command': args.command, 'error': message}), file=sys.stderr)
        if config and config.get('alert_to'):
            alert(config, 'JAKH backup %s FAILED' % args.command,
                  'The JAKH ERP %s step failed on the server: %s\n\nThe live ERP was not changed.' % (args.command, message))
        sys.exit(1)


if __name__ == '__main__':
    main()
