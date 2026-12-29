"""Odoo shell probe: two people take the same fabrication decision at the same moment. See the harness."""
import sys
from functools import partial
from pathlib import Path

import odoo.addons.jakh_manufacturing as addon

sys.path.insert(0, str(Path(addon.__path__[0]).resolve().parents[1] / 'scripts'))
from odoo import Command  # noqa: E402
from odoo.addons.jakh_manufacturing.tests.test_scrap import TestScrap  # noqa: E402
from odoo.addons.jakh_manufacturing.tests.test_trades import PrecastCase  # noqa: E402
import fabrication_race_harness as harness  # noqa: E402
from fabrication_race_harness import call, report  # noqa: E402


class RaceCase(TestScrap, PrecastCase):
    """The scrap batch first, then a precast job with cages."""


case = harness.prepare(env, RaceCase)
race = partial(harness.race, env)


def totals():
    names = ('stock.move', 'account.move', 'jakh.project.control.entry')
    return [env[name].search_count([]) for name in names]


def no_loose_stock():
    rows = env['stock.quant'].search([('product_id', 'in', (case.panel | case.profile).ids),
                                      ('location_id.usage', '=', 'internal')])
    assert not rows.filtered(lambda row: not row.lot_id or row.quantity < 0 or row.reserved_quantity > row.quantity), rows.read(
        ['lot_id', 'quantity', 'reserved_quantity'])


def bars(count):
    case.quants._update_available_quantity(case.profile, case.stock, count, lot_id=case.heat)


SCRAP, REPLACE, WASTE = 'jakh.fabrication.scrap', 'jakh.fabrication.replacement', 'jakh.fabrication.waste'
finance_two = case.staff('cfo')
quality_two = case.staff('director')

# 1. Two people dispose of the same component while production wants it.
case.supply(20, 13)
case.checker.check_reference = 'IN-01'
case.order.action_assign()
case.checker.action_check()
part = case.ask(case.store, kind='component', product_id=case.profile.id, lot_id=case.heat.id, quantity=2)
part.with_user(case.finance).charge = 'project'
before = totals()
states = report('one component scrap, posted twice', race(
    (case.finance, call(SCRAP, part, 'action_post')), (finance_two, call(SCRAP, part, 'action_post'))))
assert part.state == 'posted' and [new - old for new, old in zip(totals(), before)] == [1, 1, 1], (states, totals(), before)
no_loose_stock()

# 2. Scrap and production compete for the same bars. One waits, and stock stays whole.
bars(2)
case.checker.check_reference = 'IN-02'
case.order.action_assign()
case.checker.action_check()
case.evidence(case.checker)
lot = case.new_lot('PC-RACE')
part = case.ask(case.store, kind='component', product_id=case.profile.id, lot_id=case.heat.id, quantity=1)
part.with_user(case.finance).charge = 'company'
order = case.order
order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=10))
order._set_qty_producing()
for work in order.workorder_ids.with_user(case.operator):
    work.duration = 120
    work.button_finish()
report('scrap against production', race(
    (case.finance, call(SCRAP, part, 'action_post')),
    (case.approver, lambda own: bool(own['mrp.production'].browse(order.id).button_mark_done()))))
no_loose_stock()
assert (part.state == 'posted') != (order.state == 'done'), (part.state, order.state)
if order.state != 'done':
    bars(1)
    case.checker.check_reference = 'IN-03'
    order.action_assign()
    case.checker.action_check()
    case.produce(order, lot, 10)
assert case.on_hand(lot) == 10

# 3. Two people ask to dispose of, and to replace, one rejected lot.
rejection = case.decide(lot, 'reject', 'QC-1')
ask = lambda own: bool(own[SCRAP].create(dict(
    release_id=case.release.id, kind='reject', inspection_id=rejection.id, quantity=10, cause='test', note='Race')))
states = report('one rejected lot, two scrap requests', race((case.quality, ask), (quality_two, ask)))
waiting = env[SCRAP].search([('inspection_id', '=', rejection.id)])
assert sorted(states) == ['done', 'refused'] and sum(waiting.mapped('quantity')) == 10
again = lambda own: bool(own[REPLACE].create(dict(inspection_id=rejection.id, cause='material', reason='Race')))
states = report('one rejected lot, two replacements', race((case.quality, again), (case.inspector, again)))
assert sorted(states) == ['done', 'refused'] and env[REPLACE].search_count([('inspection_id', '=', rejection.id)]) == 1
request = env[REPLACE].search([('inspection_id', '=', rejection.id)])
orders = env['mrp.production'].search_count([])
report('one replacement, approved twice', race(
    (case.approver, call(REPLACE, request, 'action_approve')), (case.manager, call(REPLACE, request, 'action_approve'))))
assert request.state == 'approved' and env['mrp.production'].search_count([]) == orders + 1

# 4. One request is posted and refused at once.
waiting.with_user(case.finance).write(dict(charge='project', decision_note='Race'))
before = totals()
states = report('posted and refused together', race(
    (case.finance, call(SCRAP, waiting, 'action_post')), (finance_two, call(SCRAP, waiting, 'action_refuse'))))
assert sorted(states) == ['done', 'refused'] and waiting.state in ('posted', 'refused')
moved = [new - old for new, old in zip(totals(), before)]
assert moved == ([1, 1, 1] if waiting.state == 'posted' else [0, 0, 0]), (waiting.state, moved)
if waiting.state == 'refused':
    waiting = case.ask(case.quality, kind='reject', inspection_id=rejection.id)
    waiting.with_user(case.finance).charge = 'project'
    waiting.with_user(case.finance).action_post()
assert case.on_hand(lot) == 0

# 5. Two transfers claim the same scrap, the same note and the same invoice line.
carrier = env['res.partner'].create(dict(name='Race carrier', is_company=True))
collect = lambda note, own: bool(own[WASTE].create(dict(
    project_id=case.project.id, stream='concrete', route='sale', mass_kg=100, carrier_id=carrier.id, manifest=note,
    scrap_ids=[Command.set(waiting.ids)])))
states = report('one scrap, two transfers', race((case.store, partial(collect, 'R-1')), (case.production, partial(collect, 'R-2'))))
assert sorted(states) == ['done', 'refused'] and env[WASTE].search_count([('scrap_ids', 'in', waiting.ids)]) == 1
plain = lambda own: bool(own[WASTE].create(dict(
    stream='general', route='landfill', mass_kg=5, carrier_id=carrier.id, manifest='SAME')))
states = report('one transfer note, entered twice', race((case.store, plain), (case.production, plain)))
assert sorted(states) == ['done', 'refused'] and env[WASTE].search_count([('manifest', '=', 'SAME')]) == 1
no_loose_stock()

# 6. Two planners take the last four walls of one request.
BATCH, REWORK, STOP = 'jakh.fabrication.release', 'jakh.fabrication.rework', 'jakh.fabrication.stoppage'
walls = dict(trade='precast', specification='C40/50', depth_mm=200, width_mm=3000, height_mm=2400)
batch = case.job('Race walls', case.walls, 6, 4, **walls)
batch.action_plan_part()
batch.share_ids[1].quantity = 0
demand, drawing = batch.demand_id.sudo(), batch.revision_id.id  # Read here: threads must not share this cursor.
plan_rest = lambda mark, own: bool(own[BATCH].create(dict(
    walls, demand_id=demand.id, consumption_id=case.site.id, bom_id=case.walls.id, revision_id=drawing, mark=mark)))
states = report('last units of a request, two batches', race(
    (case.manager, partial(plan_rest, 'T-11')), (case.production, partial(plan_rest, 'T-12'))))
assert sorted(states) == ['done', 'refused'] and demand.planned == 10 and len(demand.batch_ids) == 2, (states, demand.planned)

# 7. The missing cages are started twice.
order = case.start()
states = report('missing sub-assemblies, started twice', race(
    (case.manager, call(BATCH, batch, 'action_parts')), (case.production, call(BATCH, batch, 'action_parts'))))
assert sum(batch.parts.mapped('quantity')) == 6, (states, batch.parts.mapped('quantity'))
case.check(batch.parts, 'IN-CG')
case.finish(batch.parts.production_id, case.lot('CG-RACE', case.wall_cage), 6)

# 8. A work centre stops as somebody starts on it. Two people report, and end, one breakdown.
case.stocked(case.concrete, 8.64, 'TRUCK-RACE')
case.checker.check_reference = 'IN-W'
order.action_assign()
first = order.workorder_ids[0]
centre = first.workcenter_id
states = report('operation started while its centre stops', race(
    (case.operator, lambda own: bool(own['mrp.workorder'].browse(first.id).button_start())),
    (case.production, partial(lambda reason, own: bool(own[STOP].create(dict(
        workcenter_id=centre.id, loss_id=reason, note='Race',
        expected_end='2099-01-01 00:00:00'))), env['mrp.workcenter.productivity.loss'].search(
            [('manual', '=', True), ('loss_type', '=', 'availability')], limit=1).id))))
running = env['mrp.workcenter.productivity'].search([('workcenter_id', '=', centre.id), ('date_end', '=', False)])
stop = env[STOP].search([('workcenter_id', '=', centre.id), ('ended_on', '=', False)])
assert len(stop) == 1 and running == stop.timer_id, (states, running.read(['workorder_id', 'loss_id']), stop)
stop.with_user(case.production).action_end()
reason = stop.loss_id.id
report_stop = lambda own: bool(own[STOP].create(dict(
    workcenter_id=centre.id, loss_id=reason, note='Race', expected_end='2099-01-01 00:00:00')))
states = report('one breakdown, reported twice', race((case.operator, report_stop), (case.production, report_stop)))
assert sorted(states) == ['done', 'refused'], states
states = report('one breakdown, ended twice', race(*(
    (user, call(STOP, env[STOP].search([('workcenter_id', '=', centre.id), ('ended_on', '=', False)]), 'action_end'))
    for user in (case.manager, case.production))))
assert sorted(states) == ['done', 'refused'], states

# 9. Engineering asks for a change while the last operation is being finished.
case.checker.action_check()
lot = case.lot('W-RACE')
order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=6))
order._set_qty_producing()
first, last = order.workorder_ids.sorted('sequence')
for work in (first, last):
    work.with_user(case.operator).duration = 60
first.with_user(case.operator).button_finish()
batch.change_reason = 'Race'
states = report('change asked while the last operation ends', race(
    (case.manager, call(BATCH, batch, 'action_request_change')),
    (case.operator, lambda own: bool(own['mrp.workorder'].browse(last.id).button_finish()))))
assert not (batch.state == 'change' and order.state == 'to_close'), (states, batch.state, order.state)
if batch.state == 'change':
    batch.with_user(case.approver).action_refuse_change()
if last.state != 'done':
    last.with_user(case.operator).button_finish()
order.with_user(case.approver).button_mark_done()
assert order.state == 'done' and batch.state == 'work'

# 10. One held lot, two rework requests, then two approvals of the one that stands.
case.cast_record(lot, 30, 'MX-RACE')
decision = case.decide(lot, 'rework', 'QC-RACE')
mend = lambda own: bool(own[REWORK].create(dict(
    inspection_id=decision.id, defect='Race', method='MS-1', severity='low', due_date='2099-01-01',
    step_ids=[Command.create(dict(name='Patch', minutes=30, workcenter_id=centre.id))])))
states = report('one held lot, two rework requests', race((case.manager, mend), (case.production, mend)))
work = env[REWORK].search([('inspection_id', '=', decision.id)])
assert sorted(states) == ['done', 'refused'] and len(work) == 1 and len(decision.case_ids) == 1, states
orders = env['mrp.production'].search_count([])
report('one rework, approved twice', race(
    (case.approver, call(REWORK, work, 'action_approve')), (quality_two, call(REWORK, work, 'action_approve'))))
assert work.state == 'approved' and env['mrp.production'].search_count([]) == orders + 1
decide = lambda result, own: bool(own['jakh.fabrication.inspection'].create(dict(
    release_id=batch.id, lot_id=lot.id, result=result, reference='QC-R2')))
states = report('rework in the shop, lot rejected', race(
    (case.inspector, partial(decide, 'reject')), (case.approver, call(REWORK, work, 'action_approve'))))
assert batch.inspections.sorted('id')[-1:] == decision, states
print('RACES PASSED', totals())
env.cr.commit()
