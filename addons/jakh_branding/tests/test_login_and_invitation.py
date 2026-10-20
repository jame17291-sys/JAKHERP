"""Sign-in language, closed self sign-up and opt-in email invitations."""
from unittest.mock import patch

from lxml import html

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..controllers.routes import login_language


@tagged('post_install', '-at_install', 'jakh')
class TestLoginLanguage(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')

    def page(self, path, **headers):
        response = self.url_open(path, headers=headers)
        self.assertEqual(response.status_code, 200)
        return response, html.fromstring(response.content)

    def test_language_choice_uses_installed_variants_only(self):
        installed = ['en_US', 'ar_001']
        self.assertEqual(login_language(installed, accepted=['ar']), 'ar_001')
        self.assertEqual(login_language(installed, accepted=['ar-AE', 'en']), 'ar_001')
        self.assertEqual(login_language(installed, accepted=['fr-FR', 'en-GB']), 'en_US')
        self.assertEqual(login_language(installed, requested='ar_001', cookie='en_US', accepted=['en']), 'ar_001')
        self.assertEqual(login_language(installed, requested='xx_XX', cookie='ar_001'), 'ar_001')
        self.assertIsNone(login_language(installed, requested='<script>', accepted=['fr']))

    def test_arabic_browsers_and_explicit_choice_get_the_right_to_left_page(self):
        _response, document = self.page('/web/login', **{'Accept-Language': 'ar'})
        self.assertEqual(document.get('dir'), 'rtl')
        response, document = self.page('/web/login?lang=ar_001')
        self.assertEqual(document.get('dir'), 'rtl')
        self.assertIn('frontend_lang=ar_001', response.headers.get('Set-Cookie', ''))
        links = document.xpath("//nav[contains(@class, 'jakh-login-languages')]/a")
        self.assertEqual(sorted(link.get('hreflang') for link in links), ['ar-001', 'en-US'])
        self.assertEqual([link.get('hreflang') for link in links if link.get('aria-current') == 'true'], ['ar-001'])
        # The explicit Arabic choice is remembered; forget it, then send an unknown code.
        self.opener.cookies.clear()
        response, document = self.page('/web/login?lang=xx_XX', **{'Accept-Language': 'en'})
        self.assertEqual(document.get('dir'), 'ltr')
        self.assertNotIn('frontend_lang=xx', response.headers.get('Set-Cookie', ''))

    def test_sign_up_is_by_invitation_and_the_form_is_never_hidden_before_scripts(self):
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_str('auth_signup.invitation_scope'), 'b2b')
        _response, document = self.page('/web/login')
        self.assertFalse(document.xpath("//a[contains(@href, '/web/signup')]"))
        form, = document.xpath("//form[contains(@class, 'oe_login_form')]")
        script = form.getnext()
        self.assertEqual(script.tag, 'script')
        self.assertIn("form.classList.remove('d-none')", script.text)
        self.assertTrue(document.xpath("//link[@rel='preload' and @as='image']"))


@tagged('post_install', '-at_install', 'jakh')
class TestAccessInvitation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.invite.administrator', groups='base.group_system',
            context=context, company_id=cls.env.company.id, company_ids=[Command.set(cls.env.company.ids)])
        cls.preset = cls.env['jakh.access.preset'].search([('code', '=', 'technical_engineer')], limit=1)

    def wizard(self, **values):
        vals = {'preset_id': self.preset.id, 'company_ids': [Command.set(self.env.company.ids)],
                'company_id': self.env.company.id, 'project_scope': 'company',
                'reason': 'Synthetic invitation acceptance', 'name': 'QA Invited Engineer',
                'login': 'qa.invited@example.test', 'email': 'qa.invited@example.test',
                'designation': 'Site Engineer', 'lang': 'en_US', 'send_invitation': True}
        vals.update(values)
        return self.env['jakh.access.setup'].with_user(self.administrator).create(vals)

    def test_ticked_invitation_emails_a_set_password_link_after_applying_access(self):
        wizard = self.wizard()
        wizard.action_preview()
        result = wizard.action_apply()
        user = wizard.target_user_id
        self.assertEqual(result['params']['type'], 'success')
        self.assertEqual(result['params']['next']['res_id'], user.id)
        self.assertEqual(user.partner_id.signup_type, 'signup')
        self.assertTrue(user.partner_id._get_signup_url())

    def test_invitation_requires_an_email_and_is_never_sent_unticked(self):
        with self.assertRaises(UserError):
            self.wizard(email=False).action_preview()
        wizard = self.wizard(send_invitation=False, login='qa.not.invited@example.test', email='qa.not.invited@example.test')
        with patch.object(type(self.env['res.users']), '_action_reset_password',
                          side_effect=AssertionError('Unticked setup must not invite')):
            wizard.action_preview()
            result = wizard.action_apply()
        self.assertEqual(result['res_model'], 'res.users')

    def test_mail_failure_keeps_the_applied_access_and_explains_next_step(self):
        wizard = self.wizard(login='qa.mail.failure@example.test', email='qa.mail.failure@example.test')
        wizard.action_preview()
        with patch.object(type(self.env['res.users']), '_action_reset_password',
                          side_effect=UserError('Synthetic mail server refused.')):
            result = wizard.action_apply()
        self.assertEqual(result['params']['type'], 'warning')
        self.assertIn('Synthetic mail server refused.', result['params']['message'])
        self.assertTrue(wizard.target_user_id.jakh_access_managed)
