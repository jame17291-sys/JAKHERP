"""How long everyday steps take as fabrication history grows. Runs on the disposable local clone ``mfg_run_load``.

It makes real batches through the workflow, adds unrelated stock history of the same shape, and times each screen and
step for a named role. Times are from one process on the local computer, without a browser or a network.
SPEED_BATCHES and SPEED_NOISE set the size.
"""
import json
import os
import sys
import time
from pathlib import Path

import odoo.addons.jakh_manufacturing as addon

sys.path.insert(0, str(Path(addon.__path__[0]).resolve().parents[1] / 'scripts'))
from fabrication_race_harness import prepare  # noqa: E402

from odoo import Command, fields  # noqa: E402
from odoo.tests import Form  # noqa: E402
from odoo.addons.jakh_manufacturing.tests.test_notice import NoticeCase  # noqa: E402

BATCHES, NOISE = int(os.environ.get('SPEED_BATCHES', 40)), int(os.environ.get('SPEED_NOISE', 100000))
NoticeCase.time_passes = lambda self, minutes=1: None  # Only cost replay needs it.
case = prepare(env, NoticeCase)  # noqa: F821
env = case.env
found = {}


def clock(name, action, size):
    env.flush_all()
    env.invalidate_all()
    asked, began = env.cr.sql_log_count, time.monotonic()
    result = action()
    env.flush_all()
    found.setdefault(name, []).append((size, round(time.monotonic() - began, 3), env.cr.sql_log_count - asked))
    return result


def full(index, size, site=False):
    """One batch from request to release, in three lots. Returns its lots."""
    batch = case.new_batch('Tower %s' % index, 6)
    case.work_on(batch)
    batch.action_submit()
    clock('approve a batch', case.approved.action_approve, size)
    case.work_on(batch)
    case.buy(case.profile, 12, 30, lot=env['stock.lot'].create(dict(name='HEAT-L%s' % index, product_id=case.profile.id)))
    case.buy(case.fitting, 6, 10)
    case.order.action_assign()
    case.checker.check_reference = 'IN-%s' % index
    clock('confirm component inspection', case.checker.action_check, size)
    case.evidence(case.checker, 'MX-%s' % index)
    order, lots = case.order, env['stock.lot']
    for part in range(3):
        lot = case.new_lot('L%s-%s' % (index, part))
        lots |= lot
        order.action_assign()
        order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=2))
        order._set_qty_producing()
        for work in order.workorder_ids.with_user(case.operator):
            work.duration = 20
            work.button_finish()
        action = clock('complete an order', order.button_mark_done, size)
        if part < 2:
            env[action['res_model']].with_user(case.approver).with_context(**action['context']).create({}).action_backorder()
            order = order.production_group_id.production_ids.filtered(lambda row: row.state != 'done')
    for lot in lots:
        clock('decide a lot', lambda lot=lot: case.decide(lot, 'pass', 'QC-%s' % lot.id), size)
    case.checker.evidence = 'Summary'
    clock('release a batch', case.checker.action_release, size)
    if site:
        clock('issue a batch to site', lambda: case.issue_to_site(lots), size)
    return lots


def screens(size):
    batch, books = case.release, case.books
    for user, name in ((case.manager, 'manager'), (case.finance, 'finance')):
        mine = batch.with_user(user)
        Form(mine)  # The first call also builds the screen itself. The second is what people wait for.
        clock('open a batch (%s)' % name, lambda mine=mine: Form(mine), size)
    fields_shown = {name: {} for name in ('display_name', 'project_id', 'state', 'cleared', 'rejected', 'pending', 'late', 'promised', 'recalled')}
    rows = env['jakh.fabrication.release'].with_user(case.manager)
    clock('list 80 batches', lambda: rows.web_search_read([], fields_shown, limit=80), size)
    clock('trace report', lambda: env['ir.actions.report'].with_user(case.manager).with_context(force_report_rendering=True)._render_qweb_html(
        'jakh_manufacturing.print_batch', batch.ids), size)
    clock('cost check, whole company', lambda: env['jakh.fabrication.cost'].with_user(case.finance).search([('status', '!=', 'matched')]).mapped('status'), size)
    clock('cost check, one batch', lambda: books.cost_ids.mapped('status'), size)
    clock('ERP cost reconciliation', lambda: env['jakh.data.quality.issue'].sudo().search_count([]), size)
    boards = env['jakh.dashboard']
    for user, name in ((case.maker, 'production'), (case.judge_staff, 'quality'), (case.books_staff, 'finance')):
        clock('dashboard (%s)' % name, lambda user=user: boards.with_user(user).get_role_centre(period='month'), size)


case.maker, case.judge_staff, case.books_staff = case.staff('production_manager'), case.staff('quality_hse'), case.staff('accountant')
case.supplier.write(dict(name='Load supplier'))
case.product_cost = None
size = 1
last = full(0, size, site=True)
screens(size)
env.cr.commit()
began = time.monotonic()
for index in range(1, BATCHES):
    last = full(index, index + 1 if index > BATCHES - 4 else 0, site=index % 2 == 0)
    env.cr.commit()
print('MADE', BATCHES, 'batches in', round(time.monotonic() - began), 's')
if NOISE:
    # Stock history of other products: same tables and indexes, no fabrication.
    other = env['product.product'].create(dict(name='Unrelated', type='consu', is_storable=True, tracking='lot'))
    env.flush_all()
    env.cr.execute("""INSERT INTO stock_lot (name, product_id, company_id, create_date) SELECT 'N' || n, %s, %s, now()
                        FROM generate_series(1, %s) n RETURNING id""", [other.id, env.company.id, NOISE // 5])
    lots = [row[0] for row in env.cr.fetchall()]
    for table, skip in (('stock_move', {'id', 'product_id', 'raw_material_production_id', 'production_id', 'picking_id', 'jakh_material_request_id'}),
                        ('stock_move_line', {'id', 'product_id', 'move_id', 'lot_id', 'picking_id', 'production_id'})):
        env.cr.execute('SELECT column_name FROM information_schema.columns WHERE table_name=%s AND is_generated=%s', [table, 'NEVER'])
        names = ', '.join('"%s"' % row[0] for row in env.cr.fetchall() if row[0] not in skip)
        kept = env['stock.move'].search([('state', '=', 'done'), ('product_id', '=', case.fitting.id)], limit=1)
        if table == 'stock_move':
            env.cr.execute(f'INSERT INTO stock_move (product_id, {names}) SELECT %s, {names} FROM stock_move, generate_series(1, %s) WHERE id=%s RETURNING id',
                           [other.id, NOISE, kept.id])
            moves = [row[0] for row in env.cr.fetchall()]
        else:
            env.cr.execute(f"""INSERT INTO stock_move_line (product_id, move_id, lot_id, {names})
                SELECT %s, pair.move, pair.lot, {names} FROM stock_move_line, UNNEST(%s, %s) pair(move, lot) WHERE id=%s""",
                           [other.id, moves, [lots[number % len(lots)] for number in range(len(moves))], kept.move_line_ids[:1].id])
    env.cr.commit()
    env.cr.execute('ANALYZE')
    env.cr.commit()
    env.invalidate_all()
size = BATCHES + 1
last = full(BATCHES, size, site=True)
screens(size)
heat = env['stock.lot'].search([('name', '=', 'HEAT-L1')])
clock('place a supplier recall', lambda: case.recall(heat), size)
one = last[:1]
clock('check the hold of one lot', lambda: env['stock.move.line'].sudo()._held_fabrication_lots(one), size)
env.cr.rollback()
env.cr.execute('SELECT count(*) FROM stock_move_line')
print('SIZE', json.dumps(dict(batches=BATCHES + 2, stock_lines=env.cr.fetchone()[0])))
for name, rows in found.items():
    small, large = [row for row in rows if row[0] == 1], [row for row in rows if row[0] > 1]
    worst = lambda part, place: max((row[place] for row in part), default='-')
    print('SPEED %-34s first %7s s %6s q   at size %7s s %6s q' % (name, worst(small, 1), worst(small, 2), worst(large, 1), worst(large, 2)))
