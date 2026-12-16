"""Ordinary R47 demo launcher for existing owner-controlled hosting. Hardware code protection is a separate project. Existing enrollment, UID101, configuration and readonly database/owner guards are retained."""
import argparse
import configparser
import hashlib
import importlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys
KEYS = {'schema', 'release', 'candidate_image_id', 'overlay_sha256', 'base_receipt_sha256', 'runtime_root', 'python_executable', 'import_aliases', 'data_destination', 'marker_sha256', 'config_sha256', 'database', 'db_role', 'db_ip', 'owner_uid', 'owner_login', 'company_id', 'company_name', 'currency', 'addons_paths', 'launcher_sha256', 'required_modules', 'source_manifest_sha256', 'runtime_manifest_sha256', 'module_versions'}
OWNER_LOGIN = re.compile('[^\\s\\x00-\\x1f\\x7f]{1,254}')
SHA = re.compile('[0-9a-f]{64}')
EXPECTED_RELEASE = 'jakh-demo-20261123-r47'
RELEASE_DIR = '/opt/jakh-maintenance-r15-release'
EXPECTED_FILE_COUNT = 147
EXPECTED_PARENT_IMAGE = 'sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c'
EXPECTED_PARENT_RUNTIME = '5b0a8eedf8f2ce23c2c3bf35e406f2667660b3b7f2453b396af8aa8456decd0f'
PARENTS = (('jakh-access-presets-20261019-r1', '/opt/jakh-access-release', '8ccd5a870a66e73f3ec4b3df9286f05149fcdb18d87950c9814e82c0f1d4e415'), ('jakh-login-option1-20261020-r4', '/opt/jakh-login-release', '5be24ed484271bd6a94b5a1846201295d2d825033d56be814a8eff97fe24831a'), ('jakh-maintenance-20261021-r1', '/opt/jakh-maintenance-release', 'a7093dedce63a6100ec1cc97fbc824e3a54108af25d8f7f82be74d4c4947ca09'), ('jakh-maintenance-20261021-r2', '/opt/jakh-maintenance-r2-release', 'c0df58ae64ea52b72571c6dbf1a3eb4394bc213d082c4fe41b9262ae2c3a2eac'), ('jakh-maintenance-20261022-r3', '/opt/jakh-maintenance-r3-release', '991d05822b8f0cbf0b8163a3a2d3c63165857cca2bb87afcf842acf61da5de4e'), ('jakh-maintenance-20261022-r4', '/opt/jakh-maintenance-r4-release', '245bf779c4b22d486abc35a11170f81a57ee4f8a8450bddeb29397c77dda20fb'), ('jakh-maintenance-20261022-r5', '/opt/jakh-maintenance-r5-release', '83b9ea21850895655b40c71dd795bf0795004da305e17d9293df75500d90bf77'), ('jakh-maintenance-20261023-r6', '/opt/jakh-maintenance-r6-release', 'd3abb6cb3e4895e85a71d70df375e96310aa2366738fca2f2b0858a42431e569'), ('jakh-maintenance-20261023-r7', '/opt/jakh-maintenance-r7-release', 'c28c1062aaf93a0406ed6cfb213335d0d14573987f21776bd62f092749147072'), ('jakh-maintenance-20261024-r8', '/opt/jakh-maintenance-r8-release', '7249f3943324fead2737825ad131b70fd98c0bf563c47377bc04bd5a92156413'), ('jakh-maintenance-20261025-r9', '/opt/jakh-maintenance-r9-release', '7d891074290a16e162764d5dd51493df1a72d5f314f89a7533318fb013605f20'), ('jakh-maintenance-20261026-r10', '/opt/jakh-maintenance-r10-release', 'ba9e512ceb84382cd257dc4c9205c277c4206fac6375ac88f000d421f6671d77'), ('jakh-maintenance-20261026-r11', '/opt/jakh-maintenance-r11-release', '8ef04e880bc79fd0fcb15f8741d1f8dab232fe498f56612621830c668668dce4'), ('jakh-maintenance-20261026-r12', '/opt/jakh-maintenance-r12-release', '9b33ce539afa701c537f25e5d65732b99a12df6a86cb74009b51fed11dca1c55'), ('jakh-maintenance-20261026-r13', '/opt/jakh-maintenance-r13-release', 'ddcaff386f121a89b730aa03c43db33ea5384260126dc3ed35671b2fdd98138d'), ('jakh-maintenance-20261030-r14', '/opt/jakh-maintenance-r14-release', '06a60a55b68e3b93fe1bb04c7d869789b3f6cfed4f671af29009621fb4a3ce60'))
EXPECTED_MODULE_VERSIONS = {'jakh_resources': '20.0.1.36.0', 'jakh_branding': '20.0.1.22.0', 'jakh_portal': '20.0.3.1.0', 'jakh_meeting': '20.0.1.1.0', 'jakh_core': '20.0.2.34.0', 'jakh_assurance': '20.0.2.4.0', 'jakh_ai': '20.0.1.4.2', 'jakh_designer': '20.0.1.3.0', 'jakh_workflow': '20.0.2.12.0', 'jakh_operations': '20.0.6.28.0', 'jakh_migration': '20.0.1.2.0', 'jakh_mcp': '20.0.1.2.0', 'jakh_estimate': '20.0.2.9.0'}
ADDED_REQUIRED_MODULES = ('account', 'account_debit_note', 'account_edi_ubl_cii', 'account_fleet', 'account_payment', 'account_qr_code_sepa', 'analytic', 'api_doc', 'auth_passkey', 'auth_passkey_portal', 'auth_signup', 'auth_totp', 'auth_totp_mail', 'auth_totp_portal', 'barcodes', 'barcodes_gs1_nomenclature', 'base', 'base_address_extended', 'base_geolocalize', 'base_import', 'base_import_module', 'base_install_request', 'base_report_wkhtmltox', 'base_setup', 'board', 'bus', 'calendar', 'calendar_sms', 'contacts', 'crm', 'crm_iap_enrich', 'crm_iap_mine', 'crm_mail_plugin', 'crm_sale_project', 'crm_sms', 'digest', 'fleet', 'fleet_maintenance', 'gamification', 'gamification_sale_crm', 'google_gmail', 'hr', 'hr_attendance', 'hr_calendar', 'hr_expense', 'hr_fleet', 'hr_gamification', 'hr_holidays', 'hr_holidays_attendance', 'hr_maintenance', 'hr_skills', 'hr_skills_survey', 'hr_timesheet', 'hr_timesheet_attendance', 'hr_work_entry', 'html_editor', 'http_routing', 'iap', 'iap_crm', 'iap_mail', 'jakh_ai', 'jakh_mcp', 'jakh_meeting', 'jakh_portal', 'jakh_resources', 'l10n_account_withholding_tax', 'l10n_ae', 'l10n_gcc_invoice', 'l10n_gcc_invoice_stock_account', 'l10n_sa', 'mail', 'mail_bot', 'mail_bot_hr', 'mail_plugin', 'maintenance', 'microsoft_outlook', 'mysubscription', 'onboarding', 'partner_autocomplete', 'payment', 'phone_validation', 'portal', 'portal_discuss', 'portal_rating', 'privacy_lookup', 'product', 'product_expiry', 'product_margin', 'project', 'project_account', 'project_hr_expense', 'project_hr_skills', 'project_mail_plugin', 'project_purchase', 'project_purchase_stock', 'project_sale_expense', 'project_sms', 'project_stock', 'project_stock_account', 'project_stock_landed_costs', 'project_timesheet_holidays', 'project_todo', 'purchase', 'purchase_edi_ubl_bis3', 'purchase_requisition', 'purchase_requisition_stock', 'purchase_stock', 'rating', 'resource', 'resource_mail', 'rpc', 'sale', 'sale_crm', 'sale_edi_ubl', 'sale_expense', 'sale_expense_margin', 'sale_management', 'sale_margin', 'sale_pdf_quote_builder', 'sale_project', 'sale_project_margin', 'sale_project_stock', 'sale_project_stock_account', 'sale_purchase', 'sale_purchase_project', 'sale_purchase_stock', 'sale_service', 'sale_sms', 'sale_stock', 'sale_stock_margin', 'sale_stock_product_expiry', 'sale_timesheet', 'sale_timesheet_margin', 'sales_team', 'sms', 'spreadsheet', 'spreadsheet_account', 'spreadsheet_dashboard', 'spreadsheet_dashboard_account', 'spreadsheet_dashboard_hr_expense', 'spreadsheet_dashboard_hr_timesheet', 'spreadsheet_dashboard_sale', 'spreadsheet_dashboard_sale_timesheet', 'spreadsheet_dashboard_stock_account', 'stock', 'stock_account', 'stock_dropshipping', 'stock_landed_costs', 'stock_maintenance', 'stock_sms', 'survey', 'survey_crm', 'uom', 'utm', 'web', 'web_hierarchy', 'web_tour', 'web_unsplash')
REQUIRED_MODULES = frozenset({'jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance', 'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer', *ADDED_REQUIRED_MODULES})
IDENT = re.compile('[a-z][a-z0-9_]{0,62}')
WORKER_CHOICES = (0, 2, 3, 4)
EVENTED_PORT = 8072
ENTRY_SCRIPT = 'vendor/jakh-erp'
ENTRY_TEXT = b'#!/usr/bin/env python3\n"""JAKH ERP runtime entry point; engine version/provenance remain unchanged."""\nfrom jakh_erp.cli.command import main\nif __name__ == \'__main__\':\n    main()\n'
WORKER_LIMITS = ('--limit-time-cpu', '600', '--limit-time-real', '1200', '--limit-memory-soft', str(2048 * 1024 * 1024), '--limit-memory-hard', str(2560 * 1024 * 1024))

class Hold(ValueError):
    pass

def digest(value):
    return hashlib.sha256(value).hexdigest()

def plain(path, *, private=False, maximum=1024 * 1024):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > maximum or (private and (info.st_uid != 101 or stat.S_IMODE(info.st_mode) != 256)):
        raise Hold('Expected bounded ordinary UID101 private source/configuration file')
    return path.read_bytes()

def validate_facts(facts):
    if not isinstance(facts, dict) or set(facts) != KEYS or type(facts['schema']) is not int or (facts['schema'] != 2):
        raise Hold('Complete source-only launcher facts required')
    for name in ('overlay_sha256', 'base_receipt_sha256', 'marker_sha256', 'config_sha256', 'launcher_sha256', 'source_manifest_sha256', 'runtime_manifest_sha256'):
        if not SHA.fullmatch(facts.get(name) or ''):
            raise Hold('Exact source/marker/config hash required')
    if not re.fullmatch('sha256:[0-9a-f]{64}', facts.get('candidate_image_id') or ''):
        raise Hold('Exact immutable candidate image required')
    for name in ('database', 'db_role'):
        if not IDENT.fullmatch(facts.get(name) or ''):
            raise Hold('Exact safe database/role required')
    if type(facts['owner_uid']) is not int or facts['owner_uid'] <= 1 or type(facts['company_id']) is not int or (facts['company_id'] <= 0):
        raise Hold('An ordinary existing owner and exact legal entity are required')
    ip = ipaddress.ip_address(facts['db_ip'])
    if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_unspecified:
        raise Hold('Exact private restored PostgreSQL IPv4 required')
    if facts['runtime_root'] != '/opt/jakh-runtime' or facts['python_executable'] != '/usr/local/bin/python':
        raise Hold('Reviewed R3 canonical runtime required')
    if facts['addons_paths'] != ['/opt/jakh-runtime/vendor/jakh_erp/addons', '/opt/jakh-runtime/addons']:
        raise Hold('Fork-aware serving addon paths differ')
    if facts['data_destination'] != '/var/lib/jakh-odoo' or not facts['company_name'] or (not re.fullmatch('[A-Z]{3}', facts['currency'])):
        raise Hold('Exact retained data/company/currency required')
    aliases = facts['import_aliases']
    if not isinstance(aliases, list) or ['jakh_erp', 'odoo'] not in aliases or any((not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1] or any((not isinstance(name, str) or not re.fullmatch('[A-Za-z_]\\w*(?:\\.[A-Za-z_]\\w*)*', name) for name in pair)) for pair in aliases)):
        raise Hold('Canonical same-object compatibility contract missing')
    if set(facts['required_modules']) != REQUIRED_MODULES:
        raise Hold('Complete expected connected/Designer module set required')
    if not isinstance(facts['owner_login'], str) or not OWNER_LOGIN.fullmatch(facts['owner_login']):
        raise Hold('Owner login fact required')
    if facts['release'] != EXPECTED_RELEASE or facts['candidate_image_id'] == EXPECTED_PARENT_IMAGE or facts['module_versions'] != EXPECTED_MODULE_VERSIONS:
        raise Hold('Exact reviewed maintenance image/version facts required')
    return facts

def parse_config(data, facts):
    config = configparser.ConfigParser(interpolation=None)
    config.read_string(data.decode())
    if config.sections() != ['options']:
        raise Hold('One private native options section required')
    options = config['options']
    expected = {'db_host': 'db', 'db_port': '5432', 'db_user': facts['db_role'], 'db_name': facts['database'], 'dbfilter': '^' + facts['database'] + '$', 'data_dir': facts['data_destination']}
    if any((options.get(key) != value for key, value in expected.items())):
        raise Hold('Private clone database/role/data configuration differs')
    if [v.strip() for v in options['addons_path'].split(',')] != facts['addons_paths'] or options.getboolean('list_db') or options.getint('workers') != 0 or any((k.startswith('smtp') for k in options)) or (len(options.get('db_password', '')) < 32) or (len(options.get('admin_passwd', '')) < 32):
        raise Hold('Reviewed single-company serving configuration differs')
    return options

def owner_membership_ok(row, facts):
    """The retained owner: active internal user with the reviewed login, member of the retained legal entity and of
    the company it works in. Other companies of this customer's database (e.g. the sales
    demonstration company, r3 onwards) may be added; requiring exactly one made every restart
    after a demo load refuse to start (23 October 2026)."""
    if not row or len(row) != 6:
        return False
    active, login, company, share, companies, admin_uid = row
    return active is True and login == facts['owner_login'] and (share is False) and (admin_uid == facts['owner_uid']) and isinstance(companies, list) and (facts['company_id'] in companies) and (company in companies)

def identity_query(cr, facts):
    cr.execute('SELECT host(inet_server_addr()),inet_server_port(),current_database(),current_user,r.rolsuper,r.rolcreatedb,r.rolcreaterole,r.rolinherit,pg_get_userbyid(d.datdba) FROM pg_roles r JOIN pg_database d ON d.datname=current_database() WHERE r.rolname=current_user')
    if cr.fetchone() != (facts['db_ip'], 5432, facts['database'], facts['db_role'], False, False, False, False, facts['db_role']):
        raise Hold('Actual restored database endpoint/owner privileges differ')
    cr.execute('SELECT c.id,c.name,r.name FROM res_company c JOIN res_currency r ON r.id=c.currency_id WHERE c.id=%s', (facts['company_id'],))
    if cr.fetchone() != (facts['company_id'], facts['company_name'], facts['currency']):
        raise Hold('Retained legal entity or currency differs')
    cr.execute("SELECT u.active,u.login,u.company_id,u.share,ARRAY(SELECT cid FROM res_company_users_rel WHERE user_id=u.id ORDER BY cid),(SELECT res_id FROM ir_model_data WHERE module='base' AND name='user_admin' AND model='res.users') FROM res_users u WHERE u.id=%s", (facts['owner_uid'],))
    if not owner_membership_ok(cr.fetchone(), facts):
        raise Hold('Existing ordinary owner/company membership differs')
    cr.execute("WITH RECURSIVE g(id) AS (SELECT gid FROM res_groups_users_rel WHERE uid=%s UNION SELECT r.hid FROM res_groups_implied_rel r JOIN g ON g.id=r.gid) SELECT module||'.'||name FROM ir_model_data WHERE model='res.groups' AND res_id IN(SELECT id FROM g) AND ((module='jakh_core' AND name IN ('group_platform_owner','group_manager')) OR (module='base' AND name='group_system'))", (facts['owner_uid'],))
    if {row[0] for row in cr.fetchall()} != {'jakh_core.group_platform_owner', 'jakh_core.group_manager', 'base.group_system'}:
        raise Hold('Approved owner native roles are absent; no roles granted')
    cr.execute('SELECT name FROM ir_module_module WHERE name=ANY(%s) AND state=%s', (facts['required_modules'], 'installed'))
    if {v[0] for v in cr.fetchall()} != set(facts['required_modules']):
        raise Hold('Expected installed modules differ')
    cr.execute("SELECT name,latest_version FROM ir_module_module WHERE name=ANY(%s) AND state='installed'", (list(facts['module_versions']),))
    if dict(cr.fetchall()) != facts['module_versions']:
        raise Hold('All reviewed addon versions must be installed together')
    cr.execute("SELECT count(*) FROM res_users WHERE login LIKE 'jakh.private.http.%%' OR login LIKE 'control.http.%%' OR login LIKE 'access.http.%%'")
    if cr.fetchone() != (0,):
        raise Hold('An HTTP-only probe user is present in promotion data')

def parent_chain(overlays):
    """The parent runtime's newest source overlays are exactly PARENTS, in order."""
    return isinstance(overlays, list) and len(overlays) >= len(PARENTS) and ([(o.get('release'), o.get('manifest_sha256')) for o in overlays[-len(PARENTS):]] == [(r, m) for r, _, m in PARENTS])

def guard(facts, config_path):
    if os.getuid() != 101 or os.getgid() != 101:
        raise Hold('Application UID/GID101 required')
    if digest(plain(__file__)) != facts['launcher_sha256']:
        raise Hold('Guard source changed')
    marker_data = plain(Path(facts['data_destination']) / '.owner-enrolled')
    if digest(marker_data) != facts['marker_sha256'] or marker_data.strip() != facts['database'].encode():
        raise Hold('Authentic retained enrollment marker differs')
    config = plain(config_path, private=True)
    if digest(config) != facts['config_sha256']:
        raise Hold('Durable private clone configuration changed')
    options = parse_config(config, facts)
    overlay = plain('/opt/jakh-connected-release/release_overlay.json')
    if digest(overlay) != facts['overlay_sha256'] or json.loads(overlay)['base_receipt_sha256'] != facts['base_receipt_sha256']:
        raise Hold('Original runtime base provenance differs')
    source = plain('/opt/jakh-r47-release/runtime-source-receipt.json')
    if digest(source) != facts['source_manifest_sha256']:
        raise Hold('R47 source receipt changed')
    receipt = json.loads(source)
    if receipt['release'] != EXPECTED_RELEASE or receipt['source_commit'] != 'faa5875f70d55f3b2d2008e6e8c11f877a2b787b' or receipt['parent_image_id'] != EXPECTED_PARENT_IMAGE or (receipt['module_versions'] != EXPECTED_MODULE_VERSIONS) or (receipt['module_count'] != 166) or (receipt['customer_host_protection_included'] is not False):
        raise Hold('R47 source identity differs')
    root = Path(facts['runtime_root'])
    raw = plain(root / 'runtime-manifest.json', maximum=16 * 1024 * 1024)
    if digest(raw) != facts['runtime_manifest_sha256'] or digest(raw) != receipt['runtime_manifest_sha256']:
        raise Hold('R47 runtime manifest changed')
    sys.path.insert(0, '/opt/jakh-r47-release')
    from build_framework_fork import verify_runtime
    document, _ = verify_runtime(root)
    if document['normalDemoRelease']['source_commit'] != receipt['source_commit'] or set(document['includedModules']) != REQUIRED_MODULES:
        raise Hold('R47 runtime inventory differs')
    resolved = {v[4][0] for v in socket.getaddrinfo('db', 5432, socket.AF_INET, socket.SOCK_STREAM)}
    if resolved != {facts['db_ip']}:
        raise Hold('Hosts pin does not exclusively select restored PostgreSQL')
    import psycopg2
    connection = psycopg2.connect(host='db', port=5432, dbname=options['db_name'], user=options['db_user'], password=options['db_password'], connect_timeout=10, options='-c statement_timeout=5000')
    try:
        connection.set_session(readonly=True, autocommit=False)
        with connection.cursor() as cr:
            identity_query(cr, facts)
    finally:
        connection.rollback()
        connection.close()
    importlib.import_module('jakh_erp.init')
    for first, second in facts['import_aliases']:
        if importlib.import_module(first) is not importlib.import_module(second):
            raise Hold('Framework alias objects differ')

def entry_script(facts):
    """The runtime's start script, only if it is exactly the reviewed text."""
    path = Path(facts['runtime_root']) / ENTRY_SCRIPT
    if plain(path) != ENTRY_TEXT:
        raise Hold('Runtime start script differs from the reviewed entry point')
    return str(path)

def serve_command(facts, args):
    entry = [entry_script(facts)] if args.workers else ['-m', 'jakh_erp']
    command = [facts['python_executable'], *entry, '-c', args.config, '-d', facts['database'], '--http-interface', '0.0.0.0', '--http-port', '8069', '--proxy-mode', '--workers', str(args.workers), '--max-cron-threads', str(args.cron_threads)]
    if args.workers:
        command += ['--gevent-port', str(EVENTED_PORT), *WORKER_LIMITS]
    return command

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('check', 'serve'))
    parser.add_argument('--facts', required=True)
    parser.add_argument('--facts-sha256', required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--cron-threads', type=int, choices=(0, 1), default=0)
    parser.add_argument('--workers', type=int, choices=WORKER_CHOICES, default=0)
    args = parser.parse_args()
    try:
        data = plain(args.facts, private=True)
        if digest(data) != args.facts_sha256:
            raise Hold('Pinned launcher facts differ')
        facts = validate_facts(json.loads(data))
        guard(facts, args.config)
        print('JAKH_PROMOTION_START_GUARD ' + json.dumps({'verified': True, 'company_id': facts['company_id'], 'cron_threads': args.cron_threads, 'workers': args.workers, 'credential_values_printed': False}), flush=True)
        if args.mode == 'serve':
            os.execv(facts['python_executable'], serve_command(facts, args))
    except Exception as error:
        print('PROMOTION_START_REFUSED ' + (str(error) if isinstance(error, Hold) else type(error).__name__), file=sys.stderr)
        raise SystemExit(2)
if __name__ == '__main__':
    main()
