"""Overhead allocation and plant hourly rates (30 October 2026)."""
from datetime import date, datetime

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestCostAllocation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.manager = new_test_user(cls.env, login='jakh.allocation.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        Account = cls.env['account.account']
        def account(code, name, kind):
            return Account.create({'code': code, 'name': name, 'account_type': kind, 'company_ids': [Command.set(cls.company.ids)]})
        cls.labour = account('OHA901', 'Allocation labour cost', 'expense_direct_cost')
        cls.clearing = account('OHA902', 'Allocation payroll clearing', 'liability_current')
        cls.overhead = account('OHA903', 'Project overhead', 'expense_direct_cost')
        cls.recovered = account('OHA904', 'Overhead recovered', 'expense')
        cls.journal = cls.env['account.journal'].create({'name': 'Allocations', 'code': 'OHAJ', 'type': 'general', 'company_id': cls.company.id})
        cls.projects = cls.env['project.project'].with_user(cls.manager).create([
            {'name': 'Allocation tower', 'company_id': cls.company.id}, {'name': 'Allocation villas', 'company_id': cls.company.id}])
        Wbs = cls.env['jakh.wbs'].with_user(cls.manager)
        cls.tower_main = Wbs.create({'name': 'Tower structure', 'code': 'OHA-T1', 'project_id': cls.projects[0].id, 'budget_amount': 5000})
        cls.tower_prelims = Wbs.create({'name': 'Tower preliminaries', 'code': 'OHA-T2', 'project_id': cls.projects[0].id, 'budget_amount': 500,
                                        'budget_line_ids': [Command.create({'cost_type': 'preliminaries', 'name': 'Site set-up', 'quantity': 1,
                                                                            'unit_rate': 500})]})
        cls.villas_main = Wbs.create({'name': 'Villas structure', 'code': 'OHA-V1', 'project_id': cls.projects[1].id, 'budget_amount': 5000})
        (cls.tower_main | cls.tower_prelims | cls.villas_main).action_release()
        for wbs, hours, cost in ((cls.tower_main, 30, 300), (cls.villas_main, 10, 100)):
            feed = cls.env['jakh.project.actual.feed'].with_user(cls.manager).create({
                'name': 'Allocation basis', 'source_system': 'verified', 'actual_type': 'labour', 'external_id': 'oha:%s' % wbs.id,
                'source_reference': 'Synthetic crew sheet', 'project_id': wbs.project_id.id, 'wbs_id': wbs.id, 'work_date': date(2026, 9, 15),
                'resource_reference': 'Crew', 'quantity': hours, 'unit_label': 'hours', 'amount': cost, 'journal_id': cls.journal.id,
                'expense_account_id': cls.labour.id, 'offset_account_id': cls.clearing.id})
            feed.action_submit(); feed.action_accept()

    def allocation(self, basis='direct_cost', **values):
        return self.env['jakh.cost.allocation'].with_user(self.manager).create({
            'description': 'Head office overhead September', 'date_from': date(2026, 9, 1), 'date_to': date(2026, 9, 30), 'basis': basis,
            'amount': 1000, 'journal_id': self.journal.id, 'expense_account_id': self.overhead.id, 'recovery_account_id': self.recovered.id, **values})

    def shares(self, allocation):
        return {line.project_id: (round(line.percent, 2), line.amount) for line in allocation.line_ids}

    def test_direct_cost_shares_post_one_journal_and_project_costs(self):
        allocation = self.allocation()
        self.assertTrue(allocation.name.startswith('OHA-'))
        allocation.action_compute()
        self.assertEqual(self.shares(allocation), {self.projects[0]: (75.0, 750), self.projects[1]: (25.0, 250)})
        tower = allocation.line_ids.filtered(lambda line: line.project_id == self.projects[0])
        self.assertEqual(tower.wbs_id, self.tower_prelims, 'Overheads go to the WBS line budgeted for preliminaries')
        allocation.action_post()
        self.assertEqual(allocation.state, 'posted')
        move = allocation.move_id
        self.assertEqual((move.state, sum(move.line_ids.mapped('debit')), sum(move.line_ids.mapped('credit'))), ('posted', 1000, 1000))
        facts = self.env['jakh.project.control.entry'].search([('source_model', '=', 'jakh.cost.allocation.line'), ('source_id', 'in', allocation.line_ids.ids)])
        self.assertEqual(sorted(facts.mapped('amount')), [250, 750])
        self.assertEqual(set(facts.mapped('cost_type')), {'overhead'})
        self.assertTrue(all(fact.account_move_line_id.move_id == move for fact in facts))
        with self.assertRaises(UserError):
            allocation.write({'amount': 2000})
        with self.assertRaises(UserError):
            allocation.unlink()
        allocation.action_reverse()
        self.assertEqual(allocation.state, 'reversed')
        facts = self.env['jakh.project.control.entry'].search([('source_model', '=', 'jakh.cost.allocation.line'), ('source_id', 'in', allocation.line_ids.ids)])
        self.assertEqual(sum(facts.mapped('amount')), 0)
        self.assertEqual(allocation.reversal_move_id.state, 'posted')

    def test_overheads_are_not_a_basis_for_the_next_allocation(self):
        first = self.allocation()
        first.action_compute(); first.action_post()
        second = self.allocation()
        second.action_compute()
        self.assertEqual(sorted(second.line_ids.mapped('basis_value')), [100, 300])
        hours = self.allocation(basis='labour_hours')
        hours.action_compute()
        self.assertEqual(self.shares(hours), {self.projects[0]: (75.0, 750), self.projects[1]: (25.0, 250)})
        self.assertEqual(sorted(hours.line_ids.mapped('basis_value')), [10, 30])

    def test_equal_and_fixed_shares(self):
        equal = self.allocation(basis='equal')
        equal.action_compute()
        self.assertEqual(self.shares(equal), {self.projects[0]: (50.0, 500), self.projects[1]: (50.0, 500)})
        fixed = self.allocation(basis='fixed', line_ids=[
            Command.create({'project_id': self.projects[0].id, 'wbs_id': self.tower_main.id, 'percent': 60}),
            Command.create({'project_id': self.projects[1].id, 'wbs_id': self.villas_main.id, 'percent': 30})])
        fixed.action_compute()
        self.assertEqual(fixed.line_ids.filtered(lambda line: line.project_id == self.projects[0]).wbs_id, self.tower_main, 'A chosen WBS line is kept')
        with self.assertRaises(UserError):
            fixed.action_post()  # 90%
        fixed.line_ids.filtered(lambda line: line.project_id == self.projects[1]).percent = 40
        self.assertEqual(self.shares(fixed), {self.projects[0]: (60.0, 600), self.projects[1]: (40.0, 400)})
        fixed.action_post()
        self.assertEqual(fixed.state, 'posted')

    def test_a_plant_hourly_rate_prices_the_booking(self):
        resource = self.env['jakh.site.resource'].create({'name': 'Excavator 20t', 'kind': 'plant', 'source_reference': 'EX-20', 'hourly_rate': 150,
                                                          'cost_journal_id': self.journal.id, 'expense_account_id': self.labour.id,
                                                          'clearing_account_id': self.clearing.id})
        booking = self.env['jakh.resource.assignment'].with_user(self.manager).create({
            'name': 'Excavation', 'resource_id': resource.id, 'project_id': self.projects[0].id, 'wbs_id': self.tower_main.id,
            'start_at': datetime(2026, 9, 1, 7), 'end_at': datetime(2026, 9, 1, 17), 'site_reference': 'Plot 12'})
        booking.action_approve()
        booking.write({'actual_hours': 8, 'completion_reference': 'Daily plant sheet 0901'})
        booking.action_prepare_actual()
        self.assertEqual(booking.actual_cost, 1200)
        self.assertEqual(booking.actual_feed_id.amount, 1200)

    def test_an_allocation_journal_changes_only_through_the_allocation(self):
        allocation = self.allocation()
        allocation.action_compute(); allocation.action_post()
        with self.assertRaises(UserError):
            allocation.move_id.button_draft()
        with self.assertRaises(UserError):
            allocation.move_id._reverse_moves()
        allocation.action_reverse()
        self.assertEqual(allocation.state, 'reversed')
