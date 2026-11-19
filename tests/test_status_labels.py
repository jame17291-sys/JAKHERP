"""R45 (19 November 2026): every JAKH status field reads "Status", never the engine's fallback "State".

A selection field named state without a label is shown, and tracked in each record's history, as "State". The owner
deferred the rename out of R44: every JAKH model now names it "Status" (an extension of another module's field keeps
that field's label), and each module's Arabic catalogue gives those fields "الحالة" under "Status".
"""
import ast
from pathlib import Path
import unittest

import polib

ROOT = Path(__file__).resolve().parents[1]
ADDONS = ROOT / 'addons'


def state_fields():
    """(module, model, label) for every JAKH selection field named state defined on a model of its own."""
    found = []
    for path in sorted(ADDONS.glob('*/**/*.py')):
        if '/tests/' in str(path) or '/migrations/' in str(path):
            continue
        for cls in [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.ClassDef)]:
            assigns = {n.targets[0].id: n.value for n in cls.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
            field = assigns.get('state')
            name = assigns.get('_name')
            if not (isinstance(field, ast.Call) and getattr(field.func, 'attr', None) == 'Selection' and isinstance(name, ast.Constant)):
                continue
            label = next((kw.value.value for kw in field.keywords if kw.arg == 'string'), None)
            if label is None and len(field.args) > 1 and isinstance(field.args[1], ast.Constant):
                label = field.args[1].value
            found.append((path.relative_to(ADDONS).parts[0], name.value, label))
    return found


class TestStatusLabels(unittest.TestCase):
    def test_no_status_field_falls_back_to_state(self):
        fields = state_fields()
        self.assertGreaterEqual(len(fields), 70)
        self.assertEqual([f for f in fields if f[2] in (None, 'State')], [])
        self.assertGreaterEqual(sum(1 for f in fields if f[2] == 'Status'), 70)

    def test_arabic_reads_status_for_each_field(self):
        for module, model, label in state_fields():
            if label != 'Status':
                continue
            reference = 'model:ir.model.fields,field_description:%s.field_%s__state' % (module, model.replace('.', '_'))
            with self.subTest(field=reference):
                catalog = polib.pofile(str(ADDONS / module / 'i18n/ar.po'))
                entries = [e for e in catalog if (reference, '') in e.occurrences]
                self.assertEqual([(e.msgid, e.msgstr) for e in entries], [('Status', 'الحالة')])


if __name__ == '__main__':
    unittest.main()
