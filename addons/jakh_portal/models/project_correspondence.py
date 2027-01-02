"""The project record for correspondence, revision issues and physical samples."""

from datetime import timezone
from email import policy
from email.errors import MessageError
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from hashlib import sha256

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import SQL


class ProjectCorrespondence(models.Model):
    _name = 'jakh.project.correspondence'
    _description = 'Project Correspondence'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'registered_at desc, id desc'
    _rec_name = 'subject'
    _rec_names_search = ['number', 'subject', 'source_reference', 'sample_reference']
    _check_company_auto = True

    number = fields.Char(readonly=True, copy=False, index=True)
    subject = fields.Char(required=True)
    project_id = fields.Many2one('project.project', required=True, index=True, ondelete='restrict')
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    task_id = fields.Many2one('project.task', index=True, ondelete='restrict', check_company=True)
    rfi_id = fields.Many2one('jakh.rfi', ondelete='restrict', check_company=True)
    submittal_id = fields.Many2one('jakh.submittal', ondelete='restrict', check_company=True)
    change_event_id = fields.Many2one('jakh.change.event', ondelete='restrict', check_company=True)
    kind = fields.Selection([
        ('letter', 'Correspondence'), ('transmittal', 'Transmittal'),
        ('sample', 'Sample request'), ('reply', 'Reply'),
    ], required=True, default='letter')
    direction = fields.Selection([('incoming', 'Incoming'), ('outgoing', 'Outgoing')],
                                 required=True, default='incoming')
    channel = fields.Selection([('email', 'Email'), ('letter', 'Letter'), ('portal', 'Project portal'),
                                ('hand', 'Hand delivery'), ('other', 'Other')], required=True, default='email')
    source_reference = fields.Char(string='Original reference', index=True)
    email_message_id = fields.Char(string='Email Message-ID', readonly=True, copy=False, index=True)
    sent_received_at = fields.Datetime(string='Sent or received at')
    party_id = fields.Many2one('jakh.project.party', string='Sender or reviewer', ondelete='restrict',
                               check_company=True)
    recipient_ids = fields.Many2many('jakh.project.party', 'jakh_correspondence_recipient_rel',
                                     string='To', check_company=True)
    cc_party_ids = fields.Many2many('jakh.project.party', 'jakh_correspondence_cc_rel',
                                    string='Cc', check_company=True)
    body = fields.Text(string='Message or notes')
    revision_ids = fields.Many2many('jakh.document.revision', string='Exact revisions issued', check_company=True)
    revision_register = fields.Text(string='Issued revision register', readonly=True, copy=False)
    reply_to_id = fields.Many2one('jakh.project.correspondence', ondelete='restrict', check_company=True, index=True)
    reply_to_kind = fields.Selection(related='reply_to_id.kind')
    supersedes_id = fields.Many2one('jakh.project.correspondence', string='Previous sample request',
                                    ondelete='restrict', check_company=True)
    reply_ids = fields.One2many('jakh.project.correspondence', 'reply_to_id', readonly=True)
    responsible_id = fields.Many2one('res.users', string='Action owner')
    due_date = fields.Date(string='Response due')
    answered = fields.Boolean(compute='_compute_answered', store=True)
    sample_reference = fields.Char(string='Physical sample ID', index=True)
    sample_description = fields.Text(string='Sample description')
    sample_delivered_on = fields.Date(string='Sample delivered on')
    sample_decision = fields.Selection([
        ('approved', 'Approved'), ('conditional', 'Approved with comments'),
        ('revise', 'Revise and resubmit'), ('rejected', 'Rejected'),
    ])
    state = fields.Selection([('draft', 'Draft'), ('registered', 'Registered')], string='Status',
                             required=True, default='draft', readonly=True, copy=False)
    registered_at = fields.Datetime(readonly=True, copy=False)
    registered_by_id = fields.Many2one('res.users', readonly=True, copy=False)

    _unique_number = models.Constraint('UNIQUE(number)', 'The correspondence number must be unique.')
    _unique_email = models.Constraint(
        "UNIQUE(project_id, email_message_id)", 'This email has already been filed on this project.')
    _server_fields = frozenset({'number', 'state', 'registered_at', 'registered_by_id', 'revision_register', 'answered', 'email_message_id',
                                'published_at', 'portal_file_ids', 'acknowledgement_ids', 'portal_ack_count',
                                'approval_round', 'approval_state', 'approval_step_ids', 'captured_from',
                                'captured_at', 'capture_digest'})

    @api.depends('direction', 'recipient_ids', 'reply_ids.state', 'reply_ids.party_id',
                 'published_at', 'acknowledgement_ids.party_id')
    def _compute_answered(self):
        for record in self:
            replies = record.reply_ids.filtered(lambda reply: reply.state == 'registered')
            if record.published_at:
                record.answered = bool(record.recipient_ids) and record.recipient_ids <= record.acknowledgement_ids.party_id
            elif record.direction == 'outgoing':
                record.answered = bool(record.recipient_ids) and record.recipient_ids <= replies.party_id
            else:
                record.answered = bool(replies)

    can_answer = fields.Boolean(compute='_compute_can_answer', string='May record and register')

    @api.depends_context('uid')
    @api.depends('responsible_id', 'reply_to_id.responsible_id', 'company_id', 'kind')
    def _compute_can_answer(self):
        """Document control and directors; and, where the company chose it, the action owner of the letter for its reply."""
        control = self.env.user.has_group('jakh_core.group_manager') or self.env.user.has_group('jakh_core.group_document_controller')
        for record in self:
            letter = record.reply_to_id if record.kind == 'reply' else record
            record.can_answer = control or bool(
                record.company_id.jakh_action_owner_replies and letter.sudo().responsible_id == self.env.user)

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(list(self._server_fields))
        protected = self._server_fields - {'state', 'approval_state', 'approval_round'}
        if (any((self._server_fields | {'reply_ids'}).intersection(vals) for vals in vals_list)
                or any(defaults.get(key) for key in protected) or defaults.get('state') != 'draft'
                or defaults.get('approval_state') not in (False, 'none') or defaults.get('approval_round')):
            raise AccessError(self.env._('Register correspondence using its action.'))
        records = super().create(vals_list)
        records._check_record_scope()
        return records

    def _lock(self, operation='write'):
        self.check_access(operation)
        self.flush_recordset()
        self.env.cr.execute(SQL('SELECT id FROM %s WHERE id IN %s ORDER BY id FOR UPDATE',
                                SQL.identifier(self._table), tuple(self.ids)))
        self.invalidate_recordset()

    def write(self, vals):
        if not self:
            return True
        if self._server_fields.intersection(vals) or 'reply_ids' in vals:
            raise AccessError(self.env._('Use the register or reply actions.'))
        self._lock()
        if any(record.state != 'draft' for record in self):
            raise ValidationError(self.env._('Registered correspondence is locked. File a linked reply or correction.'))
        if any(record.approval_state in ('pending', 'approved') for record in self):
            raise ValidationError(self.env._('Withdraw the approval before editing this draft.'))
        result = super().write(vals)
        self._check_record_scope()
        return result

    def unlink(self):
        if self:
            self._lock('unlink')
            if any(record.state != 'draft' or record.approval_round or record.captured_at for record in self):
                raise ValidationError(self.env._('Registered, reviewed or mailbox correspondence cannot be deleted.'))
        return super().unlink()

    def _check_record_scope(self):
        for record in self:
            if not record.company_id:
                raise ValidationError(self.env._('Select a project with a legal entity.'))
            links = (record.task_id, record.rfi_id, record.submittal_id, record.change_event_id,
                     record.party_id | record.recipient_ids | record.cc_party_ids,
                     record.reply_to_id | record.supersedes_id, record.revision_ids)
            for related in links:
                if related:
                    related.check_access('read')
                    if any(item.project_id != record.project_id for item in related):
                        raise ValidationError(self.env._('All linked records must belong to the same project.'))
            if record.reply_to_id and (record.reply_to_id.state != 'registered' or record.reply_to_id.kind == 'reply'):
                raise ValidationError(self.env._('Select an existing registered record to reply to.'))

    def _original_email(self):
        return self.env['ir.attachment'].search([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('type', '=', 'binary'),
        ]).filtered(lambda item: item.name.lower().endswith('.eml'))

    def _registration_values(self):
        self.ensure_one()
        self._check_record_scope()
        if not self.source_reference or not self.source_reference.strip() or not self.sent_received_at:
            raise ValidationError(self.env._('Record the original reference and when it was sent or received.'))
        if self.sent_received_at > fields.Datetime.now():
            raise ValidationError(self.env._('The transmission date cannot be in the future.'))
        if (self.direction == 'incoming' and not self.party_id
                or self.direction == 'outgoing' and not self.recipient_ids):
            raise ValidationError(self.env._('Select the sender or the primary recipients.'))
        if self.recipient_ids & self.cc_party_ids:
            raise ValidationError(self.env._('A party cannot appear in both To and Cc.'))
        if self.due_date and not self.responsible_id:
            raise ValidationError(self.env._('Assign an action owner when a response is due.'))
        if self.kind == 'transmittal':
            if not self.revision_ids or any(row.state == 'draft' for row in self.revision_ids):
                raise ValidationError(self.env._('Select the controlled revisions issued, all past draft.'))
            if len(self.revision_ids) != len(self.revision_ids.document_id):
                raise ValidationError(self.env._('Select only one revision of each document per transmittal.'))
        elif self.revision_ids:
            raise ValidationError(self.env._('Use a transmittal to register an issue of exact document revisions.'))
        if (self.kind == 'reply') != bool(self.reply_to_id):
            raise ValidationError(self.env._('A reply must reference the registered correspondence it answers.'))
        if self.kind == 'sample':
            if (self.direction != 'outgoing' or not self.sample_reference or not self.sample_description
                    or not self.due_date or len(self.recipient_ids) != 1
                    or self.recipient_ids.role != 'engineer'):
                raise ValidationError(self.env._('A sample request needs a sample ID, description, due date and one engineer as recipient.'))
        if self.supersedes_id and (self.kind != 'sample' or self.supersedes_id.kind != 'sample'
                                   or self.supersedes_id.state != 'registered'
                                   or not self.supersedes_id.answered
                                   or self.recipient_ids != self.supersedes_id.recipient_ids):
            raise ValidationError(self.env._('The previous sample request must have a registered decision.'))
        if self.responsible_id and (self.responsible_id.share or self.company_id not in self.responsible_id.company_ids):
            raise ValidationError(self.env._('The action owner must be an internal user of this company.'))
        if self.reply_to_id:
            parent = self.reply_to_id
            if (self.direction == parent.direction or self.sent_received_at < parent.sent_received_at
                    or (self.direction == 'incoming' and self.party_id not in parent.recipient_ids)
                    or (self.direction == 'outgoing' and parent.party_id not in self.recipient_ids)):
                raise ValidationError(self.env._('The reply must follow the original record and address its sender or primary recipient.'))
        sample_reply = self.reply_to_id.kind == 'sample'
        if sample_reply:
            parent = self.reply_to_id
            if (self.direction != 'incoming' or self.party_id != parent.recipient_ids
                    or self.sent_received_at < parent.sent_received_at or not self.sample_decision
                    or not self.sample_delivered_on
                    or self.sample_delivered_on > fields.Datetime.context_timestamp(self, self.sent_received_at).date()
                    or not self.body or not self.body.strip()):
                raise ValidationError(self.env._('Record the engineer’s decision, comments and the sample delivery date.'))
            if parent.reply_ids.filtered(lambda reply: reply.state == 'registered'):
                raise ValidationError(self.env._('This sample already has a decision. Register a new sample request for resubmission.'))
        elif self.sample_decision:
            raise ValidationError(self.env._('Record a sample decision as a reply to its sample request.'))
        if self.email_message_id:
            evidence = self._original_email()
            limit = (25 if self.captured_at else 10) * 1024 * 1024
            if self.channel != 'email' or len(evidence) != 1 or not 0 < evidence.file_size <= limit:
                raise ValidationError(self.env._('Attach the original email used to prefill this draft.'))
            raw = bytes(evidence.raw)
            if self.capture_digest and sha256(raw).hexdigest() != self.capture_digest:
                raise ValidationError(self.env._('The original mailbox evidence has changed.'))
            header = str(BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
                         .get('Message-ID', '')).strip().replace('\x00', '')
            if self.captured_at and not 0 < len(header) <= 998:
                header = 'sha256:' + sha256(raw).hexdigest()
            if header != self.email_message_id:
                raise ValidationError(self.env._('Attach the original email used to prefill this draft.'))
        if not self.env['ir.attachment'].search_count([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('type', '=', 'binary'), ('file_size', '>', 0),
        ]):
            raise ValidationError(self.env._('Attach the original email, letter, issue receipt or other evidence before registering.'))
        return self._registration_stamp()

    def _registration_stamp(self):
        self.ensure_one()
        return {'state': 'registered', 'registered_at': fields.Datetime.now(), 'registered_by_id': self.env.uid,
                'number': self.env['ir.sequence'].next_by_code('jakh.project.correspondence'),
                'revision_register': '\n'.join('%s [%s] %s' % (rev.document_id.code, rev.name, rev.document_id.name)
                                               for rev in self.revision_ids.sorted('id'))}

    def _write_correspondence_system(self, values):
        """Apply transitions only after the caller has checked policy and locked the record."""
        return super().write(values)

    def action_register(self):
        self.ensure_one()
        # Serialize decisions against the request and share the attachment lock.
        self._lock()
        if self.reply_to_id:
            # The action owner reads the letter but does not change it; the lock only makes two replies wait for each other.
            self.env['ir.attachment']._jakh_lock_resource(self.reply_to_id.sudo() if self.can_answer else self.reply_to_id)
        if self.state != 'draft':
            raise ValidationError(self.env._('Only a draft can be registered.'))
        self._check_approval_ready()
        super().write(self._registration_values())
        self.env['jakh.audit.event']._append(self.company_id, 'correspondence.registered', self,
                                             {'number': self.number, 'kind': self.kind})
        return True

    def action_read_email_evidence(self):
        """Prefill a draft from its original .eml, leaving party and links for human review."""
        self.ensure_one()
        self._lock()
        if self.state != 'draft' or self.channel != 'email' or self.captured_at or self.approval_state in ('pending', 'approved'):
            raise ValidationError(self.env._('Open an email draft to read its original message.'))
        evidence = self._original_email()
        if len(evidence) != 1 or not 0 < evidence.file_size <= 10 * 1024 * 1024:
            raise ValidationError(self.env._('Attach one original .eml file of at most 10 MB.'))
        try:
            message = BytesParser(policy=policy.default).parsebytes(bytes(evidence.raw))
            message_id = str(message.get('Message-ID', '')).strip()
            date_header = str(message.get('Date', ''))
            sent_at = parsedate_to_datetime(date_header)
            part = message.get_body(preferencelist=('plain',))
            body = part.get_content(errors='replace').strip() if part else ''
        except (MessageError, ValueError, TypeError, LookupError):
            raise ValidationError(self.env._('The attached email could not be read.')) from None
        if not message_id or len(message_id) > 998 or not sent_at or not sent_at.tzinfo:
            raise ValidationError(self.env._('The original email must include a Message-ID and a timezone in its date.'))
        file_values = {'email_message_id': message_id}
        if not self.source_reference:
            file_values['source_reference'] = message_id
        if not self.sent_received_at:
            file_values['sent_received_at'] = sent_at.astimezone(timezone.utc).replace(tzinfo=None)
        if message.get('Subject'):
            file_values['subject'] = str(message['Subject'])
        if not self.body and body:
            file_values['body'] = body
        super().write(file_values)
        return True

    @api.model
    def _action_for_related_record(self, record, link):
        record.ensure_one()
        record.check_access('read')
        self.check_access('read')
        action = self.env['ir.actions.actions']._for_xml_id('jakh_portal.action_project_correspondence')
        project = record.project_id
        action.update(domain=[(link, '=', record.id), ('project_id', '=', project.id)],
                      context={'default_' + link: record.id, 'default_project_id': project.id})
        return action

    def action_new_reply(self):
        self.ensure_one()
        self.check_access('read')
        if self.state != 'registered' or self.kind == 'reply':
            raise ValidationError(self.env._('Open a registered request or correspondence record to add a reply.'))
        defaults = {'kind': 'reply', 'direction': 'incoming' if self.direction == 'outgoing' else 'outgoing',
                    'project_id': self.project_id.id, 'reply_to_id': self.id,
                    'subject': self.env._('Re: %s', self.subject), 'channel': self.channel}
        for field in ('task_id', 'rfi_id', 'submittal_id', 'change_event_id'):
            defaults[field] = self[field].id
        if defaults['direction'] == 'incoming' and len(self.recipient_ids) == 1:
            defaults['party_id'] = self.recipient_ids.id
        elif defaults['direction'] == 'outgoing':
            defaults['recipient_ids'] = self.party_id.ids
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'current', 'context': {'default_' + key: value for key, value in defaults.items()}}


class CorrespondenceAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        return {**super()._jakh_controlled_attachment_states(), 'jakh.project.correspondence': ('draft',)}

    def _jakh_check_attachment_targets(self, targets):
        super()._jakh_check_attachment_targets(targets)
        records = self.env['jakh.project.correspondence'].browse([
            identifier for model, identifier in targets if model == 'jakh.project.correspondence' and identifier
        ])
        records.invalidate_recordset(['approval_state'])
        if any(record.approval_state in ('pending', 'approved') for record in records):
            raise ValidationError(self.env._('Withdraw the approval before changing its evidence.'))

    def _jakh_locked_attachment_ids(self):
        locked = super()._jakh_locked_attachment_ids()
        controlled = self.filtered(lambda row: row.res_model == 'jakh.project.correspondence' and row.res_id)
        protected = self.env['jakh.project.correspondence'].browse(controlled.mapped('res_id')).exists()._filtered_access('read')
        ids = set(protected.filtered(lambda record: record.approval_state in ('pending', 'approved')).ids)
        captured = set(protected.filtered('captured_at').ids)
        return locked | set(controlled.filtered(
            lambda row: row.res_id in ids or (row.res_id in captured and row.name == 'original-email.eml')
        ).ids)

    def _check_mailbox_original(self):
        originals = self.filtered(lambda row: row.res_model == 'jakh.project.correspondence'
                                  and row.res_id and row.name == 'original-email.eml')
        if originals and self.env['jakh.project.correspondence'].sudo().search_count([
            ('id', 'in', originals.mapped('res_id')), ('captured_at', '!=', False),
        ]):
            raise ValidationError(self.env._('The original mailbox evidence is immutable.'))

    def write(self, vals):
        self._check_mailbox_original()
        return super().write(vals)

    def unlink(self):
        self._check_mailbox_original()
        return super().unlink()


class CorrespondenceTask(models.Model):
    _inherit = 'project.task'

    def action_open_project_correspondence(self):
        return self.env['jakh.project.correspondence']._action_for_related_record(self, 'task_id')


class CorrespondenceRfi(models.Model):
    _inherit = 'jakh.rfi'

    def action_open_project_correspondence(self):
        return self.env['jakh.project.correspondence']._action_for_related_record(self, 'rfi_id')


class CorrespondenceSubmittal(models.Model):
    _inherit = 'jakh.submittal'

    def action_open_project_correspondence(self):
        return self.env['jakh.project.correspondence']._action_for_related_record(self, 'submittal_id')


class CorrespondenceChange(models.Model):
    _inherit = 'jakh.change.event'

    def action_open_project_correspondence(self):
        return self.env['jakh.project.correspondence']._action_for_related_record(self, 'change_event_id')
