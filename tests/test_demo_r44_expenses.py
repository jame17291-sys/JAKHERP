"""R44 expense history: the demo phase (scripts/demo_r44_expenses.py) and the read-only acceptance
(deploy/release/r44_checks/expenses.py).

Static checks: demo only, as the platform owner, offline, no mail; every lifecycle step by its own person with the
engine's own methods (no SQL write, no superuser shortcut); accounting only created, never changed, and reported as the
release's exception requires; verification and acceptance read-only. The pure calendar helpers run here on the UAE
calendar. Native behaviour is exercised by the phase itself on a seeded rehearsal copy (its run() refuses any other
change)."""
import ast
from datetime import date, timedelta
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_expenses.py'
CHECK = ROOT / 'deploy/release/r44_checks/expenses.py'
TEAM = ROOT / 'scripts/demo_r44_team.py'
ARABIC = re.compile('[؀-ۿ]')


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


def helpers(*names):
    """The pure helpers, run against the real UAE calendar (no ERP needed)."""
    sys.path.insert(0, str(ROOT / 'scripts'))
    try:
        import uae_calendar
        from dateutil.relativedelta import relativedelta
    finally:
        sys.path.pop(0)
    scope = {'timedelta': timedelta, 'relativedelta': relativedelta, 'is_working_day': uae_calendar.is_working_day,
             'require_covered': uae_calendar.require_covered, **constants({'MONTHS'})}
    body = [node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), 'exec'), scope)
    return scope


class DemoR44Expenses(unittest.TestCase):
    def test_choices(self):
        scope = constants({'KEY', 'FEATURE', 'MONTHS', 'STATUSES', 'STAGES', 'PLAN', 'DEPARTMENTS', 'CATEGORIES', 'KINDS',
                           'PROFILES', 'ACCOUNTS', 'CATEGORY_ACCOUNTS', 'ANALYTIC_GROUP', 'ACCOUNTANT', 'CARD_KINDS', 'CAPS'})
        self.assertEqual((scope['KEY'], scope['FEATURE'], scope['MONTHS']), ('jakh.sales_demo.r44_expenses.v1', 'expenses', 12))
        self.assertEqual(set(scope['STATUSES']), {'draft', 'submitted', 'approved', 'refused', 'posted', 'paid'})
        self.assertEqual(scope['STAGES'], ('draft', 'submitted', 'approved', 'posted', 'paid'))
        self.assertEqual(scope['ANALYTIC_GROUP'], 'analytic.group_analytic_accounting')
        self.assertEqual(scope['ACCOUNTANT'], 'staff.accountant')
        for names in [scope['PLAN']] + list(scope['DEPARTMENTS'].values()) + [names for names, _vat in scope['CATEGORIES'].values()]:
            self.assertTrue(names['en_US'] and ARABIC.search(names['ar_001']), names)
        self.assertEqual(scope['DEPARTMENTS']['Plant']['en_US'], 'Plant department', "the demo's plant cost centre is reused")
        self.assertEqual(set(scope['PROFILES']), set(scope['DEPARTMENTS']))
        kinds = scope['KINDS']
        self.assertEqual(set(scope['ACCOUNTS']), set(kinds))
        self.assertTrue(set(scope['CARD_KINDS']) <= set(kinds))
        for profile in scope['PROFILES'].values():
            self.assertTrue(set(profile) <= set(kinds))
        # UAE VAT: 5% on fuel, tools and PPE, mobile, training and hotels; none on taxis (exempt local passenger
        # transport), parking, Salik, government visa and medical fees or mileage; client meals recorded gross.
        vat = {kind for kind, (_code, taxed, _range, _texts) in kinds.items() if taxed}
        self.assertEqual(vat, {'fuel', 'ppe', 'tools', 'mobile', 'training', 'hotel'})
        for kind, (code, _taxed, (low, high), texts) in kinds.items():
            self.assertTrue(0 < low < high, kind)
            self.assertIn(code, set(scope['CATEGORIES']) | {'TRANS & ACC', 'FOOD', 'COMM', 'MIL'})
            for text in texts:
                self.assertNotIn('Odoo', text)
                self.assertNotRegex(text, r'(?i)demo|\[SHOW')
        self.assertEqual(set(scope['CATEGORY_ACCOUNTS']), set(scope['CATEGORIES']))
        caps = scope['CAPS']
        self.assertEqual([stage for stage in ('draft', 'submitted', 'approved', 'posted') if stage in caps],
                         ['draft', 'submitted', 'approved', 'posted'], 'the newest batches show every waiting step')

    def test_accounts_are_uae_chart_expense_accounts(self):
        engine = os.environ.get('JAKH_NATIVE_SOURCE')
        chart = Path(engine or '/nonexistent') / 'odoo/addons/l10n_ae/data/template/account.account-ae.csv'
        if not chart.is_file():
            self.skipTest('Set JAKH_NATIVE_SOURCE to the unpacked engine to check the UAE chart')
        rows = chart.read_text().splitlines()
        header = [cell.strip('"') for cell in rows[0].split(',')]
        types = {}
        for row in rows[1:]:
            cells = [cell.strip('"') for cell in re.findall(r'"[^"]*"|[^,]+|(?<=,)(?=,|$)', row)]
            record = dict(zip(header, cells))
            types[record.get('code')] = record.get('account_type')
        scope = constants({'ACCOUNTS', 'CATEGORY_ACCOUNTS'})
        for code in set(scope['ACCOUNTS'].values()) | set(scope['CATEGORY_ACCOUNTS'].values()):
            self.assertIn(types.get(code), ('expense', 'expense_direct_cost'), code)

    def test_calendar_helpers(self):
        scope = helpers('working', 'payment_run', 'window')
        # 2 December 2026 is a UAE public holiday (Eid Al Etihad); 28-29 November is a weekend.
        self.assertEqual(scope['working'](date(2026, 11, 27), 1), date(2026, 11, 30))
        self.assertEqual(scope['working'](date(2026, 11, 30), 1), date(2026, 12, 1))
        self.assertEqual(scope['working'](date(2026, 12, 1), 1), date(2026, 12, 4))
        paid = scope['payment_run'](date(2026, 11, 16))
        self.assertIn(paid.weekday(), (1, 3))
        self.assertGreaterEqual(paid, scope['working'](date(2026, 11, 16), 2))
        first, months = scope['window'](date(2026, 11, 18), None)
        self.assertEqual(first, date(2025, 12, 1))
        self.assertEqual([month.strftime('%Y-%m') for month in months][::11], ['2025-12', '2026-11'])
        self.assertEqual(len(months), 12)
        first, months = scope['window'](date(2026, 11, 18), date(2026, 3, 31))
        self.assertEqual((first, len(months)), (date(2026, 4, 1), 8), 'accounting stays after the lock date')

    def test_boundaries(self):
        source = SOURCE.read_text()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     "patch.object(type(env['hr.expense']), '_send_submitted_expenses_mail', lambda self: None)",
                     'before = fingerprint(env)', 'existing accounting rows changed', 'something else changed', 'mail_counts(env) != mail_before',
                     'if prior:', 'env.cr.rollback()', 'inspect rather than repeat', 'replay = run(env)', 'lock_floor(company)',
                     "uae_calendar import is_working_day", 'action_create_payments()', 'action_approve()', 'action_submit()',
                     "'hr.expense.refuse.wizard'", "if group in internal.all_implied_ids", "if company.restrictive_audit_trail",
                     ".execute()"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('UPDATE ', 'INSERT ', 'DELETE ', '.unlink(', 'su=True', 'action_reset_password', 'send_invitation',
                     "'group_ids': ", 'sale_order_id', "'jakh_wbs_id':", '_create_move', 'button_draft', '_do_approve(', '_do_refuse(',
                     'module_account_accountant', '_install_modules', 'force_delete'):
            self.assertNotIn(term, code, term)
        for helper in ('create_claims', 'submit', 'approve', 'post', 'pay', 'ensure_settings', 'ensure_expense_journal'):
            self.assertNotIn('.sudo()', function(helper), helper)
        run = next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        body = function('run')
        for key in ("'stage': FEATURE", "'accounting_and_project_facts_unchanged': False", "'existing_accounting_unchanged': True",
                    "'project_control_unchanged': True", "'accounting_created': accounting", "'mail_queued': False",
                    "'invitations_sent': False", 'dict(result, already_present=True)'):
            self.assertIn(key, body)
        verify = function('verify')
        self.assertNotIn('commit=True', verify)
        for key in ("'stage': FEATURE + '-verification'", "'new_rows_created'", "'read_only_transaction': True", "'totals_balance': True"):
            self.assertIn(key, verify)
        for helper in ('verify', 'check_claims', 'summary', 'row_counts', 'compare', 'fingerprint', 'tables', 'mail_counts', 'lock_floor',
                       'chart_accounts', 'claimants', 'approver_of'):
            text = function(helper)
            for term in ('.write(', '.create(', 'set_str', '.commit(', 'action_post', 'action_submit', 'action_approve', 'execute()'):
                self.assertNotIn(term, text, (helper, term))

    def test_team_phase_leaves_the_history_to_its_own_verification(self):
        team = TEAM.read_text()
        self.assertIn("EXPENSE_HISTORY = '%s'" % constants({'KEY'})['KEY'], team)
        verify = ast.unparse(next(node for node in ast.parse(team).body if isinstance(node, ast.FunctionDef) and node.name == 'verify'))
        self.assertIn("claims.filtered(lambda claim: claim.id not in history)", verify)
        self.assertIn("'posted', 'in_payment', 'paid'", verify, 'the team claims themselves are still never posted')

    def test_acceptance_is_read_only_and_prefixed(self):
        scope = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), scope)
        check = scope['CHECK']
        compile(check, 'expenses-check', 'exec')
        for term in ('.write(', '.create(', '.unlink(', '.commit(', 'set_param', 'set_str', 'execute(', 'UPDATE ', 'INSERT ', 'DELETE ',
                     'action_submit', 'action_approve', 'action_post'):
            self.assertNotIn(term, check)
        self.assertIn('env.cr.rollback()', check)
        self.assertIn('env.invalidate_all()', check)
        self.assertTrue(check.strip().splitlines()[-1].endswith("'read_only': True}"))
        assigned = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual({name for name in assigned if not name.startswith('r44exp_')}, {'r44_expenses'})
        messages = [node.msg.value if isinstance(node.msg, ast.Constant) else node.msg.left.value
                    for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Assert)]
        self.assertTrue(messages)
        for message in messages:
            self.assertTrue(message.startswith('expenses:'), message)
        for xmlid in ('hr_expense.hr_expense_actions_my_all', 'hr_expense.hr_expense_actions_to_process', 'hr_expense.hr_expense_actions_all',
                      'action_jakh_open_expenses', 'group_analytic_accounting', 'restrictive_audit_trail'):
            self.assertIn(xmlid, check)


if __name__ == '__main__':
    unittest.main()
