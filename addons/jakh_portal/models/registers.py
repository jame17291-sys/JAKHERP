"""Contract administration registers shared with the Engineer: RFIs, submittals and NCR verification.

RFIs and submittals are internal records first: the contractor drafts them, numbers them on
submission (one gap-free ir.sequence per project and register) and puts the ball in the Engineer's
court with a due date from the project's default period (a practice default in calendar days, to
confirm against the contract). The Engineer answers in the portal, or a document controller records
an answer received by letter; either way the answer is an append-only jakh.client.response and the
register only moves its own state and court. The due date stays on the record after the answer, with
the days the answer came late, as evidence for delay claims.

Submittals wrap the controlled document revision (kinds submittal, method statement and ITP)
instead of copying it. While a submittal is with the Engineer, or coded but not yet applied, the
revision is decided only by the Engineer's code, which a document controller applies through a
dedicated, checked transition: the register's own reviewer cannot approve or reject it meanwhile.
A and B approve the revision, C and D reject it, R (for record only) leaves it to the contractor's
own review. A resubmission keeps the first number with an -Rnn suffix and must be a later revision of
the same document. NCRs stay jakh.assurance.case records: the Engineer's verification is a response
that asks the case's owner to act, and Quality closes the case through its usual independent check.
"""
from datetime import datetime, time, timedelta

from odoo import _, api, fields, models, tools
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_core.workflow import has_server_defaults, local_moment
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, require_role

from .parties import CONSULTANT_ROLES, OWNER_ROLES
from .portal import REVIEW_CODES, follow_up, internal_env

COURTS = [('contractor', 'Contractor'), ('engineer', 'Engineer'), ('none', 'Nobody')]
IMPACTS = [('none', 'None'), ('possible', 'Possible'), ('yes', 'Yes')]
EDITORS = ['group_manager', 'group_project_manager', 'group_technical', 'group_document_controller']
DOCUMENT_CONTROL = ['group_manager', 'group_document_controller']
# Codes after which the work may proceed and the submittal closes (B needs no resubmission).
CLOSING_CODES = ('A', 'B', 'R')
# Codes that approve the revision in the register. R takes it for record only: no approval.
APPROVING_CODES = ('A', 'B')
SUBMITTAL_KINDS = ('submittal', 'method', 'itp')
# A submittal whose revision only the Engineer's code may decide: with the Engineer, or coded and not yet applied.
LIVE_SUBMITTAL = [('state', 'in', ('submitted', 'reviewed')), ('code_applied', '=', False)]


class PortalItem(models.AbstractModel):
    """What RFIs and submittals share: number on submission, court, due date, files and responses."""
    _name = 'jakh.portal.item'
    _description = 'Item shared with the Engineer'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, index=True, default=lambda self: _('Draft'))
    subject = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one('project.project', required=True, index=True, ondelete='restrict', tracking=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    discipline_id = fields.Many2one('jakh.discipline', ondelete='restrict', tracking=True,
                                    help='Sub-consultants of this discipline see and comment on the item.')
    manager_id = fields.Many2one('res.users', string='Responsible', domain=[('share', '=', False)], tracking=True,
                                 default=lambda self: self.env.user, help='Gets an activity when the Engineer answers.')
    court = fields.Selection(COURTS, string='Ball in court', default='none', required=True, readonly=True, tracking=True)
    court_since = fields.Datetime(readonly=True, copy=False)
    submitted_at = fields.Datetime(readonly=True, copy=False)
    due_date = fields.Date(readonly=True, copy=False, tracking=True,
                           help="The project's default period (practice default, confirm against the contract), in calendar days. "
                                "Kept after the answer as evidence.")
    answered_days_late = fields.Integer(string='Answered days late', readonly=True, copy=False,
                                        help='How many days after the due date the Engineer answered (0 when on time).')
    days_late = fields.Integer(compute='_compute_days_late')
    is_overdue = fields.Boolean(compute='_compute_days_late', search='_search_overdue', string='Overdue')
    closing_note = fields.Text(tracking=True)
    first_opened = fields.Char(string='First opened in the portal by', compute='_compute_first_opened',
                               help='Who of the Engineer\'s side first opened the item in the portal, and when. Not a contractual delivery.')

    _server_fields = {'name', 'state', 'court', 'court_since', 'submitted_at', 'due_date', 'answered_days_late'}
    _locked_fields = {'subject', 'project_id', 'discipline_id'}

    @api.depends('due_date', 'court')
    def _compute_days_late(self):
        today = fields.Date.context_today(self)
        for row in self:
            late = (today - row.due_date).days if row.due_date and row.court == 'engineer' else 0
            row.days_late = max(late, 0)
            row.is_overdue = late > 0

    def _compute_first_opened(self):
        Event = self.env['jakh.audit.event'].sudo()
        for row in self:
            event = Event.search([('operation', '=', 'portal.first_opened'), ('resource_model', '=', row._name),
                                  ('resource_id', '=', row.id)], order='id', limit=1) if isinstance(row.id, int) else Event
            row.first_opened = '%s · %s' % (event.actor_id.name, local_moment(row.company_id, event.create_date)) if event else False

    @api.model
    def _search_overdue(self, operator, value):
        # Odoo 20 hands search methods ('in', {True}); older callers still pass ('=', True).
        values = value if hasattr(value, '__iter__') and not isinstance(value, str) else [value]
        positive = (True in values) == (operator in ('=', 'in'))
        domain = [('court', '=', 'engineer'), ('due_date', '<', fields.Date.context_today(self))]
        return domain if positive else ['!', '&', *domain]

    @api.constrains('discipline_id', 'project_id')
    def _check_discipline(self):
        for row in self:
            if row.discipline_id and row.discipline_id.company_id != row.company_id:
                raise ValidationError(_('The discipline must belong to the project\'s company.'))

    @api.model_create_multi
    def create(self, values_list):
        if (has_server_defaults(self.env, self._server_fields)
                or any(set(values) & self._server_fields for values in values_list)):
            raise AccessError(_('Numbers, states and courts are set by the register actions.'))
        require_role(self.env, EDITORS)
        return super().create(values_list)

    def write(self, values):
        if set(values) & self._server_fields:
            raise AccessError(_('Numbers, states and courts are set by the register actions.'))
        if set(values) & self._locked_fields and self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('A submitted item is locked. Void it and raise a new one if its content changes.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Only drafts can be deleted; void a submitted item instead.'))
        return super().unlink()

    def _jakh_project(self):
        return self.project_id

    def _jakh_move(self, **values):
        """The register's own state change: the caller's checks first, then the write and the audit."""
        self.check_access('write')
        result = super(PortalItem, self).write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, '%s.%s' % (row._name[5:], row.state), row,
                                                {'court': row.court, 'due_date': str(row.due_date or '')})
        return result

    def _jakh_number(self, code, prefix):
        """The next number of this project's gap-free sequence for the register; numbers are never reused.

        Each project counts its own RFIs and submittals, so the Engineer of one project sees no gaps
        left by another project of the same company.
        """
        self.ensure_one()
        Sequence = self.env['ir.sequence'].sudo()
        project = self.project_id
        # Serializes the first number of a project, when its sequence is created.
        self.env.cr.execute('SELECT id FROM project_project WHERE id = %s FOR UPDATE', [project.id])
        code = '%s.project.%s' % (code, project.id)
        sequence = Sequence.search([('code', '=', code), ('company_id', '=', self.company_id.id)], limit=1)
        if not sequence:
            sequence = Sequence.create({'name': '%s (%s)' % (prefix.strip('-'), project.name), 'code': code,
                                        'prefix': prefix, 'padding': 4, 'implementation': 'no_gap',
                                        'company_id': self.company_id.id})
        return sequence.next_by_id()

    def _jakh_send_to_engineer(self, code, prefix, days, name=None):
        now = fields.Datetime.now()
        values = {'court': 'engineer', 'court_since': now, 'submitted_at': now, 'state': 'submitted',
                  'due_date': fields.Date.context_today(self) + timedelta(days=days)}
        if not self.submitted_at:
            values['name'] = name or self._jakh_number(code, prefix)
        return self._jakh_move(**values)

    def _jakh_answered(self, response):
        """When the official answer reached the contractor, and how late it was.

        An answer recorded from a letter counts from the day the letter was received, not from
        the day it was typed in; one given in the portal counts from now.
        """
        now, day = fields.Datetime.now(), fields.Date.context_today(self)
        when = now
        if response.recorded_on_behalf and response.received_date and response.received_date < day:
            when = max(datetime.combine(response.received_date, time(12)), self.submitted_at or now)
            day = response.received_date
        late = (day - self.due_date).days if self.due_date else 0
        return when, max(late, 0)

    def _jakh_require_engineer(self):
        if not self.project_id._jakh_engineer():
            raise UserError(_('Appoint the Engineer on this project first (Contract administration, Project parties).'))

    def _jakh_visible_to(self, member):
        """Whether a portal member may see this item: same project, shared states, own discipline for sub-consultants."""
        self.ensure_one()
        if self.project_id != member.project_id or self.state in ('draft', 'void'):
            return False
        if member.role == 'sub_consultant':
            return bool(self.discipline_id) and self.discipline_id in member.discipline_ids
        return True

    def _jakh_check_consultant(self, party, member, tool):
        self.ensure_one()
        if party.project_id != self.project_id or party.state != 'active' or party.role not in CONSULTANT_ROLES:
            raise AccessError(_('Only the Engineer and its sub-consultants answer here.'))
        if member and (not member._jakh_can(tool, 'reviewer') or not self._jakh_visible_to(member)):
            raise AccessError(_('This portal contact can read but not answer.'))

    def action_record_response(self):
        self.ensure_one()
        require_role(self.env, DOCUMENT_CONTROL)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.response.record', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'name': _('Record a response received by letter'),
                'context': {'default_res_model': self._name, 'default_res_id': self.id}}


class Rfi(models.Model):
    _name = 'jakh.rfi'
    _description = 'Request for information'
    _inherit = ['jakh.portal.item', 'mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'

    question = fields.Text(required=True)
    proposed_solution = fields.Text(string="Contractor's proposal")
    spec_section = fields.Char(string='Specification or drawing reference')
    required_by = fields.Date(string='Answer needed by', help='When the work needs the answer; the contractual due date is separate.')
    cost_impact = fields.Selection(IMPACTS, required=True, default='none', tracking=True)
    time_impact = fields.Selection(IMPACTS, required=True, default='none', tracking=True)
    attachment_ids = fields.Many2many('ir.attachment', 'jakh_rfi_attachment_rel', 'rfi_id', 'attachment_id',
                                      string='Files sent with the RFI', help='PDF or images the Engineer sees with the question.')
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'With the Engineer'), ('answered', 'Answered'),
                              ('closed', 'Closed'), ('void', 'Void')], default='draft', required=True, readonly=True, tracking=True, string='Status')
    answer = fields.Text(string='Official answer', readonly=True, copy=False)
    answered_at = fields.Datetime(readonly=True, copy=False)
    change_event_id = fields.Many2one('jakh.change.event', readonly=True, copy=False)
    response_ids = fields.One2many('jakh.client.response', 'rfi_id', string='Responses', readonly=True)
    released_drawing_id = fields.Many2one(
        'jakh.document.revision', string='Approved construction drawing', copy=False, ondelete='restrict',
        domain="[('project_id', '=', project_id), ('document_id.kind', '=', 'drawing'), "
               "('state', '=', 'approved'), ('issued_for_construction', '=', True)]")
    transmittal_revision_id = fields.Many2one(
        'jakh.document.revision', string='Drawing transmittal', copy=False, ondelete='restrict',
        domain="[('project_id', '=', project_id), ('document_id.kind', '=', 'correspondence'), "
               "('state', '=', 'approved')]")
    release_diary_id = fields.Many2one(
        'jakh.site.diary', string='Site work release record', copy=False, ondelete='restrict',
        domain="[('project_id', '=', project_id), ('state', '=', 'approved')]")

    @api.constrains('project_id', 'released_drawing_id', 'transmittal_revision_id', 'release_diary_id')
    def _check_release_evidence(self):
        for row in self:
            drawing, transmittal = row.released_drawing_id, row.transmittal_revision_id
            diary = row.release_diary_id
            if (drawing or transmittal or diary) and row.state not in ('answered', 'closed'):
                raise ValidationError(_('Record the Engineer’s answer before linking work release evidence.'))
            if any(link.project_id != row.project_id for link in (drawing, transmittal, diary) if link):
                raise ValidationError(_('Work release evidence must belong to the RFI project.'))
            if drawing and (drawing.document_id.kind != 'drawing' or drawing.state != 'approved'
                            or not drawing.issued_for_construction):
                raise ValidationError(_('Select an approved drawing issued for construction.'))
            if transmittal and (not drawing or transmittal.document_id.kind != 'correspondence'
                                or transmittal.state != 'approved'):
                raise ValidationError(_('Link the approved drawing and its controlled transmittal.'))
            if diary and (not transmittal or diary.state != 'approved'):
                raise ValidationError(_('Link the drawing transmittal before selecting an approved site record.'))


    _server_fields = {'name', 'state', 'court', 'court_since', 'submitted_at', 'due_date', 'answered_days_late', 'answer',
                      'answered_at', 'change_event_id', 'response_ids'}
    _locked_fields = PortalItem._locked_fields | {'question', 'proposed_solution', 'spec_section', 'cost_impact',
                                                  'time_impact', 'attachment_ids'}

    @api.model_create_multi
    def create(self, values_list):
        records = super().create(values_list)
        # Files uploaded on the unsaved form belong to the RFI, so the attachment lock applies once it is sent.
        claim_photos(records, 'attachment_ids')
        return records

    def write(self, values):
        result = super().write(values)
        if 'attachment_ids' in values:
            claim_photos(self, 'attachment_ids')
        return result

    def action_submit(self):
        for rfi in self:
            lock_records(rfi)
            if rfi.state != 'draft' or not (rfi.question or '').strip():
                raise UserError(_('Submit a draft RFI with its question.'))
            rfi._jakh_require_engineer()
            rfi._jakh_send_to_engineer('jakh.rfi', 'RFI-', rfi.project_id.jakh_rfi_days or 7)
        return True

    def _jakh_impact(self):
        """Cost or time impact that is certain or possible (demo test 18 Dec 2026, item 9: an RFI with possible
        impact closed with no change event and no reason)."""
        return bool({'yes', 'possible'} & {self.cost_impact, self.time_impact})

    def action_raise_change_event(self):
        """An answer with cost or time impact becomes a change event (origin RFI, reference the number)."""
        self.ensure_one()
        lock_records(self)
        if self.state not in ('answered', 'closed') or not self._jakh_impact() or self.change_event_id:
            raise UserError(_('Raise a change event from an answered RFI with cost or time impact, once.'))
        event = self.env['jakh.change.event'].create({
            'title': self.subject, 'project_id': self.project_id.id, 'origin': 'rfi', 'reference': self.name,
            'description': _('%(question)s\n\nEngineer\'s answer: %(answer)s', question=self.question, answer=self.answer or '')})
        self._jakh_move(change_event_id=event.id)
        return form_action(event)

    def action_close(self):
        for rfi in self:
            lock_records(rfi)
            if rfi.state != 'answered':
                raise UserError(_('Close an answered RFI.'))
            if rfi._jakh_impact() and not rfi.change_event_id and not (rfi.closing_note or '').strip():
                raise UserError(_('This answer has cost or time impact: raise a change event or explain in the closing note why none is needed.'))
            rfi._jakh_move(state='closed', court='none', court_since=fields.Datetime.now())
        return True

    def action_void(self):
        for rfi in self:
            lock_records(rfi)
            if rfi.state not in ('draft', 'submitted') or not (rfi.closing_note or '').strip():
                raise UserError(_('Write the reason in the closing note, then void a draft or unanswered RFI.'))
            rfi._jakh_move(state='void', court='none', court_since=fields.Datetime.now())
        return True

    def _jakh_check_response(self, kind, decision, comment, party, member, review_code=False):
        self._jakh_check_consultant(party, member, 'rfi')
        if not comment:
            raise UserError(_('Write the answer or comment.'))
        if kind == 'answer':
            if party.role != 'engineer' or decision != 'answered' or self.state != 'submitted':
                raise UserError(_('The Engineer gives the official answer to an RFI waiting in its court.'))
            if self.response_ids.filtered(lambda response: response.kind == 'answer'):
                raise UserError(_('This RFI already has its official answer.'))
        elif kind != 'comment' or decision != 'commented' or self.state not in ('submitted', 'answered'):
            raise UserError(_('This RFI is not open for comments.'))

    def _jakh_after_response(self, response):
        user = self.manager_id or self.project_id.user_id
        env = internal_env(self, user)
        if response.kind == 'answer':
            when, late = self._jakh_answered(response)
            self._jakh_move(state='answered', answer=response.comment, answered_at=when, court='contractor',
                            court_since=when, answered_days_late=late)
            summary = env._('%(party)s answered %(rfi)s', party=response.partner_id.name, rfi=self.name)
        else:
            summary = env._('%(party)s commented on %(rfi)s', party=response.partner_id.name, rfi=self.name)
        follow_up(self, user, summary, tools.plaintext2html(response.comment or ''))


class Submittal(models.Model):
    _name = 'jakh.submittal'
    _description = 'Submittal to the Engineer'
    _inherit = ['jakh.portal.item', 'mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'

    document_revision_id = fields.Many2one(
        'jakh.document.revision', string='Document revision', ondelete='restrict', tracking=True,
        domain="[('project_id', '=', project_id), ('document_id.kind', 'in', ('submittal', 'method', 'itp'))]",
        help='The controlled revision the Engineer reviews: submit it in the document register first, so its file is locked.')
    document_id = fields.Many2one(related='document_revision_id.document_id', string='Document', store=True)
    document_kind = fields.Selection(related='document_revision_id.document_id.kind', string='Document type')
    revision = fields.Char(related='document_revision_id.name', string='Revision')
    description = fields.Text()
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'With the Engineer'), ('reviewed', 'Reviewed'),
                              ('closed', 'Closed'), ('superseded', 'Superseded'), ('void', 'Void')],
                             default='draft', required=True, readonly=True, tracking=True, string='Status')
    review_code = fields.Selection(REVIEW_CODES, readonly=True, copy=False, tracking=True)
    reviewed_at = fields.Datetime(readonly=True, copy=False)
    code_applied = fields.Boolean(string='Code applied to the revision', readonly=True, copy=False)
    previous_id = fields.Many2one('jakh.submittal', string='Previous submission', readonly=True, copy=False)
    next_ids = fields.One2many('jakh.submittal', 'previous_id', string='Resubmission', readonly=True)
    response_ids = fields.One2many('jakh.client.response', 'submittal_id', string='Responses', readonly=True)

    _server_fields = {'name', 'state', 'court', 'court_since', 'submitted_at', 'due_date', 'answered_days_late', 'review_code',
                      'reviewed_at', 'code_applied', 'previous_id', 'next_ids', 'response_ids'}
    _locked_fields = PortalItem._locked_fields | {'document_revision_id', 'description'}

    @api.constrains('document_revision_id', 'project_id')
    def _check_revision(self):
        for row in self:
            revision = row.document_revision_id
            if revision and (revision.project_id != row.project_id or revision.document_id.kind not in SUBMITTAL_KINDS):
                raise ValidationError(_('Submit a submittal, method statement or ITP revision of this project.'))

    def action_submit(self):
        for row in self:
            lock_records(row)
            revision = row.document_revision_id
            if row.state != 'draft' or not revision:
                raise UserError(_('Submit a draft with its document revision.'))
            if revision.state != 'submitted':
                raise UserError(_('Submit the document revision in the register first: the Engineer reviews a locked file.'))
            if self.search_count([('id', '!=', row.id), ('document_revision_id', '=', revision.id), ('state', '!=', 'void')]):
                raise UserError(_('This revision is already with the Engineer.'))
            if revision.document_id.revision_ids.filtered(lambda other: other.id > revision.id and other.state == 'approved'):
                raise UserError(_('A later revision of this document is already approved: send the latest revision to the Engineer.'))
            previous = row.previous_id
            if previous:
                if not previous.code_applied:
                    raise UserError(_('Apply the Engineer\'s code to the previous submission\'s revision before resubmitting.'))
                if revision.document_id != previous.document_id or revision.id <= previous.document_revision_id.id:
                    raise UserError(_('A resubmission sends a later revision of the same document.'))
            row._jakh_require_engineer()
            row._jakh_send_to_engineer('jakh.submittal', 'SUB-', row.project_id.jakh_submittal_days or 14,
                                       name=row._jakh_resubmission_number() if previous else None)
            if previous and previous.state == 'reviewed':
                previous._jakh_move(state='superseded', court='none', court_since=fields.Datetime.now())
        return True

    def _jakh_resubmission_number(self):
        """The first submission's number with the resubmission count: SUB-0007-R01, SUB-0007-R02."""
        self.ensure_one()
        first, count = self.previous_id, 1
        while first.previous_id:
            first, count = first.previous_id, count + 1
        return '%s-R%02d' % (first.name, count)

    def action_resubmit(self):
        """Code C or D: start the next submission, linked to this one; choose its new revision."""
        self.ensure_one()
        lock_records(self)
        if self.state != 'reviewed' or self.review_code not in ('C', 'D') or self.next_ids.filtered(lambda row: row.state != 'void'):
            raise UserError(_('Resubmit once after a C or D code.'))
        if not self.code_applied:
            raise UserError(_('Apply the Engineer\'s code to the previous submission\'s revision before resubmitting.'))
        follow = self.create({'subject': self.subject, 'project_id': self.project_id.id, 'description': self.description,
                              'discipline_id': self.discipline_id.id, 'manager_id': self.manager_id.id})
        follow._jakh_move(previous_id=self.id)
        return form_action(follow)

    def action_apply_code(self):
        self.ensure_one()
        require_role(self.env, DOCUMENT_CONTROL)
        return self.document_revision_id._jakh_apply_consultant_code(self)

    def action_close(self):
        """A, B and R close the submittal. A C or D submittal that will not be resubmitted closes
        only with the reason in the closing note."""
        for row in self:
            lock_records(row)
            if row.state != 'reviewed' or not row.review_code:
                raise UserError(_('Close a reviewed submittal.'))
            if row.review_code not in CLOSING_CODES:
                if not (row.closing_note or '').strip():
                    raise UserError(_('C and D are resubmitted. To close without resubmitting, write the reason in the closing note.'))
                if row.next_ids.filtered(lambda follow: follow.state != 'void'):
                    raise UserError(_('This submittal already has a resubmission.'))
            if not row.code_applied:
                raise UserError(_('Apply the Engineer\'s code to the document revision first.'))
            row._jakh_move(state='closed', court='none', court_since=fields.Datetime.now())
        return True

    def action_void(self):
        for row in self:
            lock_records(row)
            if row.state not in ('draft', 'submitted') or not (row.closing_note or '').strip():
                raise UserError(_('Write the reason in the closing note, then void a draft or unreviewed submittal.'))
            row._jakh_move(state='void', court='none', court_since=fields.Datetime.now())
        return True

    def _jakh_visible_to(self, member):
        """The Employer side reads approved submittals only (A or B); the Engineer's side reads them all."""
        if not super()._jakh_visible_to(member):
            return False
        if member.role in OWNER_ROLES:
            return self.review_code in APPROVING_CODES and self.state in ('reviewed', 'closed')
        return True

    def _jakh_check_response(self, kind, decision, comment, party, member, review_code=False):
        self._jakh_check_consultant(party, member, 'submittal')
        if kind == 'review':
            if party.role != 'engineer' or decision != 'coded' or self.state != 'submitted' \
                    or review_code not in dict(REVIEW_CODES):
                raise UserError(_('The Engineer codes a submittal waiting in its court.'))
            if review_code in ('B', 'C', 'D') and not comment:
                raise UserError(_('Record the conditions or corrections for a B, C or D code.'))
            if self.response_ids.filtered(lambda response: response.kind == 'review'):
                raise UserError(_('This submittal already has its review code.'))
        elif kind != 'comment' or decision != 'commented' or not comment or self.state not in ('submitted', 'reviewed'):
            raise UserError(_('This submittal is not open for comments.'))

    def _jakh_after_response(self, response):
        user = self.manager_id or self.project_id.user_id
        env = internal_env(self, user)
        if response.kind == 'review':
            when, late = self._jakh_answered(response)
            self._jakh_move(state='reviewed', review_code=response.review_code, reviewed_at=when, court='contractor',
                            court_since=when, answered_days_late=late)
            summary = env._('%(party)s coded %(submittal)s: %(code)s', party=response.partner_id.name, submittal=self.name,
                            code=response.review_code)
        else:
            summary = env._('%(party)s commented on %(submittal)s', party=response.partner_id.name, submittal=self.name)
        follow_up(self, user, summary, tools.plaintext2html(response.comment or ''))


class DocumentRevision(models.Model):
    _inherit = 'jakh.document.revision'

    submittal_ids = fields.One2many('jakh.submittal', 'document_revision_id', string='Submittals', readonly=True)

    def _jakh_check_engineer_route(self, approving=False):
        """While the Engineer holds a revision, only the Engineer's code decides it.

        The register's own reviewer cannot approve or reject a revision whose submittal is with
        the Engineer or coded and not yet applied, and cannot approve a later revision of the same
        document meanwhile: that would make a drawing current before, or against, the Engineer's code.
        """
        Submittal = self.env['jakh.submittal'].sudo()
        for revision in self:
            live = Submittal.search([('document_id', '=', revision.document_id.id), *LIVE_SUBMITTAL], order='id')
            own = live.filtered(lambda submittal: submittal.document_revision_id == revision)[:1]
            if own:
                raise UserError(_('Revision %(revision)s is with the Engineer as %(submittal)s. The Engineer\'s review code '
                                  'decides it: a document controller applies the code from the submittal.',
                                  revision=revision.name, submittal=own.name))
            earlier = live.filtered(lambda submittal: submittal.document_revision_id.id < revision.id)[:1]
            if approving and earlier:
                raise UserError(_('An earlier revision of this document is with the Engineer as %(submittal)s. Apply the '
                                  'Engineer\'s code there first, so the register keeps the latest revision current.',
                                  submittal=earlier.name))

    def action_approve(self):
        self._jakh_check_engineer_route(approving=True)
        return super().action_approve()

    def action_reject(self):
        self._jakh_check_engineer_route()
        return super().action_reject()

    def _jakh_apply_consultant_code(self, submittal):
        """Apply the Engineer's code to the revision the Engineer reviewed.

        The internal reviewer's own approval stays as it was for every other revision. Here the
        decision is the Engineer's, recorded as an official response, so a document controller
        applies it: A and B approve the revision (it becomes current), C and D reject it. R takes
        the document for record only: the Engineer approved nothing, so the revision stays with the
        contractor's own reviewer, who may decide it once the code is applied.
        """
        self.ensure_one()
        require_role(self.env, DOCUMENT_CONTROL)
        lock_records(submittal)
        if (submittal.document_revision_id != self or submittal.state != 'reviewed' or submittal.code_applied
                or not submittal.response_ids.filtered(lambda response: response.kind == 'review')):
            raise UserError(_('Apply the code of a reviewed submittal to its own revision, once.'))
        if self.state != 'submitted':
            raise UserError(_('The revision is no longer waiting for review; it was decided in the register.'))
        if submittal.review_code != 'R':
            state = 'approved' if submittal.review_code in APPROVING_CODES else 'rejected'
            values = {'completed_at': fields.Datetime.now()}
            if state == 'approved':
                values['approved_by_id'] = self.env.uid
            self._transition(('submitted',), state, values)
        self.env['jakh.audit.event']._append(self.company_id, 'document.consultant_code', self, {
            'submittal_id': submittal.id, 'code': submittal.review_code})
        submittal._jakh_move(code_applied=True)
        return True


class AssuranceCase(models.Model):
    _inherit = 'jakh.assurance.case'

    share_with_parties = fields.Boolean(string='Share with the Engineer', tracking=True,
                                        help='The Engineer verifies the correction in the portal; the Employer reads it.')
    verification_requested_at = fields.Datetime(string='Verification asked on', readonly=True, copy=False)
    # Responses after this one answer the latest request (ids grow; timestamps share one transaction).
    verification_after_id = fields.Integer(readonly=True, copy=False)
    response_ids = fields.One2many('jakh.client.response', 'case_id', string='Engineer responses', readonly=True)
    engineer_court = fields.Selection(COURTS, string='Ball in court', compute='_compute_engineer_court')
    engineer_verification = fields.Selection([('verified', 'Verified'), ('not_accepted', 'Not accepted')],
                                             compute='_compute_engineer_court', string="Engineer's verification")

    @api.depends('share_with_parties', 'state', 'verification_requested_at', 'response_ids')
    def _compute_engineer_court(self):
        for case in self:
            case.engineer_court = case._jakh_court()
            case.engineer_verification = case._jakh_last_verification().decision or False

    def _jakh_project(self):
        return self.project_id

    def _jakh_last_verification(self):
        self.ensure_one()
        responses = self.response_ids.filtered(
            lambda response: response.kind == 'verification' and response.id > self.verification_after_id)
        return responses.sorted('id')[-1:]

    def _jakh_court(self):
        """With the Engineer from the moment a shared NCR is resolved until it is verified or not accepted."""
        self.ensure_one()
        if self.kind != 'ncr' or not self.share_with_parties or self.state in ('draft', 'closed', 'cancelled'):
            return 'none'
        if self.state == 'resolved' and self.verification_requested_at and not self._jakh_last_verification():
            return 'engineer'
        return 'contractor'

    def _jakh_due(self):
        self.ensure_one()
        if self._jakh_court() != 'engineer':
            return False
        return self.verification_requested_at.date() + timedelta(days=self.project_id.jakh_ncr_days or 7)

    def _jakh_ask_verification(self):
        last = self.env['jakh.client.response'].sudo().search([], order='id desc', limit=1)
        self.sudo().write({'verification_requested_at': fields.Datetime.now(), 'verification_after_id': last.id})

    def write(self, values):
        if {'verification_requested_at', 'verification_after_id'} & set(values) and not self.env.su:
            raise AccessError(_('Ask the Engineer to verify with the button.'))
        if values.get('share_with_parties') and self.filtered(lambda case: case.kind != 'ncr'):
            raise UserError(_('Only non-conformance reports are shared with the Engineer.'))
        if 'share_with_parties' in values and not values['share_with_parties'] and self.filtered(
                lambda case: case.share_with_parties and (case.verification_requested_at or case.response_ids)):
            raise UserError(_('The Engineer was asked to verify this NCR: it stays shared until it is closed.'))
        result = super().write(values)
        if values.get('share_with_parties'):
            for case in self.filtered(lambda row: row.state == 'resolved' and not row.verification_requested_at):
                case._jakh_ask_verification()
        return result

    def action_resolve(self):
        result = super().action_resolve()
        if self.share_with_parties:
            self._jakh_ask_verification()
            self.env['jakh.audit.event']._append(self.company_id, 'assurance.verification_requested', self, {})
        return result

    def action_request_verification(self):
        """After a correction the Engineer did not accept: ask for verification again."""
        self._require_reviewer()
        for case in self:
            lock_records(case)
            if case.kind != 'ncr' or not case.share_with_parties or case.state != 'resolved' or case._jakh_court() == 'engineer':
                raise UserError(_('Ask the Engineer to verify a shared, resolved NCR that is not already waiting.'))
            case._jakh_ask_verification()
            self.env['jakh.audit.event']._append(case.company_id, 'assurance.verification_requested', case, {})
        return True

    def action_close(self):
        for case in self.filtered(lambda row: row.kind == 'ncr' and (row.share_with_parties or row.verification_requested_at)):
            if case._jakh_last_verification().decision != 'verified':
                raise UserError(_('The Engineer has not verified this NCR yet. Record the verification (in the portal or from '
                                  'their letter) before closing.'))
        return super().action_close()

    def action_record_response(self):
        self.ensure_one()
        require_role(self.env, DOCUMENT_CONTROL)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.response.record', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'name': _('Record a response received by letter'),
                'context': {'default_res_model': self._name, 'default_res_id': self.id}}

    def _jakh_visible_to(self, member):
        self.ensure_one()
        return (self.kind == 'ncr' and self.share_with_parties and self.project_id == member.project_id
                and self.state in ('submitted', 'in_progress', 'resolved', 'closed'))

    def _jakh_check_response(self, kind, decision, comment, party, member, review_code=False):
        self.ensure_one()
        if (self.kind != 'ncr' or not self.share_with_parties or party.project_id != self.project_id
                or party.state != 'active' or party.role not in CONSULTANT_ROLES):
            raise AccessError(_('Only the Engineer answers on a shared NCR.'))
        if member and (not member._jakh_can('ncr', 'reviewer') or not self._jakh_visible_to(member)):
            raise AccessError(_('This portal contact can read but not answer.'))
        if kind == 'verification':
            if party.role != 'engineer' or decision not in ('verified', 'not_accepted') or self._jakh_court() != 'engineer':
                raise UserError(_('The Engineer verifies a resolved NCR waiting in its court.'))
            if decision == 'not_accepted' and not comment:
                raise UserError(_('Explain why the correction is not accepted.'))
        elif kind != 'comment' or decision != 'commented' or not comment or self.state in ('closed', 'cancelled'):
            raise UserError(_('This NCR is not open for comments.'))

    def _jakh_after_response(self, response):
        owner = self.responsible_id if self.responsible_id and not self.responsible_id.share else self.project_id.user_id
        env = internal_env(self, owner)
        if response.decision == 'verified':
            summary = env._('%(party)s verified %(case)s: close it', party=response.partner_id.name, case=self.name)
        elif response.decision == 'not_accepted':
            summary = env._('%(party)s did not accept the correction of %(case)s', party=response.partner_id.name, case=self.name)
        else:
            summary = env._('%(party)s commented on %(case)s', party=response.partner_id.name, case=self.name)
        follow_up(self, owner, summary, tools.plaintext2html(response.comment or ''))


class BallInCourt(models.Model):
    """Every open RFI and submittal in one list, grouped by who holds the ball, with days late."""
    _name = 'jakh.ball.in.court'
    _description = 'Ball in court'
    _auto = False
    _order = 'due_date, id'

    item_type = fields.Selection([('rfi', 'RFI'), ('submittal', 'Submittal')], string='Register', readonly=True)
    res_id = fields.Integer(string='Record ID', readonly=True)
    name = fields.Char(string='Number', readonly=True)
    subject = fields.Char(readonly=True)
    project_id = fields.Many2one('project.project', readonly=True)
    company_id = fields.Many2one('res.company', readonly=True)
    discipline_id = fields.Many2one('jakh.discipline', readonly=True)
    manager_id = fields.Many2one('res.users', string='Responsible', readonly=True)
    court = fields.Selection(COURTS, string='Ball in court', readonly=True)
    court_since = fields.Datetime(readonly=True)
    due_date = fields.Date(readonly=True)
    days_late = fields.Integer(compute='_compute_days_late')

    def _compute_days_late(self):
        today = fields.Date.context_today(self)
        for row in self:
            row.days_late = max((today - row.due_date).days, 0) if row.due_date and row.court == 'engineer' else 0

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE VIEW jakh_ball_in_court AS (
                SELECT rfi.id * 2 AS id, 'rfi' AS item_type, rfi.id AS res_id, rfi.name, rfi.subject, rfi.project_id,
                       rfi.company_id, rfi.discipline_id, rfi.manager_id, rfi.court, rfi.court_since,
                       CASE WHEN rfi.court = 'engineer' THEN rfi.due_date END AS due_date
                  FROM jakh_rfi rfi WHERE rfi.court IN ('engineer', 'contractor')
                UNION ALL
                SELECT submittal.id * 2 + 1, 'submittal', submittal.id, submittal.name, submittal.subject, submittal.project_id,
                       submittal.company_id, submittal.discipline_id, submittal.manager_id, submittal.court,
                       submittal.court_since, CASE WHEN submittal.court = 'engineer' THEN submittal.due_date END
                  FROM jakh_submittal submittal WHERE submittal.court IN ('engineer', 'contractor')
            )""")

    def action_open(self):
        self.ensure_one()
        model = {'rfi': 'jakh.rfi', 'submittal': 'jakh.submittal'}[self.item_type]
        return form_action(self.env[model].browse(self.res_id))


class Attachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        # The files sent with an RFI are what the Engineer answered against: locked once it is sent.
        return {**super()._jakh_controlled_attachment_states(), 'jakh.rfi': ('draft',)}
