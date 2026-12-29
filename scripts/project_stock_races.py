"""Odoo shell probe: two people take the same kept stock at the same moment. Runs on the harness's local clone."""
import sys
from functools import partial
from pathlib import Path

import odoo.addons.jakh_manufacturing as addon

sys.path.insert(0, str(Path(addon.__path__[0]).resolve().parents[1] / 'scripts'))
from odoo.addons.jakh_operations.tests.test_project_stock import KeptStockCase  # noqa: E402
import fabrication_race_harness as harness  # noqa: E402
from fabrication_race_harness import call, report  # noqa: E402

case = harness.prepare(env, KeptStockCase)
race = partial(harness.race, env)


def typed_issue(quantity, project=None):
    """An issue prepared for one unit, with more typed in by hand and not done yet."""
    demand = case.demand(quantity, project)
    demand.issue_quantity = 1
    move = env['stock.picking'].browse(demand.action_prepare_issue()['res_id']).move_ids
    move.write({'quantity': quantity, 'picked': True})
    return move


def finish(move):
    key = move.id
    return lambda own: bool(own['stock.move'].browse(key)._action_done() or True)


def settled(name, project, other):
    """What each project holds, and never more than there is."""
    env.flush_all()
    env.invalidate_all()
    found = case.kept(), case.kept(case.other)
    assert found == (project, other) and sum(found) <= case.steel.with_context(location=case.store.id).qty_available, (name, found)


# 1. Ten are kept for the project and five are free. Two issues for the other project want four each.
case.buy(10, 10, jakh_wbs_id=case.wbs.id)
case.buy(5, 10)
first, second = typed_issue(4, case.other), typed_issue(4, case.other)
states = report('two issues of the last free stock', race((case.manager, finish(first)), (case.manager, finish(second))))
assert sorted(states) == ['done', 'refused'], states
(first | second).filtered(lambda move: move.state != 'done')._action_cancel()
settled('free stock', 10, 0)

# 2. The project's manager and a Director release the same request.
asked = case.ask(3)
states = report('one release, approved twice', race(
    (case.giver, call('jakh.project.stock.release', asked, 'action_approve')),
    (case.director, call('jakh.project.stock.release', asked, 'action_approve'))))
assert sorted(states) == ['done', 'refused'], states
settled('one release', 7, 3)

# 3. The project uses its seven while its manager releases six of them.
asked, own = case.ask(6), typed_issue(7)
own.write({'quantity': 1})  # Only one is reserved, so the release looks possible.
key = own.id


def use_all(environment):
    move = environment['stock.move'].browse(key)
    move.write({'quantity': 7, 'picked': True})
    return bool(move._action_done() or True)


states = report('a release against an issue', race(
    (case.giver, call('jakh.project.stock.release', asked, 'action_approve')), (case.manager, use_all)))
assert 'done' in states, states
env.invalidate_all()
assert sorted(states) == ['done', 'refused'], states
settled('release and issue', *((0, 3) if own.state == 'done' else (1, 9)))
print('RACES PASSED')
env.cr.commit()
