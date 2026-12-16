#!/usr/bin/env python3
"""The demo ERP's nightly reset to its golden copy (docs/DEMO-ACCESS.md), every account kept.

Run as root on the jakh.net VM:
    sudo python3 deploy/release/demo_reset.py plan               read-only: what is there now
    sudo python3 deploy/release/demo_reset.py golden --confirm demo
        step C, then the golden copy. Step C (the owner's approval of 23 October 2026): the
        website enquiries still in the demo database are deleted, but only those JAKH CRM's
        import read from it and holds (its receipt, missing 0, and its export of that
        database); any other enquiry stops it. Then, with every designation's View as user
        prepared (tenant.py --tenant demo demo-access-key) and the ERP stopped briefly after
        a restart check: a dump of the database and an archive of its filestore, kept here
        and in the backup bucket (demo-golden/<stamp>/). Run it again whenever the demo's
        settings or sample data should change; the reset then uses the new copy.
    sudo python3 deploy/release/demo_reset.py install            the daily timer (22:00 UTC,
                                                                 02:00 UAE) and this tool in
                                                                 /opt/jakh-demo-reset
    sudo python3 deploy/release/demo_reset.py reset              what the timer runs
    sudo python3 deploy/release/demo_reset.py status

The reset: every account exported from the running ERP (models/demo_reset.py: password hashes,
expiry, groups, last sign-in and the rest, by login); a safety copy of the database and
filestore as they are; the ERP stopped; the golden copy restored; the ERP started and checked
at demo.jakh.net; every account applied again and compared. Any failure puts the safety copy
back, starts the ERP and emails the backups' alert address. Nothing secret is printed; the
account export stays in a root-only folder and is deleted with the run's other files.

golden records which ERP it copied (the app container's image ID and its release name). The
reset restores nothing when the running ERP is another image, or the golden copy has no
recorded image: a release that upgrades modules adds tables and screens an older copy lacks
(r8, r9), so it records reset-refused and emails the alert address instead. install records
the identity for a golden copy taken before this check, if it was taken from the running
container itself.
"""
import argparse
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.request

HERE = Path(__file__).resolve().parent
STATE = Path('/var/lib/jakh-demo-reset')
CONFIG = Path('/etc/jakh-demo-reset/config.json')
INSTALL_DIR = Path('/opt/jakh-demo-reset')
BACKUP_CONFIG = Path('/etc/jakh-backup/config.json')
ALERT_KEY = Path('/etc/jakh-backup/brevo.key')
CRM_STATE = Path('/var/lib/jakh-crm')
TENANT = 'demo'
KEEP_RUNS = 3
ERP_UID = '101:101'
SYSTEMD = Path('/etc/systemd/system')
# Where release.py's run_app binds the launcher facts (their SHA-256 pinned in the command).
FACTS_IN_CONTAINER = '/run/control/facts.json'
RELEASE_NAME = re.compile(r'[a-z0-9][a-z0-9.-]{0,79}')
NEXT_STEP = "retake the golden copy (demo_reset.py golden --confirm demo) from the running release's checkout"
SERVICE = 'jakh-demo-reset.service'
UNITS = {
    SERVICE: '[Unit]\nDescription=JAKH demo ERP nightly reset\nAfter=docker.service\n\n[Service]\nType=oneshot\n'
             'ExecStart=/usr/bin/python3 %s/demo_reset.py reset\n' % INSTALL_DIR,
    'jakh-demo-reset.timer': '[Unit]\nDescription=JAKH demo ERP reset at 02:00 UAE time\n\n[Timer]\n'
                             'OnCalendar=*-*-* 22:00:00 UTC\nPersistent=false\n\n[Install]\nWantedBy=timers.target\n',
}
EXPORT_SCRIPT = '''
import json
print('JAKH_RESET_EXPORT ' + json.dumps(env['jakh.demo.reset']._export_state()))
'''
# %r: the exported accounts as JSON. They reach the ERP with the script on the shell's input:
# its container's file system is read-only, so docker cp cannot put a file there (24 October
# 2026), and the command line would show them to every process on the VM.
APPLY_SCRIPT = '''
import json
state = json.loads(%r)
result = env['jakh.demo.reset']._apply_state(state)
env.cr.commit()
print('JAKH_RESET_APPLY ' + json.dumps(result))
'''
# Step C and the golden copy's preconditions, inside the running ERP. %r: the CRM-held submission IDs.
STEP_C_SCRIPT = '''
import json
Enquiries = env['jakh.website.enquiry'].sudo().with_context(active_test=False)
held = set(%r)
rows = Enquiries.search([])
others = rows.filtered(lambda row: row.submission_id not in held)
result = {'enquiries': len(rows), 'not_in_crm': len(others), 'deleted': 0}
if not others:
    result['deleted'] = len(rows)
    rows.unlink()
presets = env['jakh.access.preset'].sudo().search([('available', '=', True)])
ViewAs = env['jakh.view.as']
result['designations'] = len(presets)
result['designations_prepared'] = len([preset for preset in presets if ViewAs._prepared_user(preset)])
result['demo_accounts'] = env['jakh.demo.access']._notice()
env.cr.commit()
print('JAKH_STEP_C ' + json.dumps(result))
'''


class Stop(RuntimeError):
    pass


class Refused(Stop):
    """The reset restored nothing: the golden copy is not from the running ERP's image."""
    def __init__(self, message, details):
        super().__init__(message)
        self.details = details


def require(condition, message):
    if not condition:
        raise Stop(message)


def run(*args, check=True, input=None, stdout=None, timeout=3600):
    result = subprocess.run([str(arg) for arg in args], input=input, stdout=stdout or subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout)
    if check and result.returncode != 0:
        tail = (result.stderr or b'').decode(errors='replace').strip().splitlines()[-3:]
        raise Stop('Command failed (%s): %s | %s' % (result.returncode, ' '.join(map(str, args[:4])), ' / '.join(tail)))
    return result


def out(*args, **kwargs):
    return run(*args, **kwargs).stdout.decode(errors='replace').strip()


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def private_write(path, text):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(text)
    os.chmod(path, 0o600)


def report(data):
    print(json.dumps(data, indent=1, sort_keys=True))


def receipt(name, data):
    data = {'stage': name, 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), **data}
    private_write(STATE / ('%s.receipt.json' % name), json.dumps(data, indent=1, sort_keys=True) + '\n')
    return data


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H%M%SZ')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def release_module():
    """release.py beside this file (the checkout, or the installed copy): Docker and HTTP
    helpers and the launcher's restart check."""
    return load('jakh_release_for_demo_reset', HERE / 'release.py')


# ---- configuration --------------------------------------------------------------------------

def config_from_record():
    """The demo record (deploy/tenants/demo.json) and the backup settings, as the timer needs them."""
    record = json.loads((HERE.parents[1] / 'deploy/tenants' / ('%s.json' % TENANT)).read_text())
    require(record['adopted'] and record['aliases'], 'The %s record is not the adopted demo ERP with its own address' % TENANT)
    require(BACKUP_CONFIG.is_file(), 'No backup configuration (%s): the ERP backups install it' % BACKUP_CONFIG)
    backup = json.loads(BACKUP_CONFIG.read_text())
    return {'db_container': record['db_container'], 'database': record['database'], 'data_volume': record['data_volume'],
            'app_network': record['app_network'], 'app_alias': record['app_alias'], 'hostname': record['aliases'][0],
            'gateway': record['gateway_container'], 'bucket': backup['bucket'].rstrip('/'),
            'alert_to': backup.get('alert_to'), 'sender': backup.get('sender', 'notifications@jakh.net')}


def config():
    return json.loads(CONFIG.read_text()) if CONFIG.is_file() else config_from_record()


# ---- the running demo ERP -------------------------------------------------------------------

def inspect(name):
    result = run('docker', 'inspect', name, check=False)
    return json.loads(result.stdout)[0] if result.returncode == 0 else None


def demo_app(cfg):
    """The running ERP behind the gateway's 'app' address (the release's container, whatever its name)."""
    names = out('docker', 'ps', '--format', '{{.Names}}').split()
    found = []
    for name in names:
        networks = ((inspect(name) or {}).get('NetworkSettings') or {}).get('Networks') or {}
        if cfg['app_alias'] in ((networks.get(cfg['app_network']) or {}).get('Aliases') or []):
            found.append(name)
    require(len(found) == 1, 'Expected one running ERP with the address %r on %s, found %s'
            % (cfg['app_alias'], cfg['app_network'], ', '.join(found) or 'none'))
    return found[0]


def erp_identity(app):
    """Which ERP this is: the container's image ID (a container never changes image, and every
    release builds a new one) and, when its launcher facts say so, the release name."""
    info = inspect(app) or {}
    require(re.fullmatch(r'sha256:[0-9a-f]{64}', info.get('Image') or ''), 'No image ID for %s' % app)
    return {'app': app, 'image': info['Image'], 'release': launcher_release(info)}


def launcher_release(info):
    """The 'release' of the launcher facts the container binds and its command pins by SHA-256;
    None when there are none (nothing else of the private facts is read out)."""
    args = list((info.get('Config') or {}).get('Cmd') or [])
    pinned = args[args.index('--facts-sha256') + 1] if '--facts-sha256' in args[:-1] else None
    for mount in info.get('Mounts') or []:
        if pinned and mount.get('Type') == 'bind' and mount.get('Destination') == FACTS_IN_CONTAINER:
            try:
                if file_sha(mount['Source']) != pinned:
                    return None
                release = json.loads(Path(mount['Source']).read_text()).get('release')
            except (OSError, ValueError, KeyError, AttributeError):
                return None
            return release if isinstance(release, str) and RELEASE_NAME.fullmatch(release) else None
    return None


def described(identity):
    return '%s (release %s, image %s)' % (identity.get('app'), identity.get('release') or 'unknown', (identity.get('image') or '')[:19])


def golden_mismatch(golden, running):
    """Why the golden copy must not be restored under the running ERP, or None."""
    recorded = golden.get('erp') or {}
    if not recorded.get('image'):
        return 'the golden copy %s has no recorded ERP image' % golden['stamp']
    if recorded['image'] != running['image']:
        return 'the golden copy %s was taken from %s; the running ERP is %s' % (golden['stamp'], described(recorded), described(running))
    return None


def docker_time(value):
    """Docker's UTC timestamp ('2026-10-25T07:01:02.123456789Z'), to the second; None if unreadable."""
    try:
        return datetime.datetime.strptime((value or '')[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def db_user_and_image(cfg):
    info = inspect(cfg['db_container'])
    require(info and info['State']['Running'], 'The database container %s is not running' % cfg['db_container'])
    env = dict(item.split('=', 1) for item in info['Config']['Env'])
    return env['POSTGRES_USER'], info['Image']


def psql(cfg, query, database=None):
    user, _image = db_user_and_image(cfg)
    return out('docker', 'exec', cfg['db_container'], 'psql', '-U', user, '-d', database or cfg['database'], '-Atc', query)


def erp_shell(cfg, app, script, marker):
    result = run('docker', 'exec', '-i', '--user', ERP_UID, app, 'python', '-B', '-m', 'jakh_erp', 'shell', '-c',
                 '/run/control/clone.conf', '-d', cfg['database'], '--no-http', input=script.encode(), check=False, timeout=1800)
    text = (result.stdout or b'').decode(errors='replace')
    line = next((row for row in text.splitlines() if row.startswith(marker + ' ')), None)
    require(line, 'The ERP did not answer (%s, exit %s); see: docker logs %s' % (marker, result.returncode, app))
    return json.loads(line.split(' ', 1)[1])


def login_answers(cfg, release, attempts=60):
    """The demo ERP's sign-in page through the gateway, at its own address."""
    port = release.gateway_port()
    for _attempt in range(attempts):
        try:
            status, _headers, body = release.http_full(port, '/web/login', headers={'Host': cfg['hostname']})
            if status == 200 and 'jakh-login-shell' in body:
                return True
        except OSError:
            pass
        time.sleep(3)
    return False


# Odoo compiles a bundle on its first request and keeps it in the database; right-to-left bundles
# go through rtlcss and take seconds. A golden copy taken before anyone used Arabic therefore made
# the first Arabic visitor of every day wait (10 s for the sign-in page's styles, 31 October 2026).
WARM_PAGES = ('/web/login?lang=en_US', '/web/login?lang=ar_001')
WARM_BUNDLES = ('web.assets_web.min.css', 'web.assets_web.rtl.min.css', 'web.assets_web.min.js')
ASSET_URL = re.compile(r'(?:href|src)="(/web/assets/[^"]+)"')


def local_get(cfg, release, path, timeout=300):
    """One GET through the gateway as the demo's address; a redirect is followed locally (by its path)."""
    port = release.gateway_port()

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    for _hop in range(3):
        request = urllib.request.Request('http://127.0.0.1:%s%s' % (port, path), headers={'Host': cfg['hostname']})
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            location = error.headers.get('Location') or ''
            if error.code not in (301, 302, 303, 307, 308) or not location:
                return error.code, error.read()
            path = '/' + location.split('://', 1)[-1].split('/', 1)[-1] if '://' in location else location
    return 310, b''


def warm_assets(cfg, release):
    """Both languages' sign-in pages, the bundles they use and the signed-in bundles, so every compiled
    bundle exists before anyone asks (and goes into a golden copy). Never stops a stage."""
    result = {'bundles': 0, 'slowest_seconds': 0.0, 'errors': []}
    paths = {'/web/assets/0/' + name for name in WARM_BUNDLES}
    try:
        for page in WARM_PAGES:
            status, body = local_get(cfg, release, page)
            if status != 200:
                result['errors'].append('%s %s' % (page, status))
            paths.update(ASSET_URL.findall(body.decode(errors='replace')))
        for path in sorted(paths):
            started = time.monotonic()
            status, _body = local_get(cfg, release, path)
            if status == 200:
                result['bundles'] += 1
                result['slowest_seconds'] = max(result['slowest_seconds'], round(time.monotonic() - started, 1))
            else:
                result['errors'].append('%s %s' % (path.rsplit('/', 1)[-1], status))
    except Exception as error:  # noqa: BLE001 - warming is a courtesy to the next visitor, never a reason to stop
        result['errors'].append('%s: %s' % (type(error).__name__, str(error)[:200]))
    return result


def stop_app(app):
    run('docker', 'stop', '--time', '45', app)
    require(not (inspect(app) or {}).get('State', {}).get('Running'), '%s did not stop' % app)


def start_app(cfg, app, release):
    run('docker', 'start', app)
    require(login_answers(cfg, release), '%s did not answer its sign-in page at %s' % (app, cfg['hostname']))


# ---- copies ---------------------------------------------------------------------------------

def take_copy(cfg, folder):
    """The database (pg_dump) and its filestore, while the ERP is stopped."""
    user, image = db_user_and_image(cfg)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(folder / 'database.dump', 'wb') as stream:
        run('docker', 'exec', cfg['db_container'], 'pg_dump', '-U', user, '-Fc', cfg['database'], stdout=stream)
    run('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data:ro' % cfg['data_volume'], '-v', '%s:/copy' % folder,
        '--entrypoint', 'tar', image, '-C', '/data/filestore', '-cf', '/copy/filestore.tar', cfg['database'])
    manifest = {'database': cfg['database'], 'owner': psql(cfg, "select pg_get_userbyid(datdba) from pg_database where datname = current_database()"),
                'files': {name: {'sha256': file_sha(folder / name), 'bytes': (folder / name).stat().st_size}
                          for name in ('database.dump', 'filestore.tar')}}
    require(manifest['files']['database.dump']['bytes'] > 100_000, 'The database dump looks incomplete')
    private_write(folder / 'manifest.json', json.dumps(manifest, indent=1, sort_keys=True) + '\n')
    return manifest


def checked_copy(folder):
    manifest = json.loads((folder / 'manifest.json').read_text())
    for name, details in manifest['files'].items():
        require(file_sha(folder / name) == details['sha256'], '%s in %s does not match its recorded hash' % (name, folder))
    return manifest


def put_back(cfg, folder, manifest):
    """Replace the database and its filestore with a copy (the ERP must be stopped)."""
    user, image = db_user_and_image(cfg)
    owner = manifest['owner']
    require(owner.replace('_', '').isalnum(), 'Unexpected database owner %r' % owner)
    run('docker', 'exec', cfg['db_container'], 'dropdb', '-U', user, '--if-exists', '--force', cfg['database'])
    run('docker', 'exec', cfg['db_container'], 'createdb', '-U', user, '-O', owner, cfg['database'])
    run('docker', 'cp', folder / 'database.dump', '%s:/tmp/jakh-demo-reset.dump' % cfg['db_container'])
    try:
        run('docker', 'exec', cfg['db_container'], 'pg_restore', '-U', user, '--no-owner', '--role', owner, '-d', cfg['database'],
            '--exit-on-error', '/tmp/jakh-demo-reset.dump')
    finally:
        run('docker', 'exec', cfg['db_container'], 'rm', '-f', '/tmp/jakh-demo-reset.dump', check=False)
    run('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data' % cfg['data_volume'], '-v', '%s:/copy:ro' % folder,
        '--entrypoint', 'sh', image, '-c', 'rm -rf "/data/filestore/%s" && tar -C /data/filestore -xf /copy/filestore.tar && '
        'chown -R %s "/data/filestore/%s"' % (cfg['database'], ERP_UID, cfg['database']))


def golden_pointer():
    pointer = STATE / 'golden.json'
    require(pointer.is_file(), 'No golden copy yet: run demo_reset.py golden --confirm demo')
    return json.loads(pointer.read_text())


def golden_folder():
    return STATE / 'golden' / golden_pointer()['stamp']


def adopt_identity(golden, running):
    """A golden copy taken before golden recorded the ERP's identity: record the running ERP's
    for it only when it was copied from this very container (golden's receipt names it, and
    the container already existed then; its image cannot have changed since). Returns the
    golden pointer and how its identity is known."""
    if (golden.get('erp') or {}).get('image'):
        return golden, 'recorded by golden'
    done_path = STATE / 'golden.receipt.json'
    done = json.loads(done_path.read_text()) if done_path.is_file() else {}
    created = docker_time((inspect(running['app']) or {}).get('Created'))
    taken = datetime.datetime.strptime(golden['stamp'], '%Y-%m-%dT%H%M%SZ').replace(tzinfo=datetime.timezone.utc)
    if done.get('stamp') != golden['stamp']:
        return golden, 'unknown: no golden receipt for %s' % golden['stamp']
    if done.get('app') != running['app']:
        return golden, 'unknown: the golden copy was taken from %s, the running ERP is %s' % (done.get('app'), running['app'])
    if not created or created >= taken:
        return golden, 'unknown: %s was created after the golden copy' % running['app']
    golden = {**golden, 'erp': {**running, 'recorded_by': 'install'}}
    private_write(STATE / 'golden.json', json.dumps(golden) + '\n')
    return golden, 'recorded by install (the golden copy was taken from this container)'


def prune_reset_runs():
    """Only expire this tool's timestamped run folders. Never prune golden copies here."""
    parent = STATE / 'runs'
    if parent.is_symlink() or not parent.is_dir() or parent.is_mount():
        return
    runs = []
    for path in parent.iterdir():
        if (not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{6}Z', path.name)
                or path.is_symlink() or not path.is_dir() or path.is_mount()):
            continue
        try:
            created = datetime.datetime.strptime(path.name, '%Y-%m-%dT%H%M%SZ')
        except ValueError:
            continue
        runs.append((created, path))
    for _, old in sorted(runs)[:-KEEP_RUNS]:
        shutil.rmtree(old)


# ---- alert ----------------------------------------------------------------------------------

def alert(cfg, subject, text):
    """Email the backups' alert address through Brevo; never raises (the service still fails)."""
    try:
        body = json.dumps({'sender': {'email': cfg['sender'], 'name': 'JAKH demo reset'}, 'to': [{'email': cfg['alert_to']}],
                           'subject': subject, 'textContent': text}).encode()
        request = urllib.request.Request('https://api.brevo.com/v3/smtp/email', data=body, method='POST', headers={
            'api-key': ALERT_KEY.read_text().strip(), 'content-type': 'application/json', 'accept': 'application/json'})
        urllib.request.urlopen(request, timeout=20).read()
    except Exception as error:  # noqa: BLE001 - alerting must not hide the failure itself
        print('alert email failed: %s' % type(error).__name__, file=sys.stderr)


# ---- stages ---------------------------------------------------------------------------------

def crm_held_enquiries():
    """Submission IDs of the demo database's enquiries that JAKH CRM imported and holds."""
    done = CRM_STATE / 'import.receipt.json'
    require(done.is_file(), 'JAKH CRM has not imported the enquiries yet (no %s)' % done)
    demo = json.loads(done.read_text()).get('from', {}).get(TENANT)
    require(isinstance(demo, dict), "JAKH CRM's import receipt has no %s part" % TENANT)
    export = CRM_STATE / 'exports' / ('%s-enquiries.private.json' % TENANT)
    require(export.is_file() and file_sha(export) == demo['sha256'], "JAKH CRM's export of the %s enquiries is missing or changed" % TENANT)
    rows = json.loads(export.read_text())
    require(len(rows) == demo['exported'] == demo.get('created', 0) + demo.get('already_here', 0),
            'JAKH CRM did not take every exported enquiry; run its import again first')
    return sorted({row['submission_id'] for row in rows})


def stage_plan(_args):
    cfg = config()
    app = demo_app(cfg)
    pointer = STATE / 'golden.json'
    timer = run('systemctl', 'is-active', 'jakh-demo-reset.timer', check=False)
    report({'app': app, 'erp': erp_identity(app), 'database': cfg['database'], 'hostname': cfg['hostname'],
            'enquiries_in_demo_database': int(psql(cfg, 'select count(*) from jakh_website_enquiry')),
            'crm_import_receipt': (CRM_STATE / 'import.receipt.json').is_file(),
            'golden': json.loads(pointer.read_text()) if pointer.is_file() else None,
            'timer': (timer.stdout or b'').decode().strip() or 'absent'})


def stage_golden(args):
    require(args.confirm == TENANT, 'Step C deletes the real enquiries from the demo database: confirm with --confirm %s' % TENANT)
    cfg = config_from_record()
    release = release_module()
    app = demo_app(cfg)
    erp = erp_identity(app)
    held = crm_held_enquiries()
    step_c = erp_shell(cfg, app, STEP_C_SCRIPT % (held,), 'JAKH_STEP_C')
    receipt('step-c', {'enquiries_before': step_c['enquiries'], 'deleted': step_c['deleted'], 'not_in_crm': step_c['not_in_crm']})
    require(not step_c['not_in_crm'], '%d enquiries in the demo database are not in JAKH CRM; import them first, nothing was deleted'
            % step_c['not_in_crm'])
    require(step_c['designations'] and step_c['designations_prepared'] == step_c['designations'],
            'Prepare every designation for View as first (tenant.py --tenant demo demo-access-key)')
    ok, reason = release.restart_check(app)
    require(ok, '%s would refuse to start again (%s); it was NOT stopped' % (app, reason))
    warmed = warm_assets(cfg, release)  # compiled bundles of both languages go into the copy
    folder = STATE / 'golden' / stamp()
    stop_app(app)
    try:
        manifest = take_copy(cfg, folder)
    finally:
        start_app(cfg, app, release)
    destination = '%s/demo-golden/%s/' % (cfg['bucket'], folder.name)
    run('gcloud', 'storage', 'cp', folder / 'database.dump', folder / 'filestore.tar', folder / 'manifest.json', destination)
    listed = out('gcloud', 'storage', 'ls', '-l', destination)
    for name, details in manifest['files'].items():
        require(any(line.split()[:1] == [str(details['bytes'])] and line.endswith('/' + name) for line in listed.splitlines()),
                'The bucket copy of %s does not match its size' % name)
    private_write(STATE / 'golden.json', json.dumps({'stamp': folder.name, 'bucket': destination, 'erp': erp}) + '\n')
    private_write(CONFIG, json.dumps(cfg, indent=1, sort_keys=True) + '\n')
    # Only the weekly archive-first retention job may retire golden copies. It
    # checks the pointer, newest copies, references and age before archiving.
    report(receipt('golden', {'stamp': folder.name, 'bucket': destination, 'app': app, 'erp': erp, 'step_c': step_c, 'assets': warmed,
                              'bytes': {name: details['bytes'] for name, details in manifest['files'].items()}}))


def stage_install(_args):
    golden_folder()
    require(CONFIG.is_file(), 'Run golden first (it writes %s)' % CONFIG)
    running = erp_identity(demo_app(config()))
    golden, known = adopt_identity(golden_pointer(), running)
    mismatch = golden_mismatch(golden, running)
    # Installed either way: this tool refuses a wrong golden copy, an older installed one does not.
    INSTALL_DIR.mkdir(mode=0o755, parents=True, exist_ok=True)
    for name in ('demo_reset.py', 'release.py', 'tenant_records.py'):
        shutil.copy2(HERE / name, INSTALL_DIR / name)
    for name, text in UNITS.items():
        (SYSTEMD / name).write_text(text)
    run('systemctl', 'daemon-reload')
    run('systemctl', 'enable', '--now', 'jakh-demo-reset.timer')
    report(receipt('install', {'installed': str(INSTALL_DIR / 'demo_reset.py'), 'sha256': file_sha(INSTALL_DIR / 'demo_reset.py'),
                               'timer': out('systemctl', 'is-active', 'jakh-demo-reset.timer'), 'at': '22:00 UTC (02:00 UAE)',
                               'golden': {'stamp': golden['stamp'], 'erp': golden.get('erp'), 'identity': known},
                               'running_erp': running, 'golden_matches_running_erp': not mismatch}))
    require(not mismatch, 'Installed, but the nightly reset will refuse: %s; %s' % (mismatch, NEXT_STEP))


def reset(cfg, release, run_folder):
    pointer = golden_pointer()
    app = demo_app(cfg)
    running = erp_identity(app)
    mismatch = golden_mismatch(pointer, running)
    if mismatch:
        raise Refused('%s; nothing was restored: %s' % (mismatch, NEXT_STEP),
                      {'golden': {'stamp': pointer['stamp'], 'erp': pointer.get('erp')}, 'running_erp': running})
    golden = STATE / 'golden' / pointer['stamp']
    golden_manifest = checked_copy(golden)
    ok, reason = release.restart_check(app)
    require(ok, '%s would refuse to start again (%s); nothing was changed' % (app, reason))
    state = erp_shell(cfg, app, EXPORT_SCRIPT, 'JAKH_RESET_EXPORT')
    require(state.get('users'), 'The account export is empty; nothing was changed')
    stop_app(app)
    try:
        safety = take_copy(cfg, run_folder / 'before')
    except Exception:
        # Host adapters and local storage can raise their own exception types.
        # Golden state has not been restored: bring the unchanged service back.
        start_app(cfg, app, release)
        raise
    try:
        put_back(cfg, golden, golden_manifest)
        start_app(cfg, app, release)
        applied = erp_shell(cfg, app, APPLY_SCRIPT % (json.dumps(state),), 'JAKH_RESET_APPLY')
        require(not applied['unmatched'] and applied['created'] + applied['updated'] == len(state['users']),
                'Accounts not kept: %s' % json.dumps(applied['unmatched'])[:500])
        after = erp_shell(cfg, app, EXPORT_SCRIPT, 'JAKH_RESET_EXPORT')
        differ = sorted(set(account_keys(state)) ^ set(account_keys(after)))
        require(not differ, 'Accounts differ after the reset: %d' % len(differ))
    except Exception as error:  # noqa: BLE001 - whatever fails once the golden copy is back, the day's data goes back
        if (inspect(app) or {}).get('State', {}).get('Running'):
            stop_app(app)
        put_back(cfg, run_folder / 'before', safety)
        start_app(cfg, app, release)
        reason = error if isinstance(error, Stop) else '%s: %s' % (type(error).__name__, error)
        raise Stop('%s; the database as it was before the reset is back' % reason) from None
    warmed = warm_assets(cfg, release)
    return {'app': app, 'erp': running, 'golden': golden.name, 'users': len(state['users']), 'created': applied['created'],
            'updated': applied['updated'], 'assets': warmed}


def account_keys(state):
    """What must be the same before and after: each account's login, password hash, active flag,
    expiry, groups and last sign-in."""
    return [json.dumps([user['login'], user['secrets'].get('password'), user['active'], user['demo']['expires_at'],
                        user['groups'], user['last_login']]) for user in state['users']]


def stage_reset(_args):
    cfg = config()
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(STATE / 'reset.lock', 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop('Another reset is running') from None
        run_folder = STATE / 'runs' / stamp()
        try:
            result = reset(cfg, release_module(), run_folder)
        except Refused as error:
            receipt('reset-refused', {'error': str(error)[:1000], 'next': NEXT_STEP, **error.details})
            alert(cfg, 'JAKH demo reset refused', 'The nightly reset of the demo ERP restored nothing; the demo keeps '
                  "today's data and accounts: %s.\n\nOn the VM: sudo python3 <checkout>/deploy/release/demo_reset.py golden "
                  '--confirm demo, then install. See %s.' % (str(error)[:1000], STATE / 'reset-refused.receipt.json'))
            raise
        except Exception as error:
            receipt('reset-failed', {'error': str(error)[:1000], 'run': run_folder.name})
            alert(cfg, 'JAKH demo reset failed', 'The nightly reset of the demo ERP failed: %s\n\nSee %s on the VM.'
                  % (str(error)[:1000], STATE / 'reset-failed.receipt.json'))
            raise
        finally:
            prune_reset_runs()
        report(receipt('reset', {**result, 'run': run_folder.name}))


def identity_status():
    """The golden copy's ERP beside the running one: the reset's first check."""
    pointer = STATE / 'golden.json'
    golden = json.loads(pointer.read_text()) if pointer.is_file() else None
    try:
        running = erp_identity(demo_app(config()))
    except (Stop, OSError) as error:
        return {'golden': golden and golden.get('erp'), 'running': None, 'match': None, 'error': str(error)[:500]}
    mismatch = golden_mismatch(golden, running) if golden else 'no golden copy yet'
    return {'golden': golden and golden.get('erp'), 'running': running, 'match': not mismatch,
            **({'why_not': mismatch, 'next': NEXT_STEP} if mismatch else {})}


def stage_status(_args):
    report({**{name: json.loads((STATE / ('%s.receipt.json' % name)).read_text()) if (STATE / ('%s.receipt.json' % name)).is_file() else None
               for name in ('golden', 'install', 'reset', 'reset-refused', 'reset-failed')},
            'erp': identity_status()})


STAGES = {'plan': stage_plan, 'golden': stage_golden, 'install': stage_install, 'reset': stage_reset, 'status': stage_status}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--confirm', default='')
    args = parser.parse_args()
    if os.geteuid() != 0:
        sys.exit('Run with sudo')
    try:
        STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: %s' % error, file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
