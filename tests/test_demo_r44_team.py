"""R44 "My team": the demo phase (scripts/demo_r44_team.py) and the read-only acceptance (deploy/release/r44_checks/team.py).

Static checks: demo only, as the platform owner, offline, no mail, accounting never touched, verification and acceptance
read-only. Native behaviour: jakh_resources test_my_team (page, smart button, plant figure, demo helpers)."""
import ast
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_team.py'
CHECK = ROOT / 'deploy/release/r44_checks/team.py'


def tree():
    return ast.parse(SOURCE.read_text())


def constants(names):
    body = [node for node in tree().body if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id in names for target in node.targets)]
    scope = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope


def function(name):
    return ast.unparse(next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == name))


class DemoR44Team(unittest.TestCase):
    def test_choices(self):
        scope = constants({'KEY', 'FEATURE', 'COLLEAGUES', 'STAFF_LOGIN', 'VIEW_AS_LOGIN', 'MANAGER_POSITIONS', 'APPROVERS', 'STAGES', 'LANGUAGES'})
        self.assertEqual((scope['KEY'], scope['FEATURE']), ('jakh.sales_demo.r44_team.v1', 'team'))
        view_as = (ROOT / 'addons/jakh_branding/models/view_as.py').read_text()
        self.assertIn("COLLEAGUES_PARAMETER = '%s'" % scope['COLLEAGUES'], view_as, "the colleagues R44's View-as phase records")
        self.assertIn("COLLEAGUE_PREFIX = '%s'" % scope['STAFF_LOGIN'], view_as)
        self.assertIn("LOGIN_PREFIX = '%s'" % scope['VIEW_AS_LOGIN'], view_as)
        self.assertEqual(set(scope['MANAGER_POSITIONS']), {'director', 'cfo', 'commercial_manager', 'hr_manager', 'purchase_manager',
                                                          'quality_hse', 'plant_manager'})
        self.assertEqual(scope['APPROVERS'], ('leave_manager_id', 'expense_manager_id', 'attendance_manager_id'))
        self.assertEqual(set(scope['STAGES']), {'draft', 'submitted', 'approved', 'refused'}, 'never posted or paid')
        self.assertEqual(scope['LANGUAGES'], ('en_US', 'ar_001'))

    def test_boundaries(self):
        source = SOURCE.read_text()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     "patch.object(type(env['hr.expense']), '_create_move', lambda self: None)",
                     "patch.object(type(env['hr.expense']), '_send_submitted_expenses_mail', lambda self: None)",
                     'before = financial_baseline(env)', 'if financial_baseline(env) != before:', 'mail_before', 'if prior:',
                     'env.cr.rollback()', 'inspect rather than repeat', 'replay = run(env)', '_prepared_user(preset)',
                     'would gain access its View-as account did not have', 'plant_after != plant_before'):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('action_post', 'action_reset_password', 'send_invitation', '.unlink()', 'account_move SET', 'account_move_line SET',
                     "env['mail.activity']", 'jakh_view_as_demo = False', "'jakh_view_as_demo': False", "'group_ids'", 'su=True',
                     'action_register_payment', 'UPDATE '):
            self.assertNotIn(term, code)
        run = next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        body = function('run')
        for key in ("'stage': FEATURE", "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                    "dict(result, already_present=True)"):
            self.assertIn(key, body)
        verify = function('verify')
        self.assertNotIn('commit=True', verify)
        for key in ("'stage': FEATURE + '-verification'", "'new_rows_created': 0", "'read_only_transaction': True"):
            self.assertIn(key, verify)
        for helper in ('verify', 'unreadable', 'team_page', 'plant_kpi', 'view_as_accounts', 'colleagues_of'):
            text = function(helper)
            for term in ('.write(', '.create(', 'set_str', '.commit(', '_do_approve', 'action_submit'):
                self.assertNotIn(term, text, (helper, term))

    def test_acceptance_is_read_only_and_prefixed(self):
        scope = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), scope)
        check = scope['CHECK']
        compile(check, 'team-check', 'exec')
        for term in ('.write(', '.create(', '.unlink(', '.commit(', 'set_param', 'set_str', 'sudo().write', 'UPDATE ', 'INSERT ', 'DELETE '):
            self.assertNotIn(term, check)
        self.assertIn('env.cr.rollback()', check)
        self.assertIn('env.invalidate_all()', check)
        self.assertIn("'20.0.1.22.0'", check)
        self.assertTrue(check.strip().splitlines()[-1].endswith("'read_only': True}"))
        assigned = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual({name for name in assigned if not name.startswith('r44team_')}, {'r44_team'})
        for message in re.findall(r"assert [^\n]+?, \\?\s*'([^']+)'", check):
            self.assertTrue(message.startswith('team:'), message)
        manifest = ast.literal_eval((ROOT / 'addons/jakh_resources/__manifest__.py').read_text())
        # This check keeps its historical R44 pin; later source must retain at least that version.
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (20, 0, 1, 22, 0))

    def test_page_has_no_menu_and_owns_its_scrolling(self):
        views = (ROOT / 'addons/jakh_resources/views/my_team_views.xml').read_text()
        self.assertIn('<field name="tag">jakh_my_team</field>', views)
        self.assertNotIn('<menuitem', views)
        template = (ROOT / 'addons/jakh_resources/static/src/my_team.xml').read_text()
        self.assertIn('<main class="jakh-my-team jakh-scroll-root o_action"', template)
        self.assertNotIn('Odoo', template + views + (ROOT / 'addons/jakh_resources/models/my_team.py').read_text())

    def test_stylesheet_compiles_and_mirrors(self):
        """The native asset compiler (libsass) must compile the page's stylesheet: CSS min() is passed through, and
        only logical properties are used so the Arabic page mirrors."""
        try:
            import sass
        except ImportError:
            self.skipTest('Optional libsass compiler is not installed')
        path = ROOT / 'addons/jakh_resources/static/src/my_team.scss'
        css = sass.compile(filename=str(path), output_style='expanded')
        self.assertIn('minmax(min(100%, 360px), 1fr)', css)
        for physical in ('margin-left', 'margin-right', 'padding-left', 'padding-right', 'text-align: left', 'text-align: right',
                         'border-left', 'border-right', ' left:', ' right:'):
            self.assertNotIn(physical, css)


if __name__ == '__main__':
    unittest.main()
