"""Earlier versions charged the project's analytic account while units were still being made, and the journals of
production and scrap did not name their movements. Name them, and charge the project where the cost reached it."""
from odoo import SUPERUSER_ID, api
from odoo.addons.jakh_manufacturing.cost import movements
from odoo.addons.jakh_operations.models.material_matching import _BILL_POST
from odoo.addons.jakh_operations.models.material_workflow import _MATERIAL_POST
from odoo.tools import SQL


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.flush_all()
    cr.execute(SQL('SELECT DISTINCT move_id, kind, side FROM (%s) entry', movements()))
    kinds = {move: (kind, side) for move, kind, side in cr.fetchall()}
    moves = env['stock.move'].browse(kinds)

    # Odoo writes two items for each movement, in one journal for many movements.
    for journal in moves.account_move_id:
        loose = journal.line_ids.filtered(lambda line: not line.stock_move_id and line.product_id).sorted('id')
        for product, lines in loose.grouped('product_id').items():
            pairs = [lines[index:index + 2] for index in range(0, len(lines), 2)]
            waiting = [move for move in moves.sorted('id') if move.account_move_id == journal and move.product_id == product]
            if len(pairs) != len(waiting) or any(abs(sum(pair.mapped('balance'))) > 0.005 for pair in pairs):
                continue  # The cost check shows these for review.
            exact = []
            for move in waiting:
                pair = next((pair for pair in pairs if abs(sum(pair.mapped('debit')) - abs(move.value)) < 0.005), None)
                if pair:
                    pairs.remove(pair)
                    exact.append((move, pair))
            left = [move for move in waiting if move not in [row[0] for row in exact]]
            for move, pair in exact + list(zip(left, pairs)):
                cr.execute('UPDATE account_move_line SET stock_move_id = %s WHERE id IN %s', [move.id, tuple(pair.ids)])
    env.invalidate_all()

    orders = env['jakh.fabrication.release'].with_context(active_test=False).search([]).production_id.production_group_id.production_ids
    (orders.move_raw_ids.analytic_account_line_ids | orders.workorder_ids.mo_analytic_account_line_ids).unlink()

    for move in moves.filtered(lambda move: kinds[move.id][0] == 6):
        project = move.jakh_material_request_id.project_id.account_id
        lines = move.account_move_id.line_ids.filtered(lambda line, move=move: line.stock_move_id == move and not line.analytic_distribution)
        expense = lines.filtered(lambda line, side=kinds[move.id][1]: line.balance * side > 0)
        if project and expense and len(lines) == 2:
            expense.with_context(_jakh_material_posting=_MATERIAL_POST).analytic_distribution = {str(project.id): 100}

    bills = env['account.move.line'].search([('purchase_line_id.jakh_request_line_id', '!=', False), ('analytic_distribution', '!=', False),
                                             ('product_id.is_storable', '=', True)])
    stocked = bills.filtered(lambda line: line.product_id.valuation == 'real_time'
                             and line.purchase_line_id.jakh_request_line_id.request_id._for_fabrication())
    if stocked:
        stocked.with_context(_jakh_material_bill_post=_BILL_POST).analytic_distribution = False
