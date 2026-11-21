"""Count available R47 payroll inputs on a private, isolated database copy."""
import argparse
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from runtime_config import identifier


def monthly_period(value):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}', value):
        raise ValueError('Use a payroll month in YYYY-MM format')
    start = date.fromisoformat(value + '-01')
    return start, start.replace(day=monthrange(start.year, start.month)[1])


def matching_contracts(env, company_id, start, end):
    Employees = env['hr.employee']
    Versions = env['hr.version']
    if not env.user.has_group('hr.group_hr_manager') or company_id not in env.user.company_ids.ids:
        raise ValueError('The reviewer needs HR Manager access to the selected company')
    if 'jakh_wps_person_id' not in Employees._fields or not {
        'jakh_total_wage', 'jakh_end_of_service',
    } <= Versions._fields.keys():
        raise ValueError('The required JAKH salary and contract fields are unavailable')
    employees = Employees.with_context(active_test=False).search([('company_id', '=', company_id)])
    versions = employees.with_context(active_test=True)._get_versions_with_contract_overlap_with_period(start, end)
    matching = versions.filtered_domain([('company_id', '=', company_id)])
    return employees, matching, len(versions) - len(matching)


def payroll_inputs(env, company_id, start, end):
    employees, matching, excluded = matching_contracts(env, company_id, start, end)
    version_counts = Counter(version.employee_id.id for version in matching)
    scheduled = employees.browse(sorted(version_counts))
    person_ids = [employee.jakh_wps_person_id for employee in scheduled]
    valid_ids = [value for value in person_ids if value and re.fullmatch(r'[0-9]{14}', value)]
    return {
        'month': start.isoformat()[:7],
        'period_start': start.isoformat(),
        'period_end': end.isoformat(),
        'company_id': company_id,
        'read_only': True,
        'employees_with_contracts_in_period': len(scheduled),
        'active_roster_without_a_contract_in_period': sum(employee.active and employee.id not in version_counts
                                                          for employee in employees),
        'employees_with_multiple_contract_versions_in_period': sum(count > 1 for count in version_counts.values()),
        'contract_versions_in_period': len(matching),
        'version_company_mismatches_excluded': excluded,
        'versions_without_positive_basic_wage': sum(version.wage <= 0 for version in matching),
        'versions_without_end_of_service_basis': sum(not version.jakh_end_of_service for version in matching),
        'employees_without_wps_person_id': sum(not value for value in person_ids),
        'employees_with_unexpected_wps_person_id_format': sum(bool(value) for value in person_ids) - len(valid_ids),
        'duplicate_wps_person_id_groups': sum(count > 1 for count in Counter(valid_ids).values()),
    }


def approved_reduced_pay_days(env, company_id, employees, start, end):
    """Review whole-day calendar leave on the employer's synthetic payroll policy."""
    kinds = {}
    for basis in ('sick', 'maternity'):
        for stage, rate in (('half', 0.5), ('unpaid', 0.0)):
            kind = env.ref(f'jakh_resources.uae_leave_{basis}_{stage}', raise_if_not_found=False)
            if kind:
                kinds[kind.id] = rate
    leaves = env['hr.leave'].search([
        ('company_id', '=', company_id),
        ('employee_id', 'in', employees.ids),
        ('state', '=', 'validate'),
        ('request_date_from', '<=', end),
        ('request_date_to', '>=', start),
    ])
    days_by_employee = {}
    needs_review = set()
    for leave in leaves:
        kind = leave.work_entry_type_id
        expected_rate = kinds.get(kind.id)
        if expected_rate is None and kind.amount_rate == 1 and not kind.unpaid:
            continue
        employee = leave.employee_id.id
        if (expected_rate is None or kind.amount_rate != expected_rate
                or kind.count_days_as != 'calendar' or kind.request_unit != 'day'
                or leave.request_duration != 'full' or leave.source_leave_id
                or leave.output_leave_ids or leave.is_time_rule_trimmed
                or leave.number_of_days != (leave.request_date_to - leave.request_date_from).days + 1):
            needs_review.add(employee)
            continue
        first = max(start, leave.request_date_from)
        last = min(end, leave.request_date_to)
        dates = {first + timedelta(days=offset) for offset in range((last - first).days + 1)}
        recorded_days = days_by_employee.setdefault(employee, {})
        if dates.intersection(recorded_days):
            needs_review.add(employee)
        recorded_days.update(dict.fromkeys(dates, expected_rate))
    return days_by_employee, needs_review


def approved_recharge_inputs(env, company_id, employees, end):
    """Preview first instalments on eligible, audited UAE recharge records."""
    from odoo.addons.jakh_resources.models.payroll_calculation import Deduction

    through = datetime.combine(end + timedelta(days=1), time.min, ZoneInfo('Asia/Dubai'))
    cutoff = through.astimezone(timezone.utc).replace(tzinfo=None)
    recharges = env['jakh.employee.recharge'].search([
        ('employee_id', 'in', employees.ids), ('company_id', '=', company_id),
        ('date', '<=', end), ('state', '=', 'approved'), ('balance', '>', 0),
    ], order='date,id')
    # The named reviewer must see each original recharge. Read only its
    # immutable approval marker here because HR managers need not be auditors.
    events = env['jakh.audit.event'].sudo().search([
        ('company_id', '=', company_id), ('resource_model', '=', recharges._name),
        ('resource_id', 'in', recharges.ids), ('operation', '=', 'employee_recharge.approved'),
        ('create_date', '<', cutoff),
    ])
    approvals = {}
    for event in events:
        approvals.setdefault(event.resource_id, event)
    included = {}
    review = set()
    for recharge in recharges:
        event = approvals.get(recharge.id)
        advance = (recharge.source in ('advance', 'loan') and recharge.legal_basis == 'paid_for_employee'
                   and recharge.paid_date and recharge.paid_date <= end)
        damage = (recharge.source == 'accident' and recharge.legal_basis == 'damage'
                  and recharge.accident_id.fault == 'driver')
        if (recharge.amount_deducted or not (advance or damage) or not recharge.informed_date
                or recharge.informed_date > end or not recharge.approved_date
                or recharge.approved_date >= cutoff or not recharge.submitted_by_id
                or not event or event.actor_id != recharge.approved_by_id
                or event.actor_id == recharge.submitted_by_id
                or json.loads(event.details) != {'amount': recharge.amount, 'instalments': recharge.instalments}):
            review.add(recharge.employee_id.id)
            continue
        instalment = Decimal(str(recharge.instalment_amount))
        included.setdefault(recharge.employee_id.id, []).append(Deduction(
            str(recharge.id), 'damage' if damage else 'consented_loan',
            Decimal(str(recharge.balance)), instalment, instalment,
        ))
    return included, review


def fixed_pay_rehearsal(env, company_id, start, end, *, include_approved_leave=False,
                        include_approved_recharges=False):
    """Aggregate an AED fixed-wage calculation without payment instructions."""
    from odoo.addons.jakh_resources.models.payroll_calculation import ContractPay, monthly_pay

    _, versions, _ = matching_contracts(env, company_id, start, end)
    company = env['res.company'].browse(company_id)
    if company.country_id.code != 'AE' or company.currency_id.name != 'AED':
        raise ValueError('Select a UAE company using AED for this rehearsal')
    pay_days, leave_review = ({}, set())
    if include_approved_leave:
        pay_days, leave_review = approved_reduced_pay_days(
            env, company_id, versions.employee_id, start, end)
    recharges, recharge_review = ({}, set())
    if include_approved_recharges:
        recharges, recharge_review = approved_recharge_inputs(env, company_id, versions.employee_id, end)
    basic = allowances = Decimal('0.00')
    deducted = Decimal('0.00')
    valid, omitted = 0, 0
    unpaid_count = half_pay_count = 0
    recharge_count = 0
    for employee, employee_versions in versions.grouped('employee_id').items():
        if employee.id in leave_review or employee.id in recharge_review or any(
                not version.date_start or version.wage <= 0 for version in employee_versions):
            omitted += 1
            continue
        segments = [ContractPay(
            version.date_start, version.date_end or end, Decimal(str(version.wage)),
            sum((Decimal(str(value)) for value in (version.jakh_housing_allowance,
                version.jakh_transport_allowance, version.jakh_other_allowance)), Decimal(0)),
        ) for version in employee_versions]
        days = pay_days.get(employee.id, {})
        unpaid = [day for day, rate in days.items() if rate == 0]
        half_pay = [day for day, rate in days.items() if rate == 0.5]
        try:
            result = monthly_pay(start, min(s.start for s in segments),
                                 max(s.end for s in segments), segments,
                                 unpaid_days=unpaid, half_pay_days=half_pay,
                                 deductions=recharges.get(employee.id, ()))
        except ValueError:
            omitted += 1
            continue
        basic += result.basic
        allowances += result.allowances
        deducted += result.deducted
        recharge_count += sum(line.applied > 0 for line in result.deductions)
        unpaid_count += len(unpaid)
        half_pay_count += len(half_pay)
        valid += 1
    result = {'record_write_attempted':False,'payment_file_generated':False,
            'calendar_day_policy':'synthetic fixed pay only',
            'employees_calculated':valid,'employees_requiring_input_review':omitted,
            'basic_aed':str(basic),'allowances_aed':str(allowances),'gross_fixed_aed':str(basic+allowances)}
    if include_approved_leave:
        result.update(calendar_day_policy='synthetic fixed pay including supported approved leave',
                      unpaid_days_applied=unpaid_count, half_pay_days_applied=half_pay_count,
                      employees_with_leave_requiring_review=len(leave_review))
    if include_approved_recharges:
        result.update(recharge_instalments_previewed=recharge_count, deductions_aed=str(deducted),
                      net_preview_aed=str(basic+allowances-deducted),
                      employees_with_recharges_requiring_review=len(recharge_review))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--database', required=True)
    parser.add_argument('--company-id', required=True, type=int)
    parser.add_argument('--reviewer-id', required=True, type=int, help='Named HR Manager in the isolated copy')
    parser.add_argument('--month', required=True)
    parser.add_argument('--rehearse-fixed-pay', action='store_true', help='Calculate fixed pay only on the isolated copy')
    parser.add_argument('--include-approved-leave', action='store_true',
                        help='Apply supported full-day UAE leave to the fixed-pay rehearsal')
    parser.add_argument('--include-approved-recharges', action='store_true',
                        help='Preview eligible first instalments on approved, audited UAE recharges')
    args = parser.parse_args()
    if (args.include_approved_leave or args.include_approved_recharges) and not args.rehearse_fixed_pay:
        parser.error('Leave and recharge options require --rehearse-fixed-pay')
    try:
        identifier(args.database)
        start, end = monthly_period(args.month)
        if min(args.company_id, args.reviewer_id) < 1:
            raise ValueError('Enter a valid company and reviewer')
    except ValueError as error:
        parser.error(str(error))

    import odoo
    from odoo import api
    from odoo.exceptions import AccessError
    from odoo.orm.registry import Registry
    from odoo.tools import config

    if args.reviewer_id == odoo.SUPERUSER_ID:
        parser.error('Use a named HR Manager account')
    config.parse_config(['-c', str(args.config), '-d', args.database, '--no-http'], setup_logging=True)
    try:
        with Registry(args.database).cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
            env = api.Environment(cursor, args.reviewer_id, {'allowed_company_ids': [args.company_id]})
            if not env.user.exists() or not env.user.active or env.user.share:
                raise ValueError('Use an active internal HR Manager from the copy')
            result = payroll_inputs(env, args.company_id, start, end)
            if args.rehearse_fixed_pay:
                result['fixed_pay_rehearsal'] = fixed_pay_rehearsal(
                    env, args.company_id, start, end, include_approved_leave=args.include_approved_leave,
                    include_approved_recharges=args.include_approved_recharges)
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    except AccessError:
        parser.exit(1, 'The reviewer cannot read the required HR records.\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
