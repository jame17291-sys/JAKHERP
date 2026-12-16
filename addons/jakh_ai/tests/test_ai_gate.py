"""Who gets AI review and in which mode; View As counts against the lead; the SDK is optional."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_branding.models.demo_access import DEMO_ACCOUNTS_PARAMETER
from odoo.addons.jakh_mcp.access import SUBSCRIPTION_STATUS, access_state, entitlement

from .. import access as A
from .common import CONTEXT, AiCase

SDK = 'odoo.addons.jakh_ai.access.sdk_available'


@tagged('post_install', '-at_install', 'jakh')
class TestAiGate(AiCase):
    def state(self, user, company=None, origin=None):
        return A.ai_state(self.env, user, company or self.company, origin)

    def test_off_by_default_and_the_mcp_switch_is_independent(self):
        self.parameters.set_bool(A.ENABLED, False)
        self.assertEqual(self.state(self.manager), ('off', 'switched_off'))
        self.parameters.set_bool(A.ENABLED, True)
        # AI connections are switched off in setUp; AI review only shares their entitlement.
        self.assertEqual(access_state(self.env, self.manager), (False, 'disabled'))
        self.assertEqual(entitlement(self.env, self.manager), (True, 'subscription'))
        self.assertEqual(self.state(self.manager)[0], 'checks_only')

    def test_portal_inactive_subscription_company_and_designation(self):
        self.assertEqual(self.state(self.portal), ('off', 'not_internal'))
        self.parameters.set_str(SUBSCRIPTION_STATUS, 'inactive')
        self.assertEqual(self.state(self.manager), ('off', 'subscription_inactive'))
        self.parameters.set_str(SUBSCRIPTION_STATUS, 'active')
        self.company.jakh_ai_enabled = False
        self.assertEqual(self.state(self.manager), ('off', 'company_off'))
        self.company.jakh_ai_enabled = True
        self.parameters.set_str(A.DESIGNATIONS, 'cfo')
        self.assertEqual(self.state(self.manager), ('off', 'designation'))
        self.parameters.set_str(A.DESIGNATIONS, '')

    def test_demo_leads_with_valid_and_expired_access(self):
        self.demo_on()
        lead = new_test_user(self.env, login='qa.ai.lead', groups='base.group_user', context=CONTEXT)
        lead.sudo().write({'jakh_demo_lead': True, 'jakh_demo_expires_at': fields.Datetime.now() + timedelta(days=2)})
        self.assertEqual(entitlement(self.env, lead), (True, 'demo'))
        # The demo in checks-only mode (no key): the lead gets the checks and is not asked to accept the notice.
        self.assertEqual(self.state(lead), ('checks_only', 'provider_off'))
        lead.sudo().jakh_demo_expires_at = fields.Datetime.now() - timedelta(days=1)
        self.assertEqual(self.state(lead), ('off', 'demo_access_required'))
        self.assertEqual(self.state(self.manager), ('off', 'demo_access_required'))

    def test_consent_provider_sdk_daily_limit_and_budget(self):
        # While the AI part cannot run, nothing is sent: nobody is asked to accept the notice.
        self.assertEqual(self.state(self.manager), ('checks_only', 'provider_off'), 'No key yet')
        self.set_key()
        with patch(SDK, return_value=False):
            self.assertEqual(self.state(self.manager), ('checks_only', 'provider_off'), 'SDK not installed')
        with patch(SDK, return_value=True):
            self.parameters.set_str(A.PROVIDER, 'off')
            self.assertEqual(self.state(self.manager), ('checks_only', 'provider_off'), 'Provider off')
            self.parameters.set_str(A.PROVIDER, 'anthropic')
            self.assertEqual(self.state(self.manager), ('checks_only', 'consent_required'), 'The AI part can run: notice first')
            self.consent(self.manager)
            self.assertEqual(self.state(self.manager), ('full', ''))
            self.parameters.set_int(A.DAILY_LIMIT, 1)
            Review = self.env['jakh.ai.review'].sudo()
            review = Review.create({'user_id': self.manager.id, 'origin_user_id': self.manager.id, 'company_id': self.company.id,
                                    'state': 'done'})
            self.assertEqual(self.state(self.manager), ('checks_only', 'daily_limit'))
            review.cached = True
            self.assertEqual(self.state(self.manager), ('full', ''), 'Cached answers do not count')
            review.write({'cached': False, 'state': 'checks_only'})
            self.assertEqual(self.state(self.manager), ('full', ''), 'Checks-only reviews do not count')
            self.parameters.set_int(A.DAILY_LIMIT, 10)
            self.parameters.set_int(A.MONTHLY_TOKENS, 1000)
            Review.create({'user_id': self.admin.id, 'origin_user_id': self.admin.id, 'company_id': self.company.id,
                           'state': 'done', 'input_tokens': 900, 'output_tokens': 200})
            self.assertEqual(self.state(self.manager), ('checks_only', 'budget'))
            self.parameters.set_int(A.MONTHLY_TOKENS, 0)
            self.assertEqual(self.state(self.manager), ('full', ''), 'A budget of 0 means no budget')

    def test_conservative_defaults(self):
        settings = A.params(self.env)
        self.assertEqual((A.DEFAULTS[A.DAILY_LIMIT], A.DEFAULTS[A.PROVIDER], A.DEFAULTS[A.MODEL]), (10, 'off', 'claude-opus-5-5'))
        self.assertGreater(A.DEFAULTS[A.MONTHLY_TOKENS], 0)
        self.assertIn(settings['geo'], ('global', 'us'))

    def test_view_as_uses_the_lead_for_entitlement_caps_and_consent(self):
        self.demo_on()
        lead = new_test_user(self.env, login='qa.ai.viewer', groups='base.group_user', context=CONTEXT)
        lead.sudo().write({'jakh_demo_lead': True, 'jakh_demo_expires_at': fields.Datetime.now() + timedelta(days=2)})
        demo = new_test_user(self.env, login='view-as.qa-ai', groups='jakh_core.group_manager', context=CONTEXT)
        request = SimpleNamespace(session={'jakh_view_as': {'origin_uid': lead.id, 'demo_uid': demo.id, 'lead': True}})
        origin = A.origin_user(self.env(user=demo), request)
        self.assertEqual(origin, lead)
        # The shared demonstration user is not a lead: on its own it would be refused.
        self.assertEqual(self.state(demo), ('off', 'demo_access_required'))
        self.assertEqual(self.state(demo, origin=origin), ('checks_only', 'provider_off'))
        self.set_key()
        with patch(SDK, return_value=True):
            self.assertEqual(self.state(demo, origin=origin), ('checks_only', 'consent_required'))
            self.consent(lead)
            self.assertEqual(self.state(demo, origin=origin), ('full', ''))
            self.parameters.set_int(A.DAILY_LIMIT, 1)
            self.env['jakh.ai.review'].sudo().create({'user_id': demo.id, 'origin_user_id': lead.id, 'company_id': self.company.id,
                                                      'state': 'done'})
            self.assertEqual(self.state(demo, origin=origin), ('checks_only', 'daily_limit'), 'The cap counts against the lead')
            other = new_test_user(self.env, login='qa.ai.viewer2', groups='base.group_user', context=CONTEXT)
            other.sudo().write({'jakh_demo_lead': True, 'jakh_demo_expires_at': fields.Datetime.now() + timedelta(days=2)})
            self.consent(other)
            self.assertEqual(self.state(demo, origin=other), ('full', ''), 'Another lead on the same demo user has their own cap')
        # A session that is not the View As user keeps its own identity.
        stale = SimpleNamespace(session={'jakh_view_as': {'origin_uid': lead.id, 'demo_uid': demo.id + 999}})
        self.assertEqual(A.origin_user(self.env(user=demo), stale), demo)

    def test_disclosure_consent_is_recorded_and_audited(self):
        Review = self.env['jakh.ai.review'].with_user(self.manager)
        self.set_key()
        with patch(SDK, return_value=True):
            ui = Review.ui_state()
            self.assertTrue(ui['consent_required'])
            self.assertIn('Anthropic', ui['disclosure']['text'])
            self.assertNotIn('train', ui['disclosure']['text'].lower(), 'Nothing about Anthropic\'s training policy')
            with self.assertRaises(Exception):
                Review.accept_disclosure('1999-01-01')
            ui = Review.accept_disclosure(A.DISCLOSURE_VERSION)
            self.assertFalse(ui['consent_required'])
        event = self.env['jakh.audit.event'].sudo().search([('operation', '=', 'ai.consent'), ('actor_id', '=', self.manager.id)])
        self.assertEqual(len(event), 1)

    def test_checks_only_never_asks_for_the_notice_and_sends_nothing(self):
        """Checks-only mode (switch on, provider off, no key): the demo's first step. The panel shows the
        checks with the honest reason and never the Anthropic notice; nothing is queued for the AI."""
        self.demo_on()
        lead = new_test_user(self.env, login='qa.ai.checks', groups='jakh_core.group_manager', context=CONTEXT,
                             company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        lead.sudo().write({'jakh_demo_lead': True, 'jakh_demo_expires_at': fields.Datetime.now() + timedelta(days=2)})
        self.parameters.set_str(A.PROVIDER, 'off')
        for sdk in (False, True):
            with patch(SDK, return_value=sdk):
                ui = self.env['jakh.ai.review'].with_user(lead).ui_state()
                self.assertEqual((ui['mode'], ui['reason']), ('checks_only', 'provider_off'))
                self.assertFalse(ui['consent_required'], 'No notice while nothing is sent')
                self.assertIn('no data left the system', ui['reason_text'])
        result = self.env['jakh.ai.review'].with_user(lead).request_review(self.form_screen(self.project))
        self.assertEqual((result['state'], result['finished']), ('checks_only', True))
        self.assertIn('no data left the system', result['reason_text'])
        review = self.env['jakh.ai.review'].sudo().browse(result['review_id'])
        self.assertEqual((review.state, review.error_code, review.model_name), ('checks_only', 'provider_off', ''))
        self.assertFalse(review._content().pack, 'No pack is kept for an AI call that will not happen')
        self.assertFalse(lead.sudo().jakh_ai_consent_version, 'Nothing was accepted on the lead\'s behalf')

    def test_demo_administrators_see_the_checks_only(self):
        """On the demo, the owner's administrator accounts see JAKH's fixed checks too (owner decision,
        15 December 2026), but only while the AI part cannot run; AI connections stay for leads."""
        self.demo_on()
        self.parameters.set_str(A.PROVIDER, 'off')
        self.assertEqual(entitlement(self.env, self.admin), (False, 'demo_access_required'), 'AI connections: unchanged')
        with patch.object(A, 'ai_part_ready', return_value=False) as readiness:
            self.assertEqual(self.state(self.admin), ('checks_only', 'provider_off'))
            readiness.assert_called_once()
        self.assertEqual(self.state(self.manager), ('off', 'demo_access_required'), 'Other accounts: unchanged')
        Review = self.env['jakh.ai.review'].with_user(self.admin)
        ui = Review.ui_state()
        self.assertEqual((ui['mode'], ui['reason'], ui['consent_required']), ('checks_only', 'provider_off', False))
        result = Review.request_review(self.form_screen(self.project))
        self.assertEqual((result['state'], result['finished']), ('checks_only', True))
        review = self.env['jakh.ai.review'].sudo().browse(result['review_id'])
        self.assertEqual((review.state, review.error_code, review.origin_user_id), ('checks_only', 'provider_off', self.admin))
        self.assertFalse(review._content().pack, 'Nothing is kept for an AI call')
        # The company switch and a designation list still apply to administrators.
        self.company.jakh_ai_enabled = False
        self.assertEqual(self.state(self.admin), ('off', 'company_off'))
        self.company.jakh_ai_enabled = True
        # In View As the administrator who started it is the person; the designation viewed must be allowed.
        demo = new_test_user(self.env, login='view-as.qa-ai-admin', groups='jakh_core.group_manager', context=CONTEXT)
        self.assertEqual(self.state(demo, origin=self.admin), ('checks_only', 'provider_off'))
        self.parameters.set_str(A.DESIGNATIONS, 'cfo')
        self.assertEqual(self.state(demo, origin=self.admin), ('off', 'designation'))
        self.parameters.set_str(A.DESIGNATIONS, '')
        # Once the AI part can run, the demo's AI review is again for leads with valid demo access only.
        self.set_key()
        with patch(SDK, return_value=True):
            self.parameters.set_str(A.PROVIDER, 'anthropic')
            self.assertEqual(self.state(self.admin), ('off', 'demo_access_required'))
            with self.assertRaises(AccessError):
                Review.request_review(self.form_screen(self.project))
            self.parameters.set_str(A.PROVIDER, 'off')
            self.assertEqual(self.state(self.admin), ('checks_only', 'provider_off'))
        self.parameters.set_bool(A.ENABLED, False)
        self.assertEqual(self.state(self.admin), ('off', 'switched_off'))

    def test_request_review_refuses_people_without_access(self):
        self.parameters.set_bool(A.ENABLED, False)
        with self.assertRaises(AccessError):
            self.env['jakh.ai.review'].with_user(self.manager).request_review(self.form_screen(self.project))
