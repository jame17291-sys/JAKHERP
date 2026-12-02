"""R44's history phase (scripts/demo_r44_history.py) and the seeds that no longer switch history off: demo only, as the
platform owner, offline, no mail and no notification, accounting never touched, entries only from stored facts,
verification read-only. Native behaviour: jakh_core test_chatter_history, jakh_operations test_history_r44."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_history.py'
HELPERS = ROOT / 'addons/jakh_core/chatter_history.py'
CHECK = ROOT / 'deploy/release/r44_checks/history.py'


def tree_of(path):
    return ast.parse(path.read_text())


def function(tree, name):
    return ast.unparse(next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name))


def constant(tree, name):
    node = next(node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets))
    return ast.literal_eval(node.value)


class DemoHistory(unittest.TestCase):
    def test_choices(self):
        tree = tree_of(SOURCE)
        self.assertEqual(constant(tree, 'KEY'), 'jakh.sales_demo.r44_history.v1')
        self.assertEqual(constant(tree, 'STAGE'), 'history')
        self.assertEqual(constant(tree, 'SETUP'), 'Status at demo setup: %s')
        self.assertEqual(constant(tree, 'STAFF'), 'staff.')
        natives = constant(tree, 'NATIVE_DOCUMENTS')
        self.assertFalse([name for name in natives if name.startswith(('account.', 'res.'))], 'never accounting or people')
        # The notes are few, each by a named colleague of an existing designation.
        source = SOURCE.read_text()
        presets = ''.join(path.read_text() for path in ROOT.glob('addons/*/data/*.xml'))
        notes = next(node for node in tree.body if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'NOTES')
        designations = [entry.elts[2].value for entry in notes.value.elts]
        self.assertLessEqual(len(designations), 8)
        for designation in designations:
            self.assertIn('<field name="code">%s</field>' % designation, presets, designation)
        self.assertIn('Measured with the site engineer on %s; quantities match the inspection sheet.', source)

    def test_boundaries(self):
        source = SOURCE.read_text()
        tree = tree_of(SOURCE)
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'financial_baseline(env)', 'if financial_baseline(env) != before:', 'if counts(env) != quiet_before:', 'if prior:',
                     'env.cr.rollback()', 'replay = run(env)', "'accounting_and_project_facts_unchanged': True", "'mail_queued': False",
                     "'invitations_sent': False", "'new_rows_created': 0", "'read_only_transaction': True"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('su=True', '.unlink()', 'UPDATE ', 'DELETE ', 'INSERT ', '.sudo().message_post', 'send_mail', 'action_approve',
                     'action_submit', 'jakh.approval.decision\'].create', 'force_send=True'):
            self.assertNotIn(term, code)
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        for helper in ('verify', 'check_written', 'waiting'):
            body = function(tree, helper)
            for term in ('.write(', '.create(', 'set_str', 'message_post', '.commit(', 'commit=True'):
                self.assertNotIn(term, body, (helper, term))
        # Only records the platform owner may post on, never with more rights.
        self.assertIn('record.has_access(operation)', function(tree, 'documents'))

    def test_entries_only_from_stored_facts(self):
        helpers = HELPERS.read_text()
        tree = tree_of(HELPERS)
        for term in ("'jakh.audit.event'", "'jakh.approval.request'", "(record.create_date, record.create_uid)", 'EXTRA_PAIRS',
                     "date=time", "is_internal=True", "subtype_xmlid='mail.mt_note'"):
            self.assertIn(term, helpers)
        self.assertNotIn("'jakh.approval.decision'", function(tree, 'evidence'), 'decisions are the engine\'s, never written again')
        self.assertNotIn('sudo().message_post', helpers)
        self.assertNotIn('_notify', helpers)

    def test_earlier_state_label_keeps_its_exact_historical_change(self):
        node = next(node for node in tree_of(HELPERS).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'status_text_matches')
        scope = {'status_text': lambda record, user, old, new: 'Draft → Submitted (Status)'}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(HELPERS), 'exec'), scope)
        matches = scope['status_text_matches']
        wbs = SimpleNamespace(_name='jakh.wbs')
        self.assertTrue(matches(wbs, None, 'draft', 'submitted', 'Draft → Submitted (State)'))
        self.assertFalse(matches(wbs, None, 'draft', 'submitted', 'Draft → Approved (State)'))
        purchase = SimpleNamespace(_name='purchase.order')
        self.assertFalse(matches(purchase, None, 'draft', 'submitted', 'Draft → Submitted (State)'))

    def test_seeds_keep_history_and_send_nothing(self):
        seed = (ROOT / 'scripts/seed_construction_demo.py').read_text()
        context = next(node for node in ast.parse(seed).body if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'CONTEXT')
        context = ast.literal_eval(context.value)
        self.assertNotIn('tracking_disable', context)
        self.assertNotIn('mail_create_nolog', context)
        self.assertNotIn('mail_notrack', context)
        self.assertIs(context['mail_notify_force_send'], False)
        self.assertTrue(context['mail_create_nosubscribe'] and context['mail_auto_subscribe_no_notify'])
        self.assertIn("thread = type(env['mail.thread'])", seed)
        self.assertIn("patch.object(thread, '_notify_thread', return_value={})", seed)
        for path, term in (('scripts/seed_construction_demo.py', "patch.object(type(cursor), 'commit', no_internal_commit), quiet_chatter(env)"),
                           ('scripts/seed_sales_demo.py', 'with offline_only(), quiet_chatter(owner_env):'),
                           ('scripts/seed_connected_demo.py', "patch.object(type(env.cr), 'commit', no_early_commit), quiet_chatter(env)")):
            self.assertIn(term, (ROOT / path).read_text(), path)

    def test_acceptance_is_read_only(self):
        namespace = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), namespace)
        check = namespace['CHECK']
        compile(check, 'r44_history_check', 'exec')
        self.assertIn('env.cr.rollback()', check)
        self.assertIn('r44_history=', check.replace(' ', ''))
        for term in ('.write(', '.create(', '.unlink(', 'set_str', 'set_param', '.commit(', 'message_post('):
            self.assertNotIn(term, check.replace("'message_post(' in", ''), term)
        names = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertFalse({name for name in names if not name.startswith('r44hist_') and name != 'r44_history'}, 'variables are prefixed')
        listed = constant(tree_of(HELPERS), 'HISTORY_MODELS')
        self.assertEqual(constant(ast.parse(check), 'r44hist_listed'), listed, 'the acceptance lists the same documents')


if __name__ == '__main__':
    unittest.main()
