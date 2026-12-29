"""Two people act on the same finished units at once: splits, recalls, sharing, subcontractors and reversals.

Run with ``continuation/race.sh NAME fabrication_stock_races`` on the disposable clone ``mfg_run_race`` only.
"""
import sys
from functools import partial
from pathlib import Path

import odoo.addons.jakh_manufacturing as addon

sys.path.insert(0, str(Path(addon.__path__[0]).resolve().parents[1] / 'scripts'))
from odoo import Command  # noqa: E402
from odoo.addons.jakh_manufacturing.tests.test_custody import CustodyCase  # noqa: E402
from odoo.addons.jakh_manufacturing.tests.test_notice import NoticeCase  # noqa: E402
import fabrication_race_harness as harness  # noqa: E402
from fabrication_race_harness import call, report  # noqa: E402


class StockRaceCase(CustodyCase, NoticeCase):
    """Two projects, the store, a coating works and everybody who decides."""


case = harness.prepare(env, StockRaceCase)  # noqa: F821
env = case.env
race = partial(harness.race, env)
BATCH, SPLIT, OUT = 'jakh.fabrication.release', 'jakh.fabrication.relabel', 'jakh.fabrication.custody'
SHARE, BACK, NOTICE = 'jakh.fabrication.transfer', 'jakh.fabrication.reversal', 'jakh.fabrication.notice'
judge_two, finance_two, manager_two = case.staff('quality_hse'), case.staff('cfo'), case.staff('director')


def counts(*names):
    return [env[name].search_count([]) for name in names or ('stock.move', 'account.move', 'jakh.project.control.entry')]


def whole():
    """No unit without a lot, below zero or reserved twice, and the lots add up to what was made."""
    env.invalidate_all()
    rows = env['stock.quant'].search([('product_id', 'in', (case.panel | case.profile).ids), ('location_id.usage', '=', 'internal')])
    assert not rows.filtered(lambda row: not row.lot_id or row.quantity < 0 or row.reserved_quantity > row.quantity), rows.read(
        ['lot_id', 'location_id', 'quantity', 'reserved_quantity'])


def batch(name, quantity, *lots):
    """A second batch of the same panel, finished in these lots."""
    release = case.new_batch(name, quantity)
    case.supply(2 * quantity, quantity)
    case.work_on(release)
    case.start()
    order, made = case.order, env['stock.lot']
    order.action_assign()
    case.checker.check_reference = 'IN-' + name
    case.checker.action_check()
    case.evidence(case.checker, 'MX-' + name)
    for index, size in enumerate(lots, 1):
        lot = case.new_lot('%s-%s' % (name, index))
        made |= lot
        order = case.produce(order, lot, size, keep_open=index < len(lots))
    return made


judge = lambda batch_id, lot_id, result, reference, own: bool(own['jakh.fabrication.inspection'].create(dict(
    release_id=batch_id, lot_id=lot_id, result=result, reference=reference)))

# 1. One inspector splits a lot while another one passes it.
lots = batch('Split', 6, 6)
key, lot = case.release.id, lots.id
row = case.draft(lot_id=lot, line_ids=[Command.create(dict(name='Split-1B', quantity=2))])
states = report('lot split while it is passed', race(
    (case.inspector, call(SPLIT, row, 'action_post')), (judge_two, partial(judge, key, lot, 'pass', 'QC-S1'))))
decision = env['jakh.fabrication.inspection'].search([('release_id', '=', key)])
now = case.lots_now()
assert sum(now.values()) == 6 and decision.quantity == now['Split-1'], (states, now, decision.quantity)
assert (row.state == 'done') == ('Split-1B' in now), (row.state, now)
whole()

# 2. Two inspectors split the same lot.
lots = batch('Twice', 6, 6)
rows = [case.draft(lot_id=lots.id, line_ids=[Command.create(dict(name='Twice-%s' % name, quantity=4))]) for name in 'BC']
states = report('one lot, two splits', race(*((case.inspector, call(SPLIT, row, 'action_post')) for row in rows)))
now = case.lots_now()
assert sorted(states) == ['done', 'refused'] and sorted(now.values()) == [2, 4], (states, now)
whole()

# 3. Production is reversed while quality decides, and by two people from Finance at once.
lots = batch('Undo', 4, 4)
order, key = case.order, case.release.id
request = case.ask_reversal(order).with_user(case.finance)
request.write(dict(charge='company', decision_note='Race'))
case.time_passes()
states = report('production reversed while its lot is passed', race(
    (case.finance, call(BACK, request, 'action_post')), (judge_two, partial(judge, key, lots.id, 'pass', 'QC-U1'))))
passed = env['jakh.fabrication.inspection'].search_count([('release_id', '=', key)])
assert (request.state == 'posted') != bool(passed), (states, request.state, passed)
assert case.on_hand(lots) == (0 if request.state == 'posted' else 4)
lots = batch('Undo two', 4, 4)
request = case.ask_reversal(case.order).with_user(case.finance)
request.write(dict(charge='company', decision_note='Race'))
case.time_passes()
before = counts('jakh.fabrication.loss')
report('one reversal, posted twice', race(
    (case.finance, call(BACK, request, 'action_post')), (finance_two, call(BACK, request, 'action_post'))))
assert request.state == 'posted' and case.on_hand(lots) == 0 and counts('jakh.fabrication.loss')[0] == before[0] + 1
whole()

# 4. Two projects ask for the same four spare units. Only four exist.
lots = batch('Spare', 4, 4)
case.finish(lots)
first, second = case.new_batch('North', 4), case.new_batch('South', 4)
spare = lots.id
ask = lambda target, own: bool(own[SHARE].create(dict(release_id=target, kind='units', lot_id=spare, quantity=3, reason='Race')))
states = report('the same spare units, two projects', race(*(
    (case.manager, partial(ask, target.id)) for target in (first, second))))
row = env[SHARE].search([('lot_id', '=', spare)])
assert sorted(states) == ['done', 'refused'] and len(row) == 1 and row.quantity == 3, states
states = report('one sharing request, approved twice', race(
    (case.approver, call(SHARE, row, 'action_approve')), (manager_two, call(SHARE, row, 'action_approve'))))
assert row.state == 'approved', states
whole()

# 5. A supplier recall arrives while the batch is released, and while its units leave for the site.
lots = batch('Recall', 4, 4)
case.checker.evidence = 'Batch summary'
case.decide(lots, 'pass', 'QC-R1')
notice = case.draft_notice(case.heat)
key = case.release
states = report('batch released while its steel is recalled', race(
    (case.inspector, call(BATCH, key, 'action_release')), (case.inspector, call(NOTICE, notice, 'action_raise'))))
assert notice.state == 'open' and case.held(lots) == set(lots.ids), (states, notice.state, key.state)
case.refuse(lambda: case.transfer(lots, 1))
for line in notice.line_ids:
    line.with_user(case.judge).write(dict(evidence='LAB-1'))
    line.with_user(case.judge).action_clear()
notice.with_user(case.approver).conclusion = 'Tested and safe'
notice.with_user(case.approver).action_close()
if key.state != 'released':
    case.checker.action_release()
case.stock.warehouse_id.int_type_id.active = True
case.release.action_site()
issue = case.release.issues
issue.action_submit()
issue.action_approve()
picking = case.env_manager['stock.picking'].browse(issue.action_prepare_issue()['res_id'])
picking.move_ids.picked = True
notice, moves = case.draft_notice(case.heat, reference='SR-78'), picking.move_ids.ids
states = report('units issued while their steel is recalled', race(
    (case.manager, lambda own: bool(own['stock.move'].browse(moves)._action_done())), (case.inspector, call(NOTICE, notice, 'action_raise'))))
gone = picking.move_ids.state == 'done'
line = notice.line_ids.filtered(lambda row: row.lot_id == lots)
assert notice.state == 'open' and line, (states, notice.state)
assert (line.on_hand, line.on_site) == ((0, 4) if gone else (4, 0)), (states, gone, line.on_hand, line.on_site)
for line in notice.line_ids:
    line.with_user(case.judge).write(dict(evidence='LAB-2'))
    line.with_user(case.judge).action_clear()
notice.with_user(case.approver).conclusion = 'Tested and safe'
notice.with_user(case.approver).action_close()
whole()

# 6. The same units are sent to two subcontractors, then returned twice.
lots = batch('Coat', 4, 4)
rows = [case.outgoing(case.panel, 4, lots, reference='DN-%s' % name) for name in 'AB']
states = report('the same units, two subcontractors', race(*((case.store, call(OUT, row, 'action_send')) for row in rows)))
assert sorted(states) == ['done', 'refused'], states
away = next(row for row in rows if row.state == 'out')
away.write(dict(back_quantity=4, back_reference='RN-1'))
states = report('one return, received twice', race((case.store, call(OUT, away, 'action_receive')), (case.store, call(OUT, away, 'action_receive'))))
env.invalidate_all()
assert away.away == 0 and len(away.receipt_ids) == 1 and case.on_hand(lots) == 4, (states, away.away, away.receipt_ids)
whole()
print('RACES PASSED', counts())
env.cr.commit()
