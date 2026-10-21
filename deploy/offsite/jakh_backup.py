#!/usr/bin/env python3
"""Daily off-VM backups of the live JAKH ERP, and a monthly restore test.

Run as root on the VM (systemd timers installed by `install`):
    jakh_backup.py install --bucket gs://NAME   write config, units and alert settings
    jakh_backup.py run       online pg_dump, then a filestore archive, upload to a
                             new dated folder in the bucket (never overwrites)
    jakh_backup.py verify    download the newest backup, check hashes, restore it
                             into a throwaway PostgreSQL (no network) and count rows
    jakh_backup.py status    print the newest local and remote backups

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
import urllib.request

CONFIG = Path('/etc/jakh-backup/config.json')
ALERT_KEY = Path('/etc/jakh-backup/brevo.key')
LOCAL = Path('/var/backups/jakh')
KEEP_LOCAL = 2
INSTALL_DIR = Path('/opt/jakh-backup')
DEFAULTS = {'db_container': 'jakh-access-presets-r1-a4-working-db', 'database': 'jakh_prod',
            'data_volume': 'jakh-access-presets-r1-a4-working-data', 'website_container': 'jakh-public-website-1',
            'sender': 'notifications@jakh.net'}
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


def load_config():
    if not CONFIG.is_file():
        raise Failed('Not installed: run "jakh_backup.py install --bucket gs://NAME" first')
    return {**DEFAULTS, **json.loads(CONFIG.read_text())}


def db_user_and_image(config):
    info = json.loads(out('docker', 'inspect', config['db_container']))[0]
    env = dict(item.split('=', 1) for item in info['Config']['Env'])
    return env['POSTGRES_USER'], info['Image']


def gcloud(*args, **kwargs):
    return run('gcloud', 'storage', *args, **kwargs)


def alert(config, subject, text):
    """Email the owner through Brevo; never raises (the timer's exit status remains)."""
    try:
        key = ALERT_KEY.read_text().strip()
        body = json.dumps({'sender': {'email': config['sender'], 'name': 'JAKH backups'},
                           'to': [{'email': config['alert_to']}], 'subject': subject, 'textContent': text}).encode()
        request = urllib.request.Request('https://api.brevo.com/v3/smtp/email', data=body, method='POST', headers={
            'api-key': key, 'content-type': 'application/json', 'accept': 'application/json'})
        urllib.request.urlopen(request, timeout=20).read()
    except Exception as error:  # noqa: BLE001 - alerting must not mask the original failure
        print('alert email failed: %s' % type(error).__name__, file=sys.stderr)


def backup(config):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H%M%SZ')
    LOCAL.mkdir(mode=0o700, parents=True, exist_ok=True)
    work = LOCAL / stamp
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
    destination = '%s/daily/%s/' % (config['bucket'].rstrip('/'), stamp)
    gcloud('cp', work / 'jakh_prod.dump', work / 'data.tar.gz', work / 'manifest.json', destination)
    listed = out('gcloud', 'storage', 'ls', '-l', destination)
    for name, details in manifest['files'].items():
        if not any(line.split()[0] == str(details['bytes']) and line.endswith('/' + name) for line in listed.splitlines() if line.split()):
            raise Failed('Uploaded %s does not match its size' % name)
    for old in sorted(path for path in LOCAL.iterdir() if path.is_dir())[:-KEEP_LOCAL]:
        shutil.rmtree(old)
    return {'stamp': stamp, 'destination': destination, **{k: v for k, v in manifest.items() if k != 'files'},
            'bytes': {name: details['bytes'] for name, details in manifest['files'].items()}}


def newest_remote(config):
    folders = [line for line in out('gcloud', 'storage', 'ls', config['bucket'].rstrip('/') + '/daily/').splitlines() if line.endswith('/')]
    if not folders:
        raise Failed('No backups in the bucket')
    return sorted(folders)[-1]


def verify(config):
    """Restore the newest remote backup into a disposable, network-less PostgreSQL."""
    folder = newest_remote(config)
    work = LOCAL / 'verify'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(mode=0o700, parents=True)
    name = 'jakh-backup-verify'
    user, image = db_user_and_image(config)
    run('docker', 'rm', '-f', name, check=False)
    try:
        gcloud('cp', folder + '*', work)
        manifest = json.loads((work / 'manifest.json').read_text())
        for file_name, details in manifest['files'].items():
            if file_sha(work / file_name) != details['sha256']:
                raise Failed('Downloaded %s does not match its recorded hash' % file_name)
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
        files = int(out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/backup:ro' % work, '--entrypoint', 'sh',
                        image, '-c', 'tar -tzf /backup/data.tar.gz | wc -l'))
        if users < 2 or companies < 1 or modules < 50 or files < 2:
            raise Failed('The restored copy looks incomplete')
        return {'restored': folder.rstrip('/').rsplit('/', 1)[-1], 'users': users, 'companies': companies,
                'installed_modules': modules, 'attachments': attachments, 'filestore_entries': files}
    finally:
        run('docker', 'rm', '-f', name, check=False)
        shutil.rmtree(work, ignore_errors=True)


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
    local = sorted(path.name for path in LOCAL.iterdir() if path.is_dir() and path.name != 'verify') if LOCAL.is_dir() else []
    return {'local': local, 'newest_remote': newest_remote(config)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('install', 'run', 'verify', 'status'))
    parser.add_argument('--bucket')
    args = parser.parse_args()
    if os.geteuid() != 0:
        sys.exit('Run as root')
    config = None
    try:
        if args.command == 'install':
            result = install(args.bucket or '')
        else:
            config = load_config()
            result = {'run': backup, 'verify': verify, 'status': status}[args.command](config)
        print(json.dumps({'ok': True, 'command': args.command, **result}, indent=1, sort_keys=True))
        if args.command == 'verify':
            alert(config, 'JAKH backup restore test passed',
                  'The newest off-VM backup (%(restored)s) restored cleanly: %(users)s users, %(companies)s companies, '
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
