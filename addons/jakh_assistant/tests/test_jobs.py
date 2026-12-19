"""Jobs inside JAKH (JA-37, JA-59, JA-60, JA-61, JA-62, JA-63, JA-64, JA-65), with a fake Claude
client, on a fresh synthetic database. The loop itself is covered by tests/test_assistant_jobs.py."""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from ..models import ask as ask_module
from .common import CommercialFixtures, FakeClient, make_ready, message, tool_use

PASSED = message([tool_use('record_check', {'passed': True, 'issues': []}, 'c1')], 'tool_use')


def failed(issue, tool_id='c2'):
    return message([tool_use('record_check', {'passed': False, 'issues': [issue]}, tool_id)], 'tool_use')


@tagged('post_install', '-at_install')
class JobCase(CommercialFixtures):
    def setUp(self):
        super().setUp()
        make_ready(self, (self.manager, self.plain, self.admin))
        # The job types of this release may take jobs (JA-19 is tested in test_platform.py).
        Version = self.env['jakh.assistant.job.version']
        for job_type in ('payment_application', 'notice_of_claim'):
            Version._current(job_type).sudo().write({'state': 'allowed'})

    def jobs(self, user):
        return self.env['jakh.assistant.job'].with_user(user).with_company(self.company).with_context(
            jakh_assistant_sync=True)

    def start(self, user=None, job_type='payment_application', **inputs):
        values = {'project_id': self.project.id, 'period_end': fields.Date.to_string(fields.Date.today())}
        if job_type == 'notice_of_claim':
            values = {'project_id': self.project.id, 'event': 'QA late drawings', 'notice_kind': 'delay',
                      'event_date': fields.Date.to_string(fields.Date.today() - timedelta(days=3))}
        values.update(inputs)
        job_id = self.jobs(user or self.manager).start(job_type, values)
        return self.env['jakh.assistant.job'].browse(job_id)

    def run_jobs(self, replies):
        client = FakeClient(replies)
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            self.env['jakh.assistant.job'].with_context(jakh_assistant_sync=True)._cron_run_jobs()
        return client

    def letter(self, tool_id='t1'):
        return tool_use('draft_record', {'draft_type': 'letter', 'project_id': self.project.id,
                                         'title': 'QA cover letter', 'body': 'Please find our application.',
                                         'lines': []}, tool_id)

    def test_job_runs_from_requested_to_ready_with_every_step_saved(self):
        job = self.start()
        self.assertEqual((job.status, job.owner_id, job.budget_usd), ('requested', self.manager, 10.0))
        self.assertIn('claude-opus-5-5', job.job_version)
        client = self.run_jobs([
            message([self.letter()], 'tool_use'),
            message([tool_use('report_step', {'text': 'Drafted the cover letter.', 'records': []}, 't2')], 'tool_use'),
            message([{'type': 'text', 'text': 'Drafted the cover letter. Check the period before sending.'}]),
            PASSED,
        ])
        self.assertEqual(job.status, 'ready')
        self.assertTrue(job.check_passed)
        steps = job.step_ids.sorted('seq').mapped('text')
        self.assertEqual(steps[0], 'Drafted the cover letter.')
        self.assertIn('Had it checked a second time', steps[-1])
        self.assertGreater(job.cost_usd, 0)
        letter = self.env['jakh.project.correspondence'].search([('subject', '=', 'QA cover letter')])
        self.assertEqual(letter.drafted_by_assistant, job)
        # The work ran as the owner, on the job surface, with the job playbook and the type's playbook.
        audit = self.env['jakh.assistant.audit'].sudo().search([('job_id', '=', job.id), ('tool', '=', 'draft_record')])
        self.assertEqual((audit.user_id, audit.surface), (self.manager, 'job'))
        system = ' '.join(block['text'] for block in client.requests[0]['system'])
        self.assertIn('Job playbook', system)
        self.assertIn('Payment application', system)
        # The second check had no JAKH tools and saw the drafted letter.
        check = client.requests[-1]
        self.assertEqual([tool['name'] for tool in check['tools']], ['record_check'])
        self.assertIn('QA cover letter', check['messages'][0]['content'][0]['text'])
        screen = self.jobs(self.manager).browse(job.id).screen()
        self.assertEqual(screen['drafts'][0]['name'], letter.display_name)
        with self.assertRaises(AccessError):
            self.jobs(self.plain).browse(job.id).screen()

    def test_a_decision_stops_the_job_and_the_owners_choice_resumes_it(self):
        job = self.start()
        self.run_jobs([message([tool_use('request_decision', {
            'question': 'Two active contracts? Which one?', 'options': ['Main contract', 'Fit-out']}, 'd1')], 'tool_use')])
        self.assertEqual(job.status, 'waiting')
        decision = job.decision_ids
        self.assertEqual(decision.options_json, ['Main contract', 'Fit-out'])
        self.assertTrue(self.env['mail.message'].sudo().search([('partner_ids', 'in', self.manager.partner_id.id),
                                                                 ('body', 'like', 'needs your decision')]))
        # Waiting uses no model calls: the runner leaves it alone.
        self.run_jobs([])
        with self.assertRaises(AccessError):
            self.jobs(self.plain).browse(job.id).decide(decision.id, 'Main contract')
        with self.assertRaises(UserError):
            self.jobs(self.manager).browse(job.id).decide(decision.id, 'Something else')
        self.jobs(self.manager).browse(job.id).decide(decision.id, 'Main contract')
        self.assertEqual(job.status, 'requested')
        client = self.run_jobs([message([{'type': 'text', 'text': 'Done with the main contract.'}]), PASSED])
        answer = client.requests[0]['messages'][-2]['content'][0]
        self.assertEqual((answer['type'], answer['tool_use_id']), ('tool_result', 'd1'))
        self.assertIn('Main contract', answer['content'][0]['text'])
        self.assertEqual(job.status, 'ready')
        # The user context is in the first turn once, however often the job resumes.
        first = client.requests[0]['messages'][0]['content']
        self.assertEqual(sum('<user_context>' in block.get('text', '') for block in first), 1)

    def test_the_second_check_sends_gaps_back_for_up_to_three_rounds(self):
        job = self.start()
        summary = message([{'type': 'text', 'text': 'Done.'}])
        self.run_jobs([summary, failed('The letter does not cite the payment clause.')])
        self.assertEqual((job.status, job.check_rounds), ('requested', 1))
        self.run_jobs([summary, failed('Still no clause.', 'c3')])
        self.run_jobs([summary, failed('Still no clause.', 'c4')])
        self.assertEqual((job.status, job.check_rounds, job.check_passed), ('ready', 3, False))
        self.assertEqual(job.check_issues_json, ['Still no clause.'])
        self.run_jobs([])
        self.assertEqual(job.check_rounds, 3)

    def test_a_job_at_its_budget_stops_and_keeps_its_work(self):
        job = self.start()
        job.sudo().budget_usd = 0.001
        self.run_jobs([message([self.letter()], 'tool_use')])
        self.assertEqual((job.status, job.error_code), ('failed', 'budget'))
        self.assertIn('budget', job.step_ids.sorted('seq')[-1].text)
        self.assertTrue(self.env['jakh.project.correspondence'].search([('subject', '=', 'QA cover letter')]))

    def test_cancel_offers_to_delete_drafts_and_clean_up_after_30_days(self):
        job = self.start()
        self.run_jobs([message([self.letter()], 'tool_use'), message([{'type': 'text', 'text': 'Done.'}]), PASSED])
        with self.assertRaises(AccessError):
            self.jobs(self.plain).browse(job.id).action_cancel()
        self.jobs(self.manager).browse(job.id).action_cancel_delete()
        self.assertEqual(job.status, 'cancelled')
        self.assertFalse(self.env['jakh.project.correspondence'].search([('subject', '=', 'QA cover letter')]))
        self.assertTrue(job.sudo().messages_json)
        job.sudo().closed_at = fields.Datetime.now() - timedelta(days=31)
        self.env['jakh.assistant.job']._cron_clean_up()
        self.assertFalse(job.sudo().messages_json)
        self.assertTrue(job.step_ids)

    def test_send_for_approval_uses_the_normal_flow(self):
        job = self.start()
        variation = tool_use('draft_record', {
            'draft_type': 'variation', 'project_id': self.project.id, 'title': 'QA extra wall', 'body': 'Extra wall.',
            'lines': [{'description': 'Wall', 'source': self.rec('boq_item', self.item), 'quantity': 5}]}, 't1')
        self.run_jobs([message([variation], 'tool_use'), message([{'type': 'text', 'text': 'Drafted.'}]), PASSED])
        record = self.env['jakh.project.variation'].search([('name', '=', 'QA extra wall')])
        self.assertTrue(record)
        self.jobs(self.manager).browse(job.id).send_draft(record._name, record.id)
        self.assertEqual(record.state, 'submitted')
        with self.assertRaises(UserError):
            self.jobs(self.manager).browse(job.id).send_draft('jakh.project.variation', 0)

    def test_starting_needs_the_inputs_rights_and_the_owners_consent(self):
        with self.assertRaises(UserError):
            self.jobs(self.manager).start('payment_application', {'project_id': self.project.id})
        with self.assertRaises(UserError):
            self.jobs(self.manager).start('payment_application', {'project_id': self.other_project.id,
                                                                  'period_end': '2026-12-31'})
        self.manager.sudo().jakh_assistant_consent_version = False
        with self.assertRaises(UserError):
            self.start()

    def test_notice_job_has_its_own_budget_and_playbook(self):
        job = self.start(job_type='notice_of_claim')
        self.assertEqual(job.budget_usd, 3.0)
        client = self.run_jobs([message([{'type': 'text', 'text': 'No confirmed clause; nothing drafted.'}]), PASSED])
        system = ' '.join(block['text'] for block in client.requests[0]['system'])
        self.assertIn('FIDIC 1999', system)
        self.assertEqual(job.status, 'ready')

    def test_ask_offers_a_job_and_nothing_starts_until_confirmed(self):
        offer = tool_use('offer_job', {'job_type': 'payment_application', 'project_id': self.project.id,
                                       'contract_id': None, 'period_end': '2026-12-25', 'event': None,
                                       'event_date': None, 'notice_kind': None}, 'o1')
        client = FakeClient([message([offer], 'tool_use'),
                             message([{'type': 'text', 'text': 'I can prepare it as a job.'}])])
        Ask = self.env['jakh.assistant.ask'].with_user(self.manager).with_company(self.company).with_context(
            jakh_assistant_sync=True)
        before = self.env['jakh.assistant.job'].sudo().search_count([])
        with patch.object(ask_module, 'CLIENT_FACTORY', lambda: client):
            result = Ask.ask('Prepare this month\'s payment application for the villa')
        payload = Ask.poll(result['message_id'])
        self.assertEqual(payload['job_offer']['job_type'], 'payment_application')
        self.assertEqual(payload['job_offer']['inputs']['period_end'], '2026-12-25')
        self.assertEqual(self.env['jakh.assistant.job'].sudo().search_count([]), before)
