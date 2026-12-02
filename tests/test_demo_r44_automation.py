"""R44's Studio part 2 demo phase (scripts/demo_r44_automation.py): demo only, as the platform owner, offline, no mail,
accounting never touched, verification read-only. Native behaviour: jakh_designer test_automation."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_automation.py'


def function(tree, name):
    return ast.unparse(next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name))


class DemoR44Automation(unittest.TestCase):
    def test_choices(self):
        tree = ast.parse(SOURCE.read_text())
        scope = {}
        keep = {'KEY', 'PM_LOGIN', 'WINDOWS', 'SHARE_WITH', 'PO_SPEC', 'PROJECT_SPEC', 'TODO', 'PROCUREMENT_LOGIN'}
        body = [node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets)]
        exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.r44_automation.v1')
        self.assertEqual(scope['PM_LOGIN'], 'staff.project_manager', "R43's named project manager")
        self.assertEqual(scope['WINDOWS'], (30, 60, 90, 180, 365))
        self.assertTrue(all('.display_name' in key for key in scope['PO_SPEC']['columns'][1:3]), 'linked columns: vendor and buyer')
        self.assertIn('amount_untaxed', scope['PO_SPEC']['columns'])
        self.assertEqual(scope['SHARE_WITH'], {'purchase.order': ('procurement', 'purchase_manager'),
                                               'project.project': ('project_manager', 'director')},
                         'each report goes to designations whose own rights read its records')

    def test_boundaries(self):
        source = SOURCE.read_text()
        tree = ast.parse(source)
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'financial_baseline(env)', 'if financial_baseline(env) != before:', 'if prior:', 'env.cr.rollback()',
                     'inspect rather than repeat', 'replay = run(env)', "set_stage(saved['id'], 'live')", "'catch_up': True"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('sudo().write', 'su=True', '.unlink()', 'account_move', 'UPDATE ', 'group_ids', "'kind': 'email'", "'notify': True",
                     "'kind': 'submit'", "'kind': 'set'", 'send_mail'):
            self.assertNotIn(term, code)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        verify = function(tree, 'verify')
        self.assertNotIn('commit=True', verify)
        for term in ('.write(', '.create(', 'set_str', 'save_rule', 'save_report', 'set_stage', 'run_rule_now', 'export_'):
            self.assertNotIn(term, verify, term)


if __name__ == '__main__':
    unittest.main()
