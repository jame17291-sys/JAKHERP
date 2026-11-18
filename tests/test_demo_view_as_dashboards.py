"""R44's demo phase (scripts/demo_view_as_dashboards.py): demo only, as the platform owner, offline, no mail,
accounting never touched, verification read-only. Native behaviour: jakh_branding test_view_as_dashboards and
tests/native_r44_rehearsal.py."""
import ast
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_view_as_dashboards.py'


def constants():
    tree = ast.parse(SOURCE.read_text())
    scope = {'re': re}
    keep = {'KEY', 'COLLEAGUES', 'STAFF_LOGIN', 'ORDER_LINES', 'SHOW_PREFIX', 'LANGUAGES'}
    body = [node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets)]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope, tree


def function(tree, name):
    return ast.unparse(next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name))


class DemoViewAsDashboards(unittest.TestCase):
    def test_choices(self):
        scope, _tree = constants()
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.view_as_dashboards.v1')
        view_as = (ROOT / 'addons/jakh_branding/models/view_as.py').read_text()
        self.assertIn("COLLEAGUES_PARAMETER = '%s'" % scope['COLLEAGUES'], view_as, 'the parameter View as reads')
        self.assertIn("COLLEAGUE_PREFIX = '%s'" % scope['STAFF_LOGIN'], view_as)
        walkthrough = (ROOT / 'scripts/demo_walkthrough_fixes.py').read_text()
        self.assertIn("STAFF_LOGIN = '%s'" % scope['STAFF_LOGIN'], walkthrough, "R43's named colleagues")
        self.assertEqual(scope['ORDER_LINES'], ('purchase.order.line', 'sale.order.line'), 'order lines only, never accounting lines')
        self.assertEqual(scope['SHOW_PREFIX'].sub('', '[SHOW-W01] W01 double-glazed windows', count=1), 'W01 double-glazed windows')
        self.assertEqual(scope['SHOW_PREFIX'].sub('', 'Sealant [SHOW-X] kept', count=1), 'Sealant [SHOW-X] kept', 'only a leading code')
        self.assertEqual(scope['LANGUAGES'], ('en_US', 'ar_001'))

    def test_boundaries(self):
        source = SOURCE.read_text()
        _scope, tree = constants()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'financial_baseline(env)', 'if financial_baseline(env) != before:', 'if prior:', 'env.cr.rollback()',
                     'inspect rather than repeat', 'replay = run(env)', "coalesce(password, '') <> ''", 'user._is_admin()',
                     "ViewAs._demonstration_user(preset)", "('company_ids', 'in', company.ids)"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('action_reset_password', 'su=True', 'send_invitation', '.unlink()', 'account_move SET', 'account_move_line SET',
                     'jakh_view_as_demo = False', "'jakh_view_as_demo': False", 'group_ids', 'company_ids =', 'SET company_ids'):
            self.assertNotIn(term, code)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        verify = function(tree, 'verify')
        self.assertNotIn('commit=True', verify)
        for helper in ('dashboards', 'portals', 'figures', 'shown'):
            body = function(tree, helper)
            for term in ('.write(', '.create(', 'set_str', 'UPDATE ', '.commit(', '_demonstration_user('):
                self.assertNotIn(term, body, (helper, term))
        # Only the default company of View-as accounts moves; their companies, groups and names stay.
        self.assertIn("UPDATE res_users SET company_id = %s WHERE id = ANY(%s)", function(tree, 'personas_company'))
        # Every View-as position: English and Arabic, on the account's own default company, the database's default period.
        dashboards = function(tree, 'dashboards')
        for term in ("allowed_company_ids=[target.company_id.id]", 'Dashboard.get_data()', 'for lang in LANGUAGES', '_prepared_user(preset)'):
            self.assertIn(term, dashboards)
        self.assertIn("counted['kpis'] and (counted['chart_points'] or counted['gauges'])", function(tree, 'shown'))


if __name__ == '__main__':
    unittest.main()
