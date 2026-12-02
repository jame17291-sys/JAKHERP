"""UAE private-sector leave in the demonstration (release R44, 18 November 2026).

The owner found People & HR › Time Off › My Allocations offering only "Compensatory Time Off". jakh_resources
20.0.1.22.0 adds the UAE private-sector leave types of Federal Decree-Law No. 33 of 2021 (annual, sick in three pay
stages, maternity in three, parental, bereavement, study, Hajj or Umrah, national service, unpaid by agreement) and two
annual leave accrual plans, as product data for every database. The demonstration still holds its history on the
engine's generic types with European payroll codes ("Legal leave employee" 016.00 as annual leave, "Guaranted monthly
wage illness" 013.00 as sick leave), each present twice (UAE and no country). This phase, in the demonstration
database only:

- moves the records of those types onto the UAE types, keeping every record: leaves, allocations, the leaves' calendar
  entries and the fictional accrual plan of 016.00 go to "Annual leave"; 013.00 sick leave (each within its first 15
  days of the service year) to "Sick leave (full pay)"; 158.00 to "Unpaid leave (by agreement)"; the no-country
  "Compensatory Time Off" to the UAE one. Only the type reference changes (SQL, so nothing is recomputed): every
  duration, state, date and description stays, and each employee's balances and the counts per state are compared
  before and after (refused if anything differs);
- hides every other time type from the time off and allocation pickers of the demonstration companies (the
  types stay, active, with their records): only the UAE leave types and the UAE "Compensatory Time Off" are offered;
- adds four fictional examples, approved by the HR manager on UAE working days in the past: a parental leave (5
  working days after a birth), a bereavement leave (3 days from the date of death), a sick leave crossing into half
  pay (15 days with full pay in the service year, then 3 more with full pay and 3 with half pay) and a maternity
  leave (45 days with full pay, then 15 with half pay).

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Accounting and project-control facts must be unchanged. Default rolls back. Recorded in KEY; a replay finds it and
changes nothing. verify() is read-only.
"""
import json
from datetime import date, timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta
from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_leave.v1'
STAGE = 'leave'
UAE_TYPES = ('uae_leave_annual', 'uae_leave_sick_full', 'uae_leave_sick_half', 'uae_leave_sick_unpaid',
             'uae_leave_maternity_full', 'uae_leave_maternity_half', 'uae_leave_maternity_unpaid', 'uae_leave_parental',
             'uae_leave_bereavement', 'uae_leave_study', 'uae_leave_hajj_umrah', 'uae_leave_national_service',
             'uae_leave_unpaid')
# Types an employee requests in My Allocations, and types requested without an allocation.
REQUESTED = ('uae_leave_parental', 'uae_leave_bereavement', 'uae_leave_study', 'uae_leave_hajj_umrah',
             'uae_leave_national_service')
FREE = ('uae_leave_sick_full', 'uae_leave_sick_half', 'uae_leave_sick_unpaid', 'uae_leave_maternity_full',
        'uae_leave_maternity_half', 'uae_leave_maternity_unpaid', 'uae_leave_unpaid')
COMPENSATORY = 'LEAVE105'
# Engine type code -> the UAE type taking over its records (None: the UAE twin of the same code).
MOVES = {'016.00': 'uae_leave_annual', '013.00': 'uae_leave_sick_full', '158.00': 'uae_leave_unpaid', COMPENSATORY: None}
BALANCE_KEYS = ('max_leaves', 'leaves_taken', 'virtual_leaves_taken', 'remaining_leaves', 'virtual_remaining_leaves',
                'leaves_requested', 'leaves_approved')
STATES = ('confirm', 'validate1', 'validate', 'refuse', 'cancel')
# Fictional people of the sales demo for the examples, in order of preference (first that fits).
EXAMPLE_PEOPLE = {
    'maternity': ('Noor Fatima', 'Salma Khalil', 'Rachel Dsouza', 'Deepa Krishnan', 'Sneha Kulkarni'),
    'parental': ('Hamza Tariq', 'Kevin Fernandes', 'Dinesh Rao', 'Hani Barakat'),
    'bereavement': ('Kareem Mostafa', 'Bilal Chaudhry', 'Ajay Thakur', 'Wasim Qadir'),
    'sick': ('Shafiq Rahman', 'Prakash Iyer', 'Gaurav Malhotra', 'Abdul Basit', 'Kevin Fernandes'),
}
RECENT = 21  # the demo's attendance and recent timesheets cover the last three weeks: examples end before them


def uae_types(env):
    """{xmlid name: UAE leave type}; refused when the product data is missing (module not upgraded)."""
    out = {}
    for name in UAE_TYPES:
        kind = env.ref('jakh_resources.' + name, raise_if_not_found=False)
        if not kind:
            raise UserError('The UAE leave types of jakh_resources 20.0.1.22.0 are missing; upgrade first (leave).')
        out[name] = kind
    return out


def compensatory(env):
    kind = env['hr.work.entry.type'].sudo().search([('code', '=', COMPENSATORY), ('country_id.code', '=', 'AE')], limit=1)
    if not kind:
        raise UserError('The UAE "Compensatory Time Off" type is missing; nothing was changed (leave).')
    return kind


def offered_set(env):
    """The time types the demonstration offers: the UAE leave types and the UAE compensatory time off."""
    return env['hr.work.entry.type'].union(uae_types(env).values()) | compensatory(env)


def groups(env):
    """[(code, old types, UAE type)] for every engine code whose records move."""
    Types = env['hr.work.entry.type'].sudo().with_context(active_test=False)
    types, out = uae_types(env), []
    for code, target in MOVES.items():
        new = types[target] if target else compensatory(env)
        old = Types.search([('code', '=', code), ('country_id', 'in', [False, env.ref('base.ae').id])]) - new
        if old:
            out.append((code, old, new))
    return out


def counts(env, table, type_ids=None, ids=None):
    """{state: [records, days]} of hr_leave / hr_leave_allocation rows on these types (or with these ids)."""
    column = 'number_of_days'
    where = SQL('work_entry_type_id = ANY(%s)', list(type_ids)) if type_ids is not None else SQL('id = ANY(%s)', list(ids))
    env.cr.execute(SQL('SELECT state, count(*), coalesce(sum(%s), 0) FROM %s WHERE %s GROUP BY state ORDER BY state',
                       SQL.identifier(column), SQL.identifier(table), where))
    return {state: [number, round(float(days), 4)] for state, number, days in env.cr.fetchall()}


def balances(env, types, dates, employees=None, ignored=()):
    """{employee id: {date: [values of BALANCE_KEYS]}} summed over `types`, for every employee with a leave or an
    allocation of these types (or the given ones); leaves in `ignored` are left out."""
    env.flush_all()
    if employees is None:
        env.cr.execute(SQL('SELECT employee_id FROM hr_leave WHERE work_entry_type_id = ANY(%s) UNION '
                           'SELECT employee_id FROM hr_leave_allocation WHERE work_entry_type_id = ANY(%s)', types.ids, types.ids))
        employees = sorted(row[0] for row in env.cr.fetchall())
    employees = env['hr.employee'].with_context(active_test=False).browse(employees)
    out = {}
    for on in dates:
        env.invalidate_all()
        data = types.with_context(ignored_leave_ids=list(ignored)).get_allocation_data(employees, on)
        for employee in employees:
            total = [0.0] * len(BALANCE_KEYS)
            for _name, values, _requires, _type in data[employee]:
                total = [round(total[i] + float(values[key] or 0), 4) for i, key in enumerate(BALANCE_KEYS)]
            out.setdefault(str(employee.id), {})[str(on)] = total
    return out


def history_ids(env, moving):
    """{code: {model: ids}}: every leave and allocation on each group's UAE type (after the move: its whole history)."""
    out = {}
    for code, _old, new in moving:
        out[code] = {model: sorted(env[model].sudo().with_context(active_test=False).search([('work_entry_type_id', '=', new.id)]).ids)
                     for model in ('hr.leave', 'hr.leave.allocation')}
    return out


def snapshot(env, moving, dates, after=False):
    """Counts per state and per-employee balances of each moving group: on the old types and the UAE type before
    (the UAE compensatory time off already holds records), on the UAE type after."""
    out = {}
    for code, old, new in moving:
        kinds = new if after else old | new
        out[code] = {'leaves': counts(env, 'hr_leave', kinds.ids), 'allocations': counts(env, 'hr_leave_allocation', kinds.ids),
                     'balances': balances(env, kinds.sudo(), dates)}
    return out


def move(env, moving):
    """Point the records of each group at its UAE type (the type reference only; nothing recomputed)."""
    env.flush_all()
    moved = {'hr.leave': [], 'hr.leave.allocation': [], 'resource.calendar.leaves': [], 'hr.leave.accrual.plan': []}
    for _code, old, new in moving:
        for model, table in (('hr.leave', 'hr_leave'), ('hr.leave.allocation', 'hr_leave_allocation'),
                             ('hr.leave.accrual.plan', 'hr_leave_accrual_plan')):
            env.cr.execute(SQL('UPDATE %s SET work_entry_type_id = %s WHERE work_entry_type_id = ANY(%s) RETURNING id',
                               SQL.identifier(table), new.id, old.ids))
            moved[model] += [row[0] for row in env.cr.fetchall()]
        # The calendar entries of those leaves (their absences in the working schedules).
        env.cr.execute(SQL('UPDATE resource_calendar_leaves SET work_entry_type_id = %s WHERE work_entry_type_id = ANY(%s) '
                           'AND holiday_id IS NOT NULL RETURNING id', new.id, old.ids))
        moved['resource.calendar.leaves'] += [row[0] for row in env.cr.fetchall()]
    env.invalidate_all()
    return {model: sorted(ids) for model, ids in moved.items()}


def references(env, types):
    """{model.field: rows} still pointing at these types, over every stored relation to time types."""
    out = {}
    for field in env['ir.model.fields'].sudo().search([('ttype', '=', 'many2one'), ('relation', '=', 'hr.work.entry.type'),
                                                       ('store', '=', True)]):
        Model = env.get(field.model)
        if Model is None or not Model._auto or Model._abstract or Model._transient:
            continue
        env.cr.execute(SQL('SELECT count(*) FROM %s WHERE %s = ANY(%s)', SQL.identifier(Model._table),
                           SQL.identifier(field.name), types.ids))
        number = env.cr.fetchone()[0]
        if number:
            out['%s.%s' % (field.model, field.name)] = number
    return out


def demo_countries(env):
    return env['res.company'].sudo().search([]).country_id


def hide(env, keep):
    """Every other time type of the demonstration companies' countries (and with no country) leaves the time off and
    allocation pickers; it stays active with its records."""
    countries = demo_countries(env)
    hidden = env['hr.work.entry.type'].sudo().search([('time_off_selectable', '=', True), ('id', 'not in', keep.ids),
                                                      ('country_id', 'in', countries.ids + [False])])
    rows = sorted('%s/%s %s' % (kind.country_id.code or '-', kind.code, kind.name) for kind in hidden)
    hidden.with_context(tracking_disable=True, mail_notrack=True).write({'time_off_selectable': False})
    return rows


def employee_user(env, company):
    """An internal user with an employee in the company who is not a time off officer (what an employee sees)."""
    officer = env.ref('hr_holidays.group_hr_holidays_user')
    for employee in env['hr.employee'].sudo().search([('company_id', '=', company.id), ('user_id', '!=', False)], order='name'):
        user = employee.user_id
        if user.active and not user.share and officer not in user.all_group_ids and company in user.company_ids:
            return user, employee
    raise UserError('No employee user without time off rights in %s; nothing to check (leave).' % company.name)


def hr_manager(env):
    preset = env['jakh.access.preset'].sudo().search([('code', '=', 'hr_manager')], limit=1)
    user = env['jakh.view.as']._prepared_user(preset) if preset else env['res.users']
    if not user or not user.has_group('hr_holidays.group_hr_holidays_manager'):
        raise UserError('The HR Manager View-as account is missing or cannot manage time off (leave).')
    return user


def offered(env, user, employee, company):
    """{'time_off': codes, 'allocation': codes, 'accrual_plan': codes} the user's pickers offer for this employee."""
    env.invalidate_all()
    scoped = dict(allowed_company_ids=[company.id], tz='Asia/Dubai')
    leave = env['hr.leave'].with_user(user).with_context(**scoped).new({'employee_id': employee.id})
    allocation = env['hr.leave.allocation'].with_user(user).with_context(**scoped).new({'employee_id': employee.id})
    out = {'time_off': leave.allowed_work_entry_type_ids.filtered('time_off_selectable'),
           'allocation': allocation.allowed_work_entry_type_ids.filtered('time_off_selectable')}
    if user.has_group('hr_holidays.group_hr_holidays_manager'):
        out['accrual_plan'] = env['hr.leave.accrual.plan'].with_user(user).with_context(**scoped).new(
            {'company_id': company.id}).allowed_work_entry_type_ids
    # A new record's values are new records: compare their origins.
    return {picker: kinds._origin.sudo() for picker, kinds in out.items()}


def check_offers(env, company, keep, types):
    """Both pickers of the HR manager and of an employee offer only the UAE types; the employee may request the
    event-based UAE allocations."""
    result = {}
    names = lambda kinds: sorted(kinds.mapped('code'))
    hr = hr_manager(env)
    user, employee = employee_user(env, company)
    for label, actor in (('hr_manager', hr), ('employee', user)):
        pickers = offered(env, actor, employee, company)
        extra = {picker: names(kinds - keep) for picker, kinds in pickers.items() if kinds - keep}
        if extra:
            raise UserError('Time types other than the UAE ones are still offered to %s: %s (leave).' % (actor.login, extra))
        result[label] = {'login': actor.login, **{picker: names(kinds) for picker, kinds in pickers.items()}}
    requested = env['hr.work.entry.type'].union(types[name] for name in REQUESTED) | compensatory(env)
    free = env['hr.work.entry.type'].union(types[name] for name in FREE)
    pickers = offered(env, user, employee, company)
    if requested - pickers['allocation'] or free - pickers['time_off']:
        raise UserError('An employee is not offered the UAE leave types: %s (leave).' % result['employee'])
    return result


def _calendar_days(start, count, holidays):
    """(first, last) of `count` calendar days from `start`, public holidays not counted (they extend the leave)."""
    day, taken = start, 0
    while True:
        if day not in holidays:
            taken += 1
            if taken == count:
                return start, day
        day += timedelta(days=1)


def _working_days(start, count, holidays):
    """(first, last) of `count` Monday-to-Friday working days from `start`, public holidays skipped."""
    from uae_calendar import working_days
    days = working_days(start, count)
    if any(day in holidays for day in days):
        raise UserError('The UAE calendar and the company holidays disagree (leave).')
    return days[0], days[-1]


def _working_day(day, holidays):
    while day.weekday() > 4 or day in holidays:
        day += timedelta(days=1)
    return day


class Examples:
    """The four fictional examples, created and approved by the HR manager in the sales demo company."""

    def __init__(self, env, company, types, hr, today, excluded):
        self.env, self.company, self.types, self.today = env, company, types, today
        self.hr = env['hr.leave'].with_user(hr).with_context(allowed_company_ids=[company.id], tz='Asia/Dubai')
        self.last = today - timedelta(days=RECENT)
        self.excluded, self.used = excluded, set()
        # The company's public holidays (from the UAE calendar), as local dates: Dubai is UTC + 4.
        self.holidays = set()
        Holidays = env['resource.calendar.leaves'].sudo().search([('resource_id', '=', False), ('holiday_id', '=', False),
                                                                 ('company_id', '=', company.id)])
        for holiday in Holidays:
            day, end = (holiday.date_from + timedelta(hours=4)).date(), (holiday.date_to + timedelta(hours=4)).date()
            while day <= end:
                self.holidays.add(day)
                day += timedelta(days=1)

    def busy(self, employee, first, last):
        """The employee has time off (not refused or cancelled) between these days."""
        return bool(self.env['hr.leave'].sudo().search_count([
            ('employee_id', '=', employee.id), ('state', 'not in', ('refuse', 'cancel')),
            ('request_date_from', '<=', last), ('request_date_to', '>=', first)]))

    def person(self, kind, fits):
        """The first preferred fictional person, not used by another example, who fits (free on the example's days)."""
        Employees = self.env['hr.employee'].sudo()
        for name in EXAMPLE_PEOPLE[kind]:
            employee = Employees.search([('name', '=', name), ('company_id', '=', self.company.id)], limit=1)
            if employee and employee.id not in self.used and employee.id not in self.excluded and fits(employee):
                self.used.add(employee.id)
                return employee
        raise UserError('No fictional person fits the %s leave example (leave).' % kind)

    def leave(self, employee, kind, first, last, name, days):
        leave = self.hr.create({'name': name, 'employee_id': employee.id, 'work_entry_type_id': self.types[kind].id,
                                'request_date_from': first, 'request_date_to': last})
        if leave.number_of_days != days:
            raise UserError('The %s example counts %s days, not %s (leave).' % (kind, leave.number_of_days, days))
        for _step in range(2):  # HR's own entries may be approved at once; else one or two approvals
            if leave.state != 'validate':
                leave.action_approve()
        if leave.state != 'validate':
            raise UserError('The %s example was not approved (leave).' % kind)
        return leave

    def allocation(self, employee, kind, first, last, name, days):
        allocation = self.env['hr.leave.allocation'].with_user(self.hr.env.user).with_context(self.hr.env.context).create({
            'name': name, 'employee_id': employee.id, 'work_entry_type_id': self.types[kind].id,
            'number_of_days': days, 'date_from': first, 'date_to': last})
        if allocation.state != 'validate':
            allocation.action_approve()
        if allocation.state != 'validate':
            raise UserError('The %s allocation was not approved (leave).' % kind)
        return allocation

    def maternity(self):
        start = _working_day(self.last - timedelta(days=130), self.holidays)
        first, full_end = _calendar_days(start, 45, self.holidays)
        half_start, half_end = _calendar_days(full_end + timedelta(days=1), 15, self.holidays)
        if half_end > self.last:
            raise UserError('The maternity example would end in the last three weeks (leave).')
        employee = self.person('maternity', lambda employee: not self.busy(employee, first, half_end))
        return [self.leave(employee, 'uae_leave_maternity_full', first, full_end, 'Maternity leave: first 45 days', 45),
                self.leave(employee, 'uae_leave_maternity_half', half_start, half_end, 'Maternity leave: next 15 days', 15)]

    def parental(self):
        birth = _working_day(self.last - timedelta(days=110), self.holidays)
        first, last = _working_days(birth + timedelta(days=1), 5, self.holidays)
        employee = self.person('parental', lambda employee: not self.busy(employee, first, last))
        allocation = self.allocation(employee, 'uae_leave_parental', birth, birth + relativedelta(months=6, days=-1),
                                     'Parental leave: birth of a child on %s' % birth.isoformat(), 5)
        return [allocation, self.leave(employee, 'uae_leave_parental', first, last, 'Parental leave after the birth', 5)]

    def bereavement(self):
        death = _working_day(self.last - timedelta(days=60), self.holidays)
        while any(death + timedelta(days=offset) in self.holidays for offset in range(3)):
            death = _working_day(death + timedelta(days=1), self.holidays)
        employee = self.person('bereavement', lambda employee: not self.busy(employee, death, death + timedelta(days=2)))
        allocation = self.allocation(employee, 'uae_leave_bereavement', death, death + timedelta(days=2),
                                     'Bereavement leave: death of a grandparent on %s' % death.isoformat(), 3)
        return [allocation, self.leave(employee, 'uae_leave_bereavement', death, death + timedelta(days=2),
                                       'Bereavement leave from the date of death', 3)]

    def sick(self):
        from odoo.addons.jakh_resources.models.time_off import service_year_start

        def windows(employee):
            """(12 days with full pay, 3 more, 3 with half pay) in the employee's current service year, after
            probation, before the last three weeks; None when they do not fit."""
            joined = employee.first_contract_date
            start = service_year_start(joined, self.last)
            if not joined or joined + relativedelta(months=6) > start or start + timedelta(days=90) > self.last:
                return None
            first, last = _calendar_days(_working_day(start + timedelta(days=14), self.holidays), 12, self.holidays)
            restart = _working_day(self.last - timedelta(days=21), self.holidays)
            full_first, full_last = _calendar_days(restart, 3, self.holidays)
            half_first, half_last = _calendar_days(full_last + timedelta(days=1), 3, self.holidays)
            if restart <= last or half_last > self.last:
                return None
            return (first, last), (full_first, full_last), (half_first, half_last)

        def fits(employee):
            spans = windows(employee)
            return bool(spans) and not any(self.busy(employee, *span) for span in spans)
        employee = self.person('sick', fits)
        (first, last), (full_first, full_last), (half_first, half_last) = windows(employee)
        records = [self.leave(employee, 'uae_leave_sick_full', first, last, 'Sick leave: hospital stay (medical report on file)', 12)]
        records.append(self.leave(employee, 'uae_leave_sick_full', full_first, full_last,
                                  'Sick leave: days 13 to 15 of the year (medical report on file)', 3))
        half = self.leave(employee, 'uae_leave_sick_half', half_first, half_last,
                          'Sick leave: after 15 days in the year, half pay (medical report on file)', 3)
        note = half.with_context(lang='en_US').jakh_sick_pay_stages or ''
        if 'before this request: 15.' not in note or '0 with full pay, 3 with half pay, 0 without pay' not in note:
            raise UserError('The sick leave example does not show the half-pay stage (leave).')
        return records + [half]


def _record(records):
    return {'model': records._name, 'ids': records.ids}


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        for name, record in result['examples'].items():
            if len(env[record['model']].sudo().browse(record['ids']).exists()) != len(record['ids']):
                raise UserError('A UAE leave example (%s) is missing; inspect rather than repeat (leave).' % name)
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    if company.country_id.code != 'AE':
        raise UserError('The sales demo company is not in the UAE; nothing was changed (leave).')
    types = uae_types(env)
    keep = offered_set(env)
    today = date.today()
    dates = [date(today.year - 1, 12, 31), today]
    env.flush_all()
    before_facts = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        moving = groups(env)
        for code, old, new in moving:
            if code == '013.00':
                stray = sick_outside_full_pay(env, old)
                if stray:
                    raise UserError('Sick leave beyond the full-pay stage on %s: %s; nothing was changed (leave).' % (code, stray))
        before = snapshot(env, moving, dates)
        moved = move(env, moving)
        after = snapshot(env, moving, dates, after=True)
        history = history_ids(env, moving)
        changed = {code: [part for part in ('leaves', 'allocations', 'balances') if before[code][part] != after[code][part]]
                   for code in before}
        if any(changed.values()):
            raise UserError('Moving the leave history would change: %s; nothing was changed (leave).' % changed)
        old_types = env['hr.work.entry.type'].union(old for _code, old, _new in moving)
        left = references(env, old_types)
        hidden = hide(env, keep)
        offers = check_offers(env, company, keep, types)
        # The sick leave example adds to "Sick leave (full pay)": never for someone whose moved sick leave it compares.
        excluded = {int(employee) for employee in after.get('013.00', {}).get('balances', {})}
        examples = Examples(env, company, types, hr_manager(env), today, excluded)
        made = {'maternity': examples.maternity(), 'parental': examples.parental(), 'bereavement': examples.bereavement(),
                'sick': examples.sick()}
        records = {}
        for name, rows in made.items():
            for row in rows:
                records.setdefault('%s_%s' % (name, row._name), env[row._name])
                records['%s_%s' % (name, row._name)] |= row
        env.flush_all()
        if financial_baseline(env) != before_facts:
            raise UserError('Accounting or project-control facts changed; the transaction is refused (leave).')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The UAE leave phase queued mail; the transaction is refused (leave).')
        result = {
            'stage': STAGE, 'company': company.name, 'balance_dates': [str(on) for on in dates],
            'moved_from': {code: {'types': sorted('%s/%s' % (kind.country_id.code or '-', kind.code) for kind in old),
                                  'to': new.code} for code, old, new in moving},
            'moved': moved, 'before': before, 'after': after, 'history_ids': history, 'history_unchanged': True,
            'references_left_on_old_types': left, 'hidden_from_pickers': hidden, 'offered': offers,
            'examples': {name: _record(rows) for name, rows in records.items()},
            'example_people': {name: rows[0].employee_id.name for name, rows in made.items()},
            'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False,
        }
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def sick_outside_full_pay(env, kinds):
    """Sick leaves of these types that do not fall entirely within the first 15 days of their service year."""
    from odoo.addons.jakh_resources.models.time_off import service_year_start, sick_leave_stages
    stray = []
    leaves = env['hr.leave'].sudo().search([('work_entry_type_id', 'in', kinds.ids), ('state', 'in', ('confirm', 'validate1', 'validate'))],
                                           order='employee_id, request_date_from, id')
    used = {}
    for leave in leaves:
        start = service_year_start(leave.employee_id.first_contract_date, leave.request_date_from)
        key = (leave.employee_id.id, start)
        split = sick_leave_stages(used.get(key, 0), leave.number_of_days)
        used[key] = used.get(key, 0) + leave.number_of_days
        if split['full'] != leave.number_of_days:
            stray.append(leave.id)
    return stray


def verify(env):
    """Read-only: the UAE types offered alone to the HR manager and an employee, every moved leave and allocation
    kept on its UAE type (counts per state and each employee's balances as recorded), the examples present with the
    sick-leave pay stages shown, and a replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('The UAE leave phase has not been applied; verification never applies it (leave).')
    recorded = json.loads(params.get_str(KEY))
    company = env['res.company'].browse(manifest['company_id'])
    types = uae_types(env)
    keep = offered_set(env)
    offers = check_offers(env, company, keep, types)
    moving = groups(env)
    by_code = {code: new for code, _old, new in moving}
    targets = env['hr.work.entry.type'].union(by_code.values())
    for model, ids in recorded['moved'].items():
        rows = env[model].sudo().with_context(active_test=False).browse(ids).exists()
        if len(rows) != len(ids) or rows.work_entry_type_id - targets:
            raise UserError('A moved %s record is missing or no longer on its UAE type (leave).' % model)
    dates = [date.fromisoformat(on) for on in recorded['balance_dates']]
    kept = {}
    for code, entry in recorded['moved_from'].items():
        new = by_code.get(code) or env['hr.work.entry.type'].sudo().search(
            [('code', '=', entry['to']), ('country_id.code', '=', 'AE')], limit=1)
        history, expected = recorded['history_ids'][code], recorded['after'][code]
        leaves = env['hr.leave'].sudo().browse(history['hr.leave']).exists()
        allocations = env['hr.leave.allocation'].sudo().with_context(active_test=False).browse(history['hr.leave.allocation']).exists()
        if (len(leaves), len(allocations)) != (len(history['hr.leave']), len(history['hr.leave.allocation'])) \
                or (leaves.work_entry_type_id | allocations.work_entry_type_id) - new:
            raise UserError('The leave history of %s is no longer whole on its UAE type (leave).' % code)
        # Records added since (the examples, later phases) are left out: the history is compared as it was.
        later = env['hr.leave'].sudo().search([('work_entry_type_id', '=', new.id), ('id', 'not in', leaves.ids)])
        added = env['hr.leave.allocation'].sudo().with_context(active_test=False).search(
            [('work_entry_type_id', '=', new.id), ('id', 'not in', allocations.ids)])
        compared = [int(employee) for employee in expected['balances'] if int(employee) not in added.employee_id.ids]
        current = {'leaves': counts(env, 'hr_leave', ids=leaves.ids), 'allocations': counts(env, 'hr_leave_allocation', ids=allocations.ids),
                   'balances': balances(env, new.sudo(), dates, employees=compared, ignored=later.ids)}
        wanted = dict(expected, balances={employee: rows for employee, rows in expected['balances'].items() if int(employee) in compared})
        for part in ('leaves', 'allocations', 'balances'):
            if current[part] != wanted[part]:
                raise UserError('The %s of %s changed since the UAE leave phase (leave): %s' % (part, code, {
                    'recorded': wanted[part], 'now': current[part]} if part != 'balances' else 'per-employee balances'))
        kept[code] = {'leaves': len(leaves), 'allocations': len(allocations), 'employees_compared': len(compared),
                      'employees_with_later_allocations': len(expected['balances']) - len(compared)}
    missing = [name for name, record in recorded['examples'].items()
               if len(env[record['model']].sudo().browse(record['ids']).exists()) != len(record['ids'])]
    if missing:
        raise UserError('UAE leave examples are missing: %s (leave).' % missing)
    examples = {name: len(record['ids']) for name, record in recorded['examples'].items()}
    for name in ('maternity_hr.leave', 'parental_hr.leave', 'bereavement_hr.leave', 'sick_hr.leave'):
        leaves = env['hr.leave'].sudo().browse(recorded['examples'][name]['ids'])
        if not leaves or set(leaves.mapped('state')) != {'validate'}:
            raise UserError('The %s example is not approved (leave).' % name)
    half = env['hr.leave'].sudo().browse(recorded['examples']['sick_hr.leave']['ids']).filtered(
        lambda leave: leave.work_entry_type_id == types['uae_leave_sick_half'])
    note = half.with_context(lang='en_US').jakh_sick_pay_stages or '' if half else ''
    if 'before this request: 15.' not in note or '0 with full pay, 3 with half pay, 0 without pay' not in note:
        raise UserError('The sick leave example no longer shows the half-pay stage (leave).')
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The UAE leave replay must change nothing (leave).')
    return {'stage': STAGE + '-verification', 'offered': offers, 'kept': kept, 'examples': examples,
            'european_types_offered': 0, 'read_only_transaction': True, 'new_rows_created': 0,
            'browser_acceptance_completed': False}
