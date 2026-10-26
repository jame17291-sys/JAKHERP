"""Normal-actor acceptance for explicit access setup; fresh synthetic DB only.

Fixtures may use native new_test_user, which elevates fixture creation. Every
access-setup action below runs as the declared ordinary administrator or staff
identity. No invitation transport or retained customer data is used.
"""
from unittest.mock import patch

from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


DENIED = (AccessError, UserError, ValidationError)


@tagged('post_install', '-at_install', 'jakh')
class TestJakhAccessSetup(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env['res.company'].create({'name': 'QA Access Other Company'})
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.access.administrator', groups='base.group_system',
            context=context, company_id=cls.company.id, company_ids=[Command.set((cls.company | cls.other_company).ids)])
        cls.staff = new_test_user(cls.env, login='qa.access.staff', groups='jakh_core.group_technical',
            context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.legacy = new_test_user(cls.env, login='qa.access.legacy', groups='jakh_core.group_technical',
            context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.projects = cls.env['project.project'].create([
            {'name': 'QA Access Assigned', 'company_id': cls.company.id, 'privacy_visibility': 'employees'},
            {'name': 'QA Access Excluded', 'company_id': cls.company.id, 'privacy_visibility': 'employees'},
            {'name': 'QA Access Foreign', 'company_id': cls.other_company.id, 'privacy_visibility': 'employees'},
        ])
        cls.wbs = cls.env['jakh.wbs'].create([
            {'name': 'QA Assigned WBS', 'code': 'QA-ACCESS-ONE', 'project_id': cls.projects[0].id},
            {'name': 'QA Excluded WBS', 'code': 'QA-ACCESS-TWO', 'project_id': cls.projects[1].id},
        ])

    def preset(self, code):
        record = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        self.assertTrue(record, 'The reviewed built-in preset %s must exist' % code)
        return record

    def wizard(self, *, user=None, code='technical_engineer', actor=None, **values):
        vals = {
            'preset_id': self.preset(code).id, 'company_ids': [Command.set(self.company.ids)],
            'company_id': self.company.id, 'project_scope': 'company',
            'reason': 'Synthetic normal-actor access acceptance',
        }
        if user:
            vals.update(target_user_id=user.id, name=user.name, login=user.login, email=user.email,
                        designation=user.jakh_designation or 'QA Technical Office', lang=user.lang or 'en_US')
        else:
            vals.update(name='QA Access New Employee', login='qa.access.created', email=False,
                        designation='QA Technical Office', lang='en_US')
        vals.update(values)
        return self.env['jakh.access.setup'].with_user(actor or self.administrator).create(vals)

    def apply(self, wizard):
        wizard.action_preview()
        self.assertTrue(wizard.review_token)
        wizard.action_apply()
        user = wizard.target_user_id or self.env['res.users'].search([('login', '=', wizard.login)], limit=1)
        self.assertTrue(user)
        return user

    def snapshot(self, user):
        return (user.group_ids.ids, user.company_id.id, user.company_ids.ids, user.jakh_access_managed,
                user.jakh_access_preset_id.id, user.jakh_access_readonly, user.jakh_project_scope,
                user.jakh_allowed_project_ids.ids, user.jakh_preset_group_ids.ids, user.jakh_designation)

    def test_preview_and_edit_do_not_reassign_an_existing_user(self):
        before = self.snapshot(self.legacy)
        wizard = self.wizard(user=self.legacy)
        wizard.action_preview()
        self.assertTrue(wizard.preview)
        self.assertTrue(wizard.review_token)
        self.assertEqual(self.snapshot(self.legacy), before)
        wizard.action_edit()
        self.assertEqual(self.snapshot(self.legacy), before)

    def test_username_only_creation_and_apply_send_no_invitation(self):
        wizard = self.wizard()
        with patch.object(type(self.env['res.users']), '_action_reset_password',
                          side_effect=AssertionError('Access setup must not auto-invite')):
            wizard.action_preview()
            action = wizard.action_apply()
            user = wizard.target_user_id
        # Native20 also has a basic res.users contact form. Following Apply
        # must explicitly resolve the full user form containing the policy
        # summary, rather than relying on the generic model's default view.
        view = self.env.ref('base.view_users_form')
        self.assertEqual(action['res_model'], 'res.users')
        self.assertEqual(action['res_id'], user.id)
        self.assertEqual(action['view_id'], view.id)
        self.assertEqual(action['views'], [(view.id, 'form')])
        result = self.env['res.users'].with_user(self.administrator).get_view(
            view_id=action['views'][0][0], view_type=action['views'][0][1])
        arch = etree.fromstring(result['arch'])
        page, = arch.xpath('//page[@name="jakh_access_summary"]')
        for field in ('jakh_access_preset_id', 'jakh_project_scope', 'jakh_allowed_project_ids', 'jakh_access_managed'):
            self.assertTrue(page.xpath('.//field[@name="%s"][@readonly="1"]' % field))
        self.assertEqual(user.login, 'qa.access.created')
        self.assertFalse(user.email)
        self.assertEqual(user.jakh_designation, 'QA Technical Office')
        self.assertTrue(user.jakh_access_managed)
        self.assertIn(self.env.ref('jakh_core.group_technical'), user.all_group_ids)
        for xmlid in ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner'):
            self.assertNotIn(self.env.ref(xmlid), user.all_group_ids)

    def test_email_creation_also_requires_separate_explicit_invitation(self):
        wizard = self.wizard(email='qa-access-created@example.test')
        with patch.object(type(self.env['res.users']), '_action_reset_password',
                          side_effect=AssertionError('Access setup must not auto-invite')):
            user = self.apply(wizard)
        self.assertEqual(user.email, 'qa-access-created@example.test')

    def test_default_user_template_cannot_inject_administrator_into_new_preset(self):
        template = self.env.ref('base.default_user_group')
        template.write({'implied_ids': [Command.link(self.env.ref('jakh_core.group_platform_owner').id)]})
        user = self.apply(self.wizard())
        for xmlid in ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner'):
            self.assertNotIn(self.env.ref(xmlid), user.all_group_ids)

    def test_unauthorized_actor_cannot_create_preview_or_apply_via_rpc(self):
        with self.assertRaises(DENIED), self.cr.savepoint():
            self.env['jakh.access.setup'].with_user(self.staff).create({'target_user_id': self.legacy.id})
        wizard = self.wizard(user=self.legacy)
        before = self.snapshot(self.legacy)
        for method in ('action_preview', 'action_apply', 'action_edit'):
            with self.subTest(method=method), self.assertRaises(DENIED), self.cr.savepoint():
                getattr(wizard.with_user(self.staff).with_context(jakh_access_apply=True, jakh_access_setup=True), method)()
        self.assertEqual(self.snapshot(self.legacy), before)

    def test_protected_user_fields_reject_direct_writes_and_forged_context(self):
        values = {'jakh_access_managed': True, 'jakh_access_preset_id': self.preset('technical_engineer').id,
                  'jakh_access_readonly': True, 'jakh_project_scope': 'assigned',
                  'jakh_allowed_project_ids': [Command.set(self.projects[0].ids)],
                  'jakh_preset_group_ids': [Command.set(self.env.ref('jakh_core.group_manager').ids)]}
        before = self.snapshot(self.legacy)
        for actor in (self.staff, self.administrator):
            with self.subTest(actor=actor.login), self.assertRaises(DENIED), self.cr.savepoint():
                self.legacy.with_user(actor).with_context(jakh_access_apply=True, jakh_access_setup=True).write(values)
        self.assertEqual(self.snapshot(self.legacy), before)

    def test_self_and_privileged_targets_are_not_business_preset_targets(self):
        for user in (self.administrator, self.env.ref('base.user_admin'), self.env.ref('base.user_root')):
            with self.subTest(user=user.id), self.assertRaises(DENIED), self.cr.savepoint():
                self.apply(self.wizard(user=user))

    def test_privileged_extra_groups_are_rejected(self):
        for xmlid in ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner'):
            with self.subTest(group=xmlid):
                with self.assertRaises(DENIED + (ValueError,)) as refusal, self.cr.savepoint():
                    self.apply(self.wizard(user=self.legacy, extra_group_ids=[Command.set(self.env.ref(xmlid).ids)]))
                if isinstance(refusal.exception, ValueError):
                    self.assertRegex(str(refusal.exception), r'Cannot link inaccessible records in jakh\.access\.setup\.extra_group_ids')

    def test_custom_preset_cannot_hide_privileged_implied_grants(self):
        # Remain inside the approved relation domain, then prove that modifying
        # an allowed group's inheritance cannot evade the closure validation.
        indirect = self.env.ref('jakh_core.group_technical')
        indirect.write({'implied_ids': [Command.link(self.env.ref('base.group_system').id)]})
        with self.assertRaises(DENIED), self.cr.savepoint():
            self.env['jakh.access.preset'].with_user(self.administrator).create({
                'name': 'QA Forbidden Custom Preset', 'code': 'qa_forbidden_custom',
                'description': 'Synthetic rejection of an indirect privileged grant.',
                'group_ids': [Command.set(indirect.ids)], 'scope_default': 'company',
            })

    def test_apply_requires_explicit_current_review(self):
        wizard = self.wizard(user=self.legacy)
        before = self.snapshot(self.legacy)
        with self.assertRaises(DENIED), self.cr.savepoint():wizard.action_apply()
        self.assertEqual(self.snapshot(self.legacy), before)

    def test_available_presets_have_no_effective_system_or_owner_grants(self):
        forbidden = self.env.ref('base.group_system') | self.env.ref('base.group_erp_manager') | self.env.ref('jakh_core.group_platform_owner')
        available = self.env['jakh.access.preset'].search([('available', '=', True)])
        self.assertTrue(available)
        for preset in available:
            with self.subTest(code=preset.code):
                self.assertFalse(preset.group_ids.all_implied_ids & forbidden)

    def test_unavailable_hr_payroll_presets_cannot_be_applied(self):
        # Payroll is never available in Community; HR roles become available
        # only when the reviewed jakh_resources integration is installed.
        resources = self.env['ir.module.module'].search_count([('name', '=', 'jakh_resources'), ('state', '=', 'installed')])
        for code in ('payroll_officer',) if resources else ('hr_manager', 'payroll_officer', 'timekeeper'):
            preset = self.preset(code)
            self.assertFalse(preset.available)
            before = self.snapshot(self.legacy)
            with self.subTest(code=code), self.assertRaises(DENIED), self.cr.savepoint():
                self.apply(self.wizard(user=self.legacy, code=code))
            self.assertEqual(self.snapshot(self.legacy), before)

    def test_stale_group_membership_invalidates_preview(self):
        wizard = self.wizard(user=self.legacy)
        wizard.action_preview()
        self.legacy.with_user(self.administrator).write({'group_ids': [Command.link(self.env.ref('purchase.group_purchase_user').id)]})
        before = self.snapshot(self.legacy)
        with self.assertRaises(DENIED), self.cr.savepoint():wizard.action_apply()
        self.assertEqual(self.snapshot(self.legacy), before)

    def test_changed_draft_after_preview_requires_another_preview(self):
        wizard = self.wizard(user=self.legacy)
        wizard.action_preview()
        wizard.write({'designation': 'Changed after reviewed preview'})
        with self.assertRaises(DENIED), self.cr.savepoint():wizard.action_apply()
        self.assertFalse(self.legacy.jakh_access_managed)

    def test_login_collision_after_preview_is_not_adopted_or_reassigned(self):
        wizard = self.wizard()
        wizard.action_preview()
        intervening = new_test_user(self.env, login=wizard.login, groups='base.group_user',
            context={'no_reset_password': True}, company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)])
        before = self.snapshot(intervening)
        with self.assertRaises(DENIED), self.cr.savepoint():wizard.action_apply()
        self.assertEqual(self.snapshot(intervening), before)
        self.assertFalse(intervening.jakh_access_managed)

    def test_custom_grants_survive_and_are_disclosed_in_preview(self):
        custom = self.env['res.groups'].create({'name': 'QA Access Existing Custom Grant'})
        self.legacy.with_user(self.administrator).write({'group_ids': [Command.link(custom.id)]})
        wizard = self.wizard(user=self.legacy)
        wizard.action_preview()
        self.assertIn(custom.name, wizard.preview)
        wizard.action_apply()
        self.assertIn(custom, self.legacy.group_ids)
        self.assertTrue(self.legacy.jakh_access_managed)

    def test_default_company_must_be_in_selected_companies(self):
        with self.assertRaises(DENIED), self.cr.savepoint():
            self.apply(self.wizard(user=self.legacy, company_id=self.other_company.id))

    def test_company_limited_admin_cannot_remove_foreign_existing_memberships(self):
        restricted = new_test_user(self.env, login='qa.access.limited.admin', groups='base.group_system',
            context={'no_reset_password': True}, company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)])
        self.legacy.with_user(self.administrator).write({'company_ids': [Command.link(self.other_company.id)]})
        before = self.snapshot(self.legacy)
        with self.assertRaises(DENIED), self.cr.savepoint():
            self.apply(self.wizard(user=self.legacy, actor=restricted))
        self.assertEqual(self.snapshot(self.legacy), before)

    def test_editing_preset_does_not_reassign_already_managed_users(self):
        user = self.apply(self.wizard())
        before = self.snapshot(user)
        preset = self.preset('technical_engineer')
        old_version = preset.version
        preset.with_user(self.administrator).write({'group_ids': [Command.set(self.env.ref('jakh_core.group_estimator').ids)]})
        self.assertGreater(preset.version, old_version)
        self.assertEqual(self.snapshot(user), before)

    def test_same_managed_preset_onchanges_preserve_saved_project_scope(self):
        # Native onchange methods, without claiming a rendered browser flow.
        for code, scope in (('technical_engineer', 'company'), ('estimator', 'assigned')):
            vals = {'project_scope': scope, 'login': 'qa.access.scope.' + code}
            if scope == 'assigned':vals['project_ids'] = [Command.set(self.projects[0].ids)]
            user = self.apply(self.wizard(code=code, **vals))
            wizard = self.wizard(user=user, code=code)
            wizard._onchange_target()
            wizard._onchange_preset()
            with self.subTest(preset=code, saved_scope=scope):
                self.assertEqual(wizard.project_scope, scope)
                self.assertEqual(wizard.project_ids, user.jakh_allowed_project_ids)

    def test_native_group_assignment_cannot_bypass_managed_ap_ar_policy(self):
        groups = self.env['res.groups'].with_user(self.administrator)
        parent = groups.create({'name': 'QA Legacy Group For Inverse Implication',
                                'user_ids': [Command.link(self.legacy.id)]})
        before = self.snapshot(self.legacy)
        for xmlid in ('jakh_core.group_ap_clerk', 'jakh_core.group_ar_clerk', 'jakh_core.group_auditor'):
            group = self.env.ref(xmlid)
            inverse_before = sorted(group.implied_by_ids.ids)
            parent_before = sorted(parent.implied_ids.ids)
            group_count = groups.search_count([])
            calls = (
                lambda: self.legacy.with_user(self.administrator).write({'group_ids': [Command.link(group.id)]}),
                lambda: group.with_user(self.administrator).write({'user_ids': [Command.link(self.legacy.id)]}),
                lambda: group.with_user(self.administrator).write({'all_user_ids': [Command.link(self.legacy.id)]}),
                lambda: groups.create({
                    'name': 'QA Native Indirect Clerk Assignment',
                    'implied_ids': [Command.link(group.id)], 'user_ids': [Command.link(self.legacy.id)],
                }),
                lambda: group.with_user(self.administrator).write({'implied_by_ids': [Command.link(parent.id)]}),
                lambda: groups.with_context(default_implied_ids=[Command.link(group.id)],
                    default_user_ids=[Command.link(self.legacy.id)]).create({'name': 'QA Context Default Critical Group'}),
                lambda: groups.with_context(default_implied_ids=[Command.link(group.id)],
                    default_implied_by_ids=[Command.link(parent.id)]).create({'name': 'QA Context Default Inverse Group'}),
            )
            for index, call in enumerate(calls):
                with self.subTest(group=xmlid, entry=index), self.cr.savepoint(), self.assertRaises(DENIED):call()
                # The caller catches the error. The group's own savepoint must
                # still restore both relation directions and affected users.
                self.assertEqual(self.snapshot(self.legacy), before)
                self.assertEqual(sorted(group.implied_by_ids.ids), inverse_before)
                self.assertEqual(sorted(parent.implied_ids.ids), parent_before)
                self.assertEqual(groups.search_count([]), group_count)

    def test_assigned_projects_must_belong_to_selected_companies(self):
        with self.assertRaises(DENIED), self.cr.savepoint():
            self.apply(self.wizard(user=self.legacy, project_scope='assigned', project_ids=[Command.set(self.projects[2].ids)]))

    def test_assigned_scope_caps_native_project_admin_and_linked_wbs(self):
        user = self.apply(self.wizard(user=self.legacy, project_scope='assigned',
            project_ids=[Command.set(self.projects[0].ids)],
            extra_group_ids=[Command.set(self.env.ref('jakh_core.group_project_manager').ids)]))
        self.assertIn(self.env.ref('project.group_project_manager'), user.all_group_ids)
        projects = self.env['project.project'].with_user(user)
        self.assertEqual(projects.search([('id', 'in', self.projects.ids)]).ids, self.projects[0].ids)
        self.assertEqual(self.env['jakh.wbs'].with_user(user).search([('id', 'in', self.wbs.ids)]).ids, self.wbs[0].ids)
        with self.assertRaises(AccessError):self.projects[1].with_user(user).read(['name'])
        with self.assertRaises(AccessError):self.wbs[1].with_user(user).read(['name'])

    def test_legacy_user_scope_remains_native_until_explicit_apply(self):
        self.assertFalse(self.legacy.jakh_access_managed)
        self.assertEqual(set(self.env['project.project'].with_user(self.legacy).search([('id', 'in', self.projects.ids)]).ids),
                         set(self.projects[:2].ids))

    def test_apply_is_audited_with_normal_actor_and_no_secrets(self):
        before = self.env['jakh.audit.event'].search([('resource_model', '=', 'res.users'), ('resource_id', '=', self.legacy.id)])
        self.apply(self.wizard(user=self.legacy))
        events = self.env['jakh.audit.event'].search([('resource_model', '=', 'res.users'), ('resource_id', '=', self.legacy.id)]) - before
        self.assertEqual(len(events), 1)
        self.assertEqual(events.actor_id, self.administrator)
        self.assertTrue(events.details)
        for forbidden in ('password', 'signup_token', 'api_key', 'session_token'):
            self.assertNotIn(forbidden, events.details.lower())
        with self.assertRaises(AccessError), self.cr.savepoint():events.with_user(self.administrator).write({'operation': 'tamper'})

    def test_auditor_readonly_caps_other_business_write_grants(self):
        user = self.apply(self.wizard(code='auditor'))
        self.assertTrue(user.jakh_access_readonly)
        milestone = self.env['project.milestone'].create({'name': 'QA Existing Milestone', 'project_id': self.projects[0].id})
        self.assertEqual(milestone.with_user(user).read(['name'])[0]['name'], 'QA Existing Milestone')
        for call in (lambda: self.env['project.milestone'].with_user(user).create({'name': 'Denied', 'project_id': self.projects[0].id}),
                     lambda: milestone.with_user(user).write({'is_reached': True}), lambda: milestone.with_user(user).unlink()):
            with self.assertRaises(AccessError), self.cr.savepoint():call()
        # A later explicit advanced-native grant must still meet the global
        # read-only cap; the normal preset workflow rejects this combination.
        user.with_user(self.administrator).write({'group_ids': [Command.link(self.env.ref('jakh_core.group_manager').id)]})
        code = self.env['jakh.cost.code'].create({'name': 'QA Readonly Existing', 'code': 'QA-READ-EXIST'})
        self.assertEqual(code.with_user(user).read(['name'])[0]['name'], 'QA Readonly Existing')
        self.assertTrue(self.env['jakh.dashboard'].with_user(user).get_data()['generated_at'])
        for call in (lambda: self.env['jakh.cost.code'].with_user(user).create({'name': 'Denied', 'code': 'QA-READ-DENIED'}),
                     lambda: code.with_user(user).write({'name': 'Denied'}), lambda: code.with_user(user).unlink()):
            with self.assertRaises(AccessError), self.cr.savepoint():call()

    def test_auditor_setup_rejects_legacy_writable_roles_and_writable_additions(self):
        for wizard in (self.wizard(user=self.legacy, code='auditor'),
                       self.wizard(code='auditor', extra_group_ids=[Command.set(self.env.ref('jakh_core.group_manager').ids)])):
            with self.assertRaises(DENIED), self.cr.savepoint():self.apply(wizard)

    def test_auditor_shared_business_masters_are_readonly_without_changing_legacy_users(self):
        auditor = self.apply(self.wizard(code='auditor', login='qa.access.auditor.shared.masters'))
        layout = self.env['report.layout'].search([], limit=1)
        self.assertTrue(layout.view_id)
        fixtures = (
            ('return.reason', {}),
            ('stock.reference', {}),
            ('report.layout', {'view_id': layout.view_id.id}),
            ('utm.campaign', {}),
            ('utm.medium', {}),
            ('utm.source', {}),
        )
        for model_name, extra in fixtures:
            with self.subTest(model=model_name):
                # The old native internal-user grant remains effective for a
                # legacy identity. Only the explicitly managed Auditor is capped.
                model = self.env[model_name]
                values = {'name': 'QA legacy shared master ' + model_name, **extra}
                record = model.with_user(self.legacy).create(values)
                self.assertTrue(record.with_user(self.legacy).write({'name': values['name'] + ' updated'}))
                self.assertEqual(record.with_user(auditor).read(['id'])[0]['id'], record.id)
                with self.assertRaises(DENIED), self.cr.savepoint():
                    model.with_user(auditor).create({**values, 'name': values['name'] + ' denied'})
                with self.assertRaises(DENIED), self.cr.savepoint():
                    record.with_user(auditor).write({'name': values['name'] + ' denied'})
                with self.assertRaises(DENIED), self.cr.savepoint():
                    record.with_user(auditor).unlink()

    def finance_documents(self):
        journals = self.env['account.journal'].create([
            {'name': 'QA Access Sales', 'code': 'QAXS', 'type': 'sale', 'company_id': self.company.id},
            {'name': 'QA Access Purchases', 'code': 'QAXP', 'type': 'purchase', 'company_id': self.company.id},
            {'name': 'QA Access General', 'code': 'QAXG', 'type': 'general', 'company_id': self.company.id},
        ])
        return self.env['account.move'].create([
            {'move_type': kind, 'journal_id': journals[index].id, 'company_id': self.company.id}
            for kind, index in [('in_invoice', 1), ('in_refund', 1), ('out_invoice', 0), ('out_refund', 0), ('entry', 2)]
        ])

    def test_ap_clerk_native_invoice_scope_excludes_receivables_and_general_journals(self):
        documents = self.finance_documents()
        user = self.apply(self.wizard(code='ap_clerk'))
        self.assertEqual(user.jakh_finance_scope, 'payable')
        self.assertNotIn(self.env.ref('jakh_core.group_finance'), user.all_group_ids)
        self.assertNotIn(self.env.ref('account.group_account_user'), user.all_group_ids)
        visible = self.env['account.move'].with_user(user).search([('id', 'in', documents.ids)])
        self.assertEqual(set(visible.ids), set(documents[:2].ids))
        self.assertEqual(set(visible.mapped('move_type')), {'in_invoice', 'in_refund'})
        for record in documents[2:]:
            with self.subTest(kind=record.move_type), self.assertRaises(AccessError):record.with_user(user).read(['move_type'])

    def test_ar_clerk_native_invoice_scope_excludes_payables_and_general_journals(self):
        documents = self.finance_documents()
        user = self.apply(self.wizard(code='ar_clerk'))
        self.assertEqual(user.jakh_finance_scope, 'receivable')
        self.assertNotIn(self.env.ref('jakh_core.group_finance'), user.all_group_ids)
        self.assertNotIn(self.env.ref('account.group_account_user'), user.all_group_ids)
        visible = self.env['account.move'].with_user(user).search([('id', 'in', documents.ids)])
        self.assertEqual(set(visible.ids), set(documents[2:4].ids))
        self.assertEqual(set(visible.mapped('move_type')), {'out_invoice', 'out_refund'})
        for record in documents[:2] | documents[4:]:
            with self.subTest(kind=record.move_type), self.assertRaises(AccessError):record.with_user(user).read(['move_type'])

    def test_financial_controller_administers_accounting_like_the_cfo(self):
        manager = self.env.ref('account.group_account_manager')
        controller, cfo = self.preset('financial_controller'), self.preset('cfo')
        self.assertIn(manager, controller.group_ids)
        self.assertEqual(controller.group_ids & (self.env.ref('jakh_core.group_finance') | manager),
                         cfo.group_ids & (self.env.ref('jakh_core.group_finance') | manager))
        user = self.apply(self.wizard(code='financial_controller', login='qa.access.controller',
                                      designation='QA Financial Controller'))
        self.assertIn(manager, user.all_group_ids)
        for model in ('account.journal', 'account.account', 'account.tax', 'account.fiscal.position', 'account.lock_exception'):
            with self.subTest(model=model):
                self.assertTrue(self.env[model].with_user(user).has_access('create'))
        journal = self.env['account.journal'].with_user(user).create({
            'name': 'QA Controller retention', 'code': 'QAFC', 'type': 'general', 'company_id': self.company.id})
        journal.write({'name': 'QA Controller retention journal'})
        # Company lock dates and Settings stay with the system administrator; purchasing too.
        with self.assertRaises(AccessError):
            self.company.with_user(user).write({'fiscalyear_lock_date': '2020-12-31'})
        for group in ('base.group_system', 'base.group_erp_manager', 'purchase.group_purchase_manager'):
            with self.subTest(group=group):
                self.assertNotIn(self.env.ref(group), user.all_group_ids)
        self.assertFalse(self.env['res.config.settings'].with_user(user).has_access('create'))
        self.assertIn('lock-date exceptions', controller.with_context(lang='en_US').description)

    def test_upgrade_gives_the_financial_controller_accounting_administration_once(self):
        import importlib.util
        from odoo.modules.module import get_module_path
        path = get_module_path('jakh_core') + '/migrations/20.0.2.2.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_core_controller_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        controller, manager = self.preset('financial_controller'), self.env.ref('account.group_account_manager')
        # The record as an earlier version left it.
        controller.write({'group_ids': [Command.unlink(manager.id)]})
        controller.with_context(lang='en_US').write({'description': migration.PREVIOUS_DESCRIPTION})
        holder = self.apply(self.wizard(code='financial_controller', login='qa.access.controller.holder',
                                        designation='QA Financial Controller'))
        self.assertNotIn(manager, holder.all_group_ids)
        version, groups = controller.version, controller.group_ids
        migration.migrate(self.env.cr, '20.0.2.1.0')
        self.assertEqual(controller.group_ids, groups | manager)
        self.assertEqual(controller.with_context(lang='en_US').description, migration.DESCRIPTION)
        self.assertEqual(controller.version, version + 1, 'people holding it see the change when re-applied')
        # People who already hold it keep their applied access until an administrator re-applies it.
        self.assertNotIn(manager, holder.all_group_ids)
        self.assertNotEqual(holder.jakh_access_preset_version, controller.version)
        self.assertIn(manager, self.apply(self.wizard(user=holder, code='financial_controller')).all_group_ids)
        # An administrator's own wording is kept, and a second run changes nothing.
        controller.with_context(lang='en_US').write({'description': 'QA company wording'})
        migration.migrate(self.env.cr, '20.0.2.1.0')
        self.assertEqual(controller.with_context(lang='en_US').description, 'QA company wording')
        self.assertEqual(controller.version, version + 1)
