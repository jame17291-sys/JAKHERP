"""A model extension must load after the model it extends (HR Phase 1, December 2026).

Odoo registers model classes in the order Python defines them. A module imported early (for a helper function) also
defines its classes early, so an extension of a model defined later in the addon fails the install with "Model ...
does not exist in registry". HR-03 did this once; this test follows the imports as Python does and finds it first.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def model_class(node):
    values = {}
    for statement in node.body:
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and getattr(statement.targets[0], 'id', '') in ('_name', '_inherit')):
            items = statement.value.elts if isinstance(statement.value, (ast.List, ast.Tuple)) else [statement.value]
            values[statement.targets[0].id] = {item.value for item in items if isinstance(item, ast.Constant)}
    return values.get('_name', set()), values.get('_inherit', set())


def violations(folder):
    own = set()
    for path in folder.glob('*.py'):
        for node in ast.parse(path.read_text(encoding='utf-8')).body:
            if isinstance(node, ast.ClassDef):
                own |= model_class(node)[0]
    defined, loaded, found = set(), set(), []

    def load(name):
        path = folder / (name + '.py')
        if name in loaded or not path.exists():
            return
        loaded.add(name)
        for node in ast.parse(path.read_text(encoding='utf-8')).body:
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                for target in ([node.module.split('.')[0]] if node.module else [alias.name for alias in node.names]):
                    load(target)
            elif isinstance(node, ast.ClassDef):
                names, inherits = model_class(node)
                found.extend('%s extends %s before it is defined' % (name, model)
                             for model in sorted(inherits - names - defined) if model in own)
                defined.update(names)

    load('__init__')
    return found


class ModelLoadOrder(unittest.TestCase):
    def test_extensions_load_after_their_models(self):
        for init in sorted(ROOT.glob('addons/*/models/__init__.py')):
            with self.subTest(addon=init.parent.parent.name):
                self.assertEqual(violations(init.parent), [])

    def test_the_check_finds_an_early_extension(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / '__init__.py').write_text('from . import base\nfrom . import extension\n')
            (folder / 'base.py').write_text('from .extension import helper\n\nclass Slip:\n    _name = "x.slip"\n')
            (folder / 'extension.py').write_text('def helper():\n    pass\n\nclass Slip:\n    _inherit = "x.slip"\n')
            self.assertEqual(violations(folder), ['extension extends x.slip before it is defined'])


if __name__ == '__main__':
    unittest.main()
