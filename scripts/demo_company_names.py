"""Permanent fictional names for the public demo's two companies (owner decision, 15 November 2026).

The marked sales demonstration company "JAKH Contracting LLC" becomes "Sandstone Contracting LLC",
and the database's first company (base.main_company) "My Company" becomes "Sandstone Fit-Out LLC".

Demo only and explicit. It runs only on the marked demonstration database (the
jakh_branding.demonstration_database switch and the jakh-sales-demo-v3 manifest), as the normal
platform owner and never as superuser, with no other database client connected. Each of the two
companies must carry its old or its new name; anything else is refused before a change. Only those
two companies change, through the ORM as Settings > Companies does (the company contact follows,
and its contacts' displayed names with it), plus the old name inside their own printed header
texts (company details, tagline, report footer, every language) and the sales demo manifest's
company label. Warehouse names and codes, sequences, document numbers, accounting and project
facts stay: a financial or other-company change refuses the whole step.

R40 (same step, owner decision of 15 November 2026): the companies' warehouses that still carry an
old company name ("My Company", "JAKH Contracting LLC" or the first sales name "JAKH Demo Contracting
LLC", exactly or as "<name> - ...") take the new name. Names only: the warehouse, and the old name
inside its own routes, rules and operation sequence names. Warehouse codes, locations, sequence
prefixes and padding, and so every document number, stay; Odoo's own rename would also rewrite the
sequence prefixes and padding, so the names are updated exactly, as expand_sales_demo does for labels.

Idempotent: once both companies and their warehouses carry their new names and the step is
recorded, it changes nothing. The record is ir.config_parameter jakh.sales_demo.company_names. Default rolls back; the
release controller commits only on its isolated copy and then on the stopped live database.
"""
import json
from unittest.mock import patch

from odoo import api
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL
from seed_construction_demo import offline_only
from seed_connected_demo import require_exclusive_database

KEY = 'jakh.sales_demo.company_names'
MANIFEST = 'jakh.sales_demo.manifest'
SCENARIO = 'jakh-sales-demo-v3'
DEMONSTRATION = 'jakh_branding.demonstration_database'
DECISION = 'Owner decision, 15 November 2026: permanent fictional demo company names'
RENAMES = (
    ('sales_demo', 'JAKH Contracting LLC', 'Sandstone Contracting LLC'),
    ('main_company', 'My Company', 'Sandstone Fit-Out LLC'),
)
# Earlier names the sales company had: its warehouse kept the first one ("JAKH Demo Contracting LLC")
# when expand_sales_demo cleaned the company's own label.
HISTORICAL = (('sales_demo', 'JAKH Demo Contracting LLC', 'Sandstone Contracting LLC'),)
HEADER_FIELDS = ('company_details', 'report_header', 'report_footer')
WAREHOUSE_TABLES = ('stock_warehouse', 'stock_route', 'stock_rule', 'ir_sequence')
FINANCIAL_TABLES = ('account_move', 'account_move_line', 'jakh_project_control_entry')
# Recomputed display columns that may follow a company rename; nothing else may change.
DISPLAY_COLUMNS = {
    'res_company': {'name', 'write_date', 'write_uid', *HEADER_FIELDS},
    'res_partner': {'name', 'complete_name', 'commercial_company_name', 'write_date', 'write_uid'},
    'account_move': {'invoice_partner_display_name', 'write_date', 'write_uid'},
    **{table: {'name', 'write_date', 'write_uid'} for table in WAREHOUSE_TABLES},
}


def renamed(value):
    """The text with each old company name replaced by its new one."""
    for _role, old, new in HISTORICAL + RENAMES:
        value = value.replace(old, new)
    return value


def companies(env):
    """{role: company} for the two companies, from the marked manifest and base.main_company."""
    params = env['ir.config_parameter'].sudo()
    manifest = json.loads(params.get_str(MANIFEST) or '{}')
    if not params.get_bool(DEMONSTRATION) or manifest.get('scenario') != SCENARIO or not manifest.get('company_id'):
        raise UserError('Only the marked public demonstration database may rename its demo companies.')
    Company = env['res.company'].sudo().with_context(active_test=False)
    sales = Company.browse(manifest['company_id']).exists()
    main = env.ref('base.main_company', raise_if_not_found=False)
    if not sales or not main or sales == main:
        raise UserError('The sales demonstration company and the first company must be two existing companies.')
    return {'sales_demo': sales, 'main_company': Company.browse(main.id)}, manifest


def owner_env(env):
    """The normal platform owner, scoped to exactly the two companies (never superuser)."""
    found, _manifest = companies(env)
    owner = env.ref('base.user_admin')
    ids = [found['sales_demo'].id, found['main_company'].id]
    if not set(ids) <= set(owner.company_ids.ids):
        raise UserError('The platform owner must belong to both demo companies.')
    return api.Environment(env.cr, owner.id, {'allowed_company_ids': ids, 'lang': 'en_US', 'tracking_disable': True,
                                              'mail_create_nosubscribe': True, 'mail_notrack': True})


def plan(env):
    """Each company's current and target name; refuses any name that is neither old nor new."""
    found, manifest = companies(env)
    rows = []
    for role, old, new in RENAMES:
        company = found[role]
        if company.name not in (old, new):
            raise UserError('The %s company is named %r; only %r or %r are accepted.' % (role, company.name, old, new))
        clash = env['res.company'].sudo().with_context(active_test=False).search([('name', '=', new), ('id', '!=', company.id)])
        if clash:
            raise UserError('Another company is already named %r.' % new)
        rows.append({'role': role, 'company_id': company.id, 'partner_id': company.partner_id.id,
                     'before': company.name, 'after': new, 'renamed': company.name == old})
    label = manifest.get('company')
    if label not in (RENAMES[0][1], RENAMES[0][2]):
        raise UserError('The sales demo manifest names %r; only %r or %r are accepted.' % (label, RENAMES[0][1], RENAMES[0][2]))
    return rows, manifest


def table_rows(env, table, where=None):
    env.cr.execute("SELECT to_regclass(%s)", (table,))
    if not env.cr.fetchone()[0]:
        return {}
    query = SQL('SELECT id, to_jsonb(t)::text FROM %s t', SQL.identifier(table))
    if where:
        query = SQL('%s WHERE %s', query, where)
    env.cr.execute(SQL('%s ORDER BY id', query))
    return {ident: json.loads(row) for ident, row in env.cr.fetchall()}


def snapshot(env):
    env.flush_all()
    result = {table: table_rows(env, table) for table in (*FINANCIAL_TABLES, 'res_company', 'res_partner', *WAREHOUSE_TABLES)}
    env.cr.execute('SELECT max(id) FROM mail_mail')
    result['mail_mail'] = env.cr.fetchone()[0] or 0
    return result


def compare(before, after, rows):
    """Refuse anything but the renamed display texts of the two companies and their contacts."""
    company_ids = {row['company_id'] for row in rows}
    partner_ids = {row['partner_id'] for row in rows}
    changed = {}
    for table, old_rows in before.items():
        if table == 'mail_mail':
            continue
        new_rows = after[table]
        if set(new_rows) != set(old_rows):
            raise UserError('Rows were added or removed in %s; the rename is refused.' % table)
        allowed = DISPLAY_COLUMNS.get(table, set())
        for ident, old in old_rows.items():
            new = new_rows[ident]
            keys = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
            if not keys:
                continue
            if (not keys <= allowed or (table == 'res_company' and ident not in company_ids)
                    or (table == 'res_partner' and 'name' in keys and ident not in partner_ids)):
                raise UserError('The rename would change %s/%s (%s); it is refused.' % (table, ident, ', '.join(sorted(keys))))
            for key in keys - {'write_date', 'write_uid'}:
                if json.dumps(new.get(key), sort_keys=True) != renamed(json.dumps(old.get(key), sort_keys=True)):
                    raise UserError('%s/%s %s changed beyond the company names; it is refused.' % (table, ident, key))
            changed[table] = changed.get(table, 0) + 1
    if after['mail_mail'] != before['mail_mail']:
        raise UserError('The rename queued mail; it is refused.')
    return changed


def header_texts(company):
    """{field: {language: text}} of the company's printed header texts, as stored."""
    texts = {}
    for field in HEADER_FIELDS:
        if field in company._fields:
            company.env.cr.execute(SQL('SELECT %s FROM res_company WHERE id = %s', SQL.identifier(field), company.id))
            value = company.env.cr.fetchone()[0]
            if value is not None and not isinstance(value, dict):
                raise UserError('Unexpected stored format for the company %s.' % field)
            texts[field] = value or {}
    return texts


def stale_warehouses(env, rows):
    """The two companies' warehouses still named after an old company name: [(warehouse, before, after)]."""
    if 'stock.warehouse' not in env:
        return []
    Warehouse = env['stock.warehouse'].sudo().with_context(active_test=False)
    found = []
    for row in rows:
        olds = [old for role, old, _new in HISTORICAL + RENAMES if role == row['role']]
        for warehouse in Warehouse.search([('company_id', '=', row['company_id'])], order='id'):
            for old in olds:
                if warehouse.name == old or warehouse.name.startswith(old + ' - '):
                    found.append((warehouse, warehouse.name, row['after'] + warehouse.name[len(old):]))
                    break
    return found


def rename_names(env, table, ids, before, after):
    """Replace the warehouse's name (first occurrence) in the name column of these rows, every stored
    language, exactly. Returns how many rows changed."""
    changed = 0
    for ident in ids:
        env.cr.execute(SQL('SELECT name FROM %s WHERE id = %s', SQL.identifier(table), ident))
        value = env.cr.fetchone()[0]
        if isinstance(value, dict):
            new = {lang: text.replace(before, after, 1) if text else text for lang, text in value.items()}
            if new != value:
                env.cr.execute(SQL('UPDATE %s SET name = %s::jsonb WHERE id = %s', SQL.identifier(table), json.dumps(new), ident))
                changed += 1
        elif value and before in value:
            env.cr.execute(SQL('UPDATE %s SET name = %s WHERE id = %s', SQL.identifier(table), value.replace(before, after, 1), ident))
            changed += 1
    return changed


def rename_warehouse(env, warehouse, before, after):
    """Names only: the warehouse and its own routes, rules and operation sequences."""
    Warehouse = env['stock.warehouse'].sudo().with_context(active_test=False)
    if Warehouse.search_count([('company_id', '=', warehouse.company_id.id), ('name', '=', after), ('id', '!=', warehouse.id)]):
        raise UserError('Another warehouse of this company is already named %r.' % after)
    routes = warehouse.route_ids
    Rule = env['stock.rule'].sudo().with_context(active_test=False)
    rules = Rule.search(['|', ('warehouse_id', '=', warehouse.id), ('route_id', 'in', routes.ids)]) | warehouse.mto_pull_id
    sequences = env['stock.picking.type'].sudo().with_context(active_test=False).search(
        [('warehouse_id', '=', warehouse.id)]).sequence_id
    env.flush_all()
    counts = {'warehouse': rename_names(env, 'stock_warehouse', warehouse.ids, before, after),
              'routes': rename_names(env, 'stock_route', routes.ids, before, after),
              'rules': rename_names(env, 'stock_rule', rules.ids, before, after),
              'sequences': rename_names(env, 'ir_sequence', sequences.ids, before, after)}
    for records in (warehouse, routes, rules, sequences):
        records.invalidate_recordset(['name'])
        records.modified(['name'])
    return {'warehouse_id': warehouse.id, 'code': warehouse.code, 'before': before, 'after': after, **counts}


def old_names_left(env, rows):
    """Read-only: what still carries an old name outside the two companies (reported, never changed)."""
    old = [name for _role, name, _new in HISTORICAL + RENAMES]
    partners = [row['partner_id'] for row in rows]
    env.cr.execute('SELECT count(*) FROM res_partner WHERE name = ANY(%s) AND NOT id = ANY(%s)', (old, partners))
    result = {'contacts': env.cr.fetchone()[0], 'warehouses': len(stale_warehouses(env, rows))}
    return result


def run(env, *, commit=False):
    if env.su or not env.user.has_group('jakh_core.group_platform_owner'):
        raise AccessError('Use the normal platform owner; the demo company rename never runs as superuser.')
    params = env['ir.config_parameter'].sudo()
    rows, manifest = plan(env)
    prior = params.get_str(KEY)
    label_new = manifest.get('company') == RENAMES[0][2]
    stale = stale_warehouses(env, rows)
    if prior and not any(row['renamed'] for row in rows) and label_new and not stale:
        record = json.loads(prior)
        return dict(record, already_present=True, left_unchanged=old_names_left(env, rows))
    require_exclusive_database(env)
    installed = dict(env['res.lang'].get_installed())
    before = snapshot(env)
    headers = 0
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        Company = env['res.company']
        for row in rows:
            company = Company.browse(row['company_id'])
            if row['renamed']:
                company.write({'name': row['after']})
            for field, values in header_texts(company).items():
                languages = sorted(lang for lang, text in values.items() if text and renamed(text) != text)
                if not languages:
                    continue
                if not set(languages) <= set(installed):
                    raise UserError('A printed header text names an old company in a language that is not installed.')
                # Exactly the name inside each stored language. A write in one language context can
                # also replace another language's text (15 November 2026, synthetic run), so the
                # stored translations are updated together, as expand_sales_demo does for labels.
                env.flush_all()
                env.cr.execute(SQL('UPDATE res_company SET %s = %s::jsonb WHERE id = %s', SQL.identifier(field),
                                   json.dumps({lang: renamed(text) if text else text for lang, text in values.items()}),
                                   company.id))
                company.invalidate_recordset([field])
                company.modified([field])
                headers += len(languages)
        warehouses = [rename_warehouse(env, *found) for found in stale]
        if not label_new:
            params.set_str(MANIFEST, json.dumps(dict(manifest, company=RENAMES[0][2])))
        changed = compare(before, snapshot(env), rows)
        earlier = json.loads(prior) if prior else {}
        companies_record = [{key: row[key] for key in ('role', 'company_id', 'before', 'after', 'renamed')} for row in rows]
        if earlier.get('companies') and not any(row['renamed'] for row in rows):
            companies_record = earlier['companies']   # the release that renamed them keeps its record
        record = {'schema': 2, 'decision': DECISION, 'stage': 'demo-company-names',
                  'companies': companies_record, 'warehouses': earlier.get('warehouses', []) + warehouses,
                  'header_texts_updated': headers + earlier.get('header_texts_updated', 0),
                  'manifest_label_updated': not label_new or bool(earlier.get('manifest_label_updated')),
                  'changed_rows': changed, 'financial_facts_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(record, sort_keys=True))
        result = dict(record, already_present=False, left_unchanged=old_names_left(env, rows))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: both new names, the manifest label, no old name in their header texts, and a replay
    that changes nothing. The caller rolls back."""
    rows, manifest = plan(env)
    if any(row['renamed'] for row in rows) or manifest.get('company') != RENAMES[0][2]:
        raise UserError('The demo companies do not carry their permanent names yet; verification never renames.')
    record = json.loads(env['ir.config_parameter'].sudo().get_str(KEY) or '{}')
    if record.get('schema') not in (1, 2) or [row['company_id'] for row in record.get('companies', [])] != [row['company_id'] for row in rows]:
        raise UserError('The demo company rename is not recorded.')
    found, _manifest = companies(env)
    for company in found.values():
        for values in header_texts(company).values():
            if any(text and renamed(text) != text for text in values.values()):
                raise UserError('An old demo company name is still in a printed header text.')
    if stale_warehouses(env, rows):
        raise UserError('A demo company warehouse still carries an old company name.')
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The demo company rename replay must change nothing.')
    return {'stage': 'demo-company-names-verification', 'names': {row['role']: row['after'] for row in rows},
            'company_ids': {row['role']: row['company_id'] for row in rows}, 'manifest_label': manifest['company'],
            'recorded': True, 'read_only_transaction': True, 'new_rows_created': 0,
            'warehouses': [{key: row[key] for key in ('warehouse_id', 'code', 'before', 'after')} for row in record.get('warehouses', [])],
            'left_unchanged': replay['left_unchanged'], 'browser_acceptance_completed': False}
