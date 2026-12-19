"""HR-08 (HR Phase 1, December 2026): what a month's payroll costs against the labour charged to projects.

Pure arithmetic, no ORM: the report model (payroll_labour) gathers the figures per employee and this module puts them
side by side. Payroll cost is the payslip's gross pay (overtime included) plus the month's end-of-service cost
(gratuity provision movement and any savings-scheme contribution) and leave salary provision movement. Project labour
is the month's project timesheet cost (hours x the employee's hourly cost). The gap is what payroll cost and no
project carries. Report only: nothing is posted. HR-13 is meant to close the gap.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal('0.01')
ZERO = Decimal('0.00')
HUNDRED = Decimal(100)


def money(value):
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class GapRow:
    employee: object
    gross: Decimal
    overtime: Decimal
    end_of_service: Decimal
    leave: Decimal
    payroll_cost: Decimal
    hours: Decimal
    project_cost: Decimal
    charged_cost: Decimal
    gap: Decimal
    covered: object          # Decimal percent of payroll cost carried by projects, or None without payroll cost
    note: object             # 'no_payslip', 'no_project_time', 'no_hourly_cost' or None


def gap_rows(payslips, provisions, time):
    """One row per employee, sorted by the key given for each.

    ``payslips``: {employee: {'gross', 'overtime'}}; ``provisions``: {employee: {'end_of_service', 'leave'}};
    ``time``: {employee: {'hours', 'cost', 'charged'}}. Employees may appear in any of the three.
    """
    rows = []
    for employee in set(payslips) | set(provisions) | set(time):
        slip, provision, booked = payslips.get(employee, {}), provisions.get(employee, {}), time.get(employee, {})
        gross, overtime = money(slip.get('gross')), money(slip.get('overtime'))
        end_of_service, leave = money(provision.get('end_of_service')), money(provision.get('leave'))
        hours = Decimal(str(booked.get('hours') or 0)).quantize(CENT, rounding=ROUND_HALF_UP)
        cost, charged = money(booked.get('cost')), money(booked.get('charged'))
        payroll_cost = gross + end_of_service + leave
        note = ('no_payslip' if employee not in payslips and hours else
                'no_hourly_cost' if hours and not cost else
                'no_project_time' if employee in payslips and not hours else None)
        covered = (cost * HUNDRED / payroll_cost).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP) \
            if payroll_cost > 0 else None
        rows.append(GapRow(employee, gross, overtime, end_of_service, leave, payroll_cost, hours, cost, charged,
                           payroll_cost - cost, covered, note))
    return rows


def totals(rows):
    """The company's totals, with the share of payroll cost that projects carry."""
    payroll_cost = sum((row.payroll_cost for row in rows), ZERO)
    project_cost = sum((row.project_cost for row in rows), ZERO)
    return {'payroll_cost': payroll_cost, 'project_cost': project_cost, 'gap': payroll_cost - project_cost,
            'covered': (project_cost * HUNDRED / payroll_cost).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
            if payroll_cost > 0 else None}
