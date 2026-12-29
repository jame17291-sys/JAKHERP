"""View as: demonstration databases only, administrators only, audited both ways."""
import re
import time

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import JsonRpcException, new_test_user

from ..models.view_as import DEMONSTRATION_PARAMETER


@tagged('post_install', '-at_install', 'jakh')
class TestViewAs(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.admin_user = new_test_user(cls.env, login='qa.viewas.admin', password='qa.viewas.admin.pass',
                                       groups='base.group_system,jakh_core.group_manager', context=context,
                                       company_id=cls.env.company.id, company_ids=[Command.set(cls.env.company.ids)])
        cls.staff = new_test_user(cls.env, login='qa.viewas.staff', password='qa.viewas.staff.pass',
                                  groups='base.group_user', context=context)

    def session_info(self):
        return self.make_jsonrpc_request('/web/session/get_session_info')

    def events(self, operation):
        return self.env['jakh.audit.event'].sudo().search_count([('operation', '=', operation)])

    def test_off_unless_enabled_and_never_for_staff(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, False)
        self.assertFalse(self.env['jakh.view.as'].with_user(self.admin_user).get_options()['enabled'])
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass')
        self.assertFalse(self.session_info()['jakh_view_as']['enabled'])
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'cfo'})
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        self.authenticate('qa.viewas.staff', 'qa.viewas.staff.pass')
        self.assertFalse(self.session_info()['jakh_view_as']['enabled'])
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'cfo'})
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request('/jakh/view_as/return')

    def test_admin_switches_into_the_designation_and_back_with_an_audit_trail(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass')
        self.assertTrue(self.session_info()['jakh_view_as']['enabled'])
        started = self.events('view_as.start')
        self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'cfo'})
        demo = self.env['res.users'].search([('login', '=', 'view-as.cfo')])
        self.assertTrue(demo.jakh_view_as_demo)
        self.assertEqual(demo.jakh_access_preset_id, self.env.ref('jakh_core.access_preset_cfo'))
        self.assertTrue(demo.has_group('jakh_core.group_finance'))
        self.assertFalse(demo.has_group('base.group_system'))
        info = self.session_info()
        self.assertEqual(info['uid'], demo.id)
        self.assertEqual((info['jakh_view_as']['active'], info['jakh_view_as']['preset']), (True, ('المدير المالي' if demo.lang == 'ar_001' else 'Chief Financial Officer (CFO)')))
        self.assertEqual(self.events('view_as.start'), started + 1)
        with self.assertRaises(JsonRpcException, msg='A demonstration user cannot switch again'):
            self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'director'})
        self.make_jsonrpc_request('/jakh/view_as/return')
        info = self.session_info()
        self.assertEqual(info['uid'], self.admin_user.id)
        self.assertFalse(info['jakh_view_as']['active'])
        self.assertEqual(self.env['jakh.audit.event'].sudo().search(
            [('operation', '=', 'view_as.return')], order='id desc', limit=1).actor_id, self.admin_user)
        # The same demonstration user is reused, never duplicated.
        self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'cfo'})
        self.assertEqual(self.env['res.users'].search_count([('login', '=', 'view-as.cfo')]), 1)

    def test_a_real_account_with_the_reserved_login_is_never_used(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        new_test_user(self.env, login='view-as.director', groups='base.group_user')
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass')
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'director'})
        self.assertEqual(self.session_info()['uid'], self.admin_user.id)

    def test_portal_personas_switch_to_the_portal_and_back(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        self.assertNotIn('portal.client', [option['code'] for option in ViewAs.get_options()['presets']])
        client = self.env['res.partner'].create({'name': 'QA portal client contact'})
        persona = ViewAs._prepare_portal_persona('portal.client', client)
        self.assertEqual((persona.share, persona.jakh_view_as_demo, persona.partner_id), (True, True, client))
        self.assertFalse(persona.has_group('base.group_user'))
        self.assertEqual(ViewAs._prepare_portal_persona('portal.client', client), persona, 'reused, never duplicated')
        self.assertIn('portal.client', [option['code'] for option in ViewAs.get_options()['presets']])
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass')
        result = self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'portal.client'})
        self.assertEqual(result['redirect'], '/my/jakh/projects')
        self.assertEqual(self.session_info()['uid'], persona.id)
        page = self.url_open('/my')  # every portal page carries the way back
        self.assertEqual(page.status_code, 200)
        self.assertIn('/jakh/view_as/return/portal', page.text)
        # The banner's own form token, as the browser posts it (the switch rotated the session).
        token = re.search(r'action="/jakh/view_as/return/portal".*?name="csrf_token" value="([^"]+)"', page.text, re.S).group(1)
        back = self.url_open('/jakh/view_as/return/portal', data={'csrf_token': token}, allow_redirects=False)
        self.assertEqual(back.status_code, 303)
        self.assertEqual(self.session_info()['uid'], self.admin_user.id)

    def test_supplier_persona_has_portal_rights_only_and_lands_on_supply(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        supplier = self.env['res.partner'].create({'name': 'QA supplier demonstration contact'})
        persona = ViewAs._prepare_portal_persona('portal.supplier', supplier)
        self.assertTrue(persona.share)
        self.assertTrue(persona.has_group('base.group_portal'))
        self.assertFalse(persona.has_group('base.group_user'))
        self.assertFalse(persona.has_group('jakh_core.group_platform_owner'))
        self.assertEqual(ViewAs._portal_labels()['portal.supplier'], 'بوابة المورد' if self.env.lang == 'ar_001' else 'Supplier portal')
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass')
        result = self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'portal.supplier'})
        self.assertEqual(result['redirect'], '/my/jakh/supply')
        self.assertEqual(self.session_info()['uid'], persona.id)

    def test_consultant_persona_lands_on_my_court_without_the_admin_identity_check(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        engineer = self.env['res.partner'].create({'name': 'QA resident engineer'})
        persona = ViewAs._prepare_portal_persona('portal.consultant', engineer)
        self.assertEqual((persona.share, persona.login), (True, 'view-as.portal-consultant'))
        labels = {option['code']: option['name'] for option in ViewAs.get_options()['presets']}
        self.assertEqual(labels['portal.consultant'], 'بوابة الاستشاري' if self.env.lang == 'ar_001' else 'Consultant portal')
        self.assertEqual(ViewAs._portal_labels()['portal.client'], 'بوابة المالك (العميل)' if self.env.lang == 'ar_001' else 'Owner (client) portal')
        # The administrator passed an identity check moments ago; the persona must not inherit it.
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass', session_extra={'identity-check-last': time.time()})
        self.assertIn('identity-check-last', self.url_open('/my').session)
        result = self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'portal.consultant'})
        self.assertEqual(result['redirect'], '/my/jakh/court')
        page = self.url_open('/my')
        self.assertEqual(self.session_info()['uid'], persona.id)
        self.assertNotIn('identity-check-last', page.session)

    def test_the_banner_names_the_persona_in_the_page_language(self):
        """The label stored at the switch is in the administrator's language; the banner is not."""
        self.env['res.lang']._activate_lang('ar_001')
        ViewAs = self.env['jakh.view.as']
        viewing = {'portal_code': 'portal.client', 'preset': 'stored in the administrator language'}
        self.assertEqual(ViewAs.with_context(lang='en_US')._viewing_label(viewing), 'Owner (client) portal')
        arabic = ViewAs.with_context(lang='ar_001')._viewing_label(viewing)
        self.assertNotIn('Owner', arabic)
        self.assertNotEqual(arabic, viewing['preset'])
        self.assertEqual(ViewAs._viewing_label({'preset': 'Site engineer'}), 'Site engineer', 'Internal personas keep their name')

    def test_portal_persona_never_takes_over_a_real_account(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        new_test_user(self.env, login='view-as.portal-subcontractor', groups='base.group_portal')
        partner = self.env['res.partner'].create({'name': 'QA subcontractor contact'})
        with self.assertRaises(UserError):
            self.env['jakh.view.as'].with_user(self.admin_user)._prepare_portal_persona('portal.subcontractor', partner)
        self.authenticate('qa.viewas.admin', 'qa.viewas.admin.pass')
        with self.assertRaises(JsonRpcException):
            self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'portal.subcontractor'})
