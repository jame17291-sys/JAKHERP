"""HC-02: the queue, one check never harming another, the time limit, and keys that stay the same."""
from datetime import timedelta
import time
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from ..lib import registry as R
from ..models import check as check_module
from ..models.run import MAX_RESTARTS
from .common import HealthCase, flags, passes

QUIET = ('odoo.sql_db', 'odoo.addons.jakh_health.models.check', 'odoo.addons.jakh_health.models.run')


@tagged('post_install', '-at_install', 'jakh')
class TestHealthEngine(HealthCase):
    def results(self, run):
        return {result.check_code: result for result in run.sudo().result_ids}

    def run_quietly(self):
        with mute_logger(*QUIET):
            return self.run_now()

    # ---- one check never harms another

    def test_a_check_that_fails_or_is_too_slow_never_stops_the_others(self):
        def broken(model, context):
            raise RuntimeError('boom')

        def bad_sql(model, context):
            model.env.cr.execute('SELECT no_such_column FROM res_users')

        def slow_sql(model, context):
            model.env.cr.execute('SELECT pg_sleep(5)')
            return R.found([])

        def slow_python(model, context):
            time.sleep(0.6)
            return R.found([])

        with self.checks(A1=broken, A2=bad_sql, A3=slow_sql, A4=slow_python, A5=passes, A6=flags('res.users', self.manager.id)), \
                patch.object(check_module, 'TIME_LIMIT', 0.5):
            started = time.monotonic()
            run = self.run_quietly()
        self.assertLess(time.monotonic() - started, 4, 'The slow query was stopped, not waited for')
        self.assertEqual(run.state, 'done')
        self.assertEqual({code: (result.result, result.reason) for code, result in self.results(run).items()}, {
            'A1': ('could_not_check', 'failed'), 'A2': ('could_not_check', 'failed'), 'A3': ('could_not_check', 'time_limit'),
            'A4': ('could_not_check', 'time_limit'), 'A5': ('passed', False), 'A6': ('problems', False)})
        self.env.cr.execute('SHOW statement_timeout')
        self.assertEqual(self.env.cr.fetchone()[0], '0', 'The limit ends with the check')

    def test_a_check_cannot_change_anything(self):
        partner = self.env['res.partner'].create({'name': 'QA before'})

        def orm_write(model, context):
            model.env['res.partner'].browse(partner.id).name = 'QA changed'
            return R.found([])

        def sql_write(model, context):
            model.env.cr.execute("UPDATE res_partner SET name = 'QA changed' WHERE id = %s", [partner.id])
            return R.found([])

        with self.checks(A1=orm_write, A2=sql_write, A3=passes):
            run = self.run_quietly()
        self.env.invalidate_all()
        self.assertEqual(partner.name, 'QA before')
        results = self.results(run)
        self.assertEqual(results['A2'].result, 'could_not_check', 'PostgreSQL refuses the write')
        self.assertEqual(results['A3'].result, 'passed')
        partner.name = 'QA after'
        self.env.flush_all()                    # the transaction accepts writes again

    def test_another_companys_record_is_refused(self):
        theirs = self.env['project.project'].create({'name': 'QA theirs', 'company_id': self.other_company.id})
        ours = self.env['project.project'].create({'name': 'QA ours', 'company_id': self.company.id})
        shared = self.env['res.partner'].create({'name': 'QA shared contact', 'company_id': False})
        with self.checks(E1=flags('project.project', ours.id, theirs.id), E2=flags('project.project', ours.id),
                         A1=flags('res.users', self.other_manager.id), D1=flags('res.partner', shared.id)):
            results = self.results(self.run_quietly())
        self.assertEqual((results['E1'].result, results['E1'].item_ids.ids), ('could_not_check', []))
        self.assertEqual(results['A1'].result, 'could_not_check')
        self.assertEqual((results['E2'].result, results['D1'].result), ('problems', 'problems'))

    def test_a_check_reads_only_the_runs_company_and_its_thresholds(self):
        seen = []

        def look(model, context):
            seen.append((context.company, context.limits, model.env.companies, model.env.su))
            return R.found([])

        with self.checks(A2=(look, {'thresholds': {'most': 3}})):
            self.run_now()
            self.env['ir.config_parameter'].sudo().set_int('jakh_health.a2.most', 5)
            answer = self.env['jakh.health.run'].with_user(self.manager).with_company(self.company).request_run()
            self.env['ir.config_parameter'].sudo().set_int('jakh_health.a2.most', 9)
            with self.runner():
                self.env['jakh.health.run']._cron_run()
        self.assertEqual([limits for _company, limits, _companies, _su in seen], [{'most': 3}, {'most': 5}],
                         'A run keeps the thresholds it was asked with')
        self.assertTrue(all((company, companies, su) == (self.company, self.company, True) for company, _limits, companies, su in seen))
        self.assertEqual(self.env['jakh.health.run'].browse(answer['run_id']).plan, [['A2', {'most': 5}]])

    def test_a_check_for_an_addon_that_is_missing_is_not_applicable(self):
        with self.checks(A1=(passes, {'models': ('jakh.no.such.model',)}), A2=lambda model, context: R.not_applicable()):
            results = self.results(self.run_now())
        self.assertEqual({result.result for result in results.values()}, {'not_applicable'})

    # ---- what is stored

    def test_the_first_200_records_are_kept_with_the_true_total_and_the_worst_first(self):
        def many(model, context):
            return R.found([R.Item('jakh.approval.rule', key=(str(number),), severity='critical' if number == 249 else '')
                            for number in range(250)], total=900)

        with self.checks(B1=many):
            result = self.results(self.run_now())['B1']
        self.assertEqual((result.total, len(result.item_ids), result.severity), (900, 200, 'critical'))
        self.assertEqual(result.item_ids[0].severity, 'critical')

    def test_keys_are_the_same_in_every_run_and_follow_the_facts(self):
        reference = ['INV 7']

        def check(model, context):
            return R.found([R.Item('res.users', self.manager.id, facts={'reference': reference[0]}, amount=10)])

        with self.checks(C4=check):
            keys = []
            for value in ('INV 7', 'INV 7', 'INV 8'):
                reference[0] = value
                item = self.results(self.run_now())['C4'].item_ids
                keys.append((item.stable_key, item.facts_key))
        self.assertEqual(keys[0], keys[1])
        self.assertEqual(keys[1][0], keys[2][0])
        self.assertNotEqual(keys[1][1], keys[2][1])

    # ---- the queue

    def test_a_second_request_returns_the_run_that_waits_or_runs(self):
        Run = self.env['jakh.health.run'].with_user(self.manager).with_company(self.company)
        with self.checks(A1=passes):
            first, second = Run.request_run(), Run.request_run()
            self.assertEqual((second['run_id'], second['existing']), (first['run_id'], True))
            self.env['jakh.health.run'].sudo().browse(first['run_id']).state = 'running'
            self.assertEqual(Run.request_run()['run_id'], first['run_id'])
            other = self.env['jakh.health.run'].with_user(self.other_manager).with_company(self.other_company).request_run()
            self.assertNotEqual(other['run_id'], first['run_id'], 'Each company has its own queue place')

    def test_the_database_itself_refuses_a_second_active_run(self):
        from psycopg2.errors import UniqueViolation
        values = {'company_id': self.company.id, 'requested_by_id': self.manager.id, 'plan': []}
        Run = self.env['jakh.health.run'].sudo()
        Run.create(values)
        with mute_logger('odoo.sql_db'), self.assertRaises(UniqueViolation), self.env.cr.savepoint():
            Run.create({**values, 'state': 'running'})

    def test_nothing_runs_in_the_request_and_the_runner_is_woken(self):
        calls = []

        def check(model, context):
            calls.append(1)
            return R.found([])

        cron = self.env.ref('jakh_health.cron_runner')
        before = self.env['ir.cron.trigger'].search_count([('cron_id', '=', cron.id)])
        with self.checks(A1=check):
            answer = self.env['jakh.health.run'].with_user(self.manager).with_company(self.company).request_run()
            self.assertEqual((answer['state'], calls), ('queued', []))
            self.assertGreater(self.env['ir.cron.trigger'].search_count([('cron_id', '=', cron.id)]), before)

    def test_no_checks_installed_is_said_plainly_and_never_shown_as_good(self):
        Run = self.env['jakh.health.run'].with_company(self.company)
        self.env['res.lang']._activate_lang('ar_001')
        with self.checks():
            for lang, message in (('en_US', 'No health checks are installed'), ('ar_001', 'لا توجد فحوص سلامة مثبتة')):
                with self.assertRaisesRegex(UserError, message):
                    Run.with_user(self.manager).with_context(lang=lang).request_run()
            Run._cron_monthly()
        self.assertFalse(Run.sudo().search([('company_id', '=', self.company.id)]))

    def test_a_run_out_of_cron_time_goes_back_and_finishes_later_without_repeating(self):
        calls = []

        def note(code):
            return lambda model, context: calls.append(code) or R.found([])

        Run = self.env['jakh.health.run']
        with self.checks(A1=note('A1'), A2=note('A2'), A3=note('A3')):
            run = Run.browse(Run.with_user(self.manager).with_company(self.company).request_run()['run_id'])
            with self.runner(left=0):
                Run._cron_run()
            self.assertEqual((run.state, calls, run.restarts), ('queued', ['A1'], 0))
            with self.runner():
                Run._cron_run()
        self.assertEqual((run.state, calls), ('done', ['A1', 'A2', 'A3']))

    def test_a_run_whose_worker_stopped_carries_on_three_times_at_most(self):
        Run = self.env['jakh.health.run'].sudo()
        with self.checks(A1=passes, A2=passes):
            run = Run.browse(Run.with_user(self.manager).with_company(self.company).request_run()['run_id'])
            for number in range(1, MAX_RESTARTS + 1):
                run.write({'state': 'running', 'saved_at': fields.Datetime.now() - timedelta(minutes=11)})
                Run._recover()
                self.assertEqual((run.state, run.restarts), ('queued', number))
            run.write({'state': 'running', 'saved_at': fields.Datetime.now()})
            Run._recover()
            self.assertEqual(run.state, 'running', 'A run that is still saving is left alone')
            run.saved_at = fields.Datetime.now() - timedelta(minutes=11)
            Run._recover()
        self.assertEqual((run.state, run.stop_reason), ('failed', 'restarts'))

    def test_a_check_removed_during_a_run_is_not_passed(self):
        Run = self.env['jakh.health.run'].sudo()
        with self.checks(A1=passes, A2=passes):
            run = Run.browse(Run.with_user(self.manager).with_company(self.company).request_run()['run_id'])
        with self.checks(A1=passes), self.runner():
            Run._cron_run()
        results = self.results(run)
        self.assertEqual((results['A1'].result, results['A2'].result, results['A2'].reason), ('passed', 'could_not_check', 'removed'))

    def test_the_monthly_schedule_queues_each_company_and_deletes_old_runs(self):
        Run = self.env['jakh.health.run'].sudo()
        old = Run.create({'company_id': self.company.id, 'requested_by_id': self.manager.id, 'plan': [], 'state': 'done'})
        recent = Run.create({'company_id': self.company.id, 'requested_by_id': self.manager.id, 'plan': [], 'state': 'done'})
        self.env.flush_all()
        self.env.cr.execute("UPDATE jakh_health_run SET create_date = now() - interval '25 months' WHERE id = %s", [old.id])
        self.env.cr.execute("UPDATE jakh_health_run SET create_date = now() - interval '23 months' WHERE id = %s", [recent.id])
        self.env.invalidate_all()
        with self.checks(A1=passes):
            Run._cron_monthly()
            Run._cron_monthly()
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        for company in (self.company, self.other_company):
            self.assertEqual(Run.search([('company_id', '=', company.id), ('state', '=', 'queued')]).mapped('origin'), ['schedule'])

    def test_each_run_is_in_the_audit_log(self):
        with self.checks(A1=passes, A2=flags('res.users', self.manager.id)):
            run = self.run_now()
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.health.run'), ('resource_id', '=', run.id)])
        self.assertEqual(sorted(events.mapped('operation')), ['health.run.finished', 'health.run.requested'])
        self.assertEqual(events.actor_id, self.manager)

    def test_every_declared_check_has_its_method(self):
        Checks = self.env['jakh.health.check']
        for code, check in Checks._checks().items():
            self.assertTrue(callable(getattr(Checks, check.method, None)), code)

    def test_all_shipped_checks_finish_through_the_queue(self):
        run = self.run_now()
        results = self.results(run)
        self.assertEqual(run.state, 'done')
        self.assertEqual(set(results), set(self.env['jakh.health.check']._checks()))
        self.assertEqual(set(run.sudo().result_ids.mapped('area')), set(R.AREAS))
        for code, result in results.items():
            self.assertNotEqual(result.result, R.COULD_NOT_CHECK, (code, result.reason))
