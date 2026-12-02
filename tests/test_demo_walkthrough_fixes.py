"""R43's demo phase (scripts/demo_walkthrough_fixes.py): demo only, as the platform owner, offline, no mail,
history never rewritten. Native behaviour: jakh_branding test_demo_walkthrough_fixes and tests/native_r43_rehearsal.py."""
import ast
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_walkthrough_fixes.py'


def constants():
    tree = ast.parse(SOURCE.read_text())
    scope = {}
    keep = {'KEY', 'PEOPLE', 'LATER_PEOPLE', 'ASSIGNMENTS', 'VENDOR', 'PRODUCT_CODES', 'WBS_CODES', 'STAFF_LOGIN'}
    body = [node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets)]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope, tree


class DemoWalkthroughFixes(unittest.TestCase):
    def test_choices(self):
        scope, tree = constants()
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.walkthrough_fixes.v1')
        written = next(node for node in tree.body if isinstance(node, ast.Assign) and node.targets[0].id == 'WRITTEN_FOR')
        self.assertEqual(ast.unparse(written.value), 'date(2026, 11, 10)')
        seed = (ROOT / 'scripts/seed_sales_demo.py').read_text()
        seed_people = ast.literal_eval(seed.split('PEOPLE = ', 1)[1].split('\n# The workflow roles', 1)[0])
        self.assertEqual(scope['PEOPLE'], seed_people, "the seed's fictional names, unchanged")
        presets = set()
        for path in ROOT.glob('addons/*/data/access_presets.xml'):
            presets |= set(re.findall(r'<field name="code">([a-z_]+)</field>', path.read_text()))
        self.assertEqual(set(scope['PEOPLE']) | set(scope['LATER_PEOPLE']), presets, 'every designation has a fictional name')
        names = list(scope['PEOPLE'].values()) + list(scope['LATER_PEOPLE'].values())
        self.assertEqual(len(names), len(set(names)))
        # Responsibility fields only: never who approved, decided, posted or created something.
        for model, field in scope['ASSIGNMENTS']:
            self.assertFalse(field.endswith(('_by', 'approved_by_id', 'create_uid', 'write_uid')) or 'decided' in field, field)
        self.assertEqual(scope['VENDOR'], ('Gulf Readymix Concrete', 'Gulf Building Supplies Trading'))
        self.assertTrue(all(code.startswith('SHOW-') for code in scope['PRODUCT_CODES']))
        self.assertTrue(all(old.startswith('SHOW-') and not new.startswith('SHOW-') for old, new in scope['WBS_CODES'].items()))
        self.assertEqual(scope['STAFF_LOGIN'], 'staff.')

    def test_boundaries(self):
        source = SOURCE.read_text()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'financial_baseline(env)', 'facts_changed(before, financial_baseline(env)', "'email': False", 'if prior:',
                     'env.cr.rollback()', 'inspect rather than repeat', 'replay = run(env)', "['jakh.access.setup'].create(",
                     "('tax_ids', '=', False)", 'not line.invoice_lines and not line.qty_invoiced', "_start(WRITTEN_FOR)"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('password', 'action_reset_password', 'su=True', 'send_invitation', '.unlink()', 'account_move SET', 'account_move_line SET',
                     "UPDATE res_users", 'jakh_view_as_demo = False', "'jakh_view_as_demo': False"):
            self.assertNotIn(term, code)
        tree = ast.parse(source)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        verify = ast.unparse(next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'verify'))
        self.assertNotIn('commit=True', verify)
        # The only accounting change allowed is the renamed supplier's stored display name on its documents.
        facts = source.split('def facts_changed(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn("{'invoice_partner_display_name', 'write_date', 'write_uid'}", facts)
        self.assertIn("old.get('commercial_partner_id') == partner_id", facts)


if __name__ == '__main__':
    unittest.main()
