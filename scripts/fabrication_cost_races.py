"""Odoo shell probe: costs change while Finance corrects them. See the harness."""
import sys
from functools import partial
from pathlib import Path

import odoo.addons.jakh_manufacturing as addon

sys.path.insert(0, str(Path(addon.__path__[0]).resolve().parents[1] / 'scripts'))
from odoo.addons.jakh_manufacturing.tests.test_finance import FinanceCase  # noqa: E402
from odoo.tests.common import new_test_user  # noqa: E402
import fabrication_race_harness as harness  # noqa: E402
from fabrication_race_harness import call, report  # noqa: E402

ADJUST = 'jakh.fabrication.adjustment'
case = harness.prepare(env, FinanceCase)
race = partial(harness.race, env)
second = new_test_user(env, login='fab.finance.two', groups='jakh_core.group_finance')
clerk = new_test_user(env, login='fab.payables', groups='jakh_core.group_finance,account.group_account_manager')


def draft(user):
    return env[ADJUST].with_user(case.clerk).create(dict(release_id=case.release.id, reason='Race')).with_user(user)


def credit(price):
    """A supplier credit for the steel of the first bill, not posted yet."""
    made = env['account.move'].browse(first_bill._reverse_moves([dict(
        invoice_date=first_bill.invoice_date, date=first_bill.date, journal_id=first_bill.journal_id.id)]).ids)
    made.invoice_line_ids.write(dict(quantity=20, price_unit=price))
    return made


def journals():
    env.cr.execute("SELECT COUNT(*) FROM account_move WHERE journal_id = %s AND state = 'posted'", [case.journal.id])
    return env.cr.fetchone()[0]


def settled(site):
    """Everything agrees: accounts, stock, project cost and the project's account."""
    costs = {row.kind: row.status for row in case.costs().values()}
    assert set(costs.values()) == {'matched'}, costs
    found = (case.ledger(case.expense), case.project_ledger(), case.project_analytic(), case.ledger(case.inventory), case.stock_value())
    assert found == (site, site, site, found[4], found[4]) and case.ledger(case.clearing) == 0, found


# 1. Two people post a correction of one batch.
steel, inserts = case.stock_up()
case.make_and_release()
case.issue_to_site(case.release.output_lots)
case.bill(inserts, 10)
first_bill = case.bill(steel, 36)
rows = draft(case.finance), draft(second)
before = journals()
states = report('one difference, corrected twice', race(
    (case.finance, call(ADJUST, rows[0], 'action_post')), (second, call(ADJUST, rows[1], 'action_post'))))
assert sorted(states) == ['done', 'refused'] and journals() == before + 1, (states, before, journals())
settled(1120)

# 2. One correction is posted by two people at once.
credit(6).action_post()
row = next(item for item in rows if item.state == 'draft')
before = journals()
states = report('one correction, posted twice', race(
    (case.finance, call(ADJUST, row, 'action_post')), (second, call(ADJUST, row, 'action_post'))))
assert sorted(states) == ['done', 'refused'] and journals() == before + 1, states
settled(1000)

# 3. A second supplier credit arrives while Finance posts the correction for the first.
credit(2).action_post()
extra = credit(1)
row = draft(case.finance)
states = report('correction against a new supplier credit', race(
    (case.finance, call(ADJUST, row, 'action_post')),
    (clerk, lambda own, key=extra.id: bool(own['account.move'].browse(key).action_post() or True))))
print('AFTER', states, {kind: (line.difference, line.status) for kind, line in case.costs().items()})
assert 'done' in states
if row.state == 'draft':
    row.action_post()
elif case.books.cost_status == 'correct':
    draft(case.finance).action_post()
if case.books.cost_status == 'correct':
    draft(case.finance).action_post()
assert len(case.release.sudo().adjustment_ids.filtered(lambda item: item.state == 'posted').move_id) >= 3
settled(940)  # 20 profiles at 36 - 6 - 2 - 1, 10 fittings at 10, labour 200, overhead 100

# 4. A unit comes back from site while Finance posts.
credit(1).action_post()
row = draft(case.finance)
picking = case.prepare_return(1)[1]
states = report('correction against a unit coming back', race(
    (case.finance, call(ADJUST, row, 'action_post')),
    (case.manager, lambda own, key=picking.id: bool(own['stock.picking'].browse(key).move_ids._action_done() or True))))
print('AFTER', states, {kind: (line.difference, line.status) for kind, line in case.costs().items()})
assert 'done' in states
if picking.state != 'done':
    picking.move_ids._action_done()
if case.books.cost_status == 'correct':
    (row if row.state == 'draft' else draft(case.finance)).action_post()
settled(828)  # Nine of ten units, at 920 for the batch
print('RACES PASSED', journals())
env.cr.commit()
