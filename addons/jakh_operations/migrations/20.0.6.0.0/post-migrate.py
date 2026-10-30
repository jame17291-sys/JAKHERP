"""Cost control by cost type (30 October 2026).

1. Every WBS line with a budget and no budget lines gets one line of its cost code's type for
   its whole budget, so the breakdown adds up from day one. Nothing else changes.
2. Existing cost facts get the cost type of their source document. The ledger stays append-only:
   only the new, empty column is filled.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Wbs = env['jakh.wbs'].with_context(active_test=False)
    values = []
    for wbs in Wbs.search([('budget_line_ids', '=', False), ('budget_amount', '>', 0)]):
        values.append({'wbs_id': wbs.id, 'sequence': 10, 'cost_type': wbs._jakh_cost_type_of(wbs.cost_code_id),
                       'name': wbs.name, 'cost_code_id': wbs.cost_code_id.id, 'amount': wbs.budget_amount, 'source': 'upgrade'})
    if values:
        env['jakh.wbs.budget.line'].with_context(jakh_budget_line_system=True).create(values)
    cost_facts = "('commitment', 'receipt', 'actual_cost', 'variation_cost')"
    cr.execute(f"""UPDATE jakh_project_control_entry SET cost_type = 'subcontract'
                   WHERE cost_type IS NULL AND entry_type IN {cost_facts}
                     AND (source_model LIKE 'jakh.subcontract.%%' OR source_model = 'jakh.project.variation')""")
    cr.execute(f"""UPDATE jakh_project_control_entry e SET cost_type = CASE f.actual_type WHEN 'plant' THEN 'equipment' ELSE 'labour' END
                   FROM jakh_project_actual_feed f
                   WHERE e.cost_type IS NULL AND e.entry_type IN {cost_facts} AND e.source_model = 'jakh.project.actual.feed' AND e.source_id = f.id""")
    cr.execute(f"""UPDATE jakh_project_control_entry e SET cost_type = l.cost_type
                   FROM jakh_purchase_request_cost c JOIN jakh_purchase_request_line l ON l.id = c.line_id
                   WHERE e.cost_type IS NULL AND e.entry_type IN {cost_facts} AND e.source_model = 'jakh.purchase.request.cost' AND e.source_id = c.id""")
    for table, model in (('stock_move', 'stock.move'), ('account_move_line', 'account.move.line')):
        cr.execute(f"""UPDATE jakh_project_control_entry e SET cost_type = pol.jakh_cost_type
                       FROM {table} src JOIN purchase_order_line pol ON pol.id = src.purchase_line_id
                       WHERE e.cost_type IS NULL AND e.entry_type IN {cost_facts} AND e.source_model = %s AND e.source_id = src.id""", [model])
    cr.execute(f"""UPDATE jakh_project_control_entry SET cost_type = 'material'
                   WHERE cost_type IS NULL AND entry_type IN {cost_facts} AND source_model = 'stock.move'""")
