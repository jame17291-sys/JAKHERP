"""Jobs inside JAKH (spec: "Jobs"; tickets JA-36, JA-37, JA-38, JA-59, JA-60, JA-61, JA-62, JA-63,
JA-64, JA-65, JA-40, JA-41, and the platform tickets JA-19, JA-78, JA-79 and JA-80).

The owner decided on 19 December 2026 that jobs run inside JAKH on the Messages API, with JAKH
running the loop. A job keeps its own conversation (``messages_json``) and stays on the model and
playbook versions it started on (``version_id``, JA-19): a new job goes to the type's newest version
that passed the evaluation cases, and its requests are rebuilt from that version's copy.

Queue (JA-79): jobs run on the job runner cron, never in a web request. Each turn is saved before its
tools run and each tool result as soon as it exists, with a heartbeat. A job whose worker stopped (no
heartbeat for 30 minutes) goes back on the queue and carries on from its last saved turn; tool calls
that already ran are not run again. A job waiting for a decision is off the queue until the owner
chooses. Cost (JA-80) comes from the usage the API reports for every call, the second check's
included; the usage rows are kept on the job so the cost can be matched to Anthropic's billing.

Flow: ``start`` checks the inputs and the owner's rights and creates the job (requested); the job
runner cron picks it up and runs it as the owner (working). ``request_decision`` stops it (waiting for
decision) and tells the owner; ``decide`` resumes it. When the work is done, the second check runs
(checking) and sends gaps back, for up to 3 rounds; then the job is ready. The owner accepts it
(approved) and sends each draft for approval through JAKH's normal approval flow, or cancels it,
optionally deleting its drafts. A job that reaches its budget stops, keeps its work and says what is
missing. The saved conversation is deleted 30 days after the job closes.
"""
from datetime import timedelta
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import LazyTranslate

from odoo.addons.jakh_ai import access as ai_access
from odoo.addons.jakh_ai.models.review import estimate_cost

from ..lib import jobloop as jobloop_lib
from ..lib import jobtypes as jobtypes_lib
from ..lib import request as request_lib
from .drafted import DRAFTABLE
from .gateway import ToolRefused

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

CLOSED = ('approved', 'cancelled', 'failed')
KEEP_DAYS = 30
RUN_LIMIT = 3          # jobs per runner pass
STALE_MINUTES = 30     # longer than the loop's 20-minute deadline, so a live worker is never taken over
MAX_RESTARTS = 3
JOB_TYPES = [('payment_application', 'Payment application'), ('notice_of_claim', 'Notice of claim or delay')]
STOP_TEXTS = {
    'budget': _lt('The job reached its budget and stopped. Its work so far is kept; the summary says what is missing.'),
    'timeout': _lt('The job took too long and stopped. Its work so far is kept.'),
    'refusal': _lt('The job was declined by the model. Nothing more was done.'),
    'max_tokens': _lt('The job\'s reply was cut off. Its work so far is kept.'),
    'restarts': _lt('The job\'s worker stopped three times, so the job stopped. Its work so far is kept.'),
}


class AssistantJob(models.Model):
    _inherit = 'jakh.assistant.job'

    type = fields.Selection(JOB_TYPES, required=True, readonly=True)
    name = fields.Char(string='Job', readonly=True)
    project_id = fields.Many2one('project.project', readonly=True, index=True)
    inputs_json = fields.Json(string='Inputs', readonly=True)
    messages_json = fields.Json(string='Saved conversation', readonly=True, groups='base.group_system')
    language = fields.Char(readonly=True, default='en')
    summary = fields.Text(readonly=True)
    error_code = fields.Char(string='Error', readonly=True)
    tool_calls = fields.Integer(string='Tool calls', readonly=True)
    check_rounds = fields.Integer(string='Second check rounds', readonly=True)
    check_passed = fields.Boolean(string='Second check passed', readonly=True)
    check_issues_json = fields.Json(string='Second check findings', readonly=True)
    started_at = fields.Datetime(string='Started on', readonly=True)
    finished_at = fields.Datetime(string='Finished on', readonly=True)
    closed_at = fields.Datetime(string='Closed on', readonly=True)
    conversation_id = fields.Many2one('jakh.assistant.conversation', readonly=True, ondelete='set null')
    resume_with = fields.Char(string='Choice to resume with', readonly=True, help='The owner\'s choice, waiting to be given to the job.')
    latest_step = fields.Char(string='Latest step', compute='_compute_latest_step')
    open_decision_id = fields.Many2one('jakh.assistant.decision', string='Open decision', compute='_compute_latest_step')
    drafts_json = fields.Json(string='Drafts', compute='_compute_drafts')
    is_owner = fields.Boolean(string='I own it', compute='_compute_latest_step')
    version_id = fields.Many2one('jakh.assistant.job.version', string='Version', readonly=True, index=True,
                                 ondelete='restrict')
    heartbeat_at = fields.Datetime(string='Last saved', readonly=True)
    restarts = fields.Integer(string='Worker restarts', readonly=True)
    done_json = fields.Json(string='Tool results of the turn in progress', readonly=True, groups='base.group_system')
    usage_json = fields.Json(string='API usage', readonly=True, groups='base.group_system',
                             help='One row per API call (the second check included): model, tokens and cost.')

    @api.depends('step_ids', 'decision_ids.chosen')
    @api.depends_context('uid')
    def _compute_latest_step(self):
        for job in self:
            job.latest_step = job.step_ids.sorted('seq')[-1:].text or ''
            job.open_decision_id = job.decision_ids.filtered(lambda row: not row.chosen)[:1]
            job.is_owner = job.owner_id == self.env.user

    def _drafts(self):
        """The records the job drafted, read as the current user."""
        self.ensure_one()
        found = []
        for model in sorted(set(DRAFTABLE.values())):
            if model in self.env:
                found += list(self.env[model].search([('drafted_by_assistant', '=', 'jakh.assistant.job,%d' % self.id)]))
        return found

    def _compute_drafts(self):
        for job in self:
            job.drafts_json = [{'model': record._name, 'id': record.id, 'name': record.display_name,
                                'state': record.state if 'state' in record._fields else '',
                                'can_send': hasattr(record, 'action_submit') and record.state == 'draft'
                                if 'state' in record._fields else False}
                               for record in job._drafts()]

    # ------------------------------------------------------------ starting (JA-37, JA-38, JA-62)

    @api.model
    def job_types(self):
        """The types and inputs for the "New job" form, in the user's language."""
        labels = dict(self._fields['type']._description_selection(self.env))
        return [{'type': key, 'label': labels[key], 'budget_usd': spec['budget_usd'],
                 'inputs': [{'name': name, 'kind': kind, 'required': required} for name, kind, required in spec['inputs']],
                 'choices': spec.get('choices', {})} for key, spec in jobtypes_lib.TYPES.items()]

    @api.model
    def start(self, job_type, inputs, conversation_id=False):
        """Start a job for the current user after they confirmed it and its inputs. Returns the job id."""
        mode, _reason = self.env['jakh.assistant.ask']._state()
        if mode != 'ready':
            raise UserError(self.env['jakh.assistant.ask'].ui_state().get('notice')
                            or self.env._('The assistant is not available.'))
        try:
            inputs = jobtypes_lib.clean_inputs(job_type, inputs)
        except jobtypes_lib.JobInputError as error:
            raise UserError(self.env._('The job\'s inputs are not complete: %s.', str(error))) from error
        project = self.env['project.project'].browse(inputs['project_id']).exists()
        if not project:
            raise UserError(self.env._('That project does not exist or you can\'t open it.'))
        project.check_access('read')
        if inputs.get('contract_id'):
            contract = self.env['jakh.project.contract'].browse(inputs['contract_id']).exists()
            if not contract or contract.project_id != project:
                raise UserError(self.env._('That contract is not on this project.'))
            contract.check_access('read')
        conversation = self.env['jakh.assistant.conversation'].sudo().browse(conversation_id or 0).exists()
        if conversation and conversation.user_id != self.env.user:
            conversation = conversation.browse()
        version = self.env['jakh.assistant.job.version']._for_new_job(job_type)
        if not version:
            raise UserError(self.env._('This kind of job has not passed its evaluation cases yet, so it can\'t start. '
                                       'An administrator can record an evaluation run under Assistant trust '
                                       'settings, Job versions.'))
        labels = dict(self._fields['type']._description_selection(self.env))
        job = self.sudo().create({
            'company_id': self.env.company.id, 'type': job_type, 'owner_id': self.env.uid, 'status': 'requested',
            'name': '%s: %s' % (labels[job_type], project.display_name), 'project_id': project.id,
            'inputs_json': inputs, 'budget_usd': version.budget_usd,
            'language': 'ar' if (self.env.lang or '').startswith('ar') else 'en',
            'conversation_id': conversation.id or False, 'version_id': version.id,
            'job_version': '%s / %s / %s' % (version.model, self._playbook_version(job_type), version.digest[:8]),
        })
        self._wake()
        return job.id

    @api.model
    def _playbook_version(self, job_type):
        first = jobtypes_lib.playbook(job_type).splitlines()[0]
        return first.strip('<!-> ').split('(')[0].strip()

    def _wake(self):
        if self.env.context.get('jakh_assistant_sync'):
            return
        cron = self.env.ref('jakh_assistant.cron_job_runner', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()

    # ------------------------------------------------------------ running

    @api.model
    def _cron_run_jobs(self):
        """Run waiting work, one job at a time, each as its owner and in its company."""
        self._requeue_stopped()
        jobs = self.sudo().search([('status', '=', 'requested')], order='id', limit=RUN_LIMIT)
        for job in jobs:
            self.env.cr.execute('SELECT id FROM jakh_assistant_job WHERE id = %s AND status = %s FOR UPDATE SKIP LOCKED',
                                (job.id, 'requested'))
            if not self.env.cr.fetchone():
                continue
            owner = job.owner_id
            if not owner.active or job.company_id not in owner.company_ids:
                job.write({'status': 'failed', 'error_code': 'owner', 'closed_at': fields.Datetime.now()})
                continue
            job.with_user(owner).with_company(job.company_id)._work()
            if not self.env.context.get('jakh_assistant_sync'):
                self.env.cr.commit()
        # The nightly runs share the queue (JA-79).
        nightly = self.env['jakh.assistant.nightly.run']._run_queue()
        if len(jobs) == RUN_LIMIT or nightly:
            self._wake()

    @api.model
    def _requeue_stopped(self):
        """Jobs whose worker stopped part way go back on the queue (or stop after three restarts)."""
        limit = fields.Datetime.now() - timedelta(minutes=STALE_MINUTES)
        stale = self.sudo().search([('status', 'in', ('working', 'checking')), '|', ('heartbeat_at', '<', limit),
                                    '&', ('heartbeat_at', '=', False), ('write_date', '<', limit)])
        for job in stale:
            if job.restarts >= MAX_RESTARTS:
                job.with_user(job.owner_id).with_company(job.company_id)._stopped(
                    jobloop_lib.JobOutcome(status='failed', error_code='restarts'))
                continue
            job.write({'status': 'requested', 'restarts': job.restarts + 1})
            job._step(job.with_context(lang=job.owner_id.lang).env._(
                'The worker running this job stopped. The job carried on from its last saved step.'))
        return len(stale)

    @api.model
    def _client(self):
        return self.env['jakh.assistant.ask']._client()

    def _cost(self, rows):
        return estimate_cost(rows, request_lib.MODEL, ai_access.params(self.env)['geo'])

    def _priced(self, rows):
        """Usage rows as kept on the job: each API call's model, tokens and cost (JA-80)."""
        return [dict(row, cost_usd=round(self._cost([row]), 6)) for row in rows]

    def _step(self, text, records=()):
        job = self.sudo()
        seq = (max(job.step_ids.mapped('seq')) if job.step_ids else 0) + 1
        self.env['jakh.assistant.job.step'].sudo().create({'job_id': job.id, 'seq': seq, 'text': text[:2000],
                                                           'record_ids': list(records)[:50]})

    def _request(self, messages, stored=False):
        """The request; a saved conversation already carries the user context in its first turn."""
        job = self.sudo()
        company, user = self.env.company, self.env.user
        facts = [{'id': fact.id, 'scope': fact.scope, 'text': fact.text}
                 for fact in self.env['jakh.assistant.fact'].sudo().search(
                     [('company_id', '=', company.id), ('status', '=', 'active')])]
        user_ctx = {'name': user.name, 'language': job.language, 'today': fields.Date.context_today(self).isoformat()}
        disabled = self.env['jakh.assistant.gateway']._disabled_tools()
        version = job.version_id._request_version() if job.version_id else None
        request = request_lib.build('job', {'currency': company.currency_id.name or 'AED'}, facts, user_ctx,
                                    messages, ai_access.params(self.env)['geo'], disabled, '',
                                    job_playbook=jobtypes_lib.playbook(job.type), version=version)
        if stored:
            request['messages'] = [dict(message) for message in messages]
        return request

    def _first_messages(self):
        job = self.sudo()
        inputs = job.inputs_json or {}
        names = {'project_id': job.project_id.display_name}
        if inputs.get('contract_id'):
            names['contract_id'] = self.env['jakh.project.contract'].browse(inputs['contract_id']).display_name
        return [{'role': 'user', 'content': [{'type': 'text', 'text': jobtypes_lib.brief(job.type, inputs, names)}]}]

    def _work(self):
        """One run of the job as its owner: from the start, after a decision, or after a check round."""
        self.ensure_one()
        job = self.sudo()
        if job.owner_id != self.env.user:
            raise AccessError(self.env._('A job runs only as its owner.'))
        sync = bool(self.env.context.get('jakh_assistant_sync'))
        job.write({'status': 'working', 'started_at': job.started_at or fields.Datetime.now()})
        if not sync:
            self.env.cr.commit()
        gateway = self.env['jakh.assistant.gateway']

        def execute(block):
            meta = {}
            result = gateway._run('job', block.get('name', ''), block.get('input') or {}, block['id'], job=job, meta=meta)
            if not sync:
                self.env.cr.commit()
            return result, meta

        resume, stored = job.resume_with, job.messages_json
        messages = stored or self._first_messages()
        saved_rows = {'count': 0}

        def save(outcome):
            """Each turn before its tools run, and each tool result as soon as it exists (JA-79)."""
            rows = outcome.usage_rows[saved_rows['count']:]
            saved_rows['count'] = len(outcome.usage_rows)
            job.write({'messages_json': outcome.messages, 'done_json': outcome.done, 'cost_usd': outcome.cost_usd,
                       'tool_calls': outcome.tool_calls, 'heartbeat_at': fields.Datetime.now(),
                       'usage_json': (job.usage_json or []) + self._priced(rows)})
            if not sync:
                self.env.cr.commit()

        try:
            request = self._request(messages, stored=bool(stored))
            loop = jobloop_lib.JobLoop(self._client(), request, execute, self._cost, job.budget_usd,
                                       language=job.language, spent_usd=job.cost_usd, tool_calls=job.tool_calls,
                                       save=save, done=job.done_json)
            if resume:
                outcome = loop.resume(resume)
            elif stored and loop.pending():
                outcome = loop.continue_pending()       # the worker stopped part way through a turn
            elif stored and job.summary and stored[-1].get('role') == 'assistant':
                job.write({'heartbeat_at': fields.Datetime.now()})
                outcome = jobloop_lib.JobOutcome(status='done', text=job.summary, messages=stored,
                                                 cost_usd=job.cost_usd, tool_calls=job.tool_calls)
            else:
                outcome = loop.run()
        except Exception as error:      # noqa: BLE001 - a setup problem is shown plainly on the job
            code = jobloop_lib.ask_loop.error_code(error)
            if code == 'unknown':
                _logger.exception('Job %s could not run', job.id)
            outcome = jobloop_lib.JobOutcome(status='failed', error_code=code, messages=messages, cost_usd=job.cost_usd)
            request = None
        rows = outcome.usage_rows[saved_rows['count']:]
        job.write({'messages_json': outcome.messages, 'cost_usd': outcome.cost_usd, 'tool_calls': outcome.tool_calls,
                   'resume_with': False, 'done_json': False, 'heartbeat_at': fields.Datetime.now(),
                   'usage_json': (job.usage_json or []) + self._priced(rows)})
        if outcome.status == 'waiting':
            self._ask_owner(outcome.decision)
        elif outcome.status == 'done':
            job.summary = outcome.text
            self._second_check(request, outcome)
        else:
            self._stopped(outcome)

    def _ask_owner(self, decision):
        job = self.sudo()
        options = [option for option in decision.get('options') or [] if option][:4]
        if len(options) < 2:
            options = [self.env._('Yes'), self.env._('No')]
        row = self.env['jakh.assistant.decision'].sudo().create({
            'job_id': job.id, 'question': decision.get('question') or '-', 'options_json': options})
        job.status = 'waiting'
        self.env['jakh.assistant.gateway']._audit('job', 'request_decision', {'question': row.question,
                                                  'options': options}, 0, [], '', None, job, None)
        self._step(self.env._('Asked you: %s', row.question))
        self._tell_owner(self.env._('%(job)s needs your decision: %(question)s', job=job.name, question=row.question))

    def _second_check(self, request, outcome):
        """The grader reads the steps and drafts against the checklist; gaps go back for up to 3 rounds."""
        job = self.sudo()
        job.status = 'checking'
        steps = [step.text for step in job.step_ids.sorted('seq')]
        records = [{'type': record._name, 'id': record.id, 'name': record.display_name,
                    'fields': self._record_snapshot(record)} for record in self._drafts()]
        job.heartbeat_at = fields.Datetime.now()
        if not request:
            request = self._request(list(job.messages_json or self._first_messages()), stored=bool(job.messages_json))
        passed, issues, rows, cost = jobloop_lib.run_check(
            self._client(), jobloop_lib.check_request(request or {}, jobtypes_lib.checklist(job.type), steps, records,
                                                      outcome.text), self._cost)
        job.write({'check_rounds': job.check_rounds + 1, 'check_passed': passed, 'check_issues_json': issues,
                   'cost_usd': job.cost_usd + cost, 'usage_json': (job.usage_json or []) + self._priced(rows)})
        if passed:
            self._step(self.env._('Had it checked a second time: no problems found.'))
        else:
            self._step(self.env._('Had it checked a second time. Found: %s', '; '.join(issues)))
        retry = (not passed and job.check_rounds < jobtypes_lib.MAX_CHECK_ROUNDS and job.cost_usd < job.budget_usd
                 and not any(issue.startswith('The second check') for issue in issues))
        if retry:
            messages = list(job.messages_json or [])
            messages.append({'role': 'user', 'content': [{'type': 'text', 'text': (
                'A second check of your work found these problems. Fix them with the tools, report each fix with '
                'report_step, then give the summary again:\n- ' + '\n- '.join(issues))}]})
            job.write({'messages_json': messages, 'status': 'requested'})
            self._wake()
            return
        job.write({'status': 'ready', 'finished_at': fields.Datetime.now()})
        self._tell_owner(self.env._('%s is ready for you to review.', job.name))

    def _record_snapshot(self, record):
        """The drafted record as the owner can read it, for the second check."""
        wanted = [name for name in ('name', 'subject', 'body', 'work_done', 'description', 'quantity', 'date',
                                    'contract_id', 'project_id', 'state') if name in record._fields]
        values = record.read(wanted)[0] if wanted else {}
        if 'line_ids' in record._fields and record._name == 'jakh.payment.certificate':
            values['lines'] = [{'item': line.contract_line_id.display_name, 'cumulative_quantity': line.cumulative_quantity}
                               for line in record.line_ids]
        return json.loads(json.dumps(values, default=str))

    def _stopped(self, outcome):
        job = self.sudo()
        if outcome.error_code in STOP_TEXTS:
            text = self.env._(STOP_TEXTS[outcome.error_code])
        else:
            text = self.env._('The job stopped because of an error: %s.', outcome.error_code)
        self._step(text)
        job.write({'status': 'failed', 'error_code': outcome.error_code, 'summary': job.summary or text,
                   'finished_at': fields.Datetime.now(), 'closed_at': fields.Datetime.now()})
        self._tell_owner(self.env._('%(job)s stopped: %(text)s', job=job.name, text=text))

    def _tell_owner(self, text):
        job = self.sudo()
        self.env['mail.thread'].sudo().message_notify(
            partner_ids=job.owner_id.partner_id.ids, subject=job.name, body=text)

    # ------------------------------------------------------------ the owner's actions (JA-59, JA-61, JA-64, JA-65)

    def _check_owner(self):
        self.ensure_one()
        if self.owner_id != self.env.user:
            raise AccessError(self.env._('Only the job\'s owner can do this.'))

    def decide(self, decision_id, option):
        """The owner's choice for an open decision; the job resumes with it."""
        self._check_owner()
        job = self.sudo()
        decision = job.decision_ids.filtered(lambda row: row.id == decision_id and not row.chosen)
        if not decision or job.status != 'waiting':
            raise UserError(self.env._('This decision is no longer open.'))
        if option not in (decision.options_json or []):
            raise UserError(self.env._('Choose one of the options.'))
        decision.write({'chosen': option, 'decided_by': self.env.uid, 'decided_at': fields.Datetime.now()})
        self._step(self.env._('You chose: %s', option))
        job.write({'status': 'requested', 'resume_with': option})
        self._wake()
        return True

    def action_cancel(self, delete_drafts=False):
        """Cancel: the job stops; its drafts are deleted only if the owner asks."""
        self._check_owner()
        job = self.sudo()
        if job.status in CLOSED:
            raise UserError(self.env._('This job is already closed.'))
        deleted = 0
        if delete_drafts:
            for record in self._drafts():
                if 'state' not in record._fields or record.state == 'draft':
                    record.unlink()
                    deleted += 1
        job.write({'status': 'cancelled', 'closed_at': fields.Datetime.now(), 'resume_with': False})
        self._step(self.env._('Cancelled by you; %s drafts deleted.', deleted) if deleted else self.env._('Cancelled by you.'))
        return True

    def action_cancel_delete(self):
        return self.action_cancel(delete_drafts=True)

    def action_accept(self):
        """The owner accepts the job's work. Each draft still goes through JAKH's own approval flow."""
        self._check_owner()
        job = self.sudo()
        if job.status != 'ready':
            raise UserError(self.env._('Only a ready job can be accepted.'))
        job.write({'status': 'approved', 'closed_at': fields.Datetime.now()})
        self._step(self.env._('Accepted by you.'))
        return True

    def send_draft(self, model, record_id):
        """Send one of the job's drafts for approval, through JAKH's normal approval flow, as the owner."""
        self._check_owner()
        record = next((item for item in self._drafts() if item._name == model and item.id == record_id), None)
        if record is None:
            raise UserError(self.env._('That draft is not part of this job.'))
        if not hasattr(record, 'action_submit'):
            raise UserError(self.env._('Open the draft to register or send it from its own screen.'))
        result = record.action_submit()
        self._step(self.env._('You sent %s for approval.', record.display_name), [{'model': model, 'id': record_id}])
        return result if isinstance(result, dict) else True

    def screen(self):
        """Everything the job screen shows, read as the current user."""
        self.ensure_one()
        self.check_access('read')
        job = self.sudo()
        labels = dict(self._fields['status']._description_selection(self.env))
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url') or ''
        return {
            'id': job.id, 'name': job.name, 'status': job.status, 'status_label': labels.get(job.status),
            'owner': job.owner_id.name, 'is_owner': job.owner_id == self.env.user, 'cost_usd': round(job.cost_usd, 2),
            'budget_usd': job.budget_usd, 'summary': job.summary or '',
            'check': {'rounds': job.check_rounds, 'passed': job.check_passed, 'issues': job.check_issues_json or []},
            'steps': [{'seq': step.seq, 'text': step.text, 'links': [
                {'url': '%s/odoo/%s/%d' % (base.rstrip('/'), ref.get('model'), ref.get('id')), 'model': ref.get('model')}
                for ref in step.record_ids or [] if ref.get('model') and ref.get('id')]}
                for step in job.step_ids.sorted('seq')],
            'decisions': [{'id': row.id, 'question': row.question, 'options': row.options_json or [],
                           'chosen': row.chosen or ''} for row in job.decision_ids],
            'drafts': self.drafts_json or [],
        }

    @api.model
    def _cron_clean_up(self):
        """Delete saved conversations 30 days after a job closes; the steps and audit rows stay."""
        limit = fields.Datetime.now() - timedelta(days=KEEP_DAYS)
        old = self.sudo().search([('closed_at', '<=', limit), ('messages_json', '!=', False)])
        old.write({'messages_json': False})
        return len(old)


class AssistantJobTools(models.AbstractModel):
    _inherit = 'jakh.assistant.tools'

    def _job(self):
        job = self.env['jakh.assistant.job'].sudo().browse(self.env.context.get('jakh_assistant_job') or 0).exists()
        if not job or job.owner_id != self.env.user:
            raise ToolRefused(self.env._('This tool works only inside a job.'))
        return job

    def _tool_report_step(self, tool_input, tool_use_id, sources):
        job = self._job()
        refs = []
        for ref in tool_input.get('records') or []:
            try:
                record = self._record(ref)
            except (ToolRefused, AccessError):
                continue
            refs.append({'model': record._name, 'id': record.id})
        job.with_user(self.env.user)._step(tool_input['text'], refs)
        return ({'type': 'tool_result', 'tool_use_id': tool_use_id, 'content': [{'type': 'text', 'text': 'Recorded.'}]},
                refs)

    def _tool_request_decision(self, tool_input, tool_use_id, sources):
        # The job loop pauses on this call before it reaches the gateway; reaching here means it was used
        # outside a job's loop.
        self._job()
        raise ToolRefused(self.env._('A decision can only be asked by a running job.'))

