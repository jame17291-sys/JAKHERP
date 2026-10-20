"""Pinned hook replacement retains its complete upstream implementation."""
import os
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'addons/jakh_branding/static/src'
HEADER = '/** @odoo-module alias=@spreadsheet/hooks default=0 **/\n'


class TestSpreadsheetHookIdentity(unittest.TestCase):
    def test_named_module_alias_preserves_complete_export_namespace(self):
        source = (ASSETS / 'spreadsheet_hooks.js').read_text()
        self.assertTrue(source.startswith(HEADER))
        self.assertEqual(source.count('_t("JAKH ERP Spreadsheet")'), 2)
        self.assertIn('export function useSpreadsheetNotificationStore()', source)

    @unittest.skipUnless(os.environ.get('JAKH_NATIVE_SOURCE'), 'Requires pinned native source')
    def test_copy_changes_only_alias_header_and_two_title_literals(self):
        native = Path(os.environ['JAKH_NATIVE_SOURCE'])
        original = (native / 'odoo/addons/spreadsheet/static/src/hooks.js').read_text()
        source = (ASSETS / 'spreadsheet_hooks.js').read_text()
        self.assertEqual(source[len(HEADER):].replace('_t("JAKH ERP Spreadsheet")', '_t("Odoo Spreadsheet")'), original)
        # Exact equality also retains every upstream comment/license header,
        # callback, body, confirmation choice and close handler.
        sys.path.insert(0, str(native))
        from odoo.tools.js_transpiler import transpile_javascript
        transpiled = transpile_javascript('/jakh_branding/static/src/spreadsheet_hooks.js', source)
        self.assertIn('odoo.define(`@spreadsheet/hooks`,', transpiled)
        self.assertIn("return require('@jakh_branding/spreadsheet_hooks');", transpiled)
        self.assertNotIn("return require('@jakh_branding/spreadsheet_hooks')[Symbol.for(\"default\")];", transpiled)
        self.assertIn('__exports.useSpreadsheetNotificationStore = useSpreadsheetNotificationStore', transpiled)


if __name__ == '__main__':
    unittest.main()
