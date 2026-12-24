"""Ask in JAKH (JA-16, JA-91, JA-92, JA-17, JA-18, JA-81, JA-82, JA-83): with a fake Claude client, on a
fresh synthetic database. The loop itself is covered by tests/test_assistant_ask.py."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.jakh_ai import access as ai_access
from odoo.addons.jakh_branding.models.demo_access import DEMO_ACCOUNTS_PARAMETER
from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
from odoo.addons.jakh_mcp.access import SUBSCRIPTION_STATUS, SUBSCRIPTION_VALID_UNTIL

from ..models import ask as ask_module
from .common import AssistantCase

FAKE_KEY = 'sk-' + 'ant-' + 'test-' + 'Ask9_' * 8


def message(content, stop='end_turn'):
    return {'content': content, 'stop_reason': stop, 'model': 'claude-opus-5-5',
            'usage': {'input_tokens': 1000, 'output_tokens': 200, 'cache_read_input_tokens': 500}}


class Stream:
    def __init__(self, reply):
        self.reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        for block in self.reply['content']:
            if block['type'] == 'text':
                yield {'type': 'text', 'text': block['text']}
            else:
                yield {'type': 'content_block_start', 'content_block': block}

    def get_final_message(self):
        return self.reply


class Client:
    def __init__(self, replies):
        self.replies, self.requests = list(replies), []
        outer = self

        class Messages:
            def stream(self, **request):
                outer.requests.append(request)
                return Stream(outer.replies.pop(0))
        self.beta = SimpleNamespace(messages=Messages())


@tagged('post_install', '-at_install')
class AskCase(AssistantCase):
    def setUp(self):
        super().setUp()
        parameters = self.env['ir.config_parameter'].sudo()
        parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, False)
        parameters.set_str(SUBSCRIPTION_STATUS, 'active')
        parameters.set_str(SUBSCRIPTION_VALID_UNTIL, fields.Date.to_string(fields.Date.today() + timedelta(days=30)))
        parameters.set_bool(ai_access.ENABLED, True)
        parameters.set_str(ai_access.PROVIDER, 'anthropic')
        self.company.jakh_ai_enabled = True
        self.env['jakh.ai.admin'].with_user(self.admin).set_key(FAKE_KEY)
        patcher = patch('odoo.addons.jakh_ai.access.sdk_available', return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        for user in (self.manager, self.plain, self.admin):
            user.sudo().write({'jakh_assistant_consent_version': ask_module.DISCLOSURE_VERSION})

    def ask_model(self, user):
        return self.env['jakh.assistant.ask'].with_user(user).with_company(self.company).with_context(
            jakh_assistant_sync=True)

    def run_ask(self, user, replies, question='How is the villa doing?', **kwargs):
        client = Client(replies)
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            result = self.ask_model(user).ask(question, **kwargs)
        return result, client, self.ask_model(user).poll(result['message_id'])

    def test_answer_with_record_link_cost_and_steps(self):
        search = {'record_type': 'project', 'text': 'Villa', 'filters': [], 'limit': 10}
        result, client, payload = self.run_ask(self.manager, [
            message([{'type': 'tool_use', 'id': 't1', 'name': 'search_records', 'input': search}], 'tool_use'),
            message([{'type': 'text', 'text': 'I found the project QA Assistant Villa 12.'}]),
        ])
        self.assertEqual(payload['state'], 'done')
        self.assertTrue(payload['finished'])
        self.assertIn('Villa 12', payload['text'])
        self.assertEqual(len(payload['steps']), 1)
        self.assertIn('Searched projects', payload['steps'][0]['text'])
        reply = self.env['jakh.assistant.message'].browse(result['message_id'])
        self.assertGreater(reply.cost_usd, 0)
        self.assertEqual(reply.tokens_out, 400)
        # The request ran Opus 5.5 with the question and the session's rights, from JAKH's own request builder.
        self.assertEqual(client.requests[0]['model'], 'claude-opus-5-5')
        self.assertEqual(client.requests[0]['tool_choice'], {'type': 'auto'})
        audit = self.env['jakh.assistant.audit'].sudo().search([('conversation_id', '=', result['conversation_id'])])
        self.assertEqual(audit.user_id, self.manager)

    def test_follow_up_stays_in_the_thread(self):
        first, _client, _payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Nothing to report.'}])])
        _second, client, _payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Still nothing.'}])],
                                                 question='And last week?', conversation_id=first['conversation_id'])
        roles = [turn['role'] for turn in client.requests[0]['messages']]
        self.assertEqual(roles, ['user', 'assistant', 'user'])
        thread = self.ask_model(self.manager).thread(first['conversation_id'])
        self.assertEqual(len(thread['turns']), 4)

    def test_someone_elses_thread_and_answer_are_refused(self):
        first, _client, _payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Nothing to report.'}])])
        with self.assertRaises(AccessError):
            self.ask_model(self.plain).poll(first['message_id'])
        with self.assertRaises(AccessError):
            self.ask_model(self.plain).thread(first['conversation_id'])
        with self.assertRaises(AccessError):
            self.run_ask(self.plain, [message([])], conversation_id=first['conversation_id'])

    def test_record_on_screen_is_named_only_when_readable(self):
        screen = {'model': 'project.project', 'res_id': self.project.id, 'title': 'Villa'}
        _result, client, _payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Fine.'}])],
                                                 screen=screen)
        first_turn = client.requests[0]['messages'][0]['content'][0]['text']
        self.assertIn('QA Assistant Villa 12', first_turn)
        other = {'model': 'project.project', 'res_id': self.other_project.id}
        context = self.ask_model(self.manager)._screen_context(other)
        self.assertNotIn('record', context)

    def test_refusal_and_outage_say_so_plainly(self):
        _result, _client, payload = self.run_ask(self.manager, [message([], 'refusal')])
        self.assertEqual(payload['state'], 'refused')
        self.assertIn('declined', payload['notice'])
        self.assertFalse(payload['segments'])

        class Broken(Exception):
            pass
        Broken.__name__ = 'AuthenticationError'
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: (_ for _ in ()).throw(Broken('bad key'))):
            result = self.ask_model(self.manager).ask('Hello there')
        payload = self.ask_model(self.manager).poll(result['message_id'])
        self.assertEqual(payload['state'], 'failed')
        self.assertIn('not set up', payload['notice'])

    def test_cut_off_answer_is_marked(self):
        _result, _client, payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'The villa is'}],
                                                                        'max_tokens')])
        self.assertEqual(payload['state'], 'cut_off')
        self.assertIn('cut off', payload['notice'])

    def test_guided_admin_is_demo_only(self):
        params = self.env['ir.config_parameter'].sudo()
        params.set_str(ai_access.PROVIDER, 'off')
        ask = self.ask_model(self.admin)
        with patch.object(ask_module.demo, 'key', return_value='fixture') as key:
            self.assertEqual(ask.ui_state()['mode'], 'setup')
            key.assert_not_called()
            params.set_bool(DEMONSTRATION_PARAMETER, True)
            params.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
            self.assertEqual(self.ask_model(self.plain).ui_state()['mode'], 'off')
            self.assertEqual(ai_access.entitlement(self.env, self.admin), (False, 'demo_access_required'))
            state = ask.ui_state()
            self.assertEqual(state['mode'], 'consent')
            self.assertEqual(len(state['samples']), 5)
            ask.accept_disclosure(state['disclosure']['version'])
            self.assertEqual(ask.ui_state()['mode'], 'ready')
            with self.assertRaises(UserError):
                ask.ask('private text')
            key.return_value = None
            self.assertEqual(ask.ui_state()['mode'], 'setup')

    def test_guided_demo_requires_own_notice_and_stops_after_five(self):
        ask = self.ask_model(self.manager)
        self.env['ir.config_parameter'].sudo().set_str(ai_access.PROVIDER, 'off')
        with patch.object(ask_module.demo, 'key', return_value='fixture'), patch.object(
                ask_module.demo, 'generate', return_value=('15%', '')) as generate:
            self.assertEqual(ask.ui_state()['mode'], 'setup')  # subscriber
            with patch.object(ai_access, 'entitlement', return_value=(True, 'demo')), patch.object(
                    type(ask), '_start', side_effect=ask._answer):
                state = ask.ui_state()
                self.assertEqual(state['mode'], 'consent')
                ask.accept_disclosure(state['disclosure']['version'])
                with self.assertRaises(UserError):
                    ask.ask('private text')
                generate.assert_not_called()
                for error in ('timeout', 'transport', 'rate_limited', 'temporary', 'incomplete', 'connection'):
                    generate.return_value = ('', error)
                    result = ask.ask(state['samples'][0])
                    self.assertEqual(ask.poll(result['message_id'])['state'], 'failed')
                    self.assertEqual(ask._guided_used_today(self.manager), 0)
                    self.assertEqual(ask.ui_state()['mode'], 'ready')
                generate.return_value = ('15%', '')
                for sample in state['samples']:
                    result = ask.ask(sample, screen={'name': 'private'})
                    self.assertEqual(ask.poll(result['message_id'])['text'], '15%')
                self.assertEqual(ask.ui_state()['mode'], 'limit')
                with self.assertRaises(UserError):
                    ask.ask(state['samples'][0])
                self.assertEqual(generate.call_count, 11)

    def test_question_201_is_refused(self):
        with patch.object(ask_module, 'DAILY_QUESTIONS', 1):
            self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Fine.'}])])
            self.assertEqual(self.ask_model(self.manager).ui_state()['mode'], 'limit')
            with self.assertRaises(UserError):
                self.run_ask(self.manager, [message([])])

    def test_monthly_cap_stops_asking(self):
        self.env['ir.config_parameter'].sudo().set_str(ask_module.MONTHLY_CAP, '0.000001')
        self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Fine.'}])])
        self.assertEqual(self.ask_model(self.plain).ui_state()['mode'], 'budget')

    def test_notice_comes_first_and_ask_needs_the_key(self):
        self.plain.sudo().jakh_assistant_consent_version = False
        state = self.ask_model(self.plain).ui_state()
        self.assertEqual(state['mode'], 'consent')
        self.assertIn('Anthropic', state['disclosure']['text'])
        self.ask_model(self.plain).accept_disclosure(state['disclosure']['version'])
        self.assertEqual(self.ask_model(self.plain).ui_state()['mode'], 'ready')
        self.env['jakh.ai.admin'].with_user(self.admin).remove_key()
        self.assertEqual(self.ask_model(self.plain).ui_state()['mode'], 'setup')

    def test_actions_are_checked_again_when_clicked(self):
        action = self.ask_model(self.manager).open_action('project', self.project.id)
        self.assertEqual(action['res_id'], self.project.id)
        with self.assertRaises(UserError):
            self.ask_model(self.manager).open_action('project', self.other_project.id)
        with self.assertRaises(UserError):
            self.ask_model(self.manager).open_action('payslip', 1)

    def test_old_threads_are_deleted(self):
        result, _client, _payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Fine.'}])])
        conversation = self.env['jakh.assistant.conversation'].browse(result['conversation_id'])
        self.env.cr.execute('UPDATE jakh_assistant_conversation SET create_date = %s WHERE id = %s',
                            (fields.Datetime.now() - timedelta(days=400), conversation.id))
        conversation.invalidate_recordset()
        self.env['jakh.assistant.ask']._cron_housekeeping()
        self.assertFalse(conversation.exists())

    def test_arabic_question_gets_an_arabic_answer_request(self):
        _result, client, payload = self.run_ask(self.manager, [message([{'type': 'text', 'text': 'لا شيء.'}])],
                                                question='ما هو وضع الفيلا؟')
        self.assertEqual(payload['language'], 'ar')
        self.assertIn('Arabic', client.requests[0]['messages'][0]['content'][0]['text'])

    def test_monitoring_alert_and_weekly_audit(self):
        self.run_ask(self.manager, [message([{'type': 'text', 'text': 'Fine.'}])])
        Monitor = self.env['jakh.assistant.monitor']
        metrics = Monitor._metrics(self.company)
        self.assertEqual(metrics['answers'], 1)
        self.assertGreater(metrics['cost_usd'], 0)
        self.assertFalse([key for key, _value in Monitor._alerts(metrics) if key != 'cap_used'])
        alerts = Monitor._alerts(dict(metrics, unchecked_rate=0.01, tool_error_rate=0.03, not_useful_rate=0.3))
        self.assertEqual({key for key, _value in alerts} - {'cap_used'},
                         {'unchecked_rate', 'tool_error_rate', 'not_useful_rate'})
        self.assertEqual(Monitor._cron_weekly_audit(), 1)
        answer = self.env['jakh.assistant.message'].search([('audit_status', '=', 'to_check')])
        with self.assertRaises(AccessError):
            answer.with_user(self.manager).action_audit_mistake()
        answer.with_user(self.admin).write({'audit_note': 'Wrong project.'})
        answer.with_user(self.admin).action_audit_mistake()
        self.assertEqual(answer.audit_status, 'mistake')
        self.assertEqual(answer.eval_case_json['question'], 'How is the villa doing?')
        with self.assertRaises(AccessError):
            answer.with_user(self.admin).write({'partial_text': 'Changed.'})
        Monitor._cron_monitor()          # runs without error

    def test_guided_pending_slots_are_personal_and_reset_at_dubai_midnight(self):
        from datetime import datetime, timezone

        self.env['ir.config_parameter'].sudo().set_str(ai_access.PROVIDER, 'off')
        with patch.object(ask_module.demo, 'key', return_value='fixture'), patch.object(
                ai_access, 'entitlement', return_value=(True, 'demo')), patch.object(
                type(self.ask_model(self.manager)), '_start'), patch.object(ask_module.demo, 'generate') as provider:
            for user, lang in ((self.manager, 'en_US'), (self.plain, 'ar_001')):
                ask = self.ask_model(user).with_context(lang=lang)
                state = ask.ui_state()
                ask.accept_disclosure(state['disclosure']['version'])
                self.assertEqual(ask._guided_used_today(user), 0)
                pending = [ask.ask(sample)['message_id'] for sample in state['samples']]
                self.assertEqual(ask._guided_used_today(user), 5)
                with self.assertRaises(UserError):
                    ask.ask(state['samples'][0])
                provider.return_value = ('', 'timeout')
                ask._answer(pending[0])
                self.assertEqual(ask._guided_used_today(user), 4)
                self.assertEqual(ask.ui_state()['mode'], 'ready')
                boundary = ask._today_start() + timedelta(days=1)
                self.assertEqual(boundary.hour, 20)
                with patch.object(ask_module, 'datetime', wraps=datetime) as clock:
                    clock.now.return_value = (boundary - timedelta(seconds=1)).replace(tzinfo=timezone.utc)
                    self.assertEqual(ask._guided_used_today(user), 4)
                    clock.now.return_value = boundary.replace(tzinfo=timezone.utc)
                    self.assertEqual(ask._guided_used_today(user), 0)
