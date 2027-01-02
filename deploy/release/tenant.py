#!/usr/bin/env python3
"""Set up, release and retire a customer system on this VM (deploy/CUSTOMER-SETUP-PLAN.md).

Run on the VM as root from the reviewed checkout, naming the system's record
(deploy/tenants/<name>.json):
    sudo python3 deploy/release/tenant.py --tenant NAME <stage>

Stages (each refuses unless its preconditions hold and keeps a receipt under
~/.jakh-tenants/NAME/; nothing secret is printed):
  plan    read-only: the record is valid and agrees with the other records on this
          host; this checkout's customer release (customer_launcher.py: a clean image
          built from main, owner decision 19 December 2026) has its image and its
          image-level facts on this host (built by customer_image.py, prepared by
          host.py ship-import), and the system runs that image with this checkout's
          launcher; every container, volume, network and configuration name is free;
          the record's network ranges are unused; disk and memory headroom; and which
          row of server_size.py a server of its own gets (too small a server is refused)
  create  secrets (owner-only files), the database network, PostgreSQL with this
          system's own cluster secret, a restricted role, an empty database and, on a
          server of its own, the memory settings for the server's size, the
          data volume (owned by the application user) and the private serving
          configuration
  init    empty database only: install the base system with English and Arabic; set the
          legal entity name, country and currency; install the release's required modules and the
          localisation (its chart of accounts follows the company's country); apply the
          product defaults every customer starts with (scripts/customer_product.py: the check at
          goods receipt, the WBS rule on orders, readable UAE tax names, features); set the
          owner (email login, Platform Owner, initial password from the secrets
          folder), the JAKH support user (no password: it signs in after a reset
          email) and invitation-only sign-up; write the enrolment marker
  facts   the launcher facts for this system: the release's image-level facts plus
          this system's database, owner, company, configuration and marker
  serve   the sandboxed PDF service and the ERP (with the workers of the size create
          recorded; a release keeps them) through the launcher guard, a login check
          inside the container and a restart check
  route   no downtime: the gateway entry for this system's address. Installs this
          checkout's gateway/nginx.conf, which must be exactly the live file plus this
          system's generated entry (deploy/release/gateway_config.py), then nginx -t,
          reload and checks through the gateway (this address: login, Secure SameSite
          cookie, HSTS, database manager hidden, websocket; for the system that receives
          the website enquiries, the internal listener reaches it; every other system on
          the server, such as jakh.net, still answers); any failure puts the previous file
          back. route-rollback puts it back on purpose. On a system already routed, route
          replaces the entry generated before the external API was hidden (24 October
          2026); the checks then see /xmlrpc, /jsonrpc, /json/2 and sign-in by API answer 404
          while the web client's own calls still reach the ERP. On a customer's own server the
          reviewed file is gateway/customer-host.nginx.conf plus its systems' entries.
          A record's aliases (extra addresses, such as a customer's own domain) are
          served and checked the same way. Add and route one system at a time.
          The address also needs its Cloudflare hostname (the owner adds it).
  status  read-only: this system's containers and receipts
  release-observation  read-only: only the fields the quarterly fleet planner needs
  discard  irreversible, --confirm NAME: only for a system never served (set-up stopped
          before serve: no users, no business records): removes what plan, create and
          init made (database container, volumes, networks, serving configuration and
          folder; the receipts are kept in ~/.jakh-tenants/retired/), so set-up can
          start again from plan
  restart-check  read-only, any time: would the ERP start again (restart, crash, reboot)?
  mail    after serve: outgoing mail through Brevo as on jakh.net (server, sender alias
          domain, one test email to the owner); on a host with the website, its own key
          and sender are read there, otherwise asked for (hidden); the key is never
          printed, in a command line or a receipt
  usage-key  the key JAKH CRM shows under "Automatic user counts" for this customer,
          pasted into a hidden prompt; only its SHA-256 reaches the ERP, which then
          answers /jakh/usage (two counts, no names) for that key only
  demo-access-key  --tenant demo only: the key JAKH CRM uses for leads' demo accounts, typed
          into a hidden prompt or piped in (one line); only its SHA-256 reaches the ERP. Turns
          on demo accounts (sample-data notice, outgoing email off), prepares every
          designation's demonstration user for View as, and lists the real accounts whose
          contact has an email (a lead could read those). Needs Demonstration database and
          an ERP release with demo accounts
  website-only  --tenant demo only, no downtime: jakh.net serves the website only, and every
          other path (the Sign in link, /odoo, /websocket) answers a redirect to the same
          path at demo.jakh.net (gateway_config.WEBSITE_ONLY). The live file must be this
          checkout's gateway/nginx.conf with jakh.net's ERP paths as in r6; nginx -t, reload
          and checks (website pages, the redirects with HSTS, hidden paths, demo.jakh.net's
          sign-in, every other address, the website's enquiries reaching the same system as
          before); any failure puts the previous file back. website-only-rollback swaps
          exactly those paths back.

A release of a served system (receipts in ~/.jakh-tenants/NAME/releases/<release folder>/).
The release is the customer release this checkout's launcher belongs to, with its image and
image-level facts on this host (customer_image.py, then host.py ship-import); what the system
runs now is state.json. Nothing about the release is coded per system:
  release-plan      read-only: a newer release, its image here, the same serving layout,
                    the modules to change (-u every installed JAKH module: r3 and r6 changed
                    modules without raising their version, and a system may skip releases;
                    -i every required module not installed), names, ranges and disk
  release-rehearse  copies only, no downtime: an online backup restored into a disposable
                    stack on the record's rehearsal ranges, upgraded with the new image and
                    started through the new launcher with its own PDF service; checks login
                    (English, Arabic), guarded module versions, required modules,
                    invitation-only sign-up, websocket, restart, the PDF service and a governed
                    PDF, unchanged business records. A passed rehearsal removes its copies
  release-cutover   short stop: final backup, upgrade, the new PDF service and ERP (named
                    after the release), the same checks, through the gateway too. The previous
                    containers are kept stopped and this final backup is the one rollback point
                    kept (older ones and the containers before them are removed)
  release-rollback  only before users write to the new release (their writes are lost):
                    restore the final backup and start the previous containers again

Putting a backup back into a served system (data lost or damaged, or a go-live day taken back):
  restore        --confirm NAME [--backup STAMP, the newest when omitted]: what was entered after
                 that backup is lost. The backup is first restored into a throw-away copy and must
                 be of the release this system runs; only then the ERP stops, its present state is
                 saved on this server, the backup replaces the database and files, the counts are
                 compared with the throw-away copy and the ERP starts. If any of this fails, the
                 saved state is put back by itself
  restore-undo   --confirm NAME: the state saved by the last restore comes back (what was entered
                 since that restore is lost)

Retiring a system, after the customer confirmed the exit and export in writing
(deploy/CUSTOMER-ONBOARDING.md):
  retire-export  the address is refused (its gateway entry removed; every other system still
                 answers), the ERP and its PDF service stop for good, a final backup goes to the
                 system's bucket folder (deploy/offsite/jakh_backup.py) and is restored as a
                 test, daily backups stop. Hand that backup to the customer
  retire-undo    before retire-remove: the ERP, daily backups and the address come back
  retire-remove  irreversible, --confirm NAME: only while the final backup is still in the
                 bucket as recorded; removes the system's containers, volumes, networks,
                 serving configuration, backup configuration and local copies; keeps only its
                 receipts in ~/.jakh-tenants/retired/. Then remove the Cloudflare hostname and
                 the record (regenerating gateway/nginx.conf on jakh.net's server)

Adopted systems (records with "adopted": true, such as demo = jakh.net) are never
created, initialised, served, released or retired from here (jakh.net: release.py); route
and route-rollback only add or remove their aliases (demo.jakh.net), never their own address.
Backups: deploy/offsite/jakh_backup.py --tenant NAME install.
"""
import argparse
import datetime
import gzip
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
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
# Image-level launcher facts, copied from the customer release this system runs (customer_image.py
# writes them); the rest is this system's (stage facts).
IMAGE_FACTS = ('schema', 'release', 'candidate_image_id', 'source_revision', 'runtime_root', 'python_executable',
               'import_aliases', 'data_destination', 'addons_paths', 'required_modules', 'runtime_manifest_sha256',
               'module_versions')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


release = load('jakh_release_for_tenant', HERE / 'release.py')
records = load('jakh_tenant_records_for_tenant', HERE / 'tenant_records.py')
gateway_config = load('jakh_gateway_config_for_tenant', HERE / 'gateway_config.py')
server_size = load('jakh_server_size_for_tenant', HERE / 'server_size.py')
backup_tool = load('jakh_backup_for_tenant', HERE.parent / 'offsite' / 'jakh_backup.py')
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


# The customer release: a clean image built from main (customer_image.py) and its reviewed launcher.
LAUNCHER = HERE / 'customer_launcher.py'
customer = load('jakh_customer_launcher_for_tenant', LAUNCHER)
RELEASE, RELEASE_FOLDER = customer.EXPECTED_RELEASE, customer.RELEASE_FOLDER


def base_release():
    """This checkout's customer release on this host (its image-level launcher facts, from
    host.py ship-import) and this checkout's reviewed launcher, which the system runs with."""
    facts_path = release.RELEASES / RELEASE_FOLDER / 'launcher-facts.private.json'
    require(facts_path.is_file(), 'The release %s is not on this host; prepare it with host.py ship-import' % RELEASE_FOLDER)
    facts = json.loads(facts_path.read_text())
    require(facts.get('release') == RELEASE,
            "This checkout's launcher is for %s; the host has %s" % (RELEASE, facts.get('release')))
    missing = [key for key in IMAGE_FACTS if key not in facts]
    require(not missing, 'The release facts on this host lack %s' % ', '.join(missing))
    return facts, LAUNCHER


def owner_login():
    """The owner's login: the record's email, or for records.WEBSITE_RECIPIENT the address the
    host's website delivers its enquiries to, read here from its configuration and never printed."""
    if RECORD['owner_login'] != records.WEBSITE_RECIPIENT:
        return RECORD['owner_login']
    variables = release.inspect(RECORD['website_container'])['Config']['Env'] or []
    values = [item.split('=', 1)[1].strip() for item in variables if item.startswith('ENQUIRY_RECIPIENT=')]
    require(len(values) == 1 and records.EMAIL.fullmatch(values[0]),
            'The website %s has no usable enquiry recipient address for the owner' % RECORD['website_container'])
    return values[0]


def memory_kib(key):
    meminfo = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line)
    return int(meminfo[key].split()[0])


def memory_available_gb():
    return memory_kib('MemAvailable') / 1e6


def on_host():
    """Every record on this system's server, this one included."""
    return [record for record in records.load_all() if record['host'] == RECORD['host']]


def host_size():
    """This server's row in server_size.py, or None for a system that shares its server."""
    if len(on_host()) > 1:
        return None
    cpus, memory = os.cpu_count(), memory_kib('MemTotal')
    size = server_size.for_server(cpus, memory)
    require(size, 'This server (%d vCPU, %.1f GB memory) is smaller than the smallest size in server_size.py (%s)'
            % (cpus, memory / 1024 ** 2, server_size.SIZES[0]['name']))
    return size


def database_args(image, size):
    """docker run for this system's PostgreSQL: its files and secrets from create, and the size's settings."""
    db_files, pg_secrets = ROOT / 'db', ROOT / 'db-secrets'
    # /dev/shm holds parallel queries' shared memory: Docker's 64 MB is too little for the size's work_mem.
    # Stopping writes the changed part of shared_buffers to disk first, which can outlast Docker's 10 seconds.
    limits = ['--shm-size', '1g', '--stop-timeout', '60'] if size else []
    settings = [part for name, value in (size['postgres'] if size else {}).items() for part in ('-c', '%s=%s' % (name, value))]
    return ['docker', 'run', '-d', '--name', RECORD['db_container'], '--network', RECORD['db_network'], '--ip', RECORD['db_ip'],
            '--network-alias', 'db', '--restart', 'unless-stopped', '--security-opt', 'no-new-privileges', *limits,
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
            '--entrypoint', '/bin/bash', image, '/deploy/db-entrypoint.sh', *settings]


def database_ready():
    for _ in range(90):
        if run('docker', 'exec', RECORD['db_container'], 'pg_isready', '-h', '127.0.0.1', '-U', PG_ADMIN,
               check=False).returncode == 0:
            return
        require(release.running(RECORD['db_container']), '%s stopped while starting; see docker logs' % RECORD['db_container'])
        release.time.sleep(2)
    raise Stop('%s did not become ready' % RECORD['db_container'])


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


def image_run(image, *args, mounts=(), input=None, timeout=3600, network=None, db_ip=None, data_volume=None):
    """A one-off container of the release image as the application user on the database network
    (this system's, or a rehearsal copy's)."""
    return run('docker', 'run', '--rm', '-i', '--network', network or RECORD['db_network'], *release.APP_HARDENING,
               '--add-host', 'db:' + (db_ip or RECORD['db_ip']), '-v', '%s:%s/clone.conf:ro' % (serving_conf(), release.CONTROL),
               '-v', '%s:/var/lib/jakh-odoo' % (data_volume or RECORD['data_volume']), *mounts,
               '--entrypoint', '/usr/local/bin/python', image, *args, input=b'' if input is None else input,
               check=False, timeout=timeout)


def require_clean_log(result, log_name, step):
    log = (result.stdout or b'') + (result.stderr or b'')
    path = release.RELEASE_ROOT / log_name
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
    size = host_size()
    usage = shutil.disk_usage('/')
    available = memory_available_gb()
    require(usage.free / 1e9 >= MIN_FREE_GB, 'Less than %d GB free disk' % MIN_FREE_GB)
    require(available >= MIN_AVAILABLE_GB, 'Less than %d GB memory available' % MIN_AVAILABLE_GB)
    release.report(receipt('plan', {'release': facts['release'], 'image': image, 'free_gb': round(usage.free / 1e9, 2),
                                    'available_gb': round(available, 2), 'hostname': RECORD['hostname'],
                                    'server_size': size['name'] if size else None}))


def stage_create(_args):
    new_system()
    read_receipt('plan')
    require(not (ROOT / 'create.receipt.json').exists(), 'Already created; see create.receipt.json')
    facts, _launcher = base_release()
    size = host_size()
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
    run(*database_args(image_pg, size))
    database_ready()
    role = db_sql("select rolsuper, rolcreatedb, rolcreaterole from pg_roles where rolname = '%s'" % RECORD['db_role'], 'postgres')
    require(role == 'f|f|f', 'The application role is missing or privileged')
    require(db_sql("select pg_get_userbyid(datdba) from pg_database where datname = '%s'" % RECORD['database'],
                   'postgres') == RECORD['db_role'], 'The database is missing or owned by another role')
    for name, value in (size['postgres'] if size else {}).items():
        require(db_sql('show ' + name, 'postgres') == value, 'PostgreSQL does not run with %s = %s' % (name, value))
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
                                      'config_sha256': release.file_sha(conf), 'secrets': sorted(SECRET_NAMES),
                                      'server_size': size}))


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
import json, os, sys, uuid
from pathlib import Path
from jakh_erp import fields
sys.path.insert(0, '/opt/jakh/scripts')
from customer_product import apply_fresh_product_defaults
Command = fields.Command
owner = env.ref('base.user_admin')
assert owner.login == 'admin', 'Refusing: the owner is already enrolled'
company = env.ref('base.main_company')
chart = os.environ.get('JAKH_CHART') or ''
if chart and 'chart_template' in company._fields and company.chart_template != chart:
    env['account.chart.template'].try_loading(chart, company)
# Before the owner is enrolled and after the chart: the defaults refuse an enrolled system and name the chart's taxes.
inventory = apply_fresh_product_defaults(env, runtime=Path('/opt/jakh-runtime'))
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
                                      if 'chart_template' in company._fields else None, 'support_user': bool(support),
                                      'product_defaults': inventory['modules']}))
'''


def shell(image, script, env_vars, mounts=(), log_name='shell.log', step='shell'):
    args = ['-B', '-m', 'jakh_erp', 'shell', '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'], '--no-http']
    extra = []
    for key, value in env_vars.items():
        extra += ['-e', '%s=%s' % (key, value)]
    result = image_run(image, *args, mounts=(*extra, *mounts), input=script.encode(), timeout=1800)
    text = require_clean_log(result, log_name, step)
    lines = [line for line in text.splitlines() if line.startswith('TENANT_RESULT ')]
    require(lines, '%s printed no result; see %s' % (step, release.RELEASE_ROOT / log_name))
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
    # English stays the default; Arabic is loaded with base, so every module installed after it
    # gets its Arabic terms too (nothing else activates a language on a new system).
    require_clean_log(image_run(image, *install, '-i', 'base', '--load-language', 'en_US,ar_001'), 'init-base.log',
                      'Base installation')
    company = shell(image, COMPANY_SCRIPT, {'JAKH_COMPANY_NAME': RECORD['company_name'], 'JAKH_COUNTRY': RECORD['country'],
                                            'JAKH_CURRENCY': RECORD['currency']}, log_name='init-company.log', step='Company setup')
    modules = sorted(set(facts['required_modules']) | ({RECORD['localization']} if RECORD['localization'] else set()))
    require_clean_log(image_run(image, *install, '-i', ','.join(modules)), 'init-modules.log', 'Module installation')
    languages = db_sql('select code from res_lang where active order by 1').split()
    require('ar_001' in languages and 'en_US' in languages, 'English and Arabic are not both active: %s' % languages)
    owner_secret = ROOT / 'owner-password'
    shutil.copyfile(ROOT / 'secrets' / 'owner', owner_secret)
    os.chown(owner_secret, 101, 101)
    os.chmod(owner_secret, 0o400)
    chart = RECORD['localization'][len('l10n_'):] if (RECORD['localization'] or '').startswith('l10n_') else ''
    try:
        owner = shell(image, OWNER_SCRIPT, {'JAKH_OWNER_LOGIN': owner_login(), 'JAKH_COMPANY_NAME': RECORD['company_name'],
                                            'JAKH_SUPPORT_LOGIN': RECORD['support_login'] or '', 'JAKH_CHART': chart},
                      mounts=('-v', '%s:/run/control/owner-password:ro' % owner_secret), log_name='init-owner.log',
                      step='Owner setup')
    finally:
        owner_secret.unlink()
    require(not chart or owner['chart'] == chart, 'The %s chart of accounts was not applied' % chart)
    require(owner.get('product_defaults'), 'The product defaults were not applied')
    marker = image_run(image, '-B', '-c', "from pathlib import Path; p = Path('/var/lib/jakh-odoo/.owner-enrolled'); "
                                         "assert not p.exists(); p.write_text(%r)" % (RECORD['database'] + '\n'))
    require(marker.returncode == 0, 'The enrolment marker could not be written')
    states = release.module_states(RECORD['db_container'], RECORD['database'], modules, PG_ADMIN)
    missing = [module for module in modules if states.get(module) != 'installed']
    require(not missing, 'Modules not installed: %s' % ', '.join(missing))
    release.report(receipt('init', {'modules': modules, 'languages': languages, 'company': company, 'owner_uid': owner['owner_uid'],
                                    'chart': owner['chart'], 'support_user': owner['support_user'], 'product_defaults': True, 'image': image}))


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
    copy = ROOT / LAUNCHER.name
    shutil.copyfile(launcher, copy)
    os.chmod(copy, 0o444)
    tenant_facts = {key: facts[key] for key in IMAGE_FACTS}
    tenant_facts.update(launcher_sha256=release.file_sha(copy), database=RECORD['database'], db_role=RECORD['db_role'], db_ip=RECORD['db_ip'], owner_uid=owner_uid,
                        owner_login=owner_login(), company_id=company_id, company_name=company_name,
                        currency=currency, config_sha256=release.file_sha(serving_conf()), marker_sha256=marker)
    path = ROOT / 'launcher-facts.private.json'
    release.write_private_facts(path, tenant_facts)
    release.report(receipt('facts', {'release': facts['release'], 'facts_sha256': release.file_sha(path),
                                     'owner_uid': owner_uid, 'company_id': company_id}))


def state():
    """What this system runs now: serve writes it, then each release cut-over or rollback."""
    path = ROOT / 'state.json'
    require(path.is_file(), '%s is not served yet (no state.json)' % RECORD['name'])
    return json.loads(path.read_text())


def write_state(data):
    path = ROOT / 'state.json'
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)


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


def login_answers(app):
    """Inside the ERP container: its login page answers for this system's address."""
    result = run('docker', 'exec', '-i', '--user', '101:101', app, 'python', '-B', '-', RECORD['hostname'],
                 input=LOGIN_CHECK.encode(), check=False, timeout=240)
    return 'LOGIN 200' in (result.stdout or b'').decode(errors='replace')


def stage_serve(_args):
    new_system()
    read_receipt('facts')
    require(not release.exists(app_name()), '%s already exists' % app_name())
    facts = json.loads((ROOT / 'launcher-facts.private.json').read_text())
    image = facts['candidate_image_id']
    size = read_receipt('create').get('server_size')   # the one PostgreSQL was started for
    workers = size['workers'] if size else release.WORKERS
    release.pdf_network(release.PDF_NET, release.PDF_SUBNET)
    release.start_pdf(pdf_name(), image, release.PDF_NET)
    release.run_app(app_name(), image, release.DB_NET, release.DATA_VOLUME, ROOT / 'launcher-facts.private.json',
                    ROOT / LAUNCHER.name, extra_networks=[release.PRIVATE_NET, release.PDF_NET],
                    aliases=[release.APP_ALIAS, None], pdf=True, workers=workers)
    require(login_answers(app_name()), '%s did not answer its login page; see: docker logs %s' % (app_name(), app_name()))
    restartable, reason = release.restart_check(app_name(), network=release.DB_NET)
    require(restartable, '%s would not start again: %s' % (app_name(), reason))
    current = {'app': app_name(), 'pdf': pdf_name(), 'image': image, 'release': facts['release'],
               'release_folder': RELEASE_FOLDER, 'facts': str(ROOT / 'launcher-facts.private.json'),
               'launcher': str(ROOT / LAUNCHER.name), 'facts_sha256': release.file_sha(ROOT / 'launcher-facts.private.json'),
               'workers': workers}
    write_state(current)
    release.report(receipt('serve', {**current, 'login': True, 'restarts_cleanly': True}))


def others_answer(port):
    """Through the gateway: every other address on this server still shows its login: the other
    systems' addresses and aliases, and an adopted system's own address (route adds only its aliases).
    jakh.net, which serves the website only, answers with its redirect to demo.jakh.net instead."""
    names = [name for record in on_host() if record['name'] != RECORD['name'] for name in [record['hostname'], *record['aliases']]]
    if RECORD['adopted']:
        names.insert(0, RECORD['hostname'])
    return {'still_answers:' + name: gateway_config.still_answers(release.http_full, port, name) for name in names}


# Inside the website container, to the URL the website itself sends enquiries to (its
# ENQUIRY_INTAKE_URL; only that container's address may use the internal listener): a request
# without the intake key. The receiving ERP refuses it (401) and the gateway names the system
# that answered (X-JAKH-Enquiries, gateway_config.enquiry_listener); jakh.net's ERP sends none.
ENQUIRY_CHECK = ("const url = process.env.ENQUIRY_INTAKE_URL; if (!url) { console.log('STATUS none -'); } else "
                 "fetch(url, {method: 'POST', headers: {'content-type': 'application/json'}, body: '{}'})"
                 ".then(response => console.log('STATUS ' + response.status + ' ' + (response.headers.get('x-jakh-enquiries') || '-')),"
                 " () => console.log('STATUS 0 -'))")


def enquiry_answer():
    """(status, system) of the website's enquiry path as the website container sees it, or None."""
    result = run('docker', 'exec', RECORD['website_container'], 'node', '-e', ENQUIRY_CHECK, check=False, timeout=60)
    match = re.search(r'STATUS (\S+) (\S+)', (result.stdout or b'').decode(errors='replace'))
    return match.groups() if match else None


def enquiry_listener_answer():
    """True when this system answered the website's enquiry path as expected, else what happened."""
    answer = enquiry_answer()
    if not answer:
        return 'no answer from the website container'
    if answer == ('401', RECORD['name']):
        return True
    if answer[0] in ('none', '0'):
        return {'none': 'the website has no ENQUIRY_INTAKE_URL', '0': 'no connection from the website'}[answer[0]]
    return 'HTTP %s from %s' % (answer[0], 'jakh.net' if answer[1] == '-' else answer[1])


# Anonymous calls the gateway refuses at a system's address (gateway_config.EXTERNAL_API_HIDDEN).
EXTERNAL_API = ('/xmlrpc/2/common', '/jsonrpc', '/json/2/res.users/search', '/web/session/authenticate', '/doc')


def rpc(port, path):
    """The status of an anonymous JSON-RPC call (no password, no key) through the gateway."""
    return release.http_status(port, path, method='POST', headers={'Content-Type': 'application/json'},
                               data=b'{"jsonrpc": "2.0", "method": "call", "params": {}}')[0]


def route_checks(port):
    """Through the gateway: every address route adds is served and hardened (an alias's checks are
    named key:alias), and every other address still answers."""
    def values(headers, name):
        return [value for key, value in headers if key.lower() == name]
    results = {}
    for address in gateway_config.served_names(RECORD):
        suffix = '' if address == RECORD['hostname'] else ':' + address
        release.HOSTNAME = address   # the Host the release helpers send, websocket included
        try:
            status, headers, body = release.http_full(port, '/web/login')
            cookies = values(headers, 'set-cookie')
            results.update({
                'login' + suffix: status == 200 and 'jakh-login-shell' in body,
                'cookies_secure_samesite' + suffix: bool(cookies) and all('; secure' in c.lower() and 'samesite=lax' in c.lower()
                                                                          for c in cookies),
                'hsts' + suffix: values(headers, 'strict-transport-security') == ['max-age=31536000'],
                'database_manager_hidden' + suffix: release.http_status(port, '/web/database/manager')[0] == 404,
                'external_api_hidden' + suffix: all(rpc(port, path) == 404 for path in EXTERNAL_API),
                'web_client_rpc' + suffix: rpc(port, '/web/webclient/version_info') == 200,
                'websocket' + suffix: release.websocket_accepted(lambda: release.websocket_status(port))})
        finally:
            release.HOSTNAME = RECORD['hostname']
    if RECORD['website_enquiries']:
        results['enquiry_listener'] = enquiry_listener_answer()
    results.update(others_answer(port))
    return results


def routable():
    """A new system once served, or an adopted one (jakh.net) for its aliases only."""
    if RECORD['adopted']:
        require(RECORD['aliases'], '%s is an adopted system; route only adds its aliases, and it has none' % RECORD['name'])
    else:
        read_receipt('serve')


def stage_route(_args):
    routable()
    here = gateway_config.host_records(RECORD['name'])
    try:
        reviewed = gateway_config.reviewed(here, SOURCE)
    except ValueError:
        reviewed = ''
    require('server_name %s;' % ' '.join(gateway_config.served_names(RECORD)) in reviewed,
            "This checkout's gateway/nginx.conf does not hold this system's reviewed entry; regenerate and review it")
    without = gateway_config.render(reviewed, [record for record in here if record['name'] != RECORD['name']])
    earlier = gateway_config.before_api_hidden(reviewed, here)   # this system already routed, its API reachable
    live = release.gateway_conf_path()
    current = live.read_text()
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)   # an adopted system has no folder before its first route
    previous = ROOT / 'previous-nginx.conf'
    if current != reviewed:
        require(current in (without, earlier),
                'The live gateway configuration is not the reviewed one without this system, or with its earlier entry; inspect it first')
        previous.write_text(current)
        os.chmod(previous, 0o600)
    require(previous.is_file() and previous.read_text() in (without, earlier), 'The saved previous gateway configuration is missing')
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
            ', '.join('%s: %s' % (key, results[key]) for key in failed),
            'back in place' if restored else 'written but nginx -t failed; check the gateway now'))
    release.report(receipt('route', {'hostname': RECORD['hostname'], 'names': gateway_config.served_names(RECORD),
                                     'sha256': release.sha(reviewed.encode()), 'results': results}))


def stage_route_rollback(_args):
    routable()
    previous = ROOT / 'previous-nginx.conf'
    require(previous.is_file(), 'No saved previous gateway configuration')
    live = release.gateway_conf_path()
    release.write_in_place(live, previous.read_bytes())
    require(release.reload_gateway(), 'nginx -t refused the previous configuration; check the gateway now')
    release.report(receipt('route-rollback', {'sha256': release.file_sha(live), **others_answer(release.gateway_port())}))


# ---------------------------------------------------------------- jakh.net serves the website only

WEBSITE_PAGES = ('/en/', '/ar/', '/robots.txt')
SIGN_IN = '/web/login?login_version=20261016-csrf2'   # the website's Sign in link (website/server/index.mjs)


def website_only_files():
    """(reviewed, before): this checkout's gateway file, where jakh.net sends its ERP paths to
    demo.jakh.net, and the same file with those paths served as in r6 (gateway_config.WEBSITE_ONLY)."""
    require(RECORD['adopted'] and RECORD['website_container'] and gateway_config.WEBSITE_ONLY_TARGET == 'https://' + RECORD['aliases'][0],
            'website-only is for jakh.net: the adopted system with the website and demo.jakh.net as its alias')
    try:
        reviewed = gateway_config.reviewed(gateway_config.host_records(RECORD['name']), SOURCE)
        return reviewed, gateway_config.with_erp_paths(reviewed)
    except ValueError as error:
        raise Stop("This checkout's gateway configuration: %s" % error) from None


def website_only_checks(port, enquiries):
    """Through the gateway as jakh.net: the website pages answer; the sign-in link and the other ERP
    paths go to demo.jakh.net with the same path and query (HSTS kept); the database manager and
    the intake stay hidden; the demo ERP signs in at its own address; every other address still
    answers; and the website's enquiries reach the same system as before."""
    def values(headers, name):
        return [value for key, value in headers if key.lower() == name]
    def get(path, host=RECORD['hostname']):
        return release.http_full(port, path, headers={'Host': host})
    status, headers, _body = get(SIGN_IN)
    results = {'sign_in_to_demo': status == 302 and values(headers, 'location') == [gateway_config.WEBSITE_ONLY_TARGET + SIGN_IN],
               'hsts': values(headers, 'strict-transport-security') == ['max-age=31536000']}
    status, headers, _body = get('/odoo')
    results['erp_paths_to_demo'] = status == 302 and values(headers, 'location') == [gateway_config.WEBSITE_ONLY_TARGET + '/odoo']
    for path in WEBSITE_PAGES:
        results['website:' + path] = get(path)[0] == 200
    results['database_manager_hidden'] = get('/web/database/manager')[0] == 404
    results['intake_hidden'] = get('/jakh-intake/enquiry')[0] == 404
    for name in RECORD['aliases']:
        status, _headers, body = get('/web/login', name)
        results['login:' + name] = status == 200 and 'jakh-login-shell' in body
    results.update(others_answer(port))
    answer = enquiry_answer()
    results['enquiries_unchanged'] = True if answer == enquiries else 'HTTP %s from %s' % answer if answer else 'no answer'
    return results


def stage_website_only(_args):
    """No downtime: jakh.net serves the website only; its ERP paths go to demo.jakh.net."""
    reviewed, before = website_only_files()
    live, port = release.gateway_conf_path(), release.gateway_port()
    current = live.read_text()
    require(current != reviewed, 'jakh.net already serves the website only; see website-only.receipt.json')
    require(current == before, 'The live gateway configuration is not the reviewed one with jakh.net serving the ERP; inspect it first')
    enquiries = enquiry_answer()
    require(enquiries and enquiries[0] == '401', "The website's enquiry path does not answer as expected now (%s); inspect it first" % (enquiries,))
    receipt('website-only-intent', {'path': str(live), 'from_sha256': release.sha(current.encode()),
                                    'to_sha256': release.sha(reviewed.encode()), 'enquiries': list(enquiries)})
    release.write_in_place(live, reviewed.encode())
    if not release.reload_gateway():
        release.write_in_place(live, current.encode())
        require(release.reload_gateway(), 'nginx -t refused the new AND the restored configuration; check the gateway now')
        raise Stop('nginx -t refused the new configuration; the previous one is back in place')
    results = website_only_checks(port, enquiries)
    failed = sorted(key for key, value in results.items() if value is not True)
    if failed:
        release.write_in_place(live, current.encode())
        restored = release.reload_gateway()
        raise Stop('Checks failed (%s); the previous configuration is %s' % (
            ', '.join('%s: %s' % (key, results[key]) for key in failed),
            'back in place' if restored else 'written but nginx -t failed; check the gateway now'))
    release.report(receipt('website-only', {'sha256': release.sha(reviewed.encode()), 'results': results}))


def stage_website_only_rollback(_args):
    """jakh.net serves its ERP paths again as in r6 (the exact swap back, nothing else changes)."""
    reviewed, before = website_only_files()
    live, port = release.gateway_conf_path(), release.gateway_port()
    current = live.read_text()
    require(current == reviewed, 'The live gateway configuration is not the reviewed website-only one; inspect it first')
    release.write_in_place(live, before.encode())
    if not release.reload_gateway():
        release.write_in_place(live, current.encode())
        require(release.reload_gateway(), 'nginx -t refused the previous AND the restored configuration; check the gateway now')
        raise Stop('nginx -t refused the configuration with the ERP paths; jakh.net stays website-only')
    status, _headers, body = release.http_full(port, '/web/login')
    results = {'jakh_net_sign_in': status == 200 and 'jakh-login-shell' in body, 'website': release.http_full(port, '/en/')[0] == 200}
    release.report(receipt('website-only-rollback', {'sha256': release.sha(before.encode()), 'results': results}))
    require(all(value is True for value in results.values()), 'The ERP paths are back but a check failed; inspect the gateway')


def observe_release():
    current = state() if (ROOT / 'state.json').is_file() else {'app': app_name(), 'pdf': pdf_name()}
    names = [RECORD['db_container'], current['app'], current['pdf']]
    containers = {name: ('running' if release.running(name) else 'present' if release.exists(name) else 'absent')
                  for name in names}
    image = release.inspect(current['app']).get('Image') if containers[current['app']] == 'running' else None
    return containers, {
        'tenant': RECORD['name'],
        'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'release': current.get('release'),
        'recorded_image_id': current.get('image'),
        'running_image_id': image,
        'services_running': all(value == 'running' for value in containers.values()),
    }


def stage_release_observation(_args):
    new_system()
    _containers, observation = observe_release()
    release.report(observation)


def stage_status(_args):
    containers, observation = observe_release()
    release.report({'tenant': RECORD['name'], 'adopted': RECORD['adopted'], 'hostname': RECORD['hostname'],
                    'release': observation['release'], 'containers': containers, 'release_observation': observation,
                    'receipts': sorted(str(path.relative_to(ROOT)) for path in ROOT.rglob('*.receipt.json')) if ROOT.exists() else []})


def website_setting(name):
    """One value of the host website's configuration (its container environment), never printed."""
    variables = release.inspect(RECORD['website_container'])['Config']['Env'] or []
    values = [item.split('=', 1)[1].strip() for item in variables if item.startswith(name + '=')]
    return values[0] if len(values) == 1 else None


def stage_mail(_args):
    """Outgoing mail through Brevo, as jakh.net's ERP has it (release.py MAIL_SCRIPT): the server, the
    sender's alias domain, and one test email to the owner. On a host with the website, its own Brevo
    key and sender are used, read here from its configuration; otherwise both are asked for on the
    terminal (hidden key). The key reaches the ERP with the script on standard input only; it is
    never printed, in a command line or in a receipt."""
    import getpass
    new_system()
    current = state()
    require(release.running(current['app']), '%s is not running' % current['app'])
    if RECORD['website_container']:
        key, sender = website_setting('BREVO_API_KEY'), website_setting('SMTP_FROM')
        require(key and sender, 'The website %s has no Brevo key or sender; nothing was changed' % RECORD['website_container'])
    else:
        sender = input('Sender address (for example notifications@customer-domain): ').strip()
        key = getpass.getpass('Brevo API key (input hidden): ').strip()
    require(len(key) >= 32 and not any(c.isspace() for c in key), 'That does not look like a Brevo API key; nothing was changed')
    require(records.EMAIL.fullmatch(sender), 'The sender is not an email address; nothing was changed')
    domain = sender.split('@', 1)[1]
    owner_uid = json.loads(Path(current['facts']).read_text())['owner_uid']
    script = release.MAIL_SCRIPT % (key, 'Brevo (%s)' % domain, domain, domain, domain, owner_uid, sender)
    result = run('docker', 'exec', '-i', '--user', '101:101', current['app'], 'python', '-B', '-m', 'jakh_erp', 'shell',
                 '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'], '--no-http', input=script.encode(),
                 check=False, timeout=600)
    text = (result.stdout or b'').decode(errors='replace')
    line = next((row for row in text.splitlines() if row.startswith('JAKH_MAIL_RESULT ')), None)
    require(line, 'The ERP did not report the mail result (exit %s); see: docker logs %s' % (result.returncode, current['app']))
    erp = json.loads(line.split(' ', 1)[1])
    erp = {name: (value.replace(key, '[key]') if isinstance(value, str) else value) for name, value in erp.items()}
    release.report(receipt('mail', {'sender': sender, 'results': erp}))
    require(erp.get('brevo_key_accepted') and erp.get('test_email_state') == 'sent',
            'Brevo did not accept the key or the test email; see the results above')


USAGE_SCRIPT = '''
import json
env['ir.config_parameter'].sudo().set_str('jakh.usage_key_sha256', %r)
env.cr.commit()
print('JAKH_USAGE_RESULT ' + json.dumps({'usage_key_sha256_prefix': %r}))
'''


def stage_usage_key(_args):
    """The CRM's per-system usage key: typed hidden, stored in the ERP as its SHA-256 only."""
    import getpass
    new_system()
    current = state()
    require(release.running(current['app']), '%s is not running' % current['app'])
    key = getpass.getpass('Usage key from JAKH CRM (input hidden): ').strip()
    require(32 <= len(key) <= 512 and not any(c.isspace() for c in key), 'That does not look like the key JAKH CRM shows; nothing was changed')
    digest = hashlib.sha256(key.encode()).hexdigest()
    result = run('docker', 'exec', '-i', '--user', '101:101', current['app'], 'python', '-B', '-m', 'jakh_erp', 'shell',
                 '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'], '--no-http', input=(USAGE_SCRIPT % (digest, digest[:8])).encode(),
                 check=False, timeout=600)
    text = (result.stdout or b'').decode(errors='replace')
    line = next((row for row in text.splitlines() if row.startswith('JAKH_USAGE_RESULT ')), None)
    require(line, 'The ERP did not confirm the usage key (exit %s); see: docker logs %s' % (result.returncode, current['app']))
    release.report(receipt('usage-key', json.loads(line.split(' ', 1)[1])))


# Runs in jakh.net's ERP shell (the demonstration database): the CRM's key as its SHA-256 only,
# demo accounts on (which also turns outgoing email off), every designation's demonstration user
# prepared by the owner account for View as, and the real accounts whose contact has an email.
DEMO_ACCESS_SCRIPT = '''
import json
Parameters = env['ir.config_parameter'].sudo()
result = {'demonstration_database': Parameters.get_bool('jakh_branding.demonstration_database'),
          'release_has_demo_accounts': 'jakh.demo.access' in env}
if all(result.values()):
    Parameters.set_str('jakh.demo_access_key_sha256', %r)
    Parameters.set_bool('jakh_branding.demo_accounts', True)
    ViewAs = env['jakh.view.as'].with_user(env.ref('base.user_admin'))
    personas = [ViewAs._demonstration_user(preset).login
                for preset in env['jakh.access.preset'].sudo().search([('available', '=', True)])]
    Users = env['res.users'].sudo()
    real = Users.search([('share', '=', False), ('jakh_demo_lead', '=', False), ('jakh_view_as_demo', '=', False)])
    result.update(key_sha256_prefix=%r, demo_accounts=True, outgoing_email='off', designations_prepared=len(personas),
                  portal_personas=Users.search_count([('share', '=', True), ('jakh_view_as_demo', '=', True)]),
                  real_accounts_with_contact_email=[{'id': user.id, 'name': user.name} for user in real if user.partner_id.email])
    env.cr.commit()
print('JAKH_DEMO_ACCESS_RESULT ' + json.dumps(result))
'''


def secret_input(prompt):
    """A key typed into a hidden prompt, or piped in (one line) so one command can give it to the CRM too."""
    import getpass
    if sys.stdin.isatty():
        return getpass.getpass(prompt).strip()
    return sys.stdin.readline().strip()


def stage_demo_access_key(_args):
    """The key JAKH CRM uses to give leads demo accounts, on jakh.net's demonstration database."""
    require(RECORD['adopted'] and RECORD['website_container'], 'demo-access-key is for the demo ERP (--tenant demo)')
    require(release.running(release.NEW_APP), '%s is not running' % release.NEW_APP)
    key = secret_input('Demo access key from JAKH CRM (input hidden): ')
    require(32 <= len(key) <= 512 and not any(c.isspace() for c in key), 'That does not look like the key JAKH CRM uses; nothing was changed')
    digest = hashlib.sha256(key.encode()).hexdigest()
    result = release.erp_shell(DEMO_ACCESS_SCRIPT % (digest, digest[:8]))
    text = (result.stdout or b'').decode(errors='replace')
    line = next((row for row in text.splitlines() if row.startswith('JAKH_DEMO_ACCESS_RESULT ')), None)
    require(line, 'The ERP did not confirm the demo access key; see: docker logs %s' % release.NEW_APP)
    answer = json.loads(line.split(' ', 1)[1])
    release.report(receipt('demo-access-key', answer))
    require(answer['demonstration_database'], 'Turn on Settings -> Demonstration database first; nothing was changed')
    require(answer['release_has_demo_accounts'], 'The running ERP release has no demo accounts yet; nothing was changed')


def stage_restart_check(_args):
    """Read-only, any time: would this system's ERP start again after a restart, a crash or a reboot?"""
    new_system()
    current = state()
    require(release.running(current['app']), '%s is not running' % current['app'])
    ok, reason = release.restart_check(current['app'], network=release.DB_NET)
    release.report({'tenant': RECORD['name'], 'container': current['app'], 'restarts_cleanly': ok, **({'refusal': reason} if reason else {})})
    require(ok, '%s would refuse to start again: %s' % (current['app'], reason))


# ---------------------------------------------------------------- a release of a served system

STATE_KEYS = ('app', 'pdf', 'image', 'release', 'release_folder', 'facts', 'launcher', 'facts_sha256', 'workers')

IN_APP_CHECK = '''
import json, sys, time, urllib.error, urllib.request
def get(language=None):
    headers = {'Host': sys.argv[1], **({'Accept-Language': language} if language else {})}
    try:
        request = urllib.request.Request('http://127.0.0.1:8069/web/login', headers=headers)
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode(errors='replace')
    except urllib.error.HTTPError as error:
        return error.code, ''
    except OSError:
        return 0, ''
for attempt in range(60):
    status, body = get()
    if status == 200:
        break
    time.sleep(3)
arabic_status, arabic = get('ar')
print('CHECK ' + json.dumps({'login': status == 200 and 'jakh-login-shell' in body and 'jakh-login-languages' in body
                                      and '/web/signup' not in body,
                             'arabic_login_rtl': arabic_status == 200 and 'dir="rtl"' in arabic}))
'''

# A governed PDF through the sandboxed service; a new system without projects uses a temporary
# one. Everything is rolled back.
PDF_CHECK = '''
import resource
resource.setrlimit(resource.RLIMIT_AS, (2560*1024*1024, resource.getrlimit(resource.RLIMIT_AS)[1]))
admin = env(user=env.ref('base.user_admin'))
project = admin['project.project'].search([], limit=1) or admin['project.project'].create({'name': 'JAKH release check'})
report = admin['jakh.construction.report'].create({'project_id': project.id})
data, kind = admin['ir.actions.report'].with_context(force_report_rendering=True)._render_qweb_pdf(
    'jakh_operations.report_construction_control', report.ids)
print('PDF_OK' if kind == 'pdf' and data.startswith(b'%PDF-') else 'PDF_BAD')
env.cr.rollback()
'''


def release_context(args):
    """What this system runs now (state.json), the release on this host (its image-level facts;
    this checkout's launcher must belong to it) and this release's folder for the system."""
    new_system()
    current = state()
    target, _launcher = base_release()
    selection = None
    if getattr(args, 'selected_target', None):
        fleet_plan = load('jakh_fleet_release_plan_for_tenant', HERE / 'fleet_release_plan.py')
        try:
            selection = fleet_plan.read_selected_target(args.selected_target)
        except (OSError, ValueError):
            raise Stop('The selected quarterly target cannot be read or is invalid') from None
        require((selection['tenant'], selection['release'], selection['image_id'])
                == (RECORD['name'], target['release'], target['candidate_image_id']),
                'The selected quarterly target differs from this tenant or the pinned host release')
    root = ROOT / 'releases' / RELEASE_FOLDER
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    release.RELEASE_ROOT = root   # receipts, logs, backups, facts and the PDF token of this release
    return current, target, root, selection


def require_selected_target(previous, selection):
    require(previous.get('fleet_target') == selection,
            'The quarterly target changed or is missing; repeat the prior release stage with the same target')


def release_names():
    """The ERP and PDF containers of this release of the system."""
    return 'jakh-%s-%s' % (RECORD['name'], RELEASE_FOLDER), 'jakh-pdf-%s-%s' % (RECORD['name'], RELEASE_FOLDER)


def rehearsal_names():
    base = 'jakh-%s-rehearsal' % RECORD['name']
    return {key: '%s-%s' % (base, key) for key in ('db', 'app', 'pdf', 'net', 'pdf-net', 'pg', 'data')}


def clean_rehearsal():
    """Remove only this system's disposable rehearsal copies (all named jakh-NAME-rehearsal-*)."""
    names = rehearsal_names()
    for key in ('app', 'pdf', 'db'):
        run('docker', 'rm', '-f', names[key], check=False)
    for key in ('net', 'pdf-net'):
        run('docker', 'network', 'rm', names[key], check=False)
    for key in ('pg', 'data'):
        run('docker', 'volume', 'rm', names[key], check=False)


def module_plan(container, facts):
    """-u every installed JAKH module (r3 and r6 changed modules without raising their version,
    and a system may skip releases); -i every module the release requires that is not installed."""
    rows = release.psql(container, RECORD['database'], 'select name, state from ir_module_module order by 1', PG_ADMIN)
    states = dict(line.split('|') for line in rows.splitlines())
    update = sorted(name for name, value in states.items() if name.startswith('jakh_') and value == 'installed')
    install = sorted(name for name in facts['required_modules'] if states.get(name) != 'installed')
    require(update and all(release.MODULE_NAME.fullmatch(name) for name in update + install), 'Unexpected module names')
    return update, install


def upgrade(image, update, install, log_name, **where):
    """One native run of the release image on this system's database (or a rehearsal copy's)."""
    args = ['-B', '-m', 'jakh_erp', '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'], '--no-http',
            '--stop-after-init', '--max-cron-threads', '0']
    if install:
        args += ['-i', ','.join(install), '--without-demo=True']
    require_clean_log(image_run(image, *args, '-u', ','.join(update), **where), log_name, 'Module upgrade')


def release_facts(current, target, path, db_ip=None):
    """This system's launcher facts with the release's image-level facts, and this checkout's
    launcher beside them; db_ip for a rehearsal copy."""
    launcher = path.parent / LAUNCHER.name
    if not launcher.exists():
        shutil.copyfile(LAUNCHER, launcher)
        os.chmod(launcher, 0o444)
    require(release.file_sha(launcher) == release.file_sha(LAUNCHER), 'A different launcher is at %s; inspect it first' % launcher)
    # Only the keys this launcher validates: facts of an earlier release kind may hold others.
    facts = {key: value for key, value in json.loads(Path(current['facts']).read_text()).items() if key in customer.KEYS}
    facts.update({key: target[key] for key in IMAGE_FACTS}, launcher_sha256=release.file_sha(launcher))
    if db_ip:
        facts['db_ip'] = db_ip
    release.write_private_facts(path, facts)
    return path, launcher


def in_app_checks(container):
    """Inside the ERP container (no published port needed): the login page in English and Arabic."""
    result = run('docker', 'exec', '-i', '--user', '101:101', container, 'python', '-B', '-', RECORD['hostname'],
                 input=IN_APP_CHECK.encode(), check=False, timeout=300)
    lines = [line for line in (result.stdout or b'').decode(errors='replace').splitlines() if line.startswith('CHECK ')]
    return json.loads(lines[-1][len('CHECK '):]) if lines else {'login': False, 'arabic_login_rtl': False}


def pdf_check(container):
    result = run('docker', 'exec', '-i', '--user', '101:101', container, 'python', '-B', '-m', 'jakh_erp', 'shell',
                 '-c', release.CONTROL + '/clone.conf', '-d', RECORD['database'], '--no-http', input=PDF_CHECK.encode(),
                 check=False, timeout=600)
    return 'PDF_OK' in (result.stdout or b'').decode(errors='replace')


def release_checks(app, db_container, facts, base_counts, network):
    """The release's checks on a running ERP of this system (a rehearsal copy or the live one)."""
    results = in_app_checks(app)
    versions = release.module_versions(db_container, RECORD['database'], PG_ADMIN)
    results['guarded_module_versions'] = all(tuple(versions.get(name, ())) == (version, 'installed')
                                             for name, version in facts['module_versions'].items())
    states = release.module_states(db_container, RECORD['database'], sorted(facts['required_modules']), PG_ADMIN)
    results['required_modules_installed'] = all(states.get(name) == 'installed' for name in facts['required_modules'])
    results['signup_invitation_only'] = release.psql(
        db_container, RECORD['database'], "select coalesce((select value from ir_config_parameter "
        "where key='auth_signup.invitation_scope'),'b2b')", PG_ADMIN) == 'b2b'
    if release.WORKERS:
        results['websocket_evented_port'] = release.websocket_accepted(lambda: release.evented_port_status(app))
    results['restarts_cleanly'] = release.restart_check(app, network=network)[0]
    results['pdf_service_requires_token'] = release.pdf_refuses_without_token(app)
    results['pdf_through_service'] = pdf_check(app)
    before = release.business(base_counts)
    after = release.business(release.table_counts(db_container, RECORD['database'], PG_ADMIN))
    results['business_counts_changed'] = {table: [before.get(table), after.get(table)] for table in sorted(set(before) | set(after))
                                          if before.get(table) != after.get(table)}
    return results, versions


def review(results, install):
    """Blocking checks, and business-table count changes that need review (as release.py: the
    reviewed INSTALL_MAY_CHANGE tables, and tables that a module install creates, do not block)."""
    blocking = sorted(key for key, value in results.items() if key != 'business_counts_changed' and value is not True)
    changes = {table: values for table, values in results['business_counts_changed'].items()
               if table not in release.INSTALL_MAY_CHANGE and not (install and values[0] is None)}
    return blocking, changes


def data_bytes(image):
    text = out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data:ro' % RECORD['data_volume'],
               '--entrypoint', 'du', image, '-sb', '/data')
    return int(text.split()[0])


def require_running_as_recorded(current):
    require(release.running(current['app']) and release.inspect(current['app'])['Image'] == current['image'],
            '%s is not running as state.json records; inspect it first' % current['app'])


def stage_release_plan(args):
    current, target, _root, selection = release_context(args)
    image = target['candidate_image_id']
    require(target['release'] != current['release'], '%s already runs %s' % (RECORD['name'], current['release']))
    require_running_as_recorded(current)
    require(run('docker', 'image', 'inspect', image, check=False).returncode == 0,
            'The release image is not on this server (a customer server: host.py ship-import)')
    facts = json.loads(Path(current['facts']).read_text())
    for key in ('addons_paths', 'data_destination'):
        require(target[key] == facts[key], 'This release changes %s; the serving configuration would have to be renewed, '
                                           'which this tool does not do yet' % key)
    for name in release_names():
        require(not release.exists(name), '%s already exists; inspect it first' % name)
    names, taken = rehearsal_names(), release.docker_subnets()
    for key, subnet in (('net', RECORD['rehearsal']['subnet']), ('pdf-net', RECORD['rehearsal']['pdf_subnet'])):
        require(taken.get(subnet) in (None, names[key]), 'Rehearsal subnet %s is used by %s' % (subnet, taken.get(subnet)))
    update, install = module_plan(RECORD['db_container'], target)
    database, files = int(db_sql('select pg_database_size(current_database())')), data_bytes(current['image'])
    # The rehearsal's backup and restored copy, then the final backup at cut-over.
    needed, free = 3 * (database + files) / 1e9 + MIN_FREE_GB, shutil.disk_usage('/').free / 1e9
    require(free >= needed, 'Not enough free disk: %.1f GB free, %.1f GB needed' % (free, needed))
    release.report(receipt('release-plan', {'from_release': current['release'], 'from_facts_sha256': current['facts_sha256'],
                                            'to_release': target['release'], 'to_image': image, 'update': update,
                                            'install': install, **({'fleet_target': selection} if selection else {}),
                                            'database_gb': round(database / 1e9, 2),
                                            'files_gb': round(files / 1e9, 2), 'free_gb': round(free, 2)}))


def stage_release_rehearse(args):
    current, target, root, selection = release_context(args)
    plan = read_receipt('release-plan')
    require_selected_target(plan, selection)
    image = target['candidate_image_id']
    require((plan['from_facts_sha256'], plan['to_image']) == (current['facts_sha256'], image),
            'The system or the release changed since release-plan; run it again')
    names, rehearsal = rehearsal_names(), RECORD['rehearsal']
    clean_rehearsal()   # disposable copies from an earlier attempt of this stage only
    for key in ('db', 'app', 'pdf'):
        require(not release.exists(names[key]), names[key] + ' could not be removed')
    taken = release.docker_subnets()
    for subnet in (rehearsal['subnet'], rehearsal['pdf_subnet']):
        require(subnet not in taken, 'Rehearsal subnet %s is used by %s' % (subnet, taken.get(subnet)))
    copy = root / 'rehearsal-backup'
    if copy.exists():
        shutil.rmtree(copy)
    # Online: pg_dump's snapshot is consistent; the filestore archive may hold extra files, never miss any.
    backup = release.backup_into(copy, image=current['image'])
    run('docker', 'network', 'create', '--internal', '--subnet', rehearsal['subnet'], names['net'])
    run('docker', 'volume', 'create', names['pg'])
    run('docker', 'volume', 'create', names['data'])
    release.make_db(names['db'], names['net'], rehearsal['db_ip'], names['pg'], PG_ADMIN)
    release.restore_into(names['db'], names['data'], copy, PG_ADMIN, image=current['image'])
    require(release.business(release.table_counts(names['db'], RECORD['database'], PG_ADMIN)) == release.business(backup['counts']),
            'The restored copy differs from the backup counts')
    update, install = module_plan(names['db'], target)
    upgrade(image, update, install, 'rehearsal-upgrade.log', network=names['net'], db_ip=rehearsal['db_ip'], data_volume=names['data'])
    facts, launcher = release_facts(current, target, root / 'rehearsal-facts.private.json', db_ip=rehearsal['db_ip'])
    release.pdf_network(names['pdf-net'], rehearsal['pdf_subnet'])
    pdf_healthy = release.start_pdf(names['pdf'], image, names['pdf-net'])
    release.run_app(names['app'], image, names['net'], names['data'], facts, launcher, extra_networks=[names['pdf-net']],
                    aliases=[None], cron=0, pdf=True, workers=release.WORKERS)
    results, versions = release_checks(names['app'], names['db'], target, backup['counts'], names['net'])
    results['pdf_service_healthy'] = pdf_healthy
    blocking, changes = review(results, install)
    passed = not blocking and not changes
    if passed:
        clean_rehearsal()   # a failed rehearsal stays up for inspection (docker logs)
        shutil.rmtree(copy)
    release.report(receipt('release-rehearse', {
        'passed': passed, 'from_release': current['release'], 'from_facts_sha256': current['facts_sha256'],
        'to_release': target['release'], 'to_image': image, 'update': update, 'install': install, 'results': results,
        **({'fleet_target': selection} if selection else {}),
        'versions': versions, 'blocking': blocking, 'business_counts_changed_after_review': changes,
        'disposable_copies_removed': passed}))
    require(passed, 'Rehearsal checks did not all pass; the live system was not touched')


def prune(current, keep):
    """One rollback point is kept: this cut-over's final backup and the containers it stopped.
    The containers stopped by the release before, and every other final backup, go."""
    removed = []
    previous = current.get('previous') or {}
    for name in (previous.get('app'), previous.get('pdf')):
        if name and release.exists(name) and not release.running(name):
            run('docker', 'rm', name)
            removed.append(name)
    for folder in sorted((ROOT / 'releases').glob('*/final-backup-*')):
        if folder != keep and folder.is_dir():
            shutil.rmtree(folder)
            removed.append(str(folder.relative_to(ROOT)))
    return removed


def stage_release_cutover(args):
    current, target, root, selection = release_context(args)
    rehearsed = read_receipt('release-rehearse')
    require_selected_target(rehearsed, selection)
    image = target['candidate_image_id']
    require(rehearsed['passed'], 'The rehearsal did not pass')
    require((rehearsed['from_facts_sha256'], rehearsed['to_image']) == (current['facts_sha256'], image),
            'The system or the release changed since the rehearsal; rehearse again')
    app, pdf = release_names()
    for name in (app, pdf):
        require(not release.exists(name), '%s already exists; inspect it first' % name)
    require_running_as_recorded(current)
    update, install = module_plan(RECORD['db_container'], target)
    require([update, install] == [rehearsed['update'], rehearsed['install']], 'The modules to change differ from the rehearsal; rehearse again')
    restartable, reason = release.restart_check(current['app'], network=release.DB_NET)
    require(restartable, '%s would refuse to start again (%s); it was NOT stopped' % (current['app'], reason))  # rollback restarts it
    routed = (ROOT / 'route.receipt.json').exists()
    port = release.gateway_port() if routed else None
    final = root / ('final-backup-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    receipt('release-cutover-intent', {'from': current, 'app': app, 'pdf': pdf, 'image': image, 'final_backup': str(final)})
    release.stop_app(current['app'])
    run('docker', 'update', '--restart', 'no', current['app'], current['pdf'])
    run('docker', 'stop', '--time', '15', current['pdf'])   # only one service may answer as "pdf"
    try:
        details = release.backup_into(final, image=current['image'])
    except Stop as error:
        for name in (current['pdf'], current['app']):   # nothing was changed yet
            run('docker', 'update', '--restart', 'unless-stopped', name)
            run('docker', 'start', name)
        raise Stop('The final backup failed (%s); nothing was changed and %s runs again' % (error, current['app'])) from None
    receipt('release-final-backup', {'directory': str(final), **details})
    try:
        upgrade(image, update, install, 'cutover-upgrade.log')
        release.start_pdf(pdf, image, release.PDF_NET)
        facts, launcher = release_facts(current, target, root / 'launcher-facts.private.json')
        release.run_app(app, image, release.DB_NET, release.DATA_VOLUME, facts, launcher,
                        extra_networks=[release.PRIVATE_NET, release.PDF_NET], aliases=[release.APP_ALIAS, None], pdf=True,
                        workers=current['workers'])   # PostgreSQL keeps running with this size's settings
    except Stop as error:
        raise Stop('%s. %s is stopped: run release-rollback' % (error, RECORD['name'])) from None
    results, versions = release_checks(app, RECORD['db_container'], target, details['counts'], release.DB_NET)
    if routed:
        results['login_through_gateway'] = release.wait_http(port, attempts=40)
    blocking = sorted(key for key, value in results.items() if key != 'business_counts_changed' and value is not True)
    if blocking:
        receipt('release-cutover-failed', {'results': results, 'versions': versions, 'blocking': blocking})
        raise Stop('Checks failed after the cut-over (%s): run release-rollback' % ', '.join(blocking))
    removed = prune(current, final)
    previous = {key: value for key, value in current.items() if key != 'previous'}
    write_state({'app': app, 'pdf': pdf, 'image': image, 'release': target['release'], 'release_folder': RELEASE_FOLDER,
                 'facts': str(facts), 'launcher': str(launcher), 'facts_sha256': release.file_sha(facts),
                 'workers': current['workers'], 'previous': previous})
    release.report(receipt('release-cutover', {'from_release': current['release'], 'to_release': target['release'], 'app': app,
                                               'pdf': pdf, 'image': image, 'results': results, 'versions': versions,
                                               **({'fleet_target': selection} if selection else {}),
                                               'previous_kept_stopped': [previous['app'], previous['pdf']],
                                               'rollback_point': str(final), 'removed': removed}))


def stage_release_rollback(_args):
    """Only before users write to the new release: their writes would be lost."""
    new_system()
    root = ROOT / 'releases' / RELEASE_FOLDER
    release.RELEASE_ROOT = root
    intent, taken = read_receipt('release-cutover-intent'), read_receipt('release-final-backup')
    final, previous = Path(intent['final_backup']), intent['from']
    require(taken['directory'] == str(final) and (final / 'jakh_prod.dump').is_file() and (final / 'data.tar').is_file()
            and release.file_sha(final / 'jakh_prod.dump') == taken['dump_sha256']
            and release.file_sha(final / 'data.tar') == taken['data_sha256'],
            'The final backup is missing or changed; restore from the off-server backups instead')
    for name in (previous['app'], previous['pdf']):
        require(release.exists(name), '%s is gone; restore from the off-server backups instead' % name)
    if release.exists(intent['app']):
        logs = run('docker', 'logs', '--tail', '400', intent['app'], check=False)
        log = root / 'rolled-back-app.log'
        log.write_bytes((logs.stdout or b'') + (logs.stderr or b''))
        os.chmod(log, 0o600)
        run('docker', 'rm', '-f', intent['app'])
    run('docker', 'rm', '-f', intent['pdf'], check=False)   # the PDF service holds no data
    if release.running(previous['app']):
        release.stop_app(previous['app'])
    run('docker', 'exec', RECORD['db_container'], 'dropdb', '-U', PG_ADMIN, '--if-exists', RECORD['database'])
    release.restore_into(RECORD['db_container'], RECORD['data_volume'], final, PG_ADMIN, clear_files=True, image=previous['image'])
    require(release.business(release.table_counts(RECORD['db_container'], RECORD['database'], PG_ADMIN)) == release.business(taken['counts']),
            'The restored database differs from the final backup counts; the ERP stays stopped')
    for name in (previous['pdf'], previous['app']):
        run('docker', 'update', '--restart', 'unless-stopped', name)
        run('docker', 'start', name)
    login = login_answers(previous['app'])
    write_state(previous)
    for name in ('release-cutover', 'release-rehearse'):   # another attempt rehearses again
        (root / ('%s.receipt.json' % name)).unlink(missing_ok=True)
    release.report(receipt('release-rollback', {'restored_from': str(final), 'app': previous['app'], 'release': previous['release'],
                                                'login': login}))
    require(login, '%s did not answer its login page; see: docker logs %s' % (previous['app'], previous['app']))


# ---------------------------------------------------------------- putting a backup back

COUNTS = ('select (select count(*) from res_users), (select count(*) from res_company), '
          "(select count(*) from ir_module_module where state = 'installed'), (select count(*) from ir_attachment)")
MODULE_VERSIONS = "select name || '=' || latest_version from ir_module_module where state = 'installed' and name like 'jakh%' order by name"


def live_counts():
    return dict(zip(('users', 'companies', 'installed_modules', 'attachments'), map(int, db_sql(COUNTS).split('|')), strict=True))


def replace_data(folder, image):
    """The database and files of ``folder`` (jakh_prod.dump, data.tar) in place of the live ones. The ERP must be stopped."""
    run('docker', 'exec', RECORD['db_container'], 'dropdb', '-U', PG_ADMIN, '--if-exists', RECORD['database'])
    release.restore_into(RECORD['db_container'], RECORD['data_volume'], folder, PG_ADMIN, clear_files=True, image=image)


def start_again(current):
    run('docker', 'update', '--restart', 'unless-stopped', current['app'])
    run('docker', 'start', current['app'])
    return login_answers(current['app'])


def stop_and_save(current, folder):
    """Stop the ERP and save its present state in ``folder``; the ERP runs again if that fails."""
    if release.running(current['app']):
        restartable, reason = release.restart_check(current['app'], network=release.DB_NET)
        require(restartable, '%s would refuse to start again (%s); it was NOT stopped' % (current['app'], reason))
        release.stop_app(current['app'])
    run('docker', 'update', '--restart', 'no', current['app'])
    try:
        return {**live_counts(), **release.backup_into(folder, image=current['image'])}
    except Exception as error:  # noqa: BLE001 - nothing was changed yet, so the ERP starts again whatever failed
        start_again(current)
        raise Stop('The present state could not be saved (%s); nothing was changed and the ERP runs again' % error) from None


def swap(current, folder, saved, expected):
    """Put ``folder`` into the stopped system, compare ``expected`` counts and start it; ``saved`` comes back on any failure."""
    try:
        replace_data(folder, current['image'])
        found = live_counts()
        require(all(found[key] == value for key, value in expected.items()),
                'The restored system holds %s, not %s' % (found, expected))
        require(start_again(current), 'The ERP did not answer its login page')
    except Exception as error:  # noqa: BLE001 - whatever failed, the customer's present data comes back first
        try:
            if release.running(current['app']):
                release.stop_app(current['app'])
            replace_data(saved, current['image'])
            back = start_again(current)
        except Exception as second:  # noqa: BLE001
            raise Stop('%s. The saved state could not be put back either (%s): the ERP is stopped and its state is in %s'
                       % (error, second, saved)) from None
        raise Stop('%s. The state from before is back%s' % (error, '' if back else ', but the login page does not answer')) from None
    return found


def to_replace(args):
    """The served system whose data a restore replaces. Its ERP may be stopped: damaged data can keep it from starting."""
    new_system()
    require(args.confirm == RECORD['name'], 'This replaces the data of %s; add --confirm %s' % (RECORD['hostname'], RECORD['name']))
    current = state()
    require(release.exists(current['app']) and release.inspect(current['app'])['Image'] == current['image'],
            '%s is not the ERP state.json records; inspect it first' % current['app'])
    # Two copies of the database and files (the backup and the present state), and the throw-away copy.
    needed = 3 * (int(db_sql("select pg_database_size('%s')" % RECORD['database'])) + data_bytes(current['image'])) / 1e9 + MIN_FREE_GB
    free = shutil.disk_usage('/').free / 1e9
    require(free >= needed, 'Not enough free disk: %.1f GB free, %.1f GB needed' % (free, needed))
    return current


def stage_restore(args):
    current = to_replace(args)
    root = ROOT / 'restore'
    try:
        config = backup_tool.load_config(RECORD['name'])
        tested = backup_tool.verify(config, args.backup, MODULE_VERSIONS)   # a throw-away copy: nothing live is touched yet
    except backup_tool.Failed as error:
        raise Stop('The backup did not pass its restore test (%s); nothing was changed' % error) from None
    require(tested['lines'] == db_sql(MODULE_VERSIONS).splitlines(),
            'The backup of %s is of another release than the one this system runs; nothing was changed. Directly after a release '
            'use release-rollback' % tested['restored'])
    expected = {key: tested[key] for key in ('users', 'companies', 'installed_modules', 'attachments')}
    shutil.rmtree(root, ignore_errors=True)   # the state an earlier restore saved: one is kept
    root.mkdir(mode=0o700, parents=True)
    chosen, saved = root / 'chosen', root / 'before'
    chosen.mkdir(mode=0o700)
    try:
        backup_tool.fetch(backup_tool.remote_folder(config, tested['restored']), chosen)
        with gzip.open(chosen / 'data.tar.gz') as packed, open(chosen / 'data.tar', 'wb') as plain:
            shutil.copyfileobj(packed, plain)
        before = stop_and_save(current, saved)
        receipt('restore-intent', {'backup': tested['restored'], 'before': before, 'folder': str(saved)})
        swap(current, chosen, saved, expected)
    except (backup_tool.Failed, EOFError, OSError) as error:
        raise Stop('The backup could not be prepared (%s); nothing was changed' % error) from None
    finally:
        shutil.rmtree(chosen, ignore_errors=True)
    release.report(receipt('restore', {'restored': tested['restored'], 'counts': expected, 'login': True, 'state_before_kept_in': str(saved)}))


def stage_restore_undo(args):
    current = to_replace(args)
    read_receipt('restore')
    intent = read_receipt('restore-intent')
    saved, before = Path(intent['folder']), intent['before']
    require((saved / 'jakh_prod.dump').is_file() and (saved / 'data.tar').is_file()
            and release.file_sha(saved / 'jakh_prod.dump') == before['dump_sha256']
            and release.file_sha(saved / 'data.tar') == before['data_sha256'], 'The state saved by the restore is missing or changed')
    undone = saved.with_name('undone')
    shutil.rmtree(undone, ignore_errors=True)
    stop_and_save(current, undone)
    counts = swap(current, saved, undone, {key: before[key] for key in ('users', 'companies', 'installed_modules', 'attachments')})
    (ROOT / 'restore.receipt.json').unlink(missing_ok=True)
    release.report(receipt('restore-undo', {'counts': counts, 'login': True, 'undone_state_kept_in': str(undone)}))


# ---------------------------------------------------------------- retiring a system

def backup_timers():
    return 'jakh-backup@%s.timer' % RECORD['name'], 'jakh-backup-verify@%s.timer' % RECORD['name']


def address_refused(port):
    """Through the gateway: this system's address no longer reaches an ERP (the default server closes it)."""
    try:
        status, _headers, body = release.http_full(port, '/web/login')
    except (OSError, http.client.HTTPException):
        return True
    return not (status == 200 and 'jakh-login-shell' in body)


def stage_retire_export(_args):
    new_system()
    current = state()
    require(not (ROOT / 'retire-export.receipt.json').exists(), 'Already exported; see retire-export.receipt.json')
    try:
        config = backup_tool.load_config(RECORD['name'])
    except backup_tool.Failed as error:
        raise Stop('Backups: %s' % error) from None
    # 1. The address: the reviewed gateway configuration without this system's entry.
    here = gateway_config.host_records(RECORD['name'])
    try:
        reviewed = gateway_config.reviewed(here, SOURCE)
    except ValueError as error:
        raise Stop("This checkout's gateway configuration: %s" % error) from None
    without = gateway_config.render(reviewed, [record for record in here if record['name'] != RECORD['name']])
    live, port = release.gateway_conf_path(), release.gateway_port()
    text = live.read_text()
    previous = ROOT / 'retire-previous-nginx.conf'
    receipt('retire-intent', {'app': current['app'], 'pdf': current['pdf'], 'gateway_entry': text != without})
    if text != without:
        require(text == reviewed, 'The live gateway configuration is not the reviewed one; inspect it first')
        previous.write_text(text)
        os.chmod(previous, 0o600)
        release.write_in_place(live, without.encode())
        if not release.reload_gateway():
            release.write_in_place(live, text.encode())
            require(release.reload_gateway(), 'nginx -t refused the new AND the restored configuration; check the gateway now')
            raise Stop('nginx -t refused the configuration without this system; the previous one is back in place')
    results = {'address_refused': address_refused(port), **others_answer(port)}
    failed = sorted(key for key, value in results.items() if value is not True)
    if failed:
        if previous.exists():
            release.write_in_place(live, previous.read_bytes())
            release.reload_gateway()
        raise Stop('Gateway checks failed (%s); the previous gateway configuration is back and the ERP was not stopped'
                   % ', '.join(failed))
    # 2. The ERP and its PDF service stop for good: nothing is written after the final backup.
    for name in (current['app'], current['pdf']):
        if release.exists(name):
            run('docker', 'update', '--restart', 'no', name)
            if release.running(name):
                run('docker', 'stop', '--time', '45', name)
    require(not release.running(current['app']), '%s did not stop' % current['app'])
    users, companies, attachments = (int(value) for value in db_sql(
        'select (select count(*) from res_users), (select count(*) from res_company), (select count(*) from ir_attachment)').split('|'))
    # 3. The final backup in the system's bucket folder, restored as a test.
    try:
        taken = backup_tool.backup(config)
        tested = backup_tool.verify(config)
    except backup_tool.Failed as error:
        raise Stop('The final backup failed (%s). The ERP stays stopped: run retire-export again, or retire-undo' % error) from None
    require(tested['restored'] == taken['stamp'], 'The restore test used another backup than the final one')
    require((tested['users'], tested['companies'], tested['attachments']) == (users, companies, attachments),
            'The restored final backup differs from the stopped system')
    # 4. No daily backups of a stopped system.
    run('systemctl', 'disable', '--now', *backup_timers())
    release.report(receipt('retire-export', {'final_backup': taken['destination'], 'stamp': taken['stamp'], 'bytes': taken['bytes'],
                                             'dump_entries': taken['dump_entries'], 'restore_test': tested, 'gateway': results,
                                             'erp_stopped': True, 'daily_backups_disabled': True}))


def stage_retire_undo(_args):
    new_system()
    current = state()
    read_receipt('retire-intent')
    for name in (current['pdf'], current['app']):
        run('docker', 'update', '--restart', 'unless-stopped', name)
        run('docker', 'start', name)
    require(login_answers(current['app']), '%s did not answer its login page; see: docker logs %s' % (current['app'], current['app']))
    run('systemctl', 'enable', '--now', *backup_timers())
    previous = ROOT / 'retire-previous-nginx.conf'
    results = {}
    if previous.exists():
        here = gateway_config.host_records(RECORD['name'])
        live = release.gateway_conf_path()
        text = live.read_text()
        require(text == gateway_config.render(previous.read_text(), [record for record in here if record['name'] != RECORD['name']]),
                'The gateway configuration changed since retire-export; inspect it first (the ERP runs again)')
        release.write_in_place(live, previous.read_bytes())
        if not release.reload_gateway():
            release.write_in_place(live, text.encode())
            release.reload_gateway()
            raise Stop('nginx -t refused the saved configuration; the address stays off (the ERP runs again)')
        results = route_checks(release.gateway_port())
        failed = sorted(key for key, value in results.items() if value is not True)
        require(not failed, 'The address is back but its checks failed (%s); inspect the gateway' % ', '.join(failed))
        previous.unlink()
    for name in ('retire-export', 'retire-intent'):
        (ROOT / ('%s.receipt.json' % name)).unlink(missing_ok=True)
    release.report(receipt('retire-undo', {'app': current['app'], 'login': True, 'gateway': results, 'daily_backups_enabled': True}))


def remove_docker_objects(containers, volumes, networks):
    for name in containers:
        run('docker', 'rm', '-f', name, check=False)
    for name in volumes:
        run('docker', 'volume', 'rm', name, check=False)
    for name in networks:
        run('docker', 'network', 'rm', name, check=False)
    left = ([name for name in containers if release.exists(name)] + [name for name in volumes if volume_exists(name)]
            + [name for name in networks if network_exists(name)])
    require(not left, 'Still present: %s; inspect them (files and receipts were kept)' % ', '.join(left))


def keep_only_receipts(label):
    """Move this system's receipts to ~/.jakh-tenants/retired/ and remove its folder (secrets, facts,
    logs, backups); later receipts are written there."""
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    kept = TENANTS_ROOT / 'retired' / ('%s-%s%s' % (RECORD['name'], label, stamp))
    kept.mkdir(mode=0o700, parents=True)
    for path in sorted(ROOT.rglob('*.receipt.json')):
        target = kept / path.relative_to(ROOT)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copy2(path, target)
    shutil.rmtree(ROOT)
    release.RELEASE_ROOT = kept
    return kept


def stage_discard(args):
    """A system whose set-up stopped before it was ever served (no users, no business records):
    remove what plan, create and init made, so that set-up can start again from plan."""
    new_system()
    require(args.confirm == RECORD['name'], 'Irreversible: confirm with --confirm %s' % RECORD['name'])
    require(ROOT.exists(), 'Nothing of %s to discard on this server' % RECORD['name'])
    require(not (ROOT / 'serve.receipt.json').exists() and not (ROOT / 'state.json').exists(),
            '%s was served; retire it instead (retire-export, then retire-remove)' % RECORD['name'])
    for name in (app_name(), pdf_name()):
        require(not release.exists(name), '%s exists, so %s was started; retire it instead' % (name, RECORD['name']))
    containers, volumes = [RECORD['db_container']], [RECORD['pg_volume'], RECORD['data_volume']]
    networks = [RECORD['db_network'], RECORD['pdf_network']]
    remove_docker_objects(containers, volumes, networks)
    if serving_conf().parent.exists():
        shutil.rmtree(serving_conf().parent)
    stages = sorted(path.name[:-len('.receipt.json')] for path in ROOT.glob('*.receipt.json'))
    kept = keep_only_receipts('discarded-')
    release.report(release.receipt('discard', {'tenant': RECORD['name'], 'stages_before': stages, 'containers': containers,
                                               'volumes': volumes, 'networks': networks,
                                               'serving_config': str(serving_conf().parent), 'receipts_kept': str(kept)}))


def stage_retire_remove(args):
    """Irreversible. Only after the customer confirmed in writing that they received the export."""
    new_system()
    done = read_receipt('retire-export')
    require(args.confirm == RECORD['name'], 'Irreversible: confirm with --confirm %s' % RECORD['name'])
    current = state()
    require(not release.running(current['app']), '%s runs again since retire-export; nothing was removed' % current['app'])
    # An off-server copy must exist when the server's copy goes.
    listed = out('gcloud', 'storage', 'ls', '-l', done['final_backup']).splitlines()
    for name, size in done['bytes'].items():
        require(any(line.split()[:1] == [str(size)] and line.endswith('/' + name) for line in listed),
                'The final backup (%s) is not in the bucket as recorded; nothing was removed' % name)
    previous, rehearsal = current.get('previous') or {}, rehearsal_names()
    containers = [name for name in (current['app'], current['pdf'], previous.get('app'), previous.get('pdf'), rehearsal['app'],
                                    rehearsal['pdf'], rehearsal['db'], RECORD['db_container']) if name]
    volumes = [RECORD['pg_volume'], RECORD['data_volume'], rehearsal['pg'], rehearsal['data']]
    networks = [RECORD['db_network'], RECORD['pdf_network'], rehearsal['net'], rehearsal['pdf-net']]
    remove_docker_objects(containers, volumes, networks)
    files = [serving_conf().parent, backup_tool.config_path(RECORD['name']),
             backup_tool.CONFIG.parent / ('alert-%s.key' % RECORD['name']), backup_tool.LOCAL / RECORD['name']]
    for path in files:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    retired = keep_only_receipts('')
    release.report(release.receipt('retire-remove', {'tenant': RECORD['name'], 'containers': containers, 'volumes': volumes,
                                                     'networks': networks, 'files': [str(path) for path in files],
                                                     'final_backup': done['final_backup'], 'receipts_kept': str(retired)}))


STAGES = {'plan': stage_plan, 'create': stage_create, 'init': stage_init, 'facts': stage_facts, 'serve': stage_serve,
          'route': stage_route, 'route-rollback': stage_route_rollback, 'status': stage_status, 'restart-check': stage_restart_check,
          'release-observation': stage_release_observation,
          'release-plan': stage_release_plan, 'release-rehearse': stage_release_rehearse, 'release-cutover': stage_release_cutover,
          'release-rollback': stage_release_rollback, 'retire-export': stage_retire_export, 'retire-undo': stage_retire_undo,
          'retire-remove': stage_retire_remove, 'discard': stage_discard, 'mail': stage_mail, 'usage-key': stage_usage_key,
          'restore': stage_restore, 'restore-undo': stage_restore_undo,
          'website-only': stage_website_only, 'website-only-rollback': stage_website_only_rollback,
          'demo-access-key': stage_demo_access_key}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--tenant', required=True, help='the customer system, deploy/tenants/<name>.json')
    parser.add_argument('--confirm', help='retire-remove, discard, restore, restore-undo: the system name, typed to confirm')
    parser.add_argument('--backup', help='restore: the backup to put back, named as in the bucket; the newest when omitted')
    parser.add_argument('--selected-target', type=Path, help='Quarterly target for release-plan, release-rehearse or release-cutover')
    args = parser.parse_args()
    if args.selected_target is not None and args.stage not in ('release-plan', 'release-rehearse', 'release-cutover'):
        parser.error('--selected-target applies only to planning, rehearsing or cutting over a release')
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
