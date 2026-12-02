"""R44's UAE leave demo phase (scripts/demo_r44_leave.py): demo only, as the platform owner, offline, no mail,
accounting never touched, history moved by its type reference only, verification read-only. Native behaviour:
jakh_resources test_uae_leave; product data: jakh_resources data/uae_leave_types.xml."""
import ast
from pathlib import Path
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_leave.py'
DATA = ROOT / 'addons/jakh_resources/data/uae_leave_types.xml'


def tree():
    return ast.parse(SOURCE.read_text())


def function(module, name):
    return ast.unparse(next(node for node in module.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name))


def constants(module):
    keep = {'KEY', 'STAGE', 'UAE_TYPES', 'COMPENSATORY', 'MOVES', 'REQUESTED', 'FREE'}
    body = [node for node in module.body if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in keep for t in node.targets)]
    scope = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope


class DemoR44Leave(unittest.TestCase):
    def test_contract(self):
        module = tree()
        scope = constants(module)
        self.assertEqual((scope['KEY'], scope['STAGE']), ('jakh.sales_demo.r44_leave.v1', 'leave'))
        records = {record.get('id') for record in ElementTree.parse(DATA).findall('.//record')
                   if record.get('model') == 'hr.work.entry.type'}
        self.assertEqual(set(scope['UAE_TYPES']), records, 'every UAE type of the product data, and only those')
        self.assertLessEqual(set(scope['REQUESTED']) | set(scope['FREE']), records)
        self.assertEqual(scope['MOVES'], {'016.00': 'uae_leave_annual', '013.00': 'uae_leave_sick_full',
                                          '158.00': 'uae_leave_unpaid', 'LEAVE105': None})
        source = SOURCE.read_text()
        for term in ("'stage': STAGE", "'accounting_and_project_facts_unchanged': True", "'mail_queued': False",
                     "'invitations_sent': False", 'dict(result, already_present=True)', "'stage': STAGE + '-verification'",
                     "'new_rows_created': 0", "'read_only_transaction': True"):
            self.assertIn(term, source)
        run = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')

    def test_boundaries(self):
        source = SOURCE.read_text()
        module = tree()
        run = function(module, 'run')
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'if financial_baseline(env) != before_facts:', 'if prior:', 'env.cr.rollback()', "if company.country_id.code != 'AE':",
                     'sick_outside_full_pay(env, old)', 'Moving the leave history would change'):
            self.assertIn(term, run)
        code = source.split('"""', 2)[2]
        for term in ('su=True', 'send_invitation', '.unlink()', 'account_move', 'DELETE ', "'active': False", 'active = False',
                     'number_of_days =', 'SET state', 'SET name', "'group_ids'", 'company_ids =', "'Odoo'"):
            self.assertFalse(term in code, term)
        # The move changes the type reference only, on the time off tables and the leaves' own calendar entries.
        move = function(module, 'move')
        self.assertEqual(move.count('SET work_entry_type_id'), 2)
        self.assertIn("'hr_leave', 'hr_leave_allocation'", move.replace("('hr.leave', 'hr_leave'), ('hr.leave.allocation', 'hr_leave_allocation')",
                                                                        "'hr_leave', 'hr_leave_allocation'"))
        self.assertIn('holiday_id IS NOT NULL', move)
        # Hidden types stay active, with their records; never archived or deleted.
        hide = function(module, 'hide')
        self.assertIn("{'time_off_selectable': False}", hide)
        for term in ("'active'", 'active=', 'action_archive', 'unlink'):
            self.assertFalse(term in hide, term)
        verify = function(module, 'verify')
        self.assertNotIn('commit=True', verify)
        for helper in ('verify', 'counts', 'balances', 'snapshot', 'references', 'offered', 'check_offers', 'employee_user'):
            body = function(module, helper)
            for term in ('.write(', '.create(', 'set_str', 'UPDATE ', '.commit('):
                self.assertNotIn(term, body, (helper, term))
        self.assertIn('replay = run(env)', verify)

    def test_examples_fictional_and_past(self):
        module = tree()
        examples = function(module, 'Examples')
        self.assertIn('RECENT', examples)
        for kind, days in (('maternity_full', '45'), ('maternity_half', '15'), ('parental', '5'), ('bereavement', '3'),
                           ('sick_full', '12'), ('sick_half', '3')):
            self.assertIn("'uae_leave_%s'" % kind, examples)
        self.assertIn("'before this request: 15.'", examples)
        source = SOURCE.read_text()
        self.assertNotIn('@', source.split('EXAMPLE_PEOPLE')[1].split(')\n}')[0], 'no contact details in the fictional people')


if __name__ == '__main__':
    unittest.main()
