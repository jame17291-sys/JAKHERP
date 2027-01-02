"""HR-01 (HR Phase 1, December 2026): payroll runs through the common cases and names whatever stops it.

Unpaid leave by agreement and Hajj leave are unpaid days; a half day of half-pay sick leave withholds a quarter of a
day; a traffic fine the company paid is deducted with the employee's written consent; a road toll is not deducted;
an "other" deduction stops payroll and the stop names the employee, the record and the fix; the legal limits on
deductions hold. Synthetic company, employees and records only; nothing contacts a bank, MOHRE or a provider.
"""
from datetime import date, datetime
from decimal import Decimal
import json

from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError, RedirectWarning, UserError
from odoo.tests import Form, HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.addons.jakh_core.tests.screen import start_on_screen

from ..models.payroll_inputs import payroll_review

# Approvals are stamped with today's clock, and a deduction approved after the month is left for a later month, so
# the payroll month is a future November laid out like November 2026: the 1st a Sunday, 30 days. The new company's
# default schedule works Monday to Friday.
YEAR = 2043
MONTH, END = date(YEAR, 11, 1), date(YEAR, 11, 30)
WAGE, HOUSING = 6000, 1200
DAILY = Decimal(WAGE + HOUSING) / 30


def day(number):
    return date(YEAR, 11, number)


class PayrollCase(TransactionCase):
    """A synthetic company, its HR managers, Finance and time off manager, accounts and records (HR-01, HR-02)."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.ref('base.AED').sudo().active = True
        cls.company = cls.env['res.company'].with_context(chart_template_load=True).create({
            'name': 'QA HR-01 payroll company', 'country_id': cls.env.ref('base.ae').id,
            'currency_id': cls.env.ref('base.AED').id})
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': [cls.company.id]})
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        user = dict(context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        # Two HR managers (one prepares, the other approves) without time off officer rights: payroll must still
        # read every approved leave. Finance posts; a time off manager records and approves the leave.
        cls.preparer = new_test_user(cls.env, login='qa.hr01.preparer', groups='base.group_user,hr.group_hr_manager', **user)
        cls.approver = new_test_user(cls.env, login='qa.hr01.approver', groups='base.group_user,hr.group_hr_manager', **user)
        cls.finance = new_test_user(cls.env, login='qa.hr01.finance', groups='base.group_user,jakh_core.group_finance', **user)
        cls.time_off = new_test_user(cls.env, login='qa.hr01.timeoff',
                                     groups='base.group_user,hr_holidays.group_hr_holidays_manager', **user)
        Account = cls.env['account.account']
        cls.accounts = [Account.create({'name': 'QA HR-01 %s' % kind, 'code': 'QH01%d' % number, 'account_type': kind,
                                        'company_ids': [Command.set(cls.company.ids)]})
                        for number, kind in enumerate(('expense', 'liability_current', 'asset_current'))]
        cls.journal = cls.env['account.journal'].create({'name': 'QA HR-01 payroll', 'code': 'QH01', 'type': 'general',
                                                         'company_id': cls.company.id})
        brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'QA HR-01 Trucks'})
        cls.vehicle = cls.env['fleet.vehicle'].create({
            'model_id': cls.env['fleet.vehicle.model'].create({'name': 'QA HR-01 pickup', 'brand_id': brand.id}).id,
            'company_id': cls.company.id, 'license_plate': 'QA-HR01'})
        cls.types = {name: cls.env.ref('jakh_resources.uae_leave_' + name)
                     for name in ('unpaid', 'hajj_umrah', 'sick_half')}

    def employee(self, name, wps=True):
        """A worker on the standard wage; ``wps``: with synthetic salary file identifiers, so the worker can be paid
        through WPS (HR-02)."""
        employee = self.env['hr.employee'].create({'name': 'QA HR-01 ' + name, 'company_id': self.company.id,
                                                   'tz': 'Asia/Dubai'})
        employee.version_id.write({'contract_date_start': date(2026, 1, 1), 'date_version': date(2026, 1, 1),
                                   'wage': WAGE, 'jakh_housing_allowance': HOUSING})
        if wps:
            employee.write({'jakh_wps_person_id': '%014d' % (90000000000000 + employee.id),
                            'jakh_wps_routing': '000000009', 'jakh_wps_account': 'QA-SYNTHETIC-%d' % employee.id})
        return employee

    def leave(self, employee, kind, first, last=None, **values):
        kind = self.types[kind]
        if kind.requires_allocation:
            allocation = self.env['hr.leave.allocation'].with_user(self.time_off).create({
                'name': 'QA HR-01 allocation', 'employee_id': employee.id, 'work_entry_type_id': kind.id,
                'number_of_days': 30, 'date_from': date(YEAR, 1, 1)})
            if allocation.state != 'validate':
                allocation.action_approve()
        leave = self.env['hr.leave'].with_user(self.time_off).with_context(tz='Asia/Dubai').create({
            'name': 'QA HR-01 time off', 'employee_id': employee.id, 'work_entry_type_id': kind.id,
            'request_date_from': first, 'request_date_to': last or first, **values})
        for _step in range(3):
            if leave.state == 'validate':
                break
            leave.action_approve()
        self.assertEqual(leave.state, 'validate')
        return leave

    def recharge(self, employee, source, amount, **values):
        recharge = self.env['jakh.employee.recharge'].with_user(self.preparer).create({
            'company_id': self.company.id, 'employee_id': employee.id, 'source': source,
            'description': 'QA HR-01 %s' % source, 'date': day(2), 'informed_date': day(2), 'amount': amount, **values})
        self.approve(recharge)
        return recharge

    def fine(self, employee, kind, amount, paid=True):
        fine = self.env['jakh.fleet.fine'].create({
            'name': 'QA-HR01-%s-%s' % (kind, employee.id), 'kind': kind, 'vehicle_id': self.vehicle.id,
            'company_id': self.company.id, 'driver_employee_id': employee.id, 'date': datetime(YEAR, 11, 3, 9),
            'amount': amount, 'responsibility': 'driver'})
        if paid:
            fine.write({'state': 'paid', 'paid_date': day(10)})
        recharge = self.env['jakh.employee.recharge'].with_user(self.preparer).create({
            'company_id': self.company.id, 'employee_id': employee.id, 'source': 'fine', 'fine_id': fine.id,
            'description': 'QA HR-01 fine', 'date': day(3), 'informed_date': day(4), 'amount': amount})
        fine.recharge_id = recharge
        return recharge

    def consent(self, recharge):
        attachment = self.env['ir.attachment'].create({
            'name': 'QA consent.pdf', 'raw': b'%PDF-1.4 synthetic consent', 'res_model': recharge._name,
            'res_id': recharge.id})
        recharge.consent_attachment_ids = [Command.link(attachment.id)]

    def approve(self, recharge):
        recharge.action_submit()
        recharge.with_user(self.approver).action_approve()

    def payroll(self, month=MONTH):
        return self.env['jakh.payroll'].with_user(self.preparer).create({
            'company_id': self.company.id, 'month': month, 'journal_id': self.journal.id,
            'expense_account_id': self.accounts[0].id, 'payable_account_id': self.accounts[1].id,
            'deduction_account_id': self.accounts[2].id})

    def review(self):
        return payroll_review(self.env(user=self.preparer), self.company.id, MONTH, END)

    def slip(self, payroll, employee):
        slip = payroll.line_ids.filtered(lambda line: line.employee_id == employee)
        self.assertEqual(len(slip), 1)
        return slip

    def assertPaidDays(self, slip, days):
        self.assertAlmostEqual(slip.basic + slip.allowances, float(round(DAILY * Decimal(days), 2)), places=2)



@tagged('post_install', '-at_install', 'jakh')
class TestPayrollInputs(PayrollCase):
    def test_hr_opens_a_payroll_month_on_its_screen_but_never_sets_its_status(self):
        """The screen sent the Draft status along with a new month, and the program refused it (1 January 2027)."""
        Payroll = self.env['jakh.payroll'].with_user(self.preparer)
        with Form(Payroll, view='jakh_resources.payroll_form') as form:
            form.month = MONTH
            form.journal_id = self.journal
            form.expense_account_id, form.payable_account_id, form.deduction_account_id = self.accounts
        payroll = form.record
        self.assertEqual((payroll.state, payroll.company_id), ('draft', self.company))
        values = {'month': date(YEAR, 12, 1), 'journal_id': self.journal.id, **dict(zip(
            ('expense_account_id', 'payable_account_id', 'deduction_account_id'), (account.id for account in self.accounts)))}
        for refused in (lambda: payroll.write({'state': 'approved'}),
                        lambda: Payroll.create({**values, 'state': 'approved'}),
                        lambda: Payroll.with_context(default_state='approved').create(values),
                        lambda: Payroll.with_context(default_approved_by_id=self.preparer.id).create(values)):
            with self.assertRaises(AccessError):
                refused()
        self.assertEqual(payroll.state, 'draft')

    def test_common_cases_prepare_approve_and_post(self):
        """Unpaid leave, Hajj leave, a half day of half-pay sick leave, a consented paid traffic fine and a toll."""
        unpaid = self.employee('Unpaid')
        # Thursday 5 to Tuesday 10: 4 working days; by default the weekend between is unpaid too.
        self.assertEqual(self.leave(unpaid, 'unpaid', day(5), day(10)).number_of_days, 4)
        hajj = self.employee('Hajj')
        self.leave(hajj, 'hajj_umrah', day(16), day(20))
        sick = self.employee('Sick')
        self.types['sick_half'].request_unit = 'half_day'
        self.assertEqual(self.leave(sick, 'sick_half', day(11), request_duration='am', request_date_from_period='am',
                                    request_date_to_period='am').number_of_days, 0.5)
        driver = self.employee('Driver')
        fined = self.fine(driver, 'traffic', 500)
        self.consent(fined)
        self.approve(fined)
        tolled = self.fine(driver, 'salik', 40)
        self.consent(tolled)
        self.approve(tolled)
        steady = self.employee('Steady')

        payroll = self.payroll()
        check = self.env['jakh.payroll.check'].browse(payroll.action_precheck()['res_id'])
        self.assertEqual((check.stop_count, check.note_count, check.employee_count), (0, 1, 5))
        self.assertEqual(check.line_ids.mapped('kind'), ['note'])
        self.assertIn(tolled.name, check.line_ids.problem)

        payroll.action_prepare()
        self.assertEqual(payroll.state, 'review')
        self.assertPaidDays(self.slip(payroll, unpaid), 30 - 6)
        self.assertPaidDays(self.slip(payroll, hajj), 30 - 5)
        self.assertPaidDays(self.slip(payroll, sick), Decimal(30) - Decimal('0.25'))
        self.assertPaidDays(self.slip(payroll, steady), 30)
        snapshot = json.loads(self.slip(payroll, unpaid).wps_snapshot)
        self.assertEqual((snapshot['unpaid'], snapshot['half_pay']), (6, False))
        self.assertTrue(json.loads(self.slip(payroll, sick).wps_snapshot)['half_pay'])
        driver_slip = self.slip(payroll, driver)
        # The fine is deducted, the toll is not; the toll is noted on the payroll.
        self.assertEqual((driver_slip.deductions, driver_slip.net), (500, WAGE + HOUSING - 500))
        self.assertTrue(any(tolled.name in (message.body or '') for message in payroll.message_ids))
        payroll.with_user(self.approver).action_approve()
        payroll.with_user(self.finance).action_post()
        self.assertEqual((payroll.state, fined.state, tolled.state), ('posted', 'deducted', 'approved'))

    def test_a_director_approves_when_there_is_no_second_hr_manager(self):
        director = new_test_user(self.env, login='qa.hr01.director', groups='jakh_core.group_manager',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.employee('Steady')
        payroll = self.payroll()
        payroll.action_prepare()
        theirs = payroll.with_user(director)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            theirs.action_approve()
        self.company.jakh_payroll_director = True
        self.env.invalidate_all()
        with self.assertRaisesRegex(UserError, 'another HR Manager'), self.env.cr.savepoint():
            theirs.action_approve()
        (self.env.ref('hr.group_hr_manager').all_user_ids - self.preparer).write({'active': False})
        self.env.invalidate_all()
        form = self.env['jakh.payroll'].with_user(director).get_view(self.env.ref('jakh_resources.payroll_form').id, 'form')
        names = {node.get('name') for node in etree.fromstring(form['arch']).xpath('//field[not(ancestor::field)]')}
        theirs.read(sorted(names))
        self.assertEqual(theirs.line_ids.mapped('net'), payroll.line_ids.mapped('net'))
        result = theirs.action_approve()
        if payroll.state == 'review':
            wizard = self.env[result['res_model']].with_user(director).browse(result['res_id'])
            wizard.reason = 'Paid in cash before the salary file'
            wizard.action_approve()
        self.assertEqual((payroll.state, payroll.approved_by_id), ('approved', director))

    def test_rest_days_inside_unpaid_leave_follow_the_settings(self):
        unpaid = self.employee('Rest days')
        self.leave(unpaid, 'unpaid', day(5), day(10))
        line = next(line for line in self.review().pays if line.employee == unpaid)
        self.assertEqual(sorted(line.paid_fractions), [day(number) for number in range(5, 11)])
        settings = self.env['jakh.payroll.settings'].browse(self.payroll().action_payroll_settings()['res_id'])
        self.assertEqual(settings.rest_days_in_leave, 'reduced')
        settings.with_user(self.preparer).rest_days_in_leave = 'paid'
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'payroll.settings_changed'), ('resource_model', '=', settings._name),
            ('resource_id', '=', settings.id), ('details', 'like', '"paid"')]))
        line = next(line for line in self.review().pays if line.employee == unpaid)
        self.assertEqual(sorted(line.paid_fractions), [day(number) for number in (5, 6, 9, 10)])

    def test_other_deduction_stops_payroll_and_names_the_record(self):
        worker = self.employee('Other')
        other = self.recharge(worker, 'other', 300)
        payroll = self.payroll()
        with self.assertRaises(RedirectWarning) as stop:
            payroll.action_prepare()
        message, action, _button, context = stop.exception.args
        self.assertIn(worker.name, message)
        self.assertIn(other.name, message)
        self.assertIn((
            'ألغه، أو سجّله سلفةً'
            if self.env.lang == 'ar_001' else
            'Cancel it, or record it as an advance'), message)
        self.assertEqual(action, self.env.ref('jakh_resources.payroll_precheck_server_action').id)
        self.assertEqual(context['active_id'], payroll.id)
        self.assertEqual(payroll.state, 'draft')
        check = self.env['jakh.payroll.check'].browse(payroll.action_precheck()['res_id'])
        line = check.line_ids.filtered(lambda row: row.kind == 'stop')
        self.assertEqual((line.employee_id, line.res_model, line.res_id), (worker, other._name, other.id))
        opened = line.action_open_record()
        self.assertEqual((opened['res_model'], opened['res_id']), (other._name, other.id))
        # An active employee without a contract is named too.
        self.env['hr.employee'].create({'name': 'QA HR-01 No contract', 'company_id': self.company.id})
        other.with_user(self.approver).action_cancel()
        stops = self.review().stops
        self.assertEqual([issue.employee.name for issue in stops], ['QA HR-01 No contract'])

    def test_fine_waits_for_payment_and_consent(self):
        driver = self.employee('Waiting driver')
        unpaid_fine = self.fine(driver, 'parking', 200, paid=False)
        self.consent(unpaid_fine)
        self.approve(unpaid_fine)
        no_consent = self.fine(driver, 'traffic', 300)
        self.approve(no_consent)
        review = self.review()
        self.assertFalse(review.stops)
        self.assertEqual({issue.record for issue in review.notes}, {unpaid_fine, no_consent})
        self.assertEqual(next(line for line in review.pays if line.employee == driver).pay.deducted, 0)

    def test_deductions_stay_within_the_legal_limits(self):
        """All deductions together at most half the pay; damage at most five days' pay a month (Article 25)."""
        worker = self.employee('Capped')
        self.recharge(worker, 'advance', 5000, paid_date=day(1))
        fined = self.fine(worker, 'traffic', 2000)
        self.consent(fined)
        self.approve(fined)
        driver = self.employee('Careless driver')
        accident = self.env['jakh.fleet.accident'].create({
            'vehicle_id': self.vehicle.id, 'company_id': self.company.id, 'driver_employee_id': driver.id,
            'date': datetime(YEAR, 11, 5, 9), 'fault': 'driver', 'repair_cost': 3000})
        damage = self.env['jakh.employee.recharge'].with_user(self.preparer).create({
            'company_id': self.company.id, 'employee_id': driver.id, 'source': 'accident', 'accident_id': accident.id,
            'description': 'QA HR-01 damage', 'date': day(5), 'informed_date': day(6), 'amount': 3000})
        self.assertEqual(damage.legal_basis, 'damage')
        self.approve(damage)
        pays = {line.employee: line.pay for line in self.review().pays}
        self.assertEqual([item.applied for item in pays[worker].deductions], [Decimal('3600.00'), Decimal('0.00')])
        self.assertEqual(pays[driver].deducted, Decimal('1200.00'))


@tagged('post_install', '-at_install', 'jakh')
class TestPayrollScreen(PayrollCase, HttpCase):
    def test_hr_starts_a_month_in_the_browser(self):
        payroll = start_on_screen(self, self.preparer, 'jakh_resources.payroll_action', [
            ('journal_id', self.journal.name), ('expense_account_id', self.accounts[0].name),
            ('payable_account_id', self.accounts[1].name), ('deduction_account_id', self.accounts[2].name)], month=str(MONTH))
        self.assertEqual((payroll.state, payroll.month, payroll.company_id), ('draft', MONTH, self.company))
