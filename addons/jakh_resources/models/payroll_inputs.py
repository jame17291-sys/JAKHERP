"""Company-scoped payroll input review and deterministic preview.

``payroll_review`` is the one place that decides what a month's payroll pays and why it cannot run: preparation,
the pre-check HR can run on any day of the month and the read-only rehearsal all use it. Every problem names the
employee, the record to open and the fix. A *stop* keeps the whole payroll from being prepared; a *note* is shown
and recorded, and the payroll still runs (for example a fine the company has not paid yet, deducted in a later month).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
import json
import re
from zoneinfo import ZoneInfo

from odoo.tools.float_utils import float_compare
from odoo.tools.translate import LazyTranslate

from .fleet_history import TOLLS
from .payroll_calculation import ContractPay, Deduction, monthly_pay

_lt = LazyTranslate('jakh_resources')
HALF = Decimal('0.5')


@dataclass
class PayrollIssue:
    """A record payroll cannot use as it stands: who, which record, what is wrong and how to fix it."""
    employee: object
    record: object
    problem: str
    fix: str
    stop: bool = True


@dataclass
class EmployeePay:
    employee: object
    start: object
    end: object
    pay: object
    paid_fractions: dict
    overtime: object = None
    # HR-06: the contract versions of the month, [(start, end, {component: monthly amount})], for the payslip lines.
    segments: tuple = ()


@dataclass
class PayrollReview:
    issues: list
    pays: list

    @property
    def stops(self):
        return [issue for issue in self.issues if issue.stop]

    @property
    def notes(self):
        return [issue for issue in self.issues if not issue.stop]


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


def _same(days, count):
    return not float_compare(days, count, precision_digits=2)


def _public_holiday_dates(leave):
    """The public holiday dates of the leave's company and schedule between its dates, in the employee's timezone,
    as the time off engine finds them."""
    # sudo: the public holidays and timezone of an employee whose approved leave the payroll reviewer reads.
    calendar = leave.sudo().resource_calendar_id
    holidays = leave.env['resource.calendar.leaves'].sudo().search([
        ('resource_id', '=', False), ('company_id', '=', leave.company_id.id),
        ('date_from', '<=', leave.date_to), ('date_to', '>=', leave.date_from)])
    zone = ZoneInfo(leave.employee_id.sudo()._get_tz())
    dates = set()
    for holiday in holidays.filtered(lambda holiday: not holiday.calendar_id or holiday.calendar_id == calendar):
        first = holiday.date_from.replace(tzinfo=timezone.utc).astimezone(zone).date()
        last = holiday.date_to.replace(tzinfo=timezone.utc).astimezone(zone).date()
        dates.update(first + timedelta(days=offset) for offset in range((last - first).days + 1))
    return dates


def _working_days(env, leave, kind):
    """The days a leave counted in working days takes, the way the time off engine counts them: the employee's
    working days, less public holidays (unless the type counts them) and other absences, but not the leave itself."""
    companies = sorted(set(env.companies.ids) | {leave.company_id.id})
    domain = ['&', ('count_as', '=', 'absence'), '&', ('company_id', 'in', companies),
              '|', ('holiday_id', '=', False), ('holiday_id', 'not in', (leave | leave.source_leave_id).ids)]
    # sudo: the working schedule of an employee whose approved leave the payroll reviewer reads.
    employee = leave.employee_id.sudo()
    work = employee.with_context(compute_leaves=not kind.include_public_holidays_in_duration)._list_work_time_per_day(
        leave.date_from, leave.date_to, calendar=leave.sudo().resource_calendar_id or None, domain=domain)
    return sorted(day for day, hours in work.get(employee.id, []) if hours > 0)


def _leave_days(env, leave, kind, settings):
    """[(date, 'am' | 'pm' | 'full', share of the day)] the leave takes, or a (problem, fix) pair.

    The leave takes the days it counts: every calendar day, or the working days, as its type says, less public
    holidays unless the type counts them. The rest days and public holidays between its first and last counted day
    are reduced like the days around them, unless the payroll settings pay them in full.
    """
    first, last = leave.request_date_from, leave.request_date_to
    name = leave.employee_id.name
    if not first or not last or first > last:
        return None, (env._(_lt('The time off of %(name)s has no valid dates.', name=name)),
                      env._(_lt('Open the time off and set its first and last day.')))
    # A type taken in half days starts in the morning or the afternoon and ends in the morning or the afternoon, as
    # the time off engine reads it; other types take whole days.
    from_period, to_period = 'am', 'pm'
    if kind.request_unit == 'half_day':
        from_period, to_period = leave.request_date_from_period or 'am', leave.request_date_to_period or 'pm'
    if first == last and from_period == to_period:
        if not _same(leave.number_of_days, 0.5):
            return None, (env._(_lt('The half day of time off of %(name)s does not count as half a day.', name=name)),
                          env._(_lt('Record a half day on a single working day.')))
        return [(first, from_period, HALF)], None
    if kind.count_days_as == 'calendar':
        holidays = set() if kind.include_public_holidays_in_duration else _public_holiday_dates(leave)
        counted = [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
        counted = [day for day in counted if day not in holidays]
    else:
        counted = _working_days(env, leave, kind)
    days = {day: (Decimal(1), 'full') for day in counted}
    if first != last and first in days and from_period == 'pm':
        days[first] = (HALF, 'pm')
    if first != last and last in days and to_period == 'am':
        days[last] = (HALF, 'am')
    total = sum((share for share, _period in days.values()), Decimal(0))
    if not _same(leave.number_of_days, float(total)):
        return None, (env._(_lt('The time off of %(name)s counts %(days)s days, but its dates hold %(counted)s days '
                                'of leave.', name=name, days='{:g}'.format(leave.number_of_days),
                                counted='{:g}'.format(total))),
                      env._(_lt('Check the employee\'s working schedule and public holidays, then record the time '
                                'off again.')))
    if counted and settings.rest_days_in_leave == 'reduced':
        for offset in range((counted[-1] - counted[0]).days + 1):
            days.setdefault(counted[0] + timedelta(days=offset), (Decimal(1), 'full'))
    return [(day, period, share) for day, (share, period) in sorted(days.items())], None


def leave_pay_fractions(env, company_id, employees, start, end, settings):
    """Approved time off that reduces pay: ({employee id: {date: part of the day still paid}}, issues).

    The leave type's pay rate decides: 100% is paid leave and does not concern payroll; 50% is half pay; 0% (marked
    unpaid) is unpaid, such as unpaid leave by agreement and Hajj or Umrah leave. Requests in hours, rates other than
    these and leave split by an attendance time rule are stops that name the request.
    """
    # sudo: payroll reads every approved time off of the company's employees whatever the preparer's own time off
    # rights (an HR manager need not be a time off officer); otherwise unpaid leave it cannot see would be paid.
    # Opening a request from the payroll check still checks the user's access.
    Leave = env['hr.leave'].sudo()
    leaves = Leave.search([
        ('company_id', '=', company_id), ('employee_id', 'in', employees.ids), ('state', '=', 'validate'),
        ('request_date_from', '<=', end), ('request_date_to', '>=', start),
    ], order='request_date_from, id')
    issues = []
    # A request nobody decided yet would be paid in full, and the check said that nothing stops the payroll (January 2027).
    for leave in Leave.search([
            ('company_id', '=', company_id), ('employee_id', 'in', employees.ids), ('state', 'in', ('confirm', 'validate1')),
            ('request_date_from', '<=', end), ('request_date_to', '>=', start)], order='request_date_from, id'):
        kind = leave.work_entry_type_id
        if kind.unpaid or Decimal(str(kind.amount_rate)) != 1:
            issues.append(PayrollIssue(
                leave.employee_id, leave,
                env._(_lt('%(name)s asked for %(type)s in this month and nobody decided it yet: these days would be paid in full.',
                          name=leave.employee_id.name, type=kind.name)),
                env._(_lt('Approve or refuse the request.'))))
    parts = defaultdict(lambda: defaultdict(list))
    for leave in leaves:
        kind = leave.work_entry_type_id
        rate = Decimal(str(kind.amount_rate))
        if rate == 1 and not kind.unpaid:
            continue
        employee = leave.employee_id
        problem = None
        if not (rate == 0 and kind.unpaid or rate == HALF and not kind.unpaid):
            problem = (env._(_lt('The time off of %(name)s is of the type %(type)s, which pays %(rate)s of the wage. '
                                 'Payroll pays leave types at full pay, half pay or unpaid.',
                                 name=employee.name, type=kind.name, rate='{:g}%'.format(float(rate) * 100))),
                       env._(_lt('Set the leave type\'s pay rate to 100, 50 or 0 percent (0 percent with "Is Unpaid"), '
                                 'or record the time off with another type.')))
        elif leave.source_leave_id or leave.output_leave_ids or leave.is_time_rule_trimmed:
            problem = (env._(_lt('The time off of %(name)s was split or shortened by an attendance time rule.',
                                 name=employee.name)),
                       env._(_lt('Record the reduced-pay time off as whole or half days without a time rule.')))
        elif kind.request_unit == 'hour' or leave.request_duration == 'specific':
            problem = (env._(_lt('The time off of %(name)s is recorded in hours.', name=employee.name)),
                       env._(_lt('Record reduced-pay time off in whole or half days.')))
        else:
            days, problem = _leave_days(env, leave, kind, settings)
        if problem:
            issues.append(PayrollIssue(employee, leave, *problem))
            continue
        for day, period, share in days:
            if start <= day <= end:
                parts[employee.id][day].append((leave, period, share * (1 - rate)))
    fractions = {}
    reported = set()
    for employee_id, by_day in parts.items():
        for day, entries in sorted(by_day.items()):
            periods = sorted(period for _, period, _ in entries)
            if len(entries) > 1 and periods != ['am', 'pm']:
                for leave in {entry[0] for entry in entries} - reported:
                    reported.add(leave)
                    issues.append(PayrollIssue(
                        leave.employee_id, leave,
                        env._(_lt('The time off of %(name)s overlaps another reduced-pay time off on %(day)s.',
                                  name=leave.employee_id.name, day=day.isoformat())),
                        env._(_lt('Refuse or correct one of the overlapping requests.'))))
                continue
            withheld = sum((entry[2] for entry in entries), Decimal(0))
            if withheld:
                fractions.setdefault(employee_id, {})[day] = max(Decimal(1) - withheld, Decimal(0))
    return fractions, issues


def recharge_deductions(env, company_id, employees, end, settings):
    """Deductions from salary due in the period: ({employee id: [Deduction]}, issues).

    Salary advances and loans the company paid, and accident damage where our driver was at fault, as before. A
    traffic or parking fine is deducted once the company has paid it by the end of the month and the employee's
    written consent is attached. Road tolls are the company's unless the payroll settings say otherwise. A deduction
    that is not due yet (approved, told or paid after the month) is a note and waits for a later month; an approval
    that does not match its audit record, or a deduction without a legal basis, is a stop.
    """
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
    issues = []

    def stop(recharge, problem, fix):
        issues.append(PayrollIssue(recharge.employee_id, recharge, problem, fix))

    def note(recharge, problem, fix):
        issues.append(PayrollIssue(recharge.employee_id, recharge, problem, fix, stop=False))

    for recharge in recharges:
        name, reference = recharge.employee_id.name, recharge.name
        if recharge.approved_date and recharge.approved_date >= cutoff:
            note(recharge, env._(_lt('%(reference)s for %(name)s was approved after the end of the month.',
                                     reference=reference, name=name)),
                 env._(_lt('Nothing to do: it is deducted from a later month.')))
            continue
        event = approvals.get(recharge.id)
        if (not recharge.approved_date or not recharge.informed_date or not recharge.submitted_by_id
                or not event or event.actor_id != recharge.approved_by_id
                or event.actor_id == recharge.submitted_by_id
                or json.loads(event.details) != {'amount': recharge.amount, 'instalments': recharge.instalments}):
            stop(recharge, env._(_lt('The approval of %(reference)s for %(name)s does not match its audit record.',
                                     reference=reference, name=name)),
                 env._(_lt('Cancel it and record it again, for approval by a second HR manager.')))
            continue
        if recharge.informed_date > end:
            note(recharge, env._(_lt('%(name)s was told about %(reference)s after the end of the month.',
                                     reference=reference, name=name)),
                 env._(_lt('Nothing to do: it is deducted from a later month.')))
            continue
        category = 'consented_loan'
        if recharge.source in ('advance', 'loan'):
            if recharge.legal_basis != 'paid_for_employee':
                stop(recharge, env._(_lt('%(reference)s for %(name)s is an advance or a loan, but is deducted as '
                                         'damage.', reference=reference, name=name)),
                     env._(_lt('Cancel it and record it again as an amount paid for the employee.')))
                continue
            if not recharge.paid_date:
                stop(recharge, env._(_lt('%(reference)s for %(name)s has no date on which the company paid the '
                                         'employee.', reference=reference, name=name)),
                     env._(_lt('Record when the company paid the advance or loan.')))
                continue
            if recharge.paid_date > end:
                note(recharge, env._(_lt('The company paid %(reference)s to %(name)s after the end of the month.',
                                         reference=reference, name=name)),
                     env._(_lt('Nothing to do: it is deducted from a later month.')))
                continue
        elif recharge.source == 'accident':
            category = 'damage'
            if recharge.legal_basis != 'damage' or recharge.accident_id.fault != 'driver':
                stop(recharge, env._(_lt('%(reference)s for %(name)s is accident damage, but our driver is not '
                                         'recorded as the only one at fault.', reference=reference, name=name)),
                     env._(_lt('Record who was at fault on the accident, or cancel the recharge.')))
                continue
        elif recharge.source == 'fine':
            fine = recharge.fine_id
            if not fine:
                stop(recharge, env._(_lt('%(reference)s for %(name)s is for a fine, but no fine is linked to it.',
                                         reference=reference, name=name)),
                     env._(_lt('Cancel it, record the fine in the vehicle\'s history and recharge it from there.')))
                continue
            if fine.kind in TOLLS and not settings.deduct_road_tolls:
                note(recharge, env._(_lt('%(reference)s for %(name)s is a road toll. Tolls are the company\'s, so '
                                         'payroll does not deduct it.', reference=reference, name=name)),
                     env._(_lt('Cancel the recharge, or change the payroll settings if tolls are to be deducted.')))
                continue
            if recharge.legal_basis != 'paid_for_employee':
                stop(recharge, env._(_lt('%(reference)s for %(name)s is a fine, but is deducted as damage.',
                                         reference=reference, name=name)),
                     env._(_lt('Cancel it and record it again as an amount paid for the employee.')))
                continue
            if fine.state != 'paid' or not fine.paid_date or fine.paid_date > end:
                note(recharge, env._(_lt('The company had not paid fine %(fine)s by the end of the month, so '
                                         '%(reference)s for %(name)s is not deducted yet.',
                                         fine=fine.name, reference=reference, name=name)),
                     env._(_lt('Mark the fine paid once the company pays it.')))
                continue
            if not recharge.consent_attachment_ids:
                note(recharge, env._(_lt('%(reference)s for %(name)s has no written consent attached, so it is not '
                                         'deducted.', reference=reference, name=name)),
                     env._(_lt('Attach the employee\'s signed consent to the recharge.')))
                continue
        else:
            stop(recharge, env._(_lt('%(reference)s for %(name)s is an "other" deduction, which has no legal basis '
                                     'payroll can apply.', reference=reference, name=name)),
                 env._(_lt('Cancel it, or record it as an advance, a loan, a fine or accident damage.')))
            continue
        instalment = Decimal(str(recharge.instalment_amount))
        included.setdefault(recharge.employee_id.id, []).append(Deduction(
            str(recharge.id), category, Decimal(str(recharge.balance)), instalment, instalment))
    return included, issues


def _contract_problem(env, employee, error):
    name = employee.name
    message = str(error)
    if message == 'There is no dated contract for part of this pay period':
        return (env._(_lt('Part of the month has no contract for %(name)s.', name=name)),
                env._(_lt('Correct the contract dates so they cover the month without a gap.')))
    if message == 'Overlapping contract ranges in payroll period':
        return (env._(_lt('Two contracts of %(name)s cover the same days.', name=name)),
                env._(_lt('Correct the contract dates so they do not overlap.')))
    return (env._(_lt('The pay of %(name)s could not be worked out from the dated contract and time off (%(error)s).',
                      name=name, error=message)),
            env._(_lt('Check the contract dates and the reduced-pay time off of the month.')))


def payroll_review(env, company_id, start, end, *, include_leave=True, include_recharges=True, include_overtime=True):
    """Everything a month's payroll would pay, and every record that stops or concerns it."""
    company = env['res.company'].browse(company_id)
    settings = env['jakh.payroll.settings']._for_company(company)
    employees, versions, _ = matching_contracts(env, company_id, start, end)
    grouped = versions.grouped('employee_id')
    issues = []
    for employee in employees:
        if employee.active and employee not in grouped:
            issues.append(PayrollIssue(employee, employee,
                env._(_lt('%(name)s has no contract for this month.', name=employee.name)),
                env._(_lt('Add a contract covering the month, or archive the employee if they have left.'))))
    if not grouped and not issues:
        issues.append(PayrollIssue(employees.browse(), company,
            env._(_lt('No employee of %(company)s has a contract for this month.', company=company.name)),
            env._(_lt('Add the employees\' contracts first.'))))
    fractions, deductions = {}, {}
    if include_leave:
        fractions, leave_issues = leave_pay_fractions(env, company_id, versions.employee_id, start, end, settings)
        issues += leave_issues
    if include_recharges:
        deductions, recharge_issues = recharge_deductions(env, company_id, versions.employee_id, end, settings)
        issues += recharge_issues
    overtime = {}
    if include_overtime:
        # Imported here: payroll_overtime extends the payslip, so it must load after payroll.py, which imports this.
        from .payroll_overtime import overtime_review
        # HR-03: the month's approved overtime by band, paid as variable pay (payroll_overtime).
        overtime, overtime_issues = overtime_review(
            env, versions.employee_id, start, end, settings,
            lambda employee, record, problem, fix, stop: PayrollIssue(employee, record, problem, fix, stop=stop))
        issues += overtime_issues
    stopped = {issue.employee.id for issue in issues if issue.stop and issue.employee}
    pays = []
    for employee, contracts in grouped.items():
        if any(not version.date_start or version.wage <= 0 for version in contracts):
            issues.append(PayrollIssue(employee, employee,
                env._(_lt('A contract of %(name)s has no start date or basic wage.', name=employee.name)),
                env._(_lt('Set the contract\'s start date and basic wage.'))))
            continue
        segments = [ContractPay(version.date_start, version.date_end or end, Decimal(str(version.wage)),
                    sum((Decimal(str(value)) for value in (version.jakh_housing_allowance,
                        version.jakh_transport_allowance, version.jakh_other_allowance)), Decimal(0)))
                    for version in contracts]
        employed_from, employed_through = min(s.start for s in segments), max(s.end for s in segments)
        # Time off outside the employment (before joining, after leaving) changes nothing.
        days = {day: paid for day, paid in fractions.get(employee.id, {}).items()
                if employed_from <= day <= employed_through}
        try:
            extra = overtime.get(employee.id)
            pay = monthly_pay(start, employed_from, employed_through, segments, paid_fractions=days,
                              variable=extra.total if extra else Decimal(0),
                              deductions=deductions.get(employee.id, ()))
        except ValueError as error:
            issues.append(PayrollIssue(employee, employee, *_contract_problem(env, employee, error)))
            continue
        if pay.gross < 0 or pay.net < 0:
            issues.append(PayrollIssue(employee, employee,
                env._(_lt('The pay of %(name)s comes to less than nothing.', name=employee.name)),
                env._(_lt('Check the contract and the deductions of the month.'))))
            continue
        if employee.id not in stopped:
            pays.append(EmployeePay(employee, max(start, employed_from), min(end, employed_through), pay, days,
                                    overtime.get(employee.id), tuple(
                (version.date_start, version.date_end or end, {
                    'basic': version.wage, 'housing': version.jakh_housing_allowance,
                    'transport': version.jakh_transport_allowance, 'other_allowance': version.jakh_other_allowance})
                for version in contracts)))
    return PayrollReview(issues, pays)


def fixed_pay_rehearsal(env, company_id, start, end, *, include_approved_leave=False,
                        include_approved_recharges=False):
    """Aggregate an AED fixed-wage calculation without payment instructions."""
    company = env['res.company'].browse(company_id)
    if company.country_id.code != 'AE' or company.currency_id.name != 'AED':
        raise ValueError('Select a UAE company using AED for this rehearsal')
    review = payroll_review(env, company_id, start, end, include_leave=include_approved_leave,
                            include_recharges=include_approved_recharges, include_overtime=False)
    stopped = {issue.employee.id for issue in review.stops if issue.employee}
    leave_stops = {issue.employee.id for issue in review.stops
                   if issue.employee and issue.record._name == 'hr.leave'}
    recharge_stops = {issue.employee.id for issue in review.stops
                      if issue.employee and issue.record._name == 'jakh.employee.recharge'}
    basic = allowances = deducted = Decimal('0.00')
    unpaid_count = partial_count = recharge_count = 0
    for line in review.pays:
        basic += line.pay.basic
        allowances += line.pay.allowances
        deducted += line.pay.deducted
        recharge_count += sum(item.applied > 0 for item in line.pay.deductions)
        unpaid_count += sum(paid == 0 for paid in line.paid_fractions.values())
        partial_count += sum(0 < paid < 1 for paid in line.paid_fractions.values())
    result = {'record_write_attempted':False,'payment_file_generated':False,
            'calendar_day_policy':'synthetic fixed pay only',
            'employees_calculated':len(review.pays),'employees_requiring_input_review':len(stopped),
            'basic_aed':str(basic),'allowances_aed':str(allowances),'gross_fixed_aed':str(basic+allowances)}
    if include_approved_leave:
        result.update(calendar_day_policy='synthetic fixed pay including supported approved leave',
                      unpaid_days_applied=unpaid_count, half_pay_days_applied=partial_count,
                      employees_with_leave_requiring_review=len(leave_stops))
    if include_approved_recharges:
        result.update(recharge_instalments_previewed=recharge_count, deductions_aed=str(deducted),
                      net_preview_aed=str(basic+allowances-deducted),
                      employees_with_recharges_requiring_review=len(recharge_stops))
    return result
