"""HR-22 (HR Phase 3, December 2026): camps, beds and worker buses, recharged to the projects.

A synthetic company with a camp of 10 beds at 3,000 a month and a bus of 15 seats at 4,500 a month, and a project of
two released work packages. A worker holding a bed all month and a seat half the month carries 300 and 150, spread
over their work packages by timesheet hours; a worker without project time stays in overhead, as do empty beds and
seats. It posts when Finance accepts it, and what is recharged stays as it was.
"""
from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .test_payroll_inputs import MONTH, YEAR, PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestHousingRecharge(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id,
                    company_ids=[Command.set(cls.company.ids)])
        cls.director = new_test_user(cls.env, login='qa.hr22.director', groups='base.group_user,jakh_core.group_manager',
                                     **user)
        cls.officer = new_test_user(cls.env, login='qa.hr22.officer', groups='base.group_user,hr.group_hr_user', **user)
        cls.project = cls.env['project.project'].create({
            'name': 'QA HR-22 tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
            'allow_timesheets': True})
        cls.wbs = cls.env['jakh.wbs'].create([
            {'name': 'QA HR-22 frame', 'code': 'QA-HR22-1', 'project_id': cls.project.id},
            {'name': 'QA HR-22 blockwork', 'code': 'QA-HR22-2', 'project_id': cls.project.id}])
        cls.wbs.with_user(cls.director).action_release()
        Account = cls.env['account.account']
        cls.housing_cost = Account.create({'name': 'QA HR-22 housing and transport', 'code': 'QH2201',
                                           'account_type': 'expense_direct_cost',
                                           'company_ids': [Command.set(cls.company.ids)]})
        cls.recovered = Account.create({'name': 'QA HR-22 housing and transport recovered', 'code': 'QH2202',
                                        'account_type': 'expense', 'company_ids': [Command.set(cls.company.ids)]})
        cls.cost_journal = cls.env['account.journal'].create({'name': 'QA HR-22 labour', 'code': 'QH22',
                                                              'type': 'general', 'company_id': cls.company.id})
        cls.company.sudo().jakh_labour_journal_id = cls.cost_journal
        cls.camp = cls.env['jakh.camp'].with_user(cls.officer).create({
            'name': 'QA HR-22 camp', 'company_id': cls.company.id,
            'bed_ids': [Command.create({'name': 'Room %d bed 1' % number}) for number in range(1, 11)]})
        cls.bus = cls.env['jakh.transport.route'].with_user(cls.officer).create({
            'name': 'QA HR-22 camp to tower', 'company_id': cls.company.id, 'seats': 15})
        cls.env['jakh.housing.rate'].with_user(cls.finance).create([
            {'camp_id': cls.camp.id, 'date_from': MONTH, 'monthly_cost': 3000},
            {'route_id': cls.bus.id, 'date_from': MONTH, 'monthly_cost': 4500}])
        cls.beds = cls.camp.bed_ids.sorted('name')

    def give(self, employee, place, start, end=None):
        values = {'employee_id': employee.id, 'date_from': start, 'date_to': end}
        values.update({'kind': 'bed', 'bed_id': place.id} if place._name == 'jakh.camp.bed' else
                      {'kind': 'seat', 'route_id': place.id})
        return self.env['jakh.housing.assignment'].with_user(self.officer).create(values)

    def time(self, employee, hours, wbs):
        return self.env['account.analytic.line'].create({
            'name': 'QA HR-22 site work', 'project_id': self.project.id, 'employee_id': employee.id,
            'unit_amount': hours, 'date': day(10), 'jakh_wbs_id': wbs.id})

    def recharge(self, user=None):
        return self.env['jakh.housing.recharge'].with_user(user or self.finance).create({
            'month': day(15), 'expense_account_id': self.housing_cost.id, 'recovery_account_id': self.recovered.id})

    def test_beds_and_seats_are_recharged_to_the_work_packages(self):
        mason, helper = self.employee('Mason'), self.employee('Helper')
        bed = self.give(mason, self.beds[0], date(YEAR, 10, 1))          # all month: 300
        self.give(mason, self.bus, day(16))                              # 15 of 30 days: 150
        self.give(helper, self.beds[1], day(1), day(10))                 # 10 days: 100, but no project time
        self.time(mason, 90, self.wbs[0])
        self.time(mason, 30, self.wbs[1])
        self.assertEqual((self.camp.bed_count, self.bus.seats), (10, 15))

        run = self.recharge()
        self.assertIn((
            '450.00 من السكن والنقل جاهزة للتحميل عن 1 موظف.'
            if self.env.lang == 'ar_001' else
            '450.00 of housing and transport is ready to recharge for 1 employees.'), run.summary)
        self.assertIn((
            'لا وقت لهم على المشاريع هذا الشهر، فيبقى سكنهم ونقلهم ضمن التكاليف العامة: QA HR-01 Helper.'
            if self.env.lang == 'ar_001' else
            'No project time this month, so their housing and transport stay in overhead: QA HR-01 Helper.'),
                      run.summary)
        # 7,500 of camp and bus cost less 550 held by workers.
        self.assertIn((
            '6,950.00 من تكلفة السكن والحافلات تخص أسرّة ومقاعد شاغرة وتبقى ضمن التكاليف العامة.'
            if self.env.lang == 'ar_001' else
            '6,950.00 of camp and bus cost is for empty beds and seats and stays in overhead.'), run.summary)
        with self.assertRaises(AccessError):                             # HR reviews; Finance recharges
            self.recharge(self.preparer).action_recharge()
        outsider = new_test_user(self.env, login='qa.hr22.outsider', groups='base.group_user',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError):
            self.recharge(outsider)
        run.action_recharge()

        lines = self.env['jakh.housing.recharge.line'].search([('employee_id', '=', mason.id)])
        self.assertEqual({(line.kind, line.wbs_id, line.hours, line.amount) for line in lines}, {
            ('bed', self.wbs[0], 90, 225), ('bed', self.wbs[1], 30, 75),
            ('seat', self.wbs[0], 90, 112.5), ('seat', self.wbs[1], 30, 37.5)})
        feeds = lines.feed_id.sudo()
        self.assertEqual(len(feeds), 2)
        self.assertEqual(sorted(feeds.mapped('amount')), [112.5, 337.5])
        self.assertEqual(set(feeds.mapped('state')), {'submitted'})
        self.assertEqual(set(feeds.mapped('source_system')), {'housing'})
        self.assertEqual(set(feeds.mapped('cost_type')), {'labour'})
        self.assertFalse(self.env['jakh.housing.recharge.line'].search([('employee_id', '=', helper.id)]))
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'housing.recharged'), ('resource_model', '=', 'res.company'),
            ('resource_id', '=', self.company.id)]))
        self.assertEqual(self.company.sudo().jakh_housing_recovery_account_id, self.recovered)
        with self.assertRaises(UserError):                               # run again: nothing more is missing
            self.recharge().action_recharge()

        # Accepted, it posts the cost on the projects against the recovered account.
        feeds.with_user(self.finance).action_accept()
        moves = feeds.account_move_id
        self.assertEqual(set(moves.mapped('state')), {'posted'})
        lines_of = lambda account: moves.line_ids.filtered(lambda line: line.account_id == account)
        self.assertAlmostEqual(sum(lines_of(self.housing_cost).mapped('debit')), 450, places=2)
        self.assertAlmostEqual(sum(lines_of(self.recovered).mapped('credit')), 450, places=2)

        # Project time booked later: running again adds only the helper's 100.
        self.time(helper, 10, self.wbs[0])
        self.recharge().action_recharge()
        late = self.env['jakh.housing.recharge.line'].search([('employee_id', '=', helper.id)])
        self.assertEqual([(late.kind, late.wbs_id, late.amount)], [('bed', self.wbs[0], 100)])

        # What is recharged stays as it was.
        with self.assertRaises(UserError):
            bed.with_user(self.officer).write({'bed_id': self.beds[2].id})
        with self.assertRaises(UserError):
            bed.with_user(self.officer).write({'date_to': day(20)})
        with self.assertRaises(UserError):
            bed.with_user(self.officer).unlink()
        bed.with_user(self.officer).write({'date_to': day(30)})          # ended after the recharged month: fine
        november = self.camp.rate_ids
        with self.assertRaises(UserError):
            november.with_user(self.finance).write({'monthly_cost': 3600})
        with self.assertRaises(UserError):
            self.env['jakh.housing.rate'].with_user(self.finance).create({
                'camp_id': self.camp.id, 'date_from': day(15), 'monthly_cost': 3600})
        with self.assertRaises(UserError):
            self.beds[0].with_user(self.officer).unlink()
        with self.assertRaises(UserError):
            self.bus.with_user(self.officer).write({'seats': 20})
        december = self.env['jakh.housing.rate'].with_user(self.finance).create({
            'camp_id': self.camp.id, 'date_from': date(YEAR, 12, 1), 'monthly_cost': 3600})
        self.assertEqual(self.camp.rate_ids._jakh_cost_on(date(YEAR, 12, 20)), 3600)
        self.assertEqual(self.camp.rate_ids._jakh_cost_on(day(20)), 3000)
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'housing.cost_set'), ('resource_model', '=', 'jakh.camp'),
            ('resource_id', '=', self.camp.id)]))
        with self.assertRaises(AccessError):                             # an HR officer does not set costs
            december.with_user(self.officer).write({'monthly_cost': 3700})

    def test_a_bed_or_seat_is_held_by_one_worker_at_a_time(self):
        mason, helper = self.employee('Mason'), self.employee('Helper')
        self.give(mason, self.beds[0], day(1), day(15))
        with self.assertRaises(ValidationError):                         # the same bed, overlapping
            self.give(helper, self.beds[0], day(10))
        self.give(helper, self.beds[0], day(16))                         # after mason leaves it: fine
        with self.assertRaises(ValidationError):                         # a second bed for the same days
            self.give(mason, self.beds[1], day(5), day(6))
        with self.assertRaises(ValidationError):                         # ends before it starts
            self.give(mason, self.beds[2], day(20), day(19))
        with self.assertRaises(ValidationError):                         # a bed needs a bed
            self.env['jakh.housing.assignment'].with_user(self.officer).create({
                'employee_id': mason.id, 'kind': 'bed', 'route_id': self.bus.id, 'date_from': day(20)})
        van = self.env['jakh.transport.route'].with_user(self.officer).create({
            'name': 'QA HR-22 van', 'company_id': self.company.id, 'seats': 1})
        self.give(mason, van, day(1), day(15))
        with self.assertRaises(ValidationError):                         # its one seat is taken on the 10th
            self.give(helper, van, day(10))
        self.give(helper, van, day(16))
        with self.assertRaises(ValidationError):
            van.seats = 0
        self.assertEqual(van.occupied_count + self.camp.occupied_count, 0)   # nothing held today: the dates are in a later year
