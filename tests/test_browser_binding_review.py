"""Regression checks for inherited model context, without a running database."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
tree = ast.parse((ROOT / 'scripts/verify_browser_bindings.py').read_text())
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'inspect_arch')
namespace = {}
exec(compile(ast.Module(body=[function], type_ignores=[]), '<binding-inspector>', 'exec'), namespace)
inspect_arch = namespace['inspect_arch']


class Model:
    def __init__(self, fields, methods=()):
        self._fields = fields
        for method in methods:
            setattr(self, method, lambda: None)


class BindingReview(unittest.TestCase):
    def inspect(self, xml, models):
        checks, failures = [], []
        inspect_arch(models, etree.fromstring(xml), 'parent', {}, checks, failures)
        return checks, failures

    def test_missing_inherited_search_field_is_rejected(self):
        _, failures = self.inspect('<search><field name="jakh_wbs_id"/></search>', {'parent': Model({})})
        self.assertEqual(failures[0]['missing_field'], 'jakh_wbs_id')

    def test_groupby_buttons_and_fields_use_related_model(self):
        relation = SimpleNamespace(type='many2one', comodel_name='child')
        models = {'parent': Model({'move_id': relation}),
                  'child': Model({'state': object()}, ('action_post',))}
        checks, failures = self.inspect('<list><groupby name="move_id"><field name="state"/><button type="object" name="action_post"/></groupby></list>', models)
        self.assertFalse(failures)
        self.assertEqual(checks[0]['model'], 'child')

    def test_nested_list_retains_parent_and_child_context(self):
        relation = SimpleNamespace(type='one2many', comodel_name='child')
        models = {'parent': Model({'line_ids': relation, 'name': object()}),
                  'child': Model({'quantity': object()})}
        _, failures = self.inspect('<form><field name="line_ids"><list><field name="quantity"/></list></field><field name="name"/></form>', models)
        self.assertFalse(failures)

    def test_missing_object_method_is_rejected(self):
        checks, failures = self.inspect('<form><button name="action_missing" type="object"/></form>', {'parent': Model({})})
        self.assertFalse(checks[0]['present'])
        self.assertEqual(failures[0]['name'], 'action_missing')

    def test_action_button_checks_actual_action_without_executing_it(self):
        class Actions:
            def browse(self, action_id):
                return SimpleNamespace(exists=lambda: action_id == 5)
        models = {'parent': Model({}), 'ir.actions.actions': Actions()}
        checks, failures = self.inspect('<form><button name="5" type="action"/><button name="6" type="action"/></form>', models)
        self.assertEqual([row['present'] for row in checks], [True, False])
        self.assertEqual(len(failures), 1)


if __name__ == '__main__':
    unittest.main()
