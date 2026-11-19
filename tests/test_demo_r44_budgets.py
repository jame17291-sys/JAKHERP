"""R44 budget examples: the demo phase (scripts/demo_r44_budgets.py) and the read-only acceptance
(deploy/release/r44_checks/budgets.py).

Static checks: demo only, as the platform owner, offline, no mail, accounting and project control never touched (no
approval of a budget revision, cost forecast or cash forecast and no posting of an overhead allocation, which would
write them), every decision through the engine's own actions, verification and acceptance read-only, UAE calendar,
Arabic for the location names it adds. The phase was applied and verified natively on a synthetic demo copy seeded
like the live one (tests/native_r44_rehearsal.py), after every earlier R44 phase."""
import ast
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts/demo_r44_budgets.py'
CHECK = ROOT / 'deploy/release/r44_checks/budgets.py'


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


def calls(name):
    """Every attribute called in a function: {'action_submit', 'create', ...}."""
    node = next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == name)
    return {call.func.attr for call in ast.walk(node) if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)}


class DemoR44Budgets(unittest.TestCase):
    def test_choices(self):
        scope = constants({'KEY', 'FEATURE', 'COLLEAGUES', 'STAFF_LOGIN', 'LANGUAGES', 'PEOPLE', 'REACHED', 'NOT_REACHED',
                           'NO_RETURN', 'MINIMUM', 'SCREENS', 'WAITING_MODELS'})
        self.assertEqual((scope['KEY'], scope['FEATURE']), ('jakh.sales_demo.r44_budgets.v1', 'budgets'))
        view_as = (ROOT / 'addons/jakh_branding/models/view_as.py').read_text()
        self.assertIn("COLLEAGUES_PARAMETER = '%s'" % scope['COLLEAGUES'], view_as, "the colleagues R44's View-as phase records")
        self.assertIn("COLLEAGUE_PREFIX = '%s'" % scope['STAFF_LOGIN'], view_as)
        self.assertEqual(scope['LANGUAGES'], ('en_US', 'ar_001'))
        self.assertEqual(scope['PEOPLE'], {'project_manager': 'jakh_core.group_project_manager', 'planner': 'jakh_core.group_planner',
                                           'cfo': 'jakh_core.group_finance', 'director': 'jakh_core.group_manager'})
        self.assertGreaterEqual(scope['MINIMUM'], 5)
        # The approved state of the three fact-writing documents is never reached; posting an allocation neither.
        for model in ('jakh.project.budget.revision', 'jakh.project.forecast', 'jakh.project.cash.forecast'):
            self.assertNotIn('approved', scope['REACHED'][model])
            self.assertIn('jakh_project_control_entry', scope['NOT_REACHED'][model]['approved'])
        self.assertEqual(scope['REACHED']['jakh.cost.allocation'], ('draft',))
        self.assertIn('account_move', scope['NOT_REACHED']['jakh.cost.allocation']['posted'])
        self.assertEqual(set(scope['REACHED']['jakh.boq.location.budget']), {'draft', 'submitted', 'approved', 'rejected'})
        self.assertEqual(set(scope['NO_RETURN']), set(scope['WAITING_MODELS']))
        menus = {menu for menu, _model, _reader in scope['SCREENS']}
        self.assertEqual(menus, {'jakh_core.menu_wbs', 'jakh_operations.menu_budget_revisions', 'jakh_operations.menu_budget_lines',
                                 'jakh_operations.menu_forecasts', 'jakh_operations.menu_cash_forecasts',
                                 'jakh_operations.menu_location_budgets', 'jakh_operations.menu_cost_allocations'})

    def test_stop_line_matches_the_engine(self):
        """The documents whose approval or posting writes facts are exactly the ones the phase stops before; the
        building allocation's approval writes neither (so the phase may approve it), and none has a return action."""
        control = (ROOT / 'addons/jakh_operations/models/project_control.py').read_text()
        execution = (ROOT / 'addons/jakh_operations/models/execution_controls.py').read_text()
        allocation = (ROOT / 'addons/jakh_operations/models/cost_allocation.py').read_text()
        location = (ROOT / 'addons/jakh_operations/models/boq_location_budget.py').read_text()
        bindings = (ROOT / 'addons/jakh_operations/models/approval_bindings.py').read_text()

        def method(text, cls, name):
            source = text.split('class %s(' % cls, 1)[1]
            return source.split('    def %s(' % name, 1)[1].split('\n    def ', 1)[0]
        self.assertIn('Entry._record(', method(control, 'ProjectBudgetRevision', 'action_approve'))
        self.assertIn('Entry._record(', method(control, 'ProjectForecast', 'action_approve'))
        self.assertIn('Entry._record(', method(execution, 'ProjectCashForecast', 'action_approve'))
        self.assertIn("self.env['account.move']", method(allocation, 'CostAllocation', 'action_post'))
        for cls, text in (('ProjectBudgetRevision', control), ('ProjectForecast', control), ('ProjectCashForecast', execution)):
            for name in ('action_submit', 'action_reject'):
                self.assertNotIn('_record(', method(text, cls, name), (cls, name))
        for name in ('action_submit', 'action_approve', 'action_reject'):
            body = method(location, 'BoqLocationBudget', name)
            self.assertNotIn('_record(', body)
            self.assertNotIn('account.move', body)
        self.assertIn("'return': None", bindings)
        for cls in ('BudgetRevision', 'Forecast', 'CashForecast', 'BoqLocationBudget'):
            self.assertIn('reject=True', bindings.split('class %s(' % cls, 1)[1].split('class ', 1)[0])

    def test_boundaries(self):
        source = SOURCE.read_text()
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'before = financial_baseline(env)', 'if financial_baseline(env) != before or own_facts(env, records):', 'mail_before',
                     'if prior:', 'env.cr.rollback()', 'inspect rather than repeat', 'replay = run(env)', 'health_after != health_before',
                     'without_history(env, records)', 'require_covered(expected, expected)', 'working_day(', "if lock and end <= lock:",
                     'access is never widened', "update_field_translations(field, {'ar_001': arabic})"):
            self.assertIn(term, source)
        code = source.split('"""', 2)[2]
        for term in ('action_post', 'action_reverse', 'action_cancel', 'action_jakh_return', 'action_reset_password', 'send_invitation',
                     '.unlink()', 'UPDATE ', 'INSERT ', 'DELETE ', "'group_ids'", 'su=True', '._record(', "env['account.move']",
                     'action_register_payment', '.sudo().action_', 'set_param', 'Odoo'):
            self.assertFalse(term in code, term)
        # Approvals happen only on building allocations, through the engine's wrapper, by the Construction Director.
        self.assertEqual(code.count("'approve')"), 1)
        self.assertIn("decide(plan, director, 'approve')", function('allocate'))
        for name in ('revisions', 'forecasts', 'cash_forecasts'):
            self.assertNotIn("'approve'", function(name))
            self.assertNotIn('action_approve', function(name))
        # Every decision goes through the document's own action as the person (never superuser); a routed one waits.
        self.assertIn("getattr(record.with_user(user), 'action_' + decision)()", function('decide'))
        self.assertIn('if routed(record):', function('submit'))
        run = next(node for node in tree().body if isinstance(node, ast.FunctionDef) and node.name == 'run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')
        body = function('run')
        for key in ("'stage': FEATURE", "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                    'dict(result, already_present=True)', "'not_reached': NOT_REACHED"):
            self.assertIn(key, body)
        verify = function('verify')
        self.assertNotIn('commit=True', verify)
        for key in ("'stage': FEATURE + '-verification'", "'new_rows_created': 0", "'read_only_transaction': True",
                    "counts['en_US'] != counts['ar_001']", 'thin'):
            self.assertIn(key, verify)
        for helper in ('verify', 'screen_counts', 'health', 'own_facts', 'without_history', 'colleagues', 'demo_projects', 'approvers', 'routed'):
            for term in ('write', 'create', 'set_str', 'commit', 'action_submit', 'action_approve', 'action_reject', 'message_post', 'run'):
                if helper == 'verify' and term == 'run':
                    continue
                self.assertNotIn(term, calls(helper), (helper, term))

    def test_dates_and_texts(self):
        scope = constants({'PLACES', 'ALLOCATIONS', 'REVISION_TEXTS', 'FORECAST_REJECTED', 'CASH_REJECTED', 'OVERHEADS', 'FLOORS'})
        arabic = re.compile('[\u0600-\u06ff]')
        for building, places in scope['PLACES'].items():
            codes = {suffix for suffix, *_rest in places}
            for suffix, kind, english, ar, parent in places:
                self.assertIn(kind, ('floor', 'zone'))
                self.assertTrue(english and arabic.search(ar), (building, suffix))
                self.assertTrue(parent is None or parent in codes)
                if kind == 'zone' and parent:
                    self.assertEqual(dict((s, k) for s, k, *_ in places)[parent], 'floor')
            for word, state, shares, reason, note in scope['ALLOCATIONS'][building]:
                self.assertAlmostEqual(sum(shares.values()), 1.0, places=9, msg=(building, word))
                self.assertTrue(set(shares) <= codes)
                self.assertEqual(bool(note), state == 'rejected')
                self.assertTrue(reason.strip())
            self.assertEqual({state for _word, state, *_rest in scope['ALLOCATIONS'][building]}, {'approved', 'submitted', 'rejected', 'draft'})
        for kind, texts in scope['REVISION_TEXTS'].items():
            for title, change, reason, rejection in texts:
                self.assertTrue(-0.1 < change < 0.1 and change and reason.strip() and rejection.startswith('Not approved:'), kind)
        for text in scope['FORECAST_REJECTED'] + scope['CASH_REJECTED']:
            self.assertTrue(text.startswith('Not approved:'))
        self.assertEqual({basis for _text, basis, _back, _amount in scope['OVERHEADS']}, {'direct_cost', 'labour_hours', 'fixed', 'equal'})
        self.assertTrue(all(back >= 1 for _text, _basis, back, _amount in scope['OVERHEADS']), 'past months only')
        # The demo is fictional and UAE-only: no real firm, no other country, AED only.
        source = SOURCE.read_text()
        for term in ('USD', 'SAR', 'Saudi', 'Riyadh', 'Odoo', 'DEMO ONLY', '[SHOW-'):
            self.assertFalse(term in source.split('"""', 2)[2], term)
        sys.path.insert(0, str(ROOT / 'scripts'))
        try:
            import uae_calendar
        finally:
            sys.path.pop(0)
        self.assertTrue(callable(uae_calendar.require_covered) and callable(uae_calendar.working_day))

    def test_acceptance_is_read_only_and_prefixed(self):
        scope = {}
        exec(compile(CHECK.read_text(), str(CHECK), 'exec'), scope)
        check = scope['CHECK']
        compile(check, 'budgets-check', 'exec')
        for term in ('.write(', '.create(', '.unlink(', '.commit(', 'set_param', 'set_str', 'sudo().write', 'UPDATE ', 'INSERT ', 'DELETE ',
                     'action_submit()', 'action_approve()', 'action_reject()', 'action_post()', 'action_compute()'):
            self.assertNotIn(term, check)
        self.assertIn('env.cr.rollback()', check)
        self.assertIn('env.invalidate_all()', check)
        self.assertNotIn('r44_budgets.v1', check, 'the acceptance never depends on the demo phase')
        self.assertTrue(check.strip().splitlines()[-1].endswith("'read_only':True}"))
        assigned = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual({name for name in assigned if not name.startswith('r44bud_')}, {'r44_budgets'})
        for message in re.findall(r"assert [^\n]+?, \\?\s*'([^']+)'", check):
            self.assertTrue(message.startswith('budgets:'), message)


if __name__ == '__main__':
    unittest.main()
