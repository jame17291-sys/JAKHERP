from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.jakh_core.workflow import has_server_defaults
from odoo.tools import SQL


class Document(models.Model):
    _name = 'jakh.document'
    _rec_names_search = ['code', 'name']  # people type codes in pickers and search
    _description = 'Controlled Project Document'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'code, id'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, index=True)
    project_id = fields.Many2one('project.project', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='project_id.company_id', store=True, readonly=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS', check_company=True, ondelete='restrict')
    kind = fields.Selection([
        ('drawing', 'Drawing'), ('submittal', 'Submittal'), ('specification', 'Specification'),
        ('method', 'Method Statement'), ('itp', 'Inspection / Test Plan'), ('correspondence', 'Correspondence'),
    ], required=True, default='drawing')
    jurisdiction = fields.Selection([('sa', 'Saudi Arabia'), ('ae', 'United Arab Emirates')])
    authority = fields.Char()
    standard_edition = fields.Char()
    effective_date = fields.Date()
    revision_ids = fields.One2many('jakh.document.revision', 'document_id', string='Controlled Revisions')
    current_revision_id = fields.Many2one('jakh.document.revision', string='Current revision',
                                          compute='_compute_current_revision', store=True)

    _code_unique = models.Constraint('UNIQUE(project_id, code)', 'Document code must be unique within its project.')

    @api.constrains('project_id', 'company_id', 'wbs_id')
    def _check_links(self):
        for row in self:
            if not row.company_id or (row.wbs_id and row.wbs_id.project_id != row.project_id):
                raise ValidationError(self.env._('Document, legal entity and WBS must belong to the same project.'))

    def write(self, vals):
        if set(vals) & {'code', 'project_id', 'kind', 'jurisdiction', 'authority', 'standard_edition'} and self.revision_ids.filtered(lambda r: r.state == 'approved'):
            raise ValidationError(self.env._('Approved document identity is locked; create a new document for a changed identity.'))
        return super().write(vals)

    def unlink(self):
        if self.revision_ids.filtered(lambda r: r.state != 'draft'):
            raise ValidationError(self.env._('Documents with submitted revisions cannot be deleted.'))
        return super().unlink()

    @api.depends('revision_ids.register_status')
    def _compute_current_revision(self):
        for document in self:
            document.current_revision_id = document.revision_ids.filtered(lambda revision: revision.register_status == 'current')[:1]


class DocumentRevision(models.Model):
    _name = 'jakh.document.revision'
    _rec_names_search = ['document_id.code', 'document_id.name', 'name']  # a drawing is asked for by its number, never by "A"
    _description = 'Controlled Document Revision'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'submitted_at desc, id desc'

    name = fields.Char(string='Revision', required=True)
    document_id = fields.Many2one('jakh.document', required=True, check_company=True, ondelete='restrict')
    project_id = fields.Many2one(related='document_id.project_id', store=True, readonly=True)
    company_id = fields.Many2one(related='document_id.company_id', store=True, readonly=True, index=True)
    summary = fields.Text(required=True)
    reviewer_id = fields.Many2one('res.users', required=True)
    due_date = fields.Date(required=True)
    submitted_at = fields.Datetime(readonly=True, copy=False)
    completed_at = fields.Datetime(readonly=True, copy=False)
    approved_by_id = fields.Many2one('res.users', readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Awaiting Review'), ('approved', 'Approved'), ('rejected', 'Rejected')], default='draft', required=True, readonly=True, tracking=True, copy=False, string='Status')
    attachment_ids = fields.One2many('ir.attachment', 'res_id', domain=[('res_model', '=', 'jakh.document.revision')], string='Files')
    upload_ids = fields.Many2many('ir.attachment', string='Revision file', compute='_compute_upload_ids', inverse='_inverse_upload_ids',
                                  help='The drawing or document itself. It locks with the revision when it is submitted.')
    cycle_days = fields.Float(compute='_compute_cycle', store=True, aggregator='avg')
    pending_days = fields.Float(compute='_compute_pending_days', string='Pending review age (days)')
    issued_for_construction = fields.Boolean(string='Issued for construction', tracking=True,
                                             help='Marked by the author before submission; locked with the revision.')
    register_status = fields.Selection([('draft', 'In preparation'), ('review', 'In review'), ('current', 'Current'),
                                        ('superseded', 'Superseded'), ('rejected', 'Rejected')],
                                       string='Register status', compute='_compute_register_status', store=True,
                                       help='Current: the latest approved revision of the document. Earlier approved revisions are superseded.')

    @api.depends('document_id.code', 'name')
    def _compute_display_name(self):
        for row in self:
            row.display_name = self.env._('%(code)s rev %(revision)s', code=row.document_id.code, revision=row.name) if row.document_id.code else row.name

    @api.depends('attachment_ids')
    def _compute_upload_ids(self):
        for row in self:
            row.upload_ids = row.attachment_ids

    def _inverse_upload_ids(self):
        """Files added on the form belong to the revision from its first save. One taken off the form is deleted, as the
        paperclip does it: a file left behind would still go out with the revision."""
        for row in self:
            files = row.upload_ids
            (row.attachment_ids - files).unlink()
            claim_photos(row, 'upload_ids')
            row.invalidate_recordset(['attachment_ids', 'upload_ids'])

    _revision_unique = models.Constraint('UNIQUE(document_id, name)', 'Revision must be unique within a document.')

    @api.depends('state', 'completed_at', 'document_id.revision_ids.state', 'document_id.revision_ids.completed_at')
    def _compute_register_status(self):
        for row in self:
            if row.state != 'approved':
                row.register_status = {'draft': 'draft', 'submitted': 'review', 'rejected': 'rejected'}[row.state]
                continue
            latest = row.document_id.revision_ids.filtered(lambda revision: revision.state == 'approved').sorted(
                lambda revision: (revision.completed_at or fields.Datetime.now(), revision.id))[-1:]
            row.register_status = 'current' if latest == row else 'superseded'

    def action_view_drawing(self):
        """Open the revision's file in the browser's own viewer (PDF first)."""
        self.ensure_one()
        self.check_access('read')
        files = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', self.id)], order='id')
        drawing = files.filtered(lambda attachment: attachment.mimetype == 'application/pdf')[:1] or files[:1]
        if not drawing:
            raise ValidationError(self.env._('This revision has no file attached.'))
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s' % drawing.id, 'target': 'new'}

    @api.depends('submitted_at', 'completed_at')
    def _compute_cycle(self):
        for row in self:
            row.cycle_days = (row.completed_at - row.submitted_at).total_seconds() / 86400 if row.completed_at and row.submitted_at else 0

    @api.depends('submitted_at', 'completed_at')
    def _compute_pending_days(self):
        now = fields.Datetime.now()
        for row in self:
            row.pending_days = max(0, (now - row.submitted_at).total_seconds() / 86400) if row.submitted_at and not row.completed_at else 0

    def _read_group_select(self, table, aggregate_spec):
        # Both ordinary groups and native pivot grouping sets use this hook.
        # Filter only the average: backlog counts and other measures still
        # include pending records. Native field-access checks run first.
        expression = super()._read_group_select(table, aggregate_spec)
        if aggregate_spec == 'cycle_days:avg':
            return SQL('%s FILTER (WHERE %s IS NOT NULL AND %s IS NOT NULL)',
                       expression, table['submitted_at'], table['completed_at'])
        return expression

    @api.model_create_multi
    def create(self, vals_list):
        protected = {'submitted_at', 'completed_at', 'approved_by_id'}
        if (has_server_defaults(self.env, protected | {'state'})
                or any(vals.get('state', 'draft') != 'draft' or set(vals) & protected for vals in vals_list)):
            raise AccessError(self.env._('Create a draft revision; lifecycle values are server-controlled.'))
        return super().create(vals_list)

    def write(self, vals):
        if set(vals) & {'state', 'submitted_at', 'completed_at', 'approved_by_id'}:
            raise AccessError(self.env._('Use document revision actions.'))
        if any(row.state != 'draft' for row in self):
            raise ValidationError(self.env._('Submitted revisions are locked. Create the next revision instead.'))
        return super().write(vals)

    def unlink(self):
        if any(row.state != 'draft' for row in self):
            raise ValidationError(self.env._('Submitted revisions cannot be deleted.'))
        return super().unlink()

    def _transition(self, expected, state, values):
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM jakh_document_revision WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset(['state'])
        if self.state not in expected:
            raise ValidationError(self.env._('Revision state changed. Refresh before continuing.'))
        super(DocumentRevision, self).write({'state': state, **values})
        self.env['jakh.audit.event']._append(self.company_id, 'document.' + state, self, {'revision': self.name})
        return True

    def action_submit(self):
        self.ensure_one()
        if not self.env['ir.attachment'].search_count([('res_model', '=', self._name), ('res_id', '=', self.id)]):
            raise ValidationError(self.env._('Attach the document before submitting this revision.'))
        if self.reviewer_id == self.env.user:
            raise ValidationError(self.env._('Assign an independent reviewer.'))
        reviewer = self.sudo().reviewer_id
        if self.company_id.jakh_reviewer_can_approve and not self.with_user(reviewer).has_access('write'):
            raise ValidationError(self.env._('%s cannot approve drawings and documents. Choose a reviewer whose role can.', reviewer.name))
        return self._transition(('draft',), 'submitted', {'submitted_at': fields.Datetime.now()})

    def _require_reviewer(self):
        self.ensure_one()
        if self.env.user != self.reviewer_id and not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('Only the assigned reviewer or construction manager may review.'))
        if self.create_uid == self.env.user:
            raise ValidationError(self.env._('The revision author cannot approve their own submission.'))

    def action_approve(self):
        self._require_reviewer()
        return self._transition(('submitted',), 'approved', {'completed_at': fields.Datetime.now(), 'approved_by_id': self.env.uid})

    def action_reject(self):
        self._require_reviewer()
        return self._transition(('submitted',), 'rejected', {'completed_at': fields.Datetime.now()})


def claim_photos(records, field):
    """Link photos uploaded on a new, unsaved form to their record, so the attachment lock applies.

    Only unlinked uploads are claimed; files that already belong to another record stay where they are.
    """
    for record in records:
        loose = record[field].filtered(lambda attachment: not attachment.res_id and attachment.res_model in (False, record._name))
        if loose:
            loose.write({'res_model': record._name, 'res_id': record.id})


class Attachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        return {
            'jakh.document.revision': ('draft',),
            'jakh.assurance.case': ('draft', 'submitted', 'in_progress', 'resolved'),
        }

    def _jakh_lock_resource(self, resource):
        resource.check_access('write')
        resource.flush_recordset()
        # Model names come only from the trusted controlled-model registry.
        self.env.cr.execute('SELECT id FROM "%s" WHERE id = ANY(%%s) ORDER BY id FOR UPDATE' % resource._table, [resource.ids])
        self.env.cr.execute('UPDATE "%s" SET id=id WHERE id = ANY(%%s)' % resource._table, [resource.ids])
        resource.invalidate_recordset(['state'])

    def _jakh_check_attachment_targets(self, targets):
        states = self._jakh_controlled_attachment_states()
        grouped = {}
        for model, identifier in targets:
            if model in states and identifier:
                if type(identifier) is not int or identifier < 1:
                    raise ValidationError(self.env._('The controlled attachment requires an existing record.'))
                grouped.setdefault(model, set()).add(identifier)
        # A fixed lock order protects both ends of cross-record relinking.
        for model in sorted(grouped):
            identifiers = sorted(grouped[model])
            resources = self.env[model].browse(identifiers).exists()
            if set(resources.ids) != set(identifiers):
                raise ValidationError(self.env._('The controlled attachment requires an existing record.'))
            self._jakh_lock_resource(resources)
            if any(resource.state not in states[model] for resource in resources):
                raise ValidationError(self.env._('Files on locked controlled records are immutable.'))

    def _jakh_check_attachment_lock(self):
        self._jakh_check_attachment_targets([(row.res_model, row.res_id) for row in self])

    def _jakh_locked_attachment_ids(self):
        """The files among these that the lock refuses to change: their controlled record is past its editable
        states, gone, or not readable by this user. Read only (no row lock), for the screens."""
        states = self._jakh_controlled_attachment_states()
        locked = set()
        for model, rows in self.grouped('res_model').items():
            if model not in states:
                continue
            records = self.env[model].browse({row.res_id for row in rows if row.res_id}).exists()._filtered_access('read')
            editable = set(records.filtered(lambda record: record.state in states[model]).ids)
            locked.update(row.id for row in rows if row.res_id not in editable)
        return locked

    def _store_attachment_fields(self, res, **kwargs):
        # R44 fix (18 November 2026): opening a submitted revision or an approved material return showed "Files on locked
        # controlled records are immutable". The chatter draws a PDF's first page (or a video frame) and saves it on the
        # file the first time someone who may edit the record opens it; on a locked record that save is a change to a
        # locked file, which the lock above refuses. The chatter is told which files are locked and does not try
        # (jakh_assurance/static/src/locked_files.js); every change to them, a preview included, is still refused here.
        super()._store_attachment_fields(res, **kwargs)
        locked = self._jakh_locked_attachment_ids()
        res.attr('jakh_locked', lambda attachment: attachment.id in locked)

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(['res_model', 'res_id', 'public'])
        states = self._jakh_controlled_attachment_states()
        targets = [(vals.get('res_model', defaults.get('res_model')),
                    vals.get('res_id', defaults.get('res_id'))) for vals in vals_list]
        if any(vals.get('res_model', defaults.get('res_model')) in states
               and vals.get('public', defaults.get('public')) for vals in vals_list):
            raise AccessError(self.env._('Controlled files cannot be made public.'))
        self._jakh_check_attachment_targets(targets)
        for vals in vals_list:
            if vals.get('res_model', defaults.get('res_model')) in states:
                vals['public'] = False
        return super().create(vals_list)

    def write(self, vals):
        states = self._jakh_controlled_attachment_states()
        current = [(row.res_model, row.res_id) for row in self]
        proposed = [(vals.get('res_model', row.res_model), vals.get('res_id', row.res_id)) for row in self]
        if vals.get('public') and any(model in states for model, identifier in current + proposed):
            raise AccessError(self.env._('Controlled files cannot be made public.'))
        self._jakh_check_attachment_targets(current + proposed)
        if any(model in states for model, identifier in proposed):
            # Also privatize an existing public upload linked to a draft record.
            vals = {**vals, 'public': False}
        return super().write(vals)

    def unlink(self):
        self._jakh_check_attachment_lock()
        return super().unlink()
