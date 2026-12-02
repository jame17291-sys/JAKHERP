"""R44 activity clock (jakh_branding models/activity_clock.py, scripts/demo_r44_clock.py, deploy/release/r44_checks/clock.py):
static boundaries. Native behaviour: jakh_branding test_activity_clock; panel: tests/test_activity_clock_frontend.mjs."""
import ast
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'addons/jakh_branding/models/activity_clock.py'
CONTROLLER = ROOT / 'addons/jakh_branding/controllers/activity_clock.py'
PHASE = ROOT / 'scripts/demo_r44_clock.py'
CHECK = ROOT / 'deploy/release/r44_checks/clock.py'


def function(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.unparse(node)
    raise AssertionError(name)


class R44ActivityClock(unittest.TestCase):
    def test_least_privilege_in_the_clock(self):
        source = MODEL.read_text()
        tree = ast.parse(source)
        # sudo only for configuration (menus, record type names) and the names of record types carrying activities.
        for line in source.splitlines():
            if '.sudo()' in line:
                self.assertRegex(line, r"ir\.ui\.menu|ir\.model|Activity\.sudo\(\)\._read_group\(others \+ \[\('res_model', '!=', False\)\], \['res_model'\]\)", line)
        others = function(tree, '_jakh_activity_clock_others')
        self.assertIn("Activity._read_group(others + [('res_model', 'in', chunk)]", others, 'counts read as the user, through the activity rule')
        self.assertIn("allowed_company_ids=user.company_ids.ids", others, "only the user's own companies")
        self.assertIn("has_access('read')", others)
        self.assertIn('MAX_COMODELS_FOR_DOMAIN', others)
        for term in ('.write(', '.create(', '.unlink(', 'SQL(', 'cr.execute'):
            self.assertNotIn(term, source, term)
        controller = CONTROLLER.read_text()
        self.assertIn('allowed_company_ids=request.env.user.company_ids.ids', controller)
        self.assertIn('request.update_env(context=context)', controller, 'the request context is restored')

    def test_demo_phase_boundaries(self):
        source = PHASE.read_text()
        tree = ast.parse(source)
        scope = {}
        exec(compile(ast.Module(body=[node for node in tree.body if isinstance(node, ast.Assign)], type_ignores=[]), str(PHASE), 'exec'), scope)
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.r44_clock.v1')
        view_as = (ROOT / 'addons/jakh_branding/models/view_as.py').read_text()
        self.assertIn("COLLEAGUES_PARAMETER = '%s'" % scope['COLLEAGUES'], view_as)
        self.assertIn("LOGIN_PREFIX = '%s'" % scope['VIEW_AS_LOGIN'], view_as)
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'if financial_baseline(env) != before:', 'if prior:', 'env.cr.rollback()', 'replay = run(env)',
                     "'stage': 'clock'", "'stage': 'clock-verification'", "'new_rows_created': 0", "'read_only_transaction': True",
                     "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                     "env['jakh.view.as']._colleague(preset)"):
            self.assertIn(term, source, term)
        move = function(tree, 'move')
        self.assertIn("UPDATE mail_activity SET user_id = %s, user_tz = %s WHERE id = ANY(%s) AND user_id = %s AND active", move,
                      'only the assignee of open activities of that View-as account changes')
        code = source.split('"""', 2)[2]
        for term in ('su=True', 'action_reset_password', '.unlink()', 'account_move', 'message_subscribe', 'action_notify',
                     'date_deadline =', "'note'", 'group_ids', 'company_ids ='):
            self.assertNotIn(term, code, term)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        for helper in ('verify', 'expected', 'clock', 'pairs', 'stranded'):
            body = function(tree, helper)
            for term in ('.write(', '.create(', 'set_str', 'UPDATE ', '.commit(', 'commit=True'):
                self.assertNotIn(term, body, (helper, term))

    def test_acceptance_is_read_only_and_prefixed(self):
        scope = {}
        exec(CHECK.read_text(), scope)
        check = scope['CHECK']
        tree = ast.parse(check)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                self.assertTrue(node.id.startswith('r44clk_') or node.id == 'r44_clock', node.id)
        for term in ('.create(', '.write(', '.unlink(', 'set_str', 'set_param', '.commit(', 'UPDATE ', 'INSERT ', 'DELETE '):
            self.assertNotIn(term, check, term)
        self.assertTrue(check.rstrip().endswith('env.cr.rollback()'))
        self.assertIn('env.invalidate_all()', check)
        self.assertIn('r44_clock = {', check)
        self.assertGreaterEqual(check.count("'Activity clock"), 6)
        self.assertNotIn('demo_r44_clock', check, 'never depends on the clock phase')
        self.assertNotIn('jakh.sales_demo.r44_clock', check)


if __name__ == '__main__':
    unittest.main()
