"""Every literal maintained window action is safe for both ORM and button dispatch."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WindowActionContracts(unittest.TestCase):
    def test_all_literal_window_actions_declare_views(self):
        checked = 0
        for path in (ROOT / 'addons').rglob('*.py'):
            if 'tests' in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, ast.Dict):
                    continue
                values = {key.value: value for key, value in zip(node.keys, node.values)
                          if isinstance(key, ast.Constant)}
                kind = values.get('type')
                if not isinstance(kind, ast.Constant) or kind.value != 'ir.actions.act_window':
                    continue
                with self.subTest(path=str(path.relative_to(ROOT)), line=node.lineno):
                    self.assertIn('views', values, 'Raw RPC callers must receive the native action-manager contract')
                    mode = values.get('view_mode')
                    views = values.get('views')
                    if isinstance(mode, ast.Constant) and isinstance(views, (ast.List, ast.Tuple)):
                        try:
                            declared = ast.literal_eval(views)
                        except (ValueError, TypeError):
                            continue
                        self.assertEqual([view[1] for view in declared], mode.value.split(','))
                checked += 1
        self.assertGreaterEqual(checked, 70)

    def test_switching_a_linked_action_to_form_updates_its_views_together(self):
        found = 0
        for path in (ROOT / 'addons').rglob('*.py'):
            if 'tests' in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.func.attr != 'update':
                    continue
                keywords = {keyword.arg: keyword.value for keyword in node.keywords}
                if 'view_mode' in keywords:
                    with self.subTest(path=str(path.relative_to(ROOT)), line=node.lineno):
                        self.assertIn('views', keywords)
                        self.assertEqual([item[1] for item in ast.literal_eval(keywords['views'])],
                                         ast.literal_eval(keywords['view_mode']).split(','))
                    found += 1
        self.assertGreaterEqual(found, 1)
