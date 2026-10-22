"""Client and subcontractor portal records.

Portal users never get access to the internal models: the controllers check
that a record belongs to the user's company (commercial partner) and read it
with sudo through explicit field lists. What portal users send back is kept
in two append-only models of this addon, audit-logged, and never changes an
internal approval: a client's acknowledgement or approval is recorded beside
the certificate or variation, and a subcontractor's payment application is
reviewed by the QS, who turns it into the normal service entry.
"""
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

REVIEWERS = ('jakh_core.group_manager', 'jakh_core.group_commercial', 'jakh_core.group_project_manager')


def portal_partner(env):
    """The commercial partner a portal user acts for."""
    return env.user.partner_id.commercial_partner_id


class ClientResponse(models.Model):
    _name = 'jakh.client.response'
    _description = 'Client portal response'
    _order = 'id desc'

    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Client', required=True, readonly=True, index=True)
    user_id = fields.Many2one('res.users', string='Responded by', required=True, readonly=True)
    certificate_id = fields.Many2one('jakh.payment.certificate', readonly=True, index=True, ondelete='cascade')
    variation_id = fields.Many2one('jakh.project.variation', readonly=True, index=True, ondelete='cascade')
    decision = fields.Selection([('acknowledged', 'Acknowledged'), ('disputed', 'Disputed'),
                                 ('approved', 'Approved'), ('rejected', 'Rejected')], required=True, readonly=True)
    comment = fields.Text(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_('Client responses are recorded from the client portal only.'))
        records = super().create(vals_list)
        for record in records:
            target = record.certificate_id or record.variation_id
            self.env['jakh.audit.event'].sudo()._append(record.company_id, 'portal.client_' + record.decision, target,
                                                        {'partner_id': record.partner_id.id, 'user_id': record.user_id.id})
            target.sudo().message_post(body=_('Client %(partner)s: %(decision)s. %(comment)s', partner=record.partner_id.name,
                                              decision=dict(self._fields['decision'].selection)[record.decision],
                                              comment=record.comment or ''))
        return records

    def write(self, vals):
        raise AccessError(_('Client responses cannot be changed.'))

    def unlink(self):
        raise AccessError(_('Client responses cannot be deleted.'))


class SubcontractApplication(models.Model):
    _name = 'jakh.subcontract.application'
    _description = 'Subcontractor payment application'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char(required=True, readonly=True, default=lambda self: _('Payment application'))
    agreement_id = fields.Many2one('jakh.subcontract.finance.agreement', required=True, readonly=True, index=True, ondelete='restrict')
    partner_id = fields.Many2one(related='agreement_id.partner_id', store=True, index=True)
    project_id = fields.Many2one(related='agreement_id.project_id', store=True)
    company_id = fields.Many2one(related='agreement_id.company_id', store=True, index=True)
    period_start = fields.Date(required=True, readonly=True)
    period_end = fields.Date(required=True, readonly=True)
    line_ids = fields.One2many('jakh.subcontract.application.line', 'application_id', readonly=True)
    comment = fields.Text(readonly=True)
    attachment_ids = fields.Many2many('ir.attachment', 'jakh_subcontract_application_attachment_rel', 'application_id',
                                      'attachment_id', string='Supporting documents', readonly=True)
    submitted_by = fields.Many2one('res.users', readonly=True)
    state = fields.Selection([('submitted', 'Submitted'), ('accepted', 'Accepted'), ('rejected', 'Rejected')],
                             default='submitted', required=True, readonly=True, tracking=True)
    service_entry_ids = fields.Many2many('jakh.subcontract.service.entry', string='Service entries', readonly=True)
    review_note = fields.Text(string='Review note')

    @api.constrains('period_start', 'period_end')
    def _check_period(self):
        for row in self:
            if row.period_end < row.period_start:
                raise ValidationError(_('The period must end after it starts.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_('Payment applications are submitted from the subcontractor portal.'))
        records = super().create(vals_list)
        for record in records:
            record.name = _('Payment application %s', record.id)
            self.env['jakh.audit.event'].sudo()._append(record.company_id, 'portal.application_submitted', record,
                                                        {'partner_id': record.partner_id.id, 'lines': len(record.line_ids)})
        return records

    def _require_reviewer(self):
        if not any(self.env.user.has_group(group) for group in REVIEWERS):
            raise AccessError(_('A QS, commercial manager or project manager reviews payment applications.'))

    def action_accept(self):
        """Turn the claimed quantities into draft service entries, created as the reviewer."""
        self.ensure_one()
        self._require_reviewer()
        if self.state != 'submitted':
            raise UserError(_('Only a submitted application can be accepted.'))
        entries = self.env['jakh.subcontract.service.entry']
        for line in self.line_ids.filtered(lambda row: row.claimed_quantity > 0):
            entries |= entries.create({
                'name': _('%(application)s — %(item)s', application=self.name, item=line.purchase_line_id.name),
                'purchase_line_id': line.purchase_line_id.id, 'quantity': line.claimed_quantity,
                'service_date': self.period_end,
                'notes': _('From the subcontractor payment application for %(start)s to %(end)s.',
                           start=self.period_start, end=self.period_end)})
        self.sudo().write({'state': 'accepted', 'service_entry_ids': [Command.set(entries.ids)]})
        self.env['jakh.audit.event']._append(self.company_id, 'portal.application_accepted', self, {'entries': entries.ids})
        return {'type': 'ir.actions.act_window', 'res_model': entries._name, 'view_mode': 'list,form',
                'domain': [('id', 'in', entries.ids)], 'name': _('Service entries')}

    def action_reject(self):
        self.ensure_one()
        self._require_reviewer()
        if self.state != 'submitted' or not self.review_note:
            raise UserError(_('Write a review note for the subcontractor before rejecting.'))
        self.sudo().write({'state': 'rejected'})
        self.env['jakh.audit.event']._append(self.company_id, 'portal.application_rejected', self, {})
        return True


class SubcontractApplicationLine(models.Model):
    _name = 'jakh.subcontract.application.line'
    _description = 'Subcontractor payment application line'

    application_id = fields.Many2one('jakh.subcontract.application', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='application_id.company_id', store=True)
    purchase_line_id = fields.Many2one('purchase.order.line', string='Order line', required=True, readonly=True)
    claimed_quantity = fields.Float(string='Claimed this period', readonly=True, digits=(16, 6))


class SiteDiary(models.Model):
    _inherit = 'jakh.site.diary'

    share_with_client = fields.Boolean(string='Share photos with the client',
                                       help='Approved diaries marked here show their photos in the client portal.')


class PaymentCertificate(models.Model):
    _inherit = 'jakh.payment.certificate'

    client_response_ids = fields.One2many('jakh.client.response', 'certificate_id', string='Client responses')


class Variation(models.Model):
    _inherit = 'jakh.project.variation'

    client_response_ids = fields.One2many('jakh.client.response', 'variation_id', string='Client responses')


class Report(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_portal.client_certificate_document'}
