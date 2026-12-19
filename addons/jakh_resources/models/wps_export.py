"""Offline UAE SIF reference draft, NOT an Al Ansari acceptance certificate.

See docs/R47-WPS.md for provenance, scope and the company acceptance gate.
No network, ORM, credentials or bank submission is involved here.
"""
import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import io
import re

PROFILE = 'al-ansari-uae-reference-1'
# HR-07 (December 2026): the same EDR/SCR records with a new meaning, so a new version that every company must test with
# its provider again: the EDR variable transfer carries the payslip's variable pay (approved overtime), the fixed
# transfer the rest of the net pay; days paid in part (half-pay sick leave, half days) are allowed, their reduction in
# the fixed transfer, and the leave column still counts whole unpaid days. No EVP records are written. Profile 1 is
# unchanged, byte for byte.
PROFILE_2 = 'al-ansari-uae-reference-2'
PROFILES = (PROFILE, PROFILE_2)


def digits(value, length):
    if not isinstance(value, str) or not re.fullmatch('[0-9]{%s}' % length, value):
        raise ValueError('Invalid identifier length or characters')
    return value


def account(value):
    if not isinstance(value, str) or not re.fullmatch('[A-Z0-9]{1,23}', value):
        raise ValueError('Invalid salary account identifier')
    if value.startswith('AE'):
        if not re.fullmatch('AE[0-9]{21}', value):
            raise ValueError('Invalid UAE IBAN')
        rearranged = value[4:] + value[:4]
        if int(''.join(str(ord(c)-55) if c.isalpha() else c for c in rearranged)) % 97 != 1:
            raise ValueError('Invalid UAE IBAN checksum')
    return value


def money(value):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError('Invalid amount') from None
    if (not number.is_finite() or number < 0 or number > Decimal('999999999999.99')
            or number != number.quantize(Decimal('.01'))):
        raise ValueError('Invalid amount precision or range')
    return number


def render(employer, routing, month, created, reference, employees, profile=PROFILE):
    """Return canonical ASCII CRLF bytes, filename and exact net total.

    Profile 1: fixed contractual pay and approved deductions only. Its fixed
    transfer is net fixed pay, variable is zero. Variable pay and half-pay
    mappings fail closed. Profile 2: the variable transfer is the variable pay,
    the fixed transfer the rest of the net pay, and days paid in part are
    allowed. Provider acceptance must explicitly cover the profile's mapping.
    """
    if profile not in PROFILES:
        raise ValueError('Unknown WPS profile')
    digits(employer, 13)
    digits(routing, 9)
    if (type(month) is not date or month.day != 1 or type(created) is not datetime
            or not re.fullmatch('[A-Za-z0-9]{1,35}', reference or '')):
        raise ValueError('Invalid period, creation time or employer reference')
    if not employees or len(employees) > 9999999999:
        raise ValueError('Empty or oversized salary file')
    rows, seen, total = [], set(), Decimal('0.00')
    for employee in employees:
        person = digits(employee['person'], 14)
        if person in seen:
            raise ValueError('Duplicate employee identifier')
        seen.add(person)
        start, end = employee['start'], employee['end']
        if (type(start) is not date or type(end) is not date or start > end
                or (start.year, start.month) != (month.year, month.month)
                or (end.year, end.month) != (month.year, month.month)):
            raise ValueError('Invalid employee pay period')
        days, unpaid = (end-start).days+1, employee['unpaid']
        if type(unpaid) is not int or not 0 <= unpaid <= days or (profile == PROFILE and employee.get('half_pay')):
            raise ValueError('Unsupported reduced-pay mapping')
        basic, allowances, gross, deductions, net = (
            money(employee[key]) for key in ('basic', 'allowances', 'gross', 'deductions', 'net'))
        variable = money(employee.get('variable') or 0) if profile == PROFILE_2 else Decimal('0.00')
        if basic+allowances+variable != gross or gross-deductions != net:
            raise ValueError('Salary transfer does not reconcile to the posted payslip')
        fixed = net - variable
        if fixed < 0:
            raise ValueError('Deductions exceed the fixed pay')
        rows.append(['EDR', person, digits(employee['routing'], 9), account(employee['account']),
                     start.isoformat(), end.isoformat(), str(days), f'{fixed:.2f}', f'{variable:.2f}', str(unpaid)])
        total += net
    money(total)
    rows.append(['SCR', employer, routing, created.strftime('%Y-%m-%d'), created.strftime('%H%M'),
                 month.strftime('%m%Y'), str(len(employees)), f'{total:.2f}', 'AED', reference])
    output = io.StringIO(newline='')
    csv.writer(output, lineterminator='\r\n').writerows(rows)
    return output.getvalue().encode('ascii'), employer+created.strftime('%y%m%d%H%M%S')+'.SIF', total
