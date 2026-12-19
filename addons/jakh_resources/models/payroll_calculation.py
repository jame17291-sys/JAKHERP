"""Deterministic calculations for the R47 UAE private-sector rehearsal."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP


CENT = Decimal('0.01')
ZERO = Decimal('0.00')


def amount(value):
    try:
        value = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError('Invalid payroll amount') from None
    if not value.is_finite() or not ZERO <= value <= Decimal('1000000000'):
        raise ValueError('Invalid payroll amount')
    return value


def rounded(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def cap(value):
    return value.quantize(CENT, rounding=ROUND_DOWN)


@dataclass(frozen=True)
class ContractPay:
    start: date
    end: date
    basic: Decimal
    allowances: Decimal = ZERO


@dataclass(frozen=True)
class Deduction:
    reference: str
    category: str
    balance: Decimal
    instalment: Decimal
    approved_limit: Decimal


@dataclass(frozen=True)
class DeductionResult:
    reference: str
    applied: Decimal
    remaining: Decimal


@dataclass(frozen=True)
class PayrollTotals:
    basic: Decimal
    allowances: Decimal
    variable: Decimal
    gross: Decimal
    deducted: Decimal
    net: Decimal
    deductions: tuple[DeductionResult, ...]


def monthly_pay(month, employed_from, employed_through, contracts, unpaid_days=(), variable=ZERO, deductions=(),
                *, half_pay_days=(), paid_fractions=None):
    """Reconcile one pay period using the calendar-day policy for the test company.

    Contract ranges and employment endpoints are inclusive. Deductions come from
    authorised period inputs, in reviewed priority order. Category limits apply
    across sources. The approved source limit carries decisions on eligibility,
    worker consent and priority, which this calculation cannot infer.

    ``paid_fractions`` maps a date to the part of that day's pay still paid, from
    0 (unpaid) up to, but not including, 1: for example 0.75 for a half day of
    half-pay sick leave. It adds to ``unpaid_days`` and ``half_pay_days``.
    """
    if month.day != 1 or employed_from > employed_through:
        raise ValueError('Invalid monthly employment period')
    days = monthrange(month.year, month.month)[1]
    end = month.replace(day=days)
    first, last = max(month, employed_from), min(end, employed_through)
    if first > last:
        raise ValueError('No employment in this pay period')
    unpaid = set(unpaid_days)
    half_pay = set(half_pay_days)
    # The part of each reduced day's pay that is withheld.
    withheld = dict.fromkeys(unpaid, Decimal(1))
    withheld.update(dict.fromkeys(half_pay, Decimal('0.5')))
    distinct = not unpaid & half_pay
    for day, paid in (paid_fractions or {}).items():
        try:
            paid = Decimal(str(paid))
        except (InvalidOperation, ValueError):
            raise ValueError('Invalid reduced-pay fraction') from None
        if not (paid.is_finite() and ZERO <= paid < 1):
            raise ValueError('Invalid reduced-pay fraction')
        distinct = distinct and day not in withheld
        withheld[day] = 1 - paid
    if not distinct or any(not first <= day <= last for day in withheld):
        raise ValueError('Reduced-pay dates must be distinct and fall within employment and the pay period')
    covered = set()
    basic = allowances = ZERO
    for segment in contracts:
        if segment.start > segment.end:
            raise ValueError('Invalid dated contract range')
        begin, finish = max(first, segment.start), min(last, segment.end)
        segment_days = {begin + timedelta(days=i) for i in range((finish - begin).days + 1)}
        if not segment_days:
            continue
        if covered & segment_days:
            raise ValueError('Overlapping contract ranges in payroll period')
        covered.update(segment_days)
        reduced = sum((withheld[day] for day in segment_days if day in withheld), ZERO)
        paid_fraction = (Decimal(len(segment_days)) - reduced) / days
        basic += amount(segment.basic) * paid_fraction
        allowances += amount(segment.allowances) * paid_fraction
    if len(covered) != (last - first).days + 1:
        raise ValueError('There is no dated contract for part of this pay period')

    basic, allowances, variable = rounded(basic), rounded(allowances), rounded(amount(variable))
    gross = basic + allowances + variable
    group_limits = {'overpayment': cap(gross / 5), 'disciplinary': cap(gross / 20),
                    'damage': cap(gross * 5 / days), 'court': cap(gross / 4)}
    # Additional authorised contributions must supply their reviewed source
    # limit. Alimony, competing court orders and statutory exceptions need
    # explicit payroll review before they are supported.
    covered_types = {'consented_loan', 'approved_contribution'} | group_limits.keys()
    overall = cap(gross / 2)
    used = {}
    references = set()
    lines = []
    for item in deductions:
        if item.category not in covered_types or not item.reference or item.reference in references:
            raise ValueError('Unknown category or duplicate deduction source')
        references.add(item.reference)
        balance, instalment, authorised = (rounded(amount(item.balance)), cap(amount(item.instalment)),
                                           cap(amount(item.approved_limit)))
        category_left = (group_limits[item.category] - used.get(item.category, ZERO)
                         if item.category in group_limits else overall)
        applied = min(balance, instalment, authorised, overall, category_left)
        used[item.category] = used.get(item.category, ZERO) + applied
        overall -= applied
        lines.append(DeductionResult(item.reference, applied, balance - applied))
    deducted = sum((line.applied for line in lines), ZERO)
    return PayrollTotals(basic, allowances, variable, gross, deducted, gross - deducted, tuple(lines))


def traditional_gratuity(last_basic_monthly, eligible_service_days, *, two_year_wage_limit):
    """Rehearse approved, full-time expatriate service under UAE Article 51.

    The inputs reviewer supplies eligible service days after excluding unpaid
    absence and the employer's reviewed two-year wage limit. The test pack
    uses 365 days per year. Other end-of-service bases use separate paths.
    """
    basic = amount(last_basic_monthly)
    limit = amount(two_year_wage_limit)
    if type(eligible_service_days) is not int or eligible_service_days < 0:
        raise ValueError('Invalid eligible service duration')
    if eligible_service_days < 365:
        return ZERO
    first = min(eligible_service_days, 5 * 365)
    remaining = eligible_service_days - first
    daily = basic / 30
    accrued = daily * Decimal(first * 21 + remaining * 30) / 365
    return rounded(min(accrued, limit))
