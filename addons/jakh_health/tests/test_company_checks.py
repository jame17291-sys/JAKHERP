"""The shipped access and approval checks against a synthetic company."""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..lib import registry as R
from .common import CONTEXT


@tagged('post_install', '-at_install', 'jakh')
class TestHealthCompanyChecks(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'QA HC-03/04'})
        cls.other_company = cls.env['res.company'].create({'name': 'QA HC-03/04 other'})
        # Creating a company grants its creator access. Isolate the fixtures from those defaults.
        defaults = cls.env['res.users'].search([('company_ids', 'in', cls.company.ids)])
        defaults.write({'company_ids': [Command.unlink(cls.company.id)]})
        cls.env = cls.env(su=True, context={**cls.env.context, **CONTEXT, 'allowed_company_ids': cls.company.ids,
                                   'tz': 'Asia/Dubai'})

    def user(self, suffix, groups='base.group_user', company=None):
        company = company or self.company
        return new_test_user(self.env, login='qa.hc.company.' + suffix, groups=groups, context=CONTEXT,
                             company_id=company.id, company_ids=[Command.set(company.ids)])

    def assert_check(self, code, records=None, *, company=None):
        checks = self.env['jakh.health.check']
        self.env.flush_all()
        answer = checks._run_one(code, company or self.company, checks._limits(checks._checks()[code]))
        expected = R.PROBLEMS if records else R.PASSED
        self.assertEqual(answer['result'], expected, answer)
        self.assertEqual(answer['total'], len(records) if records else 0)
        if records:
            self.assertEqual({(row['res_model'], row['res_id']) for row in answer['items']},
                             {(record._name, record.id) for record in records})
        return answer

    def rule(self, **values):
        return self.env['jakh.approval.rule'].create({
            'name': 'QA health approval rule', 'company_id': self.company.id,
            'document_model': 'jakh.project.budget.revision',
            'step_ids': [Command.create({'name': 'Finance', 'approver_kind': 'group',
                                         'group_id': self.env.ref('jakh_core.group_finance').id})],
            **values,
        })

    def request_record(self):
        approver = self.user('request-finance', 'jakh_core.group_finance')
        submitter = self.user('request-submitter', 'jakh_core.group_project_manager')
        project = self.env['project.project'].create({'name': 'QA health approvals project',
                                                      'company_id': self.company.id})
        wbs = self.env['jakh.wbs'].create({'name': 'QA health WBS', 'code': 'HC-QA',
                                           'project_id': project.id, 'budget_amount': 1000})
        revision = self.env['jakh.project.budget.revision'].with_user(submitter).create({'name': 'QA health revision', 'wbs_id': wbs.id,
                                                                    'proposed_budget': 1200, 'reason': 'Synthetic'})
        rule = self.rule()
        request = self.env['jakh.approval.request'].create({
            'name': 'QA pending approval', 'res_model': revision._name, 'res_id': revision.id,
            'company_id': self.company.id, 'project_id': project.id, 'amount': 1200, 'rule_id': rule.id,
            'step_id': rule.step_ids.id, 'submitted_by_id': submitter.id, 'state': 'pending',
        })
        return request, approver

    def set_login(self, user, days_ago):
        stamp = fields.Datetime.now() - timedelta(days=days_ago)
        self.env.cr.execute('INSERT INTO res_users_log (create_uid, create_date) VALUES (%s, %s)', [user.id, stamp])
        user.invalidate_recordset(['log_ids', 'login_date'])

    def test_a1_director_in_this_company(self):
        self.user('other-director', 'jakh_core.group_manager', company=self.other_company)
        self.assert_check('A1', self.company)
        self.user('director', 'jakh_core.group_manager')
        self.assert_check('A1')

    def test_a2_administrator_limit_and_override(self):
        admins = self.env['res.users']
        for index in range(3):
            admins |= self.user(f'admin-{index}', 'base.group_system')
        self.user('other-admin', 'base.group_system', company=self.other_company)
        self.assert_check('A2')
        admins |= self.user('admin-over-limit', 'base.group_system')
        self.assert_check('A2', admins)
        self.env['ir.config_parameter'].sudo().set_int('jakh_health.a2.most', 4)
        self.assert_check('A2')

    def test_a3_dormancy_limit_and_override(self):
        user = self.user('dormant')
        other = self.user('dormant-elsewhere', company=self.other_company)
        self.set_login(user, 100)
        self.set_login(other, 100)
        self.set_login(self.user('recent'), 1)
        self.assert_check('A3', user)
        self.env['ir.config_parameter'].sudo().set_int('jakh_health.a3.days', 120)
        self.assert_check('A3')

    def test_a4_never_signed_in(self):
        user = self.user('new')
        self.user('new-elsewhere', company=self.other_company)
        self.user('new-portal', 'base.group_portal')
        self.assert_check('A4', user)
        self.set_login(user, 1)
        self.assert_check('A4')

    def test_a5_conflicting_portal_role(self):
        portal = self.user('portal', 'base.group_portal')
        self.user('internal', 'jakh_core.group_finance')
        self.assert_check('A5')
        # Simulate legacy conflicting memberships that the regular user form prevents.
        self.env.flush_all()
        self.env.cr.execute('INSERT INTO res_groups_users_rel (uid, gid) VALUES (%s, %s)',
                            [portal.id, self.env.ref('jakh_core.group_finance').id])
        self.env.invalidate_all()
        self.assert_check('A5', portal)

    def test_a6_auditor_with_additional_write_acl(self):
        auditor = self.user('auditor')
        setup = self.env['jakh.access.setup'].create({
            'target_user_id': auditor.id, 'preset_id': self.env.ref('jakh_core.access_preset_auditor').id,
            'name': auditor.name, 'login': auditor.login, 'project_scope': 'company',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'reason': 'QA auditor role',
        })
        setup.action_preview()
        setup.action_apply()
        self.assert_check('A6')
        group = self.env['res.groups'].create({'name': 'QA explicit write role'})
        self.env['ir.access'].create({
            'name': 'QA explicit write access', 'model_id': self.env['ir.model']._get_id('jakh.wbs'),
            'group_id': group.id, 'operation': 'ru',
        })
        self.env.flush_all()
        self.env.cr.execute('INSERT INTO res_groups_users_rel (uid, gid) VALUES (%s, %s)', [auditor.id, group.id])
        self.env.invalidate_all()
        self.assert_check('A6', auditor)

    def test_a7_privileged_cross_company_access(self):
        admin = self.user('multi-company', 'base.group_system')
        plain = self.user('ordinary-multi-company')
        plain.company_ids = [Command.link(self.other_company.id)]
        self.assert_check('A7')
        admin.company_ids = [Command.link(self.other_company.id)]
        self.assert_check('A7', admin)

    def test_b1_active_rule_without_steps(self):
        self.rule()
        self.assert_check('B1')
        rule = self.rule(active=False, step_ids=[])
        self.assert_check('B1')
        # Simulate an imported rule that bypassed the final-step constraint.
        self.env.cr.execute('UPDATE jakh_approval_rule SET active = TRUE WHERE id = %s', [rule.id])
        rule.invalidate_recordset(['active'])
        self.assert_check('B1', rule)

    def test_b2_submitter_separation(self):
        rule = self.rule()
        self.rule(company_id=self.other_company.id, separate_submitter=False)
        self.assert_check('B2')
        rule.separate_submitter = False
        self.assert_check('B2', rule)

    def test_b3_no_eligible_approver(self):
        request, approver = self.request_record()
        self.assert_check('B3')
        approver.active = False
        answer = self.assert_check('B3', request)
        self.assertEqual(answer['items'][0]['amount'], 1200)
        self.assertNotIn('amount', answer['items'][0]['facts'])

    def test_b4_pending_request_past_deadline(self):
        request, _ = self.request_record()
        today = fields.Date.context_today(self.env.user)
        request.step_deadline = today
        self.assert_check('B4')
        request.step_deadline = today - timedelta(days=1)
        self.assert_check('B4', request)
        request.state = 'approved'
        self.assert_check('B4')

    def test_b5_earlier_rule_covers_later_rule(self):
        first = self.rule(sequence=10, amount_max=100)
        later = self.rule(sequence=20, amount_min=200, amount_max=300)
        self.assert_check('B5')
        first.amount_max = 0
        answer = self.assert_check('B5', later)
        self.assertEqual(answer['items'][0]['facts'], {'earlier_rule_id': first.id})
        first.sequence = 30
        self.assert_check('B5')

    def test_b6_delegate_loses_final_approval_rights(self):
        self.rule()
        away = self.user('away', 'jakh_core.group_finance')
        delegate = self.user('stand-in', 'jakh_core.group_finance')
        today = fields.Date.context_today(self.env.user)
        row = self.env['jakh.approval.delegation'].create({
            'user_id': away.id, 'delegate_id': delegate.id, 'date_from': today, 'date_to': today,
        })
        self.assert_check('B6')
        delegate.group_ids = [Command.set(self.env.ref('base.group_user').ids)]
        self.assert_check('B6', row)
        row.date_from = today - timedelta(days=1)
        row.date_to = today - timedelta(days=1)
        self.assert_check('B6')
