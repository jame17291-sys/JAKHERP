"""Itemised payslip lines (HR Phase 1, HR-06): what makes up the gross and the deductions.

Each component of the wage for the days employed in the month (basic, housing, transport, other allowance), less the
pay withheld for unpaid days and for days paid in part (half-pay sick leave, half days), plus overtime by band; then
each deduction with its legal basis. The lines add up exactly to the payslip's totals: rounding differences go to the
line that carries the reduction, else to the basic wage, so nothing is lost or invented.

Pure functions without the ORM, so the portable tests run them directly.
"""
from calendar import monthrange
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal('0.01')
ZERO = Decimal(0)
COMPONENTS = ('basic', 'housing', 'transport', 'other_allowance')
OVERTIME_BANDS = ('normal', 'night', 'rest_day', 'public_holiday', 'ramadan')


def rounded(value):
    return Decimal(value).quantize(CENT, ROUND_HALF_UP)


def earning_lines(month, first, last, segments, paid_fractions, basic, allowances, overtime=None):
    """[(code, quantity, unit, amount)] adding up to ``basic + allowances`` plus the overtime snapshot's total.

    ``segments``: [(start, end, {component: monthly amount})], the contract versions of the month; ``paid_fractions``:
    {date: part of the day's pay still paid, 0 to below 1}; ``basic``, ``allowances``: the payslip's totals.
    """
    days = monthrange(month.year, month.month)[1]
    end = month.replace(day=days)
    first, last = max(month, first), min(end, last)
    full = dict.fromkeys(COMPONENTS, ZERO)
    withheld_unpaid = ZERO
    employed = 0
    for start, stop, components in segments:
        begin, finish = max(first, start), min(last, stop)
        if begin > finish:
            continue
        covered = (finish - begin).days + 1
        employed += covered
        fraction = Decimal(covered) / days
        values = {code: Decimal(str(components.get(code) or 0)) for code in COMPONENTS}
        for code in COMPONENTS:
            full[code] += values[code] * fraction
        unpaid_days = sum(1 for day, paid in paid_fractions.items()
                          if begin <= day <= finish and Decimal(str(paid)) == 0)
        withheld_unpaid += sum(values.values(), ZERO) * Decimal(unpaid_days) / days
    # The allowances rounded together, as payroll does, then shared out so that they add up.
    amounts = {'basic': rounded(full['basic'])}
    allowance_codes = COMPONENTS[1:]
    total_allowances = rounded(sum((full[code] for code in allowance_codes), ZERO))
    shares = {code: rounded(full[code]) for code in allowance_codes}
    if shares:
        largest = max(allowance_codes, key=lambda code: (shares[code], code))
        shares[largest] += total_allowances - sum(shares.values(), ZERO)
    amounts.update(shares)
    reduction = sum(amounts.values(), ZERO) - (Decimal(str(basic)) + Decimal(str(allowances)))
    unpaid = sorted(day for day, paid in paid_fractions.items() if Decimal(str(paid)) == 0)
    partial = [paid for day, paid in paid_fractions.items() if 0 < Decimal(str(paid)) < 1]
    lines = [(code, Decimal(employed), 'days', amounts[code]) for code in COMPONENTS if amounts[code]]
    if unpaid and partial:
        unpaid_amount = min(rounded(withheld_unpaid), reduction)
        lines.append(('unpaid_days', Decimal(len(unpaid)), 'days', -unpaid_amount))
        lines.append(('reduced_pay_days', sum((1 - Decimal(str(paid)) for paid in partial), ZERO), 'days',
                      -(reduction - unpaid_amount)))
    elif unpaid:
        lines.append(('unpaid_days', Decimal(len(unpaid)), 'days', -reduction))
    elif partial:
        lines.append(('reduced_pay_days', sum((1 - Decimal(str(paid)) for paid in partial), ZERO), 'days',
                      -reduction))
    elif reduction:
        lines[0] = (lines[0][0], lines[0][1], lines[0][2], lines[0][3] - reduction)
    for band in OVERTIME_BANDS:
        value = Decimal((overtime or {}).get('amounts', {}).get(band, '0'))
        if value:
            lines.append(('overtime_' + band, Decimal(overtime['hours'][band]), 'hours', value))
    return lines


def deduction_lines(applied):
    """[(reference, legal basis, amount)] from [(reference, legal basis, amount applied)], without zero lines."""
    return [(reference, basis, rounded(Decimal(str(value)))) for reference, basis, value in applied if Decimal(str(value))]


def check_totals(earnings, deductions, gross, deducted):
    """The lines must add up to the payslip's totals, to the cent."""
    return (sum((line[-1] for line in earnings), ZERO) == rounded(Decimal(str(gross)))
            and sum((line[-1] for line in deductions), ZERO) == rounded(Decimal(str(deducted))))
