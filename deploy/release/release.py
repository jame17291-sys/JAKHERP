#!/usr/bin/env python3
"""Staged, receipt-keeping controller for the jakh-maintenance-20261030-r15 release
(the product review's phases A to G: navigation and search, approvals, budget lines and cost
control, change control, the tender journey and reports, stores and cost distribution, P6 /
MS Project / CANDY imports; parent: the live r14 ERP at demo.jakh.net).
The release identity is one block below; deploy/release/README-r4.md lists what
changes for the next releases (new upstream apps, new modules, demo seed).

Run on the VM as root from the reviewed checkout, naming the customer system
(deploy/tenants/<name>.json; jakh.net is "demo"):
    sudo python3 deploy/release/release.py --tenant demo <stage>

Stages (each refuses to run unless its preconditions hold, and stops at the
first problem without guessing or retrying):
  facts     read-only: live identities, run configuration and space
  build     no downtime: verified overlay image (with any reviewed upstream
            addons shipped beside the checkout), launcher facts, website image
  restore-demo-base  only when RESTORE_PARENT_DEMO_BACKUP (r4), after build:
            short ERP stop, safety backup of everything, then the database and
            filestore return to the parent's pre-seed demo backup (verified by
            its receipts); restore-demo-base-undo puts the safety backup back
  backup    short ERP stop: matched database dump + filestore archive, ERP
            restarted unchanged
  gateway   no downtime, before cut-over: the reviewed gateway nginx.conf
            (secure SameSite cookies, HSTS, no database manager, /websocket to
            the evented port with 8069 as backup), nginx -t, reload and checks
            through the gateway; any failure puts the previous file back.
            gateway-rollback puts the previous file back on purpose
  rehearse  copies only: restore the backup into a disposable stack, install
            NEW_MODULES (-i) and upgrade MODULES (-u) with the new image, start
            it and its sandboxed PDF service (deploy/pdf/README.md) through the
            new guard and check login/Arabic/enquiries/PDF/installed modules/
            record counts/evented websocket port (and a rolled-back demo seed);
            a passed rehearsal removes its disposable stack
  cutover   short ERP stop: fresh final backup, install/upgrade on the live
            database, stop the parent's PDF service, start the new one and the
            new ERP through the guard; the old containers are kept stopped
  rollback  only if cut-over fails before new live writes: restore the final
            backup, remove the new PDF service and start the parent's PDF
            service and the old ERP again
  demo      optional, after cut-over: fresh backup, then the reviewed demo seed
            inside the new ERP; prints only its JSON result
  restart-check  read-only, any time: would the running ERP (this release's, else
            the parent's) start again? Its launcher's guard in a throwaway copy
  pdf-apparmor  no downtime, before rehearse on hosts that restrict user
            namespaces through AppArmor (Ubuntu 24.04): install and load the
            reviewed jakh-pdf profile; the host-wide restriction stays on
  mail      after cut-over: asks for the Brevo API key (hidden input), sets the
            ERP's Brevo mail server and jakh.net sender, sends one test email
            to the owner, and starts the website with the key from a copied
            Compose folder (gateway untouched)
  mail-rollback  archive the ERP's Brevo server; website back to the r1 folder

It never prints passwords, configuration bodies or business data. Private
files stay root/UID101-only under RELEASE_ROOT.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.request

# ---------------------------------------------------------------- release identity
# The only block that changes per release (checklist: deploy/release/README-r4.md).
# Keep it in step with promoted_launcher.py's identity block; the tests compare them.
TENANT = 'demo'   # the customer system (deploy/tenants/demo.json) this release identity belongs to
RELEASE = 'jakh-maintenance-20261030-r15'
RELEASE_FOLDER = 'maintenance-20261030-r15'       # receipts: ~/.jakh-releases/<folder>/
RELEASE_DIR = '/opt/jakh-maintenance-r15-release' # this release's receipts inside the image
PARENT_IMAGE = 'sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452'
PARENT_TAG = 'jakh-erp:live-parent-r14'           # local name of PARENT_IMAGE for FROM
PARENT_FOLDER = 'maintenance-20261030-r14'         # the parent's launcher facts are the base
LIVE_APP = 'jakh-maintenance-r14-live'
NEW_APP = 'jakh-maintenance-r15-live'
CANDIDATE_TAG = 'jakh-erp:maintenance-20261030-r15'
REHEARSAL = 'jakh-maint-r15-rehearsal'
# r15: the product review's phases A to G (docs/PRODUCT-REVIEW.md, "Delivered"). jakh_core
# 20.0.2.3.0 (area home, search, guides, approval engine, budget lines by cost type, Excel slices),
# jakh_estimate 20.0.2.2.0 (tender register, CSV and CANDY BOQ intake), jakh_operations 20.0.6.0.0
# (cost control, change control, cost snapshots, stores, landed costs, overhead allocation, P6 and
# MS Project schedules; its migration gives each budgeted WBS line one budget line and fills the
# new cost type of existing cost facts), jakh_workflow 20.0.2.2.0 (project journey; its migration
# replaces that line with the approved estimate's build-up by cost type where it still adds up to
# the WBS budget, as handover now does), jakh_resources
# 20.0.1.4.0 (timesheet labour costing), jakh_branding 20.0.1.12.0 (Odoo's onboarding tours off;
# its migration clears them for existing users), jakh_designer ("Customise this form in Studio"
# and "Build a report from this list" in every cog menu), and menu placement, code search and
# Arabic in jakh_assurance and jakh_portal. New tables are empty until used, except the budget lines.
# No new modules, no upstream apps.
MODULES = ('jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance', 'jakh_workflow', 'jakh_branding', 'jakh_designer',
           'jakh_resources', 'jakh_portal')   # upgraded with -u
NEW_MODULES = ()          # installed with -i in the same run
# Modules already present in the live runtime but not installed in the database (installed with
# -i too, not required by the guard).
INSTALL_FROM_RUNTIME = ()
# Installed versions the guard requires; equal to promoted_launcher.EXPECTED_MODULE_VERSIONS.
MODULE_VERSIONS = {'jakh_core': '20.0.2.24.0', 'jakh_estimate': '20.0.2.5.0', 'jakh_operations': '20.0.6.20.0',
                   'jakh_assurance': '20.0.2.3.0', 'jakh_workflow': '20.0.2.10.0', 'jakh_migration': '20.0.1.1.0',
                   'jakh_branding': '20.0.1.15.0', 'jakh_resources': '20.0.1.18.0', 'jakh_portal': '20.0.2.0.0',
                   'jakh_designer': '20.0.1.2.0', 'jakh_mcp': '20.0.1.0.0'}
# Existing business tables a reviewed install may add rows to. r15: the WBS budget lines its
# migrations create (a new table): one per cost type of the approved estimate for a handed-over
# WBS line, otherwise one for the line's whole budget. Local rehearsal on r13's demo seed taken
# through r14: none to 68 (17 WBS lines by 4 cost types); the 27 other new tables stay empty.
# Plant and reports S01 (branch plant-reports, 31 October 2026; jakh_operations 20.0.6.1.0,
# jakh_resources 20.0.1.5.0) seeds, kept on upgrade: +14 product categories, +87 equipment categories
# and types, and 14 capabilities in its new table. To re-measure at the rehearsal of the release that
# carries it. S02 (reports clean-up; jakh_core 20.0.2.5.0, jakh_operations 20.0.6.2.0, jakh_assurance
# 20.0.2.2.0, jakh_branding 20.0.1.13.0) changes menus, actions and views. Its migration adds the new
# homes of moved reports to designation workspaces an administrator customised with Reports (rows
# in jakh_access_preset_workspace_menu_rel; none where no workspace was customised), moves saved
# filters of the two removed screens and flags current forecasts: no other business table gains rows.
# S03 (report catalogue and datasets; jakh_core 20.0.2.6.0, jakh_operations 20.0.6.3.0, jakh_assurance,
# jakh_estimate, jakh_workflow 20.0.2.3.0, jakh_resources 20.0.1.6.0, jakh_designer 20.0.1.2.0) loads the
# 87 report catalogue entries into its new table (and their group links) and moves saved filters of the
# removed "Cost by cost type" screen; the portfolio summary's new table fills at the first hourly run.
# S04 (equipment register and where-is; jakh_core 20.0.2.7.0, jakh_operations 20.0.6.4.0, jakh_resources
# 20.0.1.7.0) adds columns (plant register ownership, owner; equipment register flags) and a read-only SQL
# report, and clears one catalogue entry's stored Arabic: no business table gains rows.
# S05 (internal rate cards and booking commitments; jakh_core 20.0.2.8.0, jakh_operations 20.0.6.5.0,
# jakh_resources 20.0.1.8.0) adds the rate card table (empty until Finance adds cards) and booking columns.
# Its migration appends one opening commitment fact, and its audit event, for each plant booking still
# allocated at upgrade (critique 24); none where no plant booking is allocated or its rate is zero.
# S06 (monthly internal hire charges; jakh_core 20.0.2.9.0, jakh_operations 20.0.6.6.0, jakh_resources
# 20.0.1.9.0) adds the charge table and a plant-hours report, site diary line and meter reading columns
# and a monthly scheduled run; the upgrade appends no rows (the first charges come from that run).
# S07 (transfers between sites and returnables; jakh_core 20.0.2.10.0, jakh_operations 20.0.6.7.0,
# jakh_resources 20.0.1.10.0) adds the transfer, write-off and write-down tables and location, quant, move,
# company and category columns; its noupdate data add one product category (haulage, already listed), two
# sequences and a monthly scheduled run. Returnable locations are created on first use, not at upgrade.
# S08 (equipment and tool requests; jakh_core 20.0.2.11.0, jakh_operations 20.0.6.8.0, jakh_resources
# 20.0.1.11.0) adds the request tables, an approval step condition column, requisition, purchase order, booking
# and transfer columns, one sequence, and clears one catalogue entry's stored Arabic. No business table gains
# rows at upgrade: a company's recommended request rule is loaded with its first request.
# S09 (hire-ins; jakh_core 20.0.2.12.0, jakh_operations 20.0.6.9.0, jakh_resources 20.0.1.12.0) adds the hire-in
# table, requisition line hire terms (existing lines take "Purchase"), order line, plant register and company
# columns, one sequence and two scheduled runs, and clears one catalogue entry's stored Arabic. No business table
# gains rows at upgrade: hire-ins are made when hire orders are confirmed, their facts by the month-end run.
# S10 (preliminaries; jakh_core 20.0.2.13.0, jakh_estimate 20.0.2.4.0, jakh_operations 20.0.6.10.0, jakh_workflow
# 20.0.2.4.0) adds the estimate preliminaries table and estimate, WBS, contract line and report columns (existing
# estimates take the indirect cost pool; no existing WBS line is a summary line), and lets two material request
# columns be empty. jakh_estimate now declares maintenance, installed since r4. No business table gains rows.
# S11 (contract measurement methods; jakh_core 20.0.2.14.0, jakh_operations 20.0.6.11.0, jakh_workflow 20.0.2.5.0,
# jakh_resources 20.0.1.13.0) adds the contract milestone table and contract, contract line, certificate line and rate
# card columns; existing contract lines take "Remeasured", so certificates propose nothing new for them. No business
# table gains rows at upgrade.
# S12 (mobilisation templates and plans; jakh_core 20.0.2.15.0, jakh_workflow 20.0.2.6.0, which now declares
# jakh_resources) adds the template, plan, task and item tables, request and project columns and one sequence. Its
# noupdate data load the two seeded templates into their new tables (2 templates, 34 tasks, 21 items), and its
# migration marks every existing project as needing no mobilisation plan (a new column, no new rows). A company's
# recommended plan rules are loaded with its first plan.
# S13 (operators, plant reports and the plant role centre; jakh_core 20.0.2.16.0, jakh_operations 20.0.6.12.0,
# jakh_resources 20.0.1.14.0) adds the fuel issue table and booking, request line, transfer line, hire-in,
# equipment and category columns, four SQL report views and one sequence; existing bookings take "No operator".
# Its migration marks the two seeded lifting categories as lifting equipment (changed rows, no new ones) and clears
# the stored Arabic of five catalogue entries. No business table gains rows at upgrade.
# S14 (demobilisation, salvage credit and closeout; jakh_core 20.0.2.17.0, jakh_operations 20.0.6.13.0, jakh_resources
# 20.0.1.15.0, jakh_workflow 20.0.2.7.0) adds the demobilisation line table and material return, company and plan
# columns (existing returns take "At issue cost"). No business table gains rows at upgrade: lines are listed when a
# plan starts demobilisation.
# S15 (exports and month-end history; jakh_core 20.0.2.18.0, jakh_operations 20.0.6.14.0, jakh_resources 20.0.1.16.0)
# adds the snapshot cost-type table, snapshot columns (the stored totals are computed from each snapshot's existing
# lines; existing snapshots get no cost-type, WIP or earned-value values, and drafts get them when next refreshed) and
# one SQL report view, and removes the Monthly cost movement menu (its action stays). No business table gains rows at
# upgrade: month-end packs are attached when someone prepares them.
# S16 (advance recovery thresholds, advance guarantees and the mobilisation and preliminaries reports; jakh_core
# 20.0.2.19.0, jakh_operations 20.0.6.15.0, jakh_workflow 20.0.2.8.0, jakh_ai 20.0.1.2.0) adds contract and guarantee
# columns (existing contracts take no thresholds, so their certificates recover exactly as before; existing advance
# guarantees name no advance until Finance links them), four SQL report views, menus and catalogue entries. No business
# table gains rows at upgrade.
INSTALL_MAY_CHANGE = ('jakh_wbs_budget_line', 'product_category', 'maintenance_equipment_category', 'jakh_equipment_capability',
                      'jakh_access_preset_workspace_menu_rel', 'jakh_report_catalogue', 'jakh_report_catalogue_group_rel',
                      'jakh_project_portfolio_summary', 'jakh_project_control_entry', 'jakh_audit_event',
                      'jakh_mobilisation_template', 'jakh_mobilisation_template_task', 'jakh_mobilisation_template_item')
WEBSITE_FILES = ()   # website files rebuilt into its image; () = website unchanged
WEBSITE_TAG = 'jakh-website:brevo-20261021-r2'
# r15 keeps the live data as it is: no demo restore and no demo reload.
RESTORE_PARENT_DEMO_BACKUP = False
DEMO_SEED = None   # scripts/<module> whose run(env, commit) the demo stage calls
# Odoo HTTP worker processes (promoted_launcher.WORKER_CHOICES); with workers the ERP also
# serves /websocket on its evented port 8072, which the gateway prefers (gateway stage).
WORKERS = 3
# promoted_launcher.ENTRY_TEXT: with workers the ERP starts through the runtime's own start
# script (Odoo re-runs it for the evented process); build checks the image has exactly it.
ENTRY_SCRIPT, ENTRY_SHA256 = '/opt/jakh-runtime/vendor/jakh-erp', 'e9defedfa56628c5d841400b00c3a5bc9d0287f8a960f9bbb8ba4c14167a1df5'
# The gateway's reviewed main configuration: the live one this release replaces and the new one
# (r6's hardening; the gateway stage installs it). Since then tenant.py and crm_release.py manage
# the gateway (deploy/release/gateway_config.py), and a release that does not change it sets
# GATEWAY_CHANGES = False: its cut-over then checks the live file is this checkout's reviewed one.
GATEWAY_PARENT_SHA256 = '3e3d31facf4172290a2f00bd6ba37407831587e28eaacf24f69edf9f054b59cb'
GATEWAY_SHA256 = '66abeb248c9a012678dcd44558aa79d5bce4dda30732dd5a60fededb47508c53'
GATEWAY_CHANGES = False
# The sandboxed PDF service (deploy/pdf/README.md): same image, its own container and an
# internal network shared only with the ERP. Fixed subnets: Docker's pools are exhausted here.
PDF_APP = 'jakh-pdf-r15'
# The parent's PDF service: stopped at cut-over (both would answer as "pdf" with different
# tokens), started again by rollback.
PARENT_PDF_APP = 'jakh-pdf-r14'
PDF_SECCOMP_SHA256 = 'fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76'
# Ubuntu 24.04 restricts unprivileged user namespaces through AppArmor; this one profile
# (deploy/pdf/apparmor-jakh-pdf.txt) allows them to the PDF container only.
PDF_APPARMOR, PDF_APPARMOR_SHA256 = 'jakh-pdf', '0d87c02ef87f861b5912d10449ca31ab08f334d6450e5d65688f92a0aeeb2157'
# ---------------------------------------------------------------- end of release identity

# Release folders live in the operator's home (the account that runs sudo).
RELEASES = Path(os.path.expanduser('~' + os.environ.get('SUDO_USER', ''))) / '.jakh-releases'
RELEASE_ROOT = RELEASES / RELEASE_FOLDER
SOURCE = RELEASE_ROOT / 'source'
# Reviewed upstream addons (vendor_new), shipped beside the checkout by fetch_upstream.py.
UPSTREAM = RELEASE_ROOT / 'upstream'
# The parent's facts are the base; only the reviewed release values change.
PARENT_FACTS = RELEASES / PARENT_FOLDER / 'launcher-facts.private.json'
# ---- the customer system: main() applies its record (deploy/tenants/<name>.json) over these
# defaults, which are the demo record's values (a test keeps them equal).
HOSTNAME = 'jakh.net'
# jakh.net serves the website only since 23 October 2026 (gateway_config.WEBSITE_ONLY): this tool
# then checks the ERP at the demo ERP's own address and the website at jakh.net (main()).
WEBSITE_ONLY = {'jakh.net': 'demo.jakh.net'}
WEBSITE_HOST = 'jakh.net'
DATABASE = 'jakh_prod'
OWNER_LOGIN = 'admin'
LIVE_DB = 'jakh-access-presets-r1-a4-working-db'
DB_NET = 'jakh-access-presets-r1-a4-working-net'
DATA_VOLUME = 'jakh-access-presets-r1-a4-working-data'
PRIVATE_NET = 'deploy_private'
APP_ALIAS = 'app'
GATEWAY = 'jakh-public-gateway-1'
WEBSITE = 'jakh-public-website-1'
OLD_RUNTIME = RELEASES / 'login-option1-20261020-r4-final-runtime'
# Docker's automatic address pools are exhausted on this host; use fixed ranges.
REHEARSAL_SUBNET, REHEARSAL_DB_IP = '10.65.0.0/24', '10.65.0.66'
REHEARSAL_PORT_SUBNET = '10.66.0.0/24'
PDF_NET, PDF_SUBNET = 'jakh-pdf-net', '10.67.0.0/24'
REHEARSAL_PDF_SUBNET = '10.68.0.0/24'
# ---- end of the customer system's defaults
CONTROL = '/run/control'
# Same hardening as the live ERP container (observed by the facts stage).
APP_HARDENING = ['--user', '101:101', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=128m',
                 '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--log-driver', 'json-file']
# The PDF service: exactly the restrictions the CI pdf-service job renders under.
PDF_PORT = 8070
PDF_HARDENING = ['--user', '101:101', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=256m',
                 '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--memory', '1g',
                 '--pids-limit', '256', '--shm-size', '256m', '--log-driver', 'json-file']
PDF_SERVICE = '/opt/jakh-runtime/addons/jakh_operations/pdf_service.py'
# docker-init is PID 1 in the PDF container and reaps what Chromium leaves behind. Without it the
# service was PID 1 and reaped nothing: on 15 November 2026 the live jakh-pdf-r19 held 161 zombies
# after 40 hours, and no new Chromium could start under --pids-limit (every governed PDF failed).
PDF_INIT = ['--init']
APPARMOR_DIR = Path('/etc/apparmor.d')
APPARMOR_PROFILES = Path('/sys/kernel/security/apparmor/profiles')
BUSINESS_PREFIXES = ('ir_', 'orm_', 'mail_', 'bus_', 'base_', 'web_', 'res_users_log', 'auth_', 'iap_', 'digest_',
                     'res_groups', 'res_lang', 'jakh_website_enquiry', 'res_config', 'rule_', 'report_')


class Stop(RuntimeError):
    pass


def tenant_records():
    """deploy/release/tenant_records.py, loaded by path (this file also runs from a test or a copy)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('jakh_tenant_records', Path(__file__).resolve().with_name('tenant_records.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def apply_tenant(record):
    """Point every stage at one customer system's names (a validated tenant record)."""
    global HOSTNAME, DATABASE, OWNER_LOGIN, LIVE_DB, DB_NET, DATA_VOLUME, PRIVATE_NET, APP_ALIAS, GATEWAY, WEBSITE
    global OLD_RUNTIME, REHEARSAL_SUBNET, REHEARSAL_DB_IP, REHEARSAL_PORT_SUBNET, PDF_NET, PDF_SUBNET, REHEARSAL_PDF_SUBNET
    HOSTNAME, DATABASE, OWNER_LOGIN = record['hostname'], record['database'], record['owner_login']
    LIVE_DB, DB_NET, DATA_VOLUME = record['db_container'], record['db_network'], record['data_volume']
    PRIVATE_NET, APP_ALIAS = record['app_network'], record['app_alias']
    GATEWAY, WEBSITE = record['gateway_container'], record['website_container']
    OLD_RUNTIME = RELEASES / record['serving_config_folder']
    PDF_NET, PDF_SUBNET = record['pdf_network'], record['pdf_subnet']
    rehearsal = record['rehearsal']
    REHEARSAL_SUBNET, REHEARSAL_DB_IP = rehearsal['subnet'], rehearsal['db_ip']
    REHEARSAL_PORT_SUBNET, REHEARSAL_PDF_SUBNET = rehearsal['port_subnet'], rehearsal['pdf_subnet']


def select_tenant(name):
    """The named, validated record; every record must also agree with the others on its host."""
    records = tenant_records()
    try:
        records.load_all()
        record = records.load(name)
    except records.RecordError as error:
        raise Stop('Tenant records: %s' % error)
    require(record['name'] == TENANT, 'This release identity belongs to tenant %r, not %r' % (TENANT, name))
    apply_tenant(record)
    return record


def require(condition, message):
    if not condition:
        raise Stop(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(*args, check=True, capture=True, input=None, timeout=1800):
    result = subprocess.run([str(arg) for arg in args], input=input, capture_output=capture, timeout=timeout)
    if check and result.returncode != 0:
        tail = (result.stderr or b'').decode(errors='replace').strip().splitlines()[-5:]
        raise Stop('Command failed (%s): %s | %s' % (result.returncode, ' '.join(map(str, args[:4])), ' / '.join(tail)))
    return result


def out(*args, **kwargs):
    return run(*args, **kwargs).stdout.decode().strip()


def inspect(name):
    return json.loads(out('docker', 'inspect', name))[0]


def exists(name):
    return run('docker', 'inspect', name, check=False).returncode == 0


def running(name):
    return exists(name) and inspect(name)['State']['Running']


def receipt(name, data):
    RELEASE_ROOT.mkdir(mode=0o700, exist_ok=True)
    path = RELEASE_ROOT / ('%s.receipt.json' % name)
    data = {'release': RELEASE, 'stage': name, 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), **data}
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    return data


def read_receipt(name):
    path = RELEASE_ROOT / ('%s.receipt.json' % name)
    require(path.is_file(), 'Stage "%s" has not completed yet' % name)
    return json.loads(path.read_text())


def report(data):
    print(json.dumps(data, indent=1, sort_keys=True))


def db_env():
    env = dict(item.split('=', 1) for item in inspect(LIVE_DB)['Config']['Env'])
    return env['POSTGRES_USER']


def psql(container, database, query, user=None):
    user = user or db_env()
    return out('docker', 'exec', container, 'psql', '-U', user, '-d', database, '-Atc', query)


def conf_value(key):
    for line in (OLD_RUNTIME / 'serving.conf').read_text().splitlines():
        name, _, value = line.partition('=')
        if name.strip() == key:
            return value.strip()
    raise Stop('serving.conf lacks ' + key)


def http_status(port, path, method='GET', headers=None, data=None):
    status, _headers, body = http_full(port, path, method, headers, data)
    return status, body


def http_full(port, path, method='GET', headers=None, data=None):
    """Status, response header pairs and body of one request as the tenant's address, without following redirects."""
    request = urllib.request.Request('http://127.0.0.1:%s%s' % (port, path), method=method, data=data,
                                     headers={'Host': HOSTNAME, **(headers or {})})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=30) as response:
            return response.status, response.getheaders(), response.read().decode(errors='replace')
    except urllib.error.HTTPError as error:
        return error.code, list(error.headers.items()), error.read().decode(errors='replace')


def websocket_request():
    """A browser's websocket opening request for /websocket on the tenant's address; %s is the key."""
    return ('GET /websocket HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
            'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nOrigin: https://{host}\r\n\r\n').format(host=HOSTNAME)


def websocket_status(port, host='127.0.0.1'):
    """HTTP status of a websocket upgrade of /websocket (101 = accepted), or None."""
    import base64
    import socket
    try:
        with socket.create_connection((host, port), timeout=15) as connection:
            connection.sendall((websocket_request() % base64.b64encode(os.urandom(16)).decode()).encode())
            line = connection.recv(1024).split(b'\r\n', 1)[0].decode(errors='replace').split()
    except OSError:
        return None
    return int(line[1]) if len(line) > 1 and line[1].isdigit() else None


def websocket_accepted(check, attempts=30, delay=3):
    """True once check() returns 101. Odoo starts its evented process after the HTTP workers
    (27 s after them on the VM in r6's first rehearsal), so wait for it before deciding."""
    for attempt in range(attempts):
        if check() == 101:
            return True
        if attempt + 1 < attempts:
            time.sleep(delay)
    return False


def evented_port_status(container):
    """Inside the ERP container: the websocket upgrade status on the evented port 8072."""
    script = ('import base64, os, socket\n'
              'c = socket.create_connection(("127.0.0.1", 8072), timeout=15)\n'
              'c.sendall((%r %% base64.b64encode(os.urandom(16)).decode()).encode())\n'
              'print("STATUS", c.recv(1024).split(b"\\r\\n", 1)[0].decode().split()[1])\n' % websocket_request())
    result = run('docker', 'exec', '-i', '--user', '101:101', container, 'python', '-B', '-', input=script.encode(),
                 check=False, timeout=60)
    match = re.search(r'STATUS (\d{3})', (result.stdout or b'').decode(errors='replace'))
    return int(match.group(1)) if match else None


def wait_http(port, attempts=60):
    for _ in range(attempts):
        try:
            status, _ = http_status(port, '/web/login')
            if status == 200:
                return True
        except OSError:
            pass
        time.sleep(3)
    return False


def gateway_port():
    ports = inspect(GATEWAY)['NetworkSettings']['Ports'].get('8080/tcp') or []
    require(ports, 'Gateway has no published port')
    return int(ports[0]['HostPort'])


def table_counts(container, database, user=None):
    tables = psql(container, database, "select tablename from pg_tables where schemaname='public' order by 1", user).split()
    query = ' union all '.join("select '%s', count(*) from \"%s\"" % (table, table) for table in tables)
    rows = psql(container, database, query, user)
    return {line.split('|')[0]: int(line.split('|')[1]) for line in rows.splitlines()}


def business(counts):
    return {table: value for table, value in counts.items() if not table.startswith(BUSINESS_PREFIXES)}


def module_versions(container, database, user=None):
    rows = psql(container, database, "select name, latest_version, state from ir_module_module where name like 'jakh_%' order by 1", user)
    return {name: (version, state) for name, version, state in (line.split('|') for line in rows.splitlines())}


MODULE_NAME = re.compile(r'[a-z][a-z0-9_]*')


def module_states(container, database, names, user=None):
    require(names and all(MODULE_NAME.fullmatch(name) for name in names), 'Unexpected module names')
    rows = psql(container, database, "select name, state from ir_module_module where name in (%s) order by 1"
                % ', '.join("'%s'" % name for name in names), user)
    return dict(line.split('|') for line in rows.splitlines())


def module_args():
    """One native run: -i for the modules this release adds (no upstream demo
    records), -u for the upgraded ones."""
    install = (*NEW_MODULES, *INSTALL_FROM_RUNTIME)
    args = ['-i', ','.join(install), '--without-demo=True'] if install else []
    return args + (['-u', ','.join(MODULES)] if MODULES else [])


def check_plan(expected):
    """The reviewed delta, the -i/-u lists and the guarded versions agree."""
    vendor = set(expected.get('vendor_new', []))
    jakh_new = {name.split('/')[1] for name in expected['new'] if name.count('/') == 2 and name.endswith('/__manifest__.py')}
    names = set(MODULES) | set(NEW_MODULES) | set(INSTALL_FROM_RUNTIME)
    require(all(MODULE_NAME.fullmatch(name) for name in names), 'Unexpected module names')
    require(not set(INSTALL_FROM_RUNTIME) & (set(MODULES) | set(NEW_MODULES) | vendor),
            'INSTALL_FROM_RUNTIME lists modules that are already in the live runtime only')
    require(not set(MODULES) & set(NEW_MODULES), 'A module cannot be both installed and upgraded')
    require(set(NEW_MODULES) <= vendor | jakh_new,
            'NEW_MODULES must come with this release (vendor_new or a new JAKH addon): %s'
            % ', '.join(sorted(set(NEW_MODULES) - vendor - jakh_new)))
    require(jakh_new <= set(NEW_MODULES), 'New JAKH addons must be installed: %s' % ', '.join(sorted(jakh_new - set(NEW_MODULES))))
    require({name for name in names if name.startswith('jakh_')} <= set(MODULE_VERSIONS),
            'Every installed or upgraded JAKH addon needs its guarded version in MODULE_VERSIONS')


def module_paths(expected):
    """Runtime folders of the installed/upgraded modules, for the compile check."""
    vendor = set(expected.get('vendor_new', []))
    return ['/opt/jakh-runtime/' + ('vendor/jakh_erp/addons/' if name in vendor else 'addons/') + name
            for name in (*MODULES, *NEW_MODULES)] + ['/opt/jakh-runtime/vendor/jakh_erp/addons/' + name for name in INSTALL_FROM_RUNTIME]


def upstream_args(expected):
    """Docker mount and builder argument for the shipped upstream addons (vendor_new only)."""
    if not expected.get('vendor_new'):
        return [], []
    lock = json.loads((SOURCE / 'vendor.lock.json').read_text())['odoo']
    shipped = UPSTREAM / 'upstream-receipt.json'
    require(shipped.is_file() and (UPSTREAM / lock['archiveRoot'] / 'odoo/addons').is_dir(),
            'Upstream addons missing at %s; ship them with deploy/release/fetch_upstream.py' % UPSTREAM)
    receipt = json.loads(shipped.read_text())
    require(receipt.get('archive', {}).get('sha256') == lock['sha256'] and receipt.get('vendor_tree') == expected.get('vendor_tree'),
            'Shipped upstream addons are not the reviewed ones (archive or vendor_tree differs)')
    return ['-v', '%s:/upstream:ro' % UPSTREAM], ['--upstream', '/upstream/' + lock['archiveRoot']]


# ---------------------------------------------------------------- stages

def stage_facts(_args):
    app, db = inspect(LIVE_APP), inspect(LIVE_DB)
    website, gateway = (inspect(WEBSITE) if WEBSITE else {}), inspect(GATEWAY)

    def summary(container):
        host, config = container.get('HostConfig') or {}, container.get('Config') or {}
        labels = config.get('Labels') or {}
        return {
            'running': (container.get('State') or {}).get('Running'), 'image': container.get('Image'),
            'user': config.get('User'), 'restart': (host.get('RestartPolicy') or {}).get('Name'),
            'networks': {name: [value.get('IPAddress'), value.get('Aliases')]
                         for name, value in ((container.get('NetworkSettings') or {}).get('Networks') or {}).items()},
            'mounts': [[m.get('Type'), m.get('Name') or m.get('Source'), m.get('Destination'), m.get('RW')]
                       for m in container.get('Mounts') or []],
            'ports': host.get('PortBindings'), 'read_only': host.get('ReadonlyRootfs'), 'tmpfs': host.get('Tmpfs'),
            'cap_drop': host.get('CapDrop'), 'security_opt': host.get('SecurityOpt'), 'init': host.get('Init'),
            'extra_hosts': host.get('ExtraHosts'), 'log': (host.get('LogConfig') or {}).get('Type'),
            'env_names': sorted(item.split('=')[0] for item in config.get('Env') or []),
            'compose_dir': labels.get('com.docker.compose.project.working_dir'),
            'compose_files': labels.get('com.docker.compose.project.config_files'),
            'compose_service': labels.get('com.docker.compose.service'),
        }

    usage = shutil.disk_usage('/')
    meminfo = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line)
    conf = gateway_conf_path()
    data = {'app': summary(app), 'db': summary(db), 'website': summary(website), 'gateway': summary(gateway),
            'host': {'cpus': os.cpu_count(), 'memory_gb': round(int(meminfo['MemTotal'].split()[0]) / 1e6, 2),
                     'available_gb': round(int(meminfo['MemAvailable'].split()[0]) / 1e6, 2)},
            'gateway_conf': {'path': str(conf), 'sha256': file_sha(conf),
                             'is_reviewed_parent': file_sha(conf) == GATEWAY_PARENT_SHA256,
                             'is_this_release': file_sha(conf) == GATEWAY_SHA256,
                             'is_this_checkout': (SOURCE / 'gateway/nginx.conf').is_file()
                                                 and file_sha(conf) == file_sha(SOURCE / 'gateway/nginx.conf')},
            'parent_pdf_running': bool(PARENT_PDF_APP) and running(PARENT_PDF_APP),
            'user_namespaces': user_namespaces(), 'pdf_apparmor_ready': pdf_apparmor_ready(), 'docker_subnets': docker_subnets(),
            'app_cmd_tail': (app.get('Config') or {}).get('Cmd', [])[-6:], 'postgres_user_set': bool(db_env()),
            'serving_conf_keys': sorted(line.split('=')[0].strip() for line in
                                        (OLD_RUNTIME / 'serving.conf').read_text().splitlines() if '=' in line),
            'free_gb': round(usage.free / 1e9, 2),
            'source_head': out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'rev-parse', '--short', 'HEAD')}
    path = RELEASE_ROOT / 'facts.json'
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    for name in ('app', 'db', 'website', 'gateway'):
        print(name.upper(), json.dumps(data[name], separators=(',', ':')))
    print('OTHER', json.dumps({k: v for k, v in data.items() if k not in ('app', 'db', 'website', 'gateway')}, separators=(',', ':')))


def user_namespaces():
    """Chromium's sandbox in the PDF container needs unprivileged user namespaces on the host."""
    values = {}
    for path in ('/proc/sys/kernel/unprivileged_userns_clone', '/proc/sys/user/max_user_namespaces',
                 '/proc/sys/kernel/apparmor_restrict_unprivileged_userns'):
        try:
            values[Path(path).name] = Path(path).read_text().strip()
        except OSError:
            values[Path(path).name] = None
    return values


def user_namespaces_allowed(values, apparmor_profile=False):
    """Unprivileged namespaces are on, and AppArmor either does not restrict them
    or the reviewed jakh-pdf profile (which permits them) is loaded."""
    return (values.get('unprivileged_userns_clone') in (None, '1') and (values.get('max_user_namespaces') or '0') != '0'
            and (values.get('apparmor_restrict_unprivileged_userns') in (None, '0') or apparmor_profile))


def apparmor_restricted(values):
    return values.get('apparmor_restrict_unprivileged_userns') not in (None, '0')


def apparmor_profile_loaded(name=PDF_APPARMOR):
    """True when the kernel has the profile in enforce mode."""
    try:
        lines = APPARMOR_PROFILES.read_text().splitlines()
    except OSError:
        return False
    return '%s (enforce)' % name in lines


def pdf_apparmor_source():
    path = SOURCE / 'deploy/pdf/apparmor-jakh-pdf.txt'
    require(path.is_file() and file_sha(path) == PDF_APPARMOR_SHA256, 'The reviewed AppArmor profile is missing or changed')
    return path


def pdf_apparmor_ready():
    """The installed profile is the reviewed one and the kernel enforces it."""
    installed = APPARMOR_DIR / PDF_APPARMOR
    return installed.is_file() and file_sha(installed) == PDF_APPARMOR_SHA256 and apparmor_profile_loaded()


def pdf_security(values):
    """Extra docker run options for the PDF container on this host."""
    if not apparmor_restricted(values):
        require(user_namespaces_allowed(values), 'The host does not allow unprivileged user namespaces (see the facts stage)')
        return []
    require(user_namespaces_allowed(values, apparmor_profile=pdf_apparmor_ready()),
            'AppArmor restricts user namespaces here; run the pdf-apparmor stage first (see the facts stage)')
    return ['--security-opt', 'apparmor=' + PDF_APPARMOR]


def docker_subnets():
    """Subnet -> network name for every Docker network on the host."""
    subnets = {}
    for name in out('docker', 'network', 'ls', '--format', '{{.Name}}').split():
        for config in ((inspect_network(name).get('IPAM') or {}).get('Config') or []):
            if config.get('Subnet'):
                subnets[config['Subnet']] = name
    return subnets


def inspect_network(name):
    return json.loads(out('docker', 'network', 'inspect', name))[0]


SECRET_WORDS = re.compile(r'(?i)(pass|secret|token|key|smtp_user|recipient|smtp_from)')


def stage_webfacts(_args):
    """Read-only: the website/gateway Compose definition with secret values masked."""
    labels = (inspect(WEBSITE).get('Config') or {}).get('Labels') or {}
    print('PROJECT', labels.get('com.docker.compose.project'))
    for name in (labels.get('com.docker.compose.project.config_files') or '').split(','):
        path = Path(name)
        print('== %s (%s)' % (path, 'exists' if path.is_file() else 'missing'))
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            key, separator, value = line.partition(':') if ':' in line else line.partition('=')
            if separator and value.strip() and SECRET_WORDS.search(key) and not value.strip().startswith(('${', '[', '-')):
                line = key + separator + ' <masked>'
            print(line)
        for env_file in sorted(path.parent.glob('*.env')) + sorted(path.parent.glob('.env*')):
            print('env file present:', env_file.name, 'variables:', ' '.join(sorted(
                row.split('=')[0] for row in env_file.read_text().splitlines() if '=' in row and not row.startswith('#'))))


def local_base(image_id, tag):
    """Name an exact local image so a Dockerfile can build FROM it without any registry."""
    run('docker', 'tag', image_id, tag)
    require(inspect(tag)['Id'] == image_id, 'Local base tag does not point to the observed image')
    return tag


def stage_build(_args):
    require(running(LIVE_APP) and inspect(LIVE_APP)['Image'] == PARENT_IMAGE, 'Live ERP is not the observed parent image')
    require((SOURCE / '.git').exists(), 'Reviewed checkout missing at ' + str(SOURCE))
    expected = json.loads((SOURCE / 'deploy/release/expected-delta.json').read_text())
    head = out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'rev-parse', 'HEAD')
    require(not out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'status', '--porcelain'), 'Checkout has local changes')
    require(run('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'merge-base', '--is-ancestor', expected['source_commit'], head, check=False).returncode == 0,
            'Checkout does not contain the reviewed source commit')
    require(not out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'diff', '--name-only', expected['source_commit'], head, '--', 'addons'),
            'Addons changed after the reviewed source commit')
    check_plan(expected)
    upstream_mount, upstream_arg = upstream_args(expected)
    build = RELEASE_ROOT / 'build'
    if build.exists() and not (RELEASE_ROOT / 'build.receipt.json').exists():
        shutil.rmtree(build)  # an earlier attempt of this stage that did not finish
    require(not build.exists(), 'Build output already exists; inspect it rather than rebuilding over it')
    build.mkdir(mode=0o700, parents=True)
    result = run('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/repo:ro' % SOURCE, '-v', '%s:/out' % build, *upstream_mount,
                 '--entrypoint', '/usr/local/bin/python', PARENT_IMAGE, '-B', '/repo/deploy/release/build_overlay.py', '--repo', '/repo',
                 '--expected', '/repo/deploy/release/expected-delta.json', '--output', '/out/erp',
                 '--release', RELEASE, '--parent-image', PARENT_IMAGE, *upstream_arg, check=False)
    text = (result.stdout or b'').decode(errors='replace').strip()
    if result.returncode != 0:
        (RELEASE_ROOT / 'build-delta-report.json').write_text(text + '\n')
        try:
            details = json.loads(text)['report']
            print(json.dumps({kind: {side: names for side, names in values.items() if names}
                              for kind, values in details.items()}, indent=1))
        except (ValueError, KeyError):
            print(text[-3000:] or (result.stderr or b'').decode(errors='replace')[-3000:])
        raise Stop('The live runtime differs from the expected change list; nothing was built')
    overlay = json.loads(text.splitlines()[-1])
    (build / 'erp/Dockerfile').write_text(
        'FROM %s\nCOPY --chown=101:101 overlay/ /opt/jakh-runtime/\n'
        'COPY source-review-manifest.json parent-runtime-manifest.json %s/\n'
        % (local_base(PARENT_IMAGE, PARENT_TAG), RELEASE_DIR))
    run('docker', 'build', '--network', 'none', '--iidfile', build / 'candidate-image.id', '-t', CANDIDATE_TAG, build / 'erp')
    image = (build / 'candidate-image.id').read_text().strip()
    verified = out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/repo:ro' % SOURCE, '--entrypoint', '/usr/local/bin/python', image, '-B', '-c',
                   "import sys,hashlib;sys.path.insert(0,'/repo/scripts');import build_framework_fork as f;"
                   "from pathlib import Path;d,raw=f.verify_runtime(Path('/opt/jakh-runtime'));print(hashlib.sha256(raw).hexdigest())")
    require(verified.splitlines()[-1] == overlay['runtime_manifest_sha256'], 'New runtime manifest does not verify')
    run('docker', 'run', '--rm', '--network', 'none', '--entrypoint', '/usr/local/bin/python', image, '-m', 'compileall', '-q',
        *module_paths(expected))
    if WORKERS:
        entry = out('docker', 'run', '--rm', '--network', 'none', '--entrypoint', '/usr/local/bin/python', image, '-B', '-c',
                    "import hashlib;print(hashlib.sha256(open(%r,'rb').read()).hexdigest())" % ENTRY_SCRIPT)
        require(entry.splitlines()[-1] == ENTRY_SHA256, 'The image lacks the reviewed start script that multi-process serving needs')
    # Launcher and facts: the old facts with only the reviewed release values
    # changed. Every installed module becomes one the guard requires.
    launcher = RELEASE_ROOT / 'promoted_launcher.py'
    shutil.copyfile(SOURCE / 'deploy/release/promoted_launcher.py', launcher)
    os.chmod(launcher, 0o444)
    facts = json.loads(PARENT_FACTS.read_text())
    facts.update(release=RELEASE, candidate_image_id=image, source_manifest_sha256=overlay['manifest_sha256'],
                 runtime_manifest_sha256=overlay['runtime_manifest_sha256'], launcher_sha256=file_sha(launcher),
                 module_versions=dict(MODULE_VERSIONS), required_modules=sorted(set(facts['required_modules']) | set(NEW_MODULES)),
                 owner_login=OWNER_LOGIN)
    write_private_facts(RELEASE_ROOT / 'launcher-facts.private.json', facts)
    # Website: the running image plus the changed server files, if any.
    website_image = None
    if WEBSITE_FILES:
        website_dir = build / 'website'
        lines = ['FROM %s' % local_base(inspect(WEBSITE)['Image'], 'jakh-website:live-parent')]
        for name in WEBSITE_FILES:
            (website_dir / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / 'website' / name, website_dir / name)
            lines.append('COPY --chown=node:node %s /app/%s' % (name, name))
        (website_dir / 'Dockerfile').write_text('\n'.join(lines) + '\n')
        run('docker', 'build', '--network', 'none', '--iidfile', build / 'website-image.id', '-t', WEBSITE_TAG, website_dir)
        website_image = (build / 'website-image.id').read_text().strip()
        for name in WEBSITE_FILES:
            if name.endswith(('.js', '.mjs')):
                run('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'node', website_image, '--check', '/app/' + name)
    report(receipt('build', {'source_head': head, 'candidate_image_id': image, 'overlay': overlay,
                             'facts_sha256': file_sha(RELEASE_ROOT / 'launcher-facts.private.json'),
                             'launcher_sha256': file_sha(launcher), 'website_image_id': website_image}))


def write_private_facts(path, facts, uid=101):
    data = (json.dumps(facts, indent=1, sort_keys=True) + '\n').encode()
    if path.exists():
        os.chmod(path, 0o600)
    path.write_bytes(data)
    os.chown(path, uid, uid)
    os.chmod(path, 0o400)


def backup_into(directory, image=None):
    """ERP must already be stopped. Writes a dump and a filestore archive. The tools come from
    the parent image, or from the given one (a customer system: the image it runs)."""
    image = image or PARENT_IMAGE
    directory.mkdir(mode=0o700, parents=True)
    user = db_env()
    with open(directory / 'jakh_prod.dump', 'wb') as stream:
        result = subprocess.run(['docker', 'exec', LIVE_DB, 'pg_dump', '-U', user, '-Fc', DATABASE], stdout=stream,
                                stderr=subprocess.PIPE, timeout=1800)
    require(result.returncode == 0, 'pg_dump failed')
    run('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data:ro' % DATA_VOLUME, '-v', '%s:/backup' % directory,
        '--entrypoint', 'tar', image, '-C', '/data', '-cf', '/backup/data.tar', '.')
    listed = out('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/backup:ro' % directory,
                 '--entrypoint', 'pg_restore', image, '--list', '/backup/jakh_prod.dump', check=False)
    return {'dump_sha256': file_sha(directory / 'jakh_prod.dump'), 'dump_bytes': (directory / 'jakh_prod.dump').stat().st_size,
            'data_sha256': file_sha(directory / 'data.tar'), 'data_bytes': (directory / 'data.tar').stat().st_size,
            'dump_entries': len([line for line in listed.splitlines() if line and not line.startswith(';')]),
            'counts': table_counts(LIVE_DB, DATABASE), 'modules': module_versions(LIVE_DB, DATABASE)}


def restart_check(name, network=DB_NET):
    """Would this ERP container start again? Its own launcher runs in 'check' mode (guard
    only: read-only database identity and owner checks, no serving) in a throwaway copy of
    the container: same image, binds, data volume (read-only), hosts pin and hardening."""
    container = inspect(name)
    config, host = container.get('Config') or {}, container.get('HostConfig') or {}
    args = list(config.get('Cmd') or [])
    if 'serve' not in args or not config.get('Entrypoint'):
        return False, 'not a launcher-started ERP container'
    args[args.index('serve')] = 'check'
    mounts = []
    for mount in container.get('Mounts') or []:
        source = mount.get('Source') if mount.get('Type') == 'bind' else mount.get('Name')
        mounts += ['-v', '%s:%s:ro' % (source, mount['Destination'])]
    hosts = [part for entry in host.get('ExtraHosts') or [] for part in ('--add-host', entry)]
    result = run('docker', 'run', '--rm', '--network', network, *APP_HARDENING, *hosts, *mounts,
                 '--entrypoint', config['Entrypoint'][0], container['Image'], *args, check=False, timeout=300)
    text = ((result.stdout or b'') + (result.stderr or b'')).decode(errors='replace')
    if result.returncode == 0 and 'JAKH_PROMOTION_START_GUARD' in text:
        return True, ''
    refused = re.search(r'PROMOTION_START_REFUSED (.+)', text)
    return False, refused.group(1).strip() if refused else 'launcher check failed (exit %s)' % result.returncode


def require_restartable(name):
    """Never stop a live ERP that would refuse to start again (23 October 2026: the owner's
    demo-company membership made r5's guard refuse, after the backup stage had stopped it)."""
    ok, reason = restart_check(name)
    require(ok, '%s would refuse to start again (%s); it was NOT stopped' % (name, reason))


def stop_app(name):
    run('docker', 'stop', '--time', '45', name)
    require(not running(name), name + ' did not stop')


def start_and_check(name, port):
    run('docker', 'start', name)
    require(running(name), name + ' did not start')
    require(wait_http(port), name + ' did not answer /web/login through the gateway')


def stage_backup(_args):
    read_receipt('build')
    if RESTORE_PARENT_DEMO_BACKUP:
        read_receipt('restore-demo-base')
    require(running(LIVE_APP) and inspect(LIVE_APP)['Image'] == PARENT_IMAGE, 'Live ERP is not the observed parent image')
    target = RELEASE_ROOT / 'backup'
    require(not target.exists(), 'A backup already exists; inspect it before taking another')
    port = gateway_port()
    require_restartable(LIVE_APP)
    stop_app(LIVE_APP)
    stopped = time.time()
    try:
        details = backup_into(target)
    finally:
        start_and_check(LIVE_APP, port)
    details['erp_paused_seconds'] = round(time.time() - stopped)
    report({key: value for key, value in receipt('backup', details).items() if key != 'counts'})


def make_db(name, network, ip, volume, user):
    """Disposable PostgreSQL with the live image/settings but its OWN bootstrap secret."""
    import secrets
    db = inspect(LIVE_DB)
    env = dict(item.split('=', 1) for item in db['Config']['Env'])
    secret_dir = RELEASE_ROOT / 'rehearsal-secret'
    if secret_dir.exists():
        shutil.rmtree(secret_dir)
    secret_dir.mkdir(mode=0o700)
    secret = secret_dir / 'bootstrap'
    secret.write_text(secrets.token_urlsafe(32))
    uid = out('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'id', db['Image'], '-u', 'postgres')
    gid = out('docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'id', db['Image'], '-g', 'postgres')
    os.chown(secret_dir, int(uid), int(gid))
    os.chown(secret, int(uid), int(gid))
    os.chmod(secret, 0o400)
    args = ['docker', 'run', '-d', '--name', name, '--network', network, '--ip', ip, '--network-alias', 'db',
            '--security-opt', 'no-new-privileges', '-v', '%s:/var/lib/postgresql/data' % volume,
            '-v', '%s:/run/secrets/rehearsal-bootstrap:ro' % secret,
            '-e', 'POSTGRES_PASSWORD_FILE=/run/secrets/rehearsal-bootstrap', '-e', 'POSTGRES_USER=' + user]
    for key in ('POSTGRES_INITDB_ARGS', 'POSTGRES_DB', 'PGDATA'):
        if key in env:
            args += ['-e', '%s=%s' % (key, env[key])]
    run(*args, db['Image'], 'postgres', '-p', '5432')
    for _ in range(90):
        # TCP readiness: the image's first-boot init server listens on the socket only.
        if run('docker', 'exec', name, 'pg_isready', '-h', '127.0.0.1', '-U', user, check=False).returncode == 0:
            return
        if not running(name):
            break
        time.sleep(2)
    logs = run('docker', 'logs', '--tail', '15', name, check=False)
    print(((logs.stdout or b'') + (logs.stderr or b'')).decode(errors='replace'))
    raise Stop(name + ' did not become ready (log tail above)')


def clean_rehearsal():
    """Remove only this release's disposable rehearsal objects (all named REHEARSAL-*)."""
    for name in (REHEARSAL + '-app', REHEARSAL + '-db', REHEARSAL + '-pdf'):
        run('docker', 'rm', '-f', name, check=False)
    for name in (REHEARSAL + '-net', REHEARSAL + '-port', REHEARSAL + '-pdf-net'):
        run('docker', 'network', 'rm', name, check=False)
    for name in (REHEARSAL + '-pg', REHEARSAL + '-data'):
        run('docker', 'volume', 'rm', name, check=False)


def rehearsal_left():
    """This release's disposable rehearsal objects that still exist (docker inspect finds every kind)."""
    return [REHEARSAL + suffix for suffix in ('-app', '-db', '-pdf', '-net', '-port', '-pdf-net', '-pg', '-data')
            if exists(REHEARSAL + suffix)]


EARLIER_REHEARSAL_NETWORK = re.compile(r'jakh-maint-r\d+-rehearsal-(?:net|port|pdf-net)')


def free_rehearsal_subnets():
    """Every release rehearses on the same fixed subnets. An earlier release's leftover
    rehearsal network there is removed, but only when nothing is attached to it."""
    taken = docker_subnets()
    for subnet in (REHEARSAL_SUBNET, REHEARSAL_PORT_SUBNET, REHEARSAL_PDF_SUBNET):
        name = taken.get(subnet)
        if not name:
            continue
        require(EARLIER_REHEARSAL_NETWORK.fullmatch(name),
                'Subnet %s is used by %s, which is not an earlier rehearsal network; inspect it first' % (subnet, name))
        require(not inspect_network(name).get('Containers'), '%s still has containers attached; inspect it first' % name)
        run('docker', 'network', 'rm', name)


def restore_into(db_name, data_volume, source_dir, user, clear_files=False, image=None):
    role = conf_value('db_user')
    password = conf_value('db_password')
    require(re.fullmatch(r'[a-z][a-z0-9_]{0,62}', role), 'Unexpected role name')
    exists_role = psql(db_name, 'postgres', "select count(*) from pg_roles where rolname='%s'" % role, user)
    if exists_role == '0':
        run('docker', 'exec', '-i', db_name, 'psql', '-U', user, '-d', 'postgres', '-v', 'ON_ERROR_STOP=1', '-v', 'pw=' + password,
            input=("CREATE ROLE %s LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD :'pw';\n" % role).encode())
    run('docker', 'exec', db_name, 'createdb', '-U', user, '-O', role, DATABASE)
    run('docker', 'cp', source_dir / 'jakh_prod.dump', '%s:/tmp/jakh_prod.dump' % db_name)
    run('docker', 'exec', db_name, 'pg_restore', '-U', user, '--no-owner', '--role', role, '-d', DATABASE, '--exit-on-error', '/tmp/jakh_prod.dump')
    run('docker', 'exec', db_name, 'rm', '-f', '/tmp/jakh_prod.dump')
    run('docker', 'run', '--rm', '--network', 'none', '-v', '%s:/data' % data_volume, '-v', '%s:/backup:ro' % source_dir,
        '--entrypoint', 'sh', image or PARENT_IMAGE, '-c', ('find /data -mindepth 1 -delete && ' if clear_files else '') +
        'tar -C /data -xf /backup/data.tar && chown -R 101:101 /data')


def upgrade(image, network, data_volume, log_path, db_ip):
    result = run('docker', 'run', '--rm', '--network', network, *APP_HARDENING, '--add-host', 'db:' + db_ip,
                 '-v', '%s:%s/clone.conf:ro' % (OLD_RUNTIME / 'serving.conf', CONTROL), '-v', '%s:/var/lib/jakh-odoo' % data_volume,
                 '--entrypoint', '/usr/local/bin/python', image, '-B', '-m', 'jakh_erp', '-c', CONTROL + '/clone.conf', '-d', DATABASE,
                 *module_args(), '--stop-after-init', '--no-http', '--max-cron-threads', '0', check=False, timeout=3600)
    log = (result.stdout or b'') + (result.stderr or b'')
    log_path.write_bytes(log)
    os.chmod(log_path, 0o600)
    errors = [line for line in log.decode(errors='replace').splitlines() if ' ERROR ' in line or ' CRITICAL ' in line]
    require(result.returncode == 0 and not errors, 'Module upgrade failed; see %s (%d error lines)' % (log_path, len(errors)))


def run_app(name, image, network, data_volume, facts_path, launcher, port=None, extra_networks=(), aliases=(), cron=1, pdf=False,
            workers=0):
    facts_sha = file_sha(facts_path)
    db_ip = json.loads(facts_path.read_text())['db_ip']
    args = ['docker', 'create', '--name', name, *APP_HARDENING, '--add-host', 'db:' + db_ip,
            '--restart', 'unless-stopped', '--network', network,
            '-v', '%s:%s/clone.conf:ro' % (OLD_RUNTIME / 'serving.conf', CONTROL),
            '-v', '%s:%s/facts.json:ro' % (facts_path, CONTROL), '-v', '%s:%s/promoted_launcher.py:ro' % (launcher, CONTROL),
            '-v', '%s:/var/lib/jakh-odoo' % data_volume]
    if port:
        args += ['-p', '127.0.0.1:%s:8069' % port]
    if pdf:
        # Governed reports print through the sandboxed PDF service on the shared internal network.
        args += ['-e', 'JAKH_PDF_SERVICE_URL=http://pdf:%d/render' % PDF_PORT, '-e', 'JAKH_PDF_SERVICE_TOKEN_FILE=%s/pdf-token' % CONTROL,
                 '-v', '%s:%s/pdf-token:ro' % (pdf_token(), CONTROL)]
    run(*args, '--entrypoint', '/usr/local/bin/python', image, '-B', CONTROL + '/promoted_launcher.py', 'serve', '--facts', CONTROL + '/facts.json',
        '--facts-sha256', facts_sha, '--config', CONTROL + '/clone.conf', '--cron-threads', str(cron),
        '--workers', str(workers))
    for extra, alias in zip(extra_networks, aliases):
        run('docker', 'network', 'connect', *(['--alias', alias] if alias else []), extra, name)
    run('docker', 'start', name)


def checks(port, db_name, user, base_counts):
    results = {}
    status, body = http_status(port, '/web/login')
    results['login'] = status == 200 and 'jakh-login-shell' in body and 'jakh-login-languages' in body and '/web/signup' not in body
    status, body = http_status(port, '/web/login', headers={'Accept-Language': 'ar'})
    results['arabic_login_rtl'] = status == 200 and 'dir="rtl"' in body
    status, _ = http_status(port, '/enquiries')
    results['enquiries_requires_login'] = status in (302, 303)
    status, _ = http_status(port, '/jakh-intake/enquiry', method='POST', data=b'{}', headers={'Content-Type': 'application/json'})
    results['intake_rejects_without_key'] = status == 401
    versions = module_versions(db_name, DATABASE, user)
    results['module_versions'] = all(versions.get(m, ('', ''))[1] == 'installed' for m in MODULES)
    install = (*NEW_MODULES, *INSTALL_FROM_RUNTIME)
    if install:
        states = module_states(db_name, DATABASE, install, user)
        results['new_modules_installed'] = all(states.get(m) == 'installed' for m in install)
    results['signup_invitation_only'] = psql(db_name, DATABASE, "select coalesce((select value from ir_config_parameter where key='auth_signup.invitation_scope'),'b2b')", user) == 'b2b'
    results['enquiry_table'] = psql(db_name, DATABASE, "select to_regclass('public.jakh_website_enquiry') is not null", user) == 't'
    results['brevo_mail_option'] = psql(db_name, DATABASE, "select count(*) from ir_model_fields_selection s join ir_model_fields f on f.id = s.field_id "
                                         "where f.model = 'ir.mail_server' and f.name = 'smtp_authentication' and s.value = 'brevo_api'", user) == '1'
    results['enquiry_form_view'] = psql(db_name, DATABASE, "select count(*) from ir_model_data where module = 'jakh_branding' "
                                        "and name in ('view_website_enquiry_form', 'view_website_enquiry_list')", user) == '2'
    after = business(table_counts(db_name, DATABASE, user))
    before = business(base_counts)
    results['business_counts_changed'] = {t: [before.get(t), after.get(t)] for t in sorted(set(before) | set(after)) if before.get(t) != after.get(t)}
    return results, versions


def pdf_check(container):
    script = (
        "import resource\n"
        "resource.setrlimit(resource.RLIMIT_AS, (2560*1024*1024, resource.getrlimit(resource.RLIMIT_AS)[1]))\n"
        "admin = env(user=env.ref('base.user_admin'))\n"
        "project = admin['project.project'].search([], limit=1)\n"
        "if not project:\n"
        "    print('PDF_SKIP no project')\n"
        "else:\n"
        "    report = admin['jakh.construction.report'].create({'project_id': project.id})\n"
        "    data, kind = admin['ir.actions.report'].with_context(force_report_rendering=True)._render_qweb_pdf('jakh_operations.report_construction_control', report.ids)\n"
        "    print('PDF_OK' if kind == 'pdf' and data.startswith(b'%PDF-') else 'PDF_BAD')\n"
        "env.cr.rollback()\n")
    result = run('docker', 'exec', '-i', '--user', '101:101', container, 'python', '-B', '-m', 'jakh_erp', 'shell',
                 '-c', CONTROL + '/clone.conf', '-d', DATABASE, '--no-http', input=script.encode(), check=False, timeout=600)
    return 'PDF_OK' in (result.stdout or b'').decode(errors='replace')


def pdf_token():
    """The shared PDF service token: made once per release, UID101-only, never printed."""
    import secrets
    path = RELEASE_ROOT / 'pdf-token'
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48))
    os.chown(path, 101, 101)
    os.chmod(path, 0o400)
    return path


def pdf_seccomp():
    path = SOURCE / 'deploy/pdf/chromium-seccomp.json'
    require(path.is_file() and file_sha(path) == PDF_SECCOMP_SHA256, 'The reviewed Chromium seccomp profile is missing or changed')
    return path


def pdf_network(name, subnet):
    """The internal network the PDF service shares only with the ERP."""
    if exists_network(name):
        network = inspect_network(name)
        require(network.get('Internal') and [c.get('Subnet') for c in (network.get('IPAM') or {}).get('Config') or []] == [subnet],
                name + ' exists but is not the reviewed internal network')
        return
    taken = docker_subnets()
    require(subnet not in taken, 'Subnet %s is already used by %s' % (subnet, taken.get(subnet)))
    run('docker', 'network', 'create', '--internal', '--subnet', subnet, name)


def exists_network(name):
    return run('docker', 'network', 'inspect', name, check=False).returncode == 0


def pdf_health(name):
    """The service's own health answer from inside its container, or None."""
    result = run('docker', 'exec', name, '/usr/local/bin/python', '-c',
                 "import sys, urllib.request; sys.stdout.write(urllib.request.urlopen("
                 "'http://127.0.0.1:%d/health', timeout=5).read().decode())" % PDF_PORT, check=False)
    try:
        health = json.loads(result.stdout or b'{}')
    except ValueError:
        return None
    return health if health.get('ok') is True and health.get('browser') is True else None


def pdf_run_args(name, image, network, token, security, seccomp, restart='unless-stopped'):
    """docker run for the sandboxed PDF service (deploy/pdf/README.md); also used by
    pdf_service_init.py to recreate a running one with exactly these settings."""
    return ['docker', 'run', '-d', '--name', name, *PDF_INIT, *PDF_HARDENING, *security, '--security-opt', 'seccomp=%s' % seccomp,
            '--restart', restart, '--network', network, '--network-alias', 'pdf',
            '-e', 'HOME=/tmp', '-e', 'XDG_CACHE_HOME=/tmp', '-e', 'JAKH_PDF_SERVICE_PORT=%d' % PDF_PORT,
            '-e', 'JAKH_PDF_SERVICE_TOKEN_FILE=%s/pdf-token' % CONTROL, '-v', '%s:%s/pdf-token:ro' % (token, CONTROL),
            '--entrypoint', '/usr/local/bin/python', image, '-B', PDF_SERVICE]


def start_pdf(name, image, network):
    """The sandboxed PDF service from the release image (deploy/pdf/README.md)."""
    security = pdf_security(user_namespaces())
    seccomp = pdf_seccomp()
    run(*pdf_run_args(name, image, network, pdf_token(), security, seccomp))
    for _ in range(30):
        if pdf_health(name):
            return True
        time.sleep(2)
    raise Stop('The PDF service did not report healthy; see: docker logs ' + name)


def pdf_refuses_without_token(container):
    """From the ERP container: a render request without the token is refused (403)."""
    script = ("import urllib.error, urllib.request\n"
              "try:\n"
              "    urllib.request.urlopen(urllib.request.Request('http://pdf:%d/render', data=b'{}', method='POST'), timeout=10)\n"
              "    print('OPEN')\n"
              "except urllib.error.HTTPError as error:\n"
              "    print('STATUS', error.code)\n" % PDF_PORT)
    result = run('docker', 'exec', container, '/usr/local/bin/python', '-c', script, check=False)
    return (result.stdout or b'').decode(errors='replace').strip() == 'STATUS 403'


def stage_rehearse(_args):
    build, backup = read_receipt('build'), read_receipt('backup')
    image = build['candidate_image_id']
    user = db_env()
    network, db_name, app_name = REHEARSAL + '-net', REHEARSAL + '-db', REHEARSAL + '-app'
    pg_volume, data_volume = REHEARSAL + '-pg', REHEARSAL + '-data'
    clean_rehearsal()  # disposable copies from an earlier attempt of this stage only
    for name in (network, db_name, app_name):
        require(not exists(name), name + ' could not be removed')
    free_rehearsal_subnets()
    run('docker', 'network', 'create', '--internal', '--subnet', REHEARSAL_SUBNET, network)
    run('docker', 'volume', 'create', pg_volume)
    run('docker', 'volume', 'create', data_volume)
    make_db(db_name, network, REHEARSAL_DB_IP, pg_volume, user)
    restore_into(db_name, data_volume, RELEASE_ROOT / 'backup', user)
    restored = table_counts(db_name, DATABASE, user)
    require(business(restored) == business(backup['counts']), 'Restored copy differs from the backup counts')
    upgrade(image, network, data_volume, RELEASE_ROOT / 'rehearsal-upgrade.log', REHEARSAL_DB_IP)
    facts = json.loads((RELEASE_ROOT / 'launcher-facts.private.json').read_text())
    facts['db_ip'] = REHEARSAL_DB_IP
    rehearsal_facts = RELEASE_ROOT / 'rehearsal-facts.private.json'
    write_private_facts(rehearsal_facts, facts)
    # The rehearsal network is internal, so publish the app through a second, local bridge.
    port_net = REHEARSAL + '-port'
    if not exists(port_net):
        run('docker', 'network', 'create', '--subnet', REHEARSAL_PORT_SUBNET, port_net)
    pdf_net = REHEARSAL + '-pdf-net'
    pdf_network(pdf_net, REHEARSAL_PDF_SUBNET)
    pdf_healthy = start_pdf(REHEARSAL + '-pdf', image, pdf_net)
    run_app(app_name, image, port_net, data_volume, rehearsal_facts, RELEASE_ROOT / 'promoted_launcher.py', port=28069,
            extra_networks=[network, pdf_net], aliases=[None, None], cron=0, pdf=True, workers=WORKERS)
    require(wait_http(28069), 'Rehearsal app did not start; see: docker logs ' + app_name)
    results, versions = checks(28069, db_name, user, backup['counts'])
    if WORKERS:
        results['websocket_evented_port'] = websocket_accepted(lambda: evented_port_status(app_name))
    # The backup may hold an owner in several companies (the demo): the new guard must still start.
    results['restarts_cleanly'] = restart_check(app_name, network=network)[0]
    results['pdf_service_healthy'] = pdf_healthy
    results['pdf_service_requires_token'] = pdf_refuses_without_token(app_name)
    results['pdf_through_service'] = pdf_check(app_name)
    demo = None
    if DEMO_SEED:
        # After the counts: the seed runs end to end on the copy and is rolled back.
        demo = seed_demo(app_name, commit=False, log_path=RELEASE_ROOT / 'rehearsal-demo.log')
        results['demo_seed_rehearsed'] = 'error' not in demo and demo.get('rolled_back') is True
    # Same reviewed criteria as accept-rehearsal.
    blocking, real_changes = review_rehearsal(results)
    passed = not blocking and not real_changes
    if passed:
        clean_rehearsal()  # a failed rehearsal stays up for inspection (docker logs)
    report(receipt('rehearse', {'passed': passed, 'results': results, 'versions': versions, 'blocking': blocking,
                                'business_counts_changed_after_review': real_changes, 'disposable_stack_removed': passed,
                                **({'demo_seed': demo} if demo is not None else {})}))
    require(passed, 'Rehearsal checks did not all pass; the live system was not touched')


# Reviewed checks that may fail without blocking. r5 fixed the PDF limitation of r1-r4 (the
# sandboxed PDF service), so every PDF check blocks.
KNOWN_LIMITATIONS = {}


def review_rehearsal(results):
    """Blocking checks and business-table count changes that need review.

    Known limitations and framework bookkeeping tables do not block. When this
    release installs modules, the tables that install creates (absent before)
    do not block either, nor existing tables in the reviewed INSTALL_MAY_CHANGE.
    A table an upgrade creates (absent before) that is still empty changed no
    business data either (r9: the Excel dialog's own table in jakh_core).
    """
    blocking = sorted(key for key, value in results.items()
                      if key not in KNOWN_LIMITATIONS and key != 'business_counts_changed' and value is not True)
    real_changes = {table: values for table, values in (results.get('business_counts_changed') or {}).items()
                    if not table.startswith(BUSINESS_PREFIXES) and table not in INSTALL_MAY_CHANGE
                    and not (values[0] is None and (NEW_MODULES or values[1] == 0))}
    return blocking, real_changes


def stage_accept_rehearsal(_args):
    """Re-evaluate the recorded rehearsal with the reviewed criteria; no new measurements."""
    rehearsal = read_receipt('rehearse')
    results = rehearsal['results']
    blocking, real_changes = review_rehearsal(results)
    passed = not blocking and not real_changes
    clean_rehearsal()
    # Measured now: the recorded receipt still says what the failed rehearsal left up (r9).
    removed = not rehearsal_left()
    report(receipt('rehearse', {**rehearsal, 'passed': passed, 'blocking': blocking,
                                'business_counts_changed_after_review': real_changes,
                                'disposable_stack_removed': removed,
                                'known_limitations': {k: KNOWN_LIMITATIONS[k] for k in KNOWN_LIMITATIONS
                                                      if results.get(k) is not True},
                                'accepted_from_recorded_results': True}))
    require(passed, 'Rehearsal still has blocking failures: %s' % (blocking or real_changes))


def stage_cutover(_args):
    build = read_receipt('build')
    rehearsal = read_receipt('rehearse')
    require(rehearsal['passed'], 'Rehearsal did not pass')
    require(running(LIVE_APP) and inspect(LIVE_APP)['Image'] == PARENT_IMAGE, 'Live ERP is not the observed parent image')
    require(not exists(NEW_APP), NEW_APP + ' already exists')
    require(not exists(PDF_APP), PDF_APP + ' already exists')
    final = RELEASE_ROOT / 'final-backup'
    # Checked before anything stops: after a rollback the earlier cut-over's backup is still there,
    # and writing the new one into it would fail with the live ERP already stopped (r10, 25 October).
    require(not final.exists(), '%s is from an earlier cut-over (rolled back?); move it aside before cutting over again' % final)
    if WORKERS and GATEWAY_CHANGES:
        read_receipt('gateway')  # /websocket must already reach the evented port (with its 8069 backup)
    elif not GATEWAY_CHANGES:
        require(file_sha(gateway_conf_path()) == file_sha(SOURCE / 'gateway/nginx.conf'),
                "The live gateway configuration is not this checkout's reviewed gateway/nginx.conf; inspect it first")
    if PARENT_PDF_APP:
        require(running(PARENT_PDF_APP), 'The parent PDF service %s is not running as observed' % PARENT_PDF_APP)
    image = build['candidate_image_id']
    user = db_env()
    port = gateway_port()
    old = inspect(LIVE_APP)
    db_ip = old['NetworkSettings']['Networks'][DB_NET]['IPAddress']
    require(json.loads((RELEASE_ROOT / 'launcher-facts.private.json').read_text())['db_ip'] ==
            inspect(LIVE_DB)['NetworkSettings']['Networks'][DB_NET]['IPAddress'], 'Live DB address differs from facts')
    pdf_network(PDF_NET, PDF_SUBNET)  # before the stop: refuses here if the subnet is taken
    require_restartable(LIVE_APP)  # rollback restarts it on this same data
    receipt('cutover-intent', {'old_app': LIVE_APP, 'new_app': NEW_APP, 'pdf_app': PDF_APP, 'image': image,
                               'parent_pdf_app': PARENT_PDF_APP})
    stop_app(LIVE_APP)
    if PARENT_PDF_APP:
        # Only one service may answer as "pdf"; the parent's holds a different token.
        run('docker', 'update', '--restart', 'no', PARENT_PDF_APP)
        run('docker', 'stop', '--time', '15', PARENT_PDF_APP)
    details = backup_into(final)
    receipt('final-backup', {k: v for k, v in details.items() if k != 'counts'} | {'counts': details['counts']})
    upgrade(image, DB_NET, DATA_VOLUME, RELEASE_ROOT / 'cutover-upgrade.log',
            inspect(LIVE_DB)['NetworkSettings']['Networks'][DB_NET]['IPAddress'])
    start_pdf(PDF_APP, image, PDF_NET)
    run_app(NEW_APP, image, DB_NET, DATA_VOLUME, RELEASE_ROOT / 'launcher-facts.private.json',
            RELEASE_ROOT / 'promoted_launcher.py', extra_networks=[PRIVATE_NET, PDF_NET], aliases=[APP_ALIAS, None], pdf=True,
            workers=WORKERS)
    require(wait_http(port, attempts=120), 'New ERP did not answer through the gateway; run the rollback stage')
    results, versions = checks(port, LIVE_DB, user, details['counts'])
    results['pdf_through_service'] = pdf_check(NEW_APP)
    if WORKERS:
        results['websocket_evented_port'] = websocket_accepted(lambda: evented_port_status(NEW_APP))
        # Through the gateway: only the evented port accepts it once the ERP runs workers.
        results['websocket_through_gateway'] = websocket_accepted(lambda: websocket_status(port))
    results['restarts_cleanly'] = restart_check(NEW_APP)[0]
    run('docker', 'update', '--restart', 'no', LIVE_APP)
    report(receipt('cutover', {'results': results, 'versions': versions, 'old_app_kept_stopped': True, 'db_ip': db_ip,
                               'workers': WORKERS, 'parent_pdf_kept_stopped': bool(PARENT_PDF_APP)}))


def compose(project, directory, *args, **kwargs):
    return run('docker', 'compose', '-p', project, '--project-directory', directory, '-f', directory / 'compose.yaml', *args, **kwargs)


SENDER_DOMAIN = 'jakh.net'
SENDER = 'notifications@' + SENDER_DOMAIN
BREVO_SERVER_NAME = 'Brevo (jakh.net)'
# Runs inside the ERP; the key arrives on stdin with the script, never in argv,
# the environment or a file. Only fixed markers and Brevo's refusal text print.
MAIL_SCRIPT = r'''
import json
key = %r
Server = env['ir.mail_server'].sudo()
values = {'name': %r, 'smtp_authentication': 'brevo_api', 'smtp_host': 'api.brevo.com', 'smtp_port': 443,
          'smtp_encryption': 'ssl_strict', 'smtp_user': False, 'smtp_pass': key, 'from_filter': %r,
          'sequence': 1, 'active': True}
server = Server.with_context(active_test=False).search([('name', '=', values['name'])], limit=1)
server.write(values) if server else Server.create(values)
server = Server.search([('name', '=', values['name'])], limit=1)
Domain = env['mail.alias.domain'].sudo()
before = sorted(Domain.search([]).mapped('name'))
domain = Domain.search([('name', '=', %r)], limit=1) or Domain.create({'name': %r, 'default_from': 'notifications'})
linked = []
for company in env['res.company'].sudo().search([]):
    if not company.alias_domain_id:
        company.alias_domain_id = domain
        linked.append(company.id)
env.cr.commit()
result = {'alias_domains_before': before, 'companies_linked': linked,
          'other_active_servers': Server.search_count([('id', '!=', server.id)])}
try:
    server.test_smtp_connection()
    result['brevo_key_accepted'] = True
except Exception as error:
    result['brevo_key_accepted'] = False
    result['brevo_error'] = str(error)[:300]
owner = env['res.users'].sudo().browse(%d)
if result['brevo_key_accepted'] and owner.email:
    mail = env['mail.mail'].sudo().create({
        'subject': 'JAKH ERP email is working', 'email_from': %r, 'email_to': owner.email,
        'body_html': '<p>This test confirms JAKH ERP can send email through Brevo from jakh.net.</p>',
        'mail_server_id': server.id, 'auto_delete': False})
    mail.send(raise_exception=False)
    result['test_email_state'] = mail.state
    result['test_email_failure'] = (mail.failure_reason or '')[:300]
    env.cr.commit()
else:
    result['test_email_state'] = 'not attempted' if owner.email else 'owner has no email address'
print('JAKH_MAIL_RESULT ' + json.dumps(result))
'''


def erp_shell(script, timeout=600):
    return run('docker', 'exec', '-i', '--user', '101:101', NEW_APP, 'python', '-B', '-m', 'jakh_erp', 'shell',
               '-c', CONTROL + '/clone.conf', '-d', DATABASE, '--no-http', input=script.encode(), timeout=timeout)


DEMO_MARKER = 'JAKH_DEMO_RESULT '
# Runs inside the ERP shell. The reviewed checkout's scripts/ arrive with this
# script on stdin, are written read-only to a private folder in the container's
# /tmp for the import and removed afterwards. Only one marker line is printed.
DEMO_SCRIPT = r'''
import importlib, json, os, shutil, sys, tempfile
sources = %r
folder = tempfile.mkdtemp(prefix='jakh-demo-scripts-')
try:
    for name, text in sources.items():
        path = os.path.join(folder, name)
        with open(path, 'w', encoding='utf-8') as stream:
            stream.write(text)
        os.chmod(path, 0o444)
    os.chmod(folder, 0o500)
    sys.path.insert(0, folder)
    try:
        result = importlib.import_module(%r).run(env, commit=%r)
    except Exception as error:
        env.cr.rollback()
        result = {'error': f'{type(error).__name__}: {str(error)[:300]}'}
    print(%r + json.dumps(result, sort_keys=True, default=str), flush=True)
finally:
    if folder in sys.path:
        sys.path.remove(folder)
    os.chmod(folder, 0o700)
    shutil.rmtree(folder, ignore_errors=True)
'''


def demo_sources():
    require(DEMO_SEED and MODULE_NAME.fullmatch(DEMO_SEED) and (SOURCE / 'scripts' / (DEMO_SEED + '.py')).is_file(),
            'This release has no reviewed demo seed (DEMO_SEED)')
    return {path.name: path.read_text() for path in sorted((SOURCE / 'scripts').glob('*.py'))}


def seed_demo(container, commit, log_path):
    """The reviewed demo seed inside an ERP container: its JSON result, or {'error': ...}."""
    script = DEMO_SCRIPT % (demo_sources(), DEMO_SEED, commit, DEMO_MARKER)
    result = run('docker', 'exec', '-i', '--user', '101:101', container, 'python', '-B', '-m', 'jakh_erp', 'shell',
                 '-c', CONTROL + '/clone.conf', '-d', DATABASE, '--no-http', input=script.encode(), check=False, timeout=3600)
    log_path.write_bytes((result.stdout or b'') + (result.stderr or b''))
    os.chmod(log_path, 0o600)
    line = next((row for row in (result.stdout or b'').decode(errors='replace').splitlines() if row.startswith(DEMO_MARKER)), None)
    if line is None:
        return {'error': 'the seed reported no result (exit %s); see %s' % (result.returncode, log_path)}
    return json.loads(line[len(DEMO_MARKER):])


def stage_demo(_args):
    """Optional, after cut-over: fresh matched backup, then the reviewed demo seed in the new ERP."""
    read_receipt('cutover')
    require(not (RELEASE_ROOT / 'demo.receipt.json').exists(), 'The demo stage already completed; see demo.receipt.json')
    sources = demo_sources()
    require(running(NEW_APP), 'The new ERP is not running')
    require(not out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'status', '--porcelain'), 'Checkout has local changes')
    head = out('git', '-c', 'safe.directory=' + str(SOURCE), '-C', SOURCE, 'rev-parse', 'HEAD')
    port = gateway_port()
    target = RELEASE_ROOT / ('demo-backup-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    require_restartable(NEW_APP)
    stop_app(NEW_APP)
    stopped = time.time()
    try:
        details = backup_into(target)
    finally:
        start_and_check(NEW_APP, port)
    receipt('demo-backup', {'directory': str(target), 'erp_paused_seconds': round(time.time() - stopped), **details})
    result = seed_demo(NEW_APP, commit=True, log_path=RELEASE_ROOT / 'demo.log')
    restartable, reason = restart_check(NEW_APP)
    result['restarts_cleanly'] = restartable
    require('error' not in result, 'Demo seed did not complete (%s); the pre-seed backup is %s' % (result.get('error'), target))
    receipt('demo', {'backup': str(target), 'source_head': head, 'seed': DEMO_SEED, 'result': result,
                     'scripts_sha256': {name: sha(text.encode()) for name, text in sources.items()}})
    print(json.dumps(result, indent=1, sort_keys=True))
    require(restartable, 'The demo data is loaded, but %s would refuse its next restart (%s); '
                         'fix that before anything restarts it' % (NEW_APP, reason))


def stage_mail(_args):
    """After cut-over: Brevo key for the ERP and the website (gateway untouched)."""
    import getpass
    read_receipt('cutover')
    build = read_receipt('build')
    require(running(NEW_APP), 'The new ERP is not running')
    key = getpass.getpass('Brevo API key (input hidden): ').strip()
    require(len(key) >= 32 and not re.search(r'\s', key), 'That does not look like a Brevo API key; nothing was changed')
    labels = (inspect(WEBSITE).get('Config') or {}).get('Labels') or {}
    project = labels['com.docker.compose.project']
    old_dir = Path(labels['com.docker.compose.project.working_dir'])
    new_dir = RELEASE_ROOT / 'web'
    require(not new_dir.exists(), 'Web release folder already exists')
    shutil.copytree(old_dir, new_dir, ignore=shutil.ignore_patterns('*.log'))
    os.chmod(new_dir, 0o700)
    env_lines, seen = [], set()
    for line in (new_dir / '.env').read_text().splitlines():
        name = line.partition('=')[0]
        if name == 'JAKH_WEBSITE_IMAGE':
            line = 'JAKH_WEBSITE_IMAGE=' + build['website_image_id']
        seen.add(name)
        env_lines.append(line)
    require('JAKH_WEBSITE_IMAGE' in seen, 'Unexpected Compose settings file')
    (new_dir / '.env').write_text('\n'.join(env_lines) + '\n')
    os.chmod(new_dir / '.env', 0o600)
    brevo = new_dir / 'brevo.env'
    brevo.write_text('BREVO_API_KEY=%s\nSMTP_FROM=%s\n' % (key, SENDER))
    os.chmod(brevo, 0o600)
    lines = (new_dir / 'compose.yaml').read_text().splitlines()
    index = next(i for i, line in enumerate(lines) if line.strip() == '- ./intake.env')
    lines.insert(index + 1, lines[index].replace('./intake.env', './brevo.env'))  # later files win
    (new_dir / 'compose.yaml').write_text('\n'.join(lines) + '\n')
    config = compose(project, new_dir, 'config', '--format', 'json').stdout.decode()
    website_env = json.loads(config)['services']['website'].get('environment') or {}
    require(website_env.get('BREVO_API_KEY') == key and website_env.get('SMTP_FROM') == SENDER
            and {'ENQUIRY_INTAKE_KEY', 'ENQUIRY_RECIPIENT'} <= set(website_env),
            'Website environment after the change is incomplete')
    receipt('mail-intent', {'project': project, 'old_dir': str(old_dir), 'new_dir': str(new_dir)})
    owner = json.loads(PARENT_FACTS.read_text())['owner_uid']
    result = erp_shell(MAIL_SCRIPT % (key, BREVO_SERVER_NAME, SENDER_DOMAIN, SENDER_DOMAIN, SENDER_DOMAIN, owner, SENDER))
    line = next((row for row in result.stdout.decode(errors='replace').splitlines() if row.startswith('JAKH_MAIL_RESULT ')), None)
    require(line, 'The ERP did not report the mail configuration result')
    erp = json.loads(line.split(' ', 1)[1])
    compose(project, new_dir, 'up', '-d', '--no-deps', 'website')
    port = gateway_port()
    require(wait_http(port), 'Gateway is not serving /web/login; run: sudo python3 release.py mail-rollback')
    status, _ = http_status(port, '/en/', headers={'Host': WEBSITE_HOST})
    results = {'website_home': status == 200, 'website_brevo_configured': True, **erp}
    report(receipt('mail', {'results': results, 'website_image_id': build['website_image_id']}))
    require(erp.get('brevo_key_accepted') and erp.get('test_email_state') == 'sent',
            'Brevo did not accept the key or the test email; see the results above')


def stage_mail_rollback(_args):
    intent = read_receipt('mail-intent')
    script = ("server = env['ir.mail_server'].sudo().search([('name', '=', %r)])\n"
              "server.write({'active': False})\nenv.cr.commit()\nprint('BREVO_SERVER_ARCHIVED', len(server))\n" % BREVO_SERVER_NAME)
    archived = b'BREVO_SERVER_ARCHIVED' in erp_shell(script).stdout
    compose(intent['project'], Path(intent['old_dir']), 'up', '-d', '--no-deps', 'website')
    require(wait_http(gateway_port()), 'Gateway did not come back after the mail rollback')
    report(receipt('mail-rollback', {'restored_from': intent['old_dir'], 'erp_brevo_server_archived': archived}))


def stage_rollback(_args):
    read_receipt('cutover-intent')
    final = RELEASE_ROOT / 'final-backup'
    require((final / 'jakh_prod.dump').is_file(), 'No final backup to restore')
    user = db_env()
    if exists(NEW_APP):
        run('docker', 'stop', '--time', '30', NEW_APP, check=False)
        run('docker', 'update', '--restart', 'no', NEW_APP, check=False)
    # The PDF services hold no data: the new one goes, the parent's (if any) comes back.
    run('docker', 'rm', '-f', PDF_APP, check=False)
    run('docker', 'exec', LIVE_DB, 'dropdb', '-U', user, DATABASE)
    restore_into(LIVE_DB, DATA_VOLUME, final, user, clear_files=True)
    if PARENT_PDF_APP and exists(PARENT_PDF_APP):
        run('docker', 'update', '--restart', 'unless-stopped', PARENT_PDF_APP)
        run('docker', 'start', PARENT_PDF_APP)
    run('docker', 'update', '--restart', 'unless-stopped', LIVE_APP)
    start_and_check(LIVE_APP, gateway_port())
    report(receipt('rollback', {'restored_from': str(final), 'old_app_running': running(LIVE_APP)}))


def parent_demo_backup():
    """The parent's pre-seed backup, verified against the parent's own receipts."""
    parent = RELEASES / PARENT_FOLDER
    paths = parent / 'demo.receipt.json', parent / 'demo-backup.receipt.json'
    require(all(path.is_file() for path in paths), 'The parent release has no completed demo stage')
    demo, taken = (json.loads(path.read_text()) for path in paths)
    source = Path(taken['directory'])
    require(source == Path(demo['backup']) and source.parent == parent and source.name.startswith('demo-backup-'),
            'The parent demo receipts do not name the same backup')
    require((source / 'jakh_prod.dump').is_file() and (source / 'data.tar').is_file(), 'The parent demo backup is missing')
    require(file_sha(source / 'jakh_prod.dump') == taken['dump_sha256'] and file_sha(source / 'data.tar') == taken['data_sha256'],
            'The parent demo backup changed after it was taken')
    return source, taken


def stage_restore_demo_base(_args):
    """Before backup: keep everything in a safety backup, then return the live
    database and filestore to the parent's pre-seed demo backup."""
    require(RESTORE_PARENT_DEMO_BACKUP, 'This release does not restore the parent demo backup')
    read_receipt('build')
    require(not (RELEASE_ROOT / 'restore-demo-base.receipt.json').exists(), 'Already restored; see restore-demo-base.receipt.json')
    require(not (RELEASE_ROOT / 'backup').exists(), 'The release backup already exists; restore only before it')
    require(running(LIVE_APP) and inspect(LIVE_APP)['Image'] == PARENT_IMAGE, 'Live ERP is not the observed parent image')
    source, taken = parent_demo_backup()
    user = db_env()
    port = gateway_port()
    safety = RELEASE_ROOT / 'pre-restore-backup'
    require(not safety.exists(), 'A pre-restore backup already exists; inspect it first')
    require_restartable(LIVE_APP)  # the undo restarts it on this same data
    receipt('restore-demo-base-intent', {'source': str(source), 'safety_backup': str(safety)})
    stop_app(LIVE_APP)
    stopped = time.time()
    details = backup_into(safety)
    receipt('pre-restore-backup', details)
    try:
        run('docker', 'exec', LIVE_DB, 'dropdb', '-U', user, DATABASE)
        restore_into(LIVE_DB, DATA_VOLUME, source, user, clear_files=True)
        require(business(table_counts(LIVE_DB, DATABASE, user)) == business(taken['counts']),
                'Restored database differs from the demo backup counts')
    except Stop as error:
        raise Stop('%s. The ERP is stopped; run restore-demo-base-undo to put the safety backup back' % error) from None
    start_and_check(LIVE_APP, port)
    report(receipt('restore-demo-base', {'restored_from': str(source), 'safety_backup': str(safety),
                                         'safety_dump_sha256': details['dump_sha256'],
                                         'erp_paused_seconds': round(time.time() - stopped)}))


def stage_restore_demo_base_undo(_args):
    """Put back what restore-demo-base replaced (only before the release backup)."""
    read_receipt('restore-demo-base-intent')
    taken = read_receipt('pre-restore-backup')
    require(not (RELEASE_ROOT / 'backup').exists(), 'The release continued after the restore; use the release rollback instead')
    safety = RELEASE_ROOT / 'pre-restore-backup'
    require(file_sha(safety / 'jakh_prod.dump') == taken['dump_sha256'] and file_sha(safety / 'data.tar') == taken['data_sha256'],
            'The safety backup changed after it was taken')
    user = db_env()
    if running(LIVE_APP):
        stop_app(LIVE_APP)
    if psql(LIVE_DB, 'postgres', "select count(*) from pg_database where datname='%s'" % DATABASE, user) != '0':
        run('docker', 'exec', LIVE_DB, 'dropdb', '-U', user, DATABASE)
    restore_into(LIVE_DB, DATA_VOLUME, safety, user, clear_files=True)
    require(business(table_counts(LIVE_DB, DATABASE, user)) == business(taken['counts']), 'Undo restored different counts')
    start_and_check(LIVE_APP, gateway_port())
    (RELEASE_ROOT / 'restore-demo-base.receipt.json').unlink(missing_ok=True)
    report(receipt('restore-demo-base-undo', {'restored_from': str(safety)}))


def stage_pdf_apparmor(_args):
    """Install the reviewed jakh-pdf AppArmor profile and load it (no downtime).
    /etc/apparmor.d keeps it across reboots, so the PDF container restarts too."""
    values = user_namespaces()
    require(apparmor_restricted(values), 'AppArmor does not restrict user namespaces on this host; the profile is not needed')
    source = pdf_apparmor_source()
    parser = shutil.which('apparmor_parser')
    require(parser, 'apparmor_parser is not installed')
    target = APPARMOR_DIR / PDF_APPARMOR
    require(not target.exists() or file_sha(target) == PDF_APPARMOR_SHA256,
            'A different %s profile is already installed; inspect it first' % target)
    run(parser, '--skip-kernel-load', '--quiet', source)  # parse check before touching the host
    shutil.copyfile(source, target)
    os.chown(target, 0, 0)
    os.chmod(target, 0o644)
    run(parser, '--replace', '--write-cache', target)
    require(pdf_apparmor_ready(), 'The jakh-pdf profile did not load in enforce mode')
    report(receipt('pdf-apparmor', {'profile': PDF_APPARMOR, 'sha256': PDF_APPARMOR_SHA256, 'path': str(target),
                                    'user_namespaces': values}))


GATEWAY_CONF = '/etc/nginx/nginx.conf'


def gateway_conf_path():
    """The host file bind-mounted as the gateway's nginx.conf."""
    mounts = [m for m in inspect(GATEWAY).get('Mounts') or [] if m.get('Destination') == GATEWAY_CONF]
    require(len(mounts) == 1 and mounts[0].get('Type') == 'bind', 'The gateway nginx.conf is not one bind-mounted file')
    path = Path(mounts[0]['Source'])
    require(path.is_file() and not path.is_symlink(), 'The gateway nginx.conf source is not a plain file: %s' % path)
    return path


def write_in_place(path, data):
    """Same inode, so the gateway container's single-file bind mount sees the new bytes."""
    with open(path, 'r+b') as stream:
        stream.seek(0)
        stream.write(data)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())


def reload_gateway():
    if run('docker', 'exec', GATEWAY, 'nginx', '-t', check=False).returncode != 0:
        return False
    run('docker', 'exec', GATEWAY, 'nginx', '-s', 'reload')
    time.sleep(3)
    return True


def gateway_checks(port):
    """Through the gateway as jakh.net: the hardening is served and both backends still answer."""
    def values(headers, name):
        return [value for key, value in headers if key.lower() == name]
    results = {}
    status, headers, body = http_full(port, '/web/login')
    cookies = values(headers, 'set-cookie')
    results['erp_login'] = status == 200 and 'jakh-login-shell' in body
    results['cookies_secure_samesite'] = bool(cookies) and all(
        '; secure' in cookie.lower() and 'samesite=lax' in cookie.lower() for cookie in cookies)
    results['hsts_erp'] = values(headers, 'strict-transport-security') == ['max-age=31536000']
    status, headers, _ = http_full(port, '/en/', headers={'Host': WEBSITE_HOST})
    results['website'] = status == 200
    results['hsts_website'] = values(headers, 'strict-transport-security') == ['max-age=31536000']
    results['database_manager_hidden'] = all(http_status(port, path)[0] == 404
                                             for path in ('/web/database/manager', '/web/database/selector'))
    results['websocket_upgrade'] = websocket_status(port) == 101
    return results


def stage_gateway(_args):
    """No downtime: install the reviewed gateway nginx.conf in place, test, reload and check;
    any failure puts the previous configuration back."""
    require(GATEWAY_CHANGES, 'This release does not change the gateway (tenant.py and crm_release.py manage it now)')
    source = SOURCE / 'gateway/nginx.conf'
    require(source.is_file() and file_sha(source) == GATEWAY_SHA256, 'The reviewed gateway configuration is missing or changed')
    live = gateway_conf_path()
    previous = RELEASE_ROOT / 'previous-nginx.conf'
    current = file_sha(live)
    if current != GATEWAY_SHA256:
        require(current == GATEWAY_PARENT_SHA256,
                'The live gateway configuration (%s...) is not the reviewed parent; inspect it first' % current[:12])
        RELEASE_ROOT.mkdir(mode=0o700, exist_ok=True)
        shutil.copyfile(live, previous)
        os.chmod(previous, 0o600)
    require(previous.is_file() and file_sha(previous) == GATEWAY_PARENT_SHA256, 'The saved previous gateway configuration is missing')
    port = gateway_port()
    receipt('gateway-intent', {'path': str(live), 'from_sha256': current, 'to_sha256': GATEWAY_SHA256})
    write_in_place(live, source.read_bytes())
    if not reload_gateway():
        write_in_place(live, previous.read_bytes())
        require(reload_gateway(), 'nginx -t refused the new AND the restored configuration; check the gateway now')
        raise Stop('nginx -t refused the new configuration; the previous one is back in place')
    results = gateway_checks(port)
    failed = sorted(key for key, value in results.items() if value is not True)
    if failed:
        write_in_place(live, previous.read_bytes())
        restored = reload_gateway()
        raise Stop('Gateway checks failed (%s); the previous configuration is %s' % (
            ', '.join(failed), 'back in place' if restored else 'written but nginx -t failed; check the gateway now'))
    report(receipt('gateway', {'path': str(live), 'sha256': GATEWAY_SHA256, 'previous_sha256': GATEWAY_PARENT_SHA256,
                               'results': results}))


def stage_restart_check(_args):
    """Read-only: would the running ERP start again after a restart, a crash or a VM reboot?"""
    name = NEW_APP if running(NEW_APP) else LIVE_APP
    require(running(name), 'No running ERP release container to check')
    ok, reason = restart_check(name)
    report({'container': name, 'restarts_cleanly': ok, **({'refusal': reason} if reason else {})})
    require(ok, '%s would refuse to start again: %s' % (name, reason))


def stage_gateway_rollback(_args):
    """Put the previous gateway nginx.conf back. With a multi-process ERP live, /websocket then
    reaches only port 8069 and live notifications stop until the ERP is rolled back too."""
    live = gateway_conf_path()
    previous = RELEASE_ROOT / 'previous-nginx.conf'
    require(previous.is_file() and file_sha(previous) == GATEWAY_PARENT_SHA256, 'No saved previous gateway configuration')
    write_in_place(live, previous.read_bytes())
    require(reload_gateway(), 'nginx -t refused the previous configuration; check the gateway now')
    status, _ = http_status(gateway_port(), '/web/login')
    report(receipt('gateway-rollback', {'path': str(live), 'sha256': file_sha(live), 'erp_login': status == 200,
                                        'multi_process_erp_running': running(NEW_APP)}))


STAGES = {'facts': stage_facts, 'webfacts': stage_webfacts, 'build': stage_build, 'backup': stage_backup, 'rehearse': stage_rehearse,
          'cutover': stage_cutover, 'rollback': stage_rollback, 'accept-rehearsal': stage_accept_rehearsal,
          'demo': stage_demo, 'mail': stage_mail, 'mail-rollback': stage_mail_rollback,
          'restore-demo-base': stage_restore_demo_base, 'restore-demo-base-undo': stage_restore_demo_base_undo,
          'pdf-apparmor': stage_pdf_apparmor, 'gateway': stage_gateway, 'gateway-rollback': stage_gateway_rollback,
          'restart-check': stage_restart_check}


def main():
    global HOSTNAME, WEBSITE_HOST
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--tenant', required=True, help='the customer system, deploy/tenants/<name>.json (jakh.net: demo)')
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    try:
        select_tenant(args.tenant)
        WEBSITE_HOST, HOSTNAME = HOSTNAME, WEBSITE_ONLY.get(HOSTNAME, HOSTNAME)
        STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
