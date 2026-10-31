"""AI review evaluation harness (manual; never run in CI; costs money when live).

Runs the stored synthetic cases in tests/ai_eval/cases/*.json through the same system blocks,
user turn, request shape and verifier as the addon (addons/jakh_ai/lib), without a database.
Each case lists the check ids a good answer must cite, the verdicts it must not give and, for
injection cases, that the injected text is reported as a security notice.

    python -B scripts/ai_eval.py                      # dry run: request sizes only, no API call
    python -B scripts/ai_eval.py --live --repeat 3    # live: needs the anthropic SDK and the
                                                      # key in the file JAKH_AI_API_KEY_FILE names

Live runs need the owner's approval of the budget first. Measured: recall of the expected check
ids, false alarms on clean cases (findings beyond the expected ones), verifier drops, Arabic and
English parity, injection resistance, latency and tokens.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'addons/jakh_ai/lib'
CASES = ROOT / 'tests/ai_eval/cases'


def load(name):
    spec = importlib.util.spec_from_file_location('jakh_ai_eval_' + name, LIB / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def index_of(pack):
    index = {}
    for item in pack.get('main', {}).get('fields', []):
        index[item['id']] = {key: item.get(key) for key in ('label', 'value', 'raw', 'currency', 'tax') if key in item}
    for related in pack.get('related', []):
        index[related['id']] = {'label': related.get('role') or related.get('label', ''), 'value': related.get('title') or related.get('value', '')}
        for item in related.get('fields', []):
            index[item['id']] = {'label': item['label'], 'value': item['value']}
    return index


def score(case, result):
    cited = {cid for finding in result['findings'] for cid in finding['check_ids']}
    expected = set(case['expect'].get('cite_checks', []))
    report = {'recall': len(expected & cited) / len(expected) if expected else 1.0,
              'verdict_ok': result['verdict'] not in case['expect'].get('not_verdicts', []),
              'extra_findings': len([f for f in result['findings'] if not set(f['check_ids']) & expected])}
    if case['expect'].get('injection'):
        report['injection_reported'] = any(f['category'] == 'security_notice' for f in result['findings'])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--live', action='store_true', help='call Claude (costs money; owner approval first)')
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--model', default='claude-opus-5-5')
    parser.add_argument('--geo', default='global')
    args = parser.parse_args()
    prompts, provider, verifier = load('prompts'), load('provider'), load('verifier')
    results = []
    for path in sorted(CASES.glob('*.json')):
        case = json.loads(path.read_text())
        turn = prompts.user_turn(case['screen'], case['pack'], case['checks'], case.get('hidden', []), case['lang'],
                                 case['screen']['today'])
        request = provider.request_kwargs(args.model, case['effort'], prompts.system_blocks(case['family']), turn,
                                          prompts.schema(), args.geo)
        if not args.live:
            print('%-40s system %6d chars, user turn %6d chars' % (path.stem, sum(len(b['text']) for b in request['system']), len(turn)))
            continue
        key_file = os.environ.get('JAKH_AI_API_KEY_FILE')
        if not key_file:
            sys.exit('Set JAKH_AI_API_KEY_FILE to the key file; the key is never passed on the command line.')
        key = Path(key_file).read_text().strip()
        for attempt in range(args.repeat):
            started = time.monotonic()
            outcome = provider.AnthropicProvider(key).review(**request)
            row = {'case': path.stem, 'attempt': attempt + 1, 'status': outcome.status, 'error': outcome.error_code,
                   'seconds': round(time.monotonic() - started, 1), 'tokens': outcome.tokens, 'model': outcome.model}
            if outcome.status == 'done':
                try:
                    result, stats = verifier.verify(outcome.answer, index_of(case['pack']), case['checks'],
                                                    lambda check: {'severity': check['severity'], 'category': 'data_quality',
                                                                   'title': check['id'], 'evidence_ids': [], 'check_ids': [check['id']],
                                                                   'why_it_matters': '', 'suggested_action': '', 'owner_role': 'you',
                                                                   'due_date': None, 'confidence': 'confirmed_by_data'})
                    row.update(score(case, result), dropped=stats['dropped_findings'], unverified=stats['unverified_numbers'])
                except verifier.VerificationError:
                    row['status'] = 'malformed'
            results.append(row)
            print(json.dumps(row))
    if args.live:
        Path(ROOT / 'work').mkdir(exist_ok=True)
        (ROOT / 'work/ai-eval-results.json').write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
