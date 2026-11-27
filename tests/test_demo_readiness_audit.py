"""Coverage audits must not manufacture empty screens from adjacent OR filters."""
import ast
from pathlib import Path
import unittest
from lxml import etree

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/audit_demo_readiness.py'


class DemoReadinessAudit(unittest.TestCase):
    def groups(self, xml):
        tree = ast.parse(SOURCE.read_text())
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'filter_groups')
        namespace = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(SOURCE), 'exec'), namespace)
        return namespace['filter_groups'](etree.fromstring(xml))

    def test_invoice_and_receipt_defaults_share_an_or_group(self):
        groups = self.groups('<search><filter name="invoice"/><filter name="receipt"/><separator/><filter name="posted"/></search>')
        self.assertEqual(groups['invoice'], groups['receipt'])
        self.assertNotEqual(groups['invoice'], groups['posted'])

    def test_nested_groups_and_search_fields_start_distinct_groups(self):
        groups = self.groups('<search><group><filter name="sale"/><filter name="purchase"/></group><group><filter name="active"/></group><field name="name"/><filter name="mine"/></search>')
        self.assertEqual(groups['sale'], groups['purchase'])
        self.assertEqual(len({groups['sale'], groups['active'], groups['mine']}), 3)

    def test_inventory_is_read_only_and_never_executes_actions(self):
        source = SOURCE.read_text()
        self.assertIn('SET TRANSACTION READ ONLY', source)
        self.assertIn('env.cr.rollback()', source)
        self.assertIn('model._abstract', source)
        calls = {node.func.attr for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
        self.assertFalse(calls & {'create', 'write', 'unlink', 'action_post', 'action_approve', 'send_mail', 'commit'})
        self.assertIn("'default_date_filters_require_browser_confirmation': True", source)


if __name__ == '__main__':
    unittest.main()
