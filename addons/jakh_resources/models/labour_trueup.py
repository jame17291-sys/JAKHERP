"""HR-13 (HR Phase 2, December 2026): the rest of a month's payroll cost, spread over the projects by hours (pure).

Timesheet labour carries hours times the employee's hourly cost into project cost. Payroll costs more or less than
that: overtime premiums, allowances, end-of-service and leave salary provisions. For each employee, the share of the
month's payroll cost that belongs to the work packages (WBS lines) is the payroll cost times the hours on work packages
over all the employee's project hours; what the timesheet labour and earlier true-ups have not yet put into project
cost is spread over those work packages by hours, to the cent. Hours on projects without a work package keep their
share outside project cost (the report shows it). A negative difference (hourly cost above pay) is never posted:
it is shown, for HR to correct the hourly cost.
"""
from dataclasses import dataclass
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

CENT = Decimal('0.01')
ZERO = Decimal('0.00')


def money(value):
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def spread(amount, hours):
    """``amount`` (Decimal, cents) over ``hours`` ({key: hours}) in proportion, to the cent: the cents left after
    rounding down go to the largest remainders, ties to the earliest key in sorted order. The parts add up to
    ``amount`` exactly."""
    amount = money(amount)
    weights = {key: Decimal(str(value)) for key, value in hours.items() if value and value > 0}
    total = sum(weights.values())
    if not weights or amount <= 0:
        return {}
    cents = int(amount / CENT)
    parts, remainders = {}, []
    for key in sorted(weights):
        exact = Decimal(cents) * weights[key] / total
        whole = int(exact.to_integral_value(rounding=ROUND_FLOOR))
        parts[key] = whole
        remainders.append((exact - whole, key))
    left = cents - sum(parts.values())
    for _share, key in sorted(remainders, key=lambda item: (-item[0], sorted(weights).index(item[1])))[:left]:
        parts[key] += 1
    return {key: Decimal(value) * CENT for key, value in parts.items() if value}


@dataclass(frozen=True)
class TrueUp:
    payroll_cost: Decimal     # the employee's month: gross pay and posted provisions
    target: Decimal           # the share of it that belongs to the work packages
    in_project: Decimal       # already in project cost: charged timesheet labour and earlier true-ups
    amounts: dict             # {work package: amount} to add now
    note: object              # None, 'no_project_time' or 'over_charged'


def true_up(payroll_cost, wbs_hours, other_hours, in_project):
    """``wbs_hours``: {work package: hours} of the month's project time on work packages; ``other_hours``: project
    hours without one; ``in_project``: what the month's charged timesheet labour and earlier true-ups of the employee
    already put into project cost."""
    payroll_cost, in_project = money(payroll_cost), money(in_project)
    on_wbs = sum((Decimal(str(value)) for value in wbs_hours.values() if value and value > 0), Decimal(0))
    all_hours = on_wbs + max(Decimal(str(other_hours or 0)), Decimal(0))
    if on_wbs <= 0:
        return TrueUp(payroll_cost, ZERO, in_project, {}, 'no_project_time')
    target = (payroll_cost * on_wbs / all_hours).quantize(CENT, rounding=ROUND_HALF_UP)
    missing = target - in_project
    if missing < 0:
        return TrueUp(payroll_cost, target, in_project, {}, 'over_charged')
    return TrueUp(payroll_cost, target, in_project, spread(missing, wbs_hours), None)
