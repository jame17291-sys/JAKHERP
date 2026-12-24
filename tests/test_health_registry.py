"""The rules of a health check's answer, without a database (addons/jakh_health/lib/registry.py)."""
import importlib.util
from pathlib import Path
import sys
import unittest

PATH = Path(__file__).resolve().parents[1] / 'addons/jakh_health/lib/registry.py'
spec = importlib.util.spec_from_file_location('jakh_health_registry', PATH)
R = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = R
spec.loader.exec_module(R)


def check(code='A1', **values):
    return R.Check(**{'code': code, 'area': 'access', 'severity': 'medium', 'name': code, 'method': '_x', **values})


class HealthRegistry(unittest.TestCase):
    def test_a_wrong_declaration_is_refused(self):
        for values in ({'code': 'a1'}, {'code': 'A'}, {'area': 'other'}, {'severity': 'bad'}, {'method': 'public'},
                       {'thresholds': {'most': 2.5}}, {'thresholds': {'most': -1}}, {'thresholds': {'most': True}}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                check(**values)

    def test_checks_run_in_code_order_and_a_code_is_used_once(self):
        self.assertEqual([c.code for c in R.ordered([check('B1'), check('A10'), check('A2')])], ['A2', 'A10', 'B1'])
        with self.assertRaisesRegex(ValueError, 'A1'):
            R.ordered([check(), check()])

    def test_answers(self):
        self.assertEqual(R.plain(check(), R.not_applicable())['result'], 'not_applicable')
        self.assertEqual(R.plain(check(), R.found([]))['result'], 'passed')
        answer = R.plain(check(), R.found([R.Item('m', 1), R.Item('m', 2, severity='high')]))
        self.assertEqual((answer['result'], answer['severity'], answer['total']), ('problems', 'high', 2))
        self.assertEqual([item['res_id'] for item in answer['items']], [2, 1])

    def test_an_answer_that_breaks_a_rule_is_refused(self):
        for outcome in (None, True, [], R.found([R.Item('m')]), R.found([R.Item('m', 1), R.Item('m', 1)]),
                        R.found([R.Item('m', 1)], total=0), R.found([], total=3), R.found([R.Item('m', 1, severity='bad')]),
                        R.found([R.Item('m', 1, facts={'total': 12.5})]), R.found([R.Item('m', key=(1,))])):
            with self.subTest(outcome=outcome), self.assertRaises(ValueError):
                R.plain(check(), outcome)

    def test_keys(self):
        first, changed = R.Item('m', 1, facts={'a': 1, 'b': 2}), R.Item('m', 1, facts={'b': 2, 'a': 1}, amount=5)
        self.assertEqual(R.stable_key('A1', first), R.stable_key('A1', changed))
        self.assertNotEqual(R.stable_key('A1', first), R.stable_key('A2', first))
        self.assertNotEqual(R.stable_key('A1', first), R.stable_key('A1', R.Item('m', 1, key=('x',))))
        self.assertNotEqual(R.facts_key(first), R.facts_key(changed))
        self.assertEqual(R.facts_key(first), R.facts_key(R.Item('m', 1, facts={'b': 2, 'a': 1})))


if __name__ == '__main__':
    unittest.main()
