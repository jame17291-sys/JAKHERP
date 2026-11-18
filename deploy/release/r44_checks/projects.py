"""R44 acceptance, feature "projects": red problem numbers and the NetSuite-style project dashboards.

Read-only. Run in the release's ERP shell after the upgrade with a superuser ``env``, ``json`` and ``api`` in scope
(the controller composes it). For the demonstration company's active projects (every company without a
demonstration manifest) it computes each project's figures twice: through the screens' own data methods (the
dashboard portfolio, the Projects card and strip, the project page) and directly from the project-control ledger,
contract lines and WBS budgets with grouped reads. The two must agree; the red set must equal what the shared rules
derive from the ledger figures (nothing is hard-coded); the menu and its window action are unchanged; a user without
Financial Data sees no figure and no red number; labels exist in English and Arabic. Nothing is written; the
transaction is rolled back at the end. It does not depend on R44's own demonstration data.
"""

CHECK = r'''
from odoo.addons.jakh_operations.models import project_health as r44proj_rules
from odoo.tools.translate import code_translations as r44proj_code
r44proj_fields = __import__('odoo').fields
r44proj_manifest = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
r44proj_companies = (env['res.company'].browse(r44proj_manifest['company_id']).exists() if r44proj_manifest.get('company_id')
                     else env['res.company'].search([]))
assert r44proj_companies, 'R44 projects: no company to check'
r44proj_admin = env.ref('base.user_admin')
r44proj_menu = env.ref('jakh_core.menu_projects')
r44proj_action = env.ref('jakh_core.action_projects')
assert r44proj_menu.action == r44proj_action, 'R44 projects: My Work > Projects must keep its window action'
assert r44proj_action.res_model == 'project.project' and r44proj_action.view_mode == 'kanban,list,form', 'R44 projects: the native list and form stay available'
assert 'search_default_jakh_delivery' in (r44proj_action.context or ''), 'R44 projects: delivery projects are the default filter'
assert r44proj_action.view_ids.filtered(lambda v: v.view_mode == 'kanban').view_id == env.ref('jakh_operations.project_overview_kanban'), 'R44 projects: the overview kanban'
r44proj_result = {'companies': [], 'red': [], 'statuses': {}, 'cards_checked': 0, 'pages_checked': 0, 'strip_checked': 0}

def r44proj_close(a, b, label):
    assert (a is None and b is None) or (a is not None and b is not None and abs(a - b) < 0.01), 'R44 projects: %s differs (%r, %r)' % (label, a, b)

for r44proj_company in r44proj_companies:
    env.invalidate_all()
    r44proj_env = api.Environment(env.cr, r44proj_admin.id, {'allowed_company_ids': r44proj_company.ids, 'lang': 'en_US'})
    r44proj_today = r44proj_fields.Date.context_today(r44proj_env['res.users'])
    r44proj_projects = r44proj_env['project.project'].search([('company_id', '=', r44proj_company.id), ('active', '=', True)], order='name,id')
    if not r44proj_projects:
        continue
    # Way 1: the ledger, contract lines and WBS budgets, grouped (an independent path from the screens).
    r44proj_entries = env['jakh.project.control.entry'].sudo()._read_group(
        [('project_id', 'in', r44proj_projects.ids), ('date', '<=', r44proj_today),
         ('entry_type', 'in', ['budget_revision', 'commitment', 'actual_cost', 'variation_revenue', 'certified_revenue', 'billed_revenue'])],
        ['project_id', 'entry_type'], ['amount:sum'])
    r44proj_ledger = {}
    for r44proj_project, r44proj_kind, r44proj_amount in r44proj_entries:
        r44proj_ledger.setdefault(r44proj_project.id, {})[r44proj_kind] = r44proj_amount or 0.0
    r44proj_budget = dict(env['jakh.wbs'].sudo()._read_group([('project_id', 'in', r44proj_projects.ids)], ['project_id'], ['budget_amount:sum']))
    r44proj_lines = env['jakh.project.contract.line'].sudo().search([('contract_id.project_id', 'in', r44proj_projects.ids),
                                                                     ('contract_id.state', 'in', ['active', 'closed'])])
    r44proj_contract = {}
    for r44proj_line in r44proj_lines:
        r44proj_key = r44proj_line.contract_id.project_id.id
        r44proj_contract[r44proj_key] = r44proj_contract.get(r44proj_key, 0.0) + r44proj_line.quantity * r44proj_line.unit_price
    # Way 2: the screens' own data, as the administrator in that company.
    r44proj_portfolio = r44proj_env['jakh.construction.control'].get_portfolio(project_limit=50)
    r44proj_rows = {row['id']: row for section in r44proj_portfolio if section['company_id'] == r44proj_company.id for row in section['projects']}
    r44proj_cvr = r44proj_env['jakh.project.control.report']._calculation_rows_many(r44proj_projects, r44proj_today)
    r44proj_strip = r44proj_env['project.project'].get_jakh_overview_summary([('id', 'in', r44proj_projects.ids)])
    r44proj_tiles = {tile['key']: tile['value'] for group in r44proj_strip['currencies'] for tile in group['tiles']}
    r44proj_sum = {'contract_value': 0.0, 'committed': 0.0, 'billed': 0.0, 'at_risk': 0}
    for r44proj_project in r44proj_projects:
        r44proj_l = r44proj_ledger.get(r44proj_project.id, {})
        r44proj_rows_cvr = r44proj_cvr[r44proj_project.id]
        r44proj_revised_budget = (r44proj_budget.get(r44proj_project) or 0.0) + r44proj_l.get('budget_revision', 0.0)
        r44proj_revenue = r44proj_contract.get(r44proj_project.id, 0.0) + r44proj_l.get('variation_revenue', 0.0)
        r44proj_forecast = sum(row['forecast_final_cost'] for row in r44proj_rows_cvr)
        r44proj_row = r44proj_rows.get(r44proj_project.id)
        assert r44proj_row, 'R44 projects: %s missing from the dashboard portfolio' % r44proj_project.name
        r44proj_close(r44proj_row['revised_budget'], r44proj_revised_budget, 'revised budget of %s' % r44proj_project.name)
        r44proj_close(r44proj_row['revised_revenue'], r44proj_revenue, 'contract value of %s' % r44proj_project.name)
        r44proj_close(r44proj_row['actual_cost'], r44proj_l.get('actual_cost', 0.0), 'actual cost of %s' % r44proj_project.name)
        r44proj_close(r44proj_row['forecast_final_cost'], r44proj_forecast, 'forecast of %s' % r44proj_project.name)
        r44proj_close(r44proj_row['forecast_margin'], r44proj_revenue - r44proj_forecast, 'margin of %s' % r44proj_project.name)
        r44proj_actual = r44proj_l.get('actual_cost', 0.0)
        r44proj_earned = sum(row['earned_value'] for row in r44proj_rows_cvr)
        r44proj_planned = sum(row['planned_value'] for row in r44proj_rows_cvr)
        r44proj_cpi = r44proj_earned / r44proj_actual if r44proj_actual > 0 else None
        r44proj_spi = r44proj_earned / r44proj_planned if r44proj_planned > 0 else None
        r44proj_close(r44proj_row['cost_performance_index'], r44proj_cpi, 'CPI of %s' % r44proj_project.name)
        r44proj_close(r44proj_row['schedule_performance_index'], r44proj_spi, 'SPI of %s' % r44proj_project.name)
        r44proj_financial = r44proj_l.get('certified_revenue', 0.0) * 100 / r44proj_revenue if r44proj_revenue > 0 else None
        r44proj_close(r44proj_row['financial_percent'], r44proj_financial, 'certified progress of %s' % r44proj_project.name)
        # The red set: the rules on the ledger figures, against what the dashboard shows.
        r44proj_figures = {'revised_budget': r44proj_revised_budget, 'forecast_final_cost': r44proj_forecast, 'actual_cost': r44proj_actual,
                           'revised_revenue': r44proj_revenue, 'forecast_margin': r44proj_revenue - r44proj_forecast,
                           'cost_performance_index': r44proj_cpi, 'schedule_performance_index': r44proj_spi,
                           'physical_percent': r44proj_row['physical_percent'], 'financial_percent': r44proj_financial}
        r44proj_expected = set(r44proj_rules.evaluate(r44proj_figures))
        assert set(r44proj_row['health']['rules']) == r44proj_expected, 'R44 projects: red rules of %s are %s, the rules give %s' % (
            r44proj_project.name, r44proj_row['health']['rules'], sorted(r44proj_expected))
        assert 'name' not in r44proj_row['health']['problems'], 'R44 projects: a project name is never red'
        for r44proj_figure, r44proj_problem in sorted(r44proj_row['health']['problems'].items()):
            assert r44proj_problem['reason'] and r44proj_problem['target'] in ('cvr_lines', 'cvr', 'certificates'), 'R44 projects: a red number needs a reason and a target'
            r44proj_result['red'].append('%s | %s | %s' % (r44proj_project.name, r44proj_figure, r44proj_problem['rule']))
        r44proj_status = r44proj_rules.status_of(r44proj_figures)
        assert r44proj_row['health']['status'] == r44proj_status, 'R44 projects: status of %s' % r44proj_project.name
        r44proj_result['statuses'][r44proj_status] = r44proj_result['statuses'].get(r44proj_status, 0) + 1
        # The card shows the same figures and the same red numbers.
        r44proj_card = r44proj_project.jakh_overview_card
        assert r44proj_card['figures'], 'R44 projects: the administrator sees the card figures of %s' % r44proj_project.name
        r44proj_close(r44proj_card['contract_value'], r44proj_revenue, 'card contract value of %s' % r44proj_project.name)
        r44proj_close(r44proj_card['forecast_margin'], r44proj_revenue - r44proj_forecast, 'card margin of %s' % r44proj_project.name)
        assert r44proj_card['health']['problems'] == r44proj_row['health']['problems'], 'R44 projects: card and dashboard red numbers of %s' % r44proj_project.name
        r44proj_result['cards_checked'] += 1
        if r44proj_card['health']['status'] in ('at_risk', 'over_budget'):
            r44proj_sum['at_risk'] += 1
        r44proj_sum['contract_value'] += r44proj_revenue
        r44proj_sum['committed'] += r44proj_l.get('commitment', 0.0)
        r44proj_sum['billed'] += r44proj_l.get('billed_revenue', 0.0)
        # The project page: its tiles, cost types and WIP rows reconcile to the CVR and the ledger.
        if r44proj_rows_cvr:
            r44proj_page = r44proj_project.get_jakh_project_workspace()['page']
            r44proj_tile = {tile['key']: tile['value'] for tile in r44proj_page['status_tiles']}
            r44proj_close(r44proj_tile['revised_revenue'], r44proj_revenue, 'page contract value of %s' % r44proj_project.name)
            r44proj_close(r44proj_tile['commitments'], r44proj_l.get('commitment', 0.0), 'page committed cost of %s' % r44proj_project.name)
            r44proj_bill = {tile['key']: tile['value'] for tile in r44proj_page['billing_tiles']}
            r44proj_close(r44proj_bill['certified_revenue'], r44proj_l.get('certified_revenue', 0.0), 'page certified of %s' % r44proj_project.name)
            r44proj_close(r44proj_bill['billed_revenue'], r44proj_l.get('billed_revenue', 0.0), 'page billed of %s' % r44proj_project.name)
            if r44proj_page['cost_types'] is not None:
                r44proj_close(r44proj_page['cost_types']['total'], r44proj_actual, 'page cost types of %s' % r44proj_project.name)
            r44proj_close(sum(row['revised_budget'] for row in r44proj_page['wip']), r44proj_revised_budget, 'page WIP budget of %s' % r44proj_project.name)
            r44proj_close(sum(row['forecast_final_cost'] for row in r44proj_page['wip']), r44proj_forecast, 'page WIP forecast of %s' % r44proj_project.name)
            assert r44proj_page['headline']['cost'] == ('over' if 'overrun' in r44proj_expected else 'no_budget' if r44proj_revised_budget <= 0 else 'within'), \
                'R44 projects: headline of %s' % r44proj_project.name
            r44proj_result['pages_checked'] += 1
    r44proj_close(r44proj_tiles.get('contract_value', 0.0), r44proj_sum['contract_value'], 'strip contract value')
    r44proj_close(r44proj_tiles.get('committed', 0.0), r44proj_sum['committed'], 'strip committed cost')
    r44proj_close(r44proj_tiles.get('billed', 0.0), r44proj_sum['billed'], 'strip billed to date')
    assert r44proj_tiles.get('at_risk', 0) == r44proj_sum['at_risk'], 'R44 projects: strip projects at risk'
    r44proj_result['strip_checked'] += 1
    r44proj_result['companies'].append(r44proj_company.name)
    # Least privilege: a user of this company without Financial Data reads cards without figures or red numbers.
    r44proj_plain = env['res.users'].search([('share', '=', False), ('active', '=', True), ('company_ids', 'in', r44proj_company.ids)],
                                             order='id').filtered(lambda r44proj_user: not r44proj_user.has_group('jakh_core.group_financial'))[:1]
    if r44proj_plain:
        env.invalidate_all()
        r44proj_plain_env = api.Environment(env.cr, r44proj_plain.id, {'allowed_company_ids': r44proj_company.ids})
        for r44proj_card in r44proj_plain_env['project.project'].search([('company_id', '=', r44proj_company.id)], limit=20).mapped('jakh_overview_card'):
            assert not r44proj_card['figures'] and 'health' not in r44proj_card, 'R44 projects: figures shown without Financial Data access'
        r44proj_result['least_privilege_user'] = 'checked'
# English and Arabic labels: the rules' reasons, the status chips and the screens' own words.
r44proj_ar = api.Environment(env.cr, r44proj_admin.id, {'lang': 'ar_001'})
r44proj_reason = r44proj_rules.reason(r44proj_ar, 'spi', {'value': 0.82}, r44proj_companies[0].currency_id)
r44proj_chip = r44proj_rules.status_label(r44proj_ar, 'over_budget')
assert any('؀' <= char <= 'ۿ' for char in r44proj_reason + r44proj_chip), 'R44 projects: Arabic reasons and chips'
assert r44proj_rules.status_label(env(context={'lang': 'en_US'}), 'over_budget') == 'Over budget', 'R44 projects: English chip'

def r44proj_web(module):
    # The web client's own Arabic catalogue of a module: {"messages": ({"id": msgid, "string": msgstr}, ...)}.
    return {row['id']: row['string'] for row in r44proj_code.get_web_translations(module, 'ar_001')['messages']}

r44proj_core, r44proj_ops = r44proj_web('jakh_core'), r44proj_web('jakh_operations')
for r44proj_term in ('Needs attention today', 'Contract health', 'Open bids', 'Bid pipeline by stage', 'Contract outlook'):
    assert r44proj_core.get(r44proj_term), 'R44 projects: Arabic for dashboard label %r' % r44proj_term
for r44proj_term in ('Project status', 'Quick links', 'Progress billing by BOQ line', 'Work in progress by WBS', 'Revised contract value'):
    assert r44proj_ops.get(r44proj_term), 'R44 projects: Arabic for project page label %r' % r44proj_term
r44proj_search = env['project.project'].with_context(lang='ar_001').get_view(env.ref('project.view_project_project_filter').id, 'search')['arch']
assert 'Delivery projects' not in r44proj_search and 'jakh_delivery' in r44proj_search, 'R44 projects: Arabic delivery filter'
r44proj_result['red'] = sorted(r44proj_result['red'])
r44proj_result['certification_lag_points'] = r44proj_rules.CERTIFICATION_LAG_POINTS
r44_projects = r44proj_result
env.cr.rollback()
'''
