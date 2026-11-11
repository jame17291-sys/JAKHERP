"""Rendered cost-type overrun regression; no business database is touched."""
import ast
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from types import SimpleNamespace
import unittest

from lxml import html
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parents[1]


def renderer():
    tree = ast.parse((ROOT / 'addons/jakh_operations/models/cost_control.py').read_text())
    node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == '_cost_breakdown_row')
    scope = {'Markup': Markup, 'escape': escape, '_': lambda text: text}
    exec(compile(ast.Module(body=[node], type_ignores=[]), '<cost-breakdown>', 'exec'), scope)
    return scope['_cost_breakdown_row']


class Currency:
    env = SimpleNamespace(_=lambda text: text)

    def compare_amounts(self, left, right):
        rounded = lambda value: Decimal(str(value)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        return (rounded(left) > rounded(right)) - (rounded(left) < rounded(right))

    def format(self, value):
        return f'{value:,.2f} AED'


class BudgetOverrunPresentation(unittest.TestCase):
    def test_screenshot_actual_overruns_have_red_amount_and_explicit_label(self):
        render = renderer()
        for label, budget, actual, remaining in [('Labour', 600000, 707455.51, '-107,455.51 AED'),
                                                  ('Equipment', 50000, 877714.50, '-827,714.50 AED')]:
            row, exceeded = render(label, [budget, 0, 0, actual], Currency())
            doc = html.fromstring(str(row))
            self.assertTrue(exceeded)
            self.assertEqual(doc.get('class'), 'table-danger')
            self.assertEqual(doc.xpath('string(.//strong[@class="text-danger"])'), remaining)
            self.assertIn('Over budget', doc.text_content())

    def test_commitment_and_actual_are_not_double_counted_or_receipts_added(self):
        row, exceeded = renderer()('Material', [100, 110, 999, 105], Currency())
        self.assertTrue(exceeded)
        self.assertIn('-10.00 AED', row)
        self.assertNotIn('-115.00 AED', row)

    def test_available_zero_and_currency_rounding_do_not_raise_false_alerts(self):
        for actual in (50, 100, 100.001):
            row, exceeded = renderer()('Material', [100, 0, 0, actual], Currency())
            self.assertFalse(exceeded)
            self.assertNotIn('table-danger', row)
            self.assertNotIn('Over budget', row)

    def test_labels_and_formatted_values_remain_html_escaped(self):
        row, _ = renderer()('<img src=x>', [100, 0, 0, 110], Currency())
        self.assertNotIn('<img', row)
        self.assertIn('&lt;img', row)
