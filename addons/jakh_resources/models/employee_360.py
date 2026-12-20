"""Employee 360 and the Directory in the active companies (R45; the owner's decisions of 18 November 2026).

The owner: "a contact card, in the employee, should have all relevant data to that employee ... for example,
contract, which is 1 of many many other things". And: "if I am in 1 of the companies, which will not have car
history, then why is the car button showing? or why is the employee even displayed if they belong to the other
company?"

Directory (People & HR > Employees > Directory, the engine's public profiles):

- It lists the people of the companies selected in the company switcher, like the engine's own HR list. The engine
  gives public profiles no company rule, so it listed every company's people whatever was selected.
- HR users and ERP administrators with HR rights (the people who may read employee records and their contract
  versions) open the full employee record from it; everyone else keeps the public profile ("HR and admins only").
- A public profile of a person whose company is not selected (reached through a manager or coach link) shows no
  smart button: each would read that company's records and fail. It says which company to select instead, with a
  button that selects it when the viewer has that company (as the activity clock does). The engine's Cars History
  count read every company's driver history; it now counts what the viewer may read in the selected companies.

Employee 360 (the employee form, for the people who may read it): an "Overview" tab first, and smart buttons for the
parts the engine had no button for. A manager who leads the person (My team: direct reports and their reports) sees
the same Overview on the person's profile: "a manager sees their people in one place" (the owner's standard). Every part is read with the viewer's own access, never sudo: a part the viewer
may not read is left out. Contract history stays with HR, pay with the HR managers who see the engine's Payroll
tab. Each part opens its native records. No menu is added.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date, formatLang

from .employment_contract import job_label

# Documents whose expiry HR follows: (field on hr.employee or its current version, label key).
DOCUMENT_FIELDS = (('visa_expire', 'visa'), ('work_permit_expiration_date', 'work_permit'),
                   ('jakh_emirates_id_expiry', 'emirates_id'), ('passport_expiration_date', 'passport'),
                   ('jakh_health_insurance_expiry', 'health_insurance'))
DOCUMENT_WARNING_DAYS = 60
HISTORY_LIMIT = 8
PENDING_LEAVE = ('confirm', 'validate1')
# The parts of the overview, in the order the tab shows them. Parts defined further down (vehicles' history,
# fines, accidents, recharges) extend _jakh_360_parts.
MY_TEAM_PARTS = ('contracts', 'time_off', 'attendance', 'timesheets', 'expenses', 'vehicles', 'equipment', 'training',
                 'certifications', 'experience')


def full_record_reader(env):
    """HR users, and ERP administrators with HR rights: the people who may read employee records and the contract
    versions the employee form is built on (the engine's own rights). An administrator without HR rights would get an
    error on that form, so they keep the public profile."""
    return env['hr.employee'].has_access('read') and env['hr.version'].has_access('read')


class EmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    jakh_company_active = fields.Boolean(
        string='Company selected', compute='_compute_jakh_company',
        help='This person works for a company selected in the company switcher.')
    jakh_company_allowed = fields.Boolean(
        string='Company available', compute='_compute_jakh_company',
        help='This person works for one of your companies that is not selected in the company switcher.')
    jakh_led_by_me = fields.Boolean(
        string='In my team', compute='_compute_jakh_led_by_me',
        help='You lead this person (a direct report or one of their reports): their profile shows the overview of what '
             'your access lets you read.')

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_led_by_me(self):
        team = self.env['jakh.my.team']
        me = team._jakh_me()
        led = set()
        if me:
            direct, second = team._jakh_team(me)
            led = set((direct | second).ids)
        for person in self:
            person.jakh_led_by_me = person.id in led

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_company(self):
        active, mine = self.env.companies, self.env.user.company_ids
        for person in self:
            company = person.company_id
            person.jakh_company_active = not company or company in active
            person.jakh_company_allowed = bool(company) and company not in active and company in mine

    def _compute_employee_cars_count(self):
        """Cars History counts the driver history the viewer may read in the selected companies (the engine read
        every company's as superuser, so the button showed where its list then failed)."""
        Log = self.env['fleet.vehicle.assignation.log']
        counts = {}
        people = self.filtered('jakh_company_active')
        if people and Log.has_access('read'):
            counts = {employee.id: count for employee, count in Log._read_group(
                [('driver_employee_id', 'in', people.ids), ('driver_id', 'in', people.work_contact_id.ids)],
                ['driver_employee_id'], ['__count'])}
        for person in self:
            person.employee_cars_count = counts.get(person.id, 0)

    def _jakh_require_active_company(self):
        for person in self:
            if not person.jakh_company_active:
                # sudo: only the name of the company the person works for, to say which one to select.
                raise UserError(self.env._(
                    '%(name)s works for %(company)s, which is not selected in the company switcher. Select it to see '
                    'their records.', name=person.name, company=person.company_id.sudo().name))

    def action_open_employee_cars(self):
        self._jakh_require_active_company()
        return super().action_open_employee_cars()

    def action_jakh_open_profile(self):
        """A Directory card or row: the full employee record for HR users and ERP administrators who may read it,
        the public profile for everyone else."""
        self.ensure_one()
        employee = self.env['hr.employee'].browse(self.id)
        if full_record_reader(self.env) and self.jakh_company_active and employee._filtered_access('read'):
            return {'type': 'ir.actions.act_window', 'res_model': 'hr.employee', 'res_id': employee.id, 'name': self.name,
                    'views': [[False, 'form']], 'target': 'current', 'context': {'chat_icon': True}}
        return {'type': 'ir.actions.act_window', 'res_model': 'hr.employee.public', 'res_id': self.id, 'name': self.name,
                'views': [[False, 'form']], 'target': 'current'}

    def action_jakh_show_in_company(self):
        """Select the person's company in the switcher (only a company the viewer has), then open them again."""
        self.ensure_one()
        if not self.jakh_company_allowed:
            # sudo: the company's name only, for the refusal.
            raise UserError(self.env._('%(company)s is not one of your companies.', company=self.company_id.sudo().name))
        return {'type': 'ir.actions.client', 'tag': 'jakh_open_in_company',
                'params': {'company_id': self.company_id.id, 'employee_id': self.id}}

    @api.model
    def _get_view_cache_key(self, view_id=None, view_type='form', **options):
        """The Directory's card and row open differently for HR users and administrators (see _get_view)."""
        return super()._get_view_cache_key(view_id, view_type, **options) + (full_record_reader(self.env),)

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type in ('kanban', 'list') and full_record_reader(self.env) and not arch.get('action'):
            arch.set('action', 'action_jakh_open_profile')
            arch.set('type', 'object')
        return arch, view


class Employee(models.Model):
    _inherit = 'hr.employee'

    @api.depends('work_contact_id', 'work_contact_id.phone', 'work_contact_id.email', 'user_id', 'name')
    def _compute_work_contact_details(self):
        super()._compute_work_contact_details()
        # The employee's contact is also the sign-in partner. Never write to that
        # partner through the inverse of work_email when redacting the directory.
        if self.env['ir.config_parameter'].sudo().get_bool('jakh_branding.demonstration_database'):
            for employee in self:
                if employee.user_id and employee.name == 'Fictional demonstration presenter':
                    employee.work_email = False

    jakh_emirates_id_expiry = fields.Date(
        string='Emirates ID expiry', groups='hr.group_hr_user', tracking=True,
        help='Expiry date of the Emirates ID card. The overview shows it with the visa, work permit and passport.')
    jakh_equipment_count = fields.Integer(string='Equipment and devices', compute='_compute_jakh_360_counts')
    jakh_training_count = fields.Integer(string='Training', compute='_compute_jakh_360_counts')
    jakh_waiting_count = fields.Integer(string='Waiting for approval', compute='_compute_jakh_360_counts')

    def _jakh_360_count_specs(self):
        """{count field: (model, employee field, extra domain)} read with the viewer's access. Extended below."""
        return {
            'jakh_equipment_count': ('maintenance.equipment', 'employee_id', []),
            'jakh_training_count': ('jakh.training.assignment', 'employee_id', []),
        }

    @api.depends_context('uid', 'company', 'allowed_company_ids')
    def _compute_jakh_360_counts(self):
        ids = [employee.id for employee in self if isinstance(employee.id, int)]
        counts = {}
        for name, (model, link, domain) in self._jakh_360_count_specs().items():
            counts[name] = _counts(self.env, model, link, ids, domain)
        waiting = self.env['jakh.employee.360']._jakh_waiting(self.browse(ids)) if ids else {}
        for employee in self:
            for name in counts:
                employee[name] = counts[name].get(employee.id, 0)
            employee.jakh_waiting_count = sum(len(records) for records in waiting.get(employee.id, {}).values())

    def _jakh_360_open(self, model, link, name, action=None, domain=None):
        self.ensure_one()
        self.env[model].check_access('read')
        target = self.env['jakh.my.team']._jakh_target(model, [(link, '=', self.id)] + (domain or []), name, action)
        return self.env['jakh.employee.360']._jakh_action(target, {'default_%s' % link: self.id})

    def action_jakh_open_equipment(self):
        return self._jakh_360_open('maintenance.equipment', 'employee_id',
                                   self.env._('Equipment and devices · %(name)s', name=self.name), 'maintenance.hr_equipment_action')

    def action_jakh_open_training(self):
        return self._jakh_360_open('jakh.training.assignment', 'employee_id', self.env._('Training · %(name)s', name=self.name),
                                   'jakh_resources.action_training_assignments')

    def action_jakh_open_waiting(self):
        self.ensure_one()
        waiting = self.env['jakh.employee.360']._jakh_waiting(self).get(self.id, {})
        targets = [self.env['jakh.my.team']._jakh_target(model, [('id', 'in', records.ids)], name, action)
                   for model, (records, name, action) in self.env['jakh.employee.360']._jakh_waiting_targets(self, waiting).items()]
        if not targets:
            raise UserError(self.env._('Nothing about %(name)s is waiting for approval.', name=self.name))
        return self.env['jakh.employee.360']._jakh_action(targets[0])


def _counts(env, model, link, ids, domain):
    """{employee id: records of ``model`` the current user may read} (record rules apply; no sudo)."""
    if not ids or model not in env or not env[model].has_access('read'):
        return {}
    Model = env[model]
    return {employee.id: count for employee, count in Model._read_group([(link, 'in', ids)] + domain, [link], ['__count'])}


class Employee360(models.AbstractModel):
    _name = 'jakh.employee.360'
    _description = 'Employee overview'

    # ------------------------------------------------------------ helpers

    @api.model
    def _jakh_action(self, target, context=None):
        """A window action for a my-team style target (the named action when the viewer may load it)."""
        action = {'type': 'ir.actions.act_window', 'res_model': target['model'], 'name': target['name'],
                  'domain': target['domain'], 'views': [[False, 'list'], [False, 'form']], 'target': 'current',
                  'context': dict(context or {})}
        if target.get('action'):
            loaded = self.env['ir.actions.act_window']._for_xml_id(target['action'])
            views = [view for view in loaded.get('views') or [] if view[1] in ('list', 'form')]
            action['views'] = views or action['views']
        return action

    @api.model
    def _jakh_waiting(self, employees):
        """{employee id: {model: records}} waiting for someone's approval about each employee, as far as the
        viewer may read them: time off requests, expense claims and the documents later parts add."""
        result = {}
        if not employees:
            return result
        specs = [('hr.leave', [('state', 'in', PENDING_LEAVE)]), ('hr.expense', [('state', '=', 'submitted')])]
        specs += self._jakh_waiting_specs()
        for model, domain in specs:
            if model not in self.env or not self.env[model].has_access('read'):
                continue
            for record in self.env[model].search([('employee_id', 'in', employees.ids)] + domain):
                result.setdefault(record.employee_id.id, {}).setdefault(model, self.env[model])
                result[record.employee_id.id][model] |= record
        return result

    @api.model
    def _jakh_waiting_specs(self):
        """(model, domain) of other documents about an employee waiting for approval. Extended by later parts."""
        return []

    def _jakh_waiting_targets(self, employee, waiting):
        _ = self.env._
        names = {'hr.leave': (_('Time off waiting for approval · %(name)s', name=employee.name),
                              'hr_holidays.hr_leave_action_action_approve_department'),
                 'hr.expense': (_('Expenses waiting for approval · %(name)s', name=employee.name), 'hr_expense.hr_expense_actions_all')}
        names.update(self._jakh_waiting_names(employee))
        return {model: (records, *names.get(model, (employee.name, None))) for model, records in waiting.items()}

    def _jakh_waiting_names(self, employee):
        return {}

    def _jakh_date(self, value):
        return format_date(self.env, value) if value else ''

    def _jakh_section(self, key, label, summary, records, target, attention=None, tone=None):
        return {'key': key, 'label': label, 'summary': summary, 'count': len(records) if records is not None else 0,
                'attention': len(attention) if attention else 0, 'open': target, 'open_waiting': False, 'tone': tone or '',
                'records': [{'model': records._name, 'ids': records.ids}] if records else []}

    # ------------------------------------------------------------ parts of the overview only

    def _jakh_360_part_documents(self, employee, today):
        """Visa, work permit, Emirates ID, passport and health insurance expiry (HR: the engine keeps them to HR users)."""
        _ = self.env._
        Employee = self.env['hr.employee']
        if not all(Employee._has_field_access(Employee._fields[name], 'read') for name, _key in DOCUMENT_FIELDS):
            return None
        labels = {'visa': _('Visa'), 'work_permit': _('Work permit'), 'emirates_id': _('Emirates ID'), 'passport': _('Passport'),
                  'health_insurance': _('Health insurance')}
        parts, attention, events = [], 0, []
        employer_country = employee.company_id.root_id.country_id.code
        for name, key in DOCUMENT_FIELDS:
            if key == 'emirates_id' and employer_country == 'SA':
                continue
            expiry = employee[name]
            if not expiry:
                continue
            if expiry < today:
                parts.append(_('%(document)s expired on %(date)s', document=labels[key], date=self._jakh_date(expiry)))
                attention += 1
            elif expiry <= today + timedelta(days=DOCUMENT_WARNING_DAYS):
                parts.append(_('%(document)s expires on %(date)s', document=labels[key], date=self._jakh_date(expiry)))
                attention += 1
            else:
                parts.append(_('%(document)s until %(date)s', document=labels[key], date=self._jakh_date(expiry)))
        if not parts:
            return None
        section = {'key': 'documents', 'label': _('Identity and permits'), 'summary': ' · '.join(parts), 'count': len(parts),
                   'attention': attention, 'open': False, 'open_waiting': False, 'tone': 'danger' if attention else '',
                   'records': []}
        return {'section': section, 'events': events}

    def _jakh_360_part_approvals(self, employee, today):
        """Requests about this person waiting for someone's approval (time off, expenses, recharges)."""
        _ = self.env._
        waiting = self._jakh_waiting(employee).get(employee.id, {})
        if not waiting:
            return None
        targets = self._jakh_waiting_targets(employee, waiting)
        labels = {'hr.leave': _('Time off: %(count)s'), 'hr.expense': _('Expenses: %(count)s')}
        labels.update(self._jakh_waiting_labels())
        summary = ' · '.join(labels.get(model, '%(count)s') % {'count': len(records)} for model, (records, _n, _a) in targets.items())
        first_model = next(iter(targets))
        records, name, action = targets[first_model]
        total = sum(len(rows) for rows, _n, _a in targets.values())
        section = self._jakh_section('approvals', _('Waiting for approval'), summary, records,
                                     self.env['jakh.my.team']._jakh_target(first_model, [('id', 'in', records.ids)], name, action),
                                     tone='warning')
        section['count'] = total
        section['attention'] = total
        section['more'] = [self.env['jakh.my.team']._jakh_target(model, [('id', 'in', rows.ids)], label, act)
                           for model, (rows, label, act) in targets.items() if model != first_model]
        return {'section': section}

    def _jakh_waiting_labels(self):
        return {}

    def _jakh_360_part_activities(self, employee, today):
        """Activities planned on this person's record (onboarding, permit renewals and the like)."""
        _ = self.env._
        Activity = self.env['mail.activity']
        if not Activity.has_access('read'):
            return None
        rows = Activity.search([('res_model', '=', 'hr.employee'), ('res_id', '=', employee.id)], order='date_deadline, id')
        if not rows:
            return None
        late = rows.filtered(lambda row: row.date_deadline and row.date_deadline < today)
        parts = [_('Planned: %(count)s', count=len(rows))]
        if late:
            parts.append(_('Late: %(count)s', count=len(late)))
        parts.append(_('Next: %(summary)s on %(date)s', summary=rows[0].summary or rows[0].activity_type_id.name or _('Activity'),
                       date=self._jakh_date(rows[0].date_deadline)))
        section = self._jakh_section('activities', _('Activities'), ' · '.join(parts), rows,
                                     self.env['jakh.my.team']._jakh_target('mail.activity', [('id', 'in', rows.ids)],
                                                                           _('Activities · %(name)s', name=employee.name)),
                                     attention=late, tone='danger' if late else '')
        return {'section': section}

    def _jakh_360_part_contracts(self, employee, today):
        """Contract history (employee versions): HR users. The contract dates and versions; the employee type when
        the viewer may read it (HR managers, as the engine has it); never pay (see the pay part)."""
        Version = self.env['hr.version']
        team = self.env['jakh.my.team']
        if not team._jakh_readable('hr.version', 'date_version', 'contract_date_start', 'contract_date_end'):
            return None
        _ = self.env._
        rows = Version.search([('employee_id', '=', employee.id)], order='date_version desc, id desc')
        if not rows:
            return None
        current = rows.filtered(lambda version: version.date_version <= today)[:1] or rows[:1]
        kind = current.employee_type_id.name if team._jakh_readable('hr.version', 'employee_type_id') else False
        if 'jakh_work_pattern' in Version._fields and team._jakh_readable('hr.version', 'jakh_work_pattern', 'jakh_staff_category'):
            labels = [dict(Version._fields[name]._description_selection(self.env)).get(current[name])
                      for name in ('jakh_work_pattern', 'jakh_staff_category')]
            kind = ', '.join(label for label in labels if label) or kind
        parts = []
        if current.contract_date_start:
            parts.append(_('%(type)s since %(date)s', type=kind or _('Contract'), date=self._jakh_date(current.contract_date_start)))
        if current.contract_date_end:
            parts.append(_('until %(date)s', date=self._jakh_date(current.contract_date_end)))
        parts.append(_('Versions: %(count)s', count=len(rows)))
        ending = current.contract_date_end and current.contract_date_end <= today + timedelta(days=DOCUMENT_WARNING_DAYS)
        section = self._jakh_section('contracts', _('Contract'), ' · '.join(parts), rows,
                                     self.env['jakh.my.team']._jakh_target('hr.version', [('employee_id', '=', employee.id)],
                                                                           _('Contract history · %(name)s', name=employee.name)),
                                     attention=current if ending else None, tone='warning' if ending else '')
        events = [(version.date_version, _('Contract version from %(date)s', date=self._jakh_date(version.date_version)))
                  for version in rows if version.date_version and version.date_version <= today]
        return {'section': section, 'events': events}

    def _jakh_360_part_pay(self, employee, today):
        """The current monthly wage (HR managers, who see the engine's Payroll tab). Extended by the salary
        structure."""
        if not self.env.user.has_group('hr.group_hr_manager'):
            return None
        Version = self.env['hr.version']
        if not Version.has_access('read') or not Version._has_field_access(Version._fields['wage'], 'read'):
            return None
        version = employee.version_id
        if not version or not version.wage:
            return None
        _ = self.env._
        summary = self._jakh_pay_summary(version)
        section = self._jakh_section('pay', _('Pay'), summary, version,
                                     self.env['jakh.my.team']._jakh_target('hr.version', [('id', '=', version.id)],
                                                                           _('Pay · %(name)s', name=employee.name), 'hr.action_hr_version'))
        return {'section': section}

    def _jakh_pay_summary(self, version):
        return self.env._('Monthly wage: %(amount)s', amount=self.env['jakh.my.team']._jakh_money(version.wage))

    def _jakh_360_parts(self):
        """(key, reader) in the order the overview shows them: a reader takes (employee, public profile, today)
        and returns a my-team style entry ({'section', 'events'}) or None."""
        team = self.env['jakh.my.team']

        def from_team(key):
            def read(employee, person, today):
                return getattr(team, '_jakh_part_%s' % key)(person, today).get(person.id)
            return read

        def own(key):
            def read(employee, person, today):
                return getattr(self, '_jakh_360_part_%s' % key)(employee, today)
            return read

        parts = [('approvals', own('approvals')), ('documents', own('documents')), ('contracts', own('contracts')),
                 ('pay', own('pay'))]
        parts += [(key, from_team(key)) for key in MY_TEAM_PARTS if key != 'contracts']
        parts.append(('activities', own('activities')))
        return parts

    # ------------------------------------------------------------ page

    @api.model
    def get_data(self, employee_id):
        """The overview of one employee, as the viewer may read it (see the module docstring)."""
        _ = self.env._
        employee = self.env['hr.employee'].browse(int(employee_id)).exists()
        person = self.env['hr.employee.public'].browse(employee.id)
        if not employee or not (employee._filtered_access('read') or self._jakh_leads(person)):
            raise AccessError(_('You may not read this employee.'))
        today = fields.Date.context_today(self)
        sections, events = [], []
        for key, read in self._jakh_360_parts():
            try:
                entry = read(employee, person, today)
            except AccessError:
                # A part the viewer may not read is left out, as on My team.
                entry = None
            if not entry:
                continue
            section = dict(entry['section'], key=key)
            sections.append(section)
            events += entry.get('events') or []
        events += self._jakh_messages(employee)
        events = [event for event in events if event[0]]
        events.sort(key=lambda event: (event[0], event[1]), reverse=True)
        # The public profile's fields: the employee's own job fields live on its contract version (HR only).
        header = {'name': person.name, 'job_title': job_label(person),
                  'department': person.department_id.name or '', 'manager': person.parent_id.name or '',
                  'company': person.company_id.name or '', 'facts': self._jakh_header_facts(employee, today)}
        return {
            'header': header, 'sections': sections,
            'attention': sum(section.get('attention') or 0 for section in sections),
            'history': [{'date': self._jakh_date(day), 'text': text} for day, text in events[:HISTORY_LIMIT]],
            'notice': _('Everything about %(name)s that your access lets you read. Each part opens the records behind it.',
                        name=employee.name),
        }

    @api.model
    def _jakh_leads(self, person):
        """The viewer leads this person (My team: direct reports and their reports, in the active company)."""
        team = self.env['jakh.my.team']
        me = team._jakh_me()
        if not me or not person:
            return False
        direct, second = team._jakh_team(me)
        return person.id in (direct | second).ids

    def _jakh_header_facts(self, employee, today):
        """Service length and contract type for HR (from the contract dates HR may read)."""
        _ = self.env._
        facts = []
        Version = self.env['hr.version']
        if Version.has_access('read') and Version._has_field_access(Version._fields['contract_date_start'], 'read'):
            start = employee.version_id.contract_date_start
            if start and start <= today:
                months = (today.year - start.year) * 12 + today.month - start.month - (1 if today.day < start.day else 0)
                facts.append(_('In service since %(date)s · Length of service in years: %(years)s', date=self._jakh_date(start),
                               years=formatLang(self.env, months / 12.0, digits=1)))
        return facts

    def _jakh_messages(self, employee):
        """Recent history on the employee record: messages and tracked changes the viewer may read."""
        Message = self.env['mail.message']
        if not Message.has_access('read'):
            return []
        rows = Message.search([('model', '=', 'hr.employee'), ('res_id', '=', employee.id),
                               ('message_type', 'in', ('comment', 'notification'))], order='date desc, id desc', limit=HISTORY_LIMIT)
        out = []
        for row in rows:
            text = row.preview or row.subtype_id.name or ''
            if text:
                out.append((row.date.date(), text))
        return out
