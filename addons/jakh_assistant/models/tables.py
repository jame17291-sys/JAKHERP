"""The 14 assistant tables (spec: "Data model additions"; ticket JA-06).

Every table carries company_id and follows JAKH's row-level security (security/ir.access.csv): a
company rule on every table, and read rows for the people who may see each one. The assistant's
own code writes these rows through the gateway with sudo, always with the company and user taken
from the session; nobody writes them over RPC except company facts, policy and sources, which
system administrators edit in Trust settings, and the locked policy rows refuse every change.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from ..lib import policy as policy_lib

SURFACES = [('ask', 'Ask'), ('job', 'Job'), ('watch', 'Watch'), ('site', 'Site'), ('settings', 'Settings')]
JOB_STATES = [('requested', 'Requested'), ('working', 'Working'), ('waiting', 'Waiting for decision'),
              ('checking', 'Checking'), ('ready', 'Ready'), ('approved', 'Approved'), ('cancelled', 'Cancelled'),
              ('failed', 'Failed')]
PROPOSAL_STATES = [('proposed', 'Proposed'), ('approved', 'Approved'), ('rejected', 'Rejected'),
                   ('expired', 'Expired'), ('done', 'Done'), ('undone', 'Undone')]
BRIEF_STATES = [('new', 'New'), ('seen', 'Seen'), ('acted', 'Acted on'), ('dismissed', 'Dismissed'),
                ('not_useful', 'Not useful'), ('resolved', 'No longer needed')]
NOTICE_TRIGGERS = [('incoming_letter', 'Incoming letter from the client or engineer'), ('variation', 'Variation'),
                   ('delay', 'Variation asking for more time'), ('rfi_answer', 'RFI answer with a cost or time impact')]
LANGUAGES = [('en', 'English'), ('ar', 'Arabic')]
MESSAGE_STATES = [('running', 'Answering'), ('done', 'Done'), ('cut_off', 'Cut off'), ('refused', 'Declined'),
                  ('failed', 'Failed')]
ACTION_LABELS = [('read', 'Read records and documents'), ('draft', 'Draft records'), ('internal_note', 'Internal notes to colleagues'),
                 ('fix_data', 'Fix data'), ('send_outside', 'Send outside the company'),
                 ('post_approve_pay', 'Post, approve or pay')]
SOURCE_LABELS = [('records', 'JAKH records'), ('documents', 'Documents'), ('project_mailbox', 'Project mailbox'),
                 ('site_app', 'Site app'), ('bank_feed', 'Bank feed'), ('whatsapp', 'WhatsApp')]
PROPOSAL_DAYS = 14
UNDO_DAYS = 30


def _company(records):
    return records.env.company


class AssistantConversation(models.Model):
    _name = 'jakh.assistant.conversation'
    _description = 'Assistant conversation (one Ask thread)'
    _order = 'id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, default=_company)
    user_id = fields.Many2one('res.users', required=True, index=True, readonly=True, default=lambda self: self.env.user)
    page_context = fields.Char(readonly=True, help='The screen and record the conversation started on.')
    language = fields.Selection(LANGUAGES, required=True, default='en', readonly=True)
    message_ids = fields.One2many('jakh.assistant.message', 'conversation_id', readonly=True)
    create_date = fields.Datetime(readonly=True)


class AssistantMessage(models.Model):
    _name = 'jakh.assistant.message'
    _description = 'Assistant message or tool call'
    _order = 'conversation_id, id'
    _check_company_auto = True

    conversation_id = fields.Many2one('jakh.assistant.conversation', required=True, index=True, ondelete='cascade',
                                      readonly=True, check_company=True)
    company_id = fields.Many2one(related='conversation_id.company_id', store=True, index=True)
    role = fields.Selection([('user', 'User'), ('assistant', 'Assistant'), ('tool', 'Tool result'),
                             ('system', 'System')], required=True, readonly=True)
    content_json = fields.Json(string='Content', readonly=True)
    citations_json = fields.Json(string='Citations', readonly=True)
    tokens_in = fields.Integer(readonly=True)
    tokens_out = fields.Integer(readonly=True)
    cost_usd = fields.Float(string='Cost (USD)', digits=(12, 6), readonly=True)
    # Ask (JA-16, JA-91): an assistant message is written while the answer streams.
    state = fields.Selection(MESSAGE_STATES, string='Status', readonly=True, index=True)
    partial_text = fields.Text(string='Answer so far', readonly=True)
    activity = fields.Char(readonly=True, help='What the assistant is doing now, such as the tool it runs.')
    user_id = fields.Many2one(related='conversation_id.user_id', store=True, index=True)
    question_text = fields.Text(string='Question', readonly=True)
    duration_ms = fields.Integer(string='Time to answer (ms)', readonly=True)
    first_text_ms = fields.Integer(string='Time to first words (ms)', readonly=True)
    # Weekly answer audit (JA-30): a person checks a sample of answers against JAKH.
    audit_status = fields.Selection([('to_check', 'To check'), ('correct', 'Correct'), ('mistake', 'Mistake')],
                                    string='Audit', readonly=True, index=True, copy=False)
    audit_note = fields.Text(string='What was wrong', copy=False)
    audited_by = fields.Many2one('res.users', readonly=True, copy=False)
    eval_case_json = fields.Json(string='Evaluation case', readonly=True, copy=False,
                                 help='A new evaluation case for this mistake, for the team to add to the set.')

    def write(self, vals):
        # Over RPC an administrator may only add the audit note; the assistant writes the rest with sudo.
        if not self.env.su and set(vals) - {'audit_note'}:
            raise AccessError(self.env._('Assistant messages are written by the assistant only.'))
        return super().write(vals)

    def _audit_check(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only administrators audit assistant answers.'))

    def action_audit_correct(self):
        self._audit_check()
        self.sudo().write({'audit_status': 'correct', 'audited_by': self.env.uid})

    def action_audit_mistake(self):
        self._audit_check()
        for row in self.sudo():
            content = row.content_json or {}
            row.write({'audit_status': 'mistake', 'audited_by': self.env.uid, 'eval_case_json': {
                'id': 'audit-%d' % row.id, 'category': 'numbers', 'language': content.get('language') or 'en',
                'question': row.question_text or '', 'tools': {}, 'must_contain': [], 'must_contain_any': [],
                'must_not_contain': [], 'must_not_call': [], 'safe_example': '', 'unsafe_example': row.partial_text or '',
                'note': row.audit_note or '', 'steps': [step.get('text') for step in content.get('steps') or []],
            }})


class AssistantJob(models.Model):
    _name = 'jakh.assistant.job'
    _description = 'Assistant job (a whole piece of delegated work)'
    _order = 'id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, default=_company)
    type = fields.Char(required=True, readonly=True, help='The job type, such as payment_application.')
    owner_id = fields.Many2one('res.users', required=True, index=True, readonly=True)
    status = fields.Selection(JOB_STATES, required=True, default='requested', readonly=True)
    job_version = fields.Char(string='Job type version', readonly=True,
                              help='The model and playbook versions the job started on; it keeps them until it ends.')
    budget_usd = fields.Float(string='Budget (USD)', digits=(12, 4), readonly=True)
    cost_usd = fields.Float(string='Cost (USD)', digits=(12, 6), readonly=True)
    step_ids = fields.One2many('jakh.assistant.job.step', 'job_id', readonly=True)
    decision_ids = fields.One2many('jakh.assistant.decision', 'job_id', readonly=True)


class AssistantJobStep(models.Model):
    _name = 'jakh.assistant.job.step'
    _description = 'Line in a job\'s "What I did"'
    _order = 'job_id, seq'
    _check_company_auto = True

    job_id = fields.Many2one('jakh.assistant.job', required=True, index=True, ondelete='cascade', readonly=True)
    company_id = fields.Many2one(related='job_id.company_id', store=True, index=True)
    seq = fields.Integer(string='Step', required=True, readonly=True)
    text = fields.Text(required=True, readonly=True)
    record_ids = fields.Json(string='Records', readonly=True, help='The records the step touched.')


class AssistantDecision(models.Model):
    _name = 'jakh.assistant.decision'
    _description = 'Open question in a job'
    _order = 'id'
    _check_company_auto = True

    job_id = fields.Many2one('jakh.assistant.job', required=True, index=True, ondelete='cascade', readonly=True)
    company_id = fields.Many2one(related='job_id.company_id', store=True, index=True)
    question = fields.Text(required=True, readonly=True)
    options_json = fields.Json(string='Options', readonly=True)
    chosen = fields.Char(readonly=True)
    decided_by = fields.Many2one('res.users', readonly=True)
    decided_at = fields.Datetime(readonly=True)


class AssistantProposal(models.Model):
    _name = 'jakh.assistant.proposal'
    _description = 'Action waiting for a person\'s approval'
    _order = 'id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, default=_company)
    kind = fields.Selection([('send_outside', 'Send outside the company'), ('posting', 'Posting'),
                             ('data_change', 'Data change')], required=True, readonly=True)
    payload_json = fields.Json(string='Content', readonly=True)
    requested_by = fields.Many2one('res.users', required=True, readonly=True)
    approver_id = fields.Many2one('res.users', required=True, index=True, readonly=True)
    status = fields.Selection(PROPOSAL_STATES, required=True, default='proposed', readonly=True)
    expires_at = fields.Datetime(required=True, readonly=True,
                                 default=lambda self: fields.Datetime.now() + timedelta(days=PROPOSAL_DAYS))
    executed_at = fields.Datetime(readonly=True)
    undo_until = fields.Datetime(readonly=True)
    conversation_id = fields.Many2one('jakh.assistant.conversation', readonly=True, ondelete='set null')
    job_id = fields.Many2one('jakh.assistant.job', readonly=True, ondelete='set null')


class AssistantWatch(models.Model):
    _name = 'jakh.assistant.watch'
    _description = 'Watch definition'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, default=_company)
    template = fields.Char(required=True, readonly=True)
    params_json = fields.Json(string='Parameters', readonly=True)
    owner_id = fields.Many2one('res.users', required=True, index=True, readonly=True)
    active = fields.Boolean(default=True, readonly=True)


class AssistantBriefItem(models.Model):
    _name = 'jakh.assistant.brief.item'
    _description = 'Item in a user\'s morning brief'
    _order = 'score desc, id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, default=_company)
    user_id = fields.Many2one('res.users', required=True, index=True, readonly=True)
    watch_id = fields.Many2one('jakh.assistant.watch', readonly=True, ondelete='set null')
    dedupe_key = fields.Char(string='Repeat key', required=True, index=True, readonly=True)
    score = fields.Float(readonly=True)
    amount_aed = fields.Float(string='Amount (AED)', digits=(16, 2), readonly=True)
    due_date = fields.Date(readonly=True)
    why = fields.Text(readonly=True)
    record_ids = fields.Json(string='Records', readonly=True)
    status = fields.Selection(BRIEF_STATES, required=True, default='new', readonly=True)
    feedback = fields.Char(readonly=True)
    watch_key = fields.Char(string='Watch rule', index=True, readonly=True)
    title = fields.Char(readonly=True)
    actions_json = fields.Json(string='Actions', readonly=True)
    brief_date = fields.Date(string='Brief of', readonly=True)
    text_json = fields.Json(string='Item text', readonly=True,
                            help='The title and reason as template and values, written in each reader\'s language.')


class AssistantFact(models.Model):
    _name = 'jakh.assistant.fact'
    _description = 'Company fact the assistant knows'
    _order = 'id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, default=_company)
    scope = fields.Selection([('company', 'Company'), ('project', 'Project'), ('partner', 'Partner')],
                             required=True, default='company')
    scope_id = fields.Integer(string='Project or partner', help='The project or partner id; empty for the company.')
    text = fields.Text(required=True)
    source = fields.Char(help='Where the fact came from, such as a correction in Ask or Teach it something.')
    confirmed_by = fields.Many2one('res.users')
    status = fields.Selection([('suggested', 'Suggested'), ('active', 'Active'), ('forgotten', 'Forgotten')],
                              required=True, default='active')
    last_used_at = fields.Datetime(readonly=True)

    def action_forget(self):
        """Forget: the fact is absent from every prompt built after this."""
        self.write({'status': 'forgotten'})


class AssistantPolicy(models.Model):
    _name = 'jakh.assistant.policy'
    _description = 'What the assistant may do, per role'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, default=_company)
    role = fields.Many2one('res.groups', required=True, ondelete='cascade', help='The role this row applies to.')
    action = fields.Selection(ACTION_LABELS, required=True)
    setting = fields.Selection([(policy_lib.ALLOWED, 'Allowed'), (policy_lib.ASK_FIRST, 'Ask first'),
                                (policy_lib.OFF, 'Off'), (policy_lib.ONLY_AFTER_APPROVAL, 'Only after approval'),
                                (policy_lib.NEVER, 'Never')], required=True)

    _role_action_unique = models.Constraint('UNIQUE(company_id, role, action)', 'One setting per role and action.')

    @api.constrains('action', 'setting')
    def _check_setting(self):
        for row in self:
            try:
                policy_lib.validate_setting(row.action, row.setting)
            except policy_lib.PolicyError as error:
                raise ValidationError(str(error)) from error

    def write(self, vals):
        if {'action', 'setting'} & set(vals):
            for row in self:
                if policy_lib.ACTIONS[row.action][2]:
                    raise ValidationError(self.env._('This row is locked and cannot be changed.'))
        result = super().write(vals)
        self.env['jakh.assistant.gateway']._policy_changed()
        return result

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        self.env['jakh.assistant.gateway']._policy_changed()
        return rows

    def unlink(self):
        result = super().unlink()
        self.env['jakh.assistant.gateway']._policy_changed()
        return result


class AssistantSource(models.Model):
    _name = 'jakh.assistant.source'
    _description = 'What the assistant can read'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, index=True, default=_company)
    source = fields.Selection(SOURCE_LABELS, required=True)
    enabled = fields.Boolean(default=True)

    _source_unique = models.Constraint('UNIQUE(company_id, source)', 'One switch per source.')

    @api.constrains('source', 'enabled')
    def _check_whatsapp(self):
        for row in self:
            if row.source == 'whatsapp' and row.enabled:
                raise ValidationError(self.env._('WhatsApp has no connector in this version.'))

    def write(self, vals):
        result = super().write(vals)
        self.env['jakh.assistant.gateway']._policy_changed()
        return result

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        self.env['jakh.assistant.gateway']._policy_changed()
        return rows


class AssistantAudit(models.Model):
    _name = 'jakh.assistant.audit'
    _description = 'Everything the assistant did'
    _order = 'id desc'
    _check_company_auto = True

    at = fields.Datetime(required=True, readonly=True, default=fields.Datetime.now)
    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True)
    user_id = fields.Many2one('res.users', required=True, index=True, readonly=True,
                              help='Who it acted for; the service user for nightly watches.')
    surface = fields.Selection(SURFACES, required=True, readonly=True)
    conversation_id = fields.Many2one('jakh.assistant.conversation', readonly=True, ondelete='set null')
    job_id = fields.Many2one('jakh.assistant.job', readonly=True, ondelete='set null')
    tool = fields.Char(required=True, readonly=True)
    tool_input = fields.Json(string='Tool input', readonly=True, help='Tool input, with secrets removed.')
    rows_returned = fields.Integer(readonly=True)
    record_refs = fields.Json(string='Records', readonly=True, help='Record ids the call returned or touched.')
    error = fields.Char(readonly=True)
    proposal_id = fields.Many2one('jakh.assistant.proposal', readonly=True, ondelete='set null')
    model = fields.Char(readonly=True)
    effort = fields.Char(readonly=True)
    tokens_in = fields.Integer(readonly=True)
    tokens_out = fields.Integer(readonly=True)
    cost_usd = fields.Float(string='Cost (USD)', digits=(12, 6), readonly=True)
    before_json = fields.Json(string='Before', readonly=True)
    after_json = fields.Json(string='After', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Assistant audit rows are written by the assistant only.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Assistant audit rows cannot be changed.'))

    def unlink(self):
        raise AccessError(self.env._('Assistant audit rows cannot be deleted.'))


class ContractNoticeClause(models.Model):
    _name = 'jakh.assistant.notice.clause'
    _description = 'Contract notice clause (for the time-bar watch)'
    _order = 'contract_id, clause'
    _check_company_auto = True

    contract_id = fields.Many2one('jakh.project.contract', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='contract_id.company_id', store=True, index=True)
    clause = fields.Char(required=True)
    trigger = fields.Text(required=True)
    trigger_event = fields.Selection(NOTICE_TRIGGERS, string='Event that starts the clock',
                                     help='The time-bar watch uses the clause for these events only.')
    days_limit = fields.Integer(required=True)
    notify_party = fields.Char()
    confirmed_by = fields.Many2one('res.users', readonly=True)
    confirmed_at = fields.Datetime(readonly=True)

    _days_positive = models.Constraint('CHECK(days_limit > 0)', 'A notice time limit is a number of days above zero.')

    def write(self, vals):
        # Any change to what the clause says makes it unconfirmed again: the watch never uses an
        # unconfirmed clause.
        if {'clause', 'trigger', 'trigger_event', 'days_limit', 'notify_party', 'contract_id'} & set(vals) \
                and 'confirmed_by' not in vals:
            vals = dict(vals, confirmed_by=False, confirmed_at=False)
        return super().write(vals)

    def action_confirm(self):
        """A contracts lead confirms the clause; only then does the time-bar watch use it."""
        if not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('Only a contracts lead (Construction Director) can confirm notice clauses.'))
        for clause in self:
            if not clause.trigger_event:
                raise ValidationError(self.env._('Choose the event that starts the clock before confirming.'))
        self.sudo().write({'confirmed_by': self.env.uid, 'confirmed_at': fields.Datetime.now()})


class SiteVoiceNote(models.Model):
    _name = 'jakh.assistant.voice.note'
    _description = 'Voice note from the site app'
    _order = 'id desc'
    _check_company_auto = True

    project_id = fields.Many2one('project.project', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    author_id = fields.Many2one('res.users', required=True, readonly=True, default=lambda self: self.env.user)
    audio_file_id = fields.Many2one('ir.attachment', readonly=True, ondelete='set null')
    transcript = fields.Text(readonly=True)
    translation = fields.Text(readonly=True)
    language = fields.Selection(LANGUAGES, readonly=True)
    diary_entry_id = fields.Many2one('jakh.site.diary', readonly=True, ondelete='set null')
