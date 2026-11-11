"""Regression for raw ORM actions bypassing native call_button view generation."""
import ast
import logging
import os
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get('JAKH_NATIVE_SOURCE'), 'Requires pinned native controller source')
class NativeJourneyActions(unittest.TestCase):
    def test_native_clean_action_generates_missing_views_without_widening_scope(self):
        source = Path(os.environ['JAKH_NATIVE_SOURCE']) / 'odoo/addons/web/controllers/utils.py'
        tree = ast.parse(source.read_text())
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name in ('clean_action', 'generate_views')]
        self.assertEqual(len(functions), 2)
        namespace = {'_logger': logging.getLogger(__name__)}
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), 'exec'), namespace)

        class ActionModel:
            _fields = {}

            def _get_readable_fields(self):
                return {'type', 'res_model', 'view_mode', 'views', 'res_id', 'domain', 'context', 'target'}

        env = {'ir.actions.act_window': ActionModel()}
        for mode in ('form', 'list,form'):
            action = {'type': 'ir.actions.act_window', 'res_model': 'jakh.wbs',
                      'view_mode': mode, 'domain': [('project_id', '=', 11)],
                      'context': {'create': False}, 'target': 'current'}
            self.assertNotIn('views', action, 'This was the raw RPC result that crashed the browser')
            cleaned = namespace['clean_action'](action, env)
            self.assertEqual(cleaned['views'], [(False, view) for view in mode.split(',')])
            self.assertEqual(cleaned['domain'], [('project_id', '=', 11)])
            self.assertEqual(cleaned['context'], {'create': False})

    def test_native_controller_cleans_button_results_but_not_plain_orm_results(self):
        source = Path(os.environ['JAKH_NATIVE_SOURCE']) / 'odoo/addons/web/controllers/dataset.py'
        tree = ast.parse(source.read_text())
        methods = {node.name: node for cls in tree.body if isinstance(cls, ast.ClassDef)
                   for node in cls.body if isinstance(node, ast.FunctionDef)}
        def calls(name):
            return [node.func.id for node in ast.walk(methods[name])
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
        self.assertIn('clean_action', calls('call_button'))
        self.assertNotIn('clean_action', calls('call_kw'))
