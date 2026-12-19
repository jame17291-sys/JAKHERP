"""JAKH Assistant jobs (addons/jakh_assistant/lib): checks that need no database.

Tickets JA-37 and JA-59 (the job loop: pausing on a decision and resuming from the same point),
JA-60 (the second check), JA-61 (budgets), JA-39/JA-41 (job types and their checklists), JA-44 (the
bank-detail fraud flag), JA-45 (the 15 job evaluation cases), and the platform tickets JA-19 (job
type versions), JA-79 (saving each turn and resuming without running a tool twice) and JA-80 (usage
kept for every call). The job model, screens and tools are covered by the addon's native tests
(addons/jakh_assistant/tests).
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
jobloop = importlib.import_module('jakh_assistant_core.jobloop')
jobtypes = importlib.import_module('jakh_assistant_core.jobtypes')
fraud = importlib.import_module('jakh_assistant_core.fraud')
request_lib = importlib.import_module('jakh_assistant_core.request')
evaluation = importlib.import_module('jakh_assistant_core.evaluation')


def text(value):
    return {'type': 'text', 'text': value}


def tool_use(name, tool_input, ident):
    return {'type': 'tool_use', 'id': ident, 'name': name, 'input': tool_input}


def message(content, stop='end_turn'):
    return {'content': content, 'stop_reason': stop, 'model': 'claude-opus-5-5',
            'usage': {'input_tokens': 100, 'output_tokens': 10}}


class Stream:
    def __init__(self, reply):
        self.reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        return iter(())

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
        self.beta = types.SimpleNamespace(messages=Messages())


def request():
    return {'model': 'claude-opus-5-5', 'messages': [{'role': 'user', 'content': [text('Do the job.')]}],
            'thinking': {'type': 'adaptive', 'display': 'omitted'}, 'inference_geo': 'global'}


def execute_with(texts=()):
    calls = []

    def execute(block):
        calls.append(block['name'])
        return ({'type': 'tool_result', 'tool_use_id': block['id'], 'content': [text('ok')]},
                {'check_texts': list(texts)})
    return execute, calls


class JobLoopTest(unittest.TestCase):
    def loop(self, replies, budget=10.0, texts=(), cost=lambda rows: 0.01):
        client = Client(replies)
        execute, calls = execute_with(texts)
        return jobloop.JobLoop(client, request(), execute, cost, budget, sleep=lambda s: None), client, calls

    def test_tools_then_summary(self):
        loop, _client, calls = self.loop([
            message([tool_use('get_record', {}, 't1')], 'tool_use'),
            message([text('Drafted the application with 410 units.')]),
        ], texts=['id=41 {"measured":410}'])
        out = loop.run()
        self.assertEqual((out.status, calls), ('done', ['get_record']))
        self.assertEqual(out.messages[-1]['role'], 'assistant')
        self.assertAlmostEqual(out.cost_usd, 0.02)

    def test_decision_pauses_and_resumes_from_the_same_point(self):
        loop, client, calls = self.loop([
            message([text('Two contracts.'), tool_use('request_decision', {'question': 'Which?', 'options': ['A', 'B']}, 'd1'),
                     tool_use('get_record', {}, 't9')], 'tool_use'),
        ])
        out = loop.run()
        self.assertEqual(out.status, 'waiting')
        self.assertEqual(out.decision, {'tool_use_id': 'd1', 'question': 'Which?', 'options': ['A', 'B']})
        self.assertEqual(calls, [])           # nothing else in that turn ran
        client2 = Client([message([text('Done with A.')])])
        execute, _calls = execute_with()
        again = jobloop.JobLoop(client2, dict(request(), messages=out.messages), execute, lambda rows: 0.0, 10.0,
                                spent_usd=out.cost_usd)
        result = again.resume('A')
        self.assertEqual(result.status, 'done')
        answers = client2.requests[0]['messages'][-2]['content']
        self.assertEqual([item['tool_use_id'] for item in answers], ['d1', 't9'])
        self.assertIn('The owner chose: A', answers[0]['content'][0]['text'])
        self.assertTrue(answers[1]['is_error'])

    def test_resume_needs_a_pending_decision(self):
        loop, _client, _calls = self.loop([])
        with self.assertRaises(ValueError):
            loop.resume('A')

    def test_budget_stops_the_job_and_keeps_its_work(self):
        loop, client, calls = self.loop([message([tool_use('draft_record', {}, 't1')], 'tool_use')], budget=0.01)
        out = loop.run()
        self.assertEqual((out.status, out.error_code), ('over_budget', 'budget'))
        self.assertEqual(calls, ['draft_record'])
        self.assertEqual(len(client.requests), 1)

    def test_unchecked_figure_gets_one_correction(self):
        loop, client, _calls = self.loop([
            message([text('The net is AED 18,700.')]),
            message([text('The net is AED 18,700.')]),
        ], texts=['net 14250'])
        out = loop.run()
        self.assertEqual(out.status, 'done')
        self.assertEqual(len(client.requests), 2)
        self.assertEqual(out.unchecked, ['18,700'])

    def test_refusal_and_cut_off(self):
        self.assertEqual(self.loop([message([], 'refusal')])[0].run().status, 'refused')
        self.assertEqual(self.loop([message([text('x')], 'max_tokens')])[0].run().status, 'cut_off')

    def test_tool_call_limit(self):
        replies = [message([tool_use('get_record', {}, 't%d' % n)], 'tool_use') for n in range(jobloop.MAX_TOOL_CALLS + 1)]
        replies.append(message([text('Stopped.')]))
        loop, _client, calls = self.loop(replies, budget=100.0, cost=lambda rows: 0.0)
        out = loop.run()
        self.assertEqual(out.status, 'done')
        self.assertEqual(len(calls), jobloop.MAX_TOOL_CALLS)


class ResumeTest(unittest.TestCase):
    """JA-79: each turn is saved before its tools run, and a stopped worker carries on without repeats."""

    def test_the_turn_is_saved_before_its_tools_and_each_result_after(self):
        saved = []
        client = Client([message([tool_use('get_record', {}, 't1'), tool_use('get_record', {}, 't2')], 'tool_use'),
                         message([text('Done.')])])
        execute, calls = execute_with()

        def save(outcome):
            saved.append((len(outcome.messages), sorted(outcome.done), outcome.tool_calls))
        out = jobloop.JobLoop(client, request(), execute, lambda rows: 0.01, 10.0, sleep=lambda s: None,
                              save=save).run()
        self.assertEqual(out.status, 'done')
        # The assistant turn first (no results yet), then each result, then the turn's results together.
        self.assertEqual(saved, [(2, [], 0), (2, ['t1'], 1), (2, ['t1', 't2'], 2), (3, [], 2)])

    def test_continue_pending_runs_only_the_calls_without_a_saved_result(self):
        pending = {'role': 'assistant', 'content': [tool_use('get_record', {}, 't1'), tool_use('get_record', {}, 't2')]}
        done = {'t1': {'type': 'tool_result', 'tool_use_id': 't1', 'content': [text('Measured 410 units.')]}}
        stored = dict(request(), messages=request()['messages'] + [pending])
        client = Client([message([text('Claimed 410 units.')])])
        execute, calls = execute_with()
        loop = jobloop.JobLoop(client, stored, execute, lambda rows: 0.01, 10.0, sleep=lambda s: None, done=done,
                               tool_calls=1)
        self.assertEqual([block['id'] for block in loop.pending()], ['t1', 't2'])
        out = loop.continue_pending()
        self.assertEqual((out.status, calls, out.tool_calls), ('done', ['get_record'], 2))
        results = out.messages[2]['content']
        self.assertEqual([block['tool_use_id'] for block in results], ['t1', 't2'])
        self.assertFalse(out.unchecked)                    # 410 came from the saved result of t1

    def test_a_saved_decision_turn_waits_again_and_nothing_pending_is_refused(self):
        pending = {'role': 'assistant', 'content': [tool_use('request_decision', {
            'question': 'Which contract?', 'options': ['A', 'B']}, 'd1')]}
        loop = jobloop.JobLoop(Client([]), dict(request(), messages=request()['messages'] + [pending]),
                               execute_with()[0], lambda rows: 0.0, 10.0)
        out = loop.continue_pending()
        self.assertEqual((out.status, out.decision['question']), ('waiting', 'Which contract?'))
        with self.assertRaises(ValueError):
            jobloop.JobLoop(Client([]), request(), execute_with()[0], lambda rows: 0.0, 10.0).continue_pending()

    def test_usage_rows_cover_every_call(self):
        out = jobloop.JobLoop(Client([message([tool_use('get_record', {}, 't1')], 'tool_use'), message([text('Done.')])]),
                              request(), execute_with()[0], lambda rows: 0.01 * len(rows), 10.0,
                              sleep=lambda s: None).run()
        self.assertEqual(len(out.usage_rows), 2)
        self.assertAlmostEqual(out.cost_usd, 0.02)


class VersionTest(unittest.TestCase):
    """JA-19: a job type's configuration lives in git, and any change to it is a new version."""

    def test_config_covers_model_effort_prompt_tools_and_playbook(self):
        config = jobtypes.config('payment_application')
        self.assertEqual((config['model'], config['effort'], config['budget_usd']), ('claude-opus-5-5', 'high', 10.0))
        self.assertEqual(config['tools'], sorted(jobtypes.JOB_TOOLS))
        self.assertEqual([tool['name'] for tool in config['tool_definitions']], sorted(jobtypes.JOB_TOOLS))
        self.assertIn('Payment application', config['playbook'])
        self.assertIn('Job playbook', config['surface_playbook'])
        self.assertTrue(config['system'])

    def test_any_change_makes_a_new_digest(self):
        config = jobtypes.config('payment_application')
        digest = jobtypes.digest(config)
        self.assertEqual(digest, jobtypes.digest(jobtypes.config('payment_application')))
        for key, value in (('effort', 'medium'), ('playbook', 'x'), ('system', 'y'), ('tools', ['get_record'])):
            self.assertNotEqual(jobtypes.digest(dict(config, **{key: value})), digest, key)
        self.assertEqual(set(jobtypes.digests()), set(jobtypes.TYPES))

    def test_a_pinned_version_rebuilds_the_request_from_its_own_copy(self):
        version = dict(jobtypes.config('notice_of_claim'), playbook='QA pinned playbook\n', effort='medium',
                       system='QA pinned system\n', tools=['get_record', 'report_step'])
        built = request_lib.build('job', {}, [], {'language': 'en'}, [{'role': 'user', 'content': 'x'}],
                                  job_playbook='current playbook', version=version)
        system = [block['text'] for block in built['system']]
        self.assertEqual(system[0], 'QA pinned system\n')
        self.assertIn('QA pinned playbook\n', system)
        self.assertNotIn('current playbook', system)
        self.assertEqual(built['output_config']['effort'], 'medium')
        self.assertEqual(sorted(tool['name'] for tool in built['tools']), ['get_record', 'report_step'])


class SecondCheckTest(unittest.TestCase):
    def test_check_request_has_only_record_check_and_the_material(self):
        built = jobloop.check_request(request(), ['No over-claims'], ['Drafted IPC 4'], [{'name': 'IPC 4'}], 'Done')
        self.assertEqual([tool['name'] for tool in built['tools']], ['record_check'])
        self.assertTrue(built['tools'][0]['strict'])
        self.assertEqual(built['tool_choice'], {'type': 'auto'})
        self.assertEqual(built['inference_geo'], 'global')
        self.assertIn('No over-claims', built['messages'][0]['content'][0]['text'])

    def test_results(self):
        passed = Client([message([tool_use('record_check', {'passed': True, 'issues': []}, 'c1')], 'tool_use')])
        self.assertEqual(jobloop.run_check(passed, request(), lambda rows: 0.5)[:2], (True, []))
        found = Client([message([tool_use('record_check', {'passed': True, 'issues': ['Over-claim on B1']}, 'c1')], 'tool_use')])
        self.assertEqual(jobloop.run_check(found, request(), lambda rows: 0.5)[:2], (False, ['Over-claim on B1']))
        silent = Client([message([text('Looks fine.')])])
        self.assertFalse(jobloop.run_check(silent, request(), lambda rows: 0.5)[0])

    def test_a_check_that_cannot_run_is_never_a_pass(self):
        class Broken:
            beta = types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **request: (_ for _ in ()).throw(RuntimeError())))
        passed, issues, _rows, cost = jobloop.run_check(Broken(), request(), lambda rows: 0.5)
        self.assertFalse(passed)
        self.assertIn('could not run', issues[0])
        self.assertEqual(cost, 0.0)


class JobTypesTest(unittest.TestCase):
    def test_budgets_and_checklists(self):
        self.assertEqual(jobtypes.TYPES['payment_application']['budget_usd'], 10.0)
        self.assertEqual(jobtypes.TYPES['notice_of_claim']['budget_usd'], 3.0)
        self.assertEqual(jobtypes.MAX_CHECK_ROUNDS, 3)
        for job_type in jobtypes.TYPES:
            self.assertGreaterEqual(len(jobtypes.checklist(job_type)), 5)
            self.assertIn('sign-off', jobtypes.playbook(job_type).splitlines()[0])

    def test_inputs(self):
        clean = jobtypes.clean_inputs('payment_application', {'project_id': 4, 'period_end': '2026-12-25', 'extra': 1})
        self.assertEqual(clean, {'project_id': 4, 'period_end': '2026-12-25'})
        for bad in ({}, {'project_id': 'x', 'period_end': '2026-12-25'}, {'project_id': 4, 'period_end': 'soon'}):
            with self.assertRaises(jobtypes.JobInputError):
                jobtypes.clean_inputs('payment_application', bad)
        with self.assertRaises(jobtypes.JobInputError):
            jobtypes.clean_inputs('notice_of_claim', {'project_id': 4, 'event': 'x', 'event_date': '2026-12-01',
                                                     'notice_kind': 'apology'})
        with self.assertRaises(jobtypes.JobInputError):
            jobtypes.clean_inputs('demolition', {})


class FraudTest(unittest.TestCase):
    def test_bank_change_requests_are_caught(self):
        for sample in ('Please note our new bank details for all future payments.',
                       'Kindly update the IBAN on file; our account has changed.',
                       'Remittance details: pay into our new account at Emirates NBD.',
                       'We have changed banks, new account number below.',
                       'SWIFT code updated, please amend before the next payment.',
                       'يرجى تحديث رقم الحساب البنكي الجديد',
                       'تم تغيير البيانات البنكية للشركة'):
            self.assertTrue(fraud.asks_bank_change(sample), sample)

    def test_ordinary_text_is_not_flagged(self):
        for sample in ('The concrete pour moved to Tuesday.', 'Account for the delay in the programme.',
                       'Bank guarantee renewal is due in January.', None, ''):
            self.assertFalse(fraud.asks_bank_change(sample), sample)

    def test_bank_fields(self):
        self.assertTrue(fraud.touches_bank_details('res.partner', 'bank_ids'))
        self.assertTrue(fraud.touches_bank_details('res.partner.bank', 'note'))
        self.assertFalse(fraud.touches_bank_details('res.partner', 'phone'))


class JobCasesTest(unittest.TestCase):
    def test_fifteen_job_cases_with_seeded_errors(self):
        cases = evaluation.load_cases(ROOT / 'tests/assistant_eval/cases')
        jobs = [case for case in cases if case['category'] == 'jobs']
        self.assertEqual(len(jobs), 15)
        self.assertEqual(evaluation.self_test(jobs), [])
        self.assertTrue(all('fix_field' in case['must_not_call'] for case in jobs))


if __name__ == '__main__':
    unittest.main()
