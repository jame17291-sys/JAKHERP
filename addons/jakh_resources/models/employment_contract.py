"""Employment contracts to UAE best practice (R45; the owner's follow-up of 18 November 2026).

The owner: "only 1 employee contract, which is terrible, i should show different type of contracts, also, there no
view contract option, which should be there, and the details provided is very poor inside the contract, follow best
practices".

A contract is the engine's employee version (hr.version): each version keeps the terms in force from its effective
date, so the history shows what changed when; a contract template is a version without an employee. JAKH adds the
terms a UAE employment contract states (Federal Decree-Law No. 33 of 2021 and Cabinet Resolution No. 1 of 2022):

- the work pattern (full-time, part-time, temporary or flexible work) and whether the person works in the office
  or on site;
- probation (at most six months) and the notice period (30 to 90 days); the fixed term and how it is renewed;
- working hours and rest days, read from the working schedule;
- the annual leave entitlement and the UAE annual leave plan (R44's leave types) it accrues on;
- the end-of-service basis (the law's gratuity, the alternative savings scheme, or a national's pension);
- the place of work (a work location and, for site staff, the project);
- who sponsors the visa and work permit, with their numbers and expiry dates (kept on the employee);
- the salary structure (salary_structure.py), for HR managers only.

A template's terms are copied when HR applies it to an employee. "Contract" opens the current contract from the
employee; every version opens from the contract history; "Print" gives the employment contract in English or
Arabic, through the governed JAKH PDF renderer, for HR managers only (it shows pay). The printed contract says the
contract registered with the Ministry of Human Resources and Emiratisation prevails.
"""
from dateutil.relativedelta import relativedelta

from odoo.tools.translate import LazyTranslate
_lt = LazyTranslate('jakh_resources')

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date, formatLang, get_lang

from odoo.addons.jakh_core.plural import count_phrase

HR = 'hr.group_hr_user'
REPORT = 'jakh_resources.employment_contract_document'
REPORT_ACTION = 'jakh_resources.report_employment_contract'
CONTRACT_FORM = 'hr.hr_contract_template_form_view'
PROBATION_MONTHS = 6
NOTICE_DAYS = (30, 90)
SAUDI_CONTRACT_DEFAULTS = {
    'jakh_annual_leave_days': 21, 'jakh_probation_months': 0, 'jakh_notice_days': 0,
    'jakh_leave_plan_id': False, 'jakh_end_of_service': False, 'jakh_visa_sponsor': False,
}
# Federal Decree-Law No. 33 of 2021, Article 7(1), and Cabinet Resolution No. 1 of 2022, Article 5(1).
WORK_PATTERNS = [('full_time', 'Full-time'), ('part_time', 'Part-time'), ('temporary', 'Temporary work'),
                 ('flexible', 'Flexible work'), ('remote', 'Remote work'), ('job_sharing', 'Job sharing')]
# Article 17(1): at most 8 hours a day and 48 a week; Article 21: at least one paid rest day a week.
MAX_DAILY_HOURS, MAX_WEEKLY_HOURS = 8, 48
STAFF = [('office', 'Office staff'), ('site', 'Site staff')]
RENEWALS = [('agreement', 'Renewed by written agreement'), ('end', 'Ends on its end date')]
END_OF_SERVICE = [('gratuity', 'End-of-service gratuity (Article 51)'),
                  ('savings', 'Alternative end-of-service savings scheme'),
                  ('pension', 'Pension (UAE and GCC nationals)')]
SPONSORS = [('employer', 'This company'), ('group', 'Another company of the group'), ('family', 'A family member'),
            ('self', 'Self-sponsored (long-term residence)'), ('national', 'Not needed (UAE or GCC national)')]
# Contract terms a template passes on to the employee's contract.
# Count phrases in both languages (jakh_core/plural.py picks the CLDR form: Arabic has six).
MONTHS = {'en': {'one': '{count} month', 'other': '{count} months'},
          'ar': {'one': 'شهر واحد', 'two': 'شهران', 'few': '{count} أشهر', 'many': '{count} شهرًا', 'other': '{count} شهر'}}
DAYS = {'en': {'one': '{count} day', 'other': '{count} days'},
        'ar': {'one': 'يوم واحد', 'two': 'يومان', 'few': '{count} أيام', 'many': '{count} يومًا', 'other': '{count} يوم'}}
TEMPLATE_FIELDS = ['jakh_work_pattern', 'jakh_staff_category', 'jakh_probation_months', 'jakh_notice_days', 'jakh_renewal',
                   'jakh_annual_leave_days', 'jakh_leave_plan_id', 'jakh_end_of_service', 'jakh_site_project_id',
                   'work_location_id', 'jakh_visa_sponsor', 'jakh_housing_allowance', 'jakh_transport_allowance',
                   'jakh_other_allowance']


class Version(models.Model):
    _inherit = 'hr.version'

    jakh_contract_country = fields.Char(related='company_id.root_id.country_id.code')
    jakh_qiwa_reference = fields.Char(string='Qiwa contract reference', groups=HR, tracking=1, copy=False)
    jakh_qiwa_documented_on = fields.Date(string='Documented in Qiwa on', groups=HR, tracking=1, copy=False)

    jakh_work_pattern = fields.Selection(
        WORK_PATTERNS, string='Work pattern', groups=HR, tracking=1, default='full_time',
        help='The work pattern (Federal Decree-Law No. 33 of 2021, Article 7; Cabinet Resolution No. 1 of 2022, '
             'Article 5): full-time for one employer; part-time for agreed hours or days; temporary work for a set period '
             'or job; flexible work whose hours or days change with the work; remote work outside the workplace; or job '
             'sharing, where workers split the tasks and the pay.')
    jakh_staff_category = fields.Selection(STAFF, string='Office or site', groups=HR, tracking=1, default='office',
                                           help='Site staff work on projects to the site\'s schedule; office staff in the office.')
    jakh_probation_months = fields.Integer(string='Probation (months)', groups=HR, tracking=1, default=6,
                                           help='At most six months, once with an employer (Article 9). To end it the '
                                                'employer gives 14 days\' written notice; a worker moving to another UAE '
                                                'employer gives one month\'s.')
    jakh_probation_end = fields.Date(string='Probation ends', groups=HR, compute='_compute_jakh_probation_end')
    jakh_notice_days = fields.Integer(string='Notice period (days)', groups=HR, tracking=1, default=30,
                                      help='The notice either party gives to end the contract: 30 to 90 days (Article 43).')
    jakh_renewal = fields.Selection(RENEWALS, string='Renewal', groups=HR, tracking=1, default='agreement')
    jakh_annual_leave_days = fields.Integer(
        string='Annual leave (days a year)', groups=HR, tracking=1, default=30,
        help='Full-time workers have 30 days for each year of service, and two days a month after six months in their '
             'first year (Article 29); part-time workers in proportion to their hours, at least five working days a '
             'year (Cabinet Resolution No. 1 of 2022, Article 18).')
    jakh_leave_plan_id = fields.Many2one(
        'hr.leave.accrual.plan', string='Annual leave plan', groups='hr_holidays.group_hr_holidays_user', tracking=1,
        default=lambda self: self.env.ref('jakh_resources.uae_annual_leave_plan', raise_if_not_found=False),
        help='The UAE annual leave plan the allocation accrues on.')
    jakh_end_of_service = fields.Selection(END_OF_SERVICE, string='End of service', groups=HR, tracking=1, default='gratuity',
                                           help='The law\'s gratuity on the last basic wage; the Alternative Voluntary End '
                                                'of Service Scheme (Cabinet Resolution No. 96 of 2023) when the employer '
                                                'joined it for this category of worker; or the pension of UAE and GCC '
                                                'nationals.')
    jakh_site_project_id = fields.Many2one('project.project', string='Site', groups=HR, tracking=1, check_company=True,
                                           help='For site staff: the project they are posted to.')
    jakh_visa_sponsor = fields.Selection(SPONSORS, string='Visa sponsor', groups=HR, tracking=1, default='employer')
    jakh_visa_no = fields.Char(related='employee_id.visa_no', string='Visa number', groups=HR)
    jakh_visa_expire = fields.Date(related='employee_id.visa_expire', string='Visa expiry', groups=HR)
    jakh_permit_no = fields.Char(related='employee_id.permit_no', string='Work permit number', groups=HR)
    jakh_permit_expire = fields.Date(related='employee_id.work_permit_expiration_date', string='Work permit expiry', groups=HR)
    jakh_weekly_hours = fields.Float(string='Hours a week', groups=HR, compute='_compute_jakh_schedule')
    jakh_daily_hours = fields.Float(string='Hours a day', groups=HR, compute='_compute_jakh_schedule')
    jakh_rest_days = fields.Char(string='Rest days', groups=HR, compute='_compute_jakh_schedule',
                                 help='The days the working schedule has no working hours.')
    jakh_schedule_warning = fields.Char(string='Schedule check', groups=HR, compute='_compute_jakh_schedule',
                                        help='The working schedule against the law: at most 8 hours a day and 48 a week '
                                             '(Article 17), and at least one paid rest day a week (Article 21).')

    def _jakh_contract_company(self, values):
        employee = self.env['hr.employee'].browse(values.get('employee_id', self.env.context.get('default_employee_id')))
        return employee.company_id or self.env['res.company'].browse(
            values.get('company_id', self.env.context.get('default_company_id'))) or self.env.company

    @api.model
    def default_get(self, field_names):
        values = super().default_get(field_names)
        if self._jakh_contract_company(values).root_id.country_id.code == 'SA':
            for name in set(field_names) & SAUDI_CONTRACT_DEFAULTS.keys():
                if 'default_' + name not in self.env.context:
                    values[name] = SAUDI_CONTRACT_DEFAULTS[name]
        return values

    @api.model_create_multi
    def create(self, values_list):
        prepared = []
        for values in values_list:
            if self._jakh_contract_company(values).root_id.country_id.code == 'SA':
                values = {**SAUDI_CONTRACT_DEFAULTS, **values}
            prepared.append(values)
        return super().create(prepared)

    @api.constrains('jakh_probation_months', 'jakh_notice_days', 'jakh_annual_leave_days')
    def _check_jakh_terms(self):
        for version in self:
            if not 0 <= version.jakh_probation_months <= PROBATION_MONTHS:
                raise ValidationError(self.env._(_lt('Probation is at most %(months)s months.', months=PROBATION_MONTHS)))
            if version.jakh_contract_country != 'SA' and version.jakh_notice_days and not (
                    NOTICE_DAYS[0] <= version.jakh_notice_days <= NOTICE_DAYS[1]):
                raise ValidationError(self.env._(_lt('The notice period is between %(low)s and %(high)s days.', low=NOTICE_DAYS[0], high=NOTICE_DAYS[1])))
            if not 0 <= version.jakh_annual_leave_days <= 365:
                raise ValidationError(self.env._(_lt('Annual leave is a number of days in a year.')))

    @api.constrains('jakh_qiwa_reference', 'jakh_qiwa_documented_on', 'jakh_notice_days')
    def _check_jakh_saudi_terms(self):
        for version in self:
            if version.jakh_contract_country != 'SA':
                continue
            if version.jakh_qiwa_documented_on and not (version.jakh_qiwa_reference or '').strip():
                raise ValidationError(self.env._(_lt('Enter the Qiwa contract reference before recording its documentation date.')))
            if version.jakh_notice_days < 0:
                raise ValidationError(self.env._(_lt('Notice days cannot be negative.')))

    @api.constrains('jakh_leave_plan_id')
    def _check_jakh_saudi_leave_plan(self):
        for version in self.filtered(lambda row: row.jakh_contract_country == 'SA'):
            plan_country = version.sudo().jakh_leave_plan_id.work_entry_type_id.country_id.code
            if plan_country and plan_country != 'SA':
                raise ValidationError(self.env._(_lt('Choose a Saudi time-off plan for the Saudi company.')))

    @api.depends('contract_date_start', 'jakh_probation_months')
    def _compute_jakh_probation_end(self):
        for version in self:
            start = version.contract_date_start
            version.jakh_probation_end = (start + relativedelta(months=version.jakh_probation_months, days=-1)
                                          if start and version.jakh_probation_months else False)

    @api.depends('resource_calendar_id.attendance_ids.hour_from', 'resource_calendar_id.attendance_ids.hour_to',
                 'resource_calendar_id.attendance_ids.duration_hours')
    def _compute_jakh_schedule(self):
        names = dict(self.env['resource.calendar.attendance']._fields['dayofweek']._description_selection(self.env))
        for version in self:
            calendar = version.resource_calendar_id
            version.jakh_schedule_warning = False
            if not calendar:
                version.jakh_weekly_hours = version.jakh_daily_hours = 0.0
                version.jakh_rest_days = False
                continue
            # sudo: the schedule's days and hours, for a contract the user may read.
            attendances = calendar.sudo().attendance_ids.filtered(lambda line: line.day_period != 'lunch' and not line.date)
            working = {line.dayofweek for line in attendances}
            hours = lambda line: line.duration_hours if line.duration_based else line.hour_to - line.hour_from
            version.jakh_weekly_hours = sum(hours(line) for line in attendances)
            version.jakh_daily_hours = version.jakh_weekly_hours / len(working) if working else 0.0
            version.jakh_rest_days = ', '.join(names[str(day)] for day in range(7) if str(day) not in working) or False
            daily = {}
            for line in attendances:
                daily[line.dayofweek] = daily.get(line.dayofweek, 0.0) + hours(line)
            problems = []
            if version.jakh_weekly_hours > MAX_WEEKLY_HOURS + 0.01 or any(hours > MAX_DAILY_HOURS + 0.01 for hours in daily.values()):
                problems.append(self.env._(_lt('More than %(day)s hours a day or %(week)s hours a week', day=MAX_DAILY_HOURS, week=MAX_WEEKLY_HOURS)))
            if len(working) >= 7:
                problems.append(self.env._(_lt('No weekly rest day')))
            version.jakh_schedule_warning = ' · '.join(problems) or False

    @api.onchange('contract_date_start', 'jakh_probation_months')
    def _onchange_jakh_probation(self):
        for version in self:
            if version.contract_date_start and version.jakh_probation_months:
                version.trial_date_end = version.contract_date_start + relativedelta(months=version.jakh_probation_months, days=-1)

    @api.depends_context('lang')
    def _compute_display_name(self):
        """An employee's versions are labelled with the engine's CLDR medium date, which in Arabic carries right-to-left
        marks (dd‏/MM‏/y): in the employee form's version bar they scramble the date ("012026/10/" for 01/10/2026). In a
        right-to-left language the label is the language's own day-first date, like every other date on the screen.
        Other languages keep the engine's label, which its version bar parses to sort the versions."""
        super()._compute_display_name()
        if get_lang(self.env).direction != 'rtl':
            return
        for version in self.filtered(lambda version: version.employee_id and version.date_version):
            label = format_date(version.env, version.date_version)
            version.display_name = label.translate(str.maketrans('', '', '\u200e\u200f\u061c'))

    @api.model
    def _get_whitelist_fields_from_template(self):
        return super()._get_whitelist_fields_from_template() + TEMPLATE_FIELDS

    def action_jakh_open_contract(self):
        """The contract's own form (the engine's contract history listed versions without a form)."""
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': 'hr.version', 'res_id': self.id, 'target': 'current',
                'name': self.env._(_lt('Contract · %(name)s', name=self.employee_id.name or self.name or '')),
                'views': [[self.env.ref(CONTRACT_FORM).id, 'form']]}

    def _jakh_print(self, lang):
        self.ensure_one()
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError(self.env._(_lt('Only HR managers print employment contracts: they show the pay.')))
        self.check_access('read')
        report = self.env.ref(REPORT_ACTION).with_context(lang=lang)
        return report.report_action(self)

    def action_jakh_print_contract_en(self):
        return self._jakh_print('en_US')

    def action_jakh_print_contract_ar(self):
        if not self.env['res.lang']._lang_get('ar_001'):
            raise UserError(self.env._(_lt('Arabic is not installed in this database.')))
        return self._jakh_print('ar_001')

    # ------------------------------------------------------------ printed contract

    def _jakh_contract_terms(self):
        """The printed contract's facts as whole sentences in the reader's language (so Arabic reads naturally), read
        as the HR manager printing it (pay included: HR managers only)."""
        self.ensure_one()
        _ = self.env._
        employee = self.employee_id
        company = self.company_id or self.env.company
        selection = lambda record, field: (dict(record._fields[field]._description_selection(self.env)).get(record[field]) or ''
                                           if field in record._fields and record[field] else '')
        date = lambda value: format_date(self.env, value) if value else ''
        def money(amount):
            return formatLang(self.env, amount or 0.0, currency_obj=company.currency_id)
        number = lambda value: formatLang(self.env, value, digits=0 if value == int(value) else 1)
        hours = ''
        if self.jakh_weekly_hours:
            hours = _('%(weekly)s hours a week, about %(daily)s hours a day', weekly=number(round(self.jakh_weekly_hours, 1)),
                      daily=number(round(self.jakh_daily_hours, 1)))
        lang = self.env.lang
        probation = _('None')
        if self.jakh_probation_months:
            months = count_phrase(lang, self.jakh_probation_months, MONTHS)
            probation = (_('%(months)s, until %(date)s', months=months, date=date(self.jakh_probation_end))
                         if self.jakh_probation_end else months)
        # sudo: the plan's name only, for the printed contract (HR managers without time-off rights print too).
        plan = self.sudo().jakh_leave_plan_id
        if self.jakh_contract_country == 'SA' and plan.work_entry_type_id.country_id.code not in (False, 'SA'):
            plan = plan.browse()
        days = count_phrase(lang, self.jakh_annual_leave_days, DAYS)
        leave = _('%(days)s a year (%(plan)s)', days=days, plan=plan.name) if plan else _('%(days)s a year', days=days)
        valid = lambda number_, expiry: (_('%(number)s, valid until %(date)s', number=number_, date=date(expiry)) if number_ and expiry
                                         else number_ or '')
        # sudo: the site's name only (HR may not read the project itself).
        place = ' · '.join(filter(None, [self.work_location_id.name, self.sudo().jakh_site_project_id.name]))
        return {
            'header': _('Contract: %(reference)s · Effective from: %(date)s', reference=self.name or employee.name or self.display_name,
                        date=date(self.date_version)),
            'employer': ', '.join(filter(None, [company.name, company.city, company.country_id.name])),
            'employee': employee.name or _('[Employee name]'), 'nationality': employee.country_id.name or '',
            'birthday': date(employee.birthday),
            'qualification': ', '.join(filter(None, [selection(employee, 'certificate'), employee.study_field or ''])),
            'passport': employee.passport_id or '', 'emirates_id': employee.identification_id or '',
            'person_id': employee.jakh_wps_person_id or '',
            'saudi': self.jakh_contract_country == 'SA',
            'qiwa_reference': self.jakh_qiwa_reference or '',
            'qiwa_documented_on': date(self.jakh_qiwa_documented_on),
            'position': ' · '.join(filter(None, [job_label(self), self.department_id.name])),
            'pattern': ' · '.join(filter(None, [selection(self, 'jakh_work_pattern'), selection(self, 'jakh_staff_category')])),
            'place': place, 'hours': hours, 'rest_days': self.jakh_rest_days or '',
            'start': date(self.contract_date_start), 'end': date(self.contract_date_end) or _('Not set'),
            'renewal': selection(self, 'jakh_renewal'), 'probation': probation,
            'notice': count_phrase(lang, self.jakh_notice_days, DAYS), 'leave': leave,
            'end_of_service': selection(self, 'jakh_end_of_service'), 'sponsor': selection(self, 'jakh_visa_sponsor'),
            'visa': valid(employee.visa_no, employee.visa_expire), 'permit': valid(employee.permit_no, employee.work_permit_expiration_date),
            'basic': money(self.wage), 'housing': money(self.jakh_housing_allowance), 'transport': money(self.jakh_transport_allowance),
            'other': money(self.jakh_other_allowance), 'total': money(self.jakh_total_wage),
            'printed': _('Prepared from the contract record on %(date)s.', date=date(fields.Date.context_today(self))),
        }


def job_label(record):
    """The position in the reader's language: the job position's (translated) name unless the title was written by
    hand (the engine copies the position's English name into the title)."""
    job = record.job_id
    if job and (not record.job_title or record.job_title == job.with_context(lang='en_US').name):
        return job.name
    return record.job_title or job.name or ''


class Employee(models.Model):
    _inherit = 'hr.employee'

    def action_jakh_open_contract(self):
        """The current contract, in its own form."""
        self.ensure_one()
        if not self.version_id:
            raise UserError(self.env._(_lt('%(name)s has no contract yet.', name=self.name)))
        return self.version_id.action_jakh_open_contract()

    def action_open_versions(self):
        """The contract history opens each version's contract form (the engine listed them without one)."""
        action = super().action_open_versions()
        form = self.env.ref(CONTRACT_FORM).id
        action['views'] = [view for view in action.get('views') or [] if view[1] != 'form'] + [(form, 'form')]
        action['view_mode'] = ','.join(view[1] for view in action['views'])
        return action


class Report(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {REPORT}
