"""Client, consultant and subcontractor portal records.

Portal users never get access to the internal models: the controllers check a live project
membership (or, for subcontractors, the purchase order's company) and read with sudo through
explicit field lists. What portal users send back is kept in two append-only models of this addon,
audit-logged, and never changes an internal approval:

- jakh.client.response is the one store of external answers: a client's acknowledgement or
  decision beside a certificate or variation, the Engineer's official RFI answer or submittal code,
  a co-review comment, or an NCR verification. A document controller may record one received by
  letter, with the scanned letter, and it is flagged as recorded by the contractor.
- jakh.subcontract.application is a subcontractor's payment application, reviewed by the QS, who
  turns it into the normal service entry.

Every answer schedules an activity for the person who acts on it and posts an internal note, both
in the language of the contractor's staff, not the external party's; the external text is escaped,
never rendered as HTML.
"""
from odoo import _, api, Command, fields, models, tools
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.jakh_operations.models.procurement import refuse_read_only
from .parties import RESPONDING_OWNER_ROLES

REVIEWERS = ('jakh_core.group_manager', 'jakh_core.group_commercial', 'jakh_core.group_project_manager')
# The register a response belongs to, by model.
TARGET_FIELDS = {'jakh.payment.certificate': 'certificate_id', 'jakh.project.variation': 'variation_id',
                 'jakh.rfi': 'rfi_id', 'jakh.submittal': 'submittal_id', 'jakh.assurance.case': 'case_id'}
KINDS = [('decision', 'Client decision'), ('answer', 'Official answer'), ('review', 'Review with a code'),
         ('comment', 'Comment'), ('verification', 'NCR verification')]
DECISIONS = [('acknowledged', 'Acknowledged'), ('disputed', 'Disputed'), ('approved', 'Approved'), ('rejected', 'Rejected'),
             ('answered', 'Answered'), ('coded', 'Reviewed'), ('commented', 'Commented'),
             ('verified', 'Verified'), ('not_accepted', 'Not accepted')]
REVIEW_CODES = [('A', 'A: approved, no objection'), ('B', 'B: approved as noted, no resubmission'),
                ('C', 'C: revise and resubmit'), ('D', 'D: rejected'), ('R', 'R: for record only')]
COMMENT_LIMIT = 4000


def portal_partner(env):
    """The commercial partner a portal user acts for."""
    return env.user.partner_id.commercial_partner_id


def follow_up(record, user, summary, note=''):
    """An internal to-do for the person who acts on what the portal recorded. ``note`` is HTML:
    callers pass external text through tools.plaintext2html first."""
    if user and user.active and not user.share:
        record.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=summary[:250], note=note)


def internal_env(record, user=None):
    """The record's environment in the language of the contractor's person who reads the note.

    A portal request runs in the external party's language; the activity and the internal note
    are read by the project team, so they use that person's language (else the company's).
    """
    user = user or record._jakh_project().user_id
    lang = (user.lang if user and not user.share else False) or record.company_id.partner_id.lang or 'en_US'
    return record.with_context(lang=lang).env


class ClientResponse(models.Model):
    _name = 'jakh.client.response'
    _description = 'Client and consultant response'
    _order = 'id desc'
    _rec_names_search = ['partner_id', 'comment']

    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True)
    project_id = fields.Many2one('project.project', readonly=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Party company', required=True, readonly=True, index=True)
    user_id = fields.Many2one('res.users', string='Responded by', required=True, readonly=True)
    party_id = fields.Many2one('jakh.project.party', readonly=True, index=True)
    member_id = fields.Many2one('jakh.project.party.member', string='Portal contact', readonly=True)
    certificate_id = fields.Many2one('jakh.payment.certificate', readonly=True, index=True, ondelete='cascade')
    variation_id = fields.Many2one('jakh.project.variation', readonly=True, index=True, ondelete='cascade')
    rfi_id = fields.Many2one('jakh.rfi', string='RFI', readonly=True, index=True, ondelete='cascade')
    submittal_id = fields.Many2one('jakh.submittal', readonly=True, index=True, ondelete='cascade')
    case_id = fields.Many2one('jakh.assurance.case', string='NCR', readonly=True, index=True, ondelete='cascade')
    kind = fields.Selection(KINDS, required=True, default='decision', readonly=True)
    decision = fields.Selection(DECISIONS, required=True, readonly=True)
    review_code = fields.Selection(REVIEW_CODES, readonly=True)
    comment = fields.Text(readonly=True)
    attachment_ids = fields.Many2many('ir.attachment', 'jakh_client_response_attachment_rel', 'response_id', 'attachment_id',
                                      string='Files', readonly=True)
    recorded_on_behalf = fields.Boolean(string='Recorded by the contractor', readonly=True,
                                        help='Received by letter or email and recorded by a document controller.')
    source_reference = fields.Char(string='Letter reference', readonly=True)
    received_date = fields.Date(string='Letter received', readonly=True)
    letter_id = fields.Many2one('ir.attachment', string='Scanned letter', readonly=True)
    recorded_in_view_as = fields.Boolean(string='Recorded in a View as session', readonly=True,
                                         help='Made by an administrator viewing a demonstration persona, not by the party.')

    _one_answer = models.UniqueIndex("(rfi_id) WHERE kind = 'answer'")
    _one_review = models.UniqueIndex("(submittal_id) WHERE kind = 'review'")
    _one_certificate_decision = models.UniqueIndex("(certificate_id) WHERE kind = 'decision' AND certificate_id IS NOT NULL")
    _one_variation_decision = models.UniqueIndex("(variation_id) WHERE kind = 'decision' AND variation_id IS NOT NULL")

    @api.depends('kind', 'decision', 'partner_id')
    def _compute_display_name(self):
        decisions = dict(self._fields['decision']._description_selection(self.env))
        for response in self:
            response.display_name = '%s · %s' % (response.partner_id.name or '', decisions.get(response.decision, ''))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_('Responses are recorded from the portal, or on behalf with the scanned letter.'))
        records = super().create(vals_list)
        for record in records:
            target = record._target()
            operation = 'portal.client_' + record.decision if record.kind == 'decision' else 'portal.' + record.kind
            self.env['jakh.audit.event'].sudo()._append(record.company_id, operation, target, {
                'partner_id': record.partner_id.id, 'user_id': record.user_id.id, 'response_id': record.id,
                'on_behalf': record.recorded_on_behalf, 'view_as': record.recorded_in_view_as,
                'code': record.review_code or False})
            env = internal_env(target)
            decisions = dict(self._fields['decision']._description_selection(env))
            # A plain-text body: the external comment is escaped, never rendered as HTML.
            target.sudo().message_post(body=env._('%(partner)s: %(decision)s. %(comment)s', partner=record.partner_id.name,
                                                  decision=decisions[record.decision], comment=record.comment or ''))
        return records

    def write(self, vals):
        raise AccessError(_('Responses cannot be changed.'))

    def unlink(self):
        raise AccessError(_('Responses cannot be deleted.'))

    def _target(self):
        self.ensure_one()
        return self.certificate_id or self.variation_id or self.rfi_id or self.submittal_id or self.case_id

    @api.model
    def _jakh_respond(self, target, kind, decision, comment='', member=None, party=None, review_code=False,
                      uploads=(), letter=None, view_as=False):
        """The one way an external answer reaches a register.

        The target checks who may answer what, the answer is stored append-only, then the target
        applies it (an RFI becomes answered, a submittal coded) and tells its owner. ``uploads`` are
        (name, bytes, mimetype) already checked by the caller; ``letter`` is a dict with the scanned
        letter, its reference and received date when a document controller records it on behalf.
        """
        target.ensure_one()
        member = member or self.env['jakh.project.party.member']
        party = party or member.party_id
        comment = (comment or '').strip()[:COMMENT_LIMIT]
        target._jakh_check_response(kind, decision, comment, party, member, review_code)
        Attachment = self.env['ir.attachment'].sudo()
        files = Attachment
        for name, data, mimetype in uploads:
            files |= Attachment.create({'name': name, 'raw': data, 'mimetype': mimetype, 'public': False,
                                        'res_model': self._name, 'res_id': 0})
        scan = Attachment
        if letter:
            scan = Attachment.create({'name': letter['name'], 'raw': letter['data'], 'mimetype': letter['mimetype'],
                                      'public': False, 'res_model': self._name, 'res_id': 0})
        values = {'company_id': target.company_id.id, 'project_id': target._jakh_project().id,
                  'partner_id': party.partner_id.id, 'user_id': self.env.uid, 'party_id': party.id, 'member_id': member.id,
                  TARGET_FIELDS[target._name]: target.id, 'kind': kind, 'decision': decision,
                  'review_code': review_code or False, 'comment': comment,
                  'attachment_ids': [Command.set(files.ids)], 'recorded_in_view_as': bool(view_as)}
        if letter:
            values.update({'recorded_on_behalf': True, 'source_reference': letter['reference'],
                           'received_date': letter['received'], 'letter_id': scan.id})
        response = self.sudo().create(values)
        (files | scan).write({'res_id': response.id})
        target.sudo()._jakh_after_response(response)
        return response


class SubcontractApplication(models.Model):
    _name = 'jakh.subcontract.application'
    _description = 'Subcontractor payment application'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(required=True, readonly=True, default=lambda self: _('Payment application'))
    agreement_id = fields.Many2one('jakh.subcontract.finance.agreement', required=True, readonly=True, index=True, ondelete='restrict')
    partner_id = fields.Many2one(related='agreement_id.partner_id', store=True, index=True)
    project_id = fields.Many2one(related='agreement_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='agreement_id.company_id', store=True, index=True)
    period_start = fields.Date(required=True, readonly=True)
    period_end = fields.Date(required=True, readonly=True)
    line_ids = fields.One2many('jakh.subcontract.application.line', 'application_id', readonly=True)
    comment = fields.Text(readonly=True)
    attachment_ids = fields.Many2many('ir.attachment', 'jakh_subcontract_application_attachment_rel', 'application_id',
                                      'attachment_id', string='Supporting documents', readonly=True)
    submitted_by = fields.Many2one('res.users', readonly=True)
    state = fields.Selection([('submitted', 'Submitted'), ('accepted', 'Accepted'), ('rejected', 'Rejected')],
                             default='submitted', required=True, readonly=True, tracking=True, string='Status')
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
            follow_up(record, record.project_id.user_id,
                      _('%(partner)s applied for payment: review %(application)s',
                        partner=record.partner_id.name, application=record.name))
            record.message_post(body=_('%(partner)s submitted this application from the subcontractor portal. %(comment)s',
                                       partner=record.partner_id.name, comment=record.comment or ''))
        return records

    def _require_reviewer(self):
        if not any(self.env.user.has_group(group) for group in REVIEWERS):
            raise AccessError(_('A QS, commercial manager or project manager reviews payment applications.'))

    def action_accept(self):
        """Turn the claimed quantities into draft service entries, in the reviewer's name.

        The reviewer's own rights to orders and service entries do not matter here: a quantity surveyor and a project
        manager are asked to review the application, and until January 2027 accepting it stopped with an access error for
        both. What is written comes only from the application, and the entries stay drafts that others submit and approve.
        """
        self.ensure_one()
        self._require_reviewer()
        refuse_read_only(self.env)
        self.check_access('write')
        if self.state != 'submitted':
            raise UserError(_('Only a submitted application can be accepted.'))
        entries = self.env['jakh.subcontract.service.entry'].sudo()
        for line in self.sudo().line_ids.filtered(lambda row: row.claimed_quantity > 0):
            entries |= entries.create({
                'name': _('%(application)s — %(item)s', application=self.name, item=line.purchase_line_id.name),
                'purchase_line_id': line.purchase_line_id.id, 'quantity': line.claimed_quantity,
                'service_date': self.period_end,
                'notes': _('From the subcontractor payment application for %(start)s to %(end)s.',
                           start=self.period_start, end=self.period_end)})
        self.sudo().write({'state': 'accepted', 'service_entry_ids': [Command.set(entries.ids)]})
        self.env['jakh.audit.event'].sudo()._append(self.company_id, 'portal.application_accepted', self, {'entries': entries.ids})
        if not entries.sudo(False).has_access('read'):
            # A quantity surveyor reviews the claim and does not open service entries: say what happened and stay here.
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
                'type': 'success', 'title': _('Application accepted'),
                'message': _('Draft service entries made: %s. The project manager checks and submits them.', len(entries)),
                'next': {'type': 'ir.actions.act_window_close'}}}
        return {'type': 'ir.actions.act_window', 'res_model': entries._name, 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')],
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
    claimed_quantity = fields.Float(string='Claimed this period', readonly=True, digits=(16, 6), min_display_digits=2)


class SiteDiary(models.Model):
    _inherit = 'jakh.site.diary'

    share_with_client = fields.Boolean(string='Share photos in the portals',
                                       help='Approved diaries marked here show their photos to the project\'s portal contacts '
                                            '(the Employer and the Engineer).')


class PaymentCertificate(models.Model):
    _inherit = 'jakh.payment.certificate'

    client_response_ids = fields.One2many('jakh.client.response', 'certificate_id', string='Client responses')

    def _jakh_project(self):
        return self.contract_id.project_id

    def _jakh_check_response(self, kind, decision, comment, party, member, review_code=False):
        """One acknowledgement or dispute per certificate, from the Employer side, once finance approved it,
        by a contact who sees the figures it answers on."""
        self.ensure_one()
        if (kind != 'decision' or decision not in ('acknowledged', 'disputed') or party.role not in RESPONDING_OWNER_ROLES
                or party.project_id != self._jakh_project() or party.state != 'active'):
            raise AccessError(_('This party cannot answer this certificate.'))
        if member and not (member._jakh_can('money', 'reviewer') and member._jakh_amounts()):
            raise AccessError(_('This portal contact can read but not answer.'))
        if self.state not in ('approved', 'invoiced') or self.client_response_ids:
            raise UserError(_('This certificate cannot be answered now.'))
        if decision == 'disputed' and not comment:
            raise UserError(_('Explain the dispute.'))

    def _jakh_after_response(self, response):
        if response.decision == 'disputed':
            manager = self.contract_id.project_id.user_id
            env = internal_env(self, manager)
            follow_up(self, manager, env._('%(partner)s disputed %(certificate)s', partner=response.partner_id.name, certificate=self.name),
                      tools.plaintext2html(response.comment or ''))


class Variation(models.Model):
    _inherit = 'jakh.project.variation'

    client_response_ids = fields.One2many('jakh.client.response', 'variation_id', string='Client responses')

    def _jakh_project(self):
        return self.project_id

    def _jakh_check_response(self, kind, decision, comment, party, member, review_code=False):
        """The client's answer to a priced owner variation: advisory, stored beside it."""
        self.ensure_one()
        if (kind != 'decision' or decision not in ('approved', 'rejected') or party.role not in RESPONDING_OWNER_ROLES
                or party.project_id != self.project_id or party.state != 'active'):
            raise AccessError(_('This party cannot answer this variation.'))
        if member and not (member._jakh_can('money', 'reviewer') and member._jakh_amounts()):
            raise AccessError(_('This portal contact can read but not answer.'))
        if self.state != 'priced' or self.client_response_ids:
            raise UserError(_('This variation cannot be answered now.'))
        if decision == 'rejected' and not comment:
            raise UserError(_('Give the reason for rejecting.'))

    def _jakh_after_response(self, response):
        if response.decision == 'rejected':
            manager = self.project_id.user_id
            env = internal_env(self, manager)
            follow_up(self, manager, env._('%(partner)s rejected %(variation)s', partner=response.partner_id.name, variation=self.name),
                      tools.plaintext2html(response.comment or ''))


class ChangeEvent(models.Model):
    _inherit = 'jakh.change.event'

    share_with_parties = fields.Boolean(string='Show in the portals', tracking=True,
                                        help='The Employer and the Engineer see its number, title, basis, time asked and '
                                             'status in this register. Values, costs and margins are never shown.')


class Project(models.Model):
    _inherit = 'project.project'

    # Construction projects are shared through JAKH memberships, not Odoo's project sharing.
    privacy_visibility = fields.Selection(default='employees')
    jakh_party_ids = fields.One2many('jakh.project.party', 'project_id', string='Project parties')
    jakh_rfi_days = fields.Integer(string='RFI answer period (days)', default=7,
                                   help='Practice default, confirm against the contract. Calendar days.')
    jakh_submittal_days = fields.Integer(string='Submittal review period (days)', default=14,
                                         help='Practice default, confirm against the contract. Calendar days.')
    jakh_ncr_days = fields.Integer(string='NCR verification period (days)', default=7,
                                   help='Practice default, confirm against the contract. Calendar days.')

    @api.constrains('jakh_rfi_days', 'jakh_submittal_days', 'jakh_ncr_days')
    def _check_jakh_periods(self):
        for project in self:
            if min(project.jakh_rfi_days, project.jakh_submittal_days, project.jakh_ncr_days) < 0:
                raise ValidationError(_('Answer periods cannot be negative.'))

    def _jakh_construction(self):
        """Construction projects: a WBS, a location, a contract or a project party. Odoo's own project
        sharing (/my/projects, /my/tasks) ignores memberships and revocations, so they never use it."""
        self.ensure_one()
        project = self.sudo().with_context(active_test=False)
        return bool(project.jakh_wbs_ids or project.jakh_location_ids or project.jakh_party_ids
                    or self.env['jakh.project.contract'].sudo().search_count([('project_id', '=', self.id)], limit=1))

    def write(self, values):
        if values.get('privacy_visibility') in ('portal', 'invited_users') and any(
                project._jakh_construction() for project in self):
            raise UserError(_('Construction projects are shared with the Employer and the Engineer through Project parties, '
                              'not through standard project sharing.'))
        return super().write(values)

    def _jakh_engineer(self):
        """The active Engineer party of this project (the first one, when contracts appoint several)."""
        self.ensure_one()
        return self.env['jakh.project.party'].sudo().search([('project_id', '=', self.id), ('role', '=', 'engineer'),
                                                             ('state', '=', 'active')], limit=1)


class Report(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_portal.client_certificate_document'}
