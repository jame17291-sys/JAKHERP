#!/usr/bin/env python3
"""Upgrade a pinned R19 backup copy only; never route, stop or update live ERP.

Run as root on the recorded VM. Uses a network-less PostgreSQL sandbox and a
shared Unix socket, an unprivileged application role, original restored marker,
and only the already verified immutable R19 image. Diagnostics stay root-only.
This does not prove the existing owner's password or a production PDF workflow.
"""
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid

IMAGE = 'sha256:45271849babf30fbf8a954c083628068b5b9c14f138f438ebfd738b3f2620140'
SOURCE = 'e9b54f34f2ae71900acfcbcee1db288a4c756327'
BASE_SHA = '7378593a2b052f353354fcb8d1a6e9d3c04a3d33d3edfc1ceccc33e38d3687d2'
APP_ROLE = 'jakh_r19_probe'
LABEL = 'jakh.restore-check'
PREVIOUS_FAILURE = 'a79164cd8076411ba7bfcc1f978c3184'
PROTECTED = {'res_users', 'res_company', 'res_partner', 'account_move', 'account_move_line',
             'project_project', 'sale_order', 'sale_order_line', 'purchase_order',
             'purchase_order_line', 'stock_move', 'stock_move_line', 'stock_picking'}

# Executed exclusively inside the immutable candidate as UID101. No bootstrap,
# password reset, owner replacement, new enrollment marker or production config.
LAUNCH = r'''
import json,os,sys
from pathlib import Path
sys.path.insert(0,'/opt/jakh/scripts')
from runtime_config import config_text,write_private
p=json.loads(Path('/rehearsal/control.json').read_text())
mode=sys.argv[1]
preview=mode=='serve' and p.get('private_preview') is True
data=Path('/var/lib/jakh-odoo')
if (data/'.owner-enrolled').read_text().strip()!='jakh_prod':raise SystemExit('Original restored marker required')
config=Path('/tmp/rehearsal.conf')
write_private(config,config_text(database='jakh_prod',db_user='jakh_r19_probe',
    db_password=p['db_password'],master_password=p['master_password'],
    addons=['/opt/jakh-runtime/vendor/jakh_erp/addons','/opt/jakh-runtime/addons'],
    data_dir=data,db_host='/run/postgresql',db_port=5432,http_host='0.0.0.0' if preview else '127.0.0.1',
    http_port=8069,proxy_mode=preview,workers=2 if preview else 0,max_cron_threads=0))
if mode=='check':
    import jakh_erp
    from jakh_erp import api,SUPERUSER_ID
    from jakh_erp.modules.registry import Registry
    jakh_erp.tools.config.parse_config(['-c',str(config)])
    registry=Registry('jakh_prod')
    with registry.cursor() as cr:
        cr.execute('SET TRANSACTION READ ONLY')
        env=api.Environment(cr,SUPERUSER_ID,{})
        owner=env.ref('base.user_admin')
        if owner.id<=1 or not owner.active or owner.share or owner.company_id not in owner.company_ids:
            raise RuntimeError('Restored ordinary owner differs')
        user_env=api.Environment(cr,owner.id,{'allowed_company_ids':owner.company_ids.ids})
        if not user_env.user.has_group('base.group_system') or not user_env.user.has_group('jakh_core.group_platform_owner'):
            raise RuntimeError('Restored owner groups differ')
        for model in ('project.project','account.move','sale.order','purchase.order','crm.lead'):
            if not user_env[model].get_view(view_type='form').get('arch'):
                raise RuntimeError('A native owner form did not compile')
    print('R19_CHECK_JSON:'+json.dumps({'owner_identity_and_groups':True,'native_owner_forms':5}))
    raise SystemExit(0)
args=[sys.executable,'-m','jakh_erp','-c',str(config)]
if preview:
    # The canonical script is required by the native evented worker's respawn.
    args=[sys.executable,'/opt/jakh-runtime/vendor/jakh-erp','-c',str(config)]
if mode=='upgrade':
    args+=['-u',','.join(p['update']),'--without-demo','--no-http','--stop-after-init']
    if p['install']:args+=['-i',','.join(p['install'])]
elif mode!='serve':raise SystemExit('Unknown rehearsal action')
os.execv(sys.executable,args)
'''


def load_base():
    path = Path(__file__).with_name('demo_restore_check.py')
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != BASE_SHA:
        raise RuntimeError('Restore library differs from reviewed source')
    spec = importlib.util.spec_from_file_location('r19_pinned_restore_library', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z_][a-z_0-9]*', value):
        raise RuntimeError('Unexpected database identifier')
    return value


def module_plan(installed, available):
    if (not isinstance(available, list) or not {'base', 'web', 'jakh_core'}.issubset(available)
            or len(set(available)) != len(available)):
        raise RuntimeError('Candidate runtime module inventory differs')
    for name in [*installed, *available]:
        identifier(name)
    missing = sorted(set(installed) - set(available))
    if missing:
        raise RuntimeError('Installed modules absent from R19; upgrade refused: ' + ', '.join(missing))
    return sorted(set(available) - set(installed))


def scoped_update_plan(installed_versions, candidate_versions):
    """Reload maintained addon data, never unchanged native XML during partial setup."""
    for name in installed_versions:
        identifier(name)
        if name not in candidate_versions:
            raise RuntimeError('Installed module absent from candidate version inventory')
    changed_native = sorted(name for name, version in installed_versions.items()
                            if not name.startswith('jakh_') and candidate_versions[name] != version)
    if changed_native:
        raise RuntimeError('Native module versions differ; a separate core upgrade plan is required: ' + ', '.join(changed_native))
    update = sorted(name for name in installed_versions if name.startswith('jakh_'))
    if 'jakh_core' not in update or 'jakh_operations' not in update:
        raise RuntimeError('Expected the existing JAKH contracting addon set')
    return update


def require_known_failure(raw):
    """Refuse a retry based on a guessed cause or an unrelated source error."""
    if (not re.search(r'''KeyError:\s*['"]jakh_material_request_id['"]''', raw)
            or 'stock_move_views.xml' not in raw or 'groups_satisfying' not in raw):
        raise RuntimeError('Previous failure does not match the reproduced upgrade-order defect; no retry started')


def phase(name):
    print('R19 rehearsal: ' + name, file=sys.stderr, flush=True)


RUNTIME_PROBE = r'''
import ast,json
from pathlib import Path
from jakh_erp.modules.module import adapt_version
p=Path('/opt/jakh-runtime')
names=json.loads((p/'runtime-manifest.json').read_text())['includedModules']
paths={n:next(v/n/'__manifest__.py' for v in (p/'vendor/jakh_erp/addons',p/'addons') if (v/n/'__manifest__.py').is_file()) for n in names}
versions={n:adapt_version(ast.literal_eval(v.read_text()).get('version','1.0')) for n,v in paths.items()}
print(json.dumps({'modules':names,'versions':versions,'jakh_versions':{n:v for n,v in versions.items() if n.startswith('jakh_')}}))
'''


def runtime_probe_args(image):
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
        raise ValueError('Use an immutable local image for runtime preflight')
    return ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
            '--user', '101:101', '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--memory', '512m', '--pids-limit', '64',
            '--tmpfs', '/tmp:rw,noexec,nosuid,mode=1777,size=64m',
            '--entrypoint', 'python', image, '-c', RUNTIME_PROBE]


def candidate_runtime(base, image):
    runtime = json.loads(base.command(*runtime_probe_args(image)))
    if (not isinstance(runtime, dict) or set(runtime) != {'modules', 'versions', 'jakh_versions'}
            or not isinstance(runtime['modules'], list) or not isinstance(runtime['versions'], dict)
            or not isinstance(runtime['jakh_versions'], dict)):
        raise RuntimeError('Invalid candidate runtime preflight receipt')
    module_plan([], runtime['modules'])
    if (set(runtime['versions']) != set(runtime['modules'])
            or runtime['jakh_versions'] != {n: v for n, v in runtime['versions'].items() if n.startswith('jakh_')}
            or any(not isinstance(v, str) or not v for v in runtime['versions'].values())):
        raise RuntimeError('Incomplete candidate runtime version inventory')
    return runtime


def app_args(image, name, token, work):
    return ['docker', 'run', '--name', name, '--label', LABEL + '=' + token,
            '--pull', 'never', '--network', 'none', '--user', '101:101', '--read-only',
            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--memory', '2g', '--cpus', '1', '--pids-limit', '256',
            '--tmpfs', '/tmp:mode=1777,size=256m',
            '--mount', 'type=bind,src=%s,dst=/run/postgresql' % (work / 'socket'),
            '--mount', 'type=bind,src=%s,dst=/var/lib/jakh-odoo' % (work / 'data'),
            '--mount', 'type=bind,src=%s,dst=/rehearsal,readonly' % (work / 'control'),
            '--entrypoint', 'python', image, '-c', LAUNCH]


def remove_owned(base, name, token):
    result = subprocess.run(['docker', 'inspect', '--format', '{{index .Config.Labels "' + LABEL + '"}}', name],
                            capture_output=True, timeout=30)
    if result.returncode == 0:
        if result.stdout.decode().strip() != token:
            raise RuntimeError('Rehearsal container ownership differs; refusing cleanup')
        base.command('docker', 'rm', '-f', name)
    elif name in base.command('docker', 'ps', '-a', '--format', '{{.Names}}').splitlines():
        raise RuntimeError('Cannot confirm rehearsal container absence; files retained')


def logged(args, log, timeout=2400):
    """Bound long operations, retaining private logs and showing safe heartbeats."""
    started = time.monotonic()
    with log.open('xb') as stream:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
        try:
            while True:
                try:
                    code = process.wait(timeout=20)
                    break
                except subprocess.TimeoutExpired:
                    elapsed = time.monotonic() - started
                    phase('operation running (%ds)' % elapsed)
                    if elapsed > timeout:
                        raise RuntimeError('Rehearsal operation timed out; diagnostic retained privately')
            if code:
                raise RuntimeError('Rehearsal operation failed; diagnostic retained privately at ' + str(log))
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def protected_columns(base, db, tables):
    names = sorted(name for name in tables if name in PROTECTED or name.startswith(('x_', 'jakh_designer_')))
    columns = {}
    for name in names:
        identifier(name)
        values = json.loads(base.sql(db, "SELECT json_agg(column_name ORDER BY ordinal_position) FROM information_schema.columns WHERE table_schema='public' AND table_name='%s'" % name))
        columns[name] = [identifier(column) for column in values if column not in ('write_date', 'write_uid')]
    return columns


def fingerprints(base, db, columns, *, expected_tour_backfill=False):
    result = {}
    for table, names in columns.items():
        identifier(table)
        select = ','.join('CASE WHEN "tour_enabled" THEN FALSE ELSE "tour_enabled" END AS "tour_enabled"'
                         if expected_tour_backfill and table == 'res_users' and name == 'tour_enabled'
                         else '"' + identifier(name) + '"' for name in names)
        result[table] = base.sql(db, 'SELECT count(*)::text || \':\' || md5(coalesce(string_agg(row_text, \'\' ORDER BY row_text),\'\')) FROM (SELECT to_jsonb(row_values)::text AS row_text FROM (SELECT ' + select + ' FROM "' + table + '") AS row_values) AS fingerprint_rows')
    return result


def tour_backfill_due(installed_versions, candidate_versions, user_columns):
    """Only the existing reviewed UI migration, never an arbitrary user override."""
    if 'tour_enabled' not in user_columns:
        return False
    old, new = installed_versions.get('jakh_branding'), candidate_versions.get('jakh_branding')
    if not all(isinstance(v, str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,4}', v) for v in (old, new)):
        return False
    def version(value):
        parts = tuple(map(int, value.split('.')))
        return parts + (0,) * (5 - len(parts))
    return version(old) < (20, 0, 1, 12, 0) <= version(new)


def user_field_fingerprints(base, db, names):
    fields = ','.join("'" + identifier(name) + "'" for name in names)
    if not fields:
        raise RuntimeError('Original user columns required for comparison')
    # Only hashes enter process memory; values, names and credential hashes are
    # never included in review output or persistent evidence.
    return json.loads(base.sql(db, "SELECT coalesce(json_object_agg(id,field_hashes),'{}'::json) FROM "
        "(SELECT u.id,(SELECT jsonb_object_agg(c.key,md5(c.value::text)) FROM jsonb_each(to_jsonb(u)) c "
        "WHERE c.key=ANY(ARRAY[" + fields + "])) AS field_hashes FROM res_users u) AS user_hashes"))


def summarize_user_changes(before, after):
    fields = {}
    changed = 0
    for uid in before.keys() & after.keys():
        differences = {name for name in before[uid].keys() | after[uid].keys()
                       if before[uid].get(name) != after[uid].get(name)}
        changed += bool(differences)
        for name in differences:
            identifier(name)
            fields[name] = fields.get(name, 0) + 1
    return {'added_users': len(after.keys() - before.keys()), 'removed_users': len(before.keys() - after.keys()),
            'changed_existing_users': changed, 'changed_columns': dict(sorted(fields.items()))}


def password_fingerprint(base, db):
    # This never leaves process memory and is never written in the public receipt.
    return base.sql(db, "SELECT md5(coalesce(string_agg(id::text||':'||coalesce(password,''),',' ORDER BY id),'')) FROM res_users")


def run(preview=None):
    if os.getuid() != 0 or socket.gethostname().split('.')[0] != 'instance-20261015-185136':
        raise RuntimeError('Run with sudo only on the recorded VM')
    os.umask(0o077)
    base = load_base()
    profile = base.SNAPSHOTS['r19-20261109']
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases' / profile['preparation']
    backup = base.check_archives(root, profile['hashes'])
    tables = base.recorded_table_counts(root)
    previous = root / ('upgrade-' + PREVIOUS_FAILURE + '.private.log')
    previous_info = previous.lstat()
    if (not previous.is_file() or previous.is_symlink() or previous_info.st_uid != 0
            or previous_info.st_mode & 0o077 or previous_info.st_size > 16 * 1024**2):
        raise RuntimeError('Expected the private original rehearsal diagnostic')
    require_known_failure(previous.read_text(errors='replace'))
    phase('prior failure matches the reproduced addon loading-order defect')
    if shutil.disk_usage(root).free < 3 * 1024**3:
        raise RuntimeError('At least 3 GiB free required; no rehearsal created')
    info = json.loads(base.command('docker', 'image', 'inspect', IMAGE))[0]
    if info['Id'] != IMAGE or info['Config'].get('Labels', {}).get('org.opencontainers.image.revision') != SOURCE:
        raise RuntimeError('Candidate image/source identity differs')
    base.command('docker', 'image', 'inspect', base.PG_IMAGE)
    if preview is not None:
        preview.preflight(base)
    token = uuid.uuid4().hex
    phase('check candidate runtime before creating a database sandbox')
    try:
        runtime = candidate_runtime(base, IMAGE)
    except base.CommandFailure as error:
        log = root / ('rehearsal-error-' + token + '.private.log')
        log.write_bytes(error.diagnostic)
        raise RuntimeError('Runtime preflight failed; no database sandbox created; diagnostic retained privately at ' + str(log)) from None
    available = runtime['modules']
    db = 'jakh-r19-rehearsal-db-' + token[:12]
    app = 'jakh-r19-rehearsal-app-' + token[:12]
    operation = 'jakh-r19-rehearsal-op-' + token[:12]
    work = Path(tempfile.mkdtemp(prefix='r19-rehearsal-', dir=root))
    result = None
    retained = False
    try:
        phase('restore matched parent into isolated PostgreSQL')
        for name in ('pg', 'data', 'socket', 'control'):
            (work / name).mkdir(mode=0o700)
        base.restore_files(backup / 'data.tar', work / 'data', profile['data_files'])
        for item in [work / 'data', *(work / 'data').rglob('*')]:
            if item.is_symlink():
                raise RuntimeError('Unexpected restored link')
            os.chown(item, 101, 101)
        args = base.sandbox_args(db, token, work, backup)
        pos = args.index(base.PG_IMAGE)
        args[pos:pos] = ['--mount', 'type=bind,src=%s,dst=/var/run/postgresql' % (work / 'socket')]
        base.command(*args)
        base.command('docker', 'start', db)
        for _ in range(120):
            ready = subprocess.run(['docker', 'exec', db, 'sh', '-c',
                'test "$(cat /proc/1/comm)" = postgres && pg_isready -U jakh_restore_probe -d postgres'],
                capture_output=True, timeout=15)
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError('Isolated PostgreSQL did not start')
        base.command('docker', 'exec', db, 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', base.ROLE, '-d', 'postgres',
                     '-c', 'CREATE ROLE ' + APP_ROLE + ' LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT')
        base.command('docker', 'exec', db, 'createdb', '-U', base.ROLE, '--owner', APP_ROLE, base.DATABASE)
        base.command('docker', 'exec', db, 'pg_restore', '-U', base.ROLE, '--role', APP_ROLE,
                     '--no-owner', '--no-privileges', '--exit-on-error', '-d', base.DATABASE,
                     '/backup/jakh_prod.dump', timeout=1200)
        base.validate_database(db, work / 'data', tables)
        installed = json.loads(base.sql(db, "SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed'"))
        install = module_plan(installed, available)
        update = scoped_update_plan(installed, runtime['versions'])
        columns = protected_columns(base, db, tables)
        before = fingerprints(base, db, columns)
        user_before = user_field_fingerprints(base, db, columns['res_users'])
        expected_users = None
        if tour_backfill_due(installed, runtime['versions'], columns['res_users']):
            expected_users = fingerprints(base, db, {'res_users': columns['res_users']}, expected_tour_backfill=True)['res_users']
        passwords = password_fingerprint(base, db)
        marker = base.digest(work / 'data/.owner-enrolled')
        import secrets
        control = work / 'control/control.json'
        control.write_text(json.dumps({'install': install, 'update': update, 'db_password': secrets.token_urlsafe(48),
                                       'master_password': secrets.token_urlsafe(48)}))
        os.chown(work / 'control', 101, 101)
        os.chown(control, 101, 101)
        control.chmod(0o400)
        phase('upgrade copy with R19; live services remain unchanged')
        logged(app_args(IMAGE, operation, token, work) + ['upgrade'], root / ('upgrade-' + token + '.private.log'))
        remove_owned(base, operation, token)
        after = fingerprints(base, db, columns)
        user_changes = summarize_user_changes(user_before, user_field_fingerprints(base, db, columns['res_users']))
        changed = sorted(name for name in before if before[name] != after[name])
        credentials_changed = password_fingerprint(base, db) != passwords
        reviewed_backfills = []
        if ('res_users' in changed and expected_users is not None and after['res_users'] == expected_users
                and not credentials_changed):
            # Whole original-column fingerprint comparison above proves every
            # row/other field unchanged, including active/login/company/MFA.
            reviewed_backfills.append({'migration': 'jakh_branding/20.0.1.12.0', 'field': 'tour_enabled',
                'change': 'true to false only', 'affected_existing_users': user_changes['changed_columns'].get('tour_enabled', 0)})
            before['res_users'] = expected_users
            changed.remove('res_users')
        if changed or credentials_changed:
            review = root / ('data-review-' + token + '.private.json')
            review.write_text(json.dumps({
                'changed_tables': changed, 'credentials_changed': credentials_changed,
                'user_field_changes': user_changes, 'reviewed_backfills': reviewed_backfills}))
            raise RuntimeError('Existing protected business data or credentials changed; review required at ' + str(review))
        if base.digest(work / 'data/.owner-enrolled') != marker:
            raise RuntimeError('Original restored enrollment marker changed')
        if base.sql(db, "SELECT count(*) FROM ir_module_module WHERE state IN ('to install','to upgrade','to remove')") != '0':
            raise RuntimeError('Module operations remain pending')
        after_modules = json.loads(base.sql(db, "SELECT json_agg(name ORDER BY name) FROM ir_module_module WHERE state='installed'"))
        if not set(available).issubset(after_modules):
            raise RuntimeError('Expected runtime modules were not installed')
        versions = json.loads(base.sql(db, "SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed' AND name LIKE 'jakh_%'"))
        if versions != runtime['jakh_versions']:
            raise RuntimeError('Installed JAKH versions differ from the immutable candidate')
        role = base.sql(db, "SELECT rolsuper::text||':'||rolcreatedb::text||':'||rolcreaterole::text||':'||rolinherit::text FROM pg_roles WHERE rolname='jakh_r19_probe'")
        if role != 'false:false:false:false':
            raise RuntimeError('Sandbox application role privileges differ')
        phase('compile native forms using the retained owner identity')
        check_log = root / ('forms-' + token + '.private.log')
        logged(app_args(IMAGE, operation, token, work) + ['check'], check_log, timeout=600)
        remove_owned(base, operation, token)
        checks = [line for line in check_log.read_text().splitlines() if line.startswith('R19_CHECK_JSON:')]
        if len(checks) != 1:
            raise RuntimeError('Native owner form check did not return its receipt')
        native = json.loads(checks[0].split(':', 1)[1])
        phase('start isolated R19 HTTP and check login pages')
        args = app_args(IMAGE, app, token, work)
        if preview is not None:
            preview.prepare(base, token, work, control)
            args = preview.application_args(args)
        args.insert(2, '-d')
        base.command(*(args + ['serve']))
        http_code = "import json,urllib.request;op=urllib.request.build_opener(urllib.request.ProxyHandler({}));r=op.open('http://127.0.0.1:8069/web/login',timeout=10);print(json.dumps({'status':r.status,'bytes':len(r.read())}))"
        for _ in range(90):
            try:
                http = json.loads(base.command('docker', 'exec', app, 'python', '-c', http_code, timeout=20))
                if http['status'] == 200 and http['bytes'] > 1000:
                    break
            except base.CommandFailure:
                pass
            time.sleep(2)
        else:
            raise RuntimeError('Isolated R19 login page did not become ready')
        if (fingerprints(base, db, columns) != before or password_fingerprint(base, db) != passwords
                or base.digest(work / 'data/.owner-enrolled') != marker):
            raise RuntimeError('Existing business data, credentials or enrollment marker changed')
        base.check_archives(root, profile['hashes'])
        result = {'stage': 'r19-populated-copy-rehearsal', 'passed': True,
                  'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'image': IMAGE, 'source': SOURCE, 'snapshot': 'r19-20261109',
                  'previous_failure_signature_confirmed': True,
                  'protected_tables_reconciled': len(before), 'protected_tables_unchanged': len(before) - bool(reviewed_backfills),
                  'reviewed_user_backfills': reviewed_backfills, 'user_field_changes': user_changes,
                  'existing_credentials_unchanged': True,
                  'original_marker_unchanged': True, 'source_archives_unchanged': True,
                  'installed_modules': len(after_modules), 'updated_modules': update,
                  'new_modules': install, 'jakh_versions': versions,
                  'native_checks': native, 'login_page_http': http['status'],
                  'application_role_unprivileged': True, 'database_privileges_normalized_in_sandbox': True,
                  'original_database_acls_reconciled': False, 'existing_owner_password_login_tested': False,
                  'browser_workflows_and_pdf_accepted': False, 'network': 'none; database via sandbox Unix socket',
                  'live_services_changed': False, 'cutover_performed': False}
        if preview is not None:
            result['private_preview'] = preview.start_gateway(base, app, token, work)
            if (fingerprints(base, db, columns) != before or password_fingerprint(base, db) != passwords
                    or base.digest(work / 'data/.owner-enrolled') != marker):
                raise RuntimeError('Private preview checks changed protected data or credentials')
            base.check_archives(root, profile['hashes'])
            result['network'] = 'private internal Docker network; database via sandbox Unix socket; no published ports'
            result['sandbox_removed'] = False
            result['private_preview']['work'] = str(work)
            # Write the recovery/cleanup receipt before deciding to retain anything.
            with (root / ('private-preview-' + token + '.private.json')).open('x') as stream:
                json.dump(result, stream, indent=2)
                stream.write('\n')
            retained = True
    except base.CommandFailure as error:
        log = root / ('rehearsal-error-' + token + '.private.log')
        log.write_bytes(error.diagnostic)
        raise RuntimeError(str(error) + '; diagnostic retained privately at ' + str(log)) from None
    finally:
        # A cleanup identity failure deliberately retains the data and DB for review.
        if not retained:
            if preview is not None:
                preview.remove_containers(base, token)
            remove_owned(base, app, token)
            remove_owned(base, operation, token)
            base.cleanup(db, token, work)
            if preview is not None:
                preview.remove_network(base, token)
    result['sandbox_removed'] = not retained
    receipt = root / ('rehearsal-' + token + '.private.json')
    with receipt.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        raise SystemExit('R19 REHEARSAL STOPPED: ' + str(error))
