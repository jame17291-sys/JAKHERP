"""HC-09/10. Separate the illustrative examples from recorded evidence and optional reviews."""
import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import HealthCase, flags, passes


@tagged('post_install', '-at_install', 'jakh')
class TestHealthSummary(HealthCase):
    def sample(self):
        with self.checks(A1=passes, C1=flags('res.company', self.company.id, facts={'secret': 'private fact'})):
            return self.run_now().with_user(self.manager)

    def test_examples_require_demo_and_matching_company(self):
        params = self.env['ir.config_parameter'].sudo()
        guide = self.env['jakh.health.guide'].with_user(self.manager)
        runs = self.env['jakh.health.run']
        before = runs.search_count([])
        key = 'jakh.sales_demo.manifest'
        marker = 'jakh_branding.demonstration_database'
        manifest = {'scenario': 'jakh-sales-demo-v3', 'company_id': self.company.id}
        params.set_str(key, json.dumps(manifest))
        params.set_bool(marker, False)
        self.assertFalse(guide._examples())
        params.set_bool(marker, True)
        for invalid in ('invalid', '[]', json.dumps(dict(manifest, company_id=self.other_company.id))):
            params.set_str(key, invalid)
            self.assertFalse(guide._examples())
        params.set_str(key, json.dumps(manifest))
        for user in (self.manager, self.admin, self.auditor):
            wizard = guide.with_user(user)
            action = runs.with_user(user).action_review_guide()
            self.assertFalse(wizard.has_access('create'))
            sample = wizard.browse(action['res_id']).read(['examples'])[0]['examples']
            self.assertIn('A4', sample)
            self.assertIn('B4', sample)
            for code in ('C4', 'D1', 'E3'):
                self.assertEqual(code in sample, user != self.admin)
        with self.assertRaises(AccessError):
            guide.with_user(self.plain)._examples()
        self.assertEqual(before, runs.search_count([]))

    def test_summary_uses_role_and_state(self):
        run = self.sample()
        for user in (self.manager, self.admin, self.auditor):
            record = run.with_user(user)
            visible = int(user != self.admin)
            self.assertEqual([n for label, n in record._visible_totals()], [1, visible, visible, visible, 0, 0])
            self.assertIn('(%d)' % visible, record.summary_text)
        for user in (self.other_manager, self.plain):
            with self.assertRaises(AccessError):
                run.with_user(user)._visible_totals()
        queued = run.browse(run.request_run()['run_id'])
        self.assertFalse(queued.summary_text)
        with self.assertRaises(UserError):
            queued._visible_totals()

    def test_review_is_aggregate_only(self):
        if 'jakh.ai.pack' not in self.env:
            self.skipTest('Requires optional AI Review')
        from odoo.addons.jakh_ai.models.collect import Refused
        run = self.sample()
        screen = dict(kind='window', model=run._name, view_type='form', res_id=run.id, title='private title',
                      facets=[{'label': 'private filter'}], context={'allowed_company_ids': self.company.ids})
        for user in (self.manager, self.admin, self.auditor):
            collector = self.env['jakh.ai.pack'].with_user(user)
            clean = collector._jakh_ai_screen(screen)
            holder = collector._jakh_ai_collect(clean)
            self.assertEqual(set(holder['pack']), {'related'})
            facts = holder['pack']['related']
            self.assertEqual(len(facts), 6)
            self.assertEqual(facts[1]['raw'], int(user != self.admin))
            self.assertEqual(len(holder['sent_index']), 6)
            self.assertFalse(clean['facets'])
            self.assertNotIn('private', json.dumps(holder))
            self.assertNotIn(self.company.name, json.dumps(holder, ensure_ascii=False))
            self.assertEqual(collector._jakh_ai_screen(dict(screen, view_type='list'))['family'], 'help')
        with self.assertRaises((AccessError, Refused)):
            self.env['jakh.ai.pack'].with_user(self.plain)._jakh_ai_collect(clean)
        with self.assertRaises(Refused):
            collector._jakh_ai_collect(dict(clean, res_id=0))

    def test_optional_summary_and_disabled_cache(self):
        if 'jakh.ai.review' not in self.env:
            self.skipTest('Requires optional AI Review')
        from odoo.addons.jakh_ai import access
        from odoo.addons.jakh_ai.lib import provider
        from odoo.addons.jakh_ai.tests.common import FakeClient, fake_message
        run = self.sample()
        screen = dict(kind='window', model=run._name, view_type='form', res_id=run.id,
                      context={'allowed_company_ids': self.company.ids})
        reviews = self.env['jakh.ai.review'].with_user(self.manager)
        settings = access.params(self.env)
        text = 'راجع الملاحظات.' if self.env.lang == 'ar_001' else 'Review the findings.'
        answer = dict(verdict='proceed_with_checks', headline=text, summary=[text], findings=[],
                      more_findings_count=0, unknowns=[])
        fake = FakeClient(fake_message(json.dumps(answer)))
        stub = provider.AnthropicProvider('offline', client_factory=lambda: fake)
        with patch.object(access, 'ai_state', return_value=('full', '')), \
                patch.object(access, 'params', return_value=dict(settings, provider='anthropic')), \
                patch.object(access, 'api_key', return_value='offline'), \
                patch.object(provider, 'sdk_available', return_value=True), \
                patch.object(type(reviews), '_jakh_ai_provider', return_value=stub):
            queued = reviews.request_review(screen)
            self.assertEqual(queued['state'], 'queued')
            claim = reviews.sudo()._jakh_ai_claim_next()
            self.assertEqual(claim.id, queued['review_id'])
            self.assertEqual(set(claim._content().screen),
                             {'key', 'title', 'purpose', 'decides', 'view_type', 'today', 'tz'})
            claim._jakh_ai_process()
            result = reviews.review_status(claim.id)
            self.assertEqual(result['state'], 'done')
            self.assertEqual(result['result']['summary'], [text])
            self.assertEqual(len(fake.calls), 1)
        with patch.object(access, 'ai_state', return_value=('checks_only', 'provider_off')), \
                patch.object(type(reviews), '_jakh_ai_provider') as external:
            local = reviews.request_review(screen)
            self.assertEqual(local['state'], 'checks_only')
            self.assertFalse(local['result'])
            self.assertEqual(len(local['glance']['lines']), 6)
            external.assert_not_called()
