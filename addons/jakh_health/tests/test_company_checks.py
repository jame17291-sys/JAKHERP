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

    def test_journal_gaps_and_defaults_are_company_local(self):
        journals = self.env['account.journal']
        journals.search([('company_id', '=', self.company.id)]).write({'active': False})
        for code, kind, account_type in [('C1', 'sale', 'income'), ('C2', 'purchase', 'expense'),
                                         ('C3', 'cash', 'asset_cash')]:
            self.assert_check(code, self.company)
            account = self.env['account.account'].create({
                'name': 'QA ' + kind, 'code': 'HC0' + code, 'account_type': account_type,
                'company_ids': [Command.set(self.company.ids)]})
            journal = journals.create({'name': 'QA ' + kind, 'code': 'HC' + code, 'type': kind,
                                       'company_id': self.company.id, 'default_account_id': account.id})
            self.assert_check(code)
            self.assert_check('C4')
            if kind == 'sale':
                journal.default_account_id = False
                self.assert_check('C4', journal)
                journal.active = False
                self.assert_check('C4')
                self.assert_check(code, self.company)
                journal.write({'active': True, 'default_account_id': account.id})

    def test_contacts_skip_unranked_archived_shared_and_other_company(self):
        partners = self.env['res.partner']
        for company in (False, self.other_company.id):
            partners.create({'name': 'QA elsewhere', 'company_id': company, 'customer_rank': 1})
        partner = partners.create({'name': 'QA contact', 'company_id': self.company.id})
        self.assert_check('D1')
        self.assert_check('D2')
        partner.supplier_rank = 1
        self.assert_check('D1', partner)
        self.assert_check('D2', partner)
        partner.write({'phone': '00000000', 'country_id': self.env.ref('base.ae').id})
        self.assert_check('D1')
        self.assert_check('D2')
        partner.write({'phone': False, 'email': 'qa@example.invalid'})
        self.assert_check('D1')
        partner.write({'active': False, 'email': False, 'country_id': False})
        self.assert_check('D1')
        self.assert_check('D2')

    def test_variant_reference(self):
        product = self.env['product.product'].create({'name': 'QA supply', 'company_id': self.company.id})
        self.assert_check('D3', product)
        product.default_code = 'QA-HC-06'
        self.assert_check('D3')
        product.write({'default_code': False, 'active': False})
        self.assert_check('D3')

    def test_started_project_manager_and_budget_release(self):
        today = fields.Date.to_date(fields.Datetime.now() + timedelta(hours=4))
        projects = self.env['project.project']
        for extra in ({'company_id': self.other_company.id}, {'active': False}, {'is_template': True}):
            projects.create({'name': 'QA excluded', 'company_id': self.company.id, 'user_id': False,
                             'date_start': today, **extra})
        project = projects.create({'name': 'QA delivery', 'company_id': self.company.id, 'user_id': False,
                                   'date_start': today + timedelta(days=1), 'date': today + timedelta(days=30)})
        self.assert_check('E1', project)
        self.assert_check('E2')
        project.user_id = self.user('hc-project-manager', 'jakh_core.group_manager')
        self.assert_check('E1')
        project.date_start = today
        self.assert_check('E2', project)
        self.assert_check('E3')
        work = self.env['jakh.wbs']
        work.create({'name': 'QA heading', 'code': 'H', 'project_id': project.id, 'jakh_is_summary': True})
        self.assert_check('E2', project)
        package = work.create({'name': 'QA delivery', 'code': 'L', 'project_id': project.id, 'budget_amount': 100})
        self.assert_check('E2')
        self.assert_check('E3', project)
        package.with_user(project.user_id).action_release()
        self.assert_check('E3')

    def test_capped_contacts_keep_total_and_stable_order(self):
        records = self.env['res.partner'].create([
            {'name': 'QA account %s' % index, 'customer_rank': 1, 'company_id': self.company.id}
            for index in range(R.MAX_ITEMS + 1)])
        checks = self.env['jakh.health.check']
        self.env.flush_all()
        answer = checks._run_one('D1', self.company, {})
        self.assertEqual(answer['total'], len(records))
        self.assertEqual([item['res_id'] for item in answer['items']], records.ids[:R.MAX_ITEMS])

    def test_business_finding_names_in_both_languages(self):
        self.env['res.lang']._activate_lang('ar_001')
        checks = self.env['jakh.health.check']._checks()
        codes = [code for code in checks if checks[code].area in ('accounting', 'master_data', 'projects')]
        self.assertTrue(codes)
        for lang in ('en_US', 'ar_001'):
            model = self.env['jakh.health.result'].with_context(lang=lang)
            names = [model.new({'check_code': code}).check_name for code in codes]
            self.assertEqual(len(set(names)), len(codes))
            for name in names:
                self.assertRegex(name, '[ء-ي]' if lang == 'ar_001' else '[A-Za-z]')
