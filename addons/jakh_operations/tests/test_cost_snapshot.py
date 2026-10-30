"""Month-end cost snapshots and period movement (30 October 2026)."""
from datetime import date

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestCostSnapshot(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='jakh.snapshot.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Snapshot project', 'company_id': cls.env.company.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Frame', 'code': 'SNP-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()

    def revise(self, amount, day):
        revision = self.env['jakh.project.budget.revision'].with_user(self.manager).create({
            'name': 'Revision %s' % amount, 'wbs_id': self.wbs.id, 'proposed_budget': amount, 'reason': 'Snapshot test', 'date': day})
        revision.action_submit()
        revision.action_approve()

    def test_months_show_movement_against_the_previous_approved_month(self):
        Snapshot = self.env['jakh.cost.snapshot'].with_user(self.manager)
        september = Snapshot._take(self.project, date(2026, 9, 15))
        self.assertEqual(september.period, date(2026, 9, 30))
        self.assertEqual(september.line_ids.revised, 1000)
        september.action_approve()
        self.assertEqual(september.state, 'approved')
        self.revise(1300, date(2026, 10, 10))
        october = Snapshot._take(self.project, date(2026, 10, 31))
        self.assertEqual(october.previous_id, september)
        line = october.line_ids
        self.assertEqual((line.revised, line.previous_revised), (1300, 1000))
        self.assertEqual(line.forecast, 1300)
        self.assertEqual(line.forecast_movement, 300, 'The forecast moved with the approved revision')
        with self.assertRaises(UserError):
            september.action_refresh()
        with self.assertRaises(AccessError):
            september.unlink()

    def test_the_month_end_job_drafts_last_month(self):
        self.env['jakh.cost.snapshot']._cron_month_end()
        snapshot = self.env['jakh.cost.snapshot'].search([('project_id', '=', self.project.id)])
        self.assertEqual(len(snapshot), 1)
        self.assertEqual(snapshot.state, 'draft')
        self.assertLess(snapshot.period, fields.Date.today().replace(day=1), 'It covers the month that just ended')
