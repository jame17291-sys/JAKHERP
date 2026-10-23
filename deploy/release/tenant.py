#!/usr/bin/env python3
"""Set up a new customer system on this VM (deploy/CUSTOMER-SETUP-PLAN.md, step 2).

Run on the VM as root from the reviewed checkout, naming the system's record
(deploy/tenants/<name>.json):
    sudo python3 deploy/release/tenant.py --tenant NAME <stage>

Stages (each refuses unless its preconditions hold and keeps a receipt under
~/.jakh-tenants/NAME/; nothing secret is printed):
  plan    read-only: the record is valid and agrees with the other records on this
          host; this host runs the JAKH release this checkout's reviewed launcher
          belongs to (the system runs that image with this checkout's launcher, which
          takes the owner login from its facts), and its image and facts are here (on a
          customer's own server: shipped and prepared by host.py); every
          container, volume, network and configuration name is free; the record's
          network ranges are unused; disk and memory headroom
  create  secrets (owner-only files), the database network, PostgreSQL with this
          system's own cluster secret, a restricted role and an empty database, the
          data volume (owned by the application user) and the private serving
          configuration
  init    empty database only: install the base system; set the legal entity name,
          country and currency; install the release's required modules and the
          localisation (its chart of accounts follows the company's country); set the
          owner (email login, Platform Owner, initial password from the secrets
          folder), the JAKH support user (no password: it signs in after a reset
          email) and invitation-only sign-up; write the enrolment marker
  facts   the launcher facts for this system: the release's image-level facts plus
          this system's database, owner, company, configuration and marker
  serve   the sandboxed PDF service and the ERP (workers) through the launcher guard,
          a login check inside the container and a restart check
  route   no downtime: the gateway entry for this system's address. Installs this
          checkout's gateway/nginx.conf, which must be exactly the live file plus this
          system's generated entry (deploy/release/gateway_config.py), then nginx -t,
          reload and checks through the gateway (this address: login, Secure SameSite
          cookie, HSTS, database manager hidden, websocket; every other system on the
          server, such as jakh.net, still answers); any failure puts the previous file
          back. route-rollback puts it back on purpose. On a customer's own server the
          reviewed file is gateway/customer-host.nginx.conf plus its systems' entries.
          Add and route one system at a time.
          The address also needs its Cloudflare hostname (the owner adds it).
  status  read-only: this system's containers and receipts
Adopted systems (records with "adopted": true, such as demo = jakh.net) are never
created, initialised, served or routed from here. Backups: deploy/offsite/jakh_backup.py
--tenant NAME install.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1]          # the reviewed checkout this tool runs from
# PostgreSQL as pinned in deploy/compose.yaml (the same image as jakh.net's database).
PG_IMAGE = 'postgres:16.15-bookworm@sha256:0ea6700a3b4f0ae6ce746519073558aed4d88a79d8d07622a9a644946c7319c4'
PG_ADMIN = 'jakh_cluster_admin'
DB_FILES = ('db-entrypoint.sh', 'init-customer.sql', 'init-customer.sh')
SECRET_NAMES = ('cluster', 'db', 'master', 'owner')
MIN_FREE_GB, MIN_AVAILABLE_GB = 5, 2
# Image-level launcher facts, copied from the release this system runs; the rest is this system's.
IMAGE_FACTS = ('schema', 'release', 'candidate_image_id', 'overlay_sha256', 'base_receipt_sha256', 'runtime_root',
               'python_executable', 'import_aliases', 'data_destination', 'addons_paths', 'launcher_sha256',
               'required_modules', 'source_manifest_sha256', 'runtime_manifest_sha256', 'module_versions')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = load('jakh_release_for_tenant', HERE / 'release.py')
records = load('jakh_tenant_records_for_tenant', HERE / 'tenant_records.py')
gateway_config = load('jakh_gateway_config_for_tenant', HERE / 'gateway_config.py')
Stop, require, run, out = release.Stop, release.require, release.run, release.out
TENANTS_ROOT = release.RELEASES.parent / '.jakh-tenants'
RECORD = None
ROOT = None


# ---------------------------------------------------------------- helpers

def select(name):
    """The validated record (agreeing with all others) and this system's paths."""
    global RECORD, ROOT
    try:
        records.load_all()
        RECORD = records.load(name)
    except records.RecordError as error:
        raise Stop('Tenant records: %s' % error)
    release.apply_tenant(RECORD)
    ROOT = TENANTS_ROOT / RECORD['name']
    release.RELEASE_ROOT = ROOT   # release helpers keep their receipts and PDF token here
    release.SOURCE = SOURCE       # the PDF sandbox profiles come from this checkout (hash-checked)
    return RECORD


def new_system():
    require(not RECORD['adopted'], '%s is an adopted system; tenant.py never creates or changes it' % RECORD['name'])


def receipt(name, data):
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    return release.receipt(name, {'tenant': RECORD['name'], **data})


def read_receipt(name):
    return release.read_receipt(name)


def app_name():
    return 'jakh-%s-live' % RECORD['name']


def pdf_name():
    return 'jakh-pdf-%s' % RECORD['name']


def serving_conf():
    return release.OLD_RUNTIME / 'serving.conf'


LAUNCHER = HERE / 'promoted_launcher.py'


def base_release():
    """The JAKH release running on this host (its image-level launcher facts) and this
    checkout's reviewed launcher, which a new system runs with: it must belong to that
    release, and it takes the owner login from the facts (jakh.net's copy expects 'admin')."""
    folder = release.RELEASES / release.RELEASE_FOLDER
    facts_path = folder / 'launcher-facts.private.json'
    require(facts_path.is_file(), 'The release %s is not on this host' % release.RELEASE_FOLDER)
    facts = json.loads(facts_path.read_text())
    reviewed = load('jakh_launcher_for_tenant', LAUNCHER)
    require(facts['release'] == reviewed.EXPECTED_RELEASE == release.RELEASE,
            "This checkout's launcher is for %s; the host runs %s" % (reviewed.EXPECTED_RELEASE, facts['release']))
    require('owner_login' in reviewed.KEYS, "This checkout's launcher does not take the owner login from its facts")
    return facts, LAUNCHER


def memory_available_gb():
    meminfo = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line)
    return int(meminfo['MemAvailable'].split()[0]) / 1e6


def on_host():
    """Every record on this system's server, this one included."""
    return [record for record in records.load_all() if record['host'] == RECORD['host']]


def pg_image():
    """The exact PostgreSQL image an adopted system on this host runs (jakh.net's), else the pinned one."""
    for record in records.load_all():
        if record['host'] == RECORD['host'] and record['adopted'] and release.running(record['db_container']):
            return release.inspect(record['db_container'])['Image']
    return PG_IMAGE


def volume_exists(name):
    return run('docker', 'volume', 'inspect', name, check=False).returncode == 0


def network_exists(name):
    return run('docker', 'network', 'inspect', name, check=False).returncode == 0


def db_sql(query, database=None):
    """One query in this system's PostgreSQL as its cluster administrator (local socket)."""
    return out('docker', 'exec', RECORD['db_container'], 'psql', '-U', PG_ADMIN, '-d', database or RECORD['database'],
               '-At', '-v', 'ON_ERROR_STOP=1', '-c', query)


def image_run(image, *args, mounts=(), input=None, timeout=3600):
    """A one-off container of the release image as the application user on the database network."""
    return run('docker', 'run', '--rm', '-i', '--network', RECORD['db_network'], *release.APP_HARDENING,
               '--add-host', 'db:' + RECORD['db_ip'], '-v', '%s:%s/clone.conf:ro' % (serving_conf(), release.CONTROL),
               '-v', '%s:/var/lib/jakh-odoo' % RECORD['data_volume'], *mounts,
               '--entrypoint', '/usr/local/bin/python', image, *args, input=b'' if input is None else input,
               check=False, timeout=timeout)


def require_clean_log(result, log_name, step):
    log = (result.stdout or b'') + (result.stderr or b'')
    path = ROOT / log_name
    path.write_bytes(log)
    os.chmod(path, 0o600)
    errors = [line for line in log.decode(errors='replace').splitlines() if ' ERROR ' in line or ' CRITICAL ' in line]
    require(result.returncode == 0 and not errors, '%s failed; see %s (%d error lines)' % (step, path, len(errors)))
    return log.decode(errors='replace')


# ---------------------------------------------------------------- stages

def stage_plan(_args):
    new_system()
    facts, _launcher = base_release()
    image = facts['candidate_image_id']
    if any(record['adopted'] for record in on_host()):
        require(release.running(release.NEW_APP) and release.inspect(release.NEW_APP)['Image'] == image,
                'The release %s is not the one running on this host' % release.RELEASE)
    else:
        require(run('docker', 'image', 'inspect', image, check=False).returncode == 0,
                'The release image is not on this server; prepare it with host.py ship-import')
    for kind, check, names in (('container', release.exists, (RECORD['db_container'], app_name(), pdf_name())),
                               ('volume', volume_exists, (RECORD['pg_volume'], RECORD['data_volume'])),
                               ('network', network_exists, (RECORD['db_network'], RECORD['pdf_network']))):
        for name in names:
            require(not check(name), 'The %s %s already exists' % (kind, name))
    require(not serving_conf().parent.exists(), 'The serving configuration folder %s already exists' % serving_conf().parent)
    require(not ROOT.exists(), 'This system already has a folder %s; inspect it first' % ROOT)
    taken = release.docker_subnets()
    for key, subnet in records.subnets(RECORD).items():
        require(subnet not in taken, '%s %s is already used by %s' % (key, subnet, taken.get(subnet)))
    require(release.running(RECORD['gateway_container']), 'The gateway %s is not running' % RECORD['gateway_container'])
    require(run('docker', 'image', 'inspect', pg_image(), check=False).returncode == 0, 'The PostgreSQL image is not on this host')
    usage = shutil.disk_usage('/')
    available = memory_available_gb()
    require(usage.free / 1e9 >= MIN_FREE_GB, 'Less than %d GB free disk' % MIN_FREE_GB)
    require(available >= MIN_AVAILABLE_GB, 'Less than %d GB memory available' % MIN_AVAILABLE_GB)
    release.report(receipt('plan', {'release': facts['release'], 'image': image, 'free_gb': round(usage.free / 1e9, 2),
                                    'available_gb': round(available, 2), 'hostname': RECORD['hostname']}))


def stage_create(_args):
    new_system()
    read_receipt('plan')
    require(not (ROOT / 'create.receipt.json').exists(), 'Already created; see create.receipt.json')
    facts, _launcher = base_release()
    for name in (RECORD['db_container'],):
        require(not release.exists(name), '%s already exists' % name)
    secret_dir = ROOT / 'secrets'
    require(not secret_dir.exists(), 'A secrets folder already exists; inspect it first')
    secret_dir.mkdir(mode=0o700, parents=True)
    for name in SECRET_NAMES:
        path = secret_dir / name
        path.write_text(secrets.token_urlsafe(48))
        os.chmod(path, 0o400)
    # PostgreSQL reads its two secrets as its own user; the files are copies the database container mounts.
    image_pg = pg_image()
    pg_uid = int(out('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'id', image_pg, '-u', 'postgres'))
    pg_gid = int(out('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'id', image_pg, '-g', 'postgres'))
    db_files = ROOT / 'db'
    db_files.mkdir(mode=0o755)
    for name in DB_FILES:
        shutil.copyfile(SOURCE / 'deploy' / name, db_files / name)
        os.chmod(db_files / name, 0o444)
    pg_secrets = ROOT / 'db-secrets'
    pg_secrets.mkdir(mode=0o700)
    for name in ('cluster', 'db'):
        shutil.copyfile(secret_dir / name, pg_secrets / name)
        os.chown(pg_secrets / name, pg_uid, pg_gid)
        os.chmod(pg_secrets / name, 0o400)
    os.chown(pg_secrets, pg_uid, pg_gid)
    run('docker', 'network', 'create', '--internal', '--subnet', RECORD['db_subnet'], RECORD['db_network'])
    run('docker', 'volume', 'create', RECORD['pg_volume'])
    run('docker', 'volume', 'create', RECORD['data_volume'])
    image = facts['candidate_image_id']
    run('docker', 'run', '--rm', '--network', 'none', '--user', '0:0', '-v', '%s:/data' % RECORD['data_volume'],
        '--entrypoint', '/bin/sh', image, '-c', 'chown 101:101 /data && chmod 700 /data')
    run('docker', 'run', '-d', '--name', RECORD['db_container'], '--network', RECORD['db_network'], '--ip', RECORD['db_ip'],
        '--network-alias', 'db', '--restart', 'unless-stopped', '--security-opt', 'no-new-privileges',
        '-v', '%s:/var/lib/postgresql/data' % RECORD['pg_volume'],
        '-v', '%s:/deploy/db-entrypoint.sh:ro' % (db_files / 'db-entrypoint.sh'),
        '-v', '%s:/deploy/init-customer.sql:ro' % (db_files / 'init-customer.sql'),
        '-v', '%s:/docker-entrypoint-initdb.d/10-customer.sh:ro' % (db_files / 'init-customer.sh'),
        '-v', '%s:/run/secrets/cluster_password:ro' % (pg_secrets / 'cluster'),
        '-v', '%s:/run/secrets/db_password:ro' % (pg_secrets / 'db'),
        '-e', 'POSTGRES_DB=postgres', '-e', 'POSTGRES_USER=' + PG_ADMIN,
        '-e', 'POSTGRES_PASSWORD_FILE=/run/secrets/cluster_password',
        '-e', 'POSTGRES_INITDB_ARGS=--data-checksums --auth-host=scram-sha-256',
        '-e', 'JAKH_DATABASE=' + RECORD['database'], '-e', 'JAKH_DB_USER=' + RECORD['db_role'],
        '--entrypoint', '/bin/bash', image_pg, '/deploy/db-entrypoint.sh')
    for _ in range(90):
        if run('docker', 'exec', RECORD['db_container'], 'pg_isready', '-h', '127.0.0.1', '-U', PG_ADMIN,
               check=False).returncode == 0:
            break
        require(release.running(RECORD['db_container']), '%s stopped while starting; see docker logs' % RECORD['db_container'])
        release.time.sleep(2)
    else:
        raise Stop('%s did not become ready' % RECORD['db_container'])
    role = db_sql("select rolsuper, rolcreatedb, rolcreaterole from pg_roles where rolname = '%s'" % RECORD['db_role'], 'postgres')
    require(role == 'f|f|f', 'The application role is missing or privileged')
    require(db_sql("select pg_get_userbyid(datdba) from pg_database where datname = '%s'" % RECORD['database'],
                   'postgres') == RECORD['db_role'], 'The database is missing or owned by another role')
    # The private serving configuration the launcher guard reads (UID101, 0400).
    runtime_config = load('jakh_runtime_config_for_tenant', SOURCE / 'scripts/runtime_config.py')
    text = runtime_config.config_text(
        database=RECORD['database'], db_user=RECORD['db_role'], db_password=(secret_dir / 'db').read_text(),
        master_password=(secret_dir / 'master').read_text(), addons=facts['addons_paths'],
        data_dir=facts['data_destination'], db_host='db', db_port=5432, http_host='0.0.0.0', http_port=8069,
        proxy_mode=True, workers=0)
    conf = serving_conf()
    conf.parent.mkdir(mode=0o700, parents=True)
    conf.write_text(text)
    os.chown(conf, 101, 101)
    os.chmod(conf, 0o400)
    release.report(receipt('create', {'db_container': RECORD['db_container'], 'db_network': RECORD['db_network'], 'pg_image': image_pg,
                                      'pg_volume': RECORD['pg_volume'], 'data_volume': RECORD['data_volume'],
                                      'config_sha256': release.file_sha(conf), 'secrets': sorted(SECRET_NAMES)}))


COMPANY_SCRIPT = '''
import json, os
company = env.ref('base.main_company')
country = env['res.country'].search([('code', '=', os.environ['JAKH_COUNTRY'])], limit=1)
currency = env['res.currency'].with_context(active_test=False).search([('name', '=', os.environ['JAKH_CURRENCY'])], limit=1)
assert country and currency, 'unknown country or currency'
currency.active = True
company.write({'name': os.environ['JAKH_COMPANY_NAME'], 'country_id': country.id, 'currency_id': currency.id})
env.cr.commit()
print('TENANT_RESULT ' + json.dumps({'company_id': company.id, 'country': country.code, 'currency': currency.name}))
'''

OWNER_SCRIPT = '''
import json, os, uuid
from jakh_erp import fields
Command = fields.Command
owner = env.ref('base.user_admin')
assert owner.login == 'admin', 'Refusing: the owner is already enrolled'
company = env.ref('base.main_company')
chart = os.environ.get('JAKH_CHART') or ''
if chart and 'chart_template' in company._fields and company.chart_template != chart:
    env['account.chart.template'].try_loading(chart, company)
password = open('/run/control/owner-password').read().strip()
login = os.environ['JAKH_OWNER_LOGIN']
owner.write({'login': login, 'email': login, 'name': os.environ['JAKH_COMPANY_NAME'] + ' owner', 'password': password})
owner.write({'group_ids': [Command.link(env.ref('jakh_core.group_platform_owner').id)]})
support = os.environ.get('JAKH_SUPPORT_LOGIN') or ''
if support:
    env['res.users'].with_context(no_reset_password=True).create({
        'name': 'JAKH Support', 'login': support, 'email': support, 'company_id': company.id,
        'company_ids': [Command.set(company.ids)],
        'group_ids': [Command.set([env.ref('base.group_user').id, env.ref('base.group_system').id])]})
params = env['ir.config_parameter'].sudo()
params.set_str('auth_signup.invitation_scope', 'b2b')
params.set_str('database.uuid', uuid.uuid4().hex)
env.cr.commit()
print('TENANT_RESULT ' + json.dumps({'owner_uid': owner.id, 'company_id': company.id, 'chart': company.chart_template
                                      if 'chart_template' in company._fields else None, 'support_user': bool(support)}))
'''


def shell(image, script, env_vars, mounts=(), log_name='shell.log', step='shell'):
    args = ['-B', '-m', 'jakh_erp', 'shell', '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'], '--no-http']
    extra = []
    for key, value in env_vars.items():
        extra += ['-e', '%s=%s' % (key, value)]
    result = image_run(image, *args, mounts=(*extra, *mounts), input=script.encode(), timeout=1800)
    text = require_clean_log(result, log_name, step)
    lines = [line for line in text.splitlines() if line.startswith('TENANT_RESULT ')]
    require(lines, '%s printed no result; see %s' % (step, ROOT / log_name))
    return json.loads(lines[-1][len('TENANT_RESULT '):])


def stage_init(_args):
    new_system()
    read_receipt('create')
    require(not (ROOT / 'init.receipt.json').exists(), 'Already initialised; see init.receipt.json')
    require(db_sql("select count(*) from information_schema.tables where table_schema = 'public'") == '0',
            'The database is not empty; init only ever runs on a new, empty database')
    facts, _launcher = base_release()
    image = facts['candidate_image_id']
    paths = facts['addons_paths'] + [out('docker', 'run', '--rm', '--network', 'none', '--entrypoint', '/usr/local/bin/python',
                                         image, '-B', '-c', "import sys; from pathlib import Path; sys.path.insert(0, '/opt/jakh/scripts'); "
                                         "from runtime_bootstrap import validate_bootstrap_metadata; "
                                         "print(validate_bootstrap_metadata(Path('/opt/jakh-runtime'), required=True))").splitlines()[-1]]
    install = ['-B', '-m', 'jakh_erp', '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'],
               '--addons-path', ','.join(paths), '--without-demo', '--no-http', '--stop-after-init', '--max-cron-threads', '0']
    require_clean_log(image_run(image, *install, '-i', 'base'), 'init-base.log', 'Base installation')
    company = shell(image, COMPANY_SCRIPT, {'JAKH_COMPANY_NAME': RECORD['company_name'], 'JAKH_COUNTRY': RECORD['country'],
                                            'JAKH_CURRENCY': RECORD['currency']}, log_name='init-company.log', step='Company setup')
    modules = sorted(set(facts['required_modules']) | ({RECORD['localization']} if RECORD['localization'] else set()))
    require_clean_log(image_run(image, *install, '-i', ','.join(modules)), 'init-modules.log', 'Module installation')
    owner_secret = ROOT / 'owner-password'
    shutil.copyfile(ROOT / 'secrets' / 'owner', owner_secret)
    os.chown(owner_secret, 101, 101)
    os.chmod(owner_secret, 0o400)
    chart = RECORD['localization'][len('l10n_'):] if (RECORD['localization'] or '').startswith('l10n_') else ''
    try:
        owner = shell(image, OWNER_SCRIPT, {'JAKH_OWNER_LOGIN': RECORD['owner_login'], 'JAKH_COMPANY_NAME': RECORD['company_name'],
                                            'JAKH_SUPPORT_LOGIN': RECORD['support_login'] or '', 'JAKH_CHART': chart},
                      mounts=('-v', '%s:/run/control/owner-password:ro' % owner_secret), log_name='init-owner.log',
                      step='Owner setup')
    finally:
        owner_secret.unlink()
    require(not chart or owner['chart'] == chart, 'The %s chart of accounts was not applied' % chart)
    marker = image_run(image, '-B', '-c', "from pathlib import Path; p = Path('/var/lib/jakh-odoo/.owner-enrolled'); "
                                         "assert not p.exists(); p.write_text(%r)" % (RECORD['database'] + '\n'))
    require(marker.returncode == 0, 'The enrolment marker could not be written')
    versions = release.module_versions(RECORD['db_container'], RECORD['database'], PG_ADMIN)
    missing = [module for module in modules if versions.get(module, ('', ''))[1] != 'installed']
    require(not missing, 'Modules not installed: %s' % ', '.join(missing))
    release.report(receipt('init', {'modules': modules, 'company': company, 'owner_uid': owner['owner_uid'],
                                    'chart': owner['chart'], 'support_user': owner['support_user'], 'image': image}))


def stage_facts(_args):
    new_system()
    done = read_receipt('init')
    facts, launcher = base_release()
    image = facts['candidate_image_id']
    require(done['image'] == image, 'The release on this host changed since init; prepare a release for this system instead')
    owner_uid = int(db_sql("select res_id from ir_model_data where module = 'base' and name = 'user_admin'"))
    company_id = int(db_sql("select res_id from ir_model_data where module = 'base' and name = 'main_company'"))
    company_name = db_sql("select name from res_company where id = %d" % company_id)
    currency = db_sql("select r.name from res_company c join res_currency r on r.id = c.currency_id where c.id = %d" % company_id)
    marker = out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data:ro' % RECORD['data_volume'],
                 '--entrypoint', '/usr/local/bin/python', image, '-B', '-c',
                 "import hashlib; print(hashlib.sha256(open('/data/.owner-enrolled', 'rb').read()).hexdigest())").splitlines()[-1]
    copy = ROOT / 'promoted_launcher.py'
    shutil.copyfile(launcher, copy)
    os.chmod(copy, 0o444)
    tenant_facts = {key: facts[key] for key in IMAGE_FACTS}
    tenant_facts.update(launcher_sha256=release.file_sha(copy), database=RECORD['database'], db_role=RECORD['db_role'], db_ip=RECORD['db_ip'], owner_uid=owner_uid,
                        owner_login=RECORD['owner_login'], company_id=company_id, company_name=company_name,
                        currency=currency, config_sha256=release.file_sha(serving_conf()), marker_sha256=marker)
    path = ROOT / 'launcher-facts.private.json'
    release.write_private_facts(path, tenant_facts)
    release.report(receipt('facts', {'release': facts['release'], 'facts_sha256': release.file_sha(path),
                                     'owner_uid': owner_uid, 'company_id': company_id}))


LOGIN_CHECK = '''
import sys, time, urllib.request
for attempt in range(60):
    try:
        request = urllib.request.Request('http://127.0.0.1:8069/web/login', headers={'Host': sys.argv[1]})
        if urllib.request.urlopen(request, timeout=10).status == 200:
            print('LOGIN 200'); break
    except Exception:
        pass
    time.sleep(3)
'''


def stage_serve(_args):
    new_system()
    read_receipt('facts')
    require(not release.exists(app_name()), '%s already exists' % app_name())
    facts = json.loads((ROOT / 'launcher-facts.private.json').read_text())
    image = facts['candidate_image_id']
    release.pdf_network(release.PDF_NET, release.PDF_SUBNET)
    release.start_pdf(pdf_name(), image, release.PDF_NET)
    release.run_app(app_name(), image, release.DB_NET, release.DATA_VOLUME, ROOT / 'launcher-facts.private.json',
                    ROOT / 'promoted_launcher.py', extra_networks=[release.PRIVATE_NET, release.PDF_NET],
                    aliases=[release.APP_ALIAS, None], pdf=True, workers=release.WORKERS)
    result = run('docker', 'exec', '-i', '--user', '101:101', app_name(), 'python', '-B', '-', RECORD['hostname'],
                 input=LOGIN_CHECK.encode(), check=False, timeout=240)
    require('LOGIN 200' in (result.stdout or b'').decode(errors='replace'),
            '%s did not answer its login page; see: docker logs %s' % (app_name(), app_name()))
    restartable, reason = release.restart_check(app_name(), network=release.DB_NET)
    require(restartable, '%s would not start again: %s' % (app_name(), reason))
    state = {'app': app_name(), 'pdf': pdf_name(), 'image': image, 'release': facts['release'],
             'facts_sha256': release.file_sha(ROOT / 'launcher-facts.private.json'), 'workers': release.WORKERS}
    path = ROOT / 'state.json'
    path.write_text(json.dumps(state, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    release.report(receipt('serve', {**state, 'login': True, 'restarts_cleanly': True}))


def others_answer(port):
    """Through the gateway: every other system on this server (jakh.net's too) still shows its login."""
    return {'still_answers:' + record['hostname']: release.http_full(port, '/web/login', headers={'Host': record['hostname']})[0] == 200
            for record in on_host() if record['name'] != RECORD['name']}


def route_checks(port):
    """Through the gateway: this system's address is served, hardened, and the others still answer."""
    def values(headers, name):
        return [value for key, value in headers if key.lower() == name]
    status, headers, body = release.http_full(port, '/web/login')
    cookies = values(headers, 'set-cookie')
    results = {'login': status == 200 and 'jakh-login-shell' in body,
               'cookies_secure_samesite': bool(cookies) and all('; secure' in c.lower() and 'samesite=lax' in c.lower() for c in cookies),
               'hsts': values(headers, 'strict-transport-security') == ['max-age=31536000'],
               'database_manager_hidden': release.http_status(port, '/web/database/manager')[0] == 404,
               'websocket': release.websocket_accepted(lambda: release.websocket_status(port))}
    results.update(others_answer(port))
    return results


def stage_route(_args):
    new_system()
    read_receipt('serve')
    here = gateway_config.host_records(RECORD['name'])
    try:
        reviewed = gateway_config.reviewed(here, SOURCE)
    except ValueError:
        reviewed = ''
    require(f'server_name {RECORD["hostname"]};' in reviewed,
            "This checkout's gateway/nginx.conf does not hold this system's reviewed entry; regenerate and review it")
    without = gateway_config.render(reviewed, [record for record in here if record['name'] != RECORD['name']])
    live = release.gateway_conf_path()
    current = live.read_text()
    previous = ROOT / 'previous-nginx.conf'
    if current != reviewed:
        require(current == without, 'The live gateway configuration is not the reviewed one without this system; inspect it first')
        previous.write_text(current)
        os.chmod(previous, 0o600)
    require(previous.is_file() and previous.read_text() == without, 'The saved previous gateway configuration is missing')
    port = release.gateway_port()
    receipt('route-intent', {'path': str(live), 'from_sha256': release.sha(current.encode()), 'to_sha256': release.sha(reviewed.encode())})
    release.write_in_place(live, reviewed.encode())
    if not release.reload_gateway():
        release.write_in_place(live, previous.read_bytes())
        require(release.reload_gateway(), 'nginx -t refused the new AND the restored configuration; check the gateway now')
        raise Stop('nginx -t refused the new configuration; the previous one is back in place')
    results = route_checks(port)
    failed = sorted(key for key, value in results.items() if value is not True)
    if failed:
        release.write_in_place(live, previous.read_bytes())
        restored = release.reload_gateway()
        raise Stop('Gateway checks failed (%s); the previous configuration is %s' % (
            ', '.join(failed), 'back in place' if restored else 'written but nginx -t failed; check the gateway now'))
    release.report(receipt('route', {'hostname': RECORD['hostname'], 'sha256': release.sha(reviewed.encode()), 'results': results}))


def stage_route_rollback(_args):
    new_system()
    previous = ROOT / 'previous-nginx.conf'
    require(previous.is_file(), 'No saved previous gateway configuration')
    live = release.gateway_conf_path()
    release.write_in_place(live, previous.read_bytes())
    require(release.reload_gateway(), 'nginx -t refused the previous configuration; check the gateway now')
    release.report(receipt('route-rollback', {'sha256': release.file_sha(live), **others_answer(release.gateway_port())}))


def stage_status(_args):
    names = [RECORD['db_container'], app_name(), pdf_name()]
    release.report({'tenant': RECORD['name'], 'adopted': RECORD['adopted'], 'hostname': RECORD['hostname'],
                    'containers': {name: ('running' if release.running(name) else 'present' if release.exists(name) else 'absent')
                                   for name in names},
                    'receipts': sorted(path.name for path in ROOT.glob('*.receipt.json')) if ROOT.exists() else []})


STAGES = {'plan': stage_plan, 'create': stage_create, 'init': stage_init, 'facts': stage_facts, 'serve': stage_serve,
          'route': stage_route, 'route-rollback': stage_route_rollback, 'status': stage_status}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--tenant', required=True, help='the customer system, deploy/tenants/<name>.json')
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    try:
        select(args.tenant)
        STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
