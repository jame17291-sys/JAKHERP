"""JAKH Assistant Ask: the tool loop and what is shown under an answer (addons/jakh_assistant/lib/loop.py
and answer.py), with a fake client. Tickets JA-16 (loop, 12 tool calls, number check), JA-91
(stop reasons, refusals, retries), JA-17 (numbered sources, number links) and JA-82 (How I worked
this out). The Odoo side (threads, limits, cost, rights) is in the addon's native tests.
"""
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'addons/jakh_assistant/lib'
if 'jakh_assistant_core' not in sys.modules:
    package = types.ModuleType('jakh_assistant_core')
    package.__path__ = [str(LIB)]
    sys.modules['jakh_assistant_core'] = package
loop = importlib.import_module('jakh_assistant_core.loop')
answer = importlib.import_module('jakh_assistant_core.answer')


def text(value, citations=None):
    block = {'type': 'text', 'text': value}
    if citations:
        block['citations'] = citations
    return block


def tool_use(name, tool_input, ident):
    return {'type': 'tool_use', 'id': ident, 'name': name, 'input': tool_input}


def message(content, stop='end_turn', model='claude-opus-5-5', usage=None):
    return {'content': content, 'stop_reason': stop, 'model': model,
            'usage': usage or {'input_tokens': 100, 'output_tokens': 20}}


class Stream:
    def __init__(self, reply):
        self.reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        if isinstance(self.reply, Exception):
            raise self.reply
        for block in self.reply['content']:
            if block['type'] == 'text':
                yield {'type': 'text', 'text': block['text']}
            else:
                yield {'type': 'content_block_start', 'content_block': block}

    def get_final_message(self):
        return self.reply


class FakeClient:
    """Replies in order; records each request."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
        outer = self

        class Messages:
            def stream(self, **request):
                outer.requests.append({**request, 'messages': [dict(m) for m in request['messages']]})
                return Stream(outer.replies.pop(0))

        self.beta = types.SimpleNamespace(messages=Messages())


class OverloadedError(Exception):
    pass


class AuthenticationError(Exception):
    pass


REPORT_LINE = 'id=7 {"actual":1250000,"budget":2000000,"name":"Marina Tower"}'
URL = '/odoo/project.project/7'


def execute_report(block):
    result = {'type': 'tool_result', 'tool_use_id': block['id'], 'content': [{'type': 'text', 'text': REPORT_LINE}]}
    return result, {'check_texts': [REPORT_LINE], 'links': [(REPORT_LINE, URL)], 'refs': [7], 'rows': 1,
                    'url': URL, 'sources': [{'title': 'Marina Tower', 'url': URL}]}


REQUEST = {'model': 'claude-opus-5-5', 'messages': [{'role': 'user', 'content': 'How is Marina Tower doing?'}],
           'tools': [], 'tool_choice': {'type': 'auto'}}


class AskLoopTests(unittest.TestCase):
    def run_loop(self, replies, execute=execute_report, **kwargs):
        client = FakeClient(replies)
        events = []
        outcome = loop.AskLoop(client, REQUEST, execute, lambda kind, value=None: events.append((kind, value)),
                               sleep=lambda seconds: None, **kwargs).run()
        return outcome, client, events

    def test_answer_after_tool_streams_and_passes_number_check(self):
        outcome, client, events = self.run_loop([
            message([text('Let me look.'), tool_use('run_report', {'report': 'budget_vs_actual'}, 't1')], 'tool_use'),
            message([text('Actual cost is AED 1,250,000 against a budget of AED 2,000,000.')]),
        ])
        self.assertEqual(outcome.status, 'done')
        self.assertFalse(outcome.unchecked)
        self.assertIn(('tool', 'run_report'), events)
        self.assertIn(('reset', None), events)               # the preamble is replaced by the answer
        self.assertEqual(len(client.requests), 2)
        # The tool result went back in one user message after the echoed assistant turn.
        second = client.requests[1]['messages']
        self.assertEqual(second[-2]['role'], 'assistant')
        self.assertEqual(second[-1]['content'][0]['tool_use_id'], 't1')
        self.assertEqual(len(outcome.usage_rows), 2)

    def test_unmatched_figure_goes_back_once_then_is_marked(self):
        outcome, client, events = self.run_loop([
            message([tool_use('run_report', {'report': 'budget_vs_actual'}, 't1')], 'tool_use'),
            message([text('AED 750,000 left.')]),       # 750,000 is computed: no match
            message([text('AED 750,000 left.')]),
        ])
        self.assertTrue(outcome.corrected)
        self.assertEqual(outcome.unchecked, ['750,000'])
        self.assertIn('750,000 (not checked)', outcome.text)
        self.assertIn('do not match any tool result', client.requests[2]['messages'][-1]['content'][0]['text'])
        self.assertTrue(any(kind == 'checking' for kind, _value in events))

    def test_corrected_answer_shows_without_mark(self):
        outcome, _client, _events = self.run_loop([
            message([tool_use('run_report', {'report': 'budget_vs_actual'}, 't1')], 'tool_use'),
            message([text('AED 750,000 left.')]),
            message([text('Actual cost is AED 1,250,000 of AED 2,000,000.')]),
        ])
        self.assertEqual(outcome.status, 'done')
        self.assertFalse(outcome.unchecked)
        self.assertNotIn('not checked', outcome.text)

    def test_twelve_tool_calls_then_answer_without_tools(self):
        replies = [message([tool_use('run_report', {'report': 'budget_vs_actual'}, 't%d' % i)], 'tool_use')
                   for i in range(13)]
        replies.append(message([text('Actual cost is AED 1,250,000.')]))
        calls = []

        def execute(block):
            calls.append(block['id'])
            return execute_report(block)
        outcome, client, _events = self.run_loop(replies, execute)
        self.assertEqual(len(calls), loop.MAX_TOOL_CALLS)
        self.assertEqual(outcome.steps[-1]['error'], 'limit')
        self.assertEqual(client.requests[-1]['tool_choice'], {'type': 'none'})
        self.assertEqual(outcome.status, 'done')

    def test_refusal_ends_plainly(self):
        outcome, _client, _events = self.run_loop([message([], 'refusal')])
        self.assertEqual(outcome.status, 'refused')
        self.assertEqual(outcome.text, '')

    def test_cut_off_answer_is_never_complete(self):
        outcome, _client, _events = self.run_loop([message([text('Actual cost is AED 1,2')], 'max_tokens')])
        self.assertEqual(outcome.status, 'cut_off')

    def test_overload_inside_stream_is_retried(self):
        outcome, client, events = self.run_loop([OverloadedError('busy'), message([text('Nothing to report.')])])
        self.assertEqual(outcome.status, 'done')
        self.assertEqual(len(client.requests), 2)
        self.assertIn(('reset', None), events)

    def test_overload_twice_more_fails_as_busy(self):
        outcome, _client, _events = self.run_loop([OverloadedError('busy')] * 3)
        self.assertEqual((outcome.status, outcome.error_code), ('failed', 'overloaded'))

    def test_auth_error_is_not_retried(self):
        outcome, client, _events = self.run_loop([AuthenticationError('bad key')])
        self.assertEqual((outcome.status, outcome.error_code), ('failed', 'auth'))
        self.assertEqual(len(client.requests), 1)

    def test_answer_before_panel_call_is_kept(self):
        panel = {'confidence': 'high', 'confidence_reason': 'From the cost report.', 'actions': [], 'follow_ups': []}

        def execute(block):
            if block['name'] == 'answer_panel':
                return {'type': 'tool_result', 'tool_use_id': block['id'],
                        'content': [{'type': 'text', 'text': 'Shown.'}]}, {}
            return execute_report(block)
        outcome, _client, _events = self.run_loop([
            message([tool_use('run_report', {'report': 'budget_vs_actual'}, 't1')], 'tool_use'),
            message([text('Actual cost is AED 1,250,000.'), tool_use('answer_panel', panel, 't2')], 'tool_use'),
            message([]),
        ], execute)
        self.assertEqual(outcome.status, 'done')
        self.assertIn('1,250,000', outcome.text)
        self.assertEqual(outcome.panel['confidence'], 'high')
        self.assertEqual(outcome.tool_calls, 1)          # the panel is not a tool call

    def test_fallback_echo_drops_unreadable_blocks_before_it(self):
        content = [{'type': 'thinking', 'thinking': '', 'signature': 's'}, text('Partial '),
                   {'type': 'fallback', 'from': {'model': 'a'}, 'to': {'model': 'b'}},
                   {'type': 'thinking', 'thinking': '', 'signature': 't'}, text('rest')]
        kinds = [block['type'] for block in loop.echo_content(content)]
        self.assertEqual(kinds, ['text', 'fallback', 'thinking', 'text'])

    def test_fallback_usage_rows_by_model(self):
        usage = {'input_tokens': 5, 'output_tokens': 5, 'iterations': [
            {'type': 'message', 'input_tokens': 50, 'output_tokens': 0},
            {'type': 'fallback_message', 'model': 'claude-opus-5', 'input_tokens': 50, 'output_tokens': 30}]}
        outcome, _client, _events = self.run_loop([message([text('Nothing to report.')], usage=usage)])
        self.assertTrue(outcome.fallback_used)
        self.assertEqual([row['model'] for row in outcome.usage_rows], ['claude-opus-5-5', 'claude-opus-5'])


class AnswerTests(unittest.TestCase):
    def test_figures_link_to_their_line_and_citations_are_numbered(self):
        citation = {'type': 'search_result_location', 'source': URL, 'title': 'Marina Tower', 'cited_text': 'x'}
        blocks = [text('Actual cost is AED 1,250,000', [citation]), text(' of AED 2,000,000.', [citation])]
        segments, sources = answer.build(blocks, [(REPORT_LINE, URL)])
        linked = [segment for segment in segments if segment.get('url')]
        self.assertEqual([segment['t'] for segment in linked], ['1,250,000', '2,000,000'])
        self.assertEqual(sources, [{'kind': 'record', 'title': 'Marina Tower', 'url': URL, 'n': 1}])
        self.assertEqual(answer.answer_text(segments), 'Actual cost is AED 1,250,000[1] of AED 2,000,000.[1]')

    def test_page_citation_counts_from_the_first_page_sent(self):
        citation = {'type': 'page_location', 'document_index': 0, 'document_title': 'Contract', 'start_page_number': 2,
                    'end_page_number': 2, 'cited_text': 'x'}
        documents = [{'title': 'Contract', 'url': '/web/content/9', 'first_page': 40}]
        _segments, sources = answer.build([text('Retention is 10%.', [citation])], [], documents)
        self.assertEqual(sources[0]['page'], 41)
        self.assertEqual(sources[0]['url'], '/web/content/9#page=41')

    def test_unchecked_figure_has_no_link(self):
        segments, _sources = answer.build([text('AED 1,250,000 (not checked)')], [(REPORT_LINE, URL)],
                                          unchecked=['1,250,000'])
        self.assertFalse([segment for segment in segments if segment.get('url')])

    def test_markdown_emphasis_is_removed(self):
        self.assertEqual(answer.plain_text('## Cost\n**AED 5** left'), 'Cost\nAED 5 left')

    def test_steps_in_plain_words_in_both_languages(self):
        step = {'tool': 'run_report', 'input': {'report': 'cash_forecast'}, 'rows': 12, 'error': ''}
        self.assertEqual(answer.describe_step(step, 'en'), 'Ran the cash forecast report (12 rows)')
        self.assertIn('توقعات النقد', answer.describe_step(step, 'ar'))
        refused = {'tool': 'search_records', 'input': {'record_type': 'project', 'text': 'payroll'}, 'error': 'No.'}
        self.assertIn('Refused: No.', answer.describe_step(refused, 'en'))

    def test_panel_keeps_three_known_actions(self):
        raw = {'confidence': 'sure', 'actions': [{'label': 'Open', 'record': {'record_type': 'project', 'record_id': 7}},
                                                 {'label': 'Bad', 'record': {'record_type': 'payslip', 'record_id': 1}}],
               'follow_ups': ['a', 'b', 'c', 'd']}
        cleaned = answer.panel(raw, ['project'])
        self.assertEqual(cleaned['confidence'], '')
        self.assertEqual(len(cleaned['actions']), 1)
        self.assertEqual(len(cleaned['follow_ups']), 3)


if __name__ == '__main__':
    unittest.main()
