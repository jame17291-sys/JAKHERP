"""Presentation cleanup must never relax the preservation of financial facts."""
import ast
import copy
from pathlib import Path
import re
from types import SimpleNamespace
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/expand_sales_demo.py'


def functions():
    tree = ast.parse(SOURCE.read_text())
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                and node.name in {'clean_label', 'verify_financial_baseline'}]
    namespace = {'re': re, 'RecoveryRejected': RuntimeError}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(SOURCE), 'exec'), namespace)
    return namespace


class TestDemoExpansion(unittest.TestCase):
    def test_labels_remove_markers_and_keep_real_words_and_document_ids(self):
        clean = functions()['clean_label']
        for old, expected in [('JAKH Demo Contracting LLC', 'JAKH Contracting LLC'),
                              ('Falcon Motors (Demo)', 'Falcon Motors'),
                              ('Demo | Site induction', 'Site induction'),
                              ('Demobilisation — PR-0024', 'Demobilisation — PR-0024'),
                              ('Demonstration policy', 'Demonstration policy')]:
            with self.subTest(old=old):
                self.assertEqual(clean(old), expected)
                self.assertEqual(clean(expected), expected)

    def check(self, before, after):
        namespace = functions()
        namespace['financial_baseline'] = lambda env: after
        return namespace['verify_financial_baseline'](SimpleNamespace(flush_all=lambda: None), before)

    def baseline(self):
        return {'account_move': {1: {'invoice_partner_display_name': 'Coastline (Demo)', 'write_date': 'old', 'balance': 250, 'state': 'posted'}},
                'account_move_line': {2: {'balance': 250}}, 'jakh_project_control_entry': {3: {'amount': 250}}}

    def test_only_expected_invoice_partner_label_propagation_is_allowed(self):
        before = self.baseline(); after = copy.deepcopy(before)
        after['account_move'][1].update(invoice_partner_display_name='Coastline', write_date='new')
        after['account_move'][4] = {'balance': 99}
        result = self.check(before, after)
        self.assertTrue(result['accounting_and_project_facts_unchanged'])
        self.assertEqual(result['invoice_partner_labels_updated'], 1)

    def test_changed_amounts_states_and_unrelated_labels_are_rejected(self):
        for table, ident, field, value in [('account_move', 1, 'balance', 251), ('account_move', 1, 'state', 'draft'),
                                          ('account_move', 1, 'invoice_partner_display_name', 'Another supplier'),
                                          ('account_move_line', 2, 'balance', 251), ('jakh_project_control_entry', 3, 'amount', 251),
                                          ('account_move', 1, 'write_date', 'new')]:
            with self.subTest(table=table, field=field):
                before = self.baseline(); after = copy.deepcopy(before); after[table][ident][field] = value
                with self.assertRaises(RuntimeError): self.check(before, after)

    def test_deleted_financial_source_is_rejected(self):
        before = self.baseline(); after = copy.deepcopy(before); del after['account_move_line'][2]
        with self.assertRaises(RuntimeError): self.check(before, after)


if __name__ == '__main__':
    unittest.main()
