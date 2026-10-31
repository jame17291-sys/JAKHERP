"""request_review writes nothing; the runner, the provider request shape, the cache, the audit and the key."""
from datetime import timedelta
import json
import os
import tempfile
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .. import access as A
from ..lib import prompts as P
from ..lib.provider import AnthropicProvider, FALLBACK_BETA, MAX_TOKENS
from ..lib.registry import FAMILIES
from ..models.review import AUDIT_KEYS, AiReview
from .common import FAKE_KEY, AiCase, FakeBlock, FakeClient, fake_message

SDK_ACCESS = 'odoo.addons.jakh_ai.access.sdk_available'
SDK_PROVIDER = 'odoo.addons.jakh_ai.lib.provider.sdk_available'


def answer(findings=None, verdict='proceed_with_checks', headline='You can go ahead after the checks below.'):
    return {'verdict': verdict, 'headline': headline, 'summary': ['A claim on the project.'], 'findings': findings or [],
            'more_findings_count': 0, 'unknowns': []}


@tagged('post_install', '-at_install', 'jakh')
class TestAiReviewFlow(AiCase):
    def setUp(self):
        super().setUp()
        self.consent(self.manager, self.technical, self.admin)
        self.set_key()
        for target in (SDK_ACCESS, SDK_PROVIDER):
            patcher = patch(target, return_value=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.trigger = patch.object(type(self.env['ir.cron']), '_trigger', autospec=True)
        self.trigger.start()
        self.addCleanup(self.trigger.stop)

    def provide(self, message):
        client = FakeClient(message)
        patcher = patch.object(AiReview, '_jakh_ai_provider', lambda review, key: AnthropicProvider(key, client_factory=lambda: client))
        patcher.start()
        self.addCleanup(patcher.stop)
        return client

    def review(self, record, user=None, **kwargs):
        return self.env['jakh.ai.review'].with_user(user or self.manager).request_review(self.form_screen(record), **kwargs)

    def run_queue(self, review_id):
        review = self.env['jakh.ai.review'].browse(review_id)
        claimed = self.env['jakh.ai.review']._jakh_ai_claim_next()
        self.assertEqual(claimed, review.sudo())
        claimed._jakh_ai_process()
        return self.env['jakh.ai.review'].with_user(review.user_id).review_status(review_id)

    # ------------------------------------------------------------ no writes

    def test_request_review_writes_no_business_data(self):
        claim = self.claim(note='Delay notice draft')
        event = self.env['jakh.change.event'].with_user(self.manager).create({
            'title': 'QA AI extra membrane', 'project_id': self.project.id, 'contract_id': self.contract.id, 'basis': 'claim',
            'scope': 'tbd', 'description': 'Engineer instruction', 'date': fields.Date.today() - timedelta(days=25)})
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({'contract_id': self.contract.id})
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': 4})
        records = [claim, event, certificate, self.wbs, self.project, self.contract]
        self.env.flush_all()
        before = {(record._name, record.id): record.write_date for record in records}
        reports = self.env['jakh.project.control.report'].sudo().search_count([])
        events = self.env['jakh.audit.event'].sudo().search([]).ids
        for record in records:
            result = self.review(record)
            self.assertIn(result['state'], ('queued', 'checks_only'), record._name)
        result = self.env['jakh.ai.review'].with_user(self.manager).request_review(self.list_screen('jakh.claim'))
        self.assertIn(result['state'], ('queued', 'checks_only'))
        for tag in ('jakh_approvals', 'jakh_dashboard'):
            screen = {'v': 1, 'kind': 'client', 'client_tag': tag, 'params': {}, 'context': {'allowed_company_ids': self.company.ids}}
            self.assertIn(self.env['jakh.ai.review'].with_user(self.manager).request_review(screen)['state'], ('queued', 'checks_only'))
        self.env.invalidate_all()
        for record in records:
            self.assertEqual(record.write_date, before[(record._name, record.id)], record._name)
        self.assertEqual(self.env['jakh.project.control.report'].sudo().search_count([]), reports, 'The CVR wizard is never created')
        new = self.env['jakh.audit.event'].sudo().search([('id', 'not in', events)])
        self.assertTrue(new)
        self.assertEqual({event.operation for event in new}, {'ai.review'})

    def test_certificate_dry_run_reports_what_approval_computes_without_writing(self):
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({'contract_id': self.contract.id})
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': 4})
        result = self.review(certificate)
        dry = next(check for check in result['checks'] if check['id'] == 'ipc.dry_run')
        self.assertEqual(dry['result'], 'clear')
        self.assertIn('600.00', json.dumps(dry['measured']), 'period gross 4 x 150')
        self.assertEqual(certificate.period_gross, 0, 'Nothing was written')
        certificate.line_ids.write({'cumulative_quantity': 12})
        result = self.review(certificate)
        dry = next(check for check in result['checks'] if check['id'] == 'ipc.dry_run')
        self.assertEqual((dry['result'], dry['severity']), ('hit', 'medium'), 'Approval will refuse a quantity above the contract')
        self.project.sudo().user_id = self.technical      # the technical office reads its own projects' measurements
        technical = self.review(certificate, user=self.technical)
        over = next(check for check in technical['checks'] if check['id'] == 'ipc.over_quantity')
        self.assertEqual(over['result'], 'hit', 'A role without prices still sees the quantity check')

    # ------------------------------------------------------------ runner and provider

    def test_runner_queued_running_done_with_pack_cleared_and_two_audit_events(self):
        claim = self.claim(awareness_date=fields.Date.today() - timedelta(days=24))
        queued = self.review(claim)
        self.assertEqual(queued['state'], 'queued')
        review = self.env['jakh.ai.review'].sudo().browse(queued['review_id'])
        content = review._content()
        index = content.index
        evidence = next(eid for eid, item in index.items() if item.get('field') == 'notice_due')
        finding = {'severity': 'critical', 'category': 'contractual', 'title': 'Notice due soon', 'evidence_ids': [evidence],
                   'check_ids': ['clm.time_bar'], 'why_it_matters': 'The notice period may lapse.', 'suggested_action': 'Give notice.',
                   'owner_role': 'commercial_manager', 'due_date': None, 'confidence': 'confirmed_by_data'}
        client = self.provide(fake_message(json.dumps(answer([finding], verdict='hold'))))
        with patch.object(type(self.env['res.users']), '_bus_send', autospec=True) as bus:
            status = self.run_queue(queued['review_id'])
        self.assertEqual(status['state'], 'done')
        self.assertEqual(status['result']['verdict'], 'hold')
        self.assertEqual(status['result']['findings'][0]['evidence'][0]['id'], evidence)
        self.assertTrue(status['result']['findings'][0]['finding_key'])
        review.invalidate_recordset()
        self.assertEqual((review.input_tokens, review.output_tokens, review.cache_read_tokens), (1200, 800, 5000))
        self.assertGreater(review.estimated_cost, 0)
        self.assertEqual(review.model_name, 'claude-opus-5-5')
        content.invalidate_recordset()
        self.assertFalse(content.pack or content.index or content.names or content.model_checks, 'The data sent is not kept')
        bus.assert_called_once()
        self.assertEqual(bus.call_args.args[1:], ('jakh_ai.review', {'review_id': review.id, 'state': 'done'}))
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.ai.review'), ('resource_id', '=', review.id)])
        self.assertEqual(sorted(events.mapped('operation')), ['ai.review', 'ai.review.finished'])
        self.assertEqual(set(events.mapped('actor_id')), {self.manager}, 'The runner records the person, not the cron user')
        self.assertEqual(len(client.calls), 1)

    def test_provider_request_shape(self):
        claim = self.claim()
        queued = self.review(claim)
        client = self.provide(fake_message(json.dumps(answer())))
        self.run_queue(queued['review_id'])
        kwargs = client.calls[0]
        self.assertEqual(kwargs['model'], 'claude-opus-5-5')
        self.assertEqual(kwargs['max_tokens'], MAX_TOKENS)
        for forbidden in ('temperature', 'top_p', 'top_k', 'tools', 'tool_choice'):
            self.assertNotIn(forbidden, kwargs)
        self.assertEqual(kwargs['thinking'], {'type': 'adaptive', 'display': 'omitted'})
        self.assertNotIn('budget_tokens', json.dumps(kwargs['thinking']))
        self.assertEqual(kwargs['output_config']['effort'], 'high', 'Claims are a commercial family')
        self.assertEqual(kwargs['output_config']['format']['type'], 'json_schema')
        self.assertEqual(kwargs['inference_geo'], 'global')
        self.assertEqual((kwargs['betas'], kwargs['fallbacks']), ([FALLBACK_BETA], 'default'))
        self.assertEqual(len(kwargs['system']), 2)
        for block in kwargs['system']:
            self.assertEqual(block['cache_control'], {'type': 'ephemeral'})
            for volatile in (fields.Date.today().isoformat(), claim.name, claim.title, self.manager.name, '"id":%d' % claim.id):
                self.assertNotIn(volatile, block['text'])
        user_turn = kwargs['messages'][0]['content']
        self.assertTrue(user_turn.startswith('<screen>'))
        self.assertIn('Today is %s (Asia/Dubai). Write every free-text field in English.' % fields.Date.today().isoformat(), user_turn)
        # Byte-stable: another family's first block is identical, and the same family's blocks repeat exactly.
        self.assertEqual(P.system_blocks('generic')[0], kwargs['system'][0])
        self.assertEqual(P.system_blocks('claim'), kwargs['system'])
        generic = self.env['jakh.ai.review'].with_user(self.manager).request_review(self.form_screen(self.contract))
        client = self.provide(fake_message(json.dumps(answer())))
        self.run_queue(generic['review_id'])
        self.assertEqual(client.calls[0]['output_config']['effort'], 'medium')
        # Another person, record and language: the same family's system blocks are byte-identical.
        self.env['res.lang']._activate_lang('ar_001')
        self.technical.lang = 'ar_001'
        other = self.env['jakh.ai.review'].with_user(self.technical).request_review(self.form_screen(self.claim(title='QA AI other')))
        client = self.provide(fake_message(json.dumps(answer())))
        self.run_queue(other['review_id'])
        self.assertEqual(client.calls[0]['system'], kwargs['system'])
        self.assertTrue(client.calls[0]['messages'][0]['content'].endswith('Write every free-text field in Arabic.'))
        self.assertEqual({family.effort for key, family in FAMILIES.items()
                          if key in ('ipc', 'claim', 'change', 'variation', 'wbs', 'project')}, {'high'})

    def test_stop_reasons_refusal_max_tokens_malformed_and_fallback(self):
        cases = [
            (fake_message('', stop_reason='refusal', stop_details=None), 'refused', 'refusal:none'),
            (fake_message('{"verdict"', stop_reason='max_tokens'), 'failed', 'max_tokens'),
            (fake_message('not json'), 'failed', 'malformed'),
            (fake_message(json.dumps({'verdict': 'maybe'})), 'failed', 'malformed'),
        ]
        for message, state, code in cases:
            with self.subTest(code=code):
                queued = self.review(self.claim(title='QA AI %s' % code), regenerate=True)
                self.provide(message)
                status = self.run_queue(queued['review_id'])
                review = self.env['jakh.ai.review'].sudo().browse(queued['review_id'])
                self.assertEqual((status['state'], review.error_code), (state, code))
                self.assertTrue(status['checks'], 'The checks stay available')
        # A mid-stream fallback: the JSON continues across text blocks around a fallback block, and
        # the tokens are summed over every attempt.
        text = json.dumps(answer())
        iterations = [type('It', (), {'type': 'message', 'input_tokens': 100, 'output_tokens': 10, 'cache_read_input_tokens': 0,
                                      'cache_creation_input_tokens': 0})(),
                      type('It', (), {'type': 'fallback_message', 'input_tokens': 200, 'output_tokens': 20,
                                      'cache_read_input_tokens': 0, 'cache_creation_input_tokens': 0})()]
        blocks = [FakeBlock(type='text', text=text[:20]), FakeBlock(type='fallback'), FakeBlock(type='text', text=text[20:])]
        queued = self.review(self.claim(title='QA AI fallback'))
        self.provide(fake_message(text, model='claude-opus-5', iterations=iterations, blocks=blocks))
        status = self.run_queue(queued['review_id'])
        review = self.env['jakh.ai.review'].sudo().browse(queued['review_id'])
        self.assertEqual(status['state'], 'done')
        self.assertTrue(review.fallback_used)
        self.assertEqual((review.input_tokens, review.output_tokens, review.model_name), (300, 30, 'claude-opus-5'))

    def test_results_are_written_only_while_running_and_stale_rows_fail(self):
        queued = self.review(self.claim())
        review = self.env['jakh.ai.review'].sudo().browse(queued['review_id'])
        review.write({'state': 'running', 'started_at': fields.Datetime.now() - timedelta(minutes=20)})
        self.env['jakh.ai.review']._jakh_ai_expire()
        self.assertEqual((review.state, review.error_code), ('failed', 'timeout'))
        self.assertFalse(review._jakh_ai_finish({'state': 'done', 'verdict': 'hold'}), 'A late answer is discarded')
        self.assertEqual(review.state, 'failed')

    def test_content_is_readable_only_by_the_person_who_asked(self):
        queued = self.review(self.claim())
        with self.assertRaises(AccessError):
            self.env['jakh.ai.review'].with_user(self.admin).review_status(queued['review_id'])
        with self.assertRaises(AccessError):
            self.env['jakh.ai.review.content'].with_user(self.admin).search_read([], ['result'])
        with self.assertRaises(AccessError):
            self.env['jakh.ai.review'].with_user(self.manager).create({'user_id': self.manager.id})
        own = self.env['jakh.ai.review'].with_user(self.manager).search_read([('id', '=', queued['review_id'])], ['state'])
        self.assertEqual(len(own), 1)
        self.assertFalse(self.env['jakh.ai.review'].with_user(self.technical).search([('id', '=', queued['review_id'])]))

    # ------------------------------------------------------------ cache

    def test_cache_regenerate_and_throttle(self):
        claim = self.claim()
        first = self.review(claim)
        self.provide(fake_message(json.dumps(answer())))
        self.run_queue(first['review_id'])
        again = self.review(claim)
        self.assertEqual((again['review_id'], again['cached']), (first['review_id'], True), 'The same data: the saved answer')
        throttled = self.review(claim, regenerate=True)
        self.assertTrue(throttled.get('throttled'), 'Run again at most once every 10 minutes per data')
        self.assertEqual(throttled['review_id'], first['review_id'])
        self.env.flush_all()
        self.env.cr.execute("UPDATE jakh_ai_review SET create_date = create_date - interval '11 minutes' WHERE id = %s",
                            [first['review_id']])
        self.env.invalidate_all()
        regenerated = self.review(claim, regenerate=True)
        self.assertNotEqual(regenerated['review_id'], first['review_id'])
        self.assertFalse(regenerated['cached'])
        claim.write({'title': 'QA AI changed title'})
        changed = self.review(claim)
        self.assertNotIn(changed['review_id'], (first['review_id'], regenerated['review_id']), 'A changed value gives a new review')

    # ------------------------------------------------------------ audit and key

    def test_audit_details_have_no_record_values(self):
        claim = self.claim(title='QA AI secret title 4711', amount_claimed=13579.0)
        queued = self.review(claim)
        self.provide(fake_message(json.dumps(answer())))
        self.run_queue(queued['review_id'])
        events = self.env['jakh.audit.event'].sudo().search([('operation', 'like', 'ai.%')])
        for event in events:
            details = json.loads(event.details)
            self.assertLessEqual(set(details), AUDIT_KEYS | {'settings', 'version', 'enabled', 'result'}, event.operation)
            for value in ('4711', '13579', 'secret title', FAKE_KEY):
                self.assertNotIn(value, event.details)

    def test_the_key_never_appears_in_settings_parameters_audit_or_rpc(self):
        settings = self.env['res.config.settings'].with_user(self.admin).create({})
        values = json.dumps(settings.get_values(), default=str)
        self.assertNotIn(FAKE_KEY, values)
        self.assertNotIn(FAKE_KEY[-12:], values)
        self.assertNotIn(FAKE_KEY, settings.jakh_ai_key_state)
        parameters = self.env['ir.config_parameter'].sudo().search_read([], ['value'])
        self.assertFalse([row for row in parameters if FAKE_KEY in (row['value'] or '')])
        self.assertFalse(self.env['jakh.audit.event'].sudo().search([('details', 'ilike', FAKE_KEY[8:20])]))
        for user in (self.admin, self.manager):
            with self.assertRaises(AccessError):
                self.env['jakh.ai.secret'].with_user(user).search_read([], ['value'])
        status = self.env['jakh.ai.admin'].with_user(self.admin).key_status()
        self.assertNotIn(FAKE_KEY[-8:], json.dumps(status))
        with self.assertRaises(AccessError):
            self.env['jakh.ai.admin'].with_user(self.manager).set_key(FAKE_KEY)
        self.assertFalse(any(name.startswith('jakh_ai_key_input') for name in self.env['res.config.settings']._fields),
                         'No settings field holds the key')
        self.assertEqual(sorted(self.env['jakh.audit.event'].sudo().search([('operation', '=', 'ai.key_set')]).mapped('operation')),
                         ['ai.key_set'])

    def test_the_platform_key_file_wins_over_settings(self):
        with tempfile.NamedTemporaryFile('w', delete=False, suffix='.key') as handle:
            handle.write('sk-' + 'ant-' + 'platform-' + 'Kp4_' * 8 + '\n')
        self.addCleanup(os.unlink, handle.name)
        with patch.dict(os.environ, {A.KEY_FILE_VARIABLE: handle.name}):
            self.assertTrue(A.api_key(self.env).startswith('sk-' + 'ant-' + 'platform-'))
            with self.assertRaises(UserError):
                self.env['jakh.ai.admin'].with_user(self.admin).set_key(FAKE_KEY)
            self.assertTrue(self.env['jakh.ai.admin'].with_user(self.admin).key_status()['managed'])
        with patch.dict(os.environ, {A.KEY_FILE_VARIABLE: handle.name + '.missing'}):
            self.assertIsNone(A.api_key(self.env), 'An unreadable platform file never falls back to Settings')
        self.assertEqual(A.api_key(self.env), FAKE_KEY)

    def test_settings_changes_are_audited_by_name_only(self):
        settings = self.env['res.config.settings'].with_user(self.admin).create({'jakh_ai_daily_limit': 7,
                                                                                 'jakh_ai_model': 'claude-sonnet-5-5'})
        settings.execute()
        event = self.env['jakh.audit.event'].sudo().search([('operation', '=', 'ai.settings_changed')], limit=1)
        self.assertEqual(sorted(json.loads(event.details)['settings']), ['jakh_ai_daily_limit', 'jakh_ai_model'])
        self.assertEqual(A.params(self.env)['model'], 'claude-sonnet-5-5')

    def test_feedback_is_own_and_bounded(self):
        claim = self.claim()
        queued = self.review(claim)
        Review = self.env['jakh.ai.review'].with_user(self.manager)
        self.assertTrue(Review.give_feedback(queued['review_id'], 'abc123', 'up', 'useful'))
        self.assertTrue(Review.give_feedback(queued['review_id'], 'abc123', 'down'))
        rows = self.env['jakh.ai.feedback'].sudo().search([('review_id', '=', queued['review_id'])])
        self.assertEqual((len(rows), rows.vote), (1, 'down'))
        with self.assertRaises(UserError):
            Review.give_feedback(queued['review_id'], 'abc123', 'maybe')
        with self.assertRaises(AccessError):
            self.env['jakh.ai.review'].with_user(self.admin).give_feedback(queued['review_id'], 'abc123', 'up')
