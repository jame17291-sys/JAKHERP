"""Company plant on reimbursable contract items (1 November 2026, plan M2; critique 49). Fresh synthetic database only:
a reimbursable item bills owned plant at the client rate of the internal rate card its charge was priced with, without
markup; internal cost rates are never billed, so a charge whose card has no client rate is left out and named; other
cost takes the markup; a credit correction lowers the bill, and so does Finance's own credit of a charge's feed, in proportion;
client rates are financial data on the card, which each charge keeps."""
from datetime import date, datetime, time, timedelta

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@tagged('post_install', '-at_install', 'jakh')
class TestReimbursablePlant(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.reimburse.' + login, groups=groups, context=context, **companies)
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.qs = user('qs', 'jakh_core.group_commercial')
        cls.plant = user('plant', 'jakh_core.group_plant')
        calendar = cls.env['resource.calendar'].create({
            'name': 'QA reimbursable site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        cls.company.write({'resource_calendar_id': calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA reimbursable tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.director).create({'name': 'QA reimbursable plant', 'code': 'QA-RBP',
                                                                     'project_id': cls.project.id, 'budget_amount': 500000})
        cls.wbs.action_release()
        Account = cls.env['account.account']
        accounts = [Command.set(cls.company.ids)]
        cls.cost = Account.create({'name': 'QA reimbursable plant cost', 'code': 'QRB901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.recovery = Account.create({'name': 'QA reimbursable plant recovered', 'code': 'QRB902', 'account_type': 'expense', 'company_ids': accounts})
        cls.income = Account.create({'name': 'QA reimbursable revenue', 'code': 'QRB903', 'account_type': 'income', 'company_ids': accounts})
        cls.journal = cls.env['account.journal'].create({'name': 'QA reimbursable plant', 'code': 'QRBJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        cls.sales = cls.env['account.journal'].create({'name': 'QA reimbursable sales', 'code': 'QRBS', 'type': 'sale',
                                                       'company_id': cls.company.id, 'default_account_id': cls.income.id})
        plan = cls.env['account.analytic.plan'].create({'name': 'QA reimbursable departments'})
        cls.company.jakh_plant_analytic_account_id = cls.env['account.analytic.account'].create({
            'name': 'QA reimbursable plant department', 'plan_id': plan.id, 'company_id': cls.company.id})
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.crane, cls.generator = (cls.machine(name) for name in ('QA reimbursable crane', 'QA reimbursable generator'))
        cls.customer = cls.env['res.partner'].create({'name': 'QA reimbursable client'})

    @classmethod
    def machine(cls, name):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': cls.cranes.id, 'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({
            'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-RBP-' + name.upper().replace(' ', '-'),
            'cost_journal_id': cls.journal.id, 'expense_account_id': cls.cost.id, 'clearing_account_id': cls.recovery.id})
        return equipment

    def card(self, **values):
        rate = self.env['jakh.equipment.rate'].with_user(self.finance).create({'basis': 'month', 'date_from': date(2026, 8, 1), **values})
        rate.action_submit()
        rate.with_user(self.controller).action_approve()
        return rate

    def book(self, equipment, start, end):
        booking = self.env['jakh.resource.assignment'].with_user(self.pm).create({
            'name': 'QA hire ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': self.project.id,
            'wbs_id': self.wbs.id, 'start_at': start, 'end_at': end, 'site_reference': 'QA plot'})
        booking.action_approve()
        return booking

    def test_owned_plant_is_billed_at_its_client_rate(self):
        # The crane's category card agrees a client rate; the generator's own card does not.
        card = self.card(category_id=self.cranes.id, unit_rate=31000, client_rate=40000)
        self.card(resource_id=self.generator.jakh_resource_ids.id, unit_rate=10000)
        self.assertEqual(card.with_user(self.pm).client_rate, 40000)
        # Client rates are financial data: the plant team, which sees quantities only, does not see them.
        self.assertNotIn('client_rate', self.env['jakh.equipment.rate'].with_user(self.plant).fields_get())
        crane = self.book(self.crane, dubai(date(2026, 9, 16)), dubai(date(2026, 10, 31)))
        self.book(self.generator, dubai(date(2026, 9, 16)), dubai(date(2026, 10, 31)))
        self.env['jakh.resource.charge'].with_user(self.plant).action_jakh_prepare_charges()
        charges = self.env['jakh.resource.charge'].search([('project_id', '=', self.project.id)])
        self.assertEqual(sorted(charges.mapped('amount')), [5000, 15500])
        charges.feed_id.with_user(self.finance).action_accept()
        contract = self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA reimbursable contract', 'project_id': self.project.id, 'partner_id': self.customer.id,
            'journal_id': self.sales.id, 'income_account_id': self.income.id,
            'line_ids': [Command.create({'code': 'RP', 'name': 'Reimbursable plant and services', 'wbs_id': self.wbs.id,
                                         'uom_id': self.env.ref('uom.product_uom_unit').id, 'quantity': 1, 'unit_price': 100000,
                                         'measurement_method': 'reimbursable', 'reimbursable_markup_percent': 10})]})
        contract.action_activate()
        # Other cost on the item takes the markup.
        self.env['jakh.project.control.entry'].with_user(self.director)._record(
            name='QA reimbursable water', company=self.company, project=self.project, wbs=self.wbs, entry_type='actual_cost', amount=1000,
            source_model=self.wbs._name, source_id=self.wbs.id, source_key='qa-reimburse:water', entry_date=date(2026, 9, 25))
        certificate = self.env['jakh.payment.certificate'].with_user(self.qs).create({
            'name': 'QA reimbursable certificate', 'contract_id': contract.id, 'date': date(2026, 9, 30)})
        certificate.action_prepare_lines()
        row = certificate.line_ids
        # The crane's half month at the client's 40,000 a month (20,000, no markup), the water at cost plus 10% (1,100);
        # the generator's internal 5,000 is never billed.
        self.assertEqual(row.sudo().proposed_value, 21100)
        self.assertEqual(row.cumulative_quantity, 0.211)
        self.assertIn((
            'لا يوجد سعر للعميل لعدد 1 من رسوم المعدات، فلا تُطالَب بها'
            if self.env.lang == 'ar_001' else
            '1 plant charges have no client rate and are not billed'), row.proposal_basis)
        # A credit correction of the crane's charge lowers what the client is billed, by its own quantity.
        crane.sudo()._jakh_close_at(dubai(date(2026, 9, 24)), 'QA returned early')
        crane.with_user(self.pm).write({'completion_reference': 'QA crane returned early'})
        crane.with_user(self.pm).action_prepare_actual()
        credits = crane.charge_ids.filtered(lambda charge: charge.amount < 0)
        self.assertTrue(credits)
        credits.feed_id.with_user(self.finance).action_accept()
        certificate.with_user(self.qs).action_propose_quantities()
        expected = 1100 + round(sum(crane.charge_ids.filtered(lambda charge: charge.state == 'accepted').mapped('quantity')) * 40000, 2)
        self.assertAlmostEqual(row.sudo().proposed_value, expected, places=2)
        self.assertLess(row.sudo().proposed_value, 21100)
        # Finance's own credit of a fifth of the crane's September cost (a feed correction, with no charge of its own)
        # takes a fifth of that charge's client value off the bill: 4,000 of 20,000.
        september = crane.sudo().charge_ids.filtered(lambda charge: charge.period_start.month == 9 and not charge.correction_of_id)
        original = september.feed_id
        before = row.sudo().proposed_value
        correction = self.env['jakh.project.actual.feed'].with_user(self.finance).create({
            'name': 'QA credit ' + original.name, 'source_system': 'plant', 'actual_type': 'plant', 'cost_type': original.cost_type,
            'external_id': 'QA-RBP-CREDIT', 'source_reference': 'QA-RBP-CREDIT', 'project_id': original.project_id.id,
            'wbs_id': original.wbs_id.id, 'work_date': original.work_date, 'resource_reference': original.resource_reference, 'quantity': 1,
            'amount': round(september.amount / 5, 2), 'journal_id': original.journal_id.id, 'expense_account_id': original.expense_account_id.id,
            'offset_account_id': original.offset_account_id.id, 'effect': 'credit', 'correction_of_id': original.id,
            'correction_reason': 'QA crane off site for some days'})
        correction.with_user(self.finance).action_submit()
        correction.with_user(self.finance).action_accept()
        certificate.with_user(self.qs).action_propose_quantities()
        self.assertAlmostEqual(row.sudo().proposed_value, before - 4000, places=2)
        self.assertIn((
            'لا يوجد سعر للعميل لعدد 1 من رسوم المعدات'
            if self.env.lang == 'ar_001' else
            '1 plant charges have no client rate'), row.proposal_basis)
        # Each charge keeps the card it was priced with.
        self.assertEqual(crane.sudo().charge_ids.mapped('rate_id'), card)
