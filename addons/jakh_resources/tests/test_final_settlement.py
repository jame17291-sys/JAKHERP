"""HR-04 and HR-05 (HR Phase 1, December 2026): the final settlement and the monthly provisions.

A leaver's settlement pays the gratuity on the last basic wage for the days counted (unpaid days left out), unused
annual leave on basic and notice not worked on the full wage, less approved recoveries within half of what it pays;
never salary days (D9). One HR manager prepares, a second approves, Finance posts and records the payment. The monthly
provision is re-measured each month on the current basic (true-up, D3) and released by the settlement; so is the leave
salary provision of unused annual leave (HR-05). Synthetic company, employees and records only.
"""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_payroll_inputs import END, HOUSING, MONTH, WAGE, YEAR, PayrollCase, day

START = date(YEAR - 3, 12, 1)  # three years of 365 days to 30 November
DAILY_BASIC = Decimal(WAGE) / 30


def money(value):
    return float(Decimal(value).quantize(Decimal('0.01'), ROUND_HALF_UP))


@tagged('post_install', '-at_install', 'jakh')
class TestFinalSettlement(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Account = cls.env['account.account']
        companies = [Command.set(cls.company.ids)]
        cls.provision_account = Account.create({'name': 'QA HR-04 gratuity provision', 'code': 'QH041',
                                                'account_type': 'liability_non_current', 'company_ids': companies})
        cls.settlement_payable = Account.create({'name': 'QA HR-04 settlements payable', 'code': 'QH042',
                                                 'account_type': 'liability_current', 'company_ids': companies})
        cls.settings = cls.env['jakh.payroll.settings'].with_user(cls.preparer).create({
            'company_id': cls.company.id, 'provision_journal_id': cls.journal.id,
            'gratuity_expense_account_id': cls.accounts[0].id, 'gratuity_provision_account_id': cls.provision_account.id,
            'settlement_expense_account_id': cls.accounts[0].id,
            'settlement_payable_account_id': cls.settlement_payable.id,
            'settlement_deduction_account_id': cls.accounts[2].id})

    def worker(self, name, start=START, end=None, basis='gratuity'):
        employee = self.employee(name)
        employee.version_id.write({'contract_date_start': start, 'date_version': start, 'contract_date_end': end,
                                   'jakh_end_of_service': basis})
        return employee

    def annual_leave(self, employee, days):
        allocation = self.env['hr.leave.allocation'].with_user(self.time_off).create({
            'name': 'QA HR-04 annual leave', 'employee_id': employee.id,
            'work_entry_type_id': self.env.ref('jakh_resources.uae_leave_annual').id,
            'number_of_days': days, 'date_from': date(YEAR, 1, 1)})
        if allocation.state != 'validate':
            allocation.action_approve()

    def settlement(self, employee, end=END, notice=0):
        return self.env['jakh.final.settlement'].with_user(self.preparer).create({
            'company_id': self.company.id, 'employee_id': employee.id, 'end_date': end, 'notice_days_unworked': notice})

    def provision(self, month, kind='gratuity'):
        return self.env['jakh.payroll.provision'].with_user(self.preparer).create({
            'company_id': self.company.id, 'month': month, 'kind': kind})

    def posted_balance(self, account):
        return sum(self.env['account.move.line'].search([
            ('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance'))

    def line(self, provision, employee):
        return provision.line_ids.filtered(lambda line: line.employee_id == employee)

    def operations(self, record):
        return self.env['jakh.audit.event'].sudo().search([
            ('resource_model', '=', record._name), ('resource_id', '=', record.id)], order='id').mapped('operation')

    def test_settlement_pays_gratuity_leave_and_notice_less_recoveries(self):
        leaver = self.worker('Leaver', end=END)
        self.leave(leaver, 'unpaid', day(5), day(10))      # 6 calendar days, left out of the service
        self.annual_leave(leaver, 10)
        advance = self.recharge(leaver, 'advance', 1000, paid_date=day(1))
        settlement = self.settlement(leaver, notice=15)
        settlement.action_prepare()
        counted = 3 * 365 - 6
        gratuity = money(DAILY_BASIC * counted * 21 / 365)
        self.assertEqual((settlement.service_days, settlement.unpaid_days, settlement.eligible_days),
                         (3 * 365, 6, counted))
        self.assertEqual(settlement.start_date, START)
        self.assertAlmostEqual(settlement.gratuity, gratuity, places=2)
        self.assertEqual(settlement.leave_days, 10)
        self.assertAlmostEqual(settlement.leave_pay, 10 * WAGE / 30, places=2)
        self.assertAlmostEqual(settlement.notice_pay, 15 * (WAGE + HOUSING) / 30, places=2)
        self.assertAlmostEqual(settlement.deductions, 1000, places=2)
        self.assertAlmostEqual(settlement.total, gratuity + 2000 + 3600 - 1000, places=2)
        self.assertEqual(settlement.due_date, date(YEAR, 12, 14))

        # Separation of duties: a second HR manager approves; Finance, not HR, posts.
        with self.assertRaises(UserError):
            settlement.with_user(self.preparer).action_approve()
        settlement.with_user(self.approver).action_approve()
        with self.assertRaises(AccessError):
            settlement.with_user(self.approver).action_post()
        with self.assertRaises(AccessError):
            settlement.with_user(self.preparer).write({'notice_days_unworked': 30})
        settlement.with_user(self.finance).action_post()
        self.assertEqual(settlement.state, 'posted')
        move = settlement.with_user(self.finance).move_id       # Finance reads the entry; HR does not see its lines
        self.assertEqual(move.state, 'posted')
        self.assertAlmostEqual(sum(move.line_ids.mapped('debit')), sum(move.line_ids.mapped('credit')), places=2)
        payable = move.line_ids.filtered(lambda line: line.account_id == self.settlement_payable)
        self.assertAlmostEqual(payable.credit, settlement.total, places=2)
        self.assertEqual((advance.amount_deducted, advance.state), (1000, 'deducted'))
        with self.assertRaises(UserError):
            move.button_draft()

        action = settlement.with_user(self.finance).action_record_payment()
        wizard = self.env['jakh.final.settlement.payment'].with_user(self.finance).create({
            'settlement_id': settlement.id, 'reference': 'QA-HR04-PAY'})
        self.assertEqual(action['res_model'], wizard._name)
        wizard.action_confirm()
        self.assertEqual((settlement.state, settlement.due_state, settlement.payment_reference),
                         ('paid', 'paid', 'QA-HR04-PAY'))
        self.assertEqual(self.operations(settlement), ['settlement.prepared', 'settlement.approved',
                                                        'settlement.posted', 'settlement.paid'])
        html = self.env['ir.actions.report'].with_user(self.preparer)._render_qweb_html(
            'jakh_resources.final_settlement_report', settlement.ids)[0].decode()
        labels = ('التسوية النهائية', 'إجمالي المستحق') if self.env.lang == 'ar_001' else ('Final settlement', 'Total payable')
        for text in (*labels, leaver.name):
            self.assertIn(text, html)
        self.assertIn('jakh_resources.final_settlement_document', self.env['ir.actions.report']._jakh_governed_reports())

    def test_no_gratuity_on_pension_and_recoveries_within_half(self):
        national = self.worker('National', basis='pension', end=END)
        self.annual_leave(national, 10)
        advance = self.recharge(national, 'advance', 5000, paid_date=day(1))
        settlement = self.settlement(national)
        settlement.action_prepare()
        self.assertEqual(settlement.gratuity, 0)
        self.assertAlmostEqual(settlement.leave_pay, 2000, places=2)
        self.assertAlmostEqual(settlement.deductions, 1000, places=2)
        self.assertAlmostEqual(settlement.total, 1000, places=2)
        settlement.with_user(self.approver).action_approve()
        settlement.with_user(self.finance).action_post()
        self.assertEqual((advance.amount_deducted, advance.state), (1000, 'approved'))

    def test_the_contract_must_end_on_the_settlement_date(self):
        # The monthly payroll pays the salary to the contract end; the settlement never pays salary days (D9).
        worker = self.worker('Open contract')
        with self.assertRaises(UserError):
            self.settlement(worker).action_prepare()
        renewed = self.worker('Renewed', start=date(YEAR - 1, 12, 1), end=END)
        # The earlier contract ended the day before the renewal: one continuous service.
        renewed.create_version({'date_version': START, 'contract_date_start': START,
                                'contract_date_end': date(YEAR - 1, 11, 30)})
        settlement = self.settlement(renewed)
        settlement.action_prepare()
        self.assertEqual(settlement.start_date, START)

    def test_provision_trues_up_on_a_rise_and_the_settlement_releases_it(self):
        stayer = self.worker('Stayer', end=date(YEAR, 12, 31))
        saver = self.worker('Saver', start=date(2026, 1, 1), basis='savings')
        self.worker('Pensioner', basis='pension')
        november = self.provision(MONTH)
        november.action_prepare()
        self.assertEqual(november.state, 'review')
        self.assertAlmostEqual(self.line(november, stayer).owed, 12600, places=2)   # 3 x 21 days x 200
        self.assertAlmostEqual(self.line(november, stayer).movement, 12600, places=2)
        saving = self.line(november, saver)
        self.assertEqual((saving.owed, saving.savings_rate), (0, 8.33))            # more than five years
        self.assertAlmostEqual(saving.savings_contribution, WAGE * 0.0833, places=2)
        self.assertEqual(saving.savings_due, date(YEAR, 12, 15))
        self.assertEqual(len(november.line_ids), 2)                                 # nothing for the pensioner
        with self.assertRaises(AccessError):
            november.with_user(self.preparer).action_post()
        november.with_user(self.finance).action_post()
        self.assertAlmostEqual(sum(november.with_user(self.finance).move_id.line_ids.mapped('debit')), 12600, places=2)

        stayer.version_id.wage = 7000                    # a rise re-measures every past year
        december = self.provision(date(YEAR, 12, 1))
        december.action_prepare()
        owed = money(Decimal(7000) / 30 * (3 * 365 + 31) * 21 / 365)
        line = self.line(december, stayer)
        self.assertAlmostEqual(line.owed, owed, places=2)
        self.assertAlmostEqual(line.booked_before, 12600, places=2)
        self.assertAlmostEqual(line.movement, owed - 12600, places=2)
        december.with_user(self.finance).action_post()

        settlement = self.settlement(stayer, end=date(YEAR, 12, 31))
        settlement.action_prepare()
        self.assertAlmostEqual(settlement.gratuity, owed, places=2)
        settlement.with_user(self.approver).action_approve()
        settlement.with_user(self.finance).action_post()
        january = self.provision(date(YEAR + 1, 1, 1))
        january.action_prepare()
        self.assertFalse(self.line(january, stayer))
        self.assertAlmostEqual(self.posted_balance(self.provision_account), 0, places=2)
        self.assertEqual(self.operations(november), ['provision.prepared', 'provision.posted'])

    def test_provision_can_wait_for_the_first_year(self):
        newcomer = self.worker('Newcomer', start=date(YEAR, 6, 1))
        first_day = self.provision(MONTH)
        first_day.action_prepare()
        self.assertAlmostEqual(self.line(first_day, newcomer).owed, money(DAILY_BASIC * 183 * 21 / 365), places=2)
        self.settings.with_user(self.preparer).write({'gratuity_provision_start': 'after_year'})
        waiting = self.provision(date(YEAR, 10, 1))
        waiting.action_prepare()
        self.assertFalse(self.line(waiting, newcomer))

    def test_leave_salary_provision_follows_the_balance_and_the_settlement_releases_it(self):
        """HR-05: unused annual leave on the current basic, trued up each month, paid out of the provision."""
        leave_provision = self.env['account.account'].create({
            'name': 'QA HR-05 leave salary provision', 'code': 'QH051', 'account_type': 'liability_current',
            'company_ids': [Command.set(self.company.ids)]})
        self.settings.with_user(self.preparer).write({'leave_expense_account_id': self.accounts[0].id,
                                                      'leave_provision_account_id': leave_provision.id})
        stayer = self.worker('Leave stayer', end=date(YEAR, 12, 31))
        self.annual_leave(stayer, 10)
        november = self.provision(MONTH, 'leave')
        november.action_prepare()
        line = self.line(november, stayer)
        self.assertEqual(line.leave_days, 10)
        self.assertAlmostEqual(line.owed, 10 * WAGE / 30, places=2)
        november.with_user(self.finance).action_post()
        self.assertAlmostEqual(self.posted_balance(leave_provision), -2000, places=2)

        stayer.version_id.wage = 7500                    # the unused days are worth more after a rise
        december = self.provision(date(YEAR, 12, 1), 'leave')
        december.action_prepare()
        self.assertAlmostEqual(self.line(december, stayer).movement, 500, places=2)
        december.with_user(self.finance).action_post()

        settlement = self.settlement(stayer, end=date(YEAR, 12, 31))
        settlement.action_prepare()
        self.assertAlmostEqual(settlement.leave_pay, 2500, places=2)
        settlement.with_user(self.approver).action_approve()
        settlement.with_user(self.finance).action_post()
        self.assertAlmostEqual(self.posted_balance(leave_provision), 0, places=2)
        january = self.provision(date(YEAR + 1, 1, 1), 'leave')
        january.action_prepare()
        self.assertFalse(self.line(january, stayer))
