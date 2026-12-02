"""R45 demo phase for walkthrough findings 15 and 16 (scripts/demo_r45_walkthrough.py), without a database.

The phase gives the demonstration's purchase orders a creation date one to four days before their approval (so "Days to
Order" is a real, positive figure) and removes "(Demo)" from contact names and resume lines. Its rules are checked here;
the phase itself was rehearsed on a copy of the R44 rehearsal database (handover/search-navigation-r45-2026-11-18).
"""
import ast
import importlib.util
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r45_walkthrough.py'


def load():
    stubs = {}
    odoo = ModuleType('odoo')
    exceptions = ModuleType('odoo.exceptions')
    exceptions.UserError = type('UserError', (Exception,), {})
    tools = ModuleType('odoo.tools')
    tools.SQL = lambda *args: args
    stubs.update({'odoo': odoo, 'odoo.exceptions': exceptions, 'odoo.tools': tools})
    for name, attr in (('expand_sales_demo', 'financial_baseline'), ('extend_demo_readiness', 'require_demo'),
                       ('seed_construction_demo', 'offline_only')):
        module = ModuleType(name)
        setattr(module, attr, lambda *args, **kwargs: None)
        stubs[name] = module
    spec = importlib.util.spec_from_file_location('demo_r45_walkthrough', SOURCE)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    return module


PHASE = load()


class TestDemoR45Walkthrough(unittest.TestCase):
    def test_orders_are_created_a_few_days_before_approval(self):
        leads = {PHASE.lead_days(order_id) for order_id in range(1, 200)}
        self.assertEqual(leads, {1, 2, 3, 4})

    def test_suffix_is_removed_only_at_the_end(self):
        self.assertEqual(PHASE.plain_name('Silver Palm Investments (Demo)'), 'Silver Palm Investments')
        self.assertEqual(PHASE.plain_name('Titan Piling & Shoring (Demo)'), 'Titan Piling & Shoring')
        self.assertEqual(PHASE.plain_name('Demo Hall Contracting'), 'Demo Hall Contracting')

    def test_only_the_renamed_contacts_display_name_may_change_in_accounting(self):
        renamed = [{'id': 7, 'from': 'Coastline (Demo)', 'to': 'Coastline'}]
        before = {'account_move': {1: {'partner_id': 7, 'commercial_partner_id': 7, 'invoice_partner_display_name': 'Coastline (Demo)',
                                       'write_date': 'old', 'amount_total': 100}}, 'account_move_line': {}, 'jakh_project_control_entry': {}}
        after = {'account_move': {1: dict(before['account_move'][1], invoice_partner_display_name='Coastline', write_date='new')},
                 'account_move_line': {}, 'jakh_project_control_entry': {}}
        self.assertEqual(PHASE.facts_changed(before, after, renamed), {1})
        amount = {'account_move': {1: dict(after['account_move'][1], amount_total=101)}, 'account_move_line': {}, 'jakh_project_control_entry': {}}
        self.assertIsInstance(PHASE.facts_changed(before, amount, renamed), str)
        other = {'account_move': {1: dict(after['account_move'][1], partner_id=9, commercial_partner_id=9)},
                 'account_move_line': {}, 'jakh_project_control_entry': {}}
        before_other = {'account_move': {1: dict(before['account_move'][1], partner_id=9, commercial_partner_id=9)},
                        'account_move_line': {}, 'jakh_project_control_entry': {}}
        self.assertIsInstance(PHASE.facts_changed(before_other, other, renamed), str, 'another contact\'s bill may not change')

    def test_phase_shape(self):
        source = SOURCE.read_text()
        self.assertIn("KEY = 'jakh.sales_demo.r45_walkthrough.v1'", source)
        for needle in ('def run(env, *, commit=False)', 'def verify(env)', 'require_demo(env)', 'offline_only()',
                       "'_notify_thread'", 'already_present', 'company_partners'):
            self.assertIn(needle, source)

    def test_no_demo_tool_writes_the_suffix(self):
        """The tools that write names (seeds and demo phases) never put "(Demo)" in a value; mentions in comments
        and docstrings of earlier releases stay as written."""
        for path in sorted((ROOT / 'scripts').glob('*.py')):
            if path.name == SOURCE.name:
                continue
            tree = ast.parse(path.read_text())
            docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                          if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body
                          and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                    with self.subTest(script=path.name):
                        self.assertNotRegex(node.value, r'\(Demo\)')


if __name__ == '__main__':
    unittest.main()
