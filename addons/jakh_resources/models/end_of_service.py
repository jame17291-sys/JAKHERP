"""End of service: gratuity, its monthly provision, the savings scheme and the final settlement (HR-04).

The UAE Government portal (u.ae, end-of-service benefits, updated 15 October 2026): after a year of continuous
service, 21 days of the last basic wage for each of the first five years and 30 days for each year after, with
fractions of a year pro rata; unpaid days do not count; the total is at most two years' wage; all dues are paid within
14 days of the contract ending. The Alternative End-of-Service Savings Scheme takes an employer contribution of 5.83%
of the monthly basic wage under five years of service and 8.33% after. The page draws no line between resignation and
termination or limited and unlimited contracts, so neither does this code.

Pure functions without the ORM, so the portable tests run them directly.
"""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from .payroll_calculation import traditional_gratuity

CENT = Decimal('0.01')
YEAR_DAYS = 365
SETTLEMENT_DUE_DAYS = 14
SAVINGS_RATES = (Decimal('5.83'), Decimal('8.33'))


def rounded(value):
    return Decimal(value).quantize(CENT, ROUND_HALF_UP)


def eligible_days(start, end, unpaid_days=0):
    """Days of continuous service from ``start`` to ``end`` inclusive, less unpaid days."""
    if end < start:
        raise ValueError('The service ends before it starts')
    return max((end - start).days + 1 - int(unpaid_days), 0)


def gratuity(last_basic, days, two_year_limit, fraction=Decimal(1)):
    """The gratuity owed at the end of service: nothing under a year; part-time workers pro rata by ``fraction``
    (Article 30 of Cabinet Resolution 1 of 2022: the hours worked against the full-time day)."""
    full = traditional_gratuity(last_basic, int(days), two_year_wage_limit=two_year_limit)
    return rounded(full * Decimal(str(fraction)))


def accrued_gratuity(last_basic, days, two_year_limit, fraction=Decimal(1), from_first_day=True):
    """What the gratuity provision holds at a date (the true-up method: re-measured each month on the current basic).
    From the first day by default, so that the first year is provided for although nothing is owed until it ends;
    the company can start the provision after the first year instead."""
    if days >= YEAR_DAYS:
        return gratuity(last_basic, days, two_year_limit, fraction)
    if not from_first_day:
        return Decimal('0.00')
    daily = Decimal(str(last_basic)) / 30
    return rounded(min(daily * 21 * Decimal(int(days)) / YEAR_DAYS, Decimal(str(two_year_limit)))
                   * Decimal(str(fraction)))


def savings_contribution(basic, service_days):
    """The employer's monthly contribution to the savings scheme: 5.83% of basic under five years, 8.33% after."""
    rate = SAVINGS_RATES[0] if service_days < 5 * YEAR_DAYS else SAVINGS_RATES[1]
    return rate, rounded(Decimal(str(basic)) * rate / 100)


def day_wage(monthly):
    return Decimal(str(monthly)) / 30


def leave_pay(days, basic):
    """Unused annual leave paid at exit on the basic wage (Article 29(9))."""
    return rounded(day_wage(basic) * Decimal(str(days)))


def notice_pay(days, monthly_wage):
    """Notice not worked, paid on the full wage (Article 43). To be confirmed by the lawyer."""
    return rounded(day_wage(monthly_wage) * Decimal(int(days)))


def capped_deductions(requested, earned, share=Decimal('0.5')):
    """Apply approved recoveries in order, together at most ``share`` of what the settlement pays."""
    room = rounded(Decimal(str(earned)) * Decimal(str(share)))
    applied = []
    for key, amount in requested:
        take = min(Decimal(str(amount)), room)
        applied.append((key, rounded(max(take, Decimal(0)))))
        room -= max(take, Decimal(0))
    return applied


def settlement_due(end):
    return end + timedelta(days=SETTLEMENT_DUE_DAYS)
