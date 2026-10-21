"""Bank guarantees register and daily site diary: workflow, locking, audit and access."""
from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestSiteControls(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.finance = new_test_user(cls.env, login='controls.finance', groups='jakh_core.group_finance')
        cls.manager = new_test_user(cls.env, login='controls.manager', groups='jakh_core.group_manager')
        cls.engineer = new_test_user(cls.env, login='controls.engineer', groups='jakh_core.group_technical')
        cls.pm = new_test_user(cls.env, login='controls.pm', groups='jakh_core.group_project_manager')
        cls.staff = new_test_user(cls.env, login='controls.staff', groups='base.group_user')
        cls.project = cls.env['project.project'].create({
            'name': 'Controls tower', 'company_id': cls.env.company.id, 'privacy_visibility': 'employees',
            'user_id': cls.pm.id})
        cls.project.message_subscribe(partner_ids=[cls.engineer.partner_id.id, cls.pm.partner_id.id])
        cls.bank = cls.env['res.partner'].create({'name': 'Demo Gulf Bank', 'is_company': True})
        cls.client = cls.env['res.partner'].create({'name': 'Controls client'})
        cls.lead = cls.env['crm.lead'].create({'name': 'Controls tender', 'type': 'opportunity', 'partner_id': cls.client.id})
        cls.today = fields.Date.context_today(cls.env['jakh.site.diary'])

    def bid_bond(self, **values):
        return self.env['jakh.bank.guarantee'].with_user(self.finance).create({
            'name': 'BB-001', 'kind': 'bid', 'partner_id': self.client.id, 'bank_id': self.bank.id, 'lead_id': self.lead.id,
            'amount': 50000, 'issue_date': self.today - relativedelta(days=10), 'expiry_date': self.today + relativedelta(days=20),
            **values})

    def test_guarantee_lifecycle_locks_terms_and_audits(self):
        guarantee = self.bid_bond()
        with self.assertRaises(AccessError):
            guarantee.write({'state': 'active'})
        guarantee.action_activate()
        self.assertEqual(guarantee.state, 'active')
        with self.assertRaises(UserError, msg='Live terms are fixed'):
            guarantee.write({'amount': 1})
        guarantee.write({'expiry_date': self.today + relativedelta(days=90)})  # bank extension
        self.assertFalse(guarantee.expiry_reminded)
        guarantee.action_release()
        self.assertEqual((guarantee.state, guarantee.released_date), ('released', self.today))
        operations = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.bank.guarantee'),
                                                                 ('resource_id', '=', guarantee.id)]).mapped('operation')
        self.assertEqual(set(operations), {'guarantee.active', 'guarantee.extended', 'guarantee.released'})
        with self.assertRaises(UserError):
            guarantee.unlink()

    def test_guarantee_terms_are_validated(self):
        with self.assertRaises(ValidationError):
            self.bid_bond(expiry_date=self.today - relativedelta(days=30))
        with self.assertRaises(ValidationError):
            self.bid_bond(lead_id=False)
        with self.assertRaises(ValidationError):
            self.bid_bond(kind='performance', lead_id=False)
        with self.assertRaises(AccessError):
            self.env['jakh.bank.guarantee'].with_user(self.staff).create({
                'name': 'X', 'kind': 'bid', 'partner_id': self.client.id, 'bank_id': self.bank.id, 'lead_id': self.lead.id,
                'amount': 1, 'issue_date': self.today, 'expiry_date': self.today})

    def test_expiry_job_reminds_once_and_expires_lapsed_guarantees(self):
        soon = self.bid_bond()
        soon.action_activate()
        lapsed = self.bid_bond(name='BB-002', issue_date=self.today - relativedelta(days=60), expiry_date=self.today - relativedelta(days=1))
        lapsed.action_activate()
        Guarantee = self.env['jakh.bank.guarantee']
        Guarantee._cron_expiry()
        self.assertEqual(lapsed.state, 'expired')
        self.assertTrue(soon.expiry_reminded)
        self.assertEqual(len(soon.activity_ids), 1)
        Guarantee._cron_expiry()
        self.assertEqual(len(soon.activity_ids), 1, 'One reminder per expiry date')

    def test_site_diary_submit_approve_and_locking(self):
        Diary = self.env['jakh.site.diary'].with_user(self.engineer)
        diary = Diary.create({'project_id': self.project.id, 'date': self.today, 'weather': 'hot', 'temperature': 46,
                              'work_done': 'Level 3 slab rebar fixing, 60% complete.'})
        with self.assertRaises(UserError, msg='Manpower is required'):
            diary.action_submit()
        diary.write({'manpower_line_ids': [Command.create({'trade': 'Steel fixers', 'count': 24}),
                                           Command.create({'trade': 'Masons', 'party': 'Demo Blockwork LLC', 'count': 12})],
                     'equipment_line_ids': [Command.create({'name': 'Tower crane', 'count': 1, 'hours': 9})]})
        self.assertEqual((diary.manpower_total, diary.equipment_total), (36, 1))
        diary.action_submit()
        with self.assertRaises(UserError):
            diary.write({'work_done': 'Changed after submission'})
        with self.assertRaises(UserError):
            diary.manpower_line_ids[0].write({'count': 1})
        with self.assertRaises(UserError):
            self.env['jakh.site.diary.manpower'].with_user(self.engineer).create({'diary_id': diary.id, 'trade': 'Late', 'count': 1})
        with self.assertRaises(AccessError, msg='A site engineer cannot approve'):
            diary.action_approve()
        diary.with_user(self.pm).action_return()
        self.assertEqual(diary.state, 'draft')
        diary.action_submit()
        diary.with_user(self.pm).action_approve()
        self.assertEqual((diary.state, diary.approved_by), ('approved', self.pm))
        with self.assertRaises(ValidationError):
            Diary.create({'project_id': self.project.id, 'date': self.today + relativedelta(days=1), 'work_done': 'Future'})

    def test_one_diary_per_project_day(self):
        Diary = self.env['jakh.site.diary'].with_user(self.engineer)
        Diary.create({'project_id': self.project.id, 'date': self.today, 'work_done': 'Day one'})
        with self.assertRaises(Exception), self.env.cr.savepoint():
            Diary.create({'project_id': self.project.id, 'date': self.today, 'work_done': 'Duplicate'})
