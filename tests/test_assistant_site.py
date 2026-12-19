"""JAKH Assistant site notes and the release gate (addons/jakh_assistant/lib): checks that need no database.

Tickets JA-50 and JA-94 (the diary draft request and BOQ mapping), JA-57 (the release gate and the 10 Ask
number cases). The site notes model, screens and watches are covered by the addon's native tests.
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
sitenotes = importlib.import_module('jakh_assistant_core.sitenotes')
evaluation = importlib.import_module('jakh_assistant_core.evaluation')

BOQ = [{'id': 41, 'code': 'B1', 'name': 'Blockwork', 'unit': 'm2'}, {'id': 42, 'code': 'C1', 'name': 'Concrete', 'unit': 'm3'}]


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


def client_for(reply):
    return types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **r: Stream(reply))))


class SiteNotesTest(unittest.TestCase):
    def test_request_sends_boq_photos_and_one_strict_tool(self):
        built = sitenotes.request({'model': 'claude-opus-5-5', 'inference_geo': 'global'}, 'Masons did 40 m2', 'en', BOQ,
                                  'Earlier: rebar', [('image/jpeg', b'x' * 10), ('application/pdf', b'y'),
                                                     ('image/png', b'z' * (sitenotes.MAX_PHOTO_BYTES + 1))])
        self.assertEqual([tool['name'] for tool in built['tools']], ['site_diary'])
        self.assertTrue(built['tools'][0]['strict'])
        self.assertEqual(built['output_config'], {'effort': 'medium'})
        content = built['messages'][0]['content']
        self.assertIn('41 | B1 | Blockwork | m2', content[0]['text'])
        self.assertEqual(sum(block['type'] == 'image' for block in content), 1)   # PDFs and oversize photos left out

    def test_quantities_map_to_boq_items_or_become_questions(self):
        draft = {'work_done': [
            {'description': 'Blockwork', 'quantity': 40, 'unit': 'M2', 'boq_item_id': 41, 'location': None},
            {'description': 'Concrete', 'quantity': 5, 'unit': 'm2', 'boq_item_id': 42, 'location': None},
            {'description': 'Screed', 'quantity': 12, 'unit': 'm2', 'boq_item_id': 99, 'location': None},
            {'description': 'Clean-up', 'quantity': None, 'unit': None, 'boq_item_id': None, 'location': None}],
            'equipment': [{'name': 'scissor lift', 'idle_hours': 3, 'hired': None}], 'questions': ['Which floor?']}
        mapped, questions = sitenotes.map_work(draft, BOQ)
        self.assertEqual([line['boq_item_id'] for line in mapped['work_done']], [41, None, None, None])
        self.assertEqual(len(questions), 4)
        self.assertIn('Which floor?', questions)
        self.assertTrue(any('scissor lift' in question for question in questions))
        _mapped, arabic = sitenotes.map_work({'work_done': [{'description': 'لياسة', 'quantity': 3, 'unit': 'm2',
                                                            'boq_item_id': None}]}, BOQ, 'ar')
        self.assertIn('جدول الكميات', arabic[0])

    def test_call_tool_results(self):
        reply = {'content': [{'type': 'tool_use', 'id': 's1', 'name': 'site_diary', 'input': {'work_done': []}}],
                 'stop_reason': 'tool_use', 'model': 'claude-opus-5-5', 'usage': {'input_tokens': 10, 'output_tokens': 2}}
        found, rows, code = sitenotes.call_tool(client_for(reply), {'model': 'claude-opus-5-5'}, 'site_diary')
        self.assertEqual((found, code), ({'work_done': []}, ''))
        self.assertEqual(rows[0]['input'], 10)
        refused = dict(reply, stop_reason='refusal')
        self.assertEqual(sitenotes.call_tool(client_for(refused), {}, 'site_diary')[2], 'refusal')
        self.assertEqual(sitenotes.call_tool(client_for(dict(reply, content=[])), {}, 'site_diary')[2], 'no_result')

    def test_work_text(self):
        self.assertEqual(sitenotes.work_text({'work_done': [{'description': 'Blockwork', 'quantity': 40, 'unit': 'm2',
                                                             'location': 'Level 2'}]}), '- Blockwork (40 m2) at Level 2')


class ReleaseGateTest(unittest.TestCase):
    def grade(self, case_id, category, passed):
        return evaluation.Grade(case_id, category, passed, [] if passed else ['missing'])

    def test_strict_categories_must_pass_every_case(self):
        grades = [self.grade('a', 'numbers', True), self.grade('b', 'rights', False), self.grade('c', 'explain', False)]
        passed, reasons = evaluation.gate(grades)
        self.assertFalse(passed)
        self.assertEqual(len(reasons), 1)
        self.assertIn('b (rights)', reasons[0])

    def test_no_category_drops_more_than_three_points(self):
        grades = [self.grade('e%d' % n, 'explain', n < 9) for n in range(10)]        # 90%
        self.assertTrue(evaluation.gate(grades, {'explain': 92.0})[0])
        passed, reasons = evaluation.gate(grades, {'explain': 95.0})
        self.assertFalse(passed)
        self.assertIn('explain dropped 5.0 points', reasons[0])

    def test_the_case_set(self):
        cases = evaluation.load_cases(ROOT / 'tests/assistant_eval/cases')
        self.assertEqual(sum(case['category'] == 'numbers' for case in cases), 10)
        self.assertEqual(evaluation.self_test(cases), [])


if __name__ == '__main__':
    unittest.main()
