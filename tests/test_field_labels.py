"""JAKH's own fields carry a written label (18 December 2026).

A field without one gets a label made from its code name, so "Group by", the custom filter, export and error
messages showed "Jakh Request", "Jakh Finance Scope" and the like, and Arabic read "صلاحيات جاخ مُدارة".
Counters and helper values that are never stored are left out: no list can group or filter by them.
"""
import ast
from pathlib import Path
import re
import unittest

ADDONS = Path(__file__).resolve().parents[1] / 'addons'
# Where a relational field's label may be given without a keyword (the engine's argument order).
STRING_POSITION = {'Many2one': 1, 'One2many': 2, 'Selection': 1, 'Reference': 1}


def unlabelled_jakh_fields():
    found = []
    for source in sorted(ADDONS.rglob('*.py')):
        parts = source.relative_to(ADDONS).parts
        if 'tests' in parts or 'migrations' in parts:
            continue
        for node in ast.walk(ast.parse(source.read_text(), filename=str(source))):
            if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id.startswith('jakh_')):
                continue
            func = node.value.func
            if not (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == 'fields'):
                continue
            kind, args = func.attr, node.value.args
            keywords = {k.arg: k.value for k in node.value.keywords}
            position = 4 if kind == 'Many2many' and len(args) > 2 else (1 if kind == 'Many2many' else STRING_POSITION.get(kind, 0))
            labelled = 'string' in keywords or (len(args) > position and isinstance(args[position], ast.Constant))
            stored = 'compute' not in keywords or (isinstance(keywords.get('store'), ast.Constant) and keywords['store'].value)
            if not labelled and 'related' not in keywords and stored:
                found.append(f'{source.relative_to(ADDONS)}:{node.lineno} {node.targets[0].id}')
    return found


class FieldLabels(unittest.TestCase):
    def test_every_stored_jakh_field_has_a_written_label(self):
        self.assertEqual(unlabelled_jakh_fields(), [])

    def test_no_arabic_label_keeps_a_code_name(self):
        for catalog in sorted(ADDONS.glob('*/i18n/ar.po')):
            text = catalog.read_text()
            with self.subTest(catalog=catalog.parent.parent.name):
                self.assertNotIn('جاخ', text, 'JAKH is written in Latin letters, as in the rest of the product')
                for block in text.split('\n\n'):
                    if 'field_description:' in block and re.search(r'^msgid "Jakh [A-Z]', block, re.M):
                        stored = [line for line in block.splitlines() if line.startswith('#: model:')]
                        self.fail(f'Field label made from a code name: {stored[0]}')


    def test_engine_labels_left_in_english_have_arabic(self):
        """Owner, 18 December 2026: built-in labels such as "Receipt Status" read English on Arabic screens. The
        engine's catalogs of the 12 October 2026 build leave about 800 such labels empty; jakh_branding supplies
        them (most from the engine's own later catalogs, the rest written for JAKH)."""
        catalog = (ADDONS / 'jakh_branding/i18n/ar.po').read_text()
        block = re.search(r'#: model:ir.model.fields,field_description:purchase.field_purchase_order__receipt_status\n'
                          r'msgid "Receipt Status"\nmsgstr "([^"]+)"', catalog)
        self.assertIsNotNone(block)
        self.assertEqual(block.group(1), 'حالة الاستلام')
        engine_refs = re.findall(r'^#: model:ir\.model\.fields(?:\.selection)?,(?:field_description|name):(?!jakh_)', catalog, re.M)
        self.assertGreater(len(engine_refs), 1000)

if __name__ == '__main__':
    unittest.main()
