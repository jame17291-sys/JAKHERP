"""R44 `setup`: the project set-up checklist laid out as one card per step, View-as accounts refused on a
project team, the demo phase (scripts/demo_r44_setup.py) and its release acceptance
(deploy/release/r44_checks/setup.py). Native behaviour: jakh_workflow test_setup_checklist."""
import ast
from pathlib import Path
import subprocess
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PHASE = ROOT / 'scripts/demo_r44_setup.py'
CHECK = ROOT / 'deploy/release/r44_checks/setup.py'
VIEW = 'addons/jakh_workflow/views/onboarding_views.xml'
STYLE = ROOT / 'addons/jakh_workflow/static/src/onboarding.scss'
BASE = '3d87c47'  # R44's base commit: the form as the owner saw it


def form(xml):
    return next(record for record in ET.fromstring(xml).iter('record') if record.get('id') == 'onboarding_form').find("field[@name='arch']/form")


def function(tree, name):
    return ast.unparse(next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name))


class SetupChecklistLayout(unittest.TestCase):
    def test_every_field_and_button_of_the_previous_form_is_kept(self):
        new = form((ROOT / VIEW).read_text())
        try:
            old = form(subprocess.check_output(['git', 'show', '%s:%s' % (BASE, VIEW)], cwd=ROOT, text=True))
        except (subprocess.CalledProcessError, FileNotFoundError):
            self.skipTest('R44 base commit not available')
        def buttons(root):
            return sorted((node.get('name'), node.get('groups') or '') for node in root.iter('button'))
        self.assertLessEqual({node.get('name') for node in old.iter('field')}, {node.get('name') for node in new.iter('field')})
        self.assertEqual([button for button in buttons(new) if button[1] or button[0] != 'action_apply_team'],
                         sorted(buttons(old) + [('action_apply_team', 'jakh_core.group_manager,jakh_core.group_project_manager')]),
                         'the same buttons and groups, plus the secondary Re-apply team')
        steps = [node for node in new.iter('li') if 'jakh-setup-step' in (node.get('class') or '').split()]
        self.assertEqual([step.find(".//h2").text for step in steps], ['Project', 'BOQ', 'Budget', 'Team', 'Review & activate', 'Mobilise'])
        for step in steps:
            self.assertEqual(len([field for field in step.iter('field') if field.get('widget') == 'badge']), 1)
        reapply = [node for node in new.iter('button') if node.get('name') == 'action_apply_team' and node.get('confirm')]
        self.assertEqual(len(reapply), 1)
        self.assertIn('btn-secondary', reapply[0].get('class'))
        self.assertIn('jakh-setup-form', new.get('class'))
        self.assertNotIn('Odoo', (ROOT / VIEW).read_text())

    def test_stylesheet_is_bundled_mirrors_and_fits_phones(self):
        manifest = ast.literal_eval((ROOT / 'addons/jakh_workflow/__manifest__.py').read_text())
        self.assertEqual(manifest['version'], '20.0.2.12.0')
        self.assertEqual(manifest['assets'], {'web.assets_backend': ['jakh_workflow/static/src/onboarding.scss']})
        style = STYLE.read_text()
        self.assertNotRegex(style, r'(?<![-\w])(margin|padding|border)-(left|right)\b|(?<![-\w])(left|right)\s*:|text-align:\s*(left|right)')
        self.assertIn('@media (max-width: 575.98px)', style)
        self.assertIn('max-width: $jakh-setup-width', style)
        self.assertIn(':has(.text-bg-300)', style, 'a step that does not apply is muted')


class DemoR44Setup(unittest.TestCase):
    def test_boundaries(self):
        source = PHASE.read_text()
        tree = ast.parse(source)
        scope = {}
        exec(compile(ast.Module(body=[node for node in tree.body if isinstance(node, ast.Assign)], type_ignores=[]), str(PHASE), 'exec'), scope)
        self.assertEqual((scope['KEY'], scope['STAGE'], scope['COLLEAGUES'], scope['STAFF_LOGIN']),
                         ('jakh.sales_demo.r44_setup.v1', 'setup', 'jakh_branding.view_as_colleagues', 'staff.'))
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'if financial_baseline(env) != before:', 'if prior:', 'env.cr.rollback()', 'replay = run(env)',
                     "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                     "'new_rows_created': 0", "'read_only_transaction': True", "STAGE + '-verification'"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('project_project', "'project.project'", '.unlink()', 'account_move', 'jakh_project_control_entry', 'res_users',
                     'message_subscribe', 'action_apply_team', 'su=True', 'commit=True'):
            self.assertNotIn(term, code)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        # Only the team line's person changes; the project is never written.
        self.assertIn("UPDATE jakh_project_onboarding_team SET user_id = %s WHERE id = %s", function(tree, 'align'))
        for helper in ('verify', 'plain', 'colleague', 'person_for', 'view_as_lines', 'refusal_in_place'):
            body = function(tree, helper)
            for term in ('.write(', '.create(', 'set_str', 'UPDATE ', '.commit('):
                self.assertNotIn(term, body, (helper, term))
        self.assertIn("line.role == 'project_manager' and plain(manager)", function(tree, 'person_for'), "the project's actual manager")


class SetupAcceptance(unittest.TestCase):
    def test_read_only_and_prefixed(self):
        scope = {}
        exec(CHECK.read_text(), scope)
        check = scope['CHECK']
        compile(check, 'setup-check', 'exec')
        self.assertTrue(check.rstrip().endswith('}'))
        self.assertIn('env.cr.rollback()', check)
        self.assertRegex(check, r'(?m)^r44_setup=\{')
        for term in ('.create(', '.write(', '.unlink(', 'set_str', 'set_param', '.commit(', 'UPDATE ', 'INSERT ', 'DELETE '):
            self.assertNotIn(term, check)
        names = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual({name for name in names if not name.startswith('r44setup_')}, {'r44_setup'})
        asserts = [node for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Assert)]
        self.assertGreaterEqual(len(asserts), 8)
        for node in asserts:
            self.assertIn('R44 set-up checklist', ast.unparse(node.msg), 'every assertion names the feature')
        self.assertNotIn('import odoo', check)
        self.assertNotIn('from odoo', check)


if __name__ == '__main__':
    unittest.main()
