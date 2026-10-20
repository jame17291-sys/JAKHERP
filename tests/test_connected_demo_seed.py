"""Connected seed boundary regressions without a native database or network."""
import ast
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import seed_connected_demo as seed
import seed_construction_demo as original


def target(**changes):
    values = dict(database='retained_demo', company_id=7, company_name='My Company',
                  currency='USD', db_host='127.0.0.1', db_port=5432, prefix='JD2')
    values.update(changes)
    return seed.Target(**values)


class TargetAndTransportTests(unittest.TestCase):
    def test_explicit_target_identity_and_company_scoped_key(self):
        selected = target()
        self.assertNotEqual(selected.manifest_key, target(company_id=8).manifest_key)
        self.assertNotEqual(selected.scenario, target(prefix='JD3').scenario)
        self.assertNotIn(selected.manifest_key, ('jakh.demo.manifest', 'jakh.demo.enabled'))
        for key, value in [('company_id', True), ('company_id', 0), ('database', ''),
                           ('company_name', ''), ('currency', 'usd'), ('prefix', 'JDM-LONG'),
                           ('prefix', '../x'), ('db_host', ''), ('db_port', True), ('db_port', 0)]:
            with self.subTest(key=key, value=value), self.assertRaises(seed.RecoveryRejected):
                target(**{key: value})

    def test_only_database_ip_and_port_permitted_and_smtp_always_forbidden(self):
        endpoints = [(seed.socket.AF_INET, seed.socket.SOCK_STREAM, 6, '', ('172.30.0.2', 5432))]
        with patch.object(seed.socket, 'getaddrinfo', return_value=endpoints), \
                patch.object(seed.socket.socket, 'connect', return_value='database') as connect, \
                patch.object(seed.socket.socket, 'connect_ex', return_value=0) as connect_ex, \
                patch.object(seed.smtplib.SMTP, 'connect') as smtp, \
                patch.object(seed.smtplib.SMTP_SSL, 'connect') as smtp_ssl:
            with seed.database_only(target(db_host='db')):
                self.assertEqual(seed.socket.socket.connect(object(), ('172.30.0.2', 5432)), 'database')
                self.assertEqual(seed.socket.socket.connect_ex(object(), ('172.30.0.2', 5432)), 0)
                for endpoint in [('172.30.0.2', 465), ('172.30.0.3', 5432), ('127.0.0.1', 5432),
                                 ('db', 5432), '/tmp/database.sock', ('8.8.8.8', 443)]:
                    for operation in (seed.socket.socket.connect, seed.socket.socket.connect_ex):
                        with self.subTest(endpoint=endpoint), self.assertRaises(seed.RecoveryRejected):
                            operation(object(), endpoint)
                for cls in (seed.smtplib.SMTP, seed.smtplib.SMTP_SSL):
                    with self.assertRaises(seed.RecoveryRejected):
                        cls.connect(object(), '172.30.0.2', 5432)
            self.assertEqual(connect.call_count, 1)
            self.assertEqual(connect_ex.call_count, 1)
            smtp.assert_not_called(); smtp_ssl.assert_not_called()

    def test_public_mixed_or_metadata_endpoint_rejected_before_guard(self):
        for address in ('8.8.8.8', '0.0.0.0', '169.254.169.254', '224.0.0.1'):
            endpoints = [(2, 1, 6, '', ('127.0.0.1', 5432)), (2, 1, 6, '', (address, 5432))]
            with self.subTest(address=address), patch.object(seed.socket, 'getaddrinfo', return_value=endpoints), \
                    self.assertRaises(seed.RecoveryRejected):
                with seed.database_only(target()):
                    self.fail('invalid endpoint entered guard')

    def test_v1_parameter_defaults_preserve_original_identity(self):
        import inspect
        defaults = inspect.signature(original.Demo).parameters
        self.assertEqual(defaults['scenario'].default, original.SCENARIO)
        self.assertEqual(defaults['prefix'].default, original.PREFIX)
        self.assertEqual(defaults['label_prefix'].default, 'DEMO ONLY — ')
        self.assertTrue(defaults['allow_fill_stock_defaults'].default)


class Cursor:
    def __init__(self):
        self.dbname = 'retained_demo'
        self.commits = self.rollbacks = 0
        self.statements = []
        self.result = (True,)

    def execute(self, sql, values=None):
        self.statements.append((sql, values))

    def fetchone(self):
        return self.result

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


@contextmanager
def transaction_fixture(existing=False, queue_mail=False, empty_defaults=False):
    cursor = Cursor()
    manifest = {'records': {'project': {'model': 'project.project', 'id': 55}}, 'marker': 'new-scenario'}
    parameters = MagicMock()
    parameters.get_str.return_value = json.dumps(manifest) if existing else ''
    mail = MagicMock()
    mail.search.side_effect = [SimpleNamespace(ids=[1]), SimpleNamespace(ids=[1, 2] if queue_mail else [1])]

    class Environment:
        cr = cursor
        company = {'account_stock_journal_id': not empty_defaults,
                   'account_stock_valuation_id': not empty_defaults}

        def __getitem__(self, model):
            return {'ir.config_parameter': parameters, 'mail.mail': mail}[model]

    scenario = MagicMock()
    scenario.run.return_value = manifest
    with ExitStack() as stack:
        transport = stack.enter_context(patch.object(seed, 'database_only'))
        transport.return_value.__enter__.return_value = None
        validation = stack.enter_context(patch.object(seed, 'validate_target'))
        saved = stack.enter_context(patch.object(seed, 'validate_saved'))
        collisions = stack.enter_context(patch.object(seed, 'preflight_collisions'))
        exclusive = stack.enter_context(patch.object(seed, 'require_exclusive_database'))
        configuration = stack.enter_context(patch.object(seed, 'configuration_snapshot', return_value={}))
        factory = stack.enter_context(patch.object(seed, 'ConnectedDemo', return_value=scenario))
        yield SimpleNamespace(env=Environment(), cursor=cursor, scenario=scenario,
                              parameters=parameters, saved=saved, collisions=collisions,
                              factory=factory, manifest=manifest, validation=validation,
                              configuration=configuration, exclusive=exclusive)


class TransactionTests(unittest.TestCase):
    def test_default_is_full_rehearsal_rollback_and_only_v2_marker_is_staged(self):
        with transaction_fixture() as f:
            result = seed.run_seed(f.env, target())
            self.assertEqual(result['result'], 'rehearsed-rolled-back')
            self.assertFalse(result['committed'])
            self.assertEqual((f.cursor.commits, f.cursor.rollbacks), (0, 1))
            self.assertEqual(f.parameters.set_str.call_args.args[0], target().manifest_key)
            f.parameters.set_bool.assert_not_called()

    def test_explicit_commit_once_only_after_scenario_validation_and_marker(self):
        with transaction_fixture() as f:
            order = []
            f.scenario.run.side_effect = lambda: order.append('scenario') or f.manifest
            f.saved.side_effect = lambda *args: order.append('validation')
            f.parameters.set_str.side_effect = lambda *args: order.append('marker')
            original_commit = f.cursor.commit
            # Observe the real instance commit after the early-commit patch exits.
            with patch.object(f.cursor, 'commit', side_effect=lambda: (order.append('commit'), original_commit())):
                result = seed.run_seed(f.env, target(), commit=True)
            self.assertEqual(order, ['scenario', 'validation', 'marker', 'commit'])
            self.assertTrue(result['committed'])
            self.assertEqual((f.cursor.commits, f.cursor.rollbacks), (1, 0))

    def test_existing_marker_validates_read_only_without_replay_even_with_commit_flag(self):
        with transaction_fixture(existing=True) as f:
            result = seed.run_seed(f.env, target(), commit=True)
            self.assertEqual(result['result'], 'existing')
            f.saved.assert_called_once()
            f.scenario.run.assert_not_called(); f.collisions.assert_not_called()
            f.parameters.set_str.assert_not_called()
            self.assertEqual((f.cursor.commits, f.cursor.rollbacks), (0, 1))

    def test_wrong_target_and_collisions_reject_before_scenario(self):
        for phase in ('validation', 'exclusive', 'collisions'):
            with self.subTest(phase=phase), transaction_fixture() as f:
                getattr(f, phase).side_effect = seed.RecoveryRejected('unsafe target')
                with self.assertRaises(seed.RecoveryRejected):
                    seed.run_seed(f.env, target(), commit=True)
                f.scenario.run.assert_not_called(); f.parameters.set_str.assert_not_called()
                self.assertEqual((f.cursor.commits, f.cursor.rollbacks), (0, 1))

    def test_early_commit_or_queued_mail_rolls_back_complete_scenario(self):
        for queued in (False, True):
            with self.subTest(queued=queued), transaction_fixture(queue_mail=queued) as f:
                if not queued:
                    f.scenario.run.side_effect = lambda: f.cursor.commit()
                with self.assertRaises(seed.RecoveryRejected):
                    seed.run_seed(f.env, target(), commit=True)
                f.parameters.set_str.assert_not_called()
                self.assertEqual((f.cursor.commits, f.cursor.rollbacks), (0, 1))

    def test_empty_stock_defaults_need_explicit_opt_in(self):
        with transaction_fixture(empty_defaults=True) as f:
            with self.assertRaisesRegex(seed.RecoveryRejected, 'explicit authorization'):
                seed.run_seed(f.env, target())
            f.scenario.run.assert_not_called()
        with transaction_fixture(empty_defaults=True) as f:
            seed.run_seed(f.env, target(), allow_fill_stock_defaults=True)
            self.assertTrue(f.factory.call_args.kwargs['allow_fill_stock_defaults'])

    def test_lock_collision_and_corrupt_marker_never_replay(self):
        for broken in ('lock', 'json', 'huge'):
            with self.subTest(broken=broken), transaction_fixture(existing=True) as f:
                if broken == 'lock': f.cursor.result = (False,)
                elif broken == 'json': f.parameters.get_str.return_value = '{bad'
                else: f.parameters.get_str.return_value = 'x' * 524289
                with self.assertRaises(seed.RecoveryRejected):
                    seed.run_seed(f.env, target(), commit=True)
                f.scenario.run.assert_not_called(); f.parameters.set_str.assert_not_called()
                self.assertEqual(f.cursor.commits, 0)

    def test_unexpected_existing_configuration_change_rejects_and_rolls_back(self):
        with transaction_fixture() as f:
            f.configuration.side_effect = [{}, {'existing-configuration-changed': []}]
            with self.assertRaisesRegex(seed.RecoveryRejected, 'Existing configuration changed'):
                seed.run_seed(f.env, target(), commit=True)
            f.parameters.set_str.assert_not_called()
            self.assertEqual((f.cursor.commits, f.cursor.rollbacks), (0, 1))


class TargetValidationTests(unittest.TestCase):
    def environment(self):
        env = MagicMock()
        env.su = False; env.cr.dbname = 'retained_demo'
        env.company.id = 7; env.company.name = 'My Company'; env.company.currency_id.name = 'USD'
        env.companies.ids = [7]; env.user.company_ids.ids = [7]
        env.user.has_group.return_value = True
        env.cr._cnx.get_dsn_parameters.return_value = {'host': '127.0.0.1', 'port': '5432'}
        env.cr.fetchone.return_value = ('retained_demo', 'demo_role', False, False, False, False, 'demo_role')
        env.__getitem__.return_value.search.return_value.mapped.return_value = list(seed.REQUIRED_MODULES)
        return env

    def test_exact_non_superuser_owner_company_database_endpoint_and_modules_required(self):
        env = self.environment(); seed.validate_target(env, target())
        env.company.check_access.assert_called_once_with('write')
        for mutate in (
            lambda e: setattr(e, 'su', True),
            lambda e: setattr(e.cr, 'dbname', 'another_database'),
            lambda e: setattr(e.company, 'id', 8),
            lambda e: setattr(e.company, 'name', 'Renamed company'),
            lambda e: setattr(e.company.currency_id, 'name', 'AED'),
            lambda e: setattr(e.companies, 'ids', [7, 8]),
            lambda e: setattr(e.user.company_ids, 'ids', [8]),
            lambda e: setattr(e.user.has_group, 'return_value', False),
            lambda e: setattr(e.cr._cnx.get_dsn_parameters, 'return_value', {'host': 'another', 'port': '5432'}),
            lambda e: setattr(e.cr._cnx.get_dsn_parameters, 'return_value', {'host': '127.0.0.1', 'port': '5433'}),
            lambda e: setattr(e.__getitem__.return_value.search.return_value.mapped, 'return_value', ['jakh_core']),
        ):
            env = self.environment(); mutate(env)
            with self.subTest(mutate=mutate), self.assertRaises(seed.RecoveryRejected):
                seed.validate_target(env, target())

    def test_database_role_privileges_and_owner_cannot_be_relaxed(self):
        baseline = ['retained_demo', 'demo_role', False, False, False, False, 'demo_role']
        for position, value in ((0, 'another_db'), (2, True), (3, True), (4, True), (5, True), (6, 'other_owner')):
            env = self.environment(); row = baseline.copy(); row[position] = value
            env.cr.fetchone.return_value = tuple(row)
            with self.subTest(position=position), self.assertRaises(seed.RecoveryRejected):
                seed.validate_target(env, target())


class DraftCostAndProgressSourceTests(unittest.TestCase):
    def builder(self):
        demo = object.__new__(seed.ConnectedDemo)
        demo.env = MagicMock()
        demo.company = SimpleNamespace(id=7)
        demo.code_prefix = 'JD2'
        demo.scenario = target().scenario
        demo.label_prefix = 'DEMO ONLY [JD2] — '
        demo.today = '2026-10-17'
        demo.save = MagicMock()
        return demo

    def test_full_cost_service_products_are_distinct_draft_inputs_before_handover(self):
        demo = self.builder()
        lines = [SimpleNamespace(code='JD2-' + code, name=demo.label_prefix + code.title(),
                                 total_quantity=quantity, budget_total=budget,
                                 uom_id=SimpleNamespace(id=4), write=MagicMock())
                 for code, quantity, budget in (('STRUCTURE', 112, 9856),
                                                ('FINISHES', 224, 9856), ('MEP', 11.2, 6160))]
        products = [SimpleNamespace(id=number) for number in (101, 102, 103)]
        demo.env['product.product'].create.side_effect = products
        estimate = SimpleNamespace(state='draft', line_ids=lines)
        demo._prepare_award_sources(estimate)
        creates = demo.env['product.product'].create.call_args_list
        self.assertEqual([call.args[0]['standard_price'] for call in creates], [88, 44, 550])
        self.assertEqual([call.args[0]['default_code'] for call in creates],
                         ['JD2-A-STRUCTURE', 'JD2-A-FINISHES', 'JD2-A-MEP'])
        self.assertAlmostEqual(sum(line.total_quantity * call.args[0]['standard_price']
                                   for line, call in zip(lines, creates)), 25872)
        for line, product, call in zip(lines, products, creates):
            line.write.assert_called_once_with({'product_id': product.id})
            self.assertEqual(call.args[0]['company_id'], 7)
            self.assertEqual(call.args[0]['type'], 'service')
            self.assertEqual(call.args[0]['uom_id'], 4)
        demo.env.sudo.assert_not_called()
        demo.env['sale.order.line'].write.assert_not_called()

    def test_frozen_or_incomplete_cost_sources_are_rejected_without_changes(self):
        for state, quantity, budget in (('approved', 10, 800), ('draft', 0, 800),
                                         ('draft', 10, 0), ('draft', float('nan'), 800)):
            demo = self.builder()
            line = SimpleNamespace(total_quantity=quantity, budget_total=budget)
            with self.subTest(state=state, quantity=quantity, budget=budget), self.assertRaises(seed.RecoveryRejected):
                demo._prepare_award_sources(SimpleNamespace(state=state, line_ids=[line]))
            demo.env['product.product'].create.assert_not_called()
            demo.save.assert_not_called()

    def test_v1_hook_is_noop_and_runs_before_any_estimate_version_or_approval(self):
        original.Demo._prepare_award_sources(None, None)
        tree = ast.parse((ROOT / 'scripts/seed_construction_demo.py').read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'Demo')
        award = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'award')
        calls = [(node.func.attr, node.lineno) for node in ast.walk(award)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        hook_line = next(line for name, line in calls if name == '_prepare_award_sources')
        self.assertTrue(all(hook_line < line for name, line in calls if
                            name in {'action_save_version', 'action_submit', 'action_approve', 'action_handover'}))

    def test_unstarted_progress_is_explicit_and_submitted_then_accepted_by_actual_roles(self):
        class WBS(list):
            def filtered(self, predicate):
                return WBS(row for row in self if predicate(row))

            def mapped(self, field):
                return [getattr(row, field) for row in self]

        demo = self.builder()
        manager, director = MagicMock(), MagicMock()
        demo.actor_env = MagicMock(side_effect=lambda role: {'project_manager': manager, 'director': director}[role])
        demo.stages = [{'key': 'execution', 'record_keys': [], 'completed_steps': []}]
        structure, finishes, mep = [SimpleNamespace(id=i, code='JD2-' + code, budget_amount=amount)
                                   for i, code, amount in ((1, 'STRUCTURE', 9856), (2, 'FINISHES', 9856), (3, 'MEP', 6160))]
        job = {'prefix': '', 'project': SimpleNamespace(id=19, jakh_wbs_ids=WBS([structure, finishes, mep])),
               'wbs': structure}
        created, accepted, events = [], [], []

        def create(values):
            source, reviewed = MagicMock(), MagicMock()
            source.action_submit.side_effect = lambda: events.append('submit')
            source.with_env.side_effect = lambda env: events.append(('reviewer', env is director)) or reviewed
            reviewed.action_accept.side_effect = lambda: events.append('accept')
            created.append(values); accepted.append(reviewed)
            return source

        manager['jakh.project.schedule.progress'].create.side_effect = create
        with patch.object(original.Demo, 'execution') as inherited:
            demo.execution(job)
            inherited.assert_called_once_with(job)
        self.assertEqual(events, ['submit', ('reviewer', True), 'accept'] * 2)
        self.assertEqual({row['wbs_id'] for row in created}, {2, 3})
        self.assertEqual(len({row['external_id'] for row in created}), 2)
        for values in created:
            self.assertEqual(values['source_system'], 'verified')
            self.assertEqual(values['project_id'], 19)
            self.assertEqual((values['planned_value'], values['earned_value'], values['progress_percent']), (0, 0, 0))
            self.assertNotIn('state', values)
            self.assertNotIn('accepted_at', values)
        self.assertEqual([call.args[0] for call in demo.save.call_args_list], ['progress_finishes', 'progress_mep'])
        self.assertEqual(demo.stages[0]['record_keys'], ['progress_finishes', 'progress_mep'])


def minimal_manifest(selected):
    return {'schema': 2, 'seed_version': seed.VERSION, 'scenario': selected.scenario,
            'prefix': selected.prefix, 'synthetic': True, 'status': 'complete',
            'database': selected.database, 'company_id': selected.company_id,
            'currency': selected.currency,
            'identity': {'database': selected.database, 'company_id': selected.company_id,
                         'company_name': selected.company_name, 'currency': selected.currency},
            'records': {'project': {'model': 'project.project', 'id': 5, 'create_uid': 2}}}


class ManifestAndSourceTests(unittest.TestCase):
    def test_wrong_company_currency_database_version_or_schema_rejected_before_browse(self):
        env = MagicMock()
        for key, value in [('schema', True), ('schema', 1), ('seed_version', 'v1'),
                           ('scenario', 'another'), ('company_id', 8), ('database', 'other'),
                           ('currency', 'AED'), ('synthetic', False), ('status', 'partial'),
                           ('identity', {}), ('records', {})]:
            with self.subTest(key=key):
                manifest = minimal_manifest(target()); manifest[key] = value
                with self.assertRaises(seed.RecoveryRejected):
                    seed.validate_saved(env, target(), manifest)
        env.__getitem__.assert_not_called()

    def test_unknown_model_or_boolean_id_never_becomes_record_browser(self):
        for reference in ({'model': 'res.users', 'id': 2, 'create_uid': 2},
                          {'model': 'project.project', 'id': True, 'create_uid': 2},
                          {'model': 'project.project', 'id': 5, 'create_uid': None}):
            env = MagicMock(); manifest = minimal_manifest(target())
            manifest['records']['project'] = reference
            with self.assertRaises(seed.RecoveryRejected): seed.validate_saved(env, target(), manifest)
            env.__getitem__.assert_not_called()

    def test_business_builder_has_no_sudo_deletion_or_direct_state_assignment(self):
        tree = ast.parse((ROOT / 'scripts/seed_connected_demo.py').read_text())
        builder = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'ConnectedDemo')
        forbidden = {'sudo', 'unlink', 'execute', 'commit', 'rollback'}
        for node in ast.walk(builder):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                self.assertNotIn(node.func.attr, forbidden)
                if node.func.attr in ('create', 'write') and node.args and isinstance(node.args[0], ast.Dict):
                    self.assertNotIn('state', [key.value for key in node.args[0].keys if isinstance(key, ast.Constant)])


if __name__ == '__main__':
    unittest.main()
