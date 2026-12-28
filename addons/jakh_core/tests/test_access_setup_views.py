"""Native view/translation/onchange checks in a fresh synthetic database only.

These are server-side native view and Form tests, not rendered-browser evidence.
The ordinary Settings administrator reviews access through the public wizard.
"""
import re

from lxml import etree

from odoo import Command
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh', 'jakh_access_ui')
class TestJakhAccessSetupViews(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True,
                   'mail_create_nosubscribe': True, 'tracking_disable': True}
        cls.administrator = new_test_user(
            cls.env, login='qa.access.views.administrator', groups='base.group_system',
            context=context, company_id=cls.company.id,
            company_ids=[Command.set(cls.company.ids)])
        cls.staff = new_test_user(
            cls.env, login='qa.access.views.staff', groups='jakh_core.group_technical',
            context=context, company_id=cls.company.id,
            company_ids=[Command.set(cls.company.ids)])
        cls.project = cls.env['project.project'].create({
            'name': 'QA Native Access Form Project', 'company_id': cls.company.id,
            'privacy_visibility': 'employees'})
        cls.env['res.lang']._activate_lang('ar_001')
        cls.env['ir.module.module'].search([
            ('name', '=', 'jakh_core'), ('state', '=', 'installed')
        ])._update_translations(['ar_001'], overwrite=True)

    def arch(self, model, xmlid, lang='en_US', actor=None):
        data = self.env[model].with_user(actor or self.administrator).with_context(
            lang=lang).get_view(view_id=self.env.ref(xmlid).id, view_type='form')
        return etree.fromstring(data['arch'])

    def test_wizard_compiles_in_both_languages_with_explicit_review_gate(self):
        for lang, title in (('en_US', 'Set Up User Access'), ('ar_001', 'إعداد صلاحيات المستخدم')):
            with self.subTest(lang=lang):
                arch = self.arch('jakh.access.setup', 'jakh_core.view_access_setup_form', lang)
                self.assertEqual(arch.get('string'), title)
                apply_button, = arch.xpath('//button[@name="action_apply"]')
                self.assertEqual(apply_button.get('invisible'), "state != 'review'")
                self.assertTrue(arch.xpath('//button[@name="action_preview"]'))
                self.assertTrue(arch.xpath('//button[@name="action_edit"]'))
                preview, = arch.xpath('//field[@name="preview"]')
                self.assertEqual(preview.get('readonly'), '1')
                self.assertNotEqual(preview.get('widget'), 'html')
                self.assertTrue(arch.xpath('//field[@name="review_token"][@invisible="1"]'))

    def test_native_user_form_keeps_native_fields_and_saved_user_guard(self):
        for lang in ('en_US', 'ar_001'):
            with self.subTest(lang=lang):
                arch = self.arch('res.users', 'base.view_users_form', lang)
                self.assertTrue(arch.xpath('//field[@name="login"]'))
                self.assertTrue(arch.xpath('//field[@name="name"]'))
                button, = arch.xpath('//header/button[@name="action_jakh_access_setup"]')
                self.assertEqual(button.get('invisible'), 'not id')
                page, = arch.xpath('//page[@name="jakh_access_summary"]')
                for field in ('jakh_access_preset_version', 'jakh_extra_group_ids',
                              'jakh_project_scope', 'jakh_finance_scope'):
                    self.assertTrue(page.xpath('.//field[@name="%s"][@readonly="1"]' % field))

    def test_settings_only_administrator_sees_access_menus_but_staff_does_not(self):
        menu_ids = {
            self.env.ref('jakh_core.' + name).id for name in (
                'menu_users_access', 'menu_access_add_user', 'menu_access_manage_users',
                'menu_access_presets', 'menu_access_native_users')}
        self.assertTrue(menu_ids <= self.env['ir.ui.menu'].with_user(
            self.administrator)._visible_menu_ids())
        self.assertFalse(menu_ids & self.env['ir.ui.menu'].with_user(
            self.staff)._visible_menu_ids())
        # User onboarding is a new modal wizard, never direct res.users creation.
        action = self.env.ref('jakh_core.action_access_setup')
        self.assertEqual((action.res_model, action.target), ('jakh.access.setup', 'new'))
        self.assertFalse(action.res_id)
        self.assertIn(self.env.ref('base.group_system'), action.group_ids)

    def test_preset_search_and_arabic_data_follow_native_catalogs(self):
        Presets = self.env['jakh.access.preset'].with_user(self.administrator)
        # jakh_resources (HR, plant and fleet) adds the Plant & Equipment Manager, Workshop
        # Supervisor, Maintenance Technician and Fleet Coordinator, and makes HR Manager and
        # Timekeeper available; payroll never is.
        # The optional fabrication addon adds the Production Manager and Production Operator.
        installed = set(self.env['ir.module.module'].search([
            ('name', 'in', ('jakh_resources', 'jakh_manufacturing')), ('state', '=', 'installed')]).mapped('name'))
        resources, workshop = 'jakh_resources' in installed, 2 * ('jakh_manufacturing' in installed)
        all_presets = Presets.search([('code', 'not like', 'custom_%')])
        self.assertEqual(len(all_presets), (29 if resources else 25) + workshop)
        selectable = Presets.search([('active', '=', True), ('available', '=', True)])
        self.assertEqual(len(selectable), (28 if resources else 22) + workshop)
        unavailable = ('payroll_officer',) if resources else ('hr_manager', 'payroll_officer', 'timekeeper')
        self.assertFalse(selectable.filtered(lambda p: p.code in unavailable))
        for preset in all_presets:
            with self.subTest(code=preset.code):
                english = preset.with_context(lang='en_US')
                arabic = preset.with_context(lang='ar_001')
                self.assertNotEqual(english.name, arabic.name)
                self.assertNotEqual(english.description, arabic.description)
                self.assertRegex(arabic.name, re.compile('[\u0600-\u06ff]'))
                self.assertRegex(arabic.description, re.compile('[\u0600-\u06ff]'))

    def test_native_form_existing_user_selection_preserves_individual_project_scope(self):
        Wizard = self.env['jakh.access.setup'].with_user(self.administrator)
        # Both directions matter: a preset default must not silently replace an
        # existing user's explicit company-wide or selected-project choice.
        for code, scope in (('technical_engineer', 'company'), ('estimator', 'assigned')):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
            setup = Wizard.create({
                'name': 'QA Form Scope ' + code, 'login': 'qa.access.form.' + code,
                'lang': 'en_US', 'preset_id': preset.id,
                'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
                'project_scope': scope,
                'project_ids': [Command.set(self.project.ids if scope == 'assigned' else [])],
                'reason': 'Synthetic native Form acceptance'})
            setup.action_preview()
            setup.action_apply()
            target = setup.target_user_id
            before = (target.group_ids.ids, target.jakh_project_scope,
                      target.jakh_allowed_project_ids.ids, target.jakh_access_preset_version)
            with self.subTest(preset=code, scope=scope):
                form = Form(Wizard, view='jakh_core.view_access_setup_form')
                form.target_user_id = target
                self.assertEqual(form.project_scope, scope)
                self.assertEqual(form.preset_id, preset)
                form.reason = 'Review only; do not apply'
                review = form.save()
                self.assertEqual(review.state, 'draft')
                self.assertEqual(review.project_scope, scope)
                self.assertEqual(
                    (target.group_ids.ids, target.jakh_project_scope,
                     target.jakh_allowed_project_ids.ids, target.jakh_access_preset_version), before)
