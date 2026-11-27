"""AI review (addons/jakh_ai): static checks that need no database.

The prompts, the output schema, the holiday copy, the registration lists, the SDK lock and the
key handling are checked here; behaviour is covered by the addon's native tests and by
tests/test_ai_frontend.mjs.
"""
import ast
from datetime import date
import importlib.util
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_ai'
PROMPTS = ADDON / 'prompts'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def walk(schema):
    yield schema
    for value in schema.values():
        if isinstance(value, dict):
            yield from walk(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    yield from walk(item)


def literal_dict(tree, name):
    """The keys of a module-level ``NAME = {...}`` literal."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and [getattr(target, 'id', None) for target in node.targets] == [name]:
            return {key.value for key in node.value.keys}
    raise AssertionError(name)


def constants(node, assigned):
    """Fixed strings an expression can take: literals, both sides of ``a if c else b``, and names
    assigned only such expressions; None when it is computed from data."""
    if isinstance(node, ast.Constant):
        return {node.value} if isinstance(node.value, str) else set()
    if isinstance(node, ast.IfExp):
        body, other = constants(node.body, assigned), constants(node.orelse, assigned)
        return None if body is None or other is None else body | other
    if isinstance(node, ast.Name) and assigned.get(node.id):
        found = [constants(value, assigned) for value in assigned[node.id]]
        return None if None in found else set().union(*found)
    return None


def measured_keys_and_codes(path):
    """Every key a check's ``measured=`` can carry in a source file, the fixed codes among its values,
    and the expressions that could not be read (anything but a dict literal or a name assigned one)."""
    keys, codes, unread = set(), set(), []
    for function in ast.walk(ast.parse(path.read_text())):
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        assigned = {}
        for node in ast.walk(function):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                assigned.setdefault(node.targets[0].id, []).append(node.value)
        for call in ast.walk(function):
            for keyword in getattr(call, 'keywords', []) if isinstance(call, ast.Call) else []:
                if keyword.arg != 'measured':
                    continue
                values = assigned.get(keyword.value.id, []) if isinstance(keyword.value, ast.Name) else [keyword.value]
                for value in values or [keyword.value]:
                    if not isinstance(value, ast.Dict):
                        unread.append(ast.unparse(value))
                        continue
                    for literal in (node for node in ast.walk(value) if isinstance(node, ast.Dict)):
                        for key, item in zip(literal.keys, literal.values):
                            if key is not None:
                                keys.add(key.value)
                                codes |= constants(item, assigned) or set()
    return keys, codes, unread


def selection_codes(path, field):
    """The codes of ``field = fields.Selection([...])`` in a model file."""
    for node in ast.walk(ast.parse(path.read_text())):
        if (isinstance(node, ast.Assign) and [getattr(target, 'id', None) for target in node.targets] == [field]
                and isinstance(node.value, ast.Call) and node.value.args and isinstance(node.value.args[0], ast.List)):
            return {item.elts[0].value for item in node.value.args[0].elts}
    raise AssertionError(field)


class AiReviewStatic(unittest.TestCase):
    def test_output_schema_stays_within_structured_output_limits(self):
        schema = json.loads((PROMPTS / 'schema.json').read_text())
        for node in walk(schema):
            if node.get('type') == 'object':
                self.assertIs(node.get('additionalProperties'), False, node)
                self.assertEqual(set(node.get('required', [])), set(node.get('properties', {})), 'Every key is required')
            for keyword in ('minimum', 'maximum', 'multipleOf', 'minLength', 'maxLength', 'pattern', 'maxItems'):
                self.assertNotIn(keyword, node)
            self.assertIn(node.get('minItems', 0), (0, 1))
        due = schema['properties']['findings']['items']['properties']['due_date']
        self.assertEqual(due, {'anyOf': [{'type': 'string', 'format': 'date'}, {'type': 'null'}]}, 'A date string or null')
        self.assertNotIn('finding_key', schema['properties']['findings']['items']['properties'], 'Derived on the server')

    def test_system_prompt_review_steps_logic_severity_writing_and_untrusted_text(self):
        text = (PROMPTS / 'system.md').read_text()
        for heading in ('## What you receive', '## Untrusted text', '## How to review', '## Construction logic you must respect',
                        '## Severity', '## Writing'):
            self.assertIn(heading, text)
        self.assertEqual(len(re.findall(r'^\d+\. ', text.split('## How to review')[1].split('##')[0], re.M)), 10)
        self.assertIn('in the UAE', text)
        self.assertNotIn('Saudi', text)
        self.assertNotIn('tax-exclusive unless', text, 'Every amount carries its own tax basis')
        self.assertIn('Do not redo their arithmetic', text)
        self.assertIn('person_1', text)
        self.assertIn('ipc.dry_run', text)
        for volatile in ('{', 'Today is', '%('):
            self.assertNotIn(volatile, text, 'The system block is byte-stable: no placeholders')

    def test_one_rubric_per_family_of_six_to_twelve_lines(self):
        registry = (ADDON / 'lib/registry.py').read_text()
        families = set(re.findall(r"Family\('(\w+)'", registry)) - {'help'}
        rubrics = {path.stem: path for path in (PROMPTS / 'rubrics').glob('*.md')}
        self.assertEqual(set(rubrics), families)
        for name, path in rubrics.items():
            lines = [line for line in path.read_text().splitlines() if line.strip()]
            self.assertTrue(6 <= len(lines) <= 12, (name, len(lines)))

    def test_three_worked_examples_one_in_arabic_and_consistent_ids(self):
        examples = json.loads((PROMPTS / 'examples.json').read_text())
        self.assertEqual(len(examples), 3)
        self.assertEqual(sum(example['input']['language'] == 'Arabic' for example in examples), 1)
        schema = json.loads((PROMPTS / 'schema.json').read_text())
        verifier = load(ADDON / 'lib/verifier.py', 'jakh_ai_verifier_static')
        for example in examples:
            answer = example['answer']
            verifier.validate(answer, schema)
            ids = {item['id'] for item in example['input']['context_pack'].get('main', {}).get('fields', [])}
            for related in example['input']['context_pack'].get('related', []):
                ids |= {related['id']} | {item['id'] for item in related.get('fields', [])}
            checks = {check['id'] for check in example['input']['checks']}
            for finding in answer['findings']:
                self.assertLessEqual(set(finding['evidence_ids']), ids, example['name'])
                self.assertLessEqual(set(finding['check_ids']), checks, example['name'])
                self.assertTrue(finding['evidence_ids'] or finding['check_ids'])
            today = example['input']['screen']['today']
            self.assertNotEqual(today, date.today().isoformat())
        arabic = next(example for example in examples if example['input']['language'] == 'Arabic')
        self.assertTrue(any(finding['category'] == 'security_notice' for finding in arabic['answer']['findings']),
                        'Injected text is reported, never obeyed')

    def test_uae_holiday_copy_matches_the_seed_calendar(self):
        seeds = load(ROOT / 'scripts/uae_calendar.py', 'jakh_seed_calendar')
        copy = load(ADDON / 'lib/uae_calendar.py', 'jakh_ai_calendar')
        self.assertEqual(copy.PUBLIC_HOLIDAYS, seeds.PUBLIC_HOLIDAYS)
        self.assertEqual((copy.COVERED_FROM, copy.COVERED_UNTIL), (seeds.COVERED_FROM, seeds.COVERED_UNTIL))

    def test_provider_never_uses_httpx_and_imports_the_sdk_lazily(self):
        provider = (ADDON / 'lib/provider.py').read_text()
        tree = ast.parse(provider)
        top = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
        names = {alias.name for node in top for alias in node.names} | {node.module for node in top if isinstance(node, ast.ImportFrom)}
        self.assertNotIn('anthropic', names, 'Imported lazily, so the addon installs without the SDK')
        self.assertNotIn('httpx', provider)
        self.assertIn("importlib.import_module('anthropic')", provider)
        code = provider.split('"""', 2)[2]            # the request itself, not the module's explanation
        for forbidden in ('temperature', 'top_p', 'top_k', 'budget_tokens', "'disabled'", 'tool_choice'):
            self.assertNotIn(forbidden, code)
        self.assertIn("'fallbacks': 'default'", provider)
        self.assertIn("server-side-fallback-2026-07-01", provider)
        manifest = ast.literal_eval((ADDON / '__manifest__.py').read_text())
        self.assertNotIn('external_dependencies', manifest)

    def test_sdk_lock_block_and_registration(self):
        lock = (ROOT / 'deploy/requirements-jakh.lock.txt').read_text()
        self.assertIn('anthropic==1.14.0 --hash=sha256:', lock)
        for package in ('httpx2==', 'httpcore2==', 'pydantic==', 'pydantic-core==', 'jiter==', 'anyio==', 'idna=='):
            self.assertIn(package, lock)
        for line in lock.splitlines():
            if line and not line.startswith('#'):
                self.assertIn('--hash=sha256:', line)
        modules = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())['installedModules']
        self.assertIn('jakh_ai', modules)
        workflow = (ROOT / '.github/workflows/quality.yml').read_text()
        self.assertIn("['installedModules']", workflow, 'native initialization reads the complete reviewed inventory containing jakh_ai')
        self.assertEqual(workflow.count(',jakh_ai\n'), 1, 'jakh_ai ends the native test list')
        self.assertIn('node tests/test_ai_frontend.mjs', workflow)
        self.assertIn("'jakh_ai'", (ROOT / 'scripts/check_native_test_log.py').read_text())

    def test_key_has_no_access_rows_and_no_settings_field(self):
        acl = (ADDON / 'security/ir.access.csv').read_text()
        self.assertNotIn('jakh.ai.secret', acl)
        self.assertNotIn('jakh.ai.review.content', acl)
        self.assertNotRegex(acl, r',jakh\.ai\.\w+(?:\.\w+)*,[^,]*,[^,]*[cud]')
        settings = (ADDON / 'models/settings.py').read_text()
        self.assertNotIn('key_input', settings)
        demo = (ROOT / 'addons/jakh_branding/models/demo_reset.py').read_text()
        for parameter in ('jakh_ai.enabled', 'jakh_ai.provider', 'jakh_ai.model', 'jakh_ai.daily_limit'):
            self.assertIn("'%s'" % parameter, demo, 'The demo reset keeps the AI review settings')
        self.assertNotIn('jakh_ai_secret', demo)

    def test_evaluation_cases_are_synthetic_and_consistent(self):
        cases = sorted((ROOT / 'tests/ai_eval/cases').glob('*.json'))
        self.assertGreaterEqual(len(cases), 4)
        rubrics = {path.stem for path in (PROMPTS / 'rubrics').glob('*.md')}
        languages = set()
        for path in cases:
            case = json.loads(path.read_text())
            self.assertIn(case['family'], rubrics, path.name)
            self.assertIn(case['effort'], ('medium', 'high'))
            languages.add(case['lang'][:2])
            ids = {item['id'] for item in case['pack'].get('main', {}).get('fields', [])}
            for check in case['checks']:
                self.assertLessEqual(set(check.get('evidence_ids', [])), ids, path.name)
            self.assertLessEqual(set(case['expect']['cite_checks']), {check['id'] for check in case['checks']}, path.name)
        self.assertEqual(languages, {'en', 'ar'})
        harness = (ROOT / 'scripts/ai_eval.py').read_text()
        self.assertIn("parser.add_argument('--live'", harness, 'A live run is never the default')

    def test_every_measured_key_and_code_is_written_out_for_the_person(self):
        """A measured key without a label read in English in Arabic ("Index: 0.75 · Red below: 0.9",
        15 November 2026): every key the checks can emit has a label, and every fixed code a value."""
        checks = ast.parse((ADDON / 'lib/checks.py').read_text())
        labels, values = literal_dict(checks, 'MEASURED_LABELS'), literal_dict(checks, 'MEASURED_VALUES')
        catalogue = literal_dict(checks, 'CATALOGUE')
        keys, codes, unread = measured_keys_and_codes(ADDON / 'lib/checks.py')
        more_keys, more_codes, more_unread = measured_keys_and_codes(ADDON / 'models/collect.py')
        # The only measured values not written as a dict: the certificate dry run's amounts and a
        # re-evaluated check's own measured values.
        self.assertEqual(unread + more_unread, ["dry.get('amounts', {})", "item['measured']"])
        services = ast.parse((ROOT / 'addons/jakh_operations/services.py').read_text())
        amounts = next(node for node in ast.walk(services) if isinstance(node, ast.FunctionDef) and node.name == 'certificate_amounts')
        returned = [node.value for node in ast.walk(amounts) if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)]
        self.assertEqual(len(returned), 1)
        keys |= more_keys | {key.value for key in returned[0].keys}
        self.assertIn('red_below', keys)
        self.assertIn('net_before_tax', keys)
        self.assertEqual(sorted(keys - labels), [], 'Measured keys without a label')
        self.assertEqual(sorted(labels - keys), [], 'Labels for keys no check emits')
        self.assertEqual(sorted((codes | more_codes) - values - catalogue), [], 'Fixed codes without a value text')
        # Codes that come from the record: the claim party and next step, and the company budget check.
        collect = (ADDON / 'models/collect.py').read_text()
        step = re.search(r"step = ('notice_due' if .*)", collect)
        self.assertIsNotNone(step)
        record_codes = constants(ast.parse(step.group(1), mode='eval').body, {}) - {None}
        record_codes |= selection_codes(ROOT / 'addons/jakh_operations/models/change_control.py', 'party')
        record_codes |= selection_codes(ROOT / 'addons/jakh_operations/models/cost_control.py', 'jakh_budget_check')
        self.assertEqual(sorted(record_codes - values), [], 'Record codes without a value text')
        selections = (ADDON / 'lib/checks.py').read_text()
        self.assertIn("MEASURED_SELECTIONS = {'state': 'state', 'stage': 'review_stage'}", selections)

    def test_data_files_use_odoo_20_access_letters(self):
        for line in (ADDON / 'security/ir.access.csv').read_text().splitlines()[1:]:
            operation = line.split(',')[4]
            self.assertRegex(operation, r'^[crud]+$')


if __name__ == '__main__':
    unittest.main()
