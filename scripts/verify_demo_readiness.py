"""Read-only replay check for the seven saved offline demo phases.

Metadata counts and financial hashes only. This is not a browser/transaction
coverage certificate. Never creates missing samples or writes a new marker.
"""
import json
from odoo import api
from odoo.exceptions import UserError
from odoo.tools import SQL
from complete_demo_showcase import financial_hashes
from extend_demo_readiness import KEY, PORTAL_KEY, PRESENTATION_KEY, SUPPORT_KEY, FINANCE_KEY, OPERATIONS_KEY, REVIEW_KEY, run, run_portals, run_presentations, run_supporting, run_finance, run_operations, run_reviews


def verify(env):
    env.cr.execute('SET TRANSACTION READ ONLY')
    params = env['ir.config_parameter'].sudo()
    manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
    company = manifest.get('company_id')
    if not company:
        raise UserError('Retained sales demo required.')
    owner = api.Environment(env.cr, env.ref('base.user_admin').id, {
        'allowed_company_ids': [company], 'lang': 'en_US'})
    records = {}
    for key in (KEY, PORTAL_KEY, PRESENTATION_KEY, SUPPORT_KEY, FINANCE_KEY, OPERATIONS_KEY, REVIEW_KEY):
        saved = json.loads(params.get_str(key) or '{}')
        if not saved.get('records'):
            raise UserError('A saved demo phase is missing; verification never seeds it.')
        records.update(saved['records'])

    def counts():
        result = {}
        for model in sorted({row['model'] for row in records.values()}):
            env.cr.execute(SQL('SELECT count(*) FROM %s', SQL.identifier(env[model]._table)))
            result[model] = env.cr.fetchone()[0]
        return result

    before, facts = counts(), financial_hashes(owner)
    for operation in (run, run_portals, run_presentations, run_supporting, run_finance, run_operations, run_reviews):
        result = operation(owner)
        if result.get('already_present') is not True:
            raise UserError('An existing phase was not recognised; replay is refused.')
    if before != counts() or facts != financial_hashes(owner):
        raise UserError('Replay changed row counts or financial facts.')
    return {'stage': 'demo-readiness-replay-verification', 'phases': 7,
            'record_groups': len(records), 'models_checked': len(before),
            'new_rows_created': 0, 'financial_facts_unchanged': True,
            'read_only_transaction': True, 'business_values_printed': False,
            'browser_acceptance_completed': False}


if __name__ == '__main__':
    print('DEMO_REPLAY_JSON:' + json.dumps(verify(env), sort_keys=True))
    env.cr.rollback()
