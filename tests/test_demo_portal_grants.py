"""Portal demo grants (scripts/demo_portal_grants.py): the owner's recommended choices, only through the
normal grant and register actions. Native behaviour runs on a seeded synthetic demo for the R40 handover."""
import ast
from datetime import date
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_portal_grants.py'


def constants():
    tree = ast.parse(SOURCE.read_text())
    keep = {'KEY', 'PERSONAS', 'RFIS', 'SUBMITTAL', 'NCR'}
    body = [node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets)]
    scope = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope, tree


class DemoPortalGrants(unittest.TestCase):
    def test_owner_choices(self):
        scope, tree = constants()
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.portal_grants.v1')
        end = next(node for node in tree.body if isinstance(node, ast.Assign) and node.targets[0].id == 'END')
        self.assertEqual(ast.unparse(end.value), 'date(2027, 2, 12)')
        self.assertEqual({key: value[1] for key, value in scope['PERSONAS'].items()},
                         {'client': 'employer', 'consultant': 'engineer', 'supplier': 'supplier', 'subcontractor': 'subcontractor'})
        self.assertEqual(len(scope['RFIS']), 2)
        for text in [row['subject'] for row in scope['RFIS']] + [scope['SUBMITTAL']['subject'], scope['NCR']['name']]:
            self.assertTrue(text)
        self.assertIn('fictional', (scope['NCR']['name'] + scope['NCR']['description']).lower())

    def test_boundaries(self):
        source = SOURCE.read_text()
        # Demo only, normal owner, offline, no mail, financial facts compared, default rollback.
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'verify_financial_baseline(env, before)', "'send_invitation': False", "'level': 'reviewer'", "'date_to': END",
                     "c.actor('director')", "['jakh.external.access'].create(values).action_apply()", 'if prior:', 'env.cr.rollback()',
                     'inspect rather than repeat', 'replay = run(env)', "supplier_orders(env, user=p['sub_user'], tool='subcontract')"):
            self.assertIn(term, source)
        # Access only through Give portal access: never a direct membership or party write, never a password.
        code = source.split('"""', 2)[2]   # after the module docstring
        for term in ("['jakh.project.party.member'].create", "member.write(", "member.sudo().write", '.unlink(', 'password',
                     'action_reset_password', 'su=True', 'sudo().create('):
            self.assertNotIn(term, code)
        tree = ast.parse(source)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        verify = ast.unparse(next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'verify'))
        self.assertNotIn('commit=True', verify)
        # Firms without portal contacts are left alone: only the four personas' contacts are given access.
        grants = source.split('def grants(', 1)[1].split('def registers(', 1)[0]
        self.assertEqual(grants.count('give_access('), 3, 'subcontractor (party or new party) and the client end date only')
        self.assertIn('The consultant and the supplier are confirmed as they are.', grants)
        self.assertNotIn('search([', grants.replace("['jakh.project.party'].sudo().search([", ''))


if __name__ == '__main__':
    unittest.main()
