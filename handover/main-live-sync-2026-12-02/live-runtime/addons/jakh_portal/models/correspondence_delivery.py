"""Portal delivery of controlled transmittals and organization acknowledgements."""

from jakh_erp import Command, api, fields, models
from jakh_erp.exceptions import AccessError, ValidationError


class CorrespondenceDelivery(models.Model):
    _inherit = 'jakh.project.correspondence'

    published_at = fields.Datetime(string='Published to portal', readonly=True, copy=False, index=True)
    portal_file_ids = fields.Many2many('ir.attachment', 'jakh_transmittal_portal_file_rel',
                                       readonly=True, copy=False)
    acknowledgement_ids = fields.One2many('jakh.transmittal.ack', 'correspondence_id', readonly=True)
    portal_ack_count = fields.Integer(string='Acknowledged parties', compute='_compute_portal_ack_count')

    @api.depends('acknowledgement_ids')
    def _compute_portal_ack_count(self):
        for record in self:
            record.portal_ack_count = len(record.acknowledgement_ids)

    def action_publish_transmittal(self):
        self.ensure_one()
        self._lock()
        self._check_approval_ready()
        if self.state != 'draft' or self.kind != 'transmittal' or self.direction != 'outgoing':
            raise ValidationError(self.env._('Select a draft outgoing transmittal.'))
        self._check_record_scope()
        if (not self.recipient_ids or self.recipient_ids & self.cc_party_ids
                or any(party.state != 'active' for party in self.recipient_ids | self.cc_party_ids)):
            raise ValidationError(self.env._('Select active project parties and use either To or Cc for each party.'))
        if self.due_date and not self.responsible_id:
            raise ValidationError(self.env._('Assign an action owner when a response is due.'))
        if not self.revision_ids or any(row.state not in ('submitted', 'approved') for row in self.revision_ids):
            raise ValidationError(self.env._('Select submitted or approved document revisions.'))
        if len(self.revision_ids) != len(self.revision_ids.document_id):
            raise ValidationError(self.env._('Select only one revision of each document per transmittal.'))
        files = self.env['ir.attachment'].search([
            ('res_model', '=', 'jakh.document.revision'), ('res_id', 'in', self.revision_ids.ids),
            ('type', '=', 'binary'), ('url', '=', False), ('public', '=', False), ('file_size', '>', 0),
        ])
        if set(files.mapped('res_id')) != set(self.revision_ids.ids):
            raise ValidationError(self.env._('Every transmitted revision needs a controlled file.'))
        # Changes to a submitted revision's files are blocked by the existing attachment lock.
        now = fields.Datetime.now()
        values = self._registration_stamp()
        self._write_correspondence_system({
            **values, 'published_at': now, 'sent_received_at': now, 'channel': 'portal',
            'source_reference': values['number'], 'portal_file_ids': [Command.set(files.ids)],
        })
        self.env['jakh.audit.event']._append(self.company_id, 'transmittal.published', self, {
            'number': self.number, 'to': self.recipient_ids.ids, 'cc': self.cc_party_ids.ids,
            'revisions': self.revision_ids.ids,
        })
        return True

    def _acknowledge_transmittal(self):
        self.ensure_one()
        # Public routes resolve live memberships, then repeat the check here after locking.
        self = self.sudo()
        self._lock()
        member = self.env['jakh.project.party.member']._jakh_live(project=self.project_id)
        if (self.kind != 'transmittal' or not self.published_at or len(member) != 1
                or member.party_id not in self.recipient_ids
                or member._jakh_level() not in ('reviewer', 'signatory')):
            raise AccessError(self.env._('This contact cannot acknowledge this transmittal.'))
        existing = self.acknowledgement_ids.filtered(lambda row: row.party_id == member.party_id)
        if existing:
            return existing
        acknowledgement = self.env['jakh.transmittal.ack'].create({
            'correspondence_id': self.id, 'party_id': member.party_id.id, 'member_id': member.id,
            'contact_id': member.user_id.id, 'acknowledged_at': fields.Datetime.now(),
        })
        self.env['jakh.audit.event']._append(self.company_id, 'transmittal.acknowledged', self, {
            'party_id': member.party_id.id, 'member_id': member.id,
        })
        return acknowledgement


class TransmittalAcknowledgement(models.Model):
    _name = 'jakh.transmittal.ack'
    _description = 'Transmittal Acknowledgement'
    _order = 'acknowledged_at, id'

    correspondence_id = fields.Many2one('jakh.project.correspondence', required=True, ondelete='restrict', index=True)
    party_id = fields.Many2one('jakh.project.party', required=True, ondelete='restrict')
    member_id = fields.Many2one('jakh.project.party.member', required=True, ondelete='restrict')
    contact_id = fields.Many2one('res.users', string='Acknowledged by', required=True, ondelete='restrict')
    acknowledged_at = fields.Datetime(required=True)

    _party_once = models.Constraint('UNIQUE(correspondence_id, party_id)',
                                     'This party has already acknowledged the transmittal.')
