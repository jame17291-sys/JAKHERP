"""Workshop pay is already in the cost of the units. The month's payroll must not charge it to a project again."""
from datetime import datetime, timedelta
from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.addons.jakh_resources.tests import test_labour_trueup as erp
from odoo.addons.jakh_resources.tests.test_payroll_inputs import HOUSING, MONTH, WAGE, PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestWorkshopPayroll(PayrollCase):
    attend, charge, time = erp.TestLabourTrueUp.attend, erp.TestLabourTrueUp.charge, erp.TestLabourTrueUp.time

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.director = new_test_user(cls.env, login='qa.fab.director', groups='base.group_user,jakh_core.group_manager', **user)
        cls.project = cls.env['project.project'].create(dict(
            name='Tower', company_id=cls.company.id, privacy_visibility='employees', allow_timesheets=True))
        cls.wbs = cls.env['jakh.wbs'].create(dict(name='Frame', code='FAB-1', project_id=cls.project.id))
        cls.wbs.with_user(cls.director).action_release()
        cls.labour, cls.clearing = cls.env['account.account'].create([dict(
            name=name, code=code, account_type=kind, company_ids=[Command.set(cls.company.ids)])
            for name, code, kind in (('Labour', 'RP921', 'expense_direct_cost'), ('Payroll clearing', 'RP922', 'liability_current'))])
        cls.labour_journal = cls.env['account.journal'].create(dict(
            name='Labour', code='RPL', type='general', company_id=cls.company.id))
        cls.company.sudo().write(dict(
            jakh_labour_journal_id=cls.labour_journal.id, jakh_labour_expense_account_id=cls.labour.id,
            jakh_labour_clearing_account_id=cls.clearing.id))

    def workshop(self, user, hours, on, start=8):
        """Time on a work order, as the workshop terminal records it."""
        product = self.env['product.product'].create(dict(name='Panel', type='consu', is_storable=True))
        centre = self.env['mrp.workcenter'].create(dict(name='Casting', costs_hour=100, company_id=self.company.id))
        order = self.env['mrp.production'].create(dict(
            product_id=product.id, product_qty=1, company_id=self.company.id,
            workorder_ids=[Command.create(dict(name='Cast', workcenter_id=centre.id))]))
        order.action_confirm()
        begin = datetime.combine(on, datetime.min.time()) + timedelta(hours=start - 4)
        return self.env['mrp.workcenter.productivity'].create(dict(
            workcenter_id=centre.id, workorder_id=order.workorder_ids.id, user_id=user.id, company_id=self.company.id,
            loss_id=self.env['mrp.workcenter.productivity.loss'].search([('loss_type', '=', 'productive')], limit=1).id,
            date_start=begin, date_end=begin + timedelta(hours=hours)))

    def paid(self, *employees):
        payroll = self.payroll()
        payroll.action_prepare()
        payroll.with_user(self.approver).action_approve()
        payroll.with_user(self.finance).action_post()
        self.charge()
        self.env.flush_all()
        return self.env['jakh.labour.trueup'].with_user(self.finance).create({'month': MONTH})

    def test_workshop_hours_keep_their_share_of_payroll(self):
        user = new_test_user(self.env, login='qa.fab.worker', groups='base.group_user', company_id=self.company.id,
                             company_ids=[Command.set(self.company.ids)])
        both, site = self.employee('Workshop and site'), self.employee('Site only')
        both.user_id = user
        (both | site).write(dict(hourly_cost=30))
        self.time(both, 60, self.wbs)
        self.time(site, 60, self.wbs)
        for number in range(5):
            self.workshop(user, 4, day(3 + number))
        # Another month, by the company's own calendar: 1 a.m. in Dubai is still the day before in UTC.
        self.workshop(user, 4, day(1), start=1)
        self.workshop(user, 4, day(1) - timedelta(days=1), start=10)
        run = self.paid(both, site)
        _payroll, results, _hours, held, _found = run.sudo()._plan()
        self.assertFalse(held)
        cost = WAGE + HOUSING
        self.assertEqual(float(results[site].target), float(results[site].payroll_cost))
        # 60 hours on site and 24 in the workshop.
        self.assertAlmostEqual(float(results[both].target), float(results[both].payroll_cost) * 60 / 84, 2)
        self.assertGreaterEqual(float(results[both].payroll_cost), cost)
        run.action_spread()
        lines = self.env['jakh.labour.trueup.line'].search([('employee_id', '=', both.id)])
        self.assertAlmostEqual(sum(lines.mapped('amount')) + 1800, float(results[both].target), 2)

    def test_the_same_hours_cannot_be_on_site_and_in_the_workshop(self):
        user = new_test_user(self.env, login='qa.fab.worker', groups='base.group_user', company_id=self.company.id,
                             company_ids=[Command.set(self.company.ids)])
        worker = self.employee('Two places')
        worker.write(dict(user_id=user.id, hourly_cost=30))
        found = lambda: (self.env.flush_all(), self.env['jakh.data.quality.issue'].sudo().search([
            ('kind', '=', 'workshop_time_twice'), ('company_id', '=', self.company.id)]))[1]
        self.attend(worker, day(10), 7, 17)
        self.time(worker, 6, self.wbs)
        shift = self.workshop(user, 4, day(10))
        self.assertFalse(found(), 'Ten hours present, six on site and four in the workshop')
        shift.date_end += timedelta(hours=3)
        issue = found()
        self.assertEqual((issue.project_id, issue.wbs_id, issue.date), (self.project, self.wbs, day(10)))
        self.assertAlmostEqual(issue.amount, 90, 2)  # Three hours at 30 are charged twice.
