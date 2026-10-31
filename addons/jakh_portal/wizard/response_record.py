"""Record an answer the Engineer sent by letter or email, so the register stays complete.

A document controller attaches the scanned letter (required), its reference and the date it was
received. The answer goes through the same checks and append-only store as one given in the
portal and is flagged "recorded by the contractor"; it is never presented as signed by the party.
The register dates the answer from the day the letter was received, which cannot be in the future
or before the item was sent. An answer recorded while an administrator views as a designation is
flagged as made in View as.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools.mimetypes import guess_mimetype
from odoo.tools.misc import clean_context
from odoo.addons.jakh_operations.models.procurement import require_role

from ..models.parties import CONSULTANT_ROLES
from ..models.portal import REVIEW_CODES
from ..models.registers import DOCUMENT_CONTROL

LETTER_TYPES = ('application/pdf', 'image/jpeg', 'image/png', 'image/webp', 'image/gif')
DECISIONS = {'answer': 'answered', 'review': 'coded', 'comment': 'commented'}


class ResponseRecord(models.TransientModel):
    _name = 'jakh.response.record'
    _description = 'Record a response received by letter'

    res_model = fields.Selection([('jakh.rfi', 'RFI'), ('jakh.submittal', 'Submittal'), ('jakh.assurance.case', 'NCR')],
                                 string='Register', required=True, readonly=True)
    res_id = fields.Integer(string='Record ID', required=True, readonly=True)
    project_id = fields.Many2one('project.project', compute='_compute_project')
    party_id = fields.Many2one('jakh.project.party', string='From', required=True,
                               domain="[('project_id', '=', project_id), ('state', '=', 'active'), ('role', 'in', ('engineer', 'sub_consultant'))]")
    kind = fields.Selection([('answer', 'Official RFI answer'), ('review', 'Submittal review code'),
                             ('verification', 'NCR verification'), ('comment', 'Comment')], required=True)
    review_code = fields.Selection(REVIEW_CODES)
    verification = fields.Selection([('verified', 'Verified'), ('not_accepted', 'Not accepted')])
    comment = fields.Text(string='Answer or comment, as written in the letter')
    source_reference = fields.Char(string='Letter reference', required=True)
    received_date = fields.Date(string='Received on', required=True, default=fields.Date.context_today)
    letter = fields.Binary(string='Scanned letter', required=True, attachment=False)
    letter_name = fields.Char()

    @api.depends('res_model', 'res_id')
    def _compute_project(self):
        for wizard in self:
            target = wizard._target()
            wizard.project_id = target.project_id if target else False

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        model, record = values.get('res_model'), values.get('res_id')
        if model in ('jakh.rfi', 'jakh.submittal', 'jakh.assurance.case') and record and 'party_id' in fields_list:
            target = self.env[model].browse(record).exists()
            values['party_id'] = target.project_id._jakh_engineer().id if target else False
            values['kind'] = {'jakh.rfi': 'answer', 'jakh.submittal': 'review', 'jakh.assurance.case': 'verification'}[model]
        return values

    def _target(self):
        self.ensure_one()
        if self.res_model not in ('jakh.rfi', 'jakh.submittal', 'jakh.assurance.case') or not self.res_id:
            return False
        return self.env[self.res_model].browse(self.res_id).exists()

    @staticmethod
    def _in_view_as():
        """An administrator is viewing as a demonstration designation (jakh_branding's View as)."""
        try:
            return bool(request and request.session.get('jakh_view_as'))
        except RuntimeError:  # no request bound to this thread (cron, shell)
            return False

    def _check_received_date(self, target):
        sent = target.verification_requested_at if target._name == 'jakh.assurance.case' else target.submitted_at
        if self.received_date > fields.Date.context_today(self):
            raise UserError(_('The letter cannot be received in the future.'))
        if sent and self.received_date < fields.Date.context_today(self, sent):
            raise UserError(_('The letter cannot be received before the item was sent to the Engineer.'))

    def action_apply(self):
        self.ensure_one()
        self = self.with_context(clean_context(self.env.context))
        require_role(self.env, DOCUMENT_CONTROL)
        target = self._target()
        if not target:
            raise UserError(_('The record no longer exists.'))
        target.check_access('read')
        if self.party_id.role not in CONSULTANT_ROLES or self.party_id.project_id != target.project_id:
            raise UserError(_('Choose the Engineer or a sub-consultant of this project.'))
        data = self.letter.content if self.letter else b''
        mimetype = guess_mimetype(data) if data else ''
        if mimetype not in LETTER_TYPES:
            raise UserError(_('Attach the scanned letter as a PDF or an image.'))
        decision = self.verification if self.kind == 'verification' else DECISIONS.get(self.kind)
        if not decision:
            raise UserError(_('Choose whether the Engineer verified the correction.'))
        self._check_received_date(target)
        self.env['jakh.client.response']._jakh_respond(
            target.sudo(), self.kind, decision, self.comment, party=self.party_id.sudo(),
            review_code=self.review_code if self.kind == 'review' else False, view_as=self._in_view_as(),
            letter={'name': self.letter_name or _('Letter %s', self.source_reference), 'data': data, 'mimetype': mimetype,
                    'reference': self.source_reference.strip(), 'received': self.received_date})
        return {'type': 'ir.actions.act_window_close'}
