"""Labour cost from timesheets (30 October 2026): charged per WBS line, locked once charged,
posted to the project cost when finance accepts."""
from datetime import date, timedelta
from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestLabourCosting(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True}
        cls.manager = new_test_user(cls.env, login='qa.labour.manager', groups='jakh_core.group_manager', context=context,
                                    company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        Account = cls.env['account.account']
        cls.cost = Account.create({'name': 'QA labour cost', 'code': 'QAL901', 'account_type': 'expense_direct_cost',
                                   'company_ids': [Command.set(cls.company.ids)]})
        cls.clearing = Account.create({'name': 'QA payroll clearing', 'code': 'QAL902', 'account_type': 'liability_current',
                                       'company_ids': [Command.set(cls.company.ids)]})
        cls.journal = cls.env['account.journal'].create({'name': 'QA labour', 'code': 'QALB', 'type': 'general', 'company_id': cls.company.id})
        cls.project = cls.env['project.project'].create({'name': 'QA Labour Tower', 'company_id': cls.company.id,
                                                         'privacy_visibility': 'employees', 'allow_timesheets': True})
        cls.wbs = cls.env['jakh.wbs'].create([
            {'name': 'QA Tower frame', 'code': 'QA-LAB-1', 'project_id': cls.project.id},
            {'name': 'QA Tower blockwork', 'code': 'QA-LAB-2', 'project_id': cls.project.id},
        ])
        cls.wbs.with_user(cls.manager).action_release()
        cls.mason = cls.env['hr.employee'].create({'name': 'QA Mason', 'company_id': cls.company.id, 'hourly_cost': 40})
        cls.helper = cls.env['hr.employee'].create({'name': 'QA Helper', 'company_id': cls.company.id, 'hourly_cost': 0})

    def time(self, hours, wbs=None, employee=None, day=date(2026, 9, 10)):
        return self.env['account.analytic.line'].create({
            'name': 'QA site work', 'project_id': self.project.id, 'employee_id': (employee or self.mason).id, 'unit_amount': hours,
            'date': day, 'jakh_wbs_id': wbs.id if wbs else False})

    def charge(self):
        wizard = self.env['jakh.labour.charge'].with_user(self.manager).create({
            'project_ids': [Command.set(self.project.ids)], 'date_to': date(2026, 9, 30), 'journal_id': self.journal.id,
            'expense_account_id': self.cost.id, 'clearing_account_id': self.clearing.id})
        return wizard, wizard.action_charge()

    def test_timesheet_analysis_search_and_wbs_totals(self):
        report = self.env['timesheets.analysis.report']
        for lang in ('en_US', 'ar_001'):
            action = self.env.ref('hr_timesheet.timesheet_action_report_by_project')
            arch = report.with_context(lang=lang).get_view(
                view_id=action.search_view_id.id, view_type='search')['arch']
            fields_in_search = set(etree.fromstring(arch).xpath('//field/@name'))
            self.assertFalse(fields_in_search - set(report._fields),
                             'Every advertised search field must exist on the reporting model')
            self.assertIn('jakh_wbs_id', fields_in_search)
        frame = self.time(5, self.wbs[0]) | self.time(3, self.wbs[0])
        block = self.time(2, self.wbs[1])
        # SQL analysis reads stored analytic values, including computed cost.
        (frame | block).flush_recordset(['jakh_wbs_id', 'unit_amount', 'amount'])
        rows = report._read_group([('id', 'in', (frame | block).ids)],
                                  ['jakh_wbs_id'], ['unit_amount:sum', 'amount:sum'])
        totals = {wbs.id: (hours, cost) for wbs, hours, cost in rows}
        self.assertEqual(totals[self.wbs[0].id], (8, sum(frame.mapped('amount'))))
        self.assertEqual(totals[self.wbs[1].id], (2, block.amount))

    def test_the_charge_defaults_to_the_end_of_last_month(self):
        today = fields.Date.context_today(self.env.user)
        wizard = self.env['jakh.labour.charge'].with_user(self.manager).create({})
        self.assertEqual(wizard.date_to, today.replace(day=1) - timedelta(days=1))
        self.assertIn(('ساعة على' if self.env.lang == 'ar_001' else 'hours on'), wizard.summary)

    def test_time_is_charged_per_wbs_line_and_locked(self):
        frame = self.time(5, self.wbs[0]) | self.time(3, self.wbs[0])
        block = self.time(2, self.wbs[1])
        self.time(4)  # no WBS: stays uncharged
        self.time(6, self.wbs[1], employee=self.helper)  # no hourly cost
        self.time(1, self.wbs[0], day=date(2026, 10, 2))  # after the period
        wizard = self.env['jakh.labour.charge'].with_user(self.manager).create({'project_ids': [Command.set(self.project.ids)],
                                                                                'date_to': date(2026, 9, 30)})
        self.assertIn((
            '10.0 ساعة على 2 بنود من هيكل تجزئة العمل'
            if self.env.lang == 'ar_001' else
            '10.0 hours on 2 WBS lines'), wizard.summary)
        self.assertIn((
            '4.0 ساعة بلا بند هيكل تجزئة عمل'
            if self.env.lang == 'ar_001' else
            '4.0 hours have no WBS line'), wizard.summary)
        self.assertIn('QA Helper', wizard.summary)
        with self.assertRaises(UserError):
            wizard.action_charge()  # no accounts yet
        _wizard, action = self.charge()
        feeds = self.env['jakh.project.actual.feed'].browse(action['domain'][0][2])
        self.assertEqual(len(feeds), 2)
        by_wbs = {feed.wbs_id: feed for feed in feeds}
        self.assertEqual((by_wbs[self.wbs[0]].quantity, by_wbs[self.wbs[0]].amount), (8, 320))
        self.assertEqual((by_wbs[self.wbs[1]].quantity, by_wbs[self.wbs[1]].amount), (2, 80))
        self.assertEqual(set(feeds.mapped('state')), {'submitted'})
        self.assertEqual(set(feeds.mapped('source_system')), {'timesheet'})
        self.assertEqual(by_wbs[self.wbs[0]].timesheet_ids, frame)
        self.assertEqual(self.company.jakh_labour_journal_id, self.journal)
        with self.assertRaises(UserError):
            frame[0].write({'unit_amount': 9})
        with self.assertRaises(UserError):
            block.unlink()
        with self.assertRaises(AccessError):
            frame[0].with_user(self.manager).write({'jakh_actual_feed_id': False})
        frame[0].write({'name': 'QA site work, level 3'})  # the description is not locked
        with self.assertRaises(UserError):
            self.charge()  # nothing left to charge

    def test_a_wbs_line_with_net_negative_time_is_held_back_not_the_whole_run(self):
        self.time(5, self.wbs[0])
        self.time(2, self.wbs[1])
        self.time(-3, self.wbs[1])  # a correction larger than the time
        _wizard, action = self.charge()
        self.assertIn(self.wbs[1].display_name, action['params']['message'])
        feeds = self.env['jakh.project.actual.feed'].browse(action['params']['next']['domain'][0][2])
        self.assertEqual((feeds.wbs_id, feeds.amount), (self.wbs[0], 200))

    def test_accepted_labour_reaches_the_ledger_and_rejected_time_is_charged_again(self):
        self.time(5, self.wbs[0])
        block = self.time(2, self.wbs[1])
        _wizard, action = self.charge()
        feeds = self.env['jakh.project.actual.feed'].browse(action['domain'][0][2])
        frame_feed = feeds.filtered(lambda feed: feed.wbs_id == self.wbs[0])
        frame_feed.with_user(self.manager).action_accept()
        fact = self.env['jakh.project.control.entry'].search([('source_model', '=', 'jakh.project.actual.feed'), ('source_id', '=', frame_feed.id)])
        self.assertEqual((fact.amount, fact.quantity, fact.cost_type), (200, 5, 'labour'))
        self.assertEqual(frame_feed.account_move_id.state, 'posted')
        block_feed = feeds - frame_feed
        block_feed.with_user(self.manager).action_reject()
        block.write({'unit_amount': 3})  # released by the rejection
        _wizard, action = self.charge()
        again = self.env['jakh.project.actual.feed'].browse(action['domain'][0][2])
        self.assertEqual((again.wbs_id, again.quantity, again.amount), (self.wbs[1], 3, 120))
        self.assertNotEqual(again.external_id, block_feed.external_id)
        self.assertEqual(block.sudo().jakh_actual_feed_id, again)
