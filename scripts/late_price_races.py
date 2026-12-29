"""Odoo shell probe: a supplier's price arrives while the goods are being used. Runs on the harness's local clone."""
import sys
from functools import partial
from pathlib import Path

import odoo.addons.jakh_manufacturing as addon

sys.path.insert(0, str(Path(addon.__path__[0]).resolve().parents[1] / 'scripts'))
from odoo.addons.jakh_operations.tests.test_late_prices import LatePriceCase  # noqa: E402
import fabrication_race_harness as harness  # noqa: E402
from fabrication_race_harness import report  # noqa: E402

case = harness.prepare(env, LatePriceCase)
race = partial(harness.race, env)


def site_issue(quantity, wbs=None):
    """A material issue that is ready, as in the tests, but not done yet."""
    done = []
    original = type(env['stock.move'])._action_done
    try:
        type(env['stock.move'])._action_done = lambda self, **kwargs: done.append(self) or self
        case.issue(quantity, wbs)
    finally:
        type(env['stock.move'])._action_done = original
    return done[0]


def finish(move):
    key = move.id
    return lambda own: bool(own['stock.move'].browse(key)._action_done() or True)


def post(bill):
    key = bill.id
    return lambda own: bool(own['account.move'].browse(key).action_post() or True)


def settled(name, cost):
    """The project, the accounts and the stock agree, and nothing was charged twice."""
    env.flush_all()
    env.invalidate_all()
    found = (case.cost() + case.cost(case.other), case.ledger(case.expense), case.ledger(case.inventory))
    # Each posting is rounded to a cent, the stock value only once.
    assert found[0] == found[1] and abs(found[0] - cost) < 0.02 and abs(found[2] - case.steel.total_value) < 0.02, (
        name, found, case.steel.total_value, cost)
    case.time_passes()


# 1. Finance posts the bill while the site takes the goods. Whichever comes first, the site pays the billed price.
order = case.buy(10, 10)
states = report('a bill against a site issue', race(
    (case.finance, post(case.bill(order, 12, post=False))), (case.manager, finish(site_issue(4)))))
assert states == ['done', 'done'], states
settled('bill and issue', 48)

# 2. Two bills for the same product, from two orders. Six at 12 and ten each at 14 and 16.
first, second = case.buy(10, 10), case.buy(10, 10)
case.issue(13, case.other_wbs)
states = report('two bills for the same goods', race(
    (case.finance, post(case.bill(first, 14, post=False))), (case.manager, post(case.bill(second, 16, post=False)))))
assert states == ['done', 'done'], states
settled('two bills', 48 + 186)

# 3. One bill posted by two people.
order = case.buy(10, 10)
case.issue(3)
bill = case.bill(order, 20, post=False)
before = env['account.move'].search_count([('journal_id', '=', case.stock_journal.id)])
states = report('one bill, posted twice', race((case.finance, post(bill)), (case.manager, post(bill))))
assert sorted(states) == ['done', 'refused'], states
assert env['account.move'].search_count([('journal_id', '=', case.stock_journal.id)]) == before + 1
settled('one bill', 234 + 3 * 386 / 23)  # 13 left of the two bills at 186, and ten at 20

# 4. The supplier takes 5 off each of those ten while the site takes more.
credit = bill.sudo()._reverse_moves([dict(invoice_date=bill.invoice_date, date=bill.date, journal_id=bill.journal_id.id)])
credit.invoice_line_ids.price_unit = 5
states = report('a price credit against a site issue', race(
    (case.finance, post(credit)), (case.manager, finish(site_issue(2)))))
assert states == ['done', 'done'], states
settled('credit and issue', 234 + 5 * 336 / 23)
print('RACES PASSED', env['account.move'].search_count([('journal_id', '=', case.stock_journal.id)]))
env.cr.commit()
