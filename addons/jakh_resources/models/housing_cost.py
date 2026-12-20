"""HR-22 (HR Phase 3, December 2026): what a worker's bed or bus seat costs in a month (pure).

A camp's or a bus's monthly cost is shared by its places (beds or seats) and the days of the month: a worker carries
the cost of their place for the days they hold it. The cost of empty places is nobody's and stays in overhead, so a
half-empty camp shows as such instead of making each worker look dearer. The recharge then spreads each worker's
cost over their work packages by hours, as the payroll true-up does (labour_trueup).
"""
from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal('0.01')


def month_bounds(day):
    """The first and last day of ``day``'s month."""
    first = day.replace(day=1)
    return first, first.replace(day=monthrange(first.year, first.month)[1])


def days_held(date_from, date_to, first, last):
    """Days of the month ``first``..``last`` inside ``date_from``..``date_to`` (both included; no end: still held)."""
    start, end = max(date_from, first), min(date_to or date.max, last)
    return max((end - start).days + 1, 0)


def place_cost(monthly_cost, places, days_in_month, days):
    """One place's cost for ``days`` of the month, to the cent: the monthly cost over the places and the days."""
    if not places or places <= 0 or not days_in_month or days <= 0 or not monthly_cost or monthly_cost <= 0:
        return Decimal('0.00')
    cost = Decimal(str(monthly_cost)) * Decimal(days) / (Decimal(places) * Decimal(days_in_month))
    return cost.quantize(CENT, rounding=ROUND_HALF_UP)
