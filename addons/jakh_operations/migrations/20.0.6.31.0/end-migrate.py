"""Charge the project account when stock is used (29 December 2026).

Until now a supplier's bill for stocked material named the project, and the issue to site did not. The two are swapped
on what is posted already, so that material billed before the upgrade and issued after it is charged once. Only the
project account of these journal items changes: no amount, account, date or project cost entry does.
"""
from odoo import SUPERUSER_ID, api
from odoo.addons.jakh_operations.models.actual_workflow import _ACTUAL_POSTING
from odoo.addons.jakh_operations.models.material_matching import _BILL_POST
from odoo.addons.jakh_operations.models.material_workflow import _MATERIAL_POST


def migrate(cr, version):
    # Posted bills are protected. This correction of the project account alone passes, as when they were posted.
    env = api.Environment(cr, SUPERUSER_ID, {'_jakh_material_bill_post': _BILL_POST, '_jakh_material_posting': _MATERIAL_POST,
                                             '_jakh_actual_posting': _ACTUAL_POSTING, 'tracking_disable': True})
    bills = env['account.move.line'].search([
        ('move_type', 'in', ('in_invoice', 'in_refund')), ('display_type', '=', 'product'), ('parent_state', '!=', 'cancel'),
        ('product_id.is_storable', '=', True), ('analytic_distribution', '!=', False)]).move_id
    for company, moves in bills.grouped('company_id').items():
        moves.with_company(company)._jakh_bill_stock_as_stock()

    # What project control charged for stock is what the project account takes, line by line.
    facts = env['jakh.project.control.entry'].search([
        ('entry_type', '=', 'actual_cost'), ('source_model', 'in', ('stock.move', 'jakh.returnable.writeoff')),
        ('account_move_line_id', '!=', False)])
    for project, rows in facts.grouped('project_id').items():
        lines = rows.account_move_line_id.filtered(lambda line: not line.analytic_distribution)
        if project.account_id and lines:
            lines.analytic_distribution = {str(project.account_id.id): 100}
