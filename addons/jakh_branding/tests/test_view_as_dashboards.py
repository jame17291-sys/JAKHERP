"""Every View-as position shows its data on its dashboard (R44, 18 November 2026).

On the public demo the work belongs to named fictional colleagues (staff.<designation>, R43), so View as
opens the designation's recorded colleague; the switched session opens on that account's own default
company and forgets the previous account's portal card counts; a demonstration database's dashboard opens
on the last twelve months. The demo phase's helpers (scripts/demo_view_as_dashboards.py) run here on
synthetic records; the whole phase runs in the release's demo phase on the copy of the live data.
"""
import os
import importlib
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

from odoo import Command
from odoo.http.session import session_store
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from ..models.view_as import COLLEAGUES_PARAMETER, DEMONSTRATION_PARAMETER

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')


def phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_view_as_dashboards')


@tagged('post_install', '-at_install', 'jakh')
class TestViewAsDashboards(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other = cls.env['res.company'].create({'name': 'QA Sandstone Fit-Out (other company)'})
        cls.admin_user = new_test_user(cls.env, login='qa.dash.admin', password='qa.dash.admin.pass',
                                       groups='base.group_system,jakh_core.group_manager',
                                       context={'no_reset_password': True, 'mail_create_nolog': True},
                                       company_id=cls.other.id, company_ids=[Command.set([cls.other.id, cls.company.id])])
        cls.preset = cls.env.ref('jakh_core.access_preset_cfo')
        cls.colleague = cls.account('Sara Haddad', 'staff.cfo', cls.preset)
        cls.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)

    @classmethod
    def account(cls, name, login, preset, company=None):
        company = company or cls.company
        setup = cls.env['jakh.access.setup'].create({
            'name': name, 'login': login, 'email': False, 'designation': preset.name, 'preset_id': preset.id,
            'project_scope': 'company', 'company_ids': [Command.set(company.ids)], 'company_id': company.id,
            'lang': 'en_US', 'reason': 'Synthetic named demo colleague'})
        setup.action_preview()
        setup.action_apply()
        return setup.target_user_id

    def record(self, **colleagues):
        self.env['ir.config_parameter'].sudo().set_str(COLLEAGUES_PARAMETER, json.dumps(colleagues))

    def server_session(self):
        return session_store().get(self.opener.cookies['session_id'], keep_sid=True)

    def bump(self, preset):
        """A designation change (its access settings rewritten) raises its version, as in Users & Access."""
        version = preset.version
        preset.sudo().write({'scope_default': preset.scope_default})
        self.assertEqual(preset.version, version + 1)

    def test_view_as_opens_the_named_colleague_on_its_own_company_and_back(self):
        self.record(cfo=self.colleague.id)
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        self.assertEqual(ViewAs._prepared_user(self.preset), self.colleague)
        self.authenticate('qa.dash.admin', 'qa.dash.admin.pass')
        self.opener.cookies.set('cids', str(self.other.id), domain=urlparse(self.base_url()).hostname, path='/')
        # The administrator's portal card counts are cached in the session.
        self.make_jsonrpc_request('/my/counters', {'counters': {'jakh_project_count': 'service_category'}})
        self.assertIn('jakh_project_count', self.server_session().get('portal_counters', {}))
        self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'cfo'})
        info = self.make_jsonrpc_request('/web/session/get_session_info')
        self.assertEqual(info['uid'], self.colleague.id, 'View as opens the named colleague')
        self.assertEqual((info['jakh_view_as']['active'], info['jakh_view_as']['preset']), (True, 'Chief Financial Officer (CFO)'))
        self.assertEqual(self.opener.cookies.get('cids'), str(self.company.id), "the colleague's own default company")
        self.assertNotIn('portal_counters', self.server_session(), "the administrator's card counts are not the colleague's")
        self.assertFalse(self.env['res.users'].search_count([('login', '=', 'view-as.cfo')]), 'no View-as account is made')
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count(
            [('operation', '=', 'view_as.start'), ('resource_model', '=', 'res.users'), ('resource_id', '=', self.colleague.id)]))
        self.make_jsonrpc_request('/jakh/view_as/return')
        self.assertEqual(self.make_jsonrpc_request('/web/session/get_session_info')['uid'], self.admin_user.id)
        self.assertEqual(self.opener.cookies.get('cids'), str(self.other.id), "the administrator's own companies again")

    def test_the_banner_names_the_designation_in_the_viewed_persons_language(self):
        # On an Arabic page the banner named the designation in English (R44, the owner's Arabic standard).
        self.env['res.lang']._activate_lang('ar_001')
        self.preset.with_context(lang='ar_001').name = 'المدير المالي'
        self.record(cfo=self.colleague.id)
        self.authenticate('qa.dash.admin', 'qa.dash.admin.pass')
        self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'cfo'})
        self.assertEqual(self.make_jsonrpc_request('/web/session/get_session_info')['jakh_view_as']['preset'], self.preset.with_context(lang=self.colleague.lang).name)
        self.colleague.lang = 'ar_001'   # the persona's language switched, as the language button does
        self.assertEqual(self.make_jsonrpc_request('/web/session/get_session_info')['jakh_view_as']['preset'], 'المدير المالي')
        self.colleague.lang = 'en_US'
        self.make_jsonrpc_request('/jakh/view_as/return', {})

    def test_only_a_plain_colleague_account_is_opened(self):
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        director = self.env.ref('jakh_core.access_preset_director')
        cases = {'email': self.account('Khalid Al Mansoori', 'staff.director', director),
                 'login': self.account('Khalid Al Mansoori 2', 'other.director', director)}
        cases['email'].partner_id.email = 'khalid@example.com'
        for reason, account in cases.items():
            with self.subTest(reason=reason):
                self.record(director=account.id)
                self.assertFalse(ViewAs._colleague(director))
                self.assertEqual(ViewAs._demonstration_user(director).login, 'view-as.director', 'the View-as account instead')
        self.record(director=self.colleague.id)
        self.assertFalse(ViewAs._colleague(director), 'another designation')
        self.record(cfo=self.colleague.id)
        self.colleague.sudo().password = 'qa.colleague.pass'
        self.env.flush_all()
        self.assertFalse(ViewAs._colleague(self.preset), 'an account that can sign in by itself is never opened')
        for value in ('not json', '[1]', json.dumps({'cfo': str(self.colleague.id)}), json.dumps({'cfo': True})):
            with self.subTest(value=value):
                self.env['ir.config_parameter'].sudo().set_str(COLLEAGUES_PARAMETER, value)
                self.assertFalse(ViewAs._colleague(self.preset))

    def test_a_changed_designation_refreshes_the_colleague_and_keeps_its_name(self):
        self.record(cfo=self.colleague.id)
        self.bump(self.preset)
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        self.assertFalse(ViewAs._prepared_user(self.preset), 'not prepared for demo visitors until refreshed')
        opened = ViewAs.with_company(self.other)._demonstration_user(self.preset)
        self.assertEqual(opened, self.colleague)
        self.assertEqual((opened.name, opened.login, opened.jakh_access_preset_version), ('Sara Haddad', 'staff.cfo', self.preset.version))
        self.assertEqual(opened.company_id, self.company, 'the default company stays where the demonstration data is')
        self.assertFalse(opened.jakh_view_as_demo)

    def test_a_refreshed_view_as_account_keeps_its_default_company(self):
        planner = self.env.ref('jakh_core.access_preset_planner')
        ViewAs = self.env['jakh.view.as'].with_user(self.admin_user)
        persona = ViewAs.with_company(self.company)._demonstration_user(planner)
        self.assertEqual(persona.company_id, self.company)
        self.bump(planner)
        refreshed = ViewAs.with_company(self.other)._demonstration_user(planner)
        self.assertEqual(refreshed, persona)
        self.assertEqual(refreshed.company_id, self.company, 'refreshed from the other company, the default company stays')

    def test_a_demonstration_database_opens_on_the_last_twelve_months(self):
        Dashboard = self.env['jakh.dashboard'].with_user(self.colleague)
        self.assertEqual(Dashboard._jakh_default_period(), 'twelve_months')
        self.assertEqual(Dashboard.get_data()['role_centre']['period']['key'], 'twelve_months')
        self.assertEqual(Dashboard.get_data(period='month')['role_centre']['period']['key'], 'month')
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, False)
        self.assertEqual(Dashboard.get_data()['role_centre']['period']['key'], 'month')

    def test_demo_phase_helpers(self):
        F = phase()
        self.assertEqual(F.colleague_for(self.env, self.preset), self.colleague)
        self.assertFalse(F.colleague_for(self.env, self.env.ref('jakh_core.access_preset_director')))
        vendor = self.env['res.partner'].create({'name': 'QA Gulf Building Supplies Trading', 'company_id': self.company.id})
        product = self.env['product.product'].create({'name': 'QA W01 window', 'type': 'consu', 'company_id': self.company.id})
        order = self.env['purchase.order'].create({'partner_id': vendor.id, 'company_id': self.company.id, 'order_line': [
            Command.create({'product_id': product.id, 'name': '[SHOW-W01] W01 double-glazed windows', 'product_qty': 7, 'price_unit': 1200}),
            Command.create({'product_id': product.id, 'name': 'Sealant [SHOW-X] kept inside a text', 'product_qty': 1, 'price_unit': 10})]})
        cleared = F.order_lines(self.env, self.company)
        self.assertEqual(order.order_line.mapped('name'), ['W01 double-glazed windows', 'Sealant [SHOW-X] kept inside a text'])
        self.assertEqual(len(cleared['purchase.order.line']), 1)
        persona = self.env['jakh.view.as'].with_user(self.admin_user).with_company(self.other)._demonstration_user(
            self.env['jakh.access.preset'].search([('code', '=', 'planner')]))
        self.assertEqual(persona.company_id, self.other)
        self.assertEqual(F.personas_company(self.env, self.company), [persona.login])
        persona.invalidate_recordset(['company_id'])
        self.assertEqual(persona.company_id, self.company)
        self.assertEqual(sorted(persona.company_ids.ids), sorted([self.other.id, self.company.id]), 'its companies are unchanged')
        counted = F.figures({'role_centre': {'family': 'finance_exec', 'period': {'key': 'twelve_months'},
                                             'kpis': [{'value': 0}, {'value': 12.5}], 'gauges': [{'value': None}],
                                             'chart': {'series': [{'points': [{'value': 0}, {'value': 3}]}]},
                                             'reminders': [{'count': 0}]}, 'cards': [{'count': 2}], 'portfolio': []})
        self.assertEqual((counted['kpis'], counted['gauges'], counted['chart_points'], counted['reminders'], counted['cards']), (1, 0, 1, 0, 1))
        self.assertTrue(F.shown(counted))
        self.assertFalse(F.shown(dict(counted, kpis=0)))
        self.assertFalse(F.shown(dict(counted, chart_points=0)))
        self.assertFalse(F.shown(F.figures({'role_centre': False, 'cards': []})))
