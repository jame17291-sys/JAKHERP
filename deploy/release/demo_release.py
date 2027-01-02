#!/usr/bin/env python3
"""Release one commit of main to the demo ERP, the way c7d6f177 went live on 18 December 2026.

Generalised from that release's one-off controller (eleven attempts, the last committed): the
same steps, with the release's values read from the candidate image and a rehearsal record
instead of being typed into the code. Run as root on the demo server, from the source folder
deploy/release/run_demo_release.sh ships there (never from Git directly):

    demo_release.py check    --run R --image ID --commit SHA    read-only: is everything ready?
    demo_release.py rehearse --run R --image ID --commit SHA    the current golden copy, upgraded
                                                                on a networkless copy; nothing
                                                                live changes
    demo_release.py start-rehearsal  (the same options)         rehearse as a systemd unit, and show
                                                                its lines; given again, it follows
                                                                the one that runs
    demo_release.py start    --run R --deadline-utc T --approval "I authorize demo release R"
                                                                the switch-over, as a systemd unit
    demo_release.py decide   --run R                            your verdict on stdin: FAIL, or
                                                                the preview proof (JSON)
    demo_release.py status   --run R

The switch-over (start runs cutover): the public route goes to a maintenance page; the ERP
stops; a fresh copy of the database and filestore is taken and checked; the copy is upgraded
with no network, exactly as the rehearsal did; the upgraded pair replaces the live one while
the original is kept under another name; the new ERP starts privately with no cron for your
preview; with your yes it restarts normally, the nightly reset is pointed at the upgraded
golden copy and the route opens. Any failure before the route opens, a FAIL, or the end of the
window puts the old ERP, database, filestore and reset pointer back. Nothing is deleted: the
old container, database and filestore stay for a later clean-up you approve.

Rules carried over: never between 00:00 and 03:00 Dubai (20:00-23:00 UTC, the nightly reset
runs at 22:00 UTC); a test restore of the backups since the live release; today's scheduled
backup present locally and offsite; 12 GiB disk and 5 GiB memory free. Nothing secret is
printed. The server's name, project and bucket are never written in this file: they are read
on the server (the reset and backup configuration) or passed by the owner.
"""
import argparse
import ast
import base64
import datetime as dt
import fcntl
from functools import partial
import hashlib
import http.client
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import time
import traceback

HERE = Path(__file__).resolve().parent
LAUNCHER = HERE / 'customer_launcher.py'
ROOT = Path('/var/lib/jakh-demo-release')
STATE = Path('/var/lib/jakh-demo-reset')
RESET_CONFIG = Path('/etc/jakh-demo-reset/config.json')
BACKUP_CONFIG = Path('/etc/jakh-backup/config.json')
BACKUPS = Path('/var/backups/jakh')
DCLI = ('docker', '-H', 'unix:///var/run/docker.sock')
PYTHON = '/usr/local/bin/python'
ERP = '/opt/jakh-runtime/vendor/jakh-erp'
RUNTIME = '/opt/jakh-runtime'
PDF_NETWORK = 'jakh-pdf-net'
GATEWAY_PORT = 8810
OTHER_SITES = ('jakh.net', 'ops.jakh.net', 'my.jakh.net')
RUN_NAME = re.compile(r'[0-9]{6}-[0-9a-f]{7}-r[0-9]{1,2}')
IMAGE_ID = re.compile(r'sha256:[0-9a-f]{64}')
REVISION = re.compile(r'[0-9a-f]{40}')
VERSION = re.compile(r'20\.0(?:\.[0-9]+){1,4}')
MODULE = re.compile(r'[a-z][a-z0-9_]{0,62}')
LIVE_MOUNTS = {'/opt/jakh-training-media', '/run/control/clone.conf', '/run/control/facts.json',
               '/run/control/pdf-token', '/run/control/promoted_launcher.py', '/var/lib/jakh-odoo'}
APPROVAL = 'I authorize demo release %s'
# Dubai is UTC+4 all year. Owner rule: nothing goes live between 00:00 and 03:00 Dubai.
QUIET_UTC = (20, 23)
WINDOW_MINUTES = (30, 60)
REVIEW_MINUTES = 20
MAINT_CONF = b'''pid /tmp/maintenance.pid;
error_log stderr warn;
events {}
http {
  access_log off;
  client_body_temp_path /tmp/body;
  proxy_temp_path /tmp/proxy;
  fastcgi_temp_path /tmp/fast;
  scgi_temp_path /tmp/scgi;
  uwsgi_temp_path /tmp/uwsgi;
  server {
    listen 8069;
    listen 8072;
    add_header Retry-After 60 always;
    add_header Cache-Control no-store always;
    return 503 "ERP maintenance. Please retry shortly.";
  }
}
'''
PROOF_KEYS = {'run', 'candidate', 'origin', 'asset', 'bytes', 'sha256', 'gzip', 'disk_cache',
              'english_home', 'arabic_rtl', 'syntax_errors'}
# Inside the candidate, as UID 101 with no network and a read-only file system.
PROBE = r'''import ast, hashlib, json
from pathlib import Path
root = Path('/opt/jakh-runtime')
data = (root / 'runtime-manifest.json').read_bytes()
manifest = json.loads(data)
addons = {}
for folder in sorted((root / 'addons').iterdir()):
    source = folder / '__manifest__.py'
    if folder.name.startswith('jakh_') and source.is_file():
        values = ast.literal_eval(source.read_text())
        addons[folder.name] = {'version': values.get('version'), 'depends': sorted(values.get('depends') or [])}
print(json.dumps({'runtime_manifest_sha256': hashlib.sha256(data).hexdigest(),
                  'included': sorted(manifest.get('includedModules') or []),
                  'overlays': bool(manifest.get('sourceOverlays')), 'addons': addons}))
'''


# The sample records of the new screens, added on the copy as the platform owner (never as superuser).
EXAMPLES_DONE = 'JAKH EXAMPLES %s DONE'
EXAMPLES_START = r'''import json, sys
sys.path.insert(0, '/run/demo-scripts')
company = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest'))['company_id']
owners = env.ref('jakh_core.group_platform_owner').sudo().user_ids.filtered(
    lambda user: user.active and company in user.company_ids.ids).sorted('id')
owner = env(user=owners[0].id, su=False, context=dict(env.context, allowed_company_ids=[company]))
import demo_workshop, demo_people_and_contracts, demo_order_closing, demo_planning, demo_corrections, demo_test_fixes_20261218
'''
SAMPLES = {'workshop': 'demo_workshop', 'people': 'demo_people_and_contracts', 'orders': 'demo_order_closing',
           'planning': 'demo_planning', 'corrections': 'demo_corrections', 'tidy': 'demo_test_fixes_20261218'}
# Adding and reading back are processes of their own: a script refuses a database with any other connection,
# and the one before leaves a spare connection open.
EXAMPLES = {name + step: EXAMPLES_START + '%s.%s\nprint(\'JAKH EXAMPLES\' + \' %s DONE\')\n' % (script, call, name + step)
            for name, script in SAMPLES.items() for step, call in (('', 'run(owner, commit=True)'), ('-verify', 'verify(owner)'))}


class Hold(RuntimeError):
    """A check failed: stop (and, once the switch-over has begun, put everything back)."""


def require(condition, message):
    if not condition:
        raise Hold(message)


def log(message):
    print(message, flush=True)


# ---- pure rules (tested without a server) ---------------------------------------------------

def names(run):
    """Every container, database and folder name one run uses; nothing else is touched."""
    require(isinstance(run, str) and RUN_NAME.fullmatch(run), 'Run names look like 261222-0123abc-r1')
    flat = run.replace('-', '_')
    return {'work': ROOT / run, 'app': 'jakh-demo-%s-live' % run, 'old_db': 'jakh_before_%s' % flat,
            'new_db': 'jakh_next_%s' % flat, 'scratch_pg': 'jakh-demo-release-pg-%s' % run,
            'upgrader': 'jakh-demo-release-upgrade-%s' % run, 'maint': 'jakh-demo-release-maintenance-%s' % run,
            'kept_store': 'jakh_release_%s_before' % flat, 'staged_store': 'jakh_release_%s_next' % flat,
            'unit': 'jakh-demo-release-%s' % run, 'rehearsal_unit': 'jakh-demo-rehearsal-%s' % run}


def quiet(moment):
    return QUIET_UTC[0] <= moment.astimezone(dt.timezone.utc).hour < QUIET_UTC[1]


def check_window(start, deadline):
    """The approved window: 30-60 minutes, entirely outside 00:00-03:00 Dubai."""
    span = deadline - start
    require(dt.timedelta(minutes=WINDOW_MINUTES[0]) <= span <= dt.timedelta(minutes=WINDOW_MINUTES[1]),
            'The window must be 30 to 60 minutes long')
    moment = start
    while moment <= deadline:
        require(not quiet(moment), 'Not between 00:00 and 03:00 Dubai time (the nightly reset runs then)')
        moment += dt.timedelta(minutes=5)
    require(not quiet(deadline), 'Not between 00:00 and 03:00 Dubai time (the nightly reset runs then)')


def module_plan(installed, addons, included):
    """What the upgrade does: changed JAKH addons are upgraded, new JAKH addons and every module
    they depend on that is not installed yet are installed (Odoo adds their own dependencies and
    automatic bridges, which the rehearsal records)."""
    require(addons and all(MODULE.fullmatch(name) and VERSION.fullmatch(v['version'] or '') for name, v in addons.items()),
            'The candidate has no valid JAKH addon versions')
    upgrades = {name: [installed[name], details['version']] for name, details in sorted(addons.items())
                if name in installed and installed[name] != details['version']}
    installs = sorted(name for name in addons if name not in installed)
    needed = {dep for details in addons.values() for dep in details['depends']}
    installs += sorted(dep for dep in needed - set(addons) if dep not in installed)
    missing = [name for name in installs if name not in included]
    require(not missing, 'The candidate image lacks modules it needs: ' + ', '.join(missing))
    stale = [name for name in installed if name.startswith('jakh_') and name not in addons]
    require(not stale, 'Installed JAKH addons are missing from the candidate: ' + ', '.join(stale))
    require(upgrades or installs, 'The candidate changes no module: nothing to release')
    return {'upgrades': upgrades, 'installs': installs}


def check_upgraded(before, after, plan, addons):
    """After the upgrade: no module half-done, every earlier module still installed (versions
    unchanged unless upgraded), every JAKH addon at the candidate's version, the planned
    installs present."""
    require(all(state == 'installed' for _version, state in after.values()),
            'A module is left half-installed or half-upgraded')
    versions = {name: version for name, (version, _state) in after.items()}
    lost = sorted(set(before) - set(versions))
    require(not lost, 'Modules disappeared: ' + ', '.join(lost))
    for name, version in before.items():
        expected = plan['upgrades'][name][1] if name in plan['upgrades'] else version
        require(versions[name] == expected, 'Unexpected version of %s after the upgrade' % name)
    for name, details in addons.items():
        require(versions.get(name) == details['version'], '%s is not at the candidate version' % name)
    require(set(plan['installs']) <= set(versions), 'A planned module was not installed')
    return versions


def accounts_ok(before, after, new_users, new_groups):
    """Every existing account exactly as it was (login, password hash, active, partner, company).
    A newly installed app may add its own users (the Assistant's nightly-run user) with their
    memberships, and give existing users its own groups (Odoo grants the admin an app's manager
    group); nothing else about who can sign in or what they belong to may change."""
    old_users, new_rows = before['users'], after['users']
    if any(new_rows.get(uid) != row for uid, row in old_users.items()):
        return False
    if any(uid not in new_users for uid in set(new_rows) - set(old_users)):
        return False
    old_companies, companies = set(map(tuple, before['companies'])), set(map(tuple, after['companies']))
    if not old_companies <= companies or any(uid not in new_users for uid, _cid in companies - old_companies):
        return False
    old_groups, groups = set(map(tuple, before['groups'])), set(map(tuple, after['groups']))
    return old_groups <= groups and all(uid in new_users or gid in new_groups for uid, gid in groups - old_groups)


# What the clean-up of the demonstration (sample 'tidy') may do to an account, and nothing else may: archive the test and
# training accounts, and open the administrator in the demonstration company. The owner decided both on 18 December 2026.
ADMINISTRATOR = "(SELECT res_id FROM ir_model_data WHERE module='base' AND name='user_admin' AND model='res.users')"
TEST_ACCOUNTS = ("u.id<>1 AND u.id<>" + ADMINISTRATOR + " AND (u.login LIKE '%invalid.test' OR p.name LIKE 'DEMO ONLY [JD2]%' "
                 "OR p.name LIKE 'Sandstone Training%' OR p.name='Fictional glazing training reviewer')")
ACCOUNT_CHANGES = {'tidy': (('u.id,u.login,u.password,false,u.partner_id,u.company_id', TEST_ACCOUNTS),
                            ("u.id,u.login,u.password,u.active,u.partner_id,(SELECT (value::jsonb->>'company_id')::int FROM ir_config_parameter "
                             "WHERE key='jakh.sales_demo.manifest')", "u.id=" + ADMINISTRATOR))}


def account_changes(query, sample):
    """{account: what account_facts would say of it after the one change that this sample may make}"""
    return {int(line.split('|', 1)[0]): hashlib.sha256(line.encode()).hexdigest()
            for columns, which in ACCOUNT_CHANGES.get(sample, ())
            for line in query('SELECT %s FROM res_users u JOIN res_partner p ON p.id=u.partner_id WHERE %s' % (columns, which)).splitlines()}


def examples_ok(before, after, changes=None):
    """The sample records only add: earlier invoices are the same and no table is smaller. Earlier accounts
    keep their sign-in, companies and memberships, except for ``changes`` (account_changes). Accounts that were
    added are checked by the caller."""
    changes = changes or {}
    known = set(before['accounts']['users'])
    earlier = lambda name: [pair for pair in after['accounts'][name] if pair[0] in known]
    return (after['earlier_moves'] == before['tables']['moves']
            and all(new >= old for old, new in zip(before['tables']['business'], after['tables']['business'], strict=True))
            and known <= set(after['accounts']['users'])
            and all(after['accounts']['users'][ident] in (value, changes.get(ident)) for ident, value in before['accounts']['users'].items())
            and earlier('companies') == before['accounts']['companies']
            and earlier('groups') == before['accounts']['groups'])


def facts_for(live, launcher, image, revision, runtime_sha, versions):
    """The new container's launcher facts (customer_launcher.py): the live facts' identity of
    the data, database and owner, with the candidate's image, commit, runtime and modules."""
    missing = sorted(set(launcher.JAKH_MODULES) - set(versions))
    require(not missing, 'JAKH addons not installed after the upgrade: ' + ', '.join(missing))
    facts = {key: live[key] for key in launcher.KEYS if key in live}
    facts.update(schema=launcher.SCHEMA, release=launcher.EXPECTED_RELEASE, candidate_image_id=image,
                 source_revision=revision, runtime_manifest_sha256=runtime_sha,
                 launcher_sha256=hashlib.sha256(LAUNCHER.read_bytes()).hexdigest(),
                 required_modules=sorted(versions),
                 module_versions={name: versions[name] for name in sorted(launcher.JAKH_MODULES)})
    return launcher.validate_facts(facts)


def check_proof(proof, endpoint):
    """The preview answers the owner gave (run_demo_release.sh accept), for this candidate."""
    require(isinstance(proof, dict) and set(proof) == PROOF_KEYS, 'Incomplete private browser evidence')
    require(proof['run'] == endpoint['run'] and proof['candidate'] == endpoint['candidate']
            and isinstance(proof['origin'], str)
            and re.fullmatch(r'https://18069-[a-z0-9-]+(?:\.[a-z0-9-]+)*\.cloudshell\.dev', proof['origin'])
            and isinstance(proof['asset'], str)
            and proof['asset'].split('?preview_gzip=')[0] == endpoint['asset']
            and re.fullmatch(r'[a-f0-9]{24}', proof['asset'].split('?preview_gzip=')[-1])
            and type(proof['bytes']) is int and proof['bytes'] == endpoint['bytes']
            and proof['sha256'] == endpoint['sha256']
            and proof['gzip'] is True and proof['disk_cache'] is False
            and proof['english_home'] is True and proof['arabic_rtl'] is True
            and type(proof['syntax_errors']) is int and proof['syntax_errors'] == 0,
            'The private preview was not confirmed: English home, Arabic right to left, the full script, no errors')


def golden_manifest(database, owner, folder):
    return {'database': database, 'owner': owner,
            'files': {name: {'bytes': (folder / name).stat().st_size, 'sha256': sha(folder / name)}
                      for name in ('database.dump', 'filestore.tar')}}


def load_launcher():
    spec = importlib.util.spec_from_file_location('customer_launcher', LAUNCHER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---- server helpers (ported from the 18 December controller) --------------------------------

def run(*args, timeout=30, stdin=None, data=None, stdout=None):
    result = subprocess.run([str(arg) for arg in args], stdin=stdin, input=data,
                            stdout=stdout if stdout is not None else subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode:
        # Diagnostics contain no SQL rows, paths from users, tokens or passwords.
        stderr = result.stderr.decode(errors='replace')
        hints = [item for item in ('permission denied', 'already exists', 'not found', 'not permitted',
                 'database is being accessed', 'no space', 'read-only', 'does not exist', 'lock timeout',
                 'PreconditionException', 'out of shared memory', 'max_locks_per_transaction', 'out of memory') if item.lower() in stderr.lower()]
        raise Hold('%s %s exit %s' % (args[0], args[1], result.returncode) + (' (%s)' % ', '.join(hints) if hints else ''))
    return result.stdout.decode(errors='replace').strip() if result.stdout is not None else ''


def dc(*args, **kwargs):
    return run(*DCLI, *args, **kwargs)


def restore(container, user, database, owner, dump):
    """A custom-format dump into a new, empty database, the way the nightly reset restores. Not in one
    transaction: that holds a lock per table and index until the end, and on 22 December the upgraded
    demo (new apps, more tables) ran out of PostgreSQL's lock table (max_locks_per_transaction) on the
    live server. The new database is checked after the restore, so it need not be all or nothing."""
    with dump.open('rb') as stream:
        dc('exec', '-i', container, 'pg_restore', '--exit-on-error', '--no-owner', '--no-acl', '--role=' + owner,
           '-U', user, '-d', database, stdin=stream, timeout=600)


def inspect(kind, ref):
    value, = json.loads(dc(kind, 'inspect', ref))
    return value


def exists(kind, ref):
    return subprocess.run([*DCLI, kind, 'inspect', ref], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=20).returncode == 0


def digest_of(stream, algorithm='sha256'):
    value = hashlib.new(algorithm)
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        value.update(block)
    return value.hexdigest()


def sha(path):
    with Path(path).open('rb') as stream:
        return digest_of(stream)


def persist(path, data, mode=0o600, uid=0):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fchown(stream.fileno(), uid, uid)
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())


def synced_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_replace(path, expected, data):
    require(path.read_bytes() == expected and path.resolve() == path, 'Concurrent golden pointer change')
    info = path.stat()
    pending = path.with_name(path.name + '.' + secrets.token_hex(8) + '.pending')
    persist(pending, data, stat.S_IMODE(info.st_mode), info.st_uid)
    os.replace(pending, path)
    synced_dir(path.parent)
    require(path.read_bytes() == data, 'Golden pointer write verification failed')


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True) + '\n').encode()


def read_json(path):
    return json.loads(Path(path).read_bytes())


def files_at(path):
    return {str(p.relative_to(path)): sha(p) for p in sorted(path.rglob('*')) if p.is_file() and not p.is_symlink()}


def shared_dir(path, mode, uid, gid=None):
    """A folder a container user reads: its mode is set explicitly, so the process umask (077 during
    a release) cannot make it root-only. On 22 December the upgrader was refused the database socket
    folder that way, though the rehearsal, run without that umask, had passed."""
    path.mkdir(mode=0o700)
    os.chmod(path, mode)
    os.chown(path, uid, uid if gid is None else gid)
    return path


def checked_extract(path, destination, database):
    with tarfile.open(path, 'r:') as tar:
        seen = set()
        for item in tar:
            parts = Path(item.name).parts
            require(bool(parts) and parts[0] == database and '..' not in parts and item.name not in seen
                    and (item.isfile() or item.isdir()) and not item.issparse(), 'Unexpected filestore archive member')
            seen.add(item.name)
        tar.extractall(destination, filter='data')
    root = destination / database
    for path in [root, *root.rglob('*')]:
        os.chown(path, 101, 101)
    return root


def stream_file(command, path, timeout=120):
    with path.open('xb') as stream:
        run(*command, stdout=stream, timeout=timeout)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.stat().st_size > 100000, 'Snapshot file is unexpectedly small')


def now():
    return dt.datetime.now(dt.timezone.utc)


def SQL(db, user, database, statement, timeout=35):
    return dc('exec', '-i', db, 'psql', '-XAtq', '-v', 'ON_ERROR_STOP=1', '-U', user, '-d', database,
              data=statement.encode(), timeout=timeout)


def query_readonly(db, administrator, name):
    return lambda statement: SQL(db, administrator, name,
                                 "BEGIN READ ONLY; SET LOCAL statement_timeout='20s'; " + statement + '; COMMIT;')


def session_oid(db, user, name):
    return SQL(db, user, 'postgres', "SELECT oid FROM pg_database WHERE datname='%s';" % name)


def idle_sessions(db, user, databases):
    require(databases and all(re.fullmatch(r'jakh_[a-z0-9_]+', name) for name in databases), 'Invalid database name')
    listing = ','.join("'%s'" % name for name in databases)
    statement = """BEGIN READ ONLY; SET LOCAL statement_timeout='3s';
        SELECT count(*) FILTER (WHERE backend_type = 'autovacuum worker'),
               count(*) FILTER (WHERE backend_type IS DISTINCT FROM 'autovacuum worker'),
               (SELECT count(*) FROM pg_prepared_xacts WHERE database IN (%s))
        FROM pg_stat_activity WHERE datname IN (%s); COMMIT;""" % (listing, listing)
    until = time.monotonic() + 25
    while True:
        workers, other, prepared = map(int, SQL(db, user, 'postgres', statement, timeout=5).split('|'))
        require(not (other or prepared), 'Database still in use: %s session(s), %s prepared transaction(s)' % (other, prepared))
        if workers == 0:
            return
        require(time.monotonic() < until, 'PostgreSQL autovacuum did not finish')
        time.sleep(0.5)


def swap_databases(db, user, first, retained, target):
    for name in (first, retained, target):
        require(re.fullmatch(r'jakh_[a-z0-9_]+', name), 'Invalid database swap name')
    idle_sessions(db, user, (first, target))
    SQL(db, user, 'postgres', "BEGIN; SET LOCAL lock_timeout='5s'; ALTER DATABASE %s RENAME TO %s; "
        'ALTER DATABASE %s RENAME TO %s; COMMIT;' % (first, retained, target, first))


def module_states(query):
    rows = [line.split('|') for line in query(
        "SELECT name,latest_version,state FROM ir_module_module "
        "WHERE state IN ('installed','to install','to upgrade','to remove') ORDER BY name").splitlines()]
    return {name: (version, state) for name, version, state in rows}


def installed_versions(query):
    states = module_states(query)
    require(states and all(state == 'installed' for _v, state in states.values()),
            'A module is waiting to be installed, upgraded or removed')
    return {name: version for name, (version, _state) in states.items()}


def table_facts(query, last_move=None):
    """What an upgrade must not change at all: invoices and business record counts. last_move: only the
    entries up to this one, to compare the earlier entries after sample records were added."""
    limit = '' if last_move is None else 'WHERE id<=%d ' % last_move
    out = {'moves': hashlib.sha256(query('SELECT id,move_type,state,amount_total,currency_id,company_id '
                                         'FROM account_move %sORDER BY id' % limit).encode()).hexdigest()}
    out['business'] = [int(query('SELECT count(*) FROM %s' % table)) for table in
                       ('account_move', 'account_move_line', 'sale_order', 'purchase_order',
                        'project_project', 'res_company', 'hr_employee')]
    return out


def account_facts(query):
    """Who can sign in and what they belong to: compared by accounts_ok."""
    users = {}
    for line in query('SELECT id,login,password,active,partner_id,company_id FROM res_users ORDER BY id').splitlines():
        users[int(line.split('|', 1)[0])] = hashlib.sha256(line.encode()).hexdigest()
    pairs = lambda sql: [list(map(int, line.split('|'))) for line in query(sql).splitlines()]
    return {'users': users, 'companies': pairs('SELECT user_id,cid FROM res_company_users_rel ORDER BY 1,2'),
            'groups': pairs('SELECT uid,gid FROM res_groups_users_rel ORDER BY 1,2')}


def records_of_modules(query, model, modules):
    """IDs of the given model's records that these modules' data files created."""
    if not modules:
        return set()
    listing = ','.join("'%s'" % name for name in sorted(modules) if MODULE.fullmatch(name))
    return {int(x) for x in query("SELECT res_id FROM ir_model_data WHERE model='%s' AND module IN (%s)"
                                  % (model, listing)).splitlines()}


def attachments(query, folder):
    """Every stored attachment: present, the recorded size, the recorded checksum."""
    result = {}
    for row in query("SELECT id,store_fname,coalesce(checksum,''),coalesce(file_size,0) FROM ir_attachment "
                     "WHERE store_fname IS NOT NULL AND coalesce(url,'') NOT LIKE '/web/assets/%' ORDER BY id").splitlines():
        _ident, filename, checksum, size = row.split('|')
        require(re.fullmatch(r'[a-f0-9]{2}/[a-f0-9]{40}', filename), 'Unexpected attachment path')
        path = folder / filename
        require(path.resolve() == path and path.is_file() and path.stat().st_size == int(size),
                'Attachment is missing or has the wrong size')
        if filename not in result:
            with path.open('rb') as stream:
                result[filename] = digest_of(stream, 'sha1')
        require(result[filename] == checksum, 'Attachment content differs')
    return result


GUIDED_HOST = Path('/etc/jakh-assistant-demo/runtime')
GUIDED_TARGET = '/run/control/guided-demo'


def validate_mounts(mounts):
    base = set(mounts) - {GUIDED_TARGET}
    require(base == LIVE_MOUNTS, 'Unexpected mount layout')
    if GUIDED_TARGET in mounts:
        item = mounts[GUIDED_TARGET]
        require(item['Type'] == 'bind' and not item['RW'] and item['Source'] == str(GUIDED_HOST),
                'Unexpected guided demo mount')
    if GUIDED_HOST.exists() or GUIDED_TARGET in mounts:
        info = GUIDED_HOST.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_gid == 101
                and stat.S_IMODE(info.st_mode) == 0o440, 'Check guided demo file permissions')


def copy_mount(mount, replacement=None):
    destination, kind = mount['Destination'], mount['Type']
    require(kind in ('bind', 'volume'), 'Unsupported mount type')
    source = str(replacement if replacement is not None else mount['Name'] if kind == 'volume' else mount['Source'])
    require(',' not in source and ',' not in destination, 'Unsafe mount description')
    return ['--mount', 'type=%s,src=%s,dst=%s' % (kind, source, destination)
            + (',readonly' if not mount['RW'] else '') + (',volume-nocopy' if kind == 'volume' else '')]


def http_probes(host, hostname, port=None, mode='erp'):
    paths = [('/web/login?lang=en_US', 200), ('/web/login?lang=ar_001', 200), ('/websocket', 101)]
    if port == GATEWAY_PORT and mode == 'erp':
        paths.append(('/web/database/manager', 404))
    for path, expected in paths:
        headers = {'Host': hostname}
        if expected == 101:
            headers.update({'Connection': 'Upgrade', 'Upgrade': 'websocket', 'Sec-WebSocket-Version': '13',
                            'Sec-WebSocket-Key': base64.b64encode(os.urandom(16)).decode(),
                            'Origin': 'https://' + hostname})
        conn = http.client.HTTPConnection(host, port or (8072 if expected == 101 else 8069), timeout=7)
        try:
            conn.request('GET', path, headers=headers)
            response = conn.getresponse()
            require(response.status == (503 if mode == 'maintenance' else expected),
                    'Unexpected ERP answer for %s: %s' % (path, response.status))
            if mode == 'erp' and expected == 200:
                require(b'jakh-login-shell' in response.read(2000000), 'ERP sign-in page missing')
        finally:
            conn.close()


def other_routes():
    states = []
    for hostname in OTHER_SITES:
        conn = http.client.HTTPConnection('127.0.0.1', GATEWAY_PORT, timeout=7)
        try:
            conn.request('GET', '/', headers={'Host': hostname})
            status = conn.getresponse().status
            require(status in (200, 301, 302, 303, 307, 308, 401, 403), '%s answered %s' % (hostname, status))
            states.append(status)
        finally:
            conn.close()
    return tuple(states)


def pdf_health(app):
    probe = '''import http.client,json,os,urllib.parse
u=urllib.parse.urlsplit(os.environ['JAKH_PDF_SERVICE_URL'])
assert u.scheme=='http'
h=http.client.HTTPConnection(u.hostname,u.port,timeout=5)
h.request('GET','/health')
a=h.getresponse()
j=json.loads(a.read(4096))
assert a.status==200 and j['ok'] is True and j['browser'] is True
print('ok')
'''
    require(dc('exec', app, PYTHON, '-IBc', probe) == 'ok', 'PDF service health failed')


def guard_marker(app):
    info = inspect('container', app)
    data = dc('logs', '--since', info['State']['StartedAt'], app, timeout=15)
    lines = [x.split(' ', 1)[1] for x in data.splitlines() if x.startswith('JAKH_PROMOTION_START_GUARD ')]
    require(len(lines) == 1 and json.loads(lines[0]).get('verified') is True, 'The start guard did not pass')


def bucket_hash(path):
    with subprocess.Popen(['gcloud', '--quiet', 'storage', 'cat', path], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as handle:
        try:
            digest = digest_of(handle.stdout)
            require(handle.wait(timeout=100) == 0, 'Offsite read failed')
            return digest
        except BaseException:
            if handle.poll() is None:
                handle.kill()
            raise


def upload_golden(folder, pointer):
    match = re.fullmatch(r'(gs://[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*/demo-golden)/[A-Za-z0-9_-]+/?', pointer['bucket'])
    require(match is not None, 'The golden copy bucket path differs')
    destination = match[1] + '/' + folder.name + '/'
    for filename in ('database.dump', 'filestore.tar', 'manifest.json'):
        run('gcloud', '--quiet', 'storage', 'cp', '--if-generation-match=0', folder / filename,
            destination + filename, timeout=300)
        require(bucket_hash(destination + filename) == sha(folder / filename), 'Offsite golden checksum differs')
    return destination


def check_pair(folder, files, manifest, database):
    require(set(manifest['files']) == set(files) and manifest['database'] == database, 'Copy manifest differs')
    for name in files:
        path = folder / name
        require(path.is_file() and path.resolve() == path and path.stat().st_size == manifest['files'][name]['bytes'] > 0
                and sha(path) == manifest['files'][name]['sha256'], 'Copy file differs: ' + name)


def service_value(unit, field):
    return run('systemctl', 'show', unit, '-p', field, '--value')


def unit_time(unit, field):
    value = service_value(unit, field)
    require(value and value != 'n/a', 'No %s recorded for %s' % (field, unit))
    return dt.datetime.fromtimestamp(int(run('date', '-u', '-d', value, '+%s')), dt.timezone.utc)


# ---- what is on the server now --------------------------------------------------------------

def observe(own_unit=None):
    """The live demo as the reset and backup tools record it, checked to agree. Read-only."""
    require(os.geteuid() == 0, 'Run as root (sudo)')
    active = [line.split()[0] for line in run('systemctl', 'list-units', '--type=service',
              '--state=active,activating,deactivating,reloading', '--no-legend', '--plain', 'jakh-*').splitlines() if line]
    active = [unit for unit in active if unit != (own_unit or '') + '.service']
    require(not active, 'Another JAKH job is running: ' + ', '.join(active))
    rc, bc = read_json(RESET_CONFIG), read_json(BACKUP_CONFIG)
    pointer_path = STATE / 'golden.json'
    pointer_bytes = pointer_path.read_bytes()
    pointer = json.loads(pointer_bytes)
    database = rc['database']
    require(database == bc.get('database', database) and rc['db_container'] == bc['db_container'],
            'Reset and backup configuration disagree')
    erp = pointer.get('erp') or {}
    live = inspect('container', erp.get('app') or '-')
    require(live['State']['Running'] and live['Image'] == erp.get('image'),
            'The running demo ERP is not the one the golden copy records')
    net, alias = rc['app_network'], rc['app_alias']
    network = inspect('network', net)
    owners = [cid for cid in network['Containers'] or {}
              if alias in (inspect('container', cid)['NetworkSettings']['Networks'][net].get('Aliases') or [])]
    require(owners == [live['Id']], 'The gateway does not route to the recorded ERP alone')
    gateway = inspect('container', rc['gateway'])
    require(gateway['State']['Running'] and gateway['Id'] in network['Containers'], 'Gateway not running')
    pg = inspect('container', rc['db_container'])
    require(pg['State']['Running'], 'PostgreSQL not running')
    administrator = next(v.split('=', 1)[1] for v in pg['Config']['Env'] if v.startswith('POSTGRES_USER='))
    mounts = {m['Destination']: m for m in live['Mounts']}
    validate_mounts(mounts)
    volume = mounts['/var/lib/jakh-odoo']
    require(volume['Type'] == 'volume' and volume['RW'] and volume['Name'] == rc['data_volume'], 'Data volume differs')
    facts_path = Path(mounts['/run/control/facts.json']['Source'])
    require(sha(facts_path) in live['Config']['Cmd'], 'Live launcher facts are not the pinned ones')
    facts = read_json(facts_path)
    golden = STATE / 'golden' / pointer['stamp']
    check_pair(golden, ['database.dump', 'filestore.tar'], read_json(golden / 'manifest.json'), database)
    require(set(live['NetworkSettings']['Networks']) == {live['HostConfig']['NetworkMode'], net, PDF_NETWORK},
            'Unexpected ERP network layout')
    ram = int(re.search(r'^MemAvailable:\s+(\d+) kB', Path('/proc/meminfo').read_text(), re.M)[1]) * 1024
    docker_root = dc('info', '--format', '{{.DockerRootDir}}')
    space = min(shutil.disk_usage(x).free for x in ('/', volume['Source'], docker_root))
    return dict(rc=rc, bc=bc, pointer_path=pointer_path, pointer_bytes=pointer_bytes, pointer=pointer,
                database=database, live=live, net=net, gateway=gateway, pg=pg, administrator=administrator,
                volume=volume, facts=facts, golden=golden, ram=ram, space=space,
                hostname=rc.get('hostname') or 'demo.jakh.net')


def backup_today(ctx):
    """Today's scheduled backup: succeeded, present and intact here and offsite. A test restore
    of the backups has run since the live release started."""
    require(service_value('jakh-backup.service', 'Result') == 'success', 'The last scheduled backup failed')
    started = unit_time('jakh-backup.service', 'ExecMainStartTimestamp')
    require(now() - started < dt.timedelta(hours=26), 'No scheduled backup in the last 26 hours')
    folders = [f for f in BACKUPS.iterdir() if re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{6}Z', f.name)
               and dt.timedelta(0) <= dt.datetime.strptime(f.name, '%Y-%m-%dT%H%M%SZ').replace(
                   tzinfo=dt.timezone.utc) - started <= dt.timedelta(minutes=30)]
    require(len(folders) == 1, 'Cannot find the one local folder of the last scheduled backup')
    folder = folders[0]
    manifest = read_json(folder / 'manifest.json')
    dump = ctx['database'] + '.dump'
    check_pair(folder, [dump, 'data.tar.gz'], manifest, ctx['database'])
    dest = ctx['bc']['bucket'].rstrip('/')
    require(not ctx['bc'].get('tenant') and re.fullmatch(r'gs://[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*', dest),
            'Unexpected offsite backup destination')
    for name in ('manifest.json', dump, 'data.tar.gz'):
        require(bucket_hash('%s/daily/%s/%s' % (dest, folder.name, name)) == sha(folder / name),
                'The offsite copy of the last backup differs')
    require(service_value('jakh-backup-verify.service', 'Result') == 'success', 'The last backup restore check failed')
    created = dt.datetime.fromisoformat(ctx['live']['Created'][:19]).replace(tzinfo=dt.timezone.utc)
    require(unit_time('jakh-backup-verify.service', 'ExecMainStartTimestamp') > created,
            'No backup restore check since the live release: run sudo systemctl start jakh-backup-verify.service first')
    return folder


def probe_image(image, revision):
    """The candidate: this exact image, built from this commit for amd64, a clean build whose JAKH
    addons are exactly this source folder's."""
    require(IMAGE_ID.fullmatch(image or '') and REVISION.fullmatch(revision or ''), 'Exact image ID and commit required')
    info = inspect('image', image)
    require(info['Id'] == image and info['Architecture'] == 'amd64' and info['Os'] == 'linux'
            and (info['Config'].get('Labels') or {}).get('org.opencontainers.image.revision') == revision
            and not info['Config'].get('Volumes'), 'The candidate image is not the clean amd64 build of this commit')
    found = json.loads(dc('run', '--rm', '--pull=never', '--network', 'none', '--read-only', '--user', '101:101',
                          '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--entrypoint', PYTHON,
                          image, '-IBc', PROBE, timeout=60))
    require(not found['overlays'], 'The candidate is an overlay build, not a clean build')
    source = HERE.parents[1] / 'addons'
    ours = {}
    for folder in sorted(source.iterdir()):
        if folder.name.startswith('jakh_') and (folder / '__manifest__.py').is_file():
            values = ast.literal_eval((folder / '__manifest__.py').read_text())
            ours[folder.name] = {'version': values.get('version'), 'depends': sorted(values.get('depends') or [])}
    require(found['addons'] == ours, "The candidate's JAKH addons differ from this source folder")
    launcher = load_launcher()
    require(set(ours) == set(launcher.JAKH_MODULES), 'The launcher release block does not list these addons')
    return found


def readiness(args, own_unit=None):
    names(args.run)
    ctx = observe(own_unit)
    db, admin, database = ctx['rc']['db_container'], ctx['administrator'], ctx['database']
    query = query_readonly(db, admin, database)
    installed = installed_versions(query)
    found = probe_image(args.image, args.commit)
    plan = module_plan(installed, found['addons'], found['included'])
    require(int(query('SELECT pg_database_size(current_database())')) < 1024 ** 3, 'The demo database exceeds 1 GiB')
    require(json.loads(query("SELECT json_build_array(datacl,datconnlimit)::text FROM pg_database "
                             "WHERE datname=current_database()")) == [None, -1],
            'The database has custom grants or connection limits')
    require(query("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' "
                  "AND c.relkind IN ('r','p','S','v','m','f') AND c.relowner<>(SELECT datdba FROM pg_database "
                  "WHERE datname=current_database())") == '0', 'Database objects have several owners')
    require(ctx['ram'] >= 5 * 1024 ** 3 and ctx['space'] >= 12 * 1024 ** 3,
            'Needs 5 GiB memory and 12 GiB disk free; now %.1f and %.1f' % (ctx['ram'] / 1024 ** 3, ctx['space'] / 1024 ** 3))
    n = names(args.run)
    occupied = set(dc('ps', '-a', '--format', '{{.Names}}').splitlines()) & {
        n['app'], n['app'] + '-private', n['maint'], n['scratch_pg'], n['upgrader']}
    require(not occupied, 'Names of this run are already used: ' + ', '.join(sorted(occupied)))
    require(not any(session_oid(db, admin, x) for x in (n['old_db'], n['new_db'])), 'Database names of this run are used')
    store = Path(ctx['volume']['Source']) / 'filestore' / database
    require(store.is_dir() and not any(os.path.lexists(store.with_name(x)) for x in (n['kept_store'], n['staged_store'])),
            'Filestore names of this run are used')
    backup = backup_today(ctx)
    projected = {**installed, **{k: v[1] for k, v in plan['upgrades'].items()},
                 **{k: (found['addons'].get(k) or {}).get('version') or '20.0.1.0' for k in plan['installs']}}
    facts_for(ctx['facts'], load_launcher(), args.image, args.commit, found['runtime_manifest_sha256'], projected)
    return ctx, plan, found, backup


def add_examples(scratch, run_name, name, image, mounts, database, work, sample):
    """Fill the newly added screens of the copy with one script's sample records, then check them in another
    process. The script refuses every database but the marked demonstration company, queues no mail and
    changes nothing when the examples are already there, so it is part of every release."""
    query = query_readonly(scratch, 'postgres', database)
    before = {'tables': table_facts(query), 'accounts': account_facts(query), 'modules': module_states(query)}
    last_move, last_user = (int(query('SELECT coalesce(max(id),0) FROM %s' % table)) for table in ('account_move', 'res_users'))
    scripts, changes = HERE.parents[1] / 'scripts', account_changes(query, sample)
    for step in (sample, sample + '-verify'):
        runner = dc('create', '-i', '--pull=never', '--name', '%s-%s' % (name, step), '--label', 'jakh.release=' + run_name,
                    '--network', 'none', '--read-only', '--user', '101:101', '--cap-drop', 'ALL',
                    '--security-opt', 'no-new-privileges', '--memory', '2g', '--log-driver', 'none',
                    '-e', 'HOME=/tmp', '-e', 'XDG_CACHE_HOME=/tmp', '-e', 'PYTHONDONTWRITEBYTECODE=1',
                    '--tmpfs', '/tmp:rw,size=256m,mode=1777', *mounts,
                    '--mount', 'type=bind,src=%s,dst=/run/demo-scripts,readonly' % scripts,
                    '--entrypoint', PYTHON, image, '-B', ERP, 'shell', '-c', '/run/upgrade.conf', '-d', database, '--no-http')
        output = work / ('examples-%s.private.log' % step)
        try:
            with output.open('xb') as stream:
                result = subprocess.run([*DCLI, 'start', '-ai', runner], input=EXAMPLES[step].encode(), stdout=stream,
                                        stderr=subprocess.STDOUT, timeout=900, check=False)
            state = inspect('container', runner)['State']
            said = output.read_text(errors='replace')
            reasons = re.findall(r'(?m)^[\w.]*(?:Error|Exception)\b.*', said) or ['no reason given']
            require(not result.returncode and not state['ExitCode'] and EXAMPLES_DONE % step in said,
                    '%s (details in %s, root only)' % (reasons[-1][:400], output.name))
            for line in re.findall(r'(?m)^JAKH SKIPPED (.*)', said):
                log('SKIPPED ' + line[:400])
        except subprocess.TimeoutExpired:
            raise Hold('%s took more than 15 minutes' % step) from None
        finally:
            if inspect('container', runner)['State']['Running']:
                dc('stop', '-t', '12', runner, timeout=25)
    after = {'tables': table_facts(query), 'accounts': account_facts(query),
             'earlier_moves': table_facts(query, last_move)['moves']}
    require(examples_ok(before, after, changes) and module_states(query) == before['modules'],
            'they changed earlier invoices, accounts, memberships or modules')
    require(query("SELECT count(*) FROM res_users WHERE id>%d AND (login NOT LIKE 'view-as.%%' OR coalesce(password,'')<>'')"
                  % last_user) == '0', 'they added an account that somebody can sign in with')


def add_or_leave_out(scratch, owner, database, store, sample, add):
    """Whether the sample records are in the copy. When they cannot be added, the copy is put back as it was and the
    release goes on without them: samples must not hold up a release (30 December 2026)."""
    kept, files = database + '_without', files_at(store)
    SQL(scratch, 'postgres', 'postgres', 'CREATE DATABASE %s OWNER %s TEMPLATE %s;' % (kept, owner, database), timeout=180)
    try:
        add(sample)
    except Hold as error:
        SQL(scratch, 'postgres', 'postgres', 'DROP DATABASE %s;' % database, timeout=60)
        SQL(scratch, 'postgres', 'postgres', 'ALTER DATABASE %s RENAME TO %s;' % (kept, database))
        for name in set(files_at(store)) - set(files):
            (store / name).unlink()
        require(files_at(store) == files, 'The copy could not be put back as it was before the %s samples' % sample)
        log('LEFT OUT the %s sample records: %s' % (sample, error))
        return False
    SQL(scratch, 'postgres', 'postgres', 'DROP DATABASE %s;' % kept, timeout=60)
    log('PASS the %s sample records are there; earlier invoices and accounts are unchanged' % sample)
    return True


# ---- the upgrade, on a copy with no network --------------------------------------------------

def upgrade_copy(ctx, pair, work, image, plan, addons, run_name, suffix='', before=None, samples=tuple(SAMPLES)):
    """Restore a database dump and filestore archive into a networkless PostgreSQL, upgrade it
    with the candidate, add the sample records, check it and dump it. Returns the upgraded dump, filestore,
    versions and what the copy now holds."""
    database, owner = ctx['database'], ctx['facts']['db_role']
    n = names(run_name)
    scratch_name, upgrader_name = n['scratch_pg'] + suffix, n['upgrader'] + suffix
    lab = work / 'clone'
    lab.mkdir(mode=0o700)
    socket_dir = shared_dir(lab / 'socket', 0o755, 999)
    data = shared_dir(lab / 'data', 0o755, 101)
    files = shared_dir(data / 'filestore', 0o700, 101)
    store = checked_extract(pair / 'filestore.tar', files, database)
    scratch = dc('create', '--pull=never', '--name', scratch_name, '--label', 'jakh.release=' + run_name,
                 '--network', 'none', '--read-only', '--user', '999:999', '--cap-drop', 'ALL',
                 '--security-opt', 'no-new-privileges', '--memory', '3g', '--tmpfs', '/tmp:rw,size=32m,mode=1777',
                 '--tmpfs', '/var/run/postgresql:rw,mode=0700,uid=999,gid=999',
                 '--tmpfs', '/var/lib/postgresql/data:rw,size=2400m,mode=0700,uid=999,gid=999',
                 '--mount', 'type=bind,src=%s,dst=/copy-socket' % socket_dir,
                 '--env', 'POSTGRES_HOST_AUTH_METHOD=trust', '--env', 'POSTGRES_INITDB_ARGS=--auth-local=trust',
                 '--env', 'POSTGRES_USER=postgres', '--log-driver', 'none', ctx['pg']['Image'], 'postgres',
                 '-c', 'listen_addresses=', '-c', 'unix_socket_directories=/var/run/postgresql,/copy-socket',
                 '-c', 'shared_buffers=64MB')
    try:
        dc('start', scratch)
        for _ in range(45):
            if (socket_dir / '.s.PGSQL.5432').is_socket():
                try:
                    if SQL(scratch, 'postgres', 'postgres', 'SELECT 1') == '1':
                        break
                except Hold:
                    pass
            time.sleep(1)
        else:
            raise Hold('The networkless PostgreSQL did not start')
        require(MODULE.fullmatch(owner) and owner != 'postgres', 'Unexpected database owner')
        password = secrets.token_urlsafe(48)
        SQL(scratch, 'postgres', 'postgres', "CREATE ROLE %s LOGIN NOINHERIT PASSWORD '%s';" % (owner, password))
        SQL(scratch, 'postgres', 'postgres', 'CREATE DATABASE %s OWNER %s TEMPLATE template0;' % (database, owner))
        restore(scratch, 'postgres', database, owner, pair / 'database.dump')
        query = query_readonly(scratch, 'postgres', database)
        states = module_states(query)
        initial = {name: version for name, (version, state) in states.items()}
        require(all(state == 'installed' for _v, state in states.values()), 'The copy has modules half-installed')
        facts, accounts, stored = table_facts(query), account_facts(query), attachments(query, store)
        if before is not None:
            require(facts == before['tables'] and accounts == before['accounts'] and stored == before['attachments']
                    and initial == before['modules'], 'The copy restored differently from the live data it was taken from')
        log('PASS copy restored and checked on a PostgreSQL with no network')
        conf = lab / 'upgrade.conf'
        persist(conf, ('[options]\naddons_path=%s/vendor/jakh_erp/addons,%s/addons\n'
                       'data_dir=/var/lib/jakh-odoo\ndb_host=/run/copy-db\ndb_port=5432\ndb_user=%s\n'
                       'db_name=%s\ndb_password=%s\nadmin_passwd=%s\n'
                       'list_db=False\nworkers=0\nmax_cron_threads=0\nwith_demo=False\n'
                       % (RUNTIME, RUNTIME, owner, database, password, secrets.token_urlsafe(48))).encode(), 0o400, 101)
        command = []
        if plan['upgrades']:
            # Without the second option an update keeps every Arabic text that the database already has, also one corrected since.
            command += ['-u', ','.join(sorted(plan['upgrades'])), '--i18n-overwrite']
        if plan['installs']:
            command += ['-i', ','.join(plan['installs'])]
        runner = dc('create', '--pull=never', '--name', upgrader_name, '--label', 'jakh.release=' + run_name,
                    '--network', 'none', '--read-only', '--user', '101:101', '--cap-drop', 'ALL',
                    '--security-opt', 'no-new-privileges', '--memory', '2g', '--log-driver', 'none',
                    '-e', 'HOME=/tmp', '-e', 'XDG_CACHE_HOME=/tmp', '--tmpfs', '/tmp:rw,size=256m,mode=1777',
                    '--mount', 'type=bind,src=%s,dst=/run/copy-db,readonly' % socket_dir,
                    '--mount', 'type=bind,src=%s,dst=/run/upgrade.conf,readonly' % conf,
                    '--mount', 'type=bind,src=%s,dst=/var/lib/jakh-odoo' % data,
                    '--entrypoint', PYTHON, image, '-B', ERP, '-c', '/run/upgrade.conf', '-d', database,
                    *command, '--stop-after-init', '--no-http')
        try:
            output = work / 'upgrade.private.log'
            with output.open('xb') as stream:
                result = subprocess.run([*DCLI, 'start', '-a', runner], stdout=stream, stderr=subprocess.STDOUT,
                                        timeout=900, check=False)
            state = inspect('container', runner)['State']
            if result.returncode or state['ExitCode']:
                tail = output.read_text(errors='replace')[-20000:]
                classes = sorted(set(re.findall(r'(?m)^([A-Za-z][A-Za-z0-9_.]*(?:Error|Exception)):', tail)))
                frames = re.findall(r'File "[^"]*/([^/"]+)", line (\d+)', tail)[-4:]
                log('Upgrade exit %s %s frames %s' % (state['ExitCode'], ','.join(classes),
                                                      ','.join('%s:%s' % f for f in frames)))
                raise Hold('The upgrade on the copy failed (details in upgrade.private.log, root only)')
        finally:
            if inspect('container', runner)['State']['Running']:
                dc('stop', '-t', '12', runner, timeout=25)
        versions = check_upgraded(initial, module_states(query), plan, addons)
        require(table_facts(query) == facts, 'The upgrade changed invoices or business record counts')
        new_modules = set(versions) - set(initial)
        require(accounts_ok(accounts, account_facts(query), records_of_modules(query, 'res.users', new_modules),
                            records_of_modules(query, 'res.groups', new_modules)),
                'The upgrade changed existing accounts or memberships beyond what the new apps add')
        after = attachments(query, store)
        require(all(after.get(name) == digest for name, digest in stored.items()),
                'The upgrade changed or lost stored attachments')
        add = partial(add_examples, scratch, run_name, upgrader_name + '-examples', image, [
            '--mount', 'type=bind,src=%s,dst=/run/copy-db,readonly' % socket_dir,
            '--mount', 'type=bind,src=%s,dst=/run/upgrade.conf,readonly' % conf,
            '--mount', 'type=bind,src=%s,dst=/var/lib/jakh-odoo' % data], database, work)
        added = [sample for sample in samples if add_or_leave_out(scratch, owner, database, store, sample, add)]
        result_facts, result_accounts, after = table_facts(query), account_facts(query), attachments(query, store)
        require(all(after.get(name) == digest for name, digest in stored.items()),
                'The sample records changed or lost stored attachments')
        dump = work / 'upgraded.dump'
        stream_file((*DCLI, 'exec', scratch, 'pg_dump', '-Fc', '-U', 'postgres', database), dump, 300)
        # The switch-over restores this dump into the live server: do it here first, with the same
        # command and PostgreSQL's default limits, and compare.
        reload = database + '_reload'
        SQL(scratch, 'postgres', 'postgres', 'CREATE DATABASE %s OWNER %s TEMPLATE template0;' % (reload, owner))
        restore(scratch, 'postgres', reload, owner, dump)
        reloaded = query_readonly(scratch, 'postgres', reload)
        require(table_facts(reloaded) == result_facts and installed_versions(reloaded) == versions
                and account_facts(reloaded) == result_accounts, 'The upgraded dump does not restore the same')
        SQL(scratch, 'postgres', 'postgres', 'DROP DATABASE %s;' % reload)
        log('PASS upgraded on the copy: %d upgraded, %d installed, accounts and attachments unchanged'
            % (len(plan['upgrades']), len(set(versions) - set(initial))))
        return dump, store, versions, {'tables': result_facts, 'accounts': result_accounts, 'samples': added}
    finally:
        if exists('container', scratch) and inspect('container', scratch)['State']['Running']:
            dc('stop', '-t', '15', scratch, timeout=30)


def rehearse(args):
    """The current golden copy upgraded on a copy: proves the upgrade and makes the new golden
    copy the nightly reset will use. Changes nothing live."""
    n = names(args.run)
    ctx, plan, found, _backup = readiness(args, n['rehearsal_unit'])
    work = n['work']
    require(not os.path.lexists(work), 'This run already has a folder: choose the next run number')
    ROOT.mkdir(mode=0o700, exist_ok=True)
    require(ROOT.stat().st_uid == 0 and stat.S_IMODE(ROOT.stat().st_mode) == 0o700, 'Release folder access differs')
    work.mkdir(mode=0o700)
    rehearsal = work / 'rehearsal'
    rehearsal.mkdir(mode=0o700)
    dump, store, versions, result = upgrade_copy(ctx, ctx['golden'], rehearsal, args.image, plan, found['addons'],
                                                   args.run, '-rehearsal')
    golden = rehearsal / 'golden'
    golden.mkdir(mode=0o700)
    os.replace(dump, golden / 'database.dump')
    with (golden / 'filestore.tar').open('xb') as stream:
        run('tar', '-C', store.parent, '-cf', '-', ctx['database'], stdout=stream, timeout=300)
    old_manifest = read_json(ctx['golden'] / 'manifest.json')
    persist(golden / 'manifest.json', json_bytes(golden_manifest(ctx['database'], old_manifest['owner'], golden)))
    launcher = load_launcher()
    facts = facts_for(ctx['facts'], launcher, args.image, args.commit, found['runtime_manifest_sha256'], versions)
    require(set(versions) <= set(found['included']), 'An installed module is not in the candidate image')
    receipt = {'run': args.run, 'image': args.image, 'commit': args.commit, 'plan': plan, 'versions': versions,
               'samples': result['samples'],
               'runtime_manifest_sha256': found['runtime_manifest_sha256'],
               'launcher_sha256': facts['launcher_sha256'], 'release': facts['release'],
               'live_app': ctx['live']['Id'], 'live_image': ctx['live']['Image'],
               'golden_source': ctx['pointer']['stamp'], 'pointer_sha256': hashlib.sha256(ctx['pointer_bytes']).hexdigest(),
               'golden_manifest_sha256': sha(golden / 'manifest.json'), 'finished': now().isoformat()}
    persist(work / 'rehearsal.json', json_bytes(receipt))
    shutil.rmtree(rehearsal / 'clone')
    log('REHEARSED ' + json.dumps({k: receipt[k] for k in ('run', 'commit', 'plan', 'samples', 'golden_source')}, sort_keys=True))


def own_service(unit, *arguments):
    """This tool as its own systemd unit, so a dropped Cloud Shell does not stop it halfway."""
    run('systemd-run', '--unit', unit, '--collect', '--property=KillMode=mixed', '--property=TimeoutStopSec=900',
        sys.executable, '-IB', Path(__file__).resolve(), *arguments)


def start_rehearsal(args):
    """Start the rehearsal as its own unit, or find the one that runs, and show its lines until it ends."""
    n = names(args.run)
    unit, done = n['rehearsal_unit'], n['work'] / 'rehearsal.json'

    def running():
        return subprocess.run(['systemctl', 'is-active', unit], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                              timeout=20).stdout.strip() in ('active', 'activating', 'deactivating', 'reloading')
    if done.is_file():
        log('PASS this run is rehearsed already')
        return
    if running():
        log('It is still running; following it')
    else:
        require(not os.path.lexists(n['work']), 'This run already has a folder: choose the next run number')
        own_service(unit, 'rehearse', '--run', args.run, '--image', args.image, '--commit', args.commit)
        log('STARTED %s on the server. If this screen closes, give the same command again' % unit)
    lines = subprocess.Popen(['journalctl', '-u', unit, '-o', 'cat', '-n', '200', '-f'])
    try:
        while running():
            time.sleep(2)
        time.sleep(1)
    finally:
        lines.terminate()
        lines.wait(timeout=10)
    require(done.is_file(), 'The rehearsal did not finish: the lines above say why')


# ---- the switch-over -------------------------------------------------------------------------

def prepare_candidate(app, image, network, replacements, facts_sha, name, run_name, private=False):
    """The new container: the live one's exact hardening, mounts and limits, the candidate image,
    the new launcher and facts; privately with no published port and no cron."""
    cfg, hc = app['Config'], app['HostConfig']
    command = cfg['Cmd'].copy()
    require(command[:3] == ['-B', '/run/control/promoted_launcher.py', 'serve'], 'Missing reviewed launcher command')
    if '--cron-threads' in command:
        index = command.index('--cron-threads') + 1
        require(command[index] in ('0', '1'), 'Unexpected cron concurrency')
        if private:
            command[index] = '0'
    elif private:
        command.extend(['--cron-threads', '0'])
    require('--workers' in command and command[command.index('--workers') + 1] in {'2', '3', '4'}, 'Unexpected workers')
    command[command.index('--facts-sha256') + 1] = facts_sha
    defaults = inspect('image', app['Image'])['Config'].get('Env') or []
    overrides = [value for value in cfg['Env'] if value not in defaults]
    require({value.split('=', 1)[0] for value in overrides} == {'JAKH_PDF_SERVICE_URL', 'JAKH_PDF_SERVICE_TOKEN_FILE'},
            'Unexpected environment overrides')
    require(cfg['User'] == '101:101' and hc['ReadonlyRootfs'] and 'ALL' in hc['CapDrop'], 'ERP hardening differs')
    require(hc['RestartPolicy']['Name'] == 'unless-stopped' and not hc['AutoRemove'], 'Restart policy differs')
    require(not hc['Privileged'] and hc['NetworkMode'] == network and not hc.get('Devices') and not hc.get('CapAdd')
            and not hc.get('Links') and not hc.get('VolumesFrom'), 'ERP isolation differs')
    require(set(hc['PortBindings'] or {}) <= {'8069/tcp'}, 'Unexpected published port')
    args = ['create', '--pull=never', '--name', name + ('-private' if private else ''), '--label', 'jakh.release=' + run_name,
            '--user', '101:101', '--read-only', '--cap-drop', 'ALL', '--restart', 'unless-stopped',
            '--network', network, '--entrypoint', PYTHON]
    if hc.get('Init') is True:
        args += ['--init']
    for option in hc.get('SecurityOpt') or []:
        require(option in ('no-new-privileges', 'no-new-privileges:true'), 'Unknown security option')
        args += ['--security-opt', option]
    require(any(x.startswith('no-new-privileges') for x in hc.get('SecurityOpt') or []), 'Missing no-new-privileges')
    for destination, value in (hc.get('Tmpfs') or {}).items():
        require(destination in ('/tmp', '/run'), 'Unexpected tmpfs')
        args += ['--tmpfs', destination + ':' + value]
    for host in hc.get('ExtraHosts') or []:
        args += ['--add-host', host]
    for container_port, entries in (hc.get('PortBindings') or {}).items():
        for entry in entries:
            require(entry['HostIp'] == '127.0.0.1' and entry['HostPort'].isdigit(), 'ERP port is not loopback-only')
            if not private:
                args += ['-p', '127.0.0.1:%s:%s' % (entry['HostPort'], container_port)]
    for value in overrides:
        args += ['--env', value]
    log_cfg = hc['LogConfig']
    require(log_cfg['Type'] in ('json-file', 'local'), 'Unexpected log driver')
    args += ['--log-driver', log_cfg['Type']]
    for key, value in log_cfg['Config'].items():
        require(key in ('max-size', 'max-file', 'compress'), 'Unexpected log configuration')
        args += ['--log-opt', '%s=%s' % (key, value)]
    for field, option in (('Memory', '--memory'), ('MemorySwap', '--memory-swap'), ('NanoCpus', '--cpus'),
                          ('PidsLimit', '--pids-limit'), ('ShmSize', '--shm-size')):
        value = hc.get(field)
        if isinstance(value, int) and value > 0:
            args += [option, str(value / 1_000_000_000) if field == 'NanoCpus' else str(value)]
    mounts = {m['Destination']: m for m in app['Mounts']}
    validate_mounts(mounts)
    if GUIDED_HOST.exists() and GUIDED_TARGET not in mounts:
        args += ['--mount', 'type=bind,src=%s,dst=%s,readonly' % (GUIDED_HOST, GUIDED_TARGET)]
    for destination, mount in mounts.items():
        require(mount['RW'] == (destination == '/var/lib/jakh-odoo'), 'Unexpected writable mount')
        args += copy_mount(mount, replacements.get(destination))
    cid = dc(*args, image, *command)
    made = inspect('container', cid)
    require(made['Image'] == image and made['Config']['Cmd'] == command and not made['State']['Running']
            and (not made['HostConfig']['PortBindings'] if private else made['HostConfig']['PortBindings'] == hc['PortBindings']),
            'The new container differs from the planned shape')
    return cid


def warm_assets(address, hostname):
    """Compile the stylesheets and script before the first browser asks; record the script the
    preview relay must deliver whole (its versioned path, size and SHA-256)."""
    from urllib.parse import urlsplit
    found = {}
    for asset, kinds in (('web.assets_web.min.css', {'text/css'}), ('web.assets_web.rtl.min.css', {'text/css'}),
                         ('web.assets_web.min.js', {'application/javascript', 'text/javascript'})):
        path = '/web/assets/0/' + asset
        for attempt in range(2):
            conn = http.client.HTTPConnection(address, 8069, timeout=60)
            try:
                conn.request('GET', path, headers={'Host': hostname, 'Accept-Encoding': 'identity'})
                response = conn.getresponse()
                if attempt == 0 and response.status in {301, 302, 303, 307, 308}:
                    location = urlsplit(response.getheader('Location', ''))
                    require(location.netloc in {'', hostname} and not location.query
                            and re.fullmatch(r'/web/assets/[a-f0-9]{7}/' + re.escape(asset), location.path),
                            'Unexpected versioned path for ' + asset)
                    path = location.path
                    continue
                mime = response.getheader('Content-Type', '').split(';', 1)[0].strip().lower()
                require(response.status == 200 and mime in kinds, 'Could not compile %s: HTTP %s' % (asset, response.status))
                content = response.read(32 * 1024 * 1024 + 1)
                require(0 < len(content) <= 32 * 1024 * 1024, 'Incomplete ' + asset)
                found[asset] = {'path': path, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
                break
            finally:
                conn.close()
    require(len(found) == 3, 'Could not compile every asset bundle')
    return found


def preview_endpoint(candidate, image, back, front, deadline, script, run_name):
    info = inspect('container', candidate)
    networks = info['NetworkSettings']['Networks']
    require(info['Id'] == candidate and info['Image'] == image and info['State']['Running'] and back in networks
            and front not in networks and not info['HostConfig']['PortBindings'], 'Private preview binding differs')
    command = info['Config']['Cmd']
    require(command[command.index('--cron-threads') + 1] == '0', 'The private preview has active cron')
    address = ipaddress.IPv4Address(networks[back]['IPAddress'])
    require(address.is_private and not (address.is_loopback or address.is_link_local or address.is_multicast
            or address.is_unspecified or address.is_reserved), 'Unexpected private preview address')
    return {'run': run_name, 'ends': deadline.isoformat(), 'candidate': candidate, 'image': image, 'network': back,
            'public_network': front, 'address': str(address), 'remote_port': 8069, 'local_port': 18069,
            'asset': script['path'], 'bytes': script['bytes'], 'sha256': script['sha256']}


def cutover(args):
    n = names(args.run)
    work = n['work']
    require(args.approval == APPROVAL % args.run, 'The exact approval sentence is required')
    deadline = dt.datetime.fromisoformat(args.deadline_utc.removesuffix('Z')).replace(tzinfo=dt.timezone.utc)
    started = now()
    check_window(started, deadline)

    def cutoff(minutes):
        require(now() + dt.timedelta(minutes=minutes) < deadline, 'Not enough of the window left to finish safely')

    receipt_bytes = (work / 'rehearsal.json').read_bytes()
    receipt = json.loads(receipt_bytes)
    require(receipt['run'] == args.run and not any(os.path.lexists(work / x) for x in
            ('fresh', 'decision', 'committed', 'rolled-back', 'private-ready')), 'This run is not ready, or already ran')
    args.image, args.commit = receipt['image'], receipt['commit']
    ctx, plan, found, backup = readiness(args, n['unit'])
    require(plan == receipt['plan'] and found['runtime_manifest_sha256'] == receipt['runtime_manifest_sha256']
            and ctx['live']['Id'] == receipt['live_app'] and ctx['pointer']['stamp'] == receipt['golden_source']
            and hashlib.sha256(ctx['pointer_bytes']).hexdigest() == receipt['pointer_sha256'],
            'The demo changed since the rehearsal: rehearse again with a new run number')
    staged = work / 'rehearsal' / 'golden'
    require(sha(staged / 'manifest.json') == receipt['golden_manifest_sha256'], 'The rehearsed golden copy changed')
    check_pair(staged, ['database.dump', 'filestore.tar'], read_json(staged / 'manifest.json'), ctx['database'])
    launcher = load_launcher()
    require(hashlib.sha256(LAUNCHER.read_bytes()).hexdigest() == receipt['launcher_sha256'], 'The launcher changed')
    facts = facts_for(ctx['facts'], launcher, receipt['image'], receipt['commit'],
                      receipt['runtime_manifest_sha256'], receipt['versions'])
    launcher.parse_config(Path([m for m in ctx['live']['Mounts'] if m['Destination'] == '/run/control/clone.conf'][0]
                               ['Source']).read_bytes(), facts)
    os.umask(0o077)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(Hold('Interrupted')))
    signal.signal(signal.SIGHUP, lambda *_: (_ for _ in ()).throw(Hold('Disconnected')))
    app, gateway, image = ctx['live'], ctx['gateway'], receipt['image']
    old_id, old_image, gw, front = app['Id'], app['Image'], ctx['gateway']['Id'], ctx['net']
    back = app['HostConfig']['NetworkMode']
    db, administrator, database, hostname = ctx['rc']['db_container'], ctx['administrator'], ctx['database'], ctx['hostname']
    owner = ctx['facts']['db_role']
    pointer, original = ctx['pointer_path'], ctx['pointer_bytes']
    source = Path(ctx['volume']['Source']) / 'filestore' / database
    kept, staged_store = source.with_name(n['kept_store']), source.with_name(n['staged_store'])
    oid = session_oid(db, administrator, database)
    query = query_readonly(db, administrator, database)
    initial_modules = installed_versions(query)
    shape = "SELECT json_build_array(encoding,datlocprovider,datcollate,datctype,daticulocale,datcollversion," \
            "datacl,datconnlimit,dattablespace)::text FROM pg_database WHERE datname=current_database()"
    original_shape = json.loads(query(shape))
    routes = other_routes()
    http_probes('127.0.0.1', hostname, GATEWAY_PORT)
    pdf_health(old_id)
    persist(work / 'golden.original', original)
    persist(work / 'rollback.json', json_bytes({'app': old_id, 'image': old_image, 'oid': oid,
            'volume': ctx['volume']['Name'], 'pointer_sha256': hashlib.sha256(original).hexdigest(),
            'schema': initial_modules, 'backup': backup.name}))
    persist(work / 'maintenance.conf', MAINT_CONF, 0o444)
    maint = dc('run', '-d', '--pull=never', '--name', n['maint'], '--label', 'jakh.release=' + args.run,
               '--network', front, '--read-only', '--user', '101:101', '--tmpfs', '/tmp:rw,nosuid,noexec,size=16m',
               '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
               '--mount', 'type=bind,src=%s,dst=/etc/nginx/maintenance.conf,readonly' % (work / 'maintenance.conf'),
               '--entrypoint', 'nginx', gateway['Image'], '-c', '/etc/nginx/maintenance.conf', '-g', 'daemon off;')
    state = {'new_app': None, 'new_oid': None, 'pointer_after': None, 'exposed': False, 'switching': False}

    def running(container):
        return inspect('container', container)['State']['Running']

    def network_map(container):
        return inspect('container', container)['NetworkSettings']['Networks']

    def alias_owners():
        return [i for i in (inspect('network', front)['Containers'] or {})
                if 'app' in (network_map(i)[front].get('Aliases') or [])]

    def detach(container):
        if container and front in network_map(container):
            dc('network', 'disconnect', front, container)

    def attach(container):
        require(not alias_owners(), 'The gateway address is occupied')
        dc('network', 'connect', '--alias', 'app', front, container)
        require(alias_owners() == [container], 'The gateway address owner differs')

    def gateway_check(container, maintenance=False):
        require(alias_owners() == [container], 'The gateway address is not exclusive')
        ip = network_map(container)[front]['IPAddress']
        require({line.split()[0] for line in dc('exec', gw, 'getent', 'hosts', 'app').splitlines()} == {ip},
                'Gateway name resolution differs')
        dc('exec', gw, 'nginx', '-t')
        dc('exec', gw, 'nginx', '-s', 'reload')
        time.sleep(9)
        for _ in range(2):
            http_probes('127.0.0.1', hostname, GATEWAY_PORT, 'maintenance' if maintenance else 'erp')
        require(other_routes() == routes, 'The website or CRM changed during the switch-over')

    def maintenance_route():
        if alias_owners() == [maint]:
            return
        if not running(maint):
            dc('start', maint)
        for container in (old_id, state['new_app']):
            detach(container)
        detach(maint)
        attach(maint)
        gateway_check(maint, True)

    def ip_of(container):
        return network_map(container)[back]['IPAddress']

    def wait_app(container):
        until = time.monotonic() + 120
        while time.monotonic() < until:
            require(running(container), 'The ERP container exited while starting')
            try:
                http_probes(ip_of(container), hostname)
                pdf_health(container)
                return
            except (Hold, OSError, http.client.HTTPException):
                time.sleep(1)
        raise Hold('The ERP sign-in, live updates or PDF service did not come up')

    def stop(container):
        if container and running(container):
            dc('stop', '-t', '35', container, timeout=50)
        require(not container or not running(container), 'The ERP container did not stop')

    def rollback():
        log('ROLLBACK started')
        if state['exposed']:
            maintenance_route()
        else:
            detach(state['new_app'])
        stop(state['new_app'])
        if state['new_oid'] and session_oid(db, administrator, database) == state['new_oid']:
            require(session_oid(db, administrator, n['old_db']) == oid, 'The kept original database is missing')
            swap_databases(db, administrator, database, n['new_db'], n['old_db'])
        require(session_oid(db, administrator, database) == oid, 'The original database is not back')
        if kept.exists():
            if source.exists():
                require(not staged_store.exists(), 'The new filestore is in the way')
                os.rename(source, staged_store)
            os.rename(kept, source)
            synced_dir(source.parent)
        if pointer.read_bytes() != original:
            require(state['pointer_after'] is not None, 'Unexpected golden pointer during rollback')
            atomic_replace(pointer, state['pointer_after'], original)
        require(installed_versions(query) == initial_modules, 'The original modules are not back')
        if not running(old_id):
            dc('start', old_id)
        wait_app(old_id)
        detach(maint)
        if front not in network_map(old_id):
            attach(old_id)
        gateway_check(old_id)
        require(inspect('container', old_id)['Image'] == old_image and pointer.read_bytes() == original
                and session_oid(db, administrator, database) == oid, 'Rollback identities differ')
        persist(work / 'rolled-back', json_bytes({'restored': old_id, 'database_oid': oid, 'exposure_occurred': state['exposed']}))
        stop(maint)
        log('ROLLED BACK: the original ERP, database, filestore and reset pointer are live again')
        if state['exposed']:
            log('NOTE the new ERP was public briefly; its database and filestore are kept apart for review')

    try:
        require(alias_owners() == [old_id], 'The route changed before the switch-over')
        http_probes(network_map(maint)[front]['IPAddress'], hostname, mode='maintenance')
        cutoff(25)
        state['switching'] = True
        maintenance_route()
        stop(old_id)
        idle_sessions(db, administrator, (database,))
        require(session_oid(db, administrator, database) == oid, 'The database changed identity')
        tables, accounts, stored_before = table_facts(query), account_facts(query), attachments(query, source)
        store_before = files_at(source)
        fresh = work / 'fresh'
        fresh.mkdir(mode=0o700)
        stream_file((*DCLI, 'exec', db, 'pg_dump', '-Fc', '-U', administrator, database), fresh / 'database.dump', 300)
        stream_file(('tar', '-C', source.parent, '-cf', '-', database), fresh / 'filestore.tar', 300)
        idle_sessions(db, administrator, (database,))
        require(files_at(source) == store_before and table_facts(query) == tables, 'Data changed while it was copied')
        persist(fresh / 'manifest.json', json_bytes({'database': database, 'owner': owner,
                'files': {p.name: {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in sorted(fresh.iterdir())}}))
        synced_dir(fresh)
        log('PASS fresh copy of the live database and filestore taken and checksummed')
        cutoff(20)
        dump, upgraded_store, versions, upgraded = upgrade_copy(
            ctx, fresh, work, image, plan, found['addons'], args.run, samples=receipt['samples'],
            before={'tables': tables, 'accounts': accounts, 'attachments': stored_before, 'modules': initial_modules})
        require(versions == receipt['versions'], 'The live data upgraded differently from the rehearsal')
        require(files_at(source) == store_before and session_oid(db, administrator, database) == oid,
                'The original filestore or database changed during the upgrade')
        SQL(db, administrator, 'postgres', 'CREATE DATABASE %s OWNER %s TEMPLATE template0;' % (n['new_db'], owner))
        state['new_oid'] = session_oid(db, administrator, n['new_db'])
        require(state['new_oid'].isdigit() and state['new_oid'] != oid, 'New database identity invalid')
        restore(db, administrator, n['new_db'], owner, dump)
        new_query = query_readonly(db, administrator, n['new_db'])
        require(json.loads(new_query(shape)) == original_shape, 'New database encoding or locale differs')
        with (fresh / 'database.dump').open('rb') as saved:
            toc = dc('exec', '-i', db, 'pg_restore', '--list', stdin=saved, timeout=60)
        acl = [line for line in toc.splitlines() if re.match(r'^\d+; \d+ \d+ (?:DEFAULT )?ACL ', line)]
        if acl:
            # The original grants, restored with the production client; the upgrader got none.
            persist(work / 'original-acl.toc', ('\n'.join(acl) + '\n').encode())
            inside = '/tmp/jakh-demo-release-%s-acl.toc' % args.run
            dc('cp', work / 'original-acl.toc', db + ':' + inside)
            with (fresh / 'database.dump').open('rb') as saved:
                dc('exec', '-i', db, 'pg_restore', '--exit-on-error', '--use-list', inside,
                   '-U', administrator, '-d', n['new_db'], stdin=saved, timeout=120)
        # The copy was compared with the live data before and after each step; here it must arrive unchanged.
        require(table_facts(new_query) == upgraded['tables'] and account_facts(new_query) == upgraded['accounts']
                and installed_versions(new_query) == versions,
                'The upgraded database restored differently')
        shutil.copytree(upgraded_store, staged_store)
        for path in [staged_store, *staged_store.rglob('*')]:
            os.chown(path, 101, 101)
        stored_after = attachments(new_query, staged_store)
        require(all(stored_after.get(k) == v for k, v in stored_before.items()), 'Upgraded filestore differs')
        log('PASS upgraded pair ready beside the original, which is kept')
        cutoff(16)
        golden = STATE / 'golden' / now().strftime('%Y-%m-%dT%H%M%SZ')
        golden.mkdir(mode=0o700)
        for name in ('database.dump', 'filestore.tar', 'manifest.json'):
            with (staged / name).open('rb') as origin, (golden / name).open('xb') as to:
                shutil.copyfileobj(origin, to, 1024 * 1024)
                to.flush()
                os.fsync(to.fileno())
        check_pair(golden, ['database.dump', 'filestore.tar'], read_json(golden / 'manifest.json'), database)
        synced_dir(golden)
        offsite = upload_golden(golden, ctx['pointer'])
        log('PASS upgraded golden copy registered here and offsite: ' + golden.name)
        cutoff(14)
        replacements = {'/run/control/facts.json': work / 'facts.json', '/run/control/promoted_launcher.py': work / 'launcher.py'}
        persist(replacements['/run/control/facts.json'], json_bytes(facts), 0o400, 101)
        persist(replacements['/run/control/promoted_launcher.py'], LAUNCHER.read_bytes(), 0o444)
        facts_sha = sha(replacements['/run/control/facts.json'])
        state['new_app'] = prepare_candidate(app, image, back, replacements, facts_sha, n['app'], args.run, private=True)
        persist(work / 'candidate.json', json_bytes({'candidate': state['new_app'], 'database_oid': state['new_oid'],
                                                     'golden': golden.name}))
        dc('network', 'connect', PDF_NETWORK, state['new_app'])
        idle_sessions(db, administrator, (database, n['new_db']))
        os.rename(source, kept)
        os.rename(staged_store, source)
        synced_dir(source.parent)
        swap_databases(db, administrator, database, n['old_db'], n['new_db'])
        require(session_oid(db, administrator, database) == state['new_oid']
                and session_oid(db, administrator, n['old_db']) == oid, 'Database names did not switch as planned')
        dc('start', state['new_app'])
        wait_app(state['new_app'])
        guard_marker(state['new_app'])
        require(not running(old_id) and alias_owners() == [maint], 'The new ERP is exposed during its private start')
        cutoff(12)
        assets = warm_assets(ip_of(state['new_app']), hostname)
        log('PASS stylesheets (both directions) and script compiled: ' + json.dumps(
            {k: [v['bytes'], v['sha256'][:12]] for k, v in assets.items()}))
        review = min(now() + dt.timedelta(minutes=REVIEW_MINUTES), deadline - dt.timedelta(minutes=8))
        endpoint = preview_endpoint(state['new_app'], image, back, front, review, assets['web.assets_web.min.js'], args.run)
        persist(work / 'private-ready', json_bytes(endpoint))
        log('PRIVATE READY until ' + review.isoformat() + ': run preview, then accept or reject, in Cloud Shell')
        decision = work / 'decision'
        while now() < review:
            if decision.exists():
                info = decision.lstat()
                require(decision.resolve() == decision and stat.S_ISREG(info.st_mode) and info.st_uid == 0
                        and stat.S_IMODE(info.st_mode) == 0o600 and 0 < info.st_size <= 4096, 'Invalid decision file')
                payload = decision.read_bytes()
                require(payload != b'FAIL\n', 'You rejected the release')
                check_proof(json.loads(payload), endpoint)
                break
            require(preview_endpoint(state['new_app'], image, back, front, review, assets['web.assets_web.min.js'], args.run)
                    == endpoint and not running(old_id) and alias_owners() == [maint],
                    'The new ERP lost its isolation during the preview')
            time.sleep(2)
        else:
            raise Hold('The preview window ended without your answer')
        log('PASS your preview answers recorded')
        cutoff(8)
        stop(state['new_app'])
        require(alias_owners() == [maint], 'The maintenance route changed after the preview')
        state['new_app'] = prepare_candidate(app, image, back, replacements, facts_sha, n['app'], args.run)
        dc('network', 'connect', PDF_NETWORK, state['new_app'])
        dc('start', state['new_app'])
        wait_app(state['new_app'])
        guard_marker(state['new_app'])
        require(alias_owners() == [maint] and not running(old_id), 'The new ERP started outside the maintenance route')
        night = {'app': n['app'], 'image': image, 'release': facts['release']}
        state['pointer_after'] = json_bytes({'stamp': golden.name, 'bucket': offsite, 'erp': night})
        atomic_replace(pointer, original, state['pointer_after'])
        require(run('systemctl', 'is-active', 'jakh-demo-reset.timer') == 'active', 'The nightly reset timer is not active')
        detach(maint)
        attach(state['new_app'])
        state['exposed'] = True
        gateway_check(state['new_app'])
        require(running(state['new_app']) and not running(old_id) and pointer.read_bytes() == state['pointer_after']
                and inspect('container', state['new_app'])['Image'] == image
                and session_oid(db, administrator, database) == state['new_oid'], 'Final identities differ')
        pdf_health(state['new_app'])
        stop(maint)
        persist(work / 'committed', json_bytes({'erp': night, 'golden': golden.name, 'commit': receipt['commit'],
                'pointer_sha256': hashlib.sha256(state['pointer_after']).hexdigest(), 'kept_app': old_id,
                'kept_database': n['old_db'], 'kept_filestore': str(kept), 'fresh_copy': str(fresh)}))
        log('COMMITTED %s is live from commit %s; golden copy %s' % (n['app'], receipt['commit'][:8], golden.name))
    except BaseException as error:
        site = traceback.extract_tb(error.__traceback__)[-1]
        log('HOLD %s (line %s)' % (error if isinstance(error, Hold) else type(error).__name__, site.lineno))
        if state['switching']:
            rollback()
        else:
            stop(maint)
        raise


# ---- commands --------------------------------------------------------------------------------

def check(args):
    ctx, plan, found, backup = readiness(args)
    log('READY ' + json.dumps({'live': ctx['live']['Name'].lstrip('/'), 'golden': ctx['pointer']['stamp'],
                               'backup': backup.name, 'plan': plan, 'disk_free_gib': round(ctx['space'] / 1024 ** 3, 1),
                               'memory_free_gib': round(ctx['ram'] / 1024 ** 3, 1),
                               'runtime_manifest': found['runtime_manifest_sha256'][:12]}, sort_keys=True))


def start(args):
    """The switch-over as its own unit."""
    n = names(args.run)
    require(args.approval == APPROVAL % args.run, 'The exact approval sentence is required')
    deadline = dt.datetime.fromisoformat(args.deadline_utc.removesuffix('Z')).replace(tzinfo=dt.timezone.utc)
    check_window(now(), deadline)
    require((n['work'] / 'rehearsal.json').is_file(), 'Rehearse this run first')
    own_service(n['unit'], 'cutover', '--run', args.run, '--deadline-utc', args.deadline_utc, '--approval', args.approval)
    log('STARTED %s; follow it with status' % n['unit'])


def decide(args):
    n = names(args.run)
    work = n['work']
    require((work / 'private-ready').is_file() and not os.path.lexists(work / 'decision'), 'No preview is waiting')
    raw = sys.stdin.buffer.read(4097)
    require(0 < len(raw) <= 4096, 'Decision too large')
    if raw != b'FAIL\n':
        check_proof(json.loads(raw), read_json(work / 'private-ready'))
    pending = work / ('.decision-' + secrets.token_hex(6))
    persist(pending, raw)
    os.link(pending, work / 'decision')
    pending.unlink()
    synced_dir(work)
    log('PASS decision recorded')


def status(args):
    n = names(args.run)
    work = n['work']
    for marker in ('rehearsal.json', 'fresh', 'private-ready', 'decision', 'committed', 'rolled-back'):
        log('%-15s %s' % (marker, 'yes' if os.path.lexists(work / marker) else '-'))
    journal = subprocess.run(['journalctl', '-u', n['unit'], '-o', 'cat', '-n', '40', '--no-pager'],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=20).stdout
    log(journal.strip() or '(no switch-over log yet)')


def private_ready(args):
    """For the preview relay: the receipt while the preview is open (the candidate checked to be
    running, private and unchanged), else null."""
    n = names(args.run)
    path = n['work'] / 'private-ready'
    if not path.is_file() or os.path.lexists(n['work'] / 'decision'):
        print('null')
        return
    receipt = read_json(path)
    if now() >= dt.datetime.fromisoformat(receipt['ends']):
        print('null')
        return
    info = inspect('container', receipt['candidate'])
    networks = info['NetworkSettings']['Networks']
    require(info['Id'] == receipt['candidate'] and info['Image'] == receipt['image'] and info['State']['Running']
            and not info['HostConfig']['PortBindings'] and receipt['public_network'] not in networks
            and (info['Config'].get('Labels') or {}).get('jakh.release') == args.run
            and networks[receipt['network']]['IPAddress'] == receipt['address'], 'The private preview changed')
    print(json.dumps(receipt))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('check', 'rehearse', 'start-rehearsal'):
        p = sub.add_parser(name)
        p.add_argument('--run', required=True)
        p.add_argument('--image', required=True)
        p.add_argument('--commit', required=True)
    for name in ('start', 'cutover'):
        p = sub.add_parser(name)
        p.add_argument('--run', required=True)
        p.add_argument('--deadline-utc', required=True)
        p.add_argument('--approval', required=True)
    for name in ('decide', 'status', 'private-ready'):
        sub.add_parser(name).add_argument('--run', required=True)
    args = parser.parse_args(argv)
    handlers = {'check': check, 'rehearse': rehearse, 'start-rehearsal': start_rehearsal, 'start': start, 'cutover': cutover, 'decide': decide,
                'status': status, 'private-ready': private_ready}
    lock = None
    try:
        if args.command in ('check', 'rehearse', 'cutover'):
            # The same file-creation mask for rehearse as for cutover, so a rehearsal tests what the
            # switch-over will meet (cutover also sets it itself).
            os.umask(0o077)
            require(RESET_CONFIG.is_file() and BACKUP_CONFIG.is_file(), 'Run this on the demo server')
            lock = (STATE / 'reset.lock').open('rb')
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(not quiet(now()), 'Not between 00:00 and 03:00 Dubai time')
        handlers[args.command](args)
    except Hold as error:
        log('HOLD ' + str(error))
        raise SystemExit(1)
    except BlockingIOError:
        log('HOLD the nightly reset is running')
        raise SystemExit(1)
    finally:
        if lock:
            lock.close()


if __name__ == '__main__':
    main()
