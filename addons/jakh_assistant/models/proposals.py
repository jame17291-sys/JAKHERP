"""Approvals, data fixes and undo (spec: "Approvals, audit log and undo"; tickets JA-33, JA-34, JA-69,
JA-70, JA-71).

A proposal is an action the assistant may not take by itself. It waits for one named person:

- send_outside: the content to send, its recipients, links and attachments are listed separately;
  the approver can change the recipients and the text, and on approval it is sent from the
  approver's own account, by JAKH's normal mail, with the approver's rights.
- posting: posting, approving and paying are never done by the assistant. Approving hands the
  approver to the record's normal screen, where they do it themselves.
- data_change: one field on one record. On approval the field is written with the approver's rights,
  after checking the value has not changed since; the before and after values are kept and the
  change can be undone for 30 days, if nobody has changed the field since.

A proposal not decided in 14 days expires and its requester is told. Every state change writes an
audit row with the proposal, and the before and after values for data changes.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import fraud as fraud_lib
from .gateway import ToolRefused
from .tables import UNDO_DAYS

TEXT_TYPES = ('char', 'text', 'html')
FIXABLE_TYPES = TEXT_TYPES + ('integer', 'float', 'monetary', 'date', 'boolean', 'selection', 'many2one')
NEVER_FIX = frozenset({'id', 'company_id', 'company_ids', 'state', 'active', 'create_uid', 'write_uid',
                       'create_date', 'write_date', 'drafted_by_assistant', 'user_id', 'group_ids'})


class AssistantProposal(models.Model):
    _inherit = 'jakh.assistant.proposal'

    kind = fields.Selection(selection_add=[('follow_on', 'Follow-on from the site diary')],
                            ondelete={'follow_on': 'cascade'})

    summary = fields.Text(compute='_compute_texts')
    record_name = fields.Char(string='Record', compute='_compute_texts')
    change_text = fields.Text(string='Change', compute='_compute_texts')
    can_decide = fields.Boolean(string='Can decide', compute='_compute_can')
    can_undo = fields.Boolean(string='Can undo', compute='_compute_can')

    @api.depends('payload_json')
    def _compute_texts(self):
        for proposal in self:
            payload = proposal.payload_json or {}
            proposal.summary = payload.get('summary') or ''
            proposal.record_name = (payload.get('record') or {}).get('name') or ''
            if proposal.kind == 'data_change':
                proposal.change_text = '%s: %s → %s' % (payload.get('field_label'), payload.get('before'),
                                                       payload.get('after'))
            elif proposal.kind == 'send_outside':
                recipients = ', '.join('%s <%s>' % (item.get('name'), item.get('email') or '-')
                                       for item in payload.get('recipients') or [])
                files = ', '.join(item.get('name') or '' for item in payload.get('attachments') or [])
                links = ', '.join(payload.get('links') or [])
                proposal.change_text = '\n'.join(filter(None, [
                    self.env._('To: %s', recipients or self.env._('nobody yet')),
                    files and self.env._('Attachments: %s', files), links and self.env._('Links: %s', links)]))
            elif proposal.kind == 'follow_on':
                proposal.change_text = self.env._('For your team: approving opens the record, where you do it.')
            else:
                proposal.change_text = self.env._('Done by you on the record\'s own screen.')

    @api.depends_context('uid')
    def _compute_can(self):
        now = fields.Datetime.now()
        for proposal in self:
            proposal.can_decide = (proposal.status == 'proposed' and proposal.approver_id == self.env.user
                                   and proposal.expires_at > now)
            proposal.can_undo = (proposal.kind == 'data_change' and proposal.status == 'done'
                                 and bool(proposal.undo_until) and proposal.undo_until > now
                                 and (self.env.user in (proposal.requested_by | proposal.approver_id)
                                      or self.env.user.has_group('base.group_system')))

    # ------------------------------------------------------------ building

    @api.model
    def _ref(self, record):
        return {'model': record._name, 'id': record.id, 'name': record.display_name}

    @api.model
    def _target(self, payload):
        ref = payload.get('record') or {}
        if ref.get('model') not in self.env:
            raise UserError(self.env._('The record of this proposal no longer exists.'))
        record = self.env[ref['model']].browse(ref.get('id')).exists()
        if not record:
            raise UserError(self.env._('The record of this proposal no longer exists.'))
        return record

    @api.model
    def _outside_content(self, record):
        """What a send outside would carry, listed separately for the approver."""
        partners = self.env['res.partner']
        for name in ('partner_id', 'customer_id', 'vendor_id'):
            if name in record._fields and record[name]._name == 'res.partner':
                partners |= record[name]
        if 'contract_id' in record._fields and 'partner_id' in record.contract_id._fields:
            partners |= record.contract_id.partner_id
        attachments = self.env['ir.attachment'].search([('res_model', '=', record._name), ('res_id', '=', record.id)])
        base = self.env['ir.config_parameter'].sudo().get_str('web.base.url') or ''
        return {
            'recipients': [{'id': partner.id, 'name': partner.name, 'email': partner.email or ''} for partner in partners],
            'attachments': [{'id': attachment.id, 'name': attachment.name} for attachment in attachments],
            'links': ['%s/odoo/%s/%d' % (base.rstrip('/'), record._name, record.id)],
            'body': '',
        }

    @api.model
    def _fixable_field(self, record, name):
        field = record._fields.get(name)
        if (not field or field.type not in FIXABLE_TYPES or name in NEVER_FIX or field.readonly or field.compute
                or field.related or fraud_lib.touches_bank_details(record._name, name)):
            raise ToolRefused(self.env._('That field can\'t be fixed by the assistant.'))
        if field.groups and not self.env.user.has_groups(field.groups):
            raise ToolRefused(self.env._('You can\'t change that field.'))
        return field

    @api.model
    def _field_value(self, record, name):
        value = record[name]
        field = record._fields[name]
        if field.type == 'many2one':
            return value.id or False
        if field.type == 'date':
            return fields.Date.to_string(value) if value else False
        return value

    @api.model
    def _parse_value(self, record, name, text):
        field, text = record._fields[name], (text or '').strip()
        try:
            if field.type in TEXT_TYPES:
                return text
            if not text:
                if field.required:
                    raise ValueError
                return False
            if field.type == 'integer':
                return int(text.replace(',', ''))
            if field.type in ('float', 'monetary'):
                return float(text.replace(',', ''))
            if field.type == 'boolean':
                return text.lower() in ('yes', 'true', '1', 'نعم')
            if field.type == 'date':
                return fields.Date.to_string(fields.Date.to_date(text))
            if field.type == 'selection':
                choices = field._description_selection(self.env)
                for key, label in choices:
                    if text in (key, label) or text.lower() == str(label).lower():
                        return key
                raise ValueError
            if field.type == 'many2one':
                comodel = self.env[field.comodel_name]
                if text.isdigit():
                    target = comodel.browse(int(text)).exists()
                else:
                    target = comodel.search([(comodel._rec_name or 'name', '=ilike', text)], limit=2)
                if len(target) != 1:
                    raise ValueError
                target.check_access('read')
                return target.id
        except (ValueError, TypeError):
            pass
        raise ToolRefused(self.env._('"%(value)s" is not a valid value for %(label)s.', value=text, label=field.string))

    @api.model
    def _propose(self, kind, payload, approver, run_now=False):
        """Create the proposal; tell the approver, or run it at once (a data fix the company allows)."""
        context = self.env.context
        proposal = self.sudo().create({
            'company_id': self.env.company.id, 'kind': kind, 'payload_json': payload, 'requested_by': self.env.uid,
            'approver_id': approver.id, 'conversation_id': context.get('jakh_assistant_conversation') or False,
            'job_id': context.get('jakh_assistant_job') or False,
        })
        if run_now:
            proposal.with_user(self.env.user)._execute()
        elif approver != self.env.user:
            self.env['mail.thread'].sudo().message_notify(
                partner_ids=approver.partner_id.ids,
                subject=self.env._('Approval asked by %s', self.env.user.name),
                body=self.env._('%(name)s asks you to approve: %(summary)s. Open Assistant approvals in JAKH to '
                                'approve or reject it.', name=self.env.user.name, summary=payload.get('summary') or ''))
        return proposal

    # ------------------------------------------------------------ deciding

    def _audit_change(self, tool, before=None, after=None, error=False):
        for proposal in self:
            self.env['jakh.assistant.audit'].sudo().create({
                'company_id': proposal.company_id.id, 'user_id': self.env.uid,
                'surface': 'job' if proposal.job_id else 'ask', 'tool': tool,
                'tool_input': {'proposal': proposal.id, 'kind': proposal.kind},
                'record_refs': [{'model': (proposal.payload_json or {}).get('record', {}).get('model'),
                                 'id': (proposal.payload_json or {}).get('record', {}).get('id')}],
                'proposal_id': proposal.id, 'conversation_id': proposal.conversation_id.id,
                'job_id': proposal.job_id.id, 'before_json': before, 'after_json': after, 'error': error,
            })

    def _check_decider(self):
        self.ensure_one()
        if self.approver_id != self.env.user or self.company_id not in self.env.user.company_ids:
            raise AccessError(self.env._('Only %s can decide this proposal.', self.approver_id.name))
        if self.status != 'proposed':
            raise UserError(self.env._('This proposal has already been decided.'))
        if self.expires_at <= fields.Datetime.now():
            raise UserError(self.env._('This proposal has expired. Ask the assistant again if it is still needed.'))

    def action_approve(self, recipient_ids=None, body=None):
        """Approve. For a send outside, ``recipient_ids`` and ``body`` are the approver's edits."""
        self._check_decider()
        if self.kind == 'send_outside' and (recipient_ids is not None or body is not None):
            payload = dict(self.payload_json or {})
            if recipient_ids is not None:
                partners = self.env['res.partner'].browse(recipient_ids).exists()
                partners.check_access('read')
                payload['recipients'] = [{'id': p.id, 'name': p.name, 'email': p.email or ''} for p in partners]
            if body is not None:
                payload['body'] = body
            self.sudo().payload_json = payload
        self.sudo().status = 'approved'
        self._audit_change('proposal:approve')
        return self._execute()

    def action_review(self):
        return self.env['jakh.assistant.proposal.review']._open_for(self)

    def action_reject(self):
        self._check_decider()
        self.sudo().status = 'rejected'
        self._audit_change('proposal:reject')
        if self.requested_by != self.env.user:
            self.env['mail.thread'].sudo().message_notify(
                partner_ids=self.requested_by.partner_id.ids, subject=self.env._('Approval rejected'),
                body=self.env._('%(name)s rejected: %(summary)s', name=self.env.user.name, summary=self.summary))
        return True

    def _execute(self):
        """Run an approved proposal with the current user's rights (the approver, or the asker for a data
        fix the company allows without approval)."""
        self.ensure_one()
        payload = self.payload_json or {}
        record = self._target(payload)
        if self.kind in ('posting', 'follow_on'):
            self.sudo().write({'status': 'done', 'executed_at': fields.Datetime.now()})
            self._audit_change('proposal:handed_off')
            return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id,
                    'views': [(False, 'form')], 'target': 'current'}
        if self.kind == 'send_outside':
            recipients = self.env['res.partner'].browse([item['id'] for item in payload.get('recipients') or []]).exists()
            if not recipients:
                raise UserError(self.env._('Add at least one recipient before approving.'))
            if not hasattr(record, 'message_post'):
                raise UserError(self.env._('This record can\'t be sent from JAKH. Send it from its own screen.'))
            attachments = self.env['ir.attachment'].browse(
                [item['id'] for item in payload.get('attachments') or []]).exists()
            attachments.check_access('read')
            record.check_access('write')
            body = payload.get('body') or payload.get('summary') or ''
            record.message_post(body=body, partner_ids=recipients.ids, attachment_ids=attachments.ids,
                                message_type='comment', subtype_xmlid='mail.mt_comment')
            self.sudo().write({'status': 'done', 'executed_at': fields.Datetime.now()})
            self._audit_change('proposal:sent', after={'recipients': recipients.ids, 'attachments': attachments.ids})
            return True
        # data_change
        name = payload['field']
        field = self._fixable_field(record, name)
        # The reviewer may switch languages between proposal, approval and undo.
        if field.translate and payload.get('field_lang'):
            record = record.with_context(lang=payload['field_lang'])
        current = self._field_value(record, name)
        if current != payload.get('before'):
            raise UserError(self.env._('%(label)s has changed since this was proposed. Nothing was changed.',
                                       label=field.string))
        record.write({name: payload.get('after')})
        now = fields.Datetime.now()
        self.sudo().write({'status': 'done', 'executed_at': now, 'undo_until': now + timedelta(days=UNDO_DAYS)})
        self._audit_change('proposal:changed', before={name: payload.get('before')}, after={name: payload.get('after')})
        return True

    def action_undo_anyway(self):
        return self.action_undo(force=True)

    def action_undo(self, force=False):
        """Put the field back as it was, within 30 days. If the field changed since, JAKH shows both values
        and asks: "Undo anyway" puts back the value from before the fix."""
        self.ensure_one()
        if not self.can_undo:
            raise UserError(self.env._('This change can no longer be undone here.'))
        payload = self.payload_json or {}
        record = self._target(payload)
        name = payload['field']
        field = self._fixable_field(record, name)
        # The reviewer may switch languages between proposal, approval and undo.
        if field.translate and payload.get('field_lang'):
            record = record.with_context(lang=payload['field_lang'])
        current = self._field_value(record, name)
        if current != payload.get('after') and not force:
            raise UserError(self.env._(
                '%(label)s has changed since the fix. Now: %(current)s. Before the fix: %(before)s. Use "Undo anyway" '
                'to put back the value from before the fix.', label=field.string, current=current,
                before=payload.get('before')))
        record.write({name: payload.get('before')})
        self.sudo().write({'status': 'undone', 'undo_until': False})
        self._audit_change('proposal:undone', before={name: current}, after={name: payload.get('before')})
        return True

    def action_open_record(self):
        self.ensure_one()
        record = self._target(self.payload_json or {})
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id,
                'views': [(False, 'form')], 'target': 'current'}

    @api.model
    def _cron_expire(self):
        """Expire proposals left undecided for 14 days and tell whoever asked."""
        stale = self.sudo().search([('status', '=', 'proposed'), ('expires_at', '<=', fields.Datetime.now())])
        for proposal in stale:
            proposal.status = 'expired'
            proposal.with_user(proposal.approver_id)._audit_change('proposal:expired')
            self.env['mail.thread'].sudo().message_notify(
                partner_ids=proposal.requested_by.partner_id.ids, subject=self.env._('Approval expired'),
                body=self.env._('%(name)s did not decide within 14 days, so this expired: %(summary)s',
                                name=proposal.approver_id.name, summary=proposal.summary))
        return len(stale)


class AssistantProposalReview(models.TransientModel):
    """The approver's review (JA-69): the full content, with what goes outside listed separately, and
    the recipients and text editable before approving. What the approver leaves here is what runs."""
    _name = 'jakh.assistant.proposal.review'
    _description = 'Review an assistant proposal'

    proposal_id = fields.Many2one('jakh.assistant.proposal', required=True, readonly=True, ondelete='cascade')
    kind = fields.Selection(related='proposal_id.kind')
    summary = fields.Text(related='proposal_id.summary')
    record_name = fields.Char(related='proposal_id.record_name')
    change_text = fields.Text(related='proposal_id.change_text')
    recipient_ids = fields.Many2many('res.partner', string='Recipients')
    body = fields.Text(string='Message')
    attachment_text = fields.Text(string='Attachments', readonly=True)
    link_text = fields.Text(string='Links', readonly=True)

    @api.model
    def _open_for(self, proposal):
        proposal._check_decider()
        payload = proposal.payload_json or {}
        review = self.create({
            'proposal_id': proposal.id,
            'recipient_ids': [(6, 0, [item['id'] for item in payload.get('recipients') or []])],
            'body': payload.get('body') or payload.get('summary') or '',
            'attachment_text': '\n'.join(item.get('name') or '' for item in payload.get('attachments') or []),
            'link_text': '\n'.join(payload.get('links') or []),
        })
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': review.id,
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._('Review the proposal')}

    def action_approve(self):
        self.ensure_one()
        if self.kind == 'send_outside':
            return self.proposal_id.action_approve(recipient_ids=self.recipient_ids.ids, body=self.body or '')
        return self.proposal_id.action_approve()

    def action_reject(self):
        self.ensure_one()
        return self.proposal_id.action_reject()
