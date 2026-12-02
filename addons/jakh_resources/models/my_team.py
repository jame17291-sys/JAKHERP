"""My team (R44, 18 November 2026): one page where a manager sees the people they lead.

The owner asked: "if i am in a managerial position in sandstone, where do I see the people under me? their
contracts, their time off, their expenses, their history, their devices and assets, basically everything?"

The team is the viewer's employee's direct reports and their reports (two levels), in the active company, read as
public employee profiles (every internal user may read those). Every part is read with the viewer's own access,
never sudo: a part whose records the viewer may not read is left out, and inside a part only the records the record
rules let the viewer read are counted, listed and opened. So a line manager sees the time off and expense claims of
the people they approve for (the native approver rules), the equipment and devices issued to their people (every
employee may read the equipment register), vehicles only with fleet rights, attendance only as its approver or
officer, training records only as a training manager, and contracts only with HR rights. Pay is never shown here.

Each part opens the existing native records, filtered to that person (or to the records waiting for the viewer).
The page is reached from the "My team" tile in the Reports of the viewer's role centre (My Work > Dashboard), shown
only when the viewer has a team. It adds no menu.

Personal devices (laptops, phones, tablets, radios) are maintenance equipment issued to people. Their categories are
marked "Personal devices" so the plant role centre does not count them as plant and equipment.
"""
from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_date, formatLang

ACTION = 'jakh_resources.action_my_team'
PEOPLE_LIMIT = 80
RECENT_DAYS = 30
EXPIRY_DAYS = 30
HISTORY_LIMIT = 4
NAMES_SHOWN = 3
PENDING = ('confirm', 'validate1')
# Parts in the order a person's card shows them.
PARTS = ('time_off', 'expenses', 'equipment', 'vehicles', 'contracts', 'attendance', 'timesheets', 'training',
         'certifications', 'experience')


class MyTeam(models.AbstractModel):
    _name = 'jakh.my.team'
    _description = 'My team'

    # ------------------------------------------------------------ who

    @api.model
    def _jakh_me(self):
        """The viewer's employee in the active company, as a public profile (empty when none)."""
        employee = self.env.user.employee_id
        return self.env['hr.employee.public'].browse(employee.id) if employee else self.env['hr.employee.public']

    @api.model
    def _jakh_team(self, me):
        """(direct reports, their reports) in the active company: two levels, never the viewer."""
        Public = self.env['hr.employee.public']
        if not me:
            return Public, Public
        company = [('company_id', '=', self.env.company.id)]
        direct = Public.search(company + [('parent_id', '=', me.id), ('id', '!=', me.id)], order='name, id', limit=PEOPLE_LIMIT)
        second = Public
        if direct and len(direct) < PEOPLE_LIMIT:
            second = Public.search(company + [('parent_id', 'in', direct.ids), ('id', 'not in', (me | direct).ids)],
                                   order='name, id', limit=PEOPLE_LIMIT - len(direct))
            # Grouped under the direct report they report to.
            second = second.sorted(lambda person: (direct.ids.index(person.parent_id.id), person.name or ''))
        return direct, second

    @api.model
    def jakh_has_team(self):
        """The viewer leads at least one person in the active company."""
        me = self._jakh_me()
        return bool(me and self.env['hr.employee.public'].search_count(
            [('company_id', '=', self.env.company.id), ('parent_id', '=', me.id), ('id', '!=', me.id)], limit=1))

    # ------------------------------------------------------------ helpers

    @api.model
    def _jakh_readable(self, model, *field_names):
        if model not in self.env:
            return False
        Model = self.env[model]
        return (Model.has_access('read')
                and all(name in Model._fields and Model._has_field_access(Model._fields[name], 'read') for name in field_names))

    @api.model
    def _jakh_target(self, model, domain, name, action=None):
        """What a click opens: the native records of ``model`` matching ``domain``, through ``action`` (an existing
        window action of that model the viewer may load) when there is one, else the model's default views."""
        target = {'model': model, 'domain': domain, 'name': name, 'action': False}
        record = action and self.env.ref(action, raise_if_not_found=False)
        # The action's model and groups are read as /web/action/load reads action metadata (sudo); never the records.
        record = record and record.sudo()
        if record and record._name == 'ir.actions.act_window' and record.res_model == model:
            groups = record.group_ids
            if not groups or groups & self.env.user.all_group_ids:
                target['action'] = action
        return target

    def _jakh_days(self, value):
        value = round(value or 0.0, 1)
        return formatLang(self.env, value, digits=0 if value == int(value) else 1)

    def _jakh_hours(self, value):
        return self._jakh_days(value)

    def _jakh_date(self, value):
        return format_date(self.env, value) if value else ''

    def _jakh_money(self, amount):
        return formatLang(self.env, amount or 0.0, currency_obj=self.env.company.currency_id)

    def _jakh_names(self, names):
        names = [name for name in names if name]
        shown = ' · '.join(names[:NAMES_SHOWN])
        if len(names) > NAMES_SHOWN:
            shown = self.env._('%(names)s and %(count)s more', names=shown, count=len(names) - NAMES_SHOWN)
        return shown

    def _jakh_selection(self, model, field):
        return dict(self.env[model]._fields[field]._description_selection(self.env))

    @staticmethod
    def _jakh_by_employee(records):
        grouped = {}
        for record in records:
            key = record.employee_id.id
            grouped[key] = grouped.get(key, records.browse()) | record
        return grouped

    def _jakh_section(self, key, label, summary, records, target, attention=None, waiting_target=None, related=()):
        return {'key': key, 'label': label, 'summary': summary, 'count': len(records),
                'attention': len(attention) if attention else 0, 'open': target, 'open_waiting': waiting_target or False,
                'records': [{'model': records._name, 'ids': records.ids}]
                + [{'model': rows._name, 'ids': rows.ids} for rows in related if rows]}

    # ------------------------------------------------------------ parts

    def _jakh_part_time_off(self, people, today):
        """Time off this year and ahead, the balance left on current allocations, and requests waiting for the viewer."""
        if not self._jakh_readable('hr.leave', 'state', 'number_of_days', 'date_from', 'date_to', 'request_date_to'):
            return {}
        _ = self.env._
        leaves = self.env['hr.leave'].search(
            [('employee_id', 'in', people.ids), ('state', '!=', 'cancel'), ('request_date_to', '>=', today.replace(month=1, day=1))],
            order='date_from desc, id desc')
        allocations = self.env['hr.leave.allocation']
        if self._jakh_readable('hr.leave.allocation', 'number_of_days', 'leaves_taken', 'date_from', 'date_to'):
            allocations = allocations.search([('employee_id', 'in', people.ids), ('state', '=', 'validate'), ('date_from', '<=', today),
                                              '|', ('date_to', '=', False), ('date_to', '>=', today)])
        states = self._jakh_selection('hr.leave', 'state')
        now = fields.Datetime.now()
        by_leave, by_allocation = self._jakh_by_employee(leaves), self._jakh_by_employee(allocations)
        out = {}
        for person in people:
            rows = by_leave.get(person.id, leaves.browse())
            granted = by_allocation.get(person.id, allocations.browse())
            if not rows and not granted:
                continue
            waiting = rows.filtered(lambda leave: leave.state in PENDING and (leave.can_approve or leave.can_validate))
            parts = []
            in_days = granted.filtered(lambda allocation: allocation.work_entry_type_id.unit_of_measure != 'hour')
            if in_days:
                left = sum(allocation.number_of_days - allocation.leaves_taken for allocation in in_days)
                parts.append(_('Days left: %(days)s', days=self._jakh_days(left)))
            if waiting:
                parts.append(_('Waiting for your approval: %(count)s', count=len(waiting)))
            if rows:
                parts.append(_('Requests this year: %(count)s', count=len(rows)))
            upcoming = rows.filtered(lambda leave: leave.state == 'validate' and leave.date_from > now).sorted('date_from')
            if upcoming:
                parts.append(_('Next leave from %(date)s', date=self._jakh_date(upcoming[0].request_date_from)))
            name = _('Time off · %(name)s', name=person.name)
            out[person.id] = {
                'section': self._jakh_section(
                    'time_off', _('Time off'), ' · '.join(parts), rows,
                    self._jakh_target('hr.leave', [('employee_id', '=', person.id)], name,
                                      'hr_holidays.hr_leave_action_action_approve_department'),
                    waiting, waiting and self._jakh_target('hr.leave', [('id', 'in', waiting.ids)], name,
                                                           'hr_holidays.hr_leave_action_action_approve_department'),
                    related=[granted]),
                'waiting': waiting,
                'on_leave': bool(rows.filtered(lambda leave: leave.state == 'validate' and leave.date_from <= now <= leave.date_to)),
                'events': [(leave.request_date_from, _('%(type)s: %(days)s day(s), %(state)s', type=leave.work_entry_type_id.name or _('Time off'),
                                                       days=self._jakh_days(leave.number_of_days), state=states.get(leave.state, leave.state)))
                           for leave in rows if leave.request_date_from and leave.request_date_from <= today],
            }
        return out

    def _jakh_part_expenses(self, people, today):
        """Expense claims of the last twelve months the viewer may read, and those waiting for the viewer's approval."""
        if not self._jakh_readable('hr.expense', 'state', 'total_amount', 'date'):
            return {}
        _ = self.env._
        claims = self.env['hr.expense'].search([('employee_id', 'in', people.ids), ('date', '>', today - timedelta(days=365))],
                                               order='date desc, id desc')
        states = self._jakh_selection('hr.expense', 'state')
        out = {}
        for person_id, rows in self._jakh_by_employee(claims).items():
            person = people.browse(person_id)
            waiting = rows.filtered(lambda claim: claim.state == 'submitted' and claim.can_approve)
            parts = [_('Claims: %(count)s', count=len(rows))]
            if waiting:
                parts.append(_('Waiting for your approval: %(count)s', count=len(waiting)))
            claimed = rows.filtered(lambda claim: claim.state != 'refused')
            if claimed:
                parts.append(_('Claimed: %(amount)s', amount=self._jakh_money(sum(claimed.mapped('total_amount')))))
            name = _('Expenses · %(name)s', name=person.name)
            out[person_id] = {
                'section': self._jakh_section(
                    'expenses', _('Expenses'), ' · '.join(parts), rows,
                    self._jakh_target('hr.expense', [('employee_id', '=', person_id)], name, 'hr_expense.hr_expense_actions_all'),
                    waiting, waiting and self._jakh_target('hr.expense', [('id', 'in', waiting.ids)], name, 'hr_expense.hr_expense_actions_all')),
                'waiting': waiting,
                'events': [(claim.date, _('Expense: %(name)s, %(amount)s (%(state)s)', name=claim.name, amount=self._jakh_money(claim.total_amount),
                                          state=states.get(claim.state, claim.state)))
                           for claim in rows if claim.date and claim.date <= today],
            }
        return out

    def _jakh_part_equipment(self, people, today):
        """Equipment and personal devices issued to each person."""
        if not self._jakh_readable('maintenance.equipment', 'employee_id', 'name', 'assign_date'):
            return {}
        _ = self.env._
        items = self.env['maintenance.equipment'].search([('employee_id', 'in', people.ids)], order='name, id')
        out = {}
        for person_id, rows in self._jakh_by_employee(items).items():
            person = people.browse(person_id)
            out[person_id] = {
                'section': self._jakh_section(
                    'equipment', _('Equipment and devices'), self._jakh_names(rows.mapped('name')), rows,
                    self._jakh_target('maintenance.equipment', [('employee_id', '=', person_id)],
                                      _('Equipment and devices · %(name)s', name=person.name), 'maintenance.hr_equipment_action')),
                'events': [(item.assign_date, _('Received %(item)s', item=item.name)) for item in rows
                           if item.assign_date and item.assign_date <= today],
            }
        return out

    def _jakh_part_vehicles(self, people, today):
        """Vehicles each person drives (fleet rights, or HR officers for vehicles with a driver)."""
        if not self._jakh_readable('fleet.vehicle', 'driver_employee_id', 'license_plate'):
            return {}
        _ = self.env._
        vehicles = self.env['fleet.vehicle'].search([('driver_employee_id', 'in', people.ids)], order='license_plate, id')
        out = {}
        for vehicle in vehicles:
            key = vehicle.driver_employee_id.id
            out[key] = out.get(key, vehicles.browse()) | vehicle
        result = {}
        for person_id, rows in out.items():
            person = people.browse(person_id)
            label = [' '.join(filter(None, [vehicle.license_plate, vehicle.model_id.name])) for vehicle in rows]
            result[person_id] = {'section': self._jakh_section(
                'vehicles', _('Vehicles'), self._jakh_names(label), rows,
                self._jakh_target('fleet.vehicle', [('driver_employee_id', '=', person_id)], _('Vehicles · %(name)s', name=person.name),
                                  'fleet.fleet_vehicle_action'))}
        return result

    def _jakh_part_contracts(self, people, today):
        """Contract history (employee versions): HR only. Employee type and contract dates; never pay."""
        if not self._jakh_readable('hr.version', 'date_version', 'contract_date_start', 'contract_date_end', 'employee_type_id'):
            return {}
        _ = self.env._
        versions = self.env['hr.version'].search([('employee_id', 'in', people.ids)], order='date_version desc, id desc')
        out = {}
        for person_id, rows in self._jakh_by_employee(versions).items():
            person = people.browse(person_id)
            current = rows.filtered(lambda version: version.date_version <= today)[:1] or rows[:1]
            parts = []
            if current.contract_date_start:
                parts.append(_('%(type)s since %(date)s', type=current.employee_type_id.name or _('Contract'),
                               date=self._jakh_date(current.contract_date_start)))
            if current.contract_date_end:
                parts.append(_('until %(date)s', date=self._jakh_date(current.contract_date_end)))
            parts.append(_('Versions: %(count)s', count=len(rows)))
            out[person_id] = {
                'section': self._jakh_section(
                    'contracts', _('Contract'), ' · '.join(parts), rows,
                    self._jakh_target('hr.version', [('employee_id', '=', person_id)], _('Contract history · %(name)s', name=person.name),
                                      'hr.action_hr_version')),
                'events': [(version.date_version, _('Contract version from %(date)s', date=self._jakh_date(version.date_version)))
                           for version in rows if version.date_version and version.date_version <= today],
            }
        return out

    def _jakh_part_attendance(self, people, today):
        """Attended hours over the last 30 days, as far as the viewer may read attendance."""
        if not self._jakh_readable('hr.attendance', 'worked_hours', 'check_in'):
            return {}
        _ = self.env._
        since = datetime.combine(today - timedelta(days=RECENT_DAYS), time.min)
        rows = self.env['hr.attendance'].search([('employee_id', 'in', people.ids), ('check_in', '>=', since)], order='check_in desc')
        out = {}
        for person_id, records in self._jakh_by_employee(rows).items():
            person = people.browse(person_id)
            summary = _('Hours in the last 30 days: %(hours)s', hours=self._jakh_hours(sum(records.mapped('worked_hours'))))
            summary += ' · ' + _('Last on %(date)s', date=self._jakh_date(records[0].check_in.date()))
            out[person_id] = {'section': self._jakh_section(
                'attendance', _('Attendance'), summary, records,
                self._jakh_target('hr.attendance', [('employee_id', '=', person_id), ('check_in', '>=', fields.Datetime.to_string(since))],
                                  _('Attendance · %(name)s', name=person.name), 'hr_attendance.hr_attendance_action'))}
        return out

    def _jakh_part_timesheets(self, people, today):
        """Hours booked to projects over the last 30 days (time off booked as timesheet lines is not project time)."""
        if not self._jakh_readable('account.analytic.line', 'unit_amount', 'employee_id', 'date'):
            return {}
        _ = self.env._
        Line = self.env['account.analytic.line']
        domain = [('employee_id', 'in', people.ids), ('project_id', '!=', False), ('date', '>=', today - timedelta(days=RECENT_DAYS))]
        domain += [(name, '=', False) for name in ('holiday_id', 'global_leave_id') if name in Line._fields]
        rows = Line.search(domain, order='date desc, id desc')
        out = {}
        for person_id, records in self._jakh_by_employee(rows).items():
            person = people.browse(person_id)
            projects = records.mapped('project_id.name')
            summary = _('Project hours in the last 30 days: %(hours)s', hours=self._jakh_hours(sum(records.mapped('unit_amount'))))
            summary += ' · ' + self._jakh_names(list(dict.fromkeys(projects)))
            out[person_id] = {'section': self._jakh_section(
                'timesheets', _('Timesheets'), summary, records,
                self._jakh_target('account.analytic.line', [('id', 'in', records.ids)], _('Timesheets · %(name)s', name=person.name),
                                  'hr_timesheet.timesheet_action_all'))}
        return out

    def _jakh_part_training(self, people, today):
        """Inductions and training: completed, still to complete and renewals due (training managers)."""
        if not self._jakh_readable('jakh.training.assignment', 'state', 'valid_until', 'due_date'):
            return {}
        _ = self.env._
        rows = self.env['jakh.training.assignment'].search([('employee_id', 'in', people.ids)], order='due_date desc, id desc')
        out = {}
        for person_id, records in self._jakh_by_employee(rows).items():
            person = people.browse(person_id)
            done = records.filtered(lambda row: row.state == 'completed')
            parts = []
            if done:
                parts.append(_('Completed: %(count)s', count=len(done)))
            open_rows = records - done
            if open_rows:
                parts.append(_('To complete: %(count)s', count=len(open_rows)))
            renewals = done.filtered(lambda row: row.valid_until and row.valid_until < today + timedelta(days=EXPIRY_DAYS))
            if renewals:
                parts.append(_('Renewals due: %(count)s', count=len(renewals)))
            out[person_id] = {
                'section': self._jakh_section(
                    'training', _('Training'), ' · '.join(parts), records,
                    self._jakh_target('jakh.training.assignment', [('employee_id', '=', person_id)], _('Training · %(name)s', name=person.name),
                                      'jakh_resources.action_training_assignments'), attention=renewals),
                'events': [(row.completed_at.date(), _('Completed %(course)s', course=row.course_id.name)) for row in done
                           if row.completed_at and row.completed_at.date() <= today],
            }
        return out

    def _jakh_part_certifications(self, people, today):
        """Skills and certifications on each person's profile, with certifications expiring soon."""
        if not self._jakh_readable('hr.employee.skill', 'skill_id', 'valid_to', 'is_certification'):
            return {}
        _ = self.env._
        rows = self.env['hr.employee.skill'].search([('employee_id', 'in', people.ids)])
        out = {}
        for person_id, records in self._jakh_by_employee(rows).items():
            person = people.browse(person_id)
            certificates = records.filtered('is_certification')
            valid = certificates.filtered(lambda row: not row.valid_to or row.valid_to >= today)
            expiring = valid.filtered(lambda row: row.valid_to and row.valid_to <= today + timedelta(days=EXPIRY_DAYS))
            parts = []
            if certificates:
                parts.append(_('Valid certifications: %(count)s', count=len(valid)))
            if expiring:
                parts.append(_('Expiring within 30 days: %(count)s', count=len(expiring)))
            if len(certificates) > len(valid):
                parts.append(_('Expired: %(count)s', count=len(certificates) - len(valid)))
            skills = records - certificates
            if skills:
                parts.append(self._jakh_names(['%s (%s)' % (row.skill_id.name, row.skill_level_id.name) if row.skill_level_id
                                               else row.skill_id.name for row in skills]))
            out[person_id] = {
                'section': self._jakh_section(
                    'certifications', _('Skills and certifications'), ' · '.join(parts), records,
                    self._jakh_target('hr.employee.skill', [('employee_id', '=', person_id)],
                                      _('Skills and certifications · %(name)s', name=person.name),
                                      'hr_skills.action_hr_employee_skill_certification' if certificates else None),
                    attention=expiring),
                'events': [(row.valid_from, _('Certified: %(skill)s', skill=row.skill_id.name)) for row in certificates
                           if row.valid_from and row.valid_from <= today],
            }
        return out

    def _jakh_part_experience(self, people, today):
        """The person's resume: current role and earlier experience."""
        if not self._jakh_readable('hr.resume.line', 'name', 'date_start', 'date_end'):
            return {}
        _ = self.env._
        rows = self.env['hr.resume.line'].search([('employee_id', 'in', people.ids)], order='date_start desc, id desc')
        out = {}
        for person_id, records in self._jakh_by_employee(rows).items():
            person = people.browse(person_id)
            latest = records[0]
            summary = latest.name
            if latest.date_start:
                summary = _('%(line)s, since %(date)s', line=latest.name, date=self._jakh_date(latest.date_start))
            if len(records) > 1:
                summary += ' · ' + _('Entries: %(count)s', count=len(records))
            out[person_id] = {
                'section': self._jakh_section(
                    'experience', _('Experience'), summary, records,
                    self._jakh_target('hr.resume.line', [('employee_id', '=', person_id)], _('Experience · %(name)s', name=person.name))),
                'events': [(row.date_start, row.name) for row in records if row.date_start and row.date_start <= today],
            }
        return out

    # ------------------------------------------------------------ page

    @api.model
    def get_data(self):
        """The viewer's team with each part the viewer may read (see the module docstring)."""
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(self.env._('An internal account is required.'))
        _ = self.env._
        today = fields.Date.context_today(self)
        company = self.env.company
        me = self._jakh_me()
        direct, second = self._jakh_team(me)
        people = direct | second
        result = {
            'company': company.name, 'currency': company.currency_id.name, 'today': self._jakh_date(today),
            'manager': {'id': me.id, 'name': me.name, 'job_title': me.job_title or me.job_id.name or '',
                        'department': me.department_id.name or ''} if me else False,
            'people': [], 'parts': [], 'targets': {},
            'totals': {'people': len(people), 'direct': len(direct), 'second': len(second), 'time_off_waiting': 0,
                       'expenses_waiting': 0, 'on_leave': 0, 'equipment': 0},
            'truncated': len(people) >= PEOPLE_LIMIT,
            'notice': _('Your direct reports and their reports in %(company)s. Each part shows only what your own access lets you '
                        'read, and opens the native records. Contracts stay with HR and pay is never shown here.', company=company.name),
        }
        if not me:
            result['notice'] = _('Your account has no employee record in %(company)s, so there is no team to show.', company=company.name)
            return result
        if not people:
            return result
        labels = {'time_off': _('Time off'), 'expenses': _('Expenses'), 'equipment': _('Equipment and devices'),
                  'vehicles': _('Vehicles'), 'contracts': _('Contract'), 'attendance': _('Attendance'),
                  'timesheets': _('Timesheets'), 'training': _('Training'), 'certifications': _('Skills and certifications'),
                  'experience': _('Experience')}
        parts = {}
        for key in PARTS:
            # A part the viewer may not read returns nothing; a part with records shows on the cards.
            parts[key] = getattr(self, '_jakh_part_%s' % key)(people, today)
            if parts[key]:
                result['parts'].append({'key': key, 'label': labels[key]})
        profile_model = 'hr.employee' if self.env['hr.employee'].has_access('read') else 'hr.employee.public'
        waiting = {'time_off': self.env['hr.leave'].browse() if 'hr.leave' in self.env else None,
                   'expenses': self.env['hr.expense'].browse() if 'hr.expense' in self.env else None}
        for level, rows in ((1, direct), (2, second)):
            for person in rows:
                sections, events, attention, on_leave = [], [], 0, False
                for key in PARTS:
                    entry = parts.get(key, {}).get(person.id)
                    if not entry:
                        continue
                    sections.append(entry['section'])
                    events += entry.get('events', [])
                    attention += entry['section']['attention'] if key in ('time_off', 'expenses') else 0
                    if key in waiting and entry.get('waiting'):
                        waiting[key] |= entry['waiting']
                    on_leave = on_leave or entry.get('on_leave', False)
                events.sort(key=lambda event: event[0], reverse=True)
                result['people'].append({
                    'id': person.id, 'name': person.name, 'job_title': person.job_title or person.job_id.name or '',
                    'department': person.department_id.name or '', 'manager': person.parent_id.name or '', 'level': level,
                    'avatar': '/web/image/hr.employee.public/%s/avatar_128' % person.id,
                    'profile': {'model': profile_model, 'id': person.id}, 'on_leave': on_leave, 'attention': attention,
                    'sections': sections,
                    'history': [{'date': self._jakh_date(day), 'text': text} for day, text in events[:HISTORY_LIMIT]],
                })
                result['totals']['on_leave'] += int(on_leave)
        totals, targets = result['totals'], result['targets']
        if waiting['time_off']:
            totals['time_off_waiting'] = len(waiting['time_off'])
            targets['time_off_waiting'] = self._jakh_target('hr.leave', [('id', 'in', waiting['time_off'].ids)], _('Time off waiting for your approval'),
                                                            'hr_holidays.hr_leave_action_action_approve_department')
        if waiting['expenses']:
            totals['expenses_waiting'] = len(waiting['expenses'])
            targets['expenses_waiting'] = self._jakh_target('hr.expense', [('id', 'in', waiting['expenses'].ids)],
                                                            _('Expenses waiting for your approval'), 'hr_expense.hr_expense_actions_all')
        if parts['equipment']:
            totals['equipment'] = sum(entry['section']['count'] for entry in parts['equipment'].values())
            targets['equipment'] = self._jakh_target('maintenance.equipment', [('employee_id', 'in', people.ids)],
                                                     _('Equipment and devices of my team'), 'maintenance.hr_equipment_action')
        if parts['time_off']:
            targets['time_off'] = self._jakh_target('hr.leave', [('employee_id', 'in', people.ids)], _('Time off of my team'),
                                                    'hr_holidays.hr_leave_action_action_approve_department')
        targets['people'] = {'model': profile_model, 'domain': [('id', 'in', people.ids)], 'name': _('My team'), 'action': False}
        return result


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _jakh_role_centre(self, period=None):
        """Every role centre of a viewer who leads people opens its reports with "My team" (no new menu)."""
        centre = super()._jakh_role_centre(period)
        if centre and self.env.ref(ACTION, raise_if_not_found=False) and self.env['jakh.my.team'].jakh_has_team():
            centre['reports'] = [{'label': self.env._('My team'), 'action': ACTION}] + [
                report for report in centre.get('reports') or [] if report.get('action') != ACTION]
        return centre


class Employee(models.Model):
    _inherit = 'hr.employee'

    # Also declared on the public profile, so it is not a private employee field.
    jakh_expense_count = fields.Integer(string='Expense claims', compute='_compute_jakh_expense_count',
                                        help='Expense claims of this employee that you may read.')

    @api.depends_context('uid', 'company')
    def _compute_jakh_expense_count(self):
        _expense_counts(self)

    def action_jakh_open_expenses(self):
        return _expense_action(self)


class EmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    jakh_expense_count = fields.Integer(string='Expense claims', compute='_compute_jakh_expense_count',
                                        help='Expense claims of this employee that you may read.')

    @api.depends_context('uid', 'company')
    def _compute_jakh_expense_count(self):
        _expense_counts(self)

    def action_jakh_open_expenses(self):
        return _expense_action(self)


def _expense_counts(employees):
    """Expense claims each employee has that the current user may read (record rules apply; no sudo)."""
    counts = {}
    Expense = employees.env['hr.expense']
    ids = [employee.id for employee in employees if isinstance(employee.id, int)]
    if ids and Expense.has_access('read'):
        counts = {employee.id: count for employee, count in Expense._read_group([('employee_id', 'in', ids)], ['employee_id'], ['__count'])}
    for employee in employees:
        employee.jakh_expense_count = counts.get(employee.id, 0)


def _expense_action(employees):
    """The employee's expense claims, as the native expense list (only the claims the user may read)."""
    employees.ensure_one()
    Expense = employees.env['hr.expense']
    Expense.check_access('read')
    action = employees.env['ir.actions.act_window']._for_xml_id('hr_expense.hr_expense_actions_all')
    return dict(action, name=employees.env._('Expenses · %(name)s', name=employees.name),
                domain=[('employee_id', '=', employees.id)], context={'default_employee_id': employees.id})


class EquipmentCategory(models.Model):
    _inherit = 'maintenance.equipment.category'

    jakh_device = fields.Boolean(
        string='Personal devices',
        help='Laptops, phones, tablets and radios issued to people. Equipment of this category, or of a type of it, '
             'shows on the person\'s team card and is not counted as plant and equipment on the plant dashboard.')

    @api.model
    def _jakh_device_categories(self):
        """Categories and types of personal devices the user may read."""
        return self.search(['|', ('jakh_device', '=', True), ('jakh_parent_id.jakh_device', '=', True)])
