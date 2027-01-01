"""Run the addons' pure-Python unit tests in the portable suite (15 November 2026).

These two files deliberately import no Odoo: they load the estimate costing and the operations
calculation services by path. Odoo's runner only loads tests imported by an addon's
tests/__init__.py, and nothing else ran them, so their 27 tests could break unnoticed.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STANDALONE = (
    'addons/jakh_estimate/tests/test_costing_standalone.py',
    'addons/jakh_operations/tests/test_services.py',
    'addons/jakh_einvoice/tests/test_lib_standalone.py',
    'addons/jakh_steel/tests/test_lib_standalone.py',
)


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite(tests)
    for relative in STANDALONE:
        path = ROOT / relative
        spec = importlib.util.spec_from_file_location('jakh_standalone_' + path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        suite.addTests(loader.loadTestsFromModule(module))
    return suite


class StandaloneFilesStayOutsideOdoo(unittest.TestCase):
    def test_files_exist_and_import_no_odoo(self):
        for relative in STANDALONE:
            with self.subTest(file=relative):
                source = (ROOT / relative).read_text()
                self.assertNotIn('import odoo', source)
                self.assertNotIn('from odoo', source)
