"""Wage protection: when a month's wages are due, how late they are and whether enough goes through WPS (HR-02).

Ministerial Resolution 340 of 2026, as the UAE Government portal (u.ae, updated 14 October 2026) states it: a month's
wages are due on the 1st of the following month with no grace period, and at least 85% of the total wages due is
transferred where lawful deductions apply. The due day, the share and the steps after the due date are company
settings and data, not code, so a lawyer's answer changes configuration. Nothing here blocks payroll: a late or short
payment is shown, warned about and, for a short company total, explained by the approving HR manager.

Pure functions without the ORM, so the portable tests run them directly.
"""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal

CENT = Decimal('0.01')
HUNDRED = Decimal(100)


def following_month(month):
    """The first day of the month after ``month``."""
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)


def due_date(month, due_day):
    """The day ``month``'s wages are due: day ``due_day`` of the following month (its last day at most)."""
    following = following_month(month)
    return following.replace(day=max(1, min(due_day, monthrange(following.year, following.month)[1])))


def cutoff_date(due, lead_days):
    """The last day the salary file and the funds can reach the WPS agent to be paid on ``due``."""
    return due - timedelta(days=max(lead_days, 0))


def day_number(month, on):
    """The day of the month after ``month`` that ``on`` is, counting on past that month's end: the published steps
    after a late payment are numbered this way (day 2, day 5 and so on)."""
    return (on - following_month(month)).days + 1


def late_steps(month, steps, on):
    """The step reached on ``on``, the next step and its date, from ``steps``: (day number, step) pairs."""
    number = day_number(month, on)
    ordered = sorted(steps, key=lambda pair: pair[0])
    reached = [step for day, step in ordered if day <= number]
    upcoming = [(day, step) for day, step in ordered if day > number]
    if not upcoming:
        return (reached[-1] if reached else None), None, None
    day, step = upcoming[0]
    return (reached[-1] if reached else None), step, following_month(month) + timedelta(days=day - 1)


def due_state(today, due, cutoff, warning_days, settled, settled_on=None):
    """Where a month's wage payment stands: scheduled, due soon, past the agent's cut-off, late, paid or paid late."""
    if settled:
        return 'paid_late' if settled_on and settled_on > due else 'paid'
    if today > due:
        return 'late'
    if today > cutoff:
        return 'cutoff_passed'
    if today >= cutoff - timedelta(days=max(warning_days, 0)):
        return 'due_soon'
    return 'scheduled'


@dataclass(frozen=True)
class TransferLine:
    """One worker in the check: the wages due less lawful deductions (the slip's net pay), what is or will be
    transferred through WPS, and the wage registered with MOHRE when HR recorded it."""
    key: object
    due: Decimal
    transfer: Decimal
    registered: object = None


@dataclass(frozen=True)
class TransferCheck:
    due: Decimal
    transfer: Decimal
    percent: Decimal
    minimum: Decimal
    short: bool
    short_keys: tuple


def transfer_check(lines, minimum_percent):
    """The company total against the minimum share, and the workers below it (a warning only).

    A worker is below the share when the transfer is less than the share of their wages due, or, when HR recorded the
    wage registered with MOHRE, less than the share of that wage. Exact comparisons: the percentage shown is rounded
    down and never rounds a shortfall away.
    """
    minimum = Decimal(str(minimum_percent))
    due = sum((Decimal(line.due) for line in lines), Decimal(0))
    transfer = sum((Decimal(line.transfer) for line in lines), Decimal(0))
    percent = (transfer * HUNDRED / due).quantize(CENT, ROUND_DOWN) if due > 0 else HUNDRED
    short_keys = tuple(
        line.key for line in lines
        if Decimal(line.transfer) * HUNDRED < minimum * Decimal(line.due)
        or line.registered and Decimal(line.transfer) * HUNDRED < minimum * Decimal(line.registered))
    return TransferCheck(due, transfer, percent, minimum, transfer * HUNDRED < minimum * due, short_keys)
