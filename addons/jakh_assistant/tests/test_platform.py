"""Phase 4 platform (JA-19, JA-25, JA-78, JA-79, JA-80) with a fake Claude client, on a fresh synthetic
database: job type versions, the job queue and resuming, tool identity, cost, and the nightly run."""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from ..lib import jobtypes as jobtypes_lib
from ..models import ask as ask_module
from ..models import nightly as nightly_module
from .common import CommercialFixtures, FakeClient, make_ready, message, tool_use

PASSED = message([tool_use('record_check', {'passed': True, 'issues': []}, 'c1')], 'tool_use')
DONE = message([{'type': 'text', 'text': 'Drafted the cover letter.'}])


@tagged('post_install', '-at_install')
class PlatformCase(CommercialFixtures):
    def setUp(self):
        super().setUp()
        make_ready(self, (self.manager, self.plain, self.admin))
        self.Version = self.env['jakh.assistant.job.version']

    def jobs(self, user=None):
        return self.env['jakh.assistant.job'].with_user(user or self.manager).with_company(self.company).with_context(
            jakh_assistant_sync=True)

    def start(self, job_type='payment_application'):
        values = {'project_id': self.project.id, 'period_end': fields.Date.to_string(fields.Date.today())}
        return self.env['jakh.assistant.job'].browse(self.jobs().start(job_type, values))

    def run_jobs(self, replies):
        client = FakeClient(replies)
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            self.env['jakh.assistant.job'].with_context(jakh_assistant_sync=True)._cron_run_jobs()
        return client

    def letter(self, tool_id='t1'):
        return tool_use('draft_record', {'draft_type': 'letter', 'project_id': self.project.id,
                                         'title': 'QA cover letter', 'body': 'Please find our application.',
                                         'lines': []}, tool_id)

    def allow(self, job_type='payment_application'):
        version = self.Version._current(job_type)
        version.with_user(self.admin).action_allow()
        return version

    # ------------------------------------------------------------ JA-19 job type versions

    def test_a_version_that_has_not_passed_takes_no_new_jobs(self):
        version = self.Version._current('payment_application')
        self.assertEqual(version.state, 'new')
        self.assertEqual(version.digest, jobtypes_lib.digest(jobtypes_lib.config('payment_application')))
        self.assertEqual(version.config_json['effort'], 'high')
        with self.assertRaises(UserError):
            self.start()
        with self.assertRaises(AccessError):
            version.with_user(self.manager).action_allow()
        self.allow()
        job = self.start()
        self.assertEqual((job.version_id, job.budget_usd), (version, 10.0))
        self.assertIn(version.digest[:8], job.job_version)

    def test_an_evaluation_report_passes_only_its_own_version(self):
        version = self.Version._current('notice_of_claim')
        report = {'live': True, 'gate_passed': True, 'job_versions': jobtypes_lib.digests(), 'rates': {}}
        with self.assertRaises(UserError):
            version.with_user(self.admin).record_evaluation(dict(report, job_versions={'notice_of_claim': 'other'}))
        with self.assertRaises(UserError):
            version.with_user(self.admin).record_evaluation(dict(report, gate_passed=False))
        with self.assertRaises(UserError):
            version.with_user(self.admin).record_evaluation(dict(report, live=False))
        with self.assertRaises(AccessError):
            version.with_user(self.manager).record_evaluation(report)
        version.with_user(self.admin).record_evaluation(report)
        self.assertEqual((version.state, version.decided_by), ('passed', self.admin))

    def test_a_merge_makes_a_new_version_and_running_jobs_keep_theirs(self):
        old = self.allow()
        running = self.start()
        changed = dict(jobtypes_lib.config('payment_application'), playbook='QA changed playbook, version 2.\n')
        with patch.object(jobtypes_lib, 'config', lambda job_type: changed):
            new = self.Version._current('payment_application')
            self.assertNotEqual(new, old)
            self.assertEqual(new.state, 'new')
            # The new release's version has not passed: new jobs still go to the one that did.
            self.assertEqual(self.start().version_id, old)
            # The running job is rebuilt from its own version, not from the files.
            client = self.run_jobs([DONE, PASSED])
            system = ' '.join(block['text'] for block in client.requests[0]['system'])
            self.assertIn('Payment application', system)
            self.assertNotIn('QA changed playbook', system)
            self.assertEqual(running.status, 'ready')
            new.with_user(self.admin).action_allow()
            self.assertEqual(self.start().version_id, new)

    # ------------------------------------------------------------ JA-78 tool calls

    def test_job_tools_run_as_the_owner_in_the_jobs_company(self):
        self.allow()
        job = self.start()
        gateway = self.env['jakh.assistant.gateway']
        refused = gateway.with_user(self.plain).with_company(self.company)._run(
            'job', 'report_step', {'text': 'x', 'records': []}, 'toolu_x', job=job.sudo())
        self.assertTrue(refused['is_error'])
        other = gateway.with_user(self.manager).with_company(self.other_company)
        self.manager.sudo().company_ids = [(4, self.other_company.id)]
        refused = other._run('job', 'report_step', {'text': 'x', 'records': []}, 'toolu_y', job=job.sudo())
        self.assertTrue(refused['is_error'])
        sneaky = gateway.with_user(self.manager).with_company(self.company)._run(
            'job', 'search_records', {'record_type': 'project', 'query': 'QA', 'company_id': self.other_company.id},
            'toolu_z', job=job.sudo())
        self.assertTrue(sneaky['is_error'])
        rows = self.env['jakh.assistant.audit'].sudo().search([('job_id', '=', job.id)])
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row.error for row in rows))
        self.assertEqual(set(rows.mapped('company_id')), {self.company, self.other_company})

    # ------------------------------------------------------------ JA-79 queue and resuming, JA-80 cost

    def test_each_turn_is_saved_and_every_call_is_priced(self):
        self.allow()
        job = self.start()
        self.run_jobs([message([self.letter()], 'tool_use'), DONE, PASSED])
        self.assertEqual(job.status, 'ready')
        self.assertTrue(job.heartbeat_at)
        usage = job.sudo().usage_json
        self.assertEqual(len(usage), 3)                       # two work calls and the second check
        self.assertAlmostEqual(sum(row['cost_usd'] for row in usage), job.cost_usd, places=5)
        self.assertFalse(job.sudo().done_json)

    def test_a_stopped_worker_resumes_from_the_saved_turn_without_running_a_tool_twice(self):
        self.allow()
        job = self.start()
        first = job.with_user(self.manager)._first_messages()
        done_result = {'type': 'tool_result', 'tool_use_id': 't1',
                       'content': [{'type': 'text', 'text': 'Drafted letter QA cover letter.'}]}
        pending = {'role': 'assistant', 'content': [self.letter('t1'), tool_use(
            'report_step', {'text': 'Drafted the cover letter.', 'records': []}, 't2')]}
        job.sudo().write({'status': 'working', 'messages_json': first + [pending], 'done_json': {'t1': done_result},
                          'tool_calls': 1, 'heartbeat_at': fields.Datetime.now() - timedelta(hours=1)})
        client = self.run_jobs([DONE, PASSED])
        self.assertEqual((job.status, job.restarts), ('ready', 1))
        audit = self.env['jakh.assistant.audit'].sudo().search([('job_id', '=', job.id)])
        self.assertEqual(audit.mapped('tool'), ['report_step'])          # the letter was not drafted again
        results = [message for message in client.requests[0]['messages'] if message['role'] == 'user'][-1]['content']
        self.assertEqual([block.get('tool_use_id') for block in results], ['t1', 't2'])
        self.assertEqual(results[0], done_result)
        self.assertIn('worker running this job stopped', ' '.join(job.step_ids.mapped('text')))
        self.assertEqual(job.tool_calls, 2)

    def test_a_live_worker_is_not_taken_over_and_three_restarts_stop_the_job(self):
        self.allow()
        job = self.start()
        job.sudo().write({'status': 'working', 'heartbeat_at': fields.Datetime.now() - timedelta(minutes=5)})
        self.run_jobs([])
        self.assertEqual(job.status, 'working')
        job.sudo().write({'heartbeat_at': fields.Datetime.now() - timedelta(hours=1), 'restarts': 3})
        self.run_jobs([])
        self.assertEqual((job.status, job.error_code), ('failed', 'restarts'))


@tagged('post_install', '-at_install')
class NightlyRunCase(CommercialFixtures):
    def setUp(self):
        super().setUp()
        make_ready(self, (self.manager, self.admin))
        self.service = self.env.ref(nightly_module.SERVICE_USER)
        # Without the auditor preset from Users & Access, the run does not start.
        self.assertEqual(self.env['jakh.assistant.nightly.run']._ready(self.company), (False, 'service_user_access'))
        setup = self.env['jakh.access.setup'].with_user(self.admin).create({
            'target_user_id': self.service.id, 'preset_id': self.env.ref('jakh_core.access_preset_auditor').id,
            'project_scope': 'company', 'company_ids': [(6, 0, self.company.ids)], 'company_id': self.company.id,
            'reason': 'QA nightly run service user'})
        setup.action_preview()
        setup.action_apply()
        self.tonight = fields.Date.today()
        self.clause = self.env['jakh.assistant.notice.clause'].with_user(self.manager).create({
            'contract_id': self.contract.id, 'clause': '20.1', 'trigger': 'An event giving rise to a claim',
            'trigger_event': 'variation', 'days_limit': 28})
        self.clause.with_user(self.manager).action_confirm()
        self.letter = self.env['jakh.project.correspondence'].sudo().create({
            'subject': 'QA instruction to resequence the slab pours', 'project_id': self.project.id,
            'kind': 'letter', 'direction': 'incoming', 'channel': 'email',
            'sent_received_at': fields.Datetime.now() - timedelta(days=1),
            'body': 'The Engineer instructs the contractor to resequence the level 3 slab pours.'})

    def start_runs(self):
        Run = self.env['jakh.assistant.nightly.run'].with_context(jakh_assistant_sync=True)
        with patch.object(nightly_module.AssistantNightlyRun, '_gulf_today', lambda run: self.tonight):
            return Run._cron_start()

    def run_queue(self, replies):
        client = FakeClient(replies)
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            self.env['jakh.assistant.job'].with_context(jakh_assistant_sync=True)._cron_run_jobs()
        return client

    def flag(self, key='E1', clause=None, tool_id='n1'):
        return tool_use('post_brief_item', {'event_key': key, 'clause_id': (clause or self.clause).id,
                                            'why': 'The letter instructs a change in sequence, a claim event.'}, tool_id)

    def test_the_nightly_run_flags_a_notice_event_and_jakh_sets_the_deadline(self):
        runs = self.start_runs()
        run = runs.filtered(lambda row: row.company_id == self.company)
        self.assertEqual((run.status, run.events_count, run.budget_usd), ('requested', 1, 5.0))
        client = self.run_queue([message([self.flag()], 'tool_use'),
                                 message([{'type': 'text', 'text': 'Flagged 1 event.'}])])
        self.assertEqual((run.status, run.findings_count), ('done', 1))
        request = client.requests[0]
        self.assertEqual(request['output_config']['effort'], 'medium')
        self.assertEqual(sorted(tool['name'] for tool in request['tools']), sorted(nightly_module.NIGHTLY_TOOLS))
        system = ' '.join(block['text'] for block in request['system'])
        self.assertIn('Notice events tonight', system)
        self.assertIn('QA instruction to resequence', request['messages'][0]['content'][-1]['text'])
        finding = run.finding_ids
        self.assertEqual(finding.due_date, self.letter.sent_received_at.date() + timedelta(days=28))
        audit = self.env['jakh.assistant.audit'].sudo().search([('nightly_run_id', '=', run.id)])
        self.assertEqual((audit.user_id, audit.surface, audit.tool),
                         (self.env.ref(nightly_module.SERVICE_USER), 'watch', 'post_brief_item'))
        self.assertEqual(len(run.sudo().usage_json), 2)
        self.assertGreater(run.cost_usd, 0)
        # The morning brief turns the flag into an item for people whose role fits.
        self.env['jakh.assistant.brief']._build_company(self.company, self.tonight)
        item = self.env['jakh.assistant.brief.item'].sudo().search([('user_id', '=', self.manager.id),
                                                                    ('watch_key', '=', 'nightly_notice')])
        self.assertEqual(item.due_date, finding.due_date)
        # One run per company per night.
        self.assertFalse(self.start_runs().filtered(lambda row: row.company_id == self.company))

    def test_the_run_refuses_flags_the_rule_already_makes_and_unknown_events(self):
        rule_clause = self.env['jakh.assistant.notice.clause'].with_user(self.manager).create({
            'contract_id': self.contract.id, 'clause': '1.9', 'trigger': 'Letters', 'trigger_event': 'incoming_letter',
            'days_limit': 14})
        rule_clause.with_user(self.manager).action_confirm()
        run = self.start_runs().filtered(lambda row: row.company_id == self.company)
        self.assertEqual(run.events_json['events'][0]['rule_matches'], [rule_clause.id])
        self.run_queue([message([self.flag(clause=rule_clause), self.flag('E9', tool_id='n2')], 'tool_use'),
                        message([{'type': 'text', 'text': 'Flagged 0 events.'}])])
        self.assertEqual((run.status, run.findings_count), ('done', 0))
        errors = self.env['jakh.assistant.audit'].sudo().search([('nightly_run_id', '=', run.id)]).mapped('error')
        self.assertEqual(len([error for error in errors if error]), 2)

    def test_a_quiet_night_makes_no_api_call_and_the_budget_stops_a_run(self):
        self.letter.unlink()
        run = self.start_runs().filtered(lambda row: row.company_id == self.company)
        self.assertEqual((run.status, run.events_count), ('done', 0))
        self.run_queue([])                       # a call would fail: the fake client has no replies
        run.unlink()
        self.env['jakh.project.correspondence'].sudo().create({
            'subject': 'QA second letter', 'project_id': self.project.id, 'kind': 'letter', 'direction': 'incoming',
            'channel': 'email', 'sent_received_at': fields.Datetime.now()})
        run = self.start_runs().filtered(lambda row: row.company_id == self.company)
        run.sudo().budget_usd = 0.001
        self.run_queue([message([self.flag()], 'tool_use')])
        self.assertEqual((run.status, run.stop_code, run.findings_count), ('done', 'budget', 1))

    def test_only_the_service_user_runs_the_nightly_tools(self):
        run = self.start_runs().filtered(lambda row: row.company_id == self.company)
        run.sudo().status = 'working'
        result = self.env['jakh.assistant.gateway'].with_user(self.manager).with_company(self.company)._run(
            'watch', 'post_brief_item', {'event_key': 'E1', 'clause_id': self.clause.id, 'why': 'x'}, 'toolu_n',
            nightly_run=run.sudo())
        self.assertTrue(result['is_error'])
        self.assertFalse(run.finding_ids)
        with self.assertRaises(AccessError):
            run.with_user(self.manager)._work()
