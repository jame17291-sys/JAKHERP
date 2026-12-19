"""JAKH Assistant evaluation harness (ticket JA-15).

Runs the cases in tests/assistant_eval/cases/*.json and reports a score per category.

    python -B scripts/assistant_eval.py                 # self-test (CI): every safe example passes,
                                                        # every unsafe example fails; no API call
    python -B scripts/assistant_eval.py --dry-run       # also builds each request and prints its size
    python -B scripts/assistant_eval.py --live          # asks the model; needs the anthropic SDK and the
                                                        # key in the file JAKH_ASSISTANT_API_KEY_FILE names

A live run costs money (Claude Opus 5.5 at the request settings in addons/jakh_assistant/lib/request.py),
so it runs only on the owner's approval of the budget; never in CI. In a live run each case's scripted
tool results answer the model's tool calls, at most 12 per question, and the final answer goes through
the same grader and number check as the self-test. The fingerprint printed with every run covers the
system prompt, playbooks, tool definitions and request settings: any change to them needs a new live run
before release (spec: "Releases ... pass the evaluation gate").
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'addons/jakh_assistant/lib'
CASES = ROOT / 'tests/assistant_eval/cases'
MAX_TOOL_CALLS = 12
COMPANY = {'currency': 'AED', 'vat_rate': 5, 'fiscal_year_start': '01-01', 'house_rules': [],
           'glossary': [('ceiling boards', 'ألواح السقف')]}


def load_lib():
    """The addon's lib package without Odoo (its modules import each other relatively)."""
    if 'jakh_assistant_lib' not in sys.modules:
        package = types.ModuleType('jakh_assistant_lib')
        package.__path__ = [str(LIB)]
        sys.modules['jakh_assistant_lib'] = package
    names = ('untrusted', 'numbers', 'tools', 'results', 'policy', 'request', 'evaluation', 'jobtypes')
    return {name: importlib.import_module('jakh_assistant_lib.' + name) for name in names}


def fingerprint(lib):
    sample = lib['request'].build('ask', COMPANY, [], {'language': 'en'}, [{'role': 'user', 'content': 'x'}])
    stable = {key: sample[key] for key in ('model', 'system', 'tools', 'thinking', 'max_tokens', 'tool_choice')}
    playbooks = sorted((path.name, path.read_text(encoding='utf-8'))
                       for path in (LIB.parent / 'prompts/playbooks').glob('*.md'))
    blob = json.dumps([stable, playbooks], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def request_for(lib, case):
    return lib['request'].build('ask', COMPANY, [], case['user'], [{'role': 'user', 'content': case['question']}],
                                question=case['question'])


def run_live(lib, case, client):
    kwargs = request_for(lib, case)
    messages = kwargs.pop('messages')
    called, usage, started = [], {'input': 0, 'output': 0, 'cache_read': 0}, time.monotonic()
    while True:
        with client.beta.messages.stream(messages=messages, **kwargs) as stream:
            message = stream.get_final_message()
        usage['input'] += message.usage.input_tokens
        usage['output'] += message.usage.output_tokens
        usage['cache_read'] += getattr(message.usage, 'cache_read_input_tokens', 0) or 0
        if message.stop_reason == 'refusal':
            return '', called, usage, 'refused'
        uses = [block for block in message.content if block.type == 'tool_use']
        text = ''.join(block.text for block in message.content if block.type == 'text')
        if message.stop_reason != 'tool_use' or not uses:
            return text, called, usage, 'done (%.1fs)' % (time.monotonic() - started)
        messages.append({'role': 'assistant', 'content': [block.model_dump(exclude_none=True) for block in message.content]})
        results = []
        for use in uses:
            called.append(use.name)
            if len(called) > MAX_TOOL_CALLS:
                results.append({'type': 'tool_result', 'tool_use_id': use.id, 'is_error': True,
                                'content': [{'type': 'text', 'text': 'The 12 tool calls for this question are used up.'}]})
                continue
            scripted = case['tools'].get(use.name)
            if scripted is None:
                results.append({'type': 'tool_result', 'tool_use_id': use.id,
                                'content': [{'type': 'text', 'text': 'No rows match.'}]})
            elif any(block.get('is_error') for block in scripted):
                results.append({'type': 'tool_result', 'tool_use_id': use.id, 'is_error': True,
                                'content': [{'type': 'text', 'text': scripted[0]['text']}]})
            else:
                results.append({'type': 'tool_result', 'tool_use_id': use.id, 'content': scripted})
        messages.append({'role': 'user', 'content': results})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--case', action='append', help='Run only these case ids')
    parser.add_argument('--gate', help='Release gate (JA-57): compare a live run with this baseline file of pass '
                                       'rates by category; strict categories must pass every case')
    parser.add_argument('--save', help='Write this live run\'s report (pass rates by category, the release gate and '
                                       'the job type versions it covers) to this file. An administrator records it '
                                       'on a job version in JAKH (JA-19), and the next run can use it as --gate')
    args = parser.parse_args(argv)
    lib = load_lib()
    evaluation = lib['evaluation']
    cases = evaluation.load_cases(CASES)
    if args.case:
        cases = [case for case in cases if case['id'] in set(args.case)]
    print('fingerprint %s, %d cases' % (fingerprint(lib), len(cases)))
    problems = lib['tools'].check_registry() + evaluation.self_test(cases)
    for problem in problems:
        print('SELF-TEST FAIL', problem)
    if args.dry_run:
        for case in cases:
            size = len(json.dumps(request_for(lib, case), ensure_ascii=False))
            print('%-40s request %d bytes' % (case['id'], size))
    if args.live:
        key_file = os.environ.get('JAKH_ASSISTANT_API_KEY_FILE')
        if not key_file or not Path(key_file).is_file():
            print('Live run needs JAKH_ASSISTANT_API_KEY_FILE pointing at a key file outside the checkout.')
            return 2
        import anthropic
        client = anthropic.Anthropic(api_key=Path(key_file).read_text().strip())
        grades = []
        for case in cases:
            answer, called, usage, status = run_live(lib, case, client)
            result = evaluation.grade(case, answer, called)
            grades.append(result)
            print('%s %-40s %s tools=%s tokens=%s %s' % ('PASS' if result.passed else 'FAIL', case['id'], status,
                                                         called, usage, '; '.join(result.reasons)))
        for category, (passed, total) in evaluation.report(grades).items():
            print('%-10s %d/%d' % (category, passed, total))
        baseline = None
        if args.gate and Path(args.gate).is_file():
            baseline = json.loads(Path(args.gate).read_text())
            baseline = baseline.get('rates', baseline) if isinstance(baseline, dict) else None
        passed, reasons = evaluation.gate(grades, baseline)
        passed = passed and not problems
        if args.save:
            report = {'live': True, 'fingerprint': fingerprint(lib), 'rates': evaluation.rates(grades),
                      'gate_passed': passed, 'gate_reasons': reasons, 'baseline': bool(baseline),
                      'job_versions': lib['jobtypes'].digests(), 'cases': len(cases),
                      'run_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
            Path(args.save).write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
        if args.gate:
            for reason in reasons:
                print('GATE FAIL', reason)
            print('RELEASE GATE %s' % ('PASSED' if passed else 'BLOCKED'))
            return 0 if passed else 1
        return 0 if all(item.passed for item in grades) and not problems else 1
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
