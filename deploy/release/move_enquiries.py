#!/usr/bin/env python3
"""Move the website enquiries from jakh.net's demo database to JAKH's own system
(deploy/CUSTOMER-SETUP-PLAN.md, step 3: the demo split).

Run on the VM as root from the reviewed checkout:
    sudo python3 deploy/release/move_enquiries.py --from demo --to NAME <stage>

Order, so that no enquiry is lost and no visitor sees an error:
  key      the website's intake key check (a SHA-256, never the key) copied from the
           demo database into NAME, before the gateway sends enquiries there
  (then    tenant.py --tenant NAME route: the gateway's internal enquiry listener and
           NAME's address go live together; from here new enquiries land in NAME)
  export   read-only: every enquiry in the demo database to a private file
  import   into NAME through its ERP: each enquiry not already there (by submission
           id), with its status, follow-up date, notes and received time
  verify   read-only: every exported enquiry is in NAME
Receipts and the private export are kept under ~/.jakh-tenants/NAME/. The demo
database keeps its copy; remove nothing until the owner has checked NAME.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FIELDS = ('submission_id', 'kind', 'name', 'email', 'company', 'phone', 'role', 'company_size', 'contact_topic',
          'message', 'language', 'received_at', 'state', 'follow_up_date', 'notes')
KEY_PARAMETER = 'jakh_branding.enquiry_intake_key_sha256'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tenant = load('jakh_tenant_for_enquiries', HERE / 'tenant.py')
release, records = tenant.release, tenant.records
Stop, require = release.Stop, release.require
SOURCE_RECORD = TARGET_RECORD = ROOT = None


def select(source, target):
    global SOURCE_RECORD, TARGET_RECORD, ROOT
    try:
        records.load_all()
        SOURCE_RECORD, TARGET_RECORD = records.load(source), records.load(target)
    except records.RecordError as error:
        raise Stop('Tenant records: %s' % error)
    require(SOURCE_RECORD['host'] == TARGET_RECORD['host'], 'Both systems must be on this host')
    require(SOURCE_RECORD['website_container'], 'The source system has no website sending enquiries')
    require(not TARGET_RECORD['adopted'], 'Enquiries move to a system created by tenant.py')
    require(TARGET_RECORD['website_enquiries'], "%s's record does not receive the website enquiries" % target)
    tenant.select(target)
    ROOT = tenant.ROOT
    require(ROOT.is_dir() and (ROOT / 'serve.receipt.json').is_file(), '%s is not set up and serving yet' % target)


def source_sql(query):
    user = dict(item.split('=', 1) for item in release.inspect(SOURCE_RECORD['db_container'])['Config']['Env'])['POSTGRES_USER']
    return release.out('docker', 'exec', SOURCE_RECORD['db_container'], 'psql', '-U', user, '-d', SOURCE_RECORD['database'],
                       '-At', '-v', 'ON_ERROR_STOP=1', '-c', query)


def target_shell(script):
    """A script in the target system's running ERP (its own launcher-checked container)."""
    app = json.loads((ROOT / 'state.json').read_text())['app']
    result = release.run('docker', 'exec', '-i', '--user', '101:101', app, 'python', '-B', '-m', 'jakh_erp', 'shell',
                         '-c', release.CONTROL + '/clone.conf', '-d', TARGET_RECORD['database'], '--no-http',
                         input=script.encode(), check=False, timeout=900)
    text = ((result.stdout or b'') + (result.stderr or b'')).decode(errors='replace')
    lines = [line for line in text.splitlines() if line.startswith('MOVE_RESULT ')]
    require(result.returncode == 0 and lines, 'The script in %s failed (exit %s)' % (app, result.returncode))
    return json.loads(lines[-1][len('MOVE_RESULT '):])


def stage_key(_args):
    digest = source_sql("select value from ir_config_parameter where key = '%s'" % KEY_PARAMETER)
    require(len(digest) == 64 and all(c in '0123456789abcdef' for c in digest), 'The demo database has no intake key check')
    result = target_shell("import json\nenv['ir.config_parameter'].sudo().set_str(%r, %r)\nenv.cr.commit()\n"
                          "print('MOVE_RESULT ' + json.dumps({'set': True}))\n" % (KEY_PARAMETER, digest))
    release.report(tenant.receipt('enquiries-key', {'from': SOURCE_RECORD['name'], 'key_check_copied': result['set'],
                                                    'key_check_sha256_prefix': digest[:8]}))


def stage_export(_args):
    tenant.read_receipt('route')
    # Dates as Odoo writes them ('YYYY-MM-DD HH:MM:SS', UTC), not PostgreSQL's ISO 'T' form.
    columns = ', '.join("to_char(received_at, 'YYYY-MM-DD HH24:MI:SS') as received_at" if name == 'received_at' else
                        "to_char(follow_up_date, 'YYYY-MM-DD') as follow_up_date" if name == 'follow_up_date' else name
                        for name in FIELDS)
    text = source_sql("select coalesce(json_agg(row_to_json(e) order by e.submission_id), '[]') from "
                      "(select %s from jakh_website_enquiry) e" % columns)
    rows = json.loads(text)
    require(all(set(row) == set(FIELDS) and row['submission_id'] for row in rows), 'Unexpected enquiry rows')
    path = ROOT / 'enquiries-export.private.json'
    path.write_text(json.dumps(rows, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    release.report(tenant.receipt('enquiries-export', {'from': SOURCE_RECORD['name'], 'enquiries': len(rows),
                                                       'sha256': release.file_sha(path)}))


IMPORT_SCRIPT = '''
import json
rows = json.loads(%r)
Enquiry = env['jakh.website.enquiry'].sudo().with_context(tracking_disable=True, mail_create_nolog=True, mail_notrack=True)
existing = set(Enquiry.search([]).mapped('submission_id'))
created = 0
for row in rows:
    if row['submission_id'] in existing:
        continue
    values = {key: value for key, value in row.items() if value is not None}
    Enquiry.create(values)
    created += 1
env.cr.commit()
print('MOVE_RESULT ' + json.dumps({'created': created, 'skipped': len(rows) - created, 'total': Enquiry.search_count([])}))
'''


def stage_import(_args):
    exported = tenant.read_receipt('enquiries-export')
    path = ROOT / 'enquiries-export.private.json'
    require(release.file_sha(path) == exported['sha256'], 'The export changed after it was taken')
    rows = json.loads(path.read_text())
    result = target_shell(IMPORT_SCRIPT % json.dumps(rows))
    release.report(tenant.receipt('enquiries-import', {'to': TARGET_RECORD['name'], **result}))


def stage_verify(_args):
    tenant.read_receipt('enquiries-import')
    rows = json.loads((ROOT / 'enquiries-export.private.json').read_text())
    wanted = sorted(row['submission_id'] for row in rows)
    result = target_shell("import json\nids = set(env['jakh.website.enquiry'].sudo().search([]).mapped('submission_id'))\n"
                          "wanted = %r\nprint('MOVE_RESULT ' + json.dumps({'missing': [i for i in wanted if i not in ids], "
                          "'total': len(ids)}))\n" % wanted)
    require(not result['missing'], '%d exported enquiries are missing in %s' % (len(result['missing']), TARGET_RECORD['name']))
    release.report(tenant.receipt('enquiries-verify', {'exported': len(wanted), 'in_target': result['total'], 'missing': 0}))


STAGES = {'key': stage_key, 'export': stage_export, 'import': stage_import, 'verify': stage_verify}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--from', dest='source', required=True, help='the system the enquiries leave (jakh.net: demo)')
    parser.add_argument('--to', dest='target', required=True, help="JAKH's own system (deploy/tenants/<name>.json)")
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    try:
        select(args.source, args.target)
        STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
