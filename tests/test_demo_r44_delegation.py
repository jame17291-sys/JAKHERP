"""R44's delegation demo phase (scripts/demo_r44_delegation.py) and acceptance (deploy/release/r44_checks/delegation.py):
demo only, as the platform owner, offline, no mail, accounting never touched, other delegations never changed,
verification and acceptance read-only. Native behaviour: jakh_operations test_approval_delegation, jakh_branding
test_demo_calendar and a seeded rehearsal (handover of the feature)."""
import ast
from datetime import date, timedelta
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_delegation.py'
CHECK = ROOT / 'deploy/release/r44_checks/delegation.py'


def tree():
    return ast.parse(SOURCE.read_text())


def function(name):
    return ast.unparse(next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == name))


class DemoDelegation(unittest.TestCase):
    def test_choices(self):
        scope = {'timedelta': timedelta}
        keep = {'KEY', 'COLLEAGUES', 'CALENDAR', 'STAND_INS', 'NOTE', 'DATE_FIELDS'}
        body = [node for node in tree().body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets)]
        exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
        self.assertEqual(scope['KEY'], 'jakh.sales_demo.r44_delegation.v1')
        self.assertIn("COLLEAGUES_PARAMETER = '%s'" % scope['COLLEAGUES'], (ROOT / 'addons/jakh_branding/models/view_as.py').read_text())
        self.assertIn("PARAMETER = '%s'" % scope['CALENDAR'], (ROOT / 'addons/jakh_branding/models/demo_calendar.py').read_text())
        self.assertEqual(scope['STAND_INS'][0], 'director')
        self.assertEqual(scope['DATE_FIELDS'], ('date_from', 'date_to'))
        self.assertNotRegex(scope['NOTE'], r'\d', 'no dates in the note: the calendar moves the dates')

    def test_the_window_stays_active_on_every_later_day(self):
        """Rolled by whole weeks since the calendar's anchor, the delegation covers every day of every later week."""
        from types import SimpleNamespace
        scope = {'timedelta': timedelta, 'json': __import__('json'), 'fields': SimpleNamespace(Date=SimpleNamespace(to_date=date.fromisoformat)),
                 'CALENDAR': 'jakh_branding.demo_calendar'}
        exec(function('window'), scope)

        class Params:
            def __init__(self, anchor):
                self.anchor = anchor

            def sudo(self):
                return self

            def get_str(self, _key):
                return '{"anchor": %s}' % (('"%s"' % self.anchor) if self.anchor else 'null')

        for anchor in (date(2026, 11, 17), date(2026, 11, 24)):
            for offset in range(0, 7):
                today = anchor + timedelta(days=offset)
                env = {'ir.config_parameter': Params(anchor)}
                first, last = scope['window'](env, today)
                self.assertLessEqual(first, today)
                self.assertGreaterEqual(last, today)
                for night in range(0, 60):
                    day = today + timedelta(days=night)
                    shift = (day - anchor).days // 7 * 7
                    self.assertTrue(first + timedelta(days=shift) <= day <= last + timedelta(days=shift), (anchor, today, day))
                self.assertLessEqual((last - first).days, 22, 'a coherent leave, not a permanent delegation')

    def test_boundaries(self):
        source = SOURCE.read_text()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'if financial_baseline(env) != before:', 'if others(env, delegation.ids) != existing:', 'if prior:',
                     'env.cr.rollback()', 'inspect rather than repeat', 'replay = run(env)', "_register_records(delegation, DATE_FIELDS)",
                     '_jakh_approval_holds_rights(stand_in)', "has_access('read')", 'request._separated()', 'stand_in in approvers'):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('sudo().create', '.unlink()', 'su=True', 'UPDATE ', 'account_move', 'write({', 'action_approve', 'action_submit',
                     'jakh.approval.rule', 'send_invitation', 'group_ids'):
            self.assertNotIn(term, code)
        run = next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        result = function('run')
        for term in ("'stage': 'delegation'", "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                     "dict(result, already_present=True)"):
            self.assertIn(term, result)
        verify = function('verify')
        self.assertNotIn('commit=True', verify)
        for term in ("'stage': 'delegation-verification'", "'new_rows_created': 0", "'read_only_transaction': True", 'get_inbox()',
                     "_prepared_user(preset)", "row['on_behalf_of'] == away.name", 'rights_warning'):
            self.assertIn(term, verify)
        for helper in ('plan', 'window', 'others', 'colleagues'):
            body = function(helper)
            for term in ('.write(', '.create(', 'set_str', 'UPDATE ', '.commit(', '_register_records('):
                self.assertNotIn(term, body, (helper, term))
        self.assertEqual([line.strip() for line in code.splitlines() if 'raise ' in line], ["raise UserError('Delegation demo: %s' % message)"],
                         'every refusal goes through fail(), which names the feature')

    def test_acceptance_is_read_only(self):
        namespace = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), namespace)
        check = namespace['CHECK']
        ast.parse(check)
        for term in ('.create(', '.write(', '.unlink(', 'set_str', 'set_bool', 'set_param', '.commit(', 'UPDATE ', 'INSERT ', 'DELETE '):
            self.assertNotIn(term, check)
        self.assertIn('env.cr.rollback()', check)
        self.assertTrue(check.rstrip().splitlines()[-1].endswith("'read_only':True}"))
        assigned = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual({name for name in assigned if not name.startswith('r44dl_')}, {'r44_delegation'})
        for message in re.findall(r"assert .*?, '([^']*)'", check):
            self.assertTrue(message.startswith('Delegation'), message)
        self.assertNotIn('jakh.sales_demo.r44_delegation', check, 'the acceptance never depends on the demo phase')


if __name__ == '__main__':
    unittest.main()
