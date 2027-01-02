"""Examples for the newer people, contract and control screens on the demonstration database (30 December 2026).

Payroll with its salary file for testing, monthly provisions, final settlements, camps and buses, health insurance,
document renewals, employee reviews, recruitment, midday break, Emiratisation; letters, transmittals and samples with
their approval steps; permits to work; report inbox; health check. These screens came after the last sample data.

Each part adds its own records when its screens show too few, whatever the demonstration already has, and uses no
earlier record that may differ between databases. Every step is the normal action of the person whose job it is. Wages, limits, targets, rates and identifiers are made-up examples and the
records say so; no salary file is sent to anybody. Payroll cost and housing are left waiting for Finance to accept, so
no earlier project changes its figures.

As the platform owner (never superuser), demonstration database and company only, offline, no mail. Earlier accounting
and project-control rows are compared and must be unchanged. A step that cannot run is undone and named, and the next release
tries it again. Default rolls back. Recorded in KEY; a replay finds it and changes nothing. verify() is read-only.
"""
import json
from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta
from odoo import Command, fields
from demo_steps import SKIPPED, run_steps, to_do
from demo_workshop import Workshop, picture
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from odoo.exceptions import UserError
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.people_contracts.v1'
NOTE = 'Example for the demonstration.'
PEOPLE = ('director', 'project_manager', 'hr_manager', 'cfo', 'accountant', 'quality_hse', 'technical_engineer', 'document_controller',
          'plant_manager', 'storekeeper', 'commercial_manager', 'tendering_manager', 'site_engineer', 'planner')
# Basic wage by words in the job title, first match; allowances follow from it.
WAGES = (('director', 32000), ('chief', 28000), ('construction manager', 20000), ('manager', 16000), ('senior', 13000), ('engineer', 9500),
         ('surveyor', 8500), ('estimator', 9000), ('auditor', 9500), ('accountant', 7500), ('officer', 6500), ('supervisor', 5500),
         ('foreman', 4200), ('operator', 3200), ('mechanic', 2800), ('electrician', 2800), ('driver', 2300), ('', 4500))
SKILLED = ('manager', 'engineer', 'chief', 'director', 'surveyor', 'estimator', 'auditor', 'accountant', 'officer', 'controller', 'supervisor')
SCREENS = {
    'jakh.payroll': 2, 'jakh.payroll.slip': 50, 'jakh.payroll.provision': 2, 'jakh.wps.company': 1, 'jakh.wps.exclusion': 1,
    'jakh.final.settlement': 2, 'jakh.labour.trueup.line': 1, 'jakh.camp': 1, 'jakh.transport.route': 1, 'jakh.housing.assignment': 6,
    'jakh.housing.recharge.line': 1, 'jakh.health.insurance': 4, 'jakh.document.renewal': 3, 'jakh.employee.review': 3,
    'jakh.midday.flag': 2, 'jakh.emiratisation.year': 1, 'jakh.workforce.localization': 1, 'hr.applicant': 4,
    'jakh.project.correspondence': 6, 'jakh.correspondence.policy': 1, 'jakh.assistant.notice.clause': 2, 'jakh.report.inbox': 1,
    'jakh.health.run': 1,
}
LEAVER = 'Prakash Nair'


def fail(message):
    raise UserError('People and contract examples: %s' % message)


class Examples(Workshop):
    def __init__(self, env, manifest):       # the workshop people are not needed here
        self.env, self.company = env, env['res.company'].browse(manifest['company_id'])
        self.real_today = fields.Date.context_today(env.user)
        self.people = {code: self._person(code) for code in PEOPLE}
        self.people['hr_second'] = self._workshop_person('hr_second', 'Mariam Haddad', 'hr_manager')
        self.records = {}
        self.this_month = self.real_today.replace(day=1)
        self.roster = self.env['hr.employee'].search([('company_id', '=', self.company.id)], order='id')

    # ------------------------------------------------------------ helpers

    def short(self, *models):
        """Whether one of these screens shows fewer records of the demonstration company than it should."""
        for model in models:
            Model = self.env[model].with_context(active_test=False)
            if Model.search_count([('company_id', '=', self.company.id)] if 'company_id' in Model._fields else []) < SCREENS[model]:
                return True
        print('PEOPLE already has', *models, flush=True)
        return False

    def named_account(self, name, kind):
        """An account of the demonstration company's chart, by its English name."""
        Account = self.env['account.account'].with_context(lang='en_US')
        found = Account.search([('company_ids', 'in', self.company.ids), ('name', '=', name), ('account_type', '=', kind)], limit=1)
        return found or Account.search([('company_ids', 'in', self.company.ids), ('account_type', '=', kind)], order='id', limit=1)

    def staff(self, *names):
        rows = self.roster.filtered(lambda employee: employee.name in names)
        if len(rows) != len(names):
            fail('sample employees are missing: %s' % (set(names) - set(rows.mapped('name'))))
        return self.act('hr_manager', rows.sorted(lambda employee: names.index(employee.name)))

    def evidence(self, env, record, name):
        return env['ir.attachment'].create({'name': name + '.png', 'raw': picture(name), 'res_model': record._name, 'res_id': record.id})

    # ------------------------------------------------------------ people

    def salaries(self):
        """Give every sample employee what payroll needs; only what is missing is filled in."""
        start = self.this_month - relativedelta(months=7)
        for employee in self.act('hr_manager', self.roster):
            if not employee.version_id.contract_date_start:
                employee.version_id.write({'contract_date_start': start, 'date_version': start})
            self.pay_details(employee)
        national = self.staff('Khalid Al Mansoori')
        if not national.country_id:
            national.country_id = self.env.ref('base.ae')
            national.version_id.jakh_end_of_service = 'pension'

    def pay_details(self, employee):
        """The contract wage and the identifiers for the salary file, where the employee has none."""
        title, version = (employee.job_title or '').lower(), employee.version_id
        if not version.wage:
            basic = next(wage for word, wage in WAGES if word in title)
            version.write({'wage': basic, 'jakh_housing_allowance': round(basic * 0.35), 'jakh_transport_allowance': 400 if basic < 9000 else 1000})
        details = {'jakh_wps_person_id': '%014d' % (90000000000000 + employee.id), 'jakh_wps_routing': '000000009',
                   'jakh_wps_account': 'EXAMPLE%010d' % employee.id,
                   'jakh_emiratisation_skill': 'skilled' if any(word in title for word in SKILLED) else 'not_skilled'}
        missing = {name: value for name, value in details.items() if not employee[name]}
        if missing:
            employee.write(missing)

    def settings(self):
        HR = self.by('hr_manager')
        journal = self.env['account.journal'].search([('company_id', '=', self.company.id), ('code', '=', 'PAYR')]) or self.env[
            'account.journal'].create({'name': 'Payroll', 'code': 'PAYR', 'type': 'general', 'company_id': self.company.id})
        self.pay = {'journal_id': journal.id, 'expense_account_id': self.named_account('Basic Salary', 'expense').id,
                    'payable_account_id': self.named_account('Accrued - Salaries', 'liability_current').id,
                    'deduction_account_id': self.named_account('Other Debtors', 'asset_current').id}
        settings = HR['jakh.payroll.settings'].search([('company_id', '=', self.company.id)]) or HR['jakh.payroll.settings'].create(
            {'company_id': self.company.id})
        accounts = {
            'provision_journal_id': journal.id,
            'gratuity_expense_account_id': self.named_account('End Of Service Indemnity', 'expense').id,
            'gratuity_provision_account_id': self.named_account('End of Service Provision', 'liability_non_current').id,
            'leave_expense_account_id': self.named_account('Leave Salary', 'expense').id,
            'leave_provision_account_id': self.named_account('Leave Days Provision', 'liability_current').id,
            'settlement_expense_account_id': self.named_account('Personnel Cost Others', 'expense').id,
            'settlement_payable_account_id': self.named_account('Accrued Other Personnel Cost', 'liability_current').id,
            'settlement_deduction_account_id': self.pay['deduction_account_id']}
        settings.write({name: value for name, value in accounts.items() if not settings[name]})
        # The last whole summer: its break is over, so the two flags of midday() lie in the past.
        year = self.real_today.year - (self.real_today < self.real_today.replace(month=9, day=15))
        self.summer = settings.midday_break_ids.filtered(lambda window: window.date_from.year == year)[:1]
        if not self.summer:
            settings.write({'midday_break_ids': [Command.create({
                'date_from': date(year, 6, 15), 'date_to': date(year, 9, 15), 'hour_from': 12.5, 'hour_to': 15.0})]})
            self.summer = settings.midday_break_ids.filtered(lambda window: window.date_from.year == year)
        self.keep('payroll_settings', settings)

    def pay_month(self):
        """The payroll of these examples: last month's, or this month's in its last week, or an earlier one. The month must
        have no payroll yet, and no earlier record may stop it."""
        Payroll = self.by('hr_manager')['jakh.payroll']
        taken = set(Payroll.search([('company_id', '=', self.company.id)]).mapped('month'))
        order = (1, 0, 2, 3, 4, 5, 6) if self.real_today.day >= 25 else (1, 2, 3, 4, 5, 6, 0)
        months = [month for month in (self.this_month - relativedelta(months=back) for back in order) if month not in taken]
        payroll, stops = Payroll, []
        for month in months:
            if payroll:
                payroll.month = month
            else:
                payroll = Payroll.create(dict(self.pay, company_id=self.company.id, month=month))
            stops = self.stops(payroll)
            if not stops:
                break
            print('PEOPLE payroll of', month, 'is stopped by', len(stops), 'records, first:', stops[0], flush=True)
        if not payroll or stops:
            fail('no month is free for a payroll: %s' % stops[:3])
        self.done, self.month = payroll, payroll.month
        self.month_end = self.month.replace(day=monthrange(self.month.year, self.month.month)[1])

    def stops(self, payroll):
        """What the payroll check lists as stopping this payroll."""
        check = self.env['jakh.payroll.check'].browse(payroll.action_precheck()['res_id'])
        return check.line_ids.filtered(lambda line: line.kind == 'stop').mapped('problem')

    def leaver(self):
        """A carpenter whose last month this was: his hours on site carry the project cost of the next examples. His time
        has no hourly cost, so the project's cost is unchanged until Finance accepts the payroll cost."""
        HR = self.by('hr_manager')
        start = self.month_end + timedelta(days=1) - relativedelta(years=4)
        self.carpenter = HR['hr.employee'].create({'name': LEAVER, 'job_title': 'Carpenter', 'company_id': self.company.id, 'tz': 'Asia/Dubai'})
        self.carpenter.version_id.write({'contract_date_start': start, 'date_version': start, 'contract_date_end': self.month_end})
        self.pay_details(self.carpenter)
        self.keep('leaver', self.carpenter)
        packages = self.env['jakh.wbs'].search([('project_id.name', 'like', 'Marina Gate'), ('company_id', '=', self.company.id),
                                                ('state', '=', 'released')], order='code, id', limit=2)
        if not packages:
            fail('the sample project has no released work package.')
        days = [day for day in (self.month + timedelta(days=index) for index in range(6, 26)) if day.weekday() < 5]
        rows = self.by('project_manager')['account.analytic.line'].create([{
            'name': 'Shuttering' if index % 2 else 'Formwork repair', 'employee_id': self.carpenter.id, 'date': day, 'unit_amount': 8,
            'project_id': packages[index % len(packages)].project_id.id, 'jakh_wbs_id': packages[index % len(packages)].id}
            for index, day in enumerate(days[:12])])
        self.keep('site_hours', rows)

    def leave(self):
        """Annual leave earned, so the leave provision and the settlement have days to pay."""
        kind = self.env.ref('jakh_resources.uae_leave_annual')
        for employee in self.carpenter | self.staff('Senthil Kumar', 'Joseph Mathew', 'Wasim Qadir'):
            row = self.by('hr_manager')['hr.leave.allocation'].create({
                'name': 'Annual leave', 'employee_id': employee.id, 'work_entry_type_id': kind.id, 'number_of_days': 12,
                'date_from': self.month.replace(month=1, day=1)})
            if row.state != 'validate':
                row.action_approve()

    def payroll(self):
        HR, done = self.by('hr_manager'), self.done
        absent = self.staff('Nabil Aoun')
        self.keep('wps_exclusion', HR['jakh.wps.exclusion'].create({
            'employee_id': absent.id, 'reason': 'court_complaint', 'date_from': self.month, 'note': NOTE + ' No real case.',
            'document_ids': [Command.create({'name': 'Court referral.png', 'raw': picture('Court referral')})]}))
        self.keep('wps_company', HR['jakh.wps.company'].search([('company_id', '=', self.company.id)]) or HR['jakh.wps.company'].create({
            'company_id': self.company.id, 'provider': 'al_ansari', 'employer_id': '0000000000047', 'employer_routing': '000000002',
            'specification': NOTE + ' Enter the agreement of your own payroll agent.',
            'profile': HR['jakh.wps.company']._fields['profile'].selection[-1][0]}))
        done.action_prepare()
        self.act('hr_second', done).action_approve()
        self.act('accountant', done).action_post()
        self.keep('payroll', done)
        done._wps_generate('test')
        for kind in ('gratuity', 'leave'):
            row = HR['jakh.payroll.provision'].create({'company_id': self.company.id, 'month': self.month, 'kind': kind})
            row.action_prepare()
            self.act('accountant', row).action_post()
            self.keep('provision_' + kind, row)

    def settlements(self):
        """The carpenter's settlement, posted; and a driver's who leaves at the end of this month, waiting for approval."""
        Settlement = self.by('hr_manager')['jakh.final.settlement']
        first = Settlement.create({'company_id': self.company.id, 'employee_id': self.carpenter.id, 'end_date': self.month_end,
                                   'notice_days_unworked': 0})
        first.action_prepare()
        self.act('hr_second', first).action_approve()
        self.act('accountant', first).action_post()
        last = self.this_month + relativedelta(months=1, days=-1)
        driver = self.staff('Wasim Qadir')
        driver.version_id.contract_date_end = last
        second = Settlement.create({'company_id': self.company.id, 'employee_id': driver.id, 'end_date': last, 'notice_days_unworked': 10})
        second.action_prepare()
        self.keep('settlements', first | second)
        self.carpenter.active = False      # gone and settled; payroll no longer expects a contract

    def next_payroll(self):
        """This month's payroll, prepared and waiting for approval; still a draft when a record stops it."""
        Payroll = self.by('hr_manager')['jakh.payroll']
        if Payroll.search_count([('company_id', '=', self.company.id), ('month', '=', self.this_month)]):
            return
        payroll = Payroll.create(dict(self.pay, company_id=self.company.id, month=self.this_month))
        if not self.stops(payroll):
            payroll.action_prepare()
        self.keep('payroll_open', payroll)

    def spread(self):
        """Payroll cost to the projects by timesheet hours. Left waiting for Finance to accept."""
        self.by('accountant')['jakh.labour.trueup'].create({
            'company_id': self.company.id, 'month': self.month, 'journal_id': self.pay['journal_id'],
            'expense_account_id': self.named_account('Studies & works', 'expense_direct_cost').id,
            'clearing_account_id': self.pay['payable_account_id']}).action_spread()
        self.keep('payroll_spread', self.env['jakh.labour.trueup.line'].search([('payroll_id', '=', self.done.id)]))

    def housing(self):
        HR, Finance = self.by('hr_manager'), self.by('accountant')
        camp = HR['jakh.camp'].create({'name': 'Workers camp A', 'company_id': self.company.id, 'bed_ids': [
            Command.create({'name': 'Room %d bed %d' % (room, bed)}) for room in (1, 2, 3) for bed in (1, 2, 3, 4)]})
        route = HR['jakh.transport.route'].create({'name': 'Camp A to the site', 'company_id': self.company.id, 'seats': 30})
        Finance['jakh.housing.rate'].create([{'camp_id': camp.id, 'date_from': self.month, 'monthly_cost': 6000},
                                             {'route_id': route.id, 'date_from': self.month, 'monthly_cost': 4500}])
        rows = HR['jakh.housing.assignment']
        crew = self.carpenter | self.staff('Senthil Kumar', 'Rizwan Ahmed', 'Manoj Pandey', 'Kamal Uddin', 'Abdul Basit', 'Ranjit Singh')
        for bed, employee in zip(camp.bed_ids, crew):
            until = self.month_end if employee == self.carpenter else False
            rows |= rows.create({'employee_id': employee.id, 'kind': 'bed', 'bed_id': bed.id, 'date_from': self.month, 'date_to': until})
            rows |= rows.create({'employee_id': employee.id, 'kind': 'seat', 'route_id': route.id, 'date_from': self.month, 'date_to': until})
        self.keep('camp', camp)
        self.keep('bus', route)
        self.keep('beds_and_seats', rows)
        Finance['jakh.housing.recharge'].create({
            'month': self.month, 'journal_id': self.pay['journal_id'],
            'expense_account_id': self.named_account('Studies & works', 'expense_direct_cost').id,
            'recovery_account_id': self.named_account('Housing Allowance', 'expense').id}).action_recharge()
        self.keep('housing_recharge', self.env['jakh.housing.recharge.line'].search([('company_id', '=', self.company.id)]))

    def documents(self):
        """Documents near their expiry, the renewals the nightly job opens for them, and health covers."""
        HR, today = self.by('hr_manager'), self.real_today
        moving = self.env['hr.employee']
        if self.short('jakh.document.renewal'):
            days = {'Senthil Kumar': ('visa_expire', 80), 'Rizwan Ahmed': ('work_permit_expiration_date', 48),
                    'Manoj Pandey': ('jakh_emirates_id_expiry', 21), 'Grace Thomas': ('passport_expiration_date', 85),
                    'Jomon Varghese': ('visa_expire', 260), 'Hani Barakat': ('visa_expire', 410)}
            for name, (field, ahead) in days.items():
                employee = self.staff(name)
                employee[field] = today + timedelta(days=ahead)
                moving |= employee
            self.env['jakh.document.renewal'].sudo()._cron_document_alerts()
            rows = HR['jakh.document.renewal'].search([('employee_id', 'in', moving.ids)])
            urgent = rows.filtered(lambda row: row.document == 'emirates_id')
            urgent.step_ids[:2].write({'done': True})
            self.keep('renewals', rows)
            calendar = self.env['jakh.demo.calendar']
            for name, (field, _ahead) in days.items():
                calendar._register_records(self.staff(name).with_env(self.env), [field])
            calendar._register_records(rows.with_env(self.env), ['expiry_date'])
        if self.short('jakh.health.insurance'):
            insurer = self.env['res.partner'].create({'name': 'Example Health Insurance', 'is_company': True, 'comment': NOTE})
            covers = HR['jakh.health.insurance']
            for index, employee in enumerate(self.staff('Jomon Varghese', 'Hani Barakat', 'Grace Thomas', 'Rizwan Ahmed', 'Ahmed Raza')):
                covers |= covers.create({'employee_id': employee.id, 'insurer_id': insurer.id, 'date_start': today - timedelta(days=330 - 40 * index),
                                         'date_end': today + timedelta(days=34 + 40 * index), 'annual_premium': 1450 + 250 * index,
                                         'policy_number': 'EX-%04d' % (2201 + index)})
            covers[:4].action_confirm()
            self.keep('health_covers', covers)
            self.env['jakh.demo.calendar']._register_records(covers.with_env(self.env), ['date_start', 'date_end'])

    def reviews(self):
        if self.short('jakh.employee.review'):
            Review = self.by('hr_manager')['jakh.employee.review']
            first = Review.create({'employee_id': self.staff('Hamza Tariq').id, 'kind': 'probation', 'rating': 'meets', 'outcome': 'confirm',
                                   'strengths': 'Runs the morning safety talk well and writes clear reports.',
                                   'improve': 'Close the actions of each walk within the week.'})
            first.action_complete()
            second = Review.create({'employee_id': self.staff('Arif Hossain').id, 'kind': 'yearly', 'rating': 'exceeds',
                                    'strengths': 'His crew finished the block work ahead of the programme.',
                                    'objectives': 'Take the supervisor course before summer.'})
            second.action_complete()
            third = Review.create({'employee_id': self.staff('Sneha Kulkarni').id, 'kind': 'probation'})
            self.keep('reviews', first | second | third)
        if self.short('hr.applicant'):
            # On an older demonstration the HR manager may have no recruitment rights yet; the second one always has the present ones.
            recruiter = next((code for code in ('hr_manager', 'hr_second') if self.by(code)['hr.applicant'].has_access('create')), None)
            if not recruiter:
                fail('nobody in HR may enter applicants.')
            Applicant = self.by(recruiter)['hr.applicant']
            jobs = self.env['hr.job'].search([('company_id', 'in', (False, self.company.id))])
            stages = self.env['hr.recruitment.stage'].search([], order='sequence')
            # The interviewer already works in recruitment: Odoo gives anybody else an access group, and no earlier account may change.
            rows = Applicant
            for index, (name, title) in enumerate((('Amal Naji', 'Accountant'), ('Victor Lobo', 'Site Engineer'), ('Rania Aziz', 'Site Engineer'),
                                                   ('Dilip Menon', 'Crane Operator'), ('Farah Yousif', 'Document Controller'))):
                job = jobs.filtered(lambda row, title=title: row.with_context(lang='en_US').name == title)[:1] or jobs[:1]
                rows |= Applicant.create({'partner_name': name, 'job_id': job.id, 'company_id': self.company.id,
                                          'email_from': '%s@example.com' % name.split()[0].lower(), 'salary_expected': 4000 + 1500 * index,
                                          'interviewer_ids': [Command.set(self.people[recruiter].ids)] if 'interviewer_ids' in Applicant._fields else False,
                                          'stage_id': stages[min(index, len(stages) - 2)].id})
            self.keep('applicants', rows)
            self.keep('talent_pool', self.env['hr.talent.pool'].create({
                'name': 'Good candidates for the next project', 'company_id': self.company.id, 'pool_manager': self.people['hr_manager'].id}))

    def midday(self):
        if not self.short('jakh.midday.flag'):
            return
        crew = self.staff('Sunil Perera', 'Babu Thomas')
        crew.write({'jakh_outdoor_work': True})
        Attendance = self.by('hr_manager')['hr.attendance'].with_context(skip_time_rules=True)
        for index, employee in enumerate(crew):
            start = datetime.combine(self.summer.date_from + timedelta(days=30 + index), time(3))
            while start.weekday() >= 5 or Attendance.search_count([     # a working day without attendance of its own
                    ('employee_id', '=', employee.id), ('check_in', '<', start + timedelta(days=1)), ('check_out', '>', start - timedelta(days=1))]):
                start += timedelta(days=1)
            Attendance.create({'employee_id': employee.id, 'check_in': start, 'check_out': start + timedelta(hours=9 + index)})
        flags = self.by('hr_manager')['jakh.midday.flag'].search([('employee_id', 'in', crew.ids)])
        flags[:1].reason = 'A concrete pour that could not stop. Shade, water and extra breaks were given.'
        flags[:1].action_exception()
        self.keep('midday_flags', flags)

    def nationals(self):
        HR = self.by('hr_manager')
        if self.short('jakh.emiratisation.year'):
            self.keep('emiratisation', HR['jakh.emiratisation.year'].create({
                'company_id': self.company.id, 'year': self.real_today.year, 'large_from': 50, 'target_percent': 8, 'monthly_contribution': 5000,
                'rounding': 'down', 'source': "Example figures. Enter the ministry's own notice."}))
        if self.short('jakh.workforce.localization'):
            self.keep('localization', HR['jakh.workforce.localization'].create({
                'company_id': self.company.id, 'establishment_reference': 'EXAMPLE-001', 'assessment_scope': 'Building construction',
                'review_date': self.month_end, 'authority_reference': 'Example, not an official assessment', 'reported_target': '3 positions',
                'reported_band': 'Below the target', 'rate_reported': True, 'reported_rate': 4.0}))

    # ------------------------------------------------------------ contracts

    def party(self, role, contract, company):
        """The appointed party of the sample project. An older demonstration has none, so the director appoints one."""
        Party = self.by('director')['jakh.project.party']
        found = Party.search([('project_id', '=', self.site.id), ('role', '=', role), ('state', '=', 'active')], limit=1)
        if not found:
            found = Party.create({'project_id': self.site.id, 'role': role, 'partner_id': company().id, 'appointment_reference': NOTE,
                                  'contract_id': contract.id if role == 'employer' else False})
            found.action_activate()
            self.keep(role + '_party', found)
        return found.with_env(self.env)

    def consultant(self):
        """The sample consulting firm that the sales demonstration names."""
        Partner, name = self.by('director')['res.partner'], 'Al Noor Engineering Consultants'
        return Partner.search([('name', '=', name), ('parent_id', '=', False), ('company_id', 'in', (False, self.company.id))], limit=1) or Partner.create(
            {'name': name, 'is_company': True, 'company_id': self.company.id, 'comment': NOTE})

    def letters(self):
        if not self.short('jakh.project.correspondence'):
            return
        self.site = self.env['project.project'].search([('company_id', '=', self.company.id), ('name', 'like', 'Marina Gate')], limit=1)
        contract = self.env['jakh.project.contract'].search([('project_id', '=', self.site.id), ('state', '=', 'active')], order='id', limit=1)
        employer = self.party('employer', contract, lambda: contract.partner_id.commercial_partner_id)
        engineer = self.party('engineer', contract, self.consultant)
        Policy, now = self.env['jakh.correspondence.policy'], fields.Datetime.now()
        approvers = Policy.search([('project_id', '=', self.site.id)]).user_id
        # Whoever writes a letter cannot approve it, so an approver of this project does not write here.
        writer = next((env for env in (self.by('document_controller'), self.by('director'), self.env) if env.user not in approvers), None)
        if writer is None:
            fail('nobody is left to write the letters of the sample project.')
        Letter = writer['jakh.project.correspondence']
        owner = self.people['project_manager']

        def letter(subject, days, **values):
            row = Letter.create(dict({'subject': subject, 'project_id': self.site.id, 'channel': 'email',
                                      'sent_received_at': now - timedelta(days=days)}, **values))
            self.evidence(writer, row, subject)
            return row

        def register(row):
            """Register it, after the approval steps that the project already asks for."""
            if row._approval_policy():
                row.action_request_approval()
                while step := row.approval_step_ids.filtered(lambda step: step.state == 'pending'):
                    row.with_user(step.user_id)._record_approval_decision(row.approval_round, 'approved', NOTE)
                    row.invalidate_recordset()
            row.action_register()


        asked = letter('Revised gate levels for the podium', 9, kind='letter', direction='incoming', party_id=engineer.id,
                       source_reference='ENG/MG/114', responsible_id=owner.id, due_date=self.real_today - timedelta(days=2),
                       body='The Engineer asks for a drawing that shows the revised levels at both gates.')
        register(asked)
        answer = letter('Reply: revised gate levels', 3, kind='reply', direction='outgoing', recipient_ids=[Command.set(engineer.ids)],
                        source_reference='SC/MG/087', reply_to_id=asked.id, body='The drawing with the revised levels is with this letter.')
        register(answer)
        waiting = letter('Access to level 3 from next week', 2, kind='letter', direction='incoming', party_id=employer.id,
                         source_reference='EMP/MG/051', responsible_id=owner.id, due_date=self.real_today + timedelta(days=6),
                         body='The Employer gives access to level 3 from Monday and asks for the working hours.')
        register(waiting)
        sample = letter('Sample of the lobby floor tile', 12, kind='sample', direction='outgoing', recipient_ids=[Command.set(engineer.ids)],
                        source_reference='SC/MG/S-014', sample_reference='SMP-014', sample_description='Grey stone tile, 600 by 600, matt',
                        responsible_id=owner.id, due_date=self.real_today - timedelta(days=4))
        register(sample)
        decision = letter('Decision on sample SMP-014', 5, kind='reply', direction='incoming', party_id=engineer.id, reply_to_id=sample.id,
                          source_reference='ENG/MG/S-014', body='Accepted for the lobby. Send one more tile for the site office.',
                          sample_decision=Letter._fields['sample_decision'].selection[0][0], sample_delivered_on=self.real_today - timedelta(days=11))
        register(decision)
        revisions = self.env['jakh.document.revision'].search([('document_id.project_id', '=', self.site.id), ('state', '!=', 'draft')])
        chosen = self.env['jakh.document.revision'].concat(*[rows[:1] for rows in revisions.grouped('document_id').values()])[:2]
        issued = letter('Issue of structural and method documents', 7, kind='transmittal', direction='outgoing', revision_ids=[Command.set(chosen.ids)],
                        recipient_ids=[Command.set(engineer.ids)], source_reference='SC/MG/T-021')
        register(issued)
        policy = Policy.search([('project_id', '=', self.site.id), ('kind', '=', 'transmittal')]) or Policy.create([
            {'project_id': self.site.id, 'kind': 'transmittal', 'sequence': 10, 'name': 'Technical check', 'user_id': self.people['technical_engineer'].id},
            {'project_id': self.site.id, 'kind': 'transmittal', 'sequence': 20, 'name': 'Project manager', 'user_id': owner.id}])
        draft = letter('Issue of the next revision', 0, kind='transmittal', direction='outgoing', revision_ids=[Command.set(chosen[:1].ids)],
                       recipient_ids=[Command.set(engineer.ids)], source_reference='SC/MG/T-022')
        draft.action_request_approval()
        self.keep('correspondence', asked | answer | waiting | sample | decision | issued | draft)
        self.keep('correspondence_steps', policy)
        self.env['jakh.demo.calendar']._register_records(self.env['jakh.project.correspondence'].browse(waiting.id), ['due_date'])

    def clauses(self):
        if not self.short('jakh.assistant.notice.clause'):
            return
        contract = self.env['jakh.project.contract'].search([('company_id', '=', self.company.id), ('state', '=', 'active')], order='id', limit=1)
        rows = self.by('commercial_manager')['jakh.assistant.notice.clause'].create([
            {'contract_id': contract.id, 'clause': '20.1', 'trigger': NOTE + ' Notice of a claim after the event is known.', 'trigger_event': 'variation',
             'days_limit': 28, 'notify_party': 'The Engineer'},
            {'contract_id': contract.id, 'clause': '8.4', 'trigger': NOTE + ' Notice of a delay to the work.', 'days_limit': 14, 'notify_party': 'The Engineer'}])
        self.act('director', rows[:1]).action_confirm()
        self.keep('notice_clauses', rows)

    def enquiries(self):
        """New enquiries that nobody has qualified yet: the step before an opportunity."""
        Lead = self.by('director')['crm.lead']
        if Lead.search_count([('type', '=', 'lead'), ('company_id', '=', self.company.id)]):
            return
        self.keep('enquiries', Lead.create([
            {'name': 'Precast fence for a school', 'type': 'lead', 'partner_name': 'Bright Horizon School', 'contact_name': 'Mona Fares',
             'email_from': 'mona@example.com', 'company_id': self.company.id, 'description': 'Asks for a price for 240 metres of precast fence.'},
            {'name': 'Steel gates for a warehouse', 'type': 'lead', 'partner_name': 'Example Storage', 'contact_name': 'Adel Rashid',
             'email_from': 'adel@example.com', 'company_id': self.company.id, 'description': 'Six sliding gates. Wants a site visit first.'}]))

    def tenders(self):
        """Three tenders in the register of the tendering manager: one to decide on, one being priced and one submitted."""
        Lead, tenderer = self.by('tendering_manager')['crm.lead'], self.people['tendering_manager']
        if Lead.search_count([('jakh_is_tender', '=', True), ('jakh_tender_status', 'in', ('invitation', 'estimating', 'submitted'))]) >= 3:
            return
        now = fields.Datetime.now().replace(minute=0, second=0)
        client = self.env['res.partner'].search([('name', '=', 'Silver Palm Investments')], limit=1)
        rows = Lead.create([
            dict({'type': 'opportunity', 'jakh_is_tender': True, 'company_id': self.company.id, 'user_id': tenderer.id, 'jakh_estimator_id': tenderer.id,
                  'partner_id': client.id}, name=name, jakh_tender_reference=number, expected_revenue=value,
                 jakh_submission_deadline=now + timedelta(days=days), **more)
            for name, number, value, days, more in (
                ('School sports hall', 'EX-RFP-101', 6400000, 21, {}),
                ('Pump station building', 'EX-RFP-102', 3150000, 9, {'jakh_bond_required': True, 'jakh_bond_amount': 63000}),
                ('Boundary wall, second section', 'EX-RFP-103', 890000, 2, {
                    'jakh_bond_required': True, 'jakh_bond_amount': 17800, 'jakh_bond_issuer': 'Example Bank',
                    'jakh_bond_expiry': self.real_today + timedelta(days=150)}))])
        rows[1:].write({'jakh_bid_reason': NOTE + ' The work fits our team and the dates are possible.'})
        rows[1:].action_jakh_bid()
        rows[1].write({'jakh_clarification_ids': [Command.create({
            'number': 'Q-01', 'question': 'Is the crane rail part of this tender?', 'spec_reference': 'Drawing S-04'})]})
        rows[2].action_jakh_tender_submitted()
        self.keep('tenders', rows)
        self.env['jakh.demo.calendar']._register_records(rows.with_env(self.env), ['jakh_submission_deadline', 'jakh_bond_expiry'])

    def quotations(self):
        """Two quotations of the tendering manager, so the list that opens on "My quotations" is not empty."""
        Order = self.by('tendering_manager')['sale.order']
        if Order.search_count([('user_id', '=', self.people['tendering_manager'].id)]):
            return
        client = self.env['res.partner'].search([('name', '=', 'Silver Palm Investments')], limit=1)
        product = self.env['product.product'].search([('default_code', '=', 'JSD-SCOPE')], limit=1)
        rows = Order.create([{
            'partner_id': client.id, 'company_id': self.company.id, 'user_id': self.people['tendering_manager'].id, 'client_order_ref': ref,
            'order_line': [Command.create({'product_id': product.id, 'name': name, 'product_uom_qty': quantity, 'price_unit': price})],
        } for ref, name, quantity, price in (('EX-Q-01', 'Site survey and report', 1, 14500), ('EX-Q-02', 'Repair of 60 m boundary wall', 60, 410))])
        rows[1].write({'state': 'sent'})
        self.keep('quotations', rows)

    def expense_claims(self):
        """Two claims that wait for a decision. The yearly history has them already; a copy without it gets these."""
        if self.env['hr.expense'].sudo().search_count([('company_id', '=', self.company.id), ('state', '=', 'submitted')]):
            return
        rows = self.env['hr.expense']
        for code, name, amount, kind in (('site_engineer', 'Taxi to the consultant', 48.0, 'hr_expense.expense_product_travel_accommodation'),
                                         ('planner', 'Printing of the programme', 35.0, 'hr_expense.product_product_no_cost')):
            env = self.claimant(code)
            if not env:
                continue  # only a person with an employee record can claim an expense
            row = env['hr.expense'].create({'name': name, 'employee_id': env.user.employee_id.id, 'product_id': self.env.ref(kind).id, 'total_amount_currency': amount,
                                            'date': self.real_today, 'company_id': self.company.id})
            with patch.object(type(self.env['hr.expense']), '_send_submitted_expenses_mail', lambda claims: None):
                row.action_submit()
            rows |= row
        if rows:
            self.keep('expense_claims', rows.with_env(self.env))

    def claimant(self, code):
        """The environment of the person of this designation who has an employee record. A designation can have two accounts,
        the named colleague and the one of the first examples, and only one of them is an employee."""
        for user in self.people[code] | self.env['res.users'].sudo().search([('login', '=', 'view-as.' + code)]):
            env = self.env(user=user, context=dict(self.env.context, allowed_company_ids=[self.company.id]))
            if env.user.employee_id:
                return env
        return None

    def site_controls(self):
        Case = self.by('technical_engineer')['jakh.assurance.case']
        project = self.env['project.project'].search([('company_id', '=', self.company.id), ('name', 'like', 'Marina Gate')], limit=1)
        if not Case.search_count([('company_id', '=', self.company.id), ('kind', '=', 'permit')]):
            now = fields.Datetime.now().replace(minute=0, second=0)
            rows = Case
            for name, start, hours, go in (('Hot work: welding at the basement ramp', now - timedelta(hours=2), 8, True),
                                           ('Lifting: roof plant units', now + timedelta(days=1), 10, False)):
                row = Case.create({'name': name, 'kind': 'permit', 'project_id': project.id, 'severity': 'high', 'permit_start': start,
                                   'permit_end': start + timedelta(hours=hours), 'due_date': (start + timedelta(hours=hours)).date(),
                                   'responsible_id': self.people['project_manager'].id, 'description': NOTE + ' Fire watch, clear area and a named supervisor.'})
                row.action_submit()
                if go:
                    self.act('quality_hse', row).action_start()
                rows |= row
            self.keep('permits', rows)
            self.env['jakh.demo.calendar']._register_records(rows.with_env(self.env), ['permit_start', 'permit_end', 'due_date'])
        Document = self.by('document_controller')['jakh.document']
        if not Document.search_count([('company_id', '=', self.company.id), ('kind', '=', 'correspondence')]):
            self.keep('correspondence_file', Document.create({'name': 'Meeting notes with the consultant', 'code': 'MG-COR-001', 'kind': 'correspondence',
                                                              'project_id': project.id}))
        Submittal = self.env['jakh.submittal']
        plans = self.env['jakh.document.revision'].search([('document_id.kind', '=', 'itp'), ('company_id', '=', self.company.id)], limit=1)
        if plans and not Submittal.search_count([('document_kind', '=', 'itp')]):
            itp = self.by('technical_engineer')['jakh.submittal'].create({
                'subject': 'Inspection and test plan for review', 'project_id': plans.document_id.project_id.id, 'document_revision_id': plans.id,
                'description': NOTE})
            self.keep('itp_submission', itp)
        parts = self.env['maintenance.request'].search([('company_id', '=', self.company.id), ('state', 'not in', ('done', 'cancelled'))], limit=1)
        spare = self.env['product.product'].search([('is_storable', '=', True), ('company_id', 'in', (False, self.company.id)), ('qty_available', '>', 2)], limit=1)
        if parts and spare and not self.env['maintenance.request'].search_count([('jakh_parts_to_issue', '=', True)]):
            self.act('plant_manager', parts).write({'jakh_part_ids': [Command.create({'product_id': spare.id, 'quantity': 2})]})
            self.keep('repair_part', parts.jakh_part_ids)

    # ------------------------------------------------------------ control

    def reports(self):
        if not self.short('jakh.report.inbox'):
            return
        director = self.by('director')
        project = self.env['project.project'].search([('company_id', '=', self.company.id), ('name', 'like', 'Marina Gate')], limit=1)
        schedule = director['jakh.report.schedule'].create({
            'name': 'Weekly portfolio for the directors', 'project_id': project.id, 'owner_id': self.people['director'].id, 'report_type': 'portfolio',
            'recipient_preset_ids': [Command.set((self.people['director'] | self.people['cfo']).jakh_access_preset_id.ids)]})
        delivery = schedule._run_once(run_key='example-report')
        if delivery.state != 'generated':
            fail('the scheduled report was not made: %s' % delivery.error_message)
        self.keep('report_schedule', schedule)

    def health(self):
        """One finished health check of the sample company, with one accepted finding."""
        if not self.short('jakh.health.run'):
            return
        director = self.by('director')
        Run, Cron = director['jakh.health.run'], self.env.registry['ir.cron']
        answer = Run.request_run()

        def commit(cron, processed=0, *, remaining=None, deactivate=False):
            cron.env.flush_all()
            return 600

        with patch.object(Cron, '_commit_progress', commit), patch.object(Cron, '_rollback_progress', lambda cron: None):
            Run._cron_run()
        run = Run.browse(answer['run_id'])
        if run.state != 'done':
            fail('the health check did not finish.')
        self.keep('health_run', run)
        found = director['jakh.health.item'].search([('result_id.run_id', '=', run.id), ('result_id.result', '=', 'problems')], limit=1)
        if found:
            director['jakh.health.risk.wizard'].create({
                'item_id': found.id, 'reason': NOTE + ' Known and accepted until the next review.',
                'date_until': self.real_today + timedelta(days=90)}).action_confirm()

    def steps(self):
        """Groups of steps: inside a group each one uses what the earlier ones made."""
        payroll = (self.salaries, self.settings, self.pay_month, self.leaver, self.leave, self.payroll, self.housing, self.settlements,
                   self.next_payroll, self.spread, self.midday, self.nationals)
        return (payroll, *((step,) for step in (
            self.documents, self.reviews, self.letters, self.clauses, self.enquiries, self.tenders, self.quotations, self.expense_claims,
            self.site_controls, self.reports, self.health)))


def shown(env):
    env.flush_all()
    return {model: env[model].sudo().search_count([]) for model in SCREENS}


def short_of(counts):
    return {model: count for model, count in counts.items() if count < SCREENS[model]}


@contextmanager
def quiet(env):
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        yield


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = json.loads(params.get_str(KEY) or '{}')
    if prior and not prior.get('skipped'):
        return dict(prior, already_present=True)
    env['jakh.demo.calendar'].sudo()._keep_current()
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)

    def check():
        after = financial_baseline(env)
        changed = [(table, ident) for table, rows in before.items() for ident, row in rows.items() if after[table].get(ident) != row]
        if changed:
            fail('earlier accounting or project-control rows changed (%s).' % changed[:3])
        queued = env['mail.mail'].sudo().search([('id', 'not in', list(mail_before))])
        if queued:
            fail('mail was queued (%s).' % queued.mapped('subject')[:3])
    with quiet(env):
        examples = Examples(env, manifest)
        examples.records.update(prior.get('records', {}))
        skipped = run_steps(env, 'people', to_do(prior, examples.steps()), examples.records, check)
        check()
        after, counts = financial_baseline(env), shown(env)
        if short_of(counts):
            skipped['screens'] = 'too few examples: %s' % short_of(counts)
            print(SKIPPED % ('people.screens', skipped['screens']), flush=True)
        result = {'stage': 'people-and-contracts', 'records': examples.records, 'skipped': skipped, 'screens': counts,
                  'rows_added': {table: len(after[table]) - len(rows) for table, rows in before.items()},
                  'earlier_accounting_and_project_rows_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: every example is still there, each screen has enough of them, and a replay changes nothing."""
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('they have not been applied; verification never applies them.')
    applied = json.loads(params.get_str(KEY))
    for key, row in applied['records'].items():
        if len(env[row['model']].sudo().with_context(active_test=False).browse(row['ids']).exists()) != len(row['ids']):
            fail('the example "%s" is missing.' % key)
    counts = shown(env)
    if any(count < min(SCREENS[model], applied['screens'][model]) for model, count in counts.items()):
        fail('these screens have too few examples: %s' % short_of(counts))
    if applied.get('skipped'):
        return {'stage': 'people-and-contracts-verification', 'examples': len(applied['records']), 'skipped': applied['skipped'],
                'screens': counts, 'read_only_transaction': True}
    if run(env).get('already_present') is not True or shown(env) != counts:
        fail('a replay must change nothing.')
    return {'stage': 'people-and-contracts-verification', 'examples': len(applied['records']), 'screens': counts, 'read_only_transaction': True}
