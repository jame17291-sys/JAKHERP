"""Evidence-backed material plans and piece/location installation history.

These records annotate native stock and assurance records; they never post accounting
journals, invent stock movements, approve external documents, or alter released budgets.
Control is opt-in per material budget: existing demand remains unchanged until a
plan is approved for its WBS/product. Historical evidence remains readable.
"""
import math

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_core.workflow import has_server_defaults
from .material_workflow import _MATERIAL_POST
from .procurement import creation_parents, lock_records, refuse_read_only, require_role

EDITORS = ['group_manager', 'group_project_manager', 'group_procurement', 'group_quality', 'group_technical']
_PLAN_STAMPS = {'state', 'approved_by', 'approved_at', 'submitted_by', 'submitted_at'}
_INSTALL_STAMPS = {'state', 'installed_by', 'installed_at', 'decided_by', 'decided_at', 'removed_by', 'removed_at'}
_PLAN_DERIVED = {'wbs_id', 'project_id', 'company_id', 'product_id', 'uom_id', 'currency_id', 'net_quantity',
                 'waste_quantity', 'gross_quantity', 'planned_amount', 'study_approved_by', 'study_approved_at'}
_RELEASE_DERIVED = {'project_id', 'company_id', 'lot_id', 'receipt_reference'}
_INSTALL_DERIVED = {'project_id', 'company_id', 'product_id', 'lot_id', 'receipt_line_id', 'decision_ids', 'loss_cost_entry_id', 'loss_review_pending', 'issue_reference', 'receipt_reference'}


def _positive(env, value, zero=False):
    if not math.isfinite(value) or value < 0 or (not zero and value == 0):
        raise ValidationError(env._('Enter a finite positive quantity or rate; allowances may be zero.'))


def _current_revision(revision, project, kind=None):
    revision.check_access('read')
    if (not revision or revision.project_id != project or revision.state != 'approved'
            or revision.register_status != 'current' or kind and revision.document_id.kind != kind):
        raise UserError(project.env._('Select a current approved document revision of the correct project and type.'))


class MaterialPlan(models.Model):
    _name = 'jakh.material.plan'
    _description = 'Material plan and approved budget basis'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'jakh.audit.mixin']
    _check_company_auto = True
    _order = 'id desc'
    _jakh_audit_fields = ('name', 'budget_line_id', 'study_revision_id', 'specification_revision_id',
                         'submittal_revision_id', 'waste_percent', 'spare_quantity', 'unit_rate')

    name = fields.Char(required=True, tracking=True)
    budget_line_id = fields.Many2one('jakh.wbs.budget.line', required=True, check_company=True, ondelete='restrict')
    wbs_id = fields.Many2one(related='budget_line_id.wbs_id', store=True, index=True)
    project_id = fields.Many2one(related='budget_line_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='budget_line_id.company_id', store=True, index=True)
    product_id = fields.Many2one(related='budget_line_id.product_id', store=True)
    uom_id = fields.Many2one(related='budget_line_id.uom_id')
    currency_id = fields.Many2one(related='budget_line_id.currency_id')
    study_revision_id = fields.Many2one('jakh.document.revision', string='Quantity study / drawing revision',
                                       required=True, check_company=True, ondelete='restrict')
    study_approved_by = fields.Many2one(related='study_revision_id.approved_by_id', string='Study approved by')
    study_approved_at = fields.Datetime(related='study_revision_id.completed_at', string='Study approval date')
    specification_revision_id = fields.Many2one('jakh.document.revision', string='Specification revision',
                                               required=True, check_company=True, ondelete='restrict')
    submittal_revision_id = fields.Many2one('jakh.document.revision', string='Material approval revision',
                                           required=True, check_company=True, ondelete='restrict')
    method_revision_id = fields.Many2one('jakh.document.revision', string='Installation method revision',
                                        check_company=True, ondelete='restrict')
    itp_revision_id = fields.Many2one('jakh.document.revision', string='Inspection / test plan revision',
                                     check_company=True, ondelete='restrict')
    manufacturer_reference = fields.Char(string='Manufacturer / model', required=True)
    compliance_note = fields.Text(string='Specification comparison and conditions', required=True)
    rate_reference = fields.Char(string='Quotation / rate source and revision', required=True)
    rate_date = fields.Date(string='Rate date', required=True, default=fields.Date.context_today)
    unit_rate = fields.Float(string='Material unit rate', digits=(16, 6), min_display_digits=2, groups='jakh_core.group_financial')
    allocation_ids = fields.One2many('jakh.material.plan.allocation', 'plan_id', string='Required by location')
    net_quantity = fields.Float(compute='_compute_quantities', string='Required for installation', digits=(16, 6), min_display_digits=2)
    waste_percent = fields.Float(string='Breakage / process allowance (%)', default=0, required=True)
    waste_quantity = fields.Float(compute='_compute_quantities', string='Allowance quantity', digits=(16, 6), min_display_digits=2)
    spare_quantity = fields.Float(string='Maintenance spares', default=0, required=True, digits=(16, 6), min_display_digits=2)
    allowance_reason = fields.Text(string='Allowance and spare justification')
    gross_quantity = fields.Float(compute='_compute_quantities', string='Total planned purchase', digits=(16, 6), min_display_digits=2)
    planned_amount = fields.Monetary(compute='_compute_amount', groups='jakh_core.group_financial')
    replaces_id = fields.Many2one('jakh.material.plan', string='Replaces approved plan', check_company=True, ondelete='restrict', copy=False)
    revision_reason = fields.Text(string='Revision reason')
    state = fields.Selection([('draft', 'Draft'), ('review', 'Waiting for approval'), ('approved', 'Approved'),
                              ('superseded', 'Replaced')], default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    submitted_by = fields.Many2one('res.users', readonly=True, copy=False)
    submitted_at = fields.Datetime(readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    release_ids = fields.One2many('jakh.material.batch.release', 'plan_id', string='Receipt inspections')
    installation_ids = fields.One2many('jakh.material.installation', 'plan_id', string='Installation history')

    @api.depends('allocation_ids.quantity', 'waste_percent', 'spare_quantity', 'product_id.tracking')
    def _compute_quantities(self):
        for row in self:
            row.net_quantity = sum(row.allocation_ids.mapped('quantity'))
            allowance = row.net_quantity * row.waste_percent / 100
            row.waste_quantity = math.ceil(allowance) if row.product_id.tracking == 'serial' else allowance
            row.gross_quantity = row.net_quantity + row.waste_quantity + row.spare_quantity

    @api.depends('gross_quantity', 'unit_rate')
    def _compute_amount(self):
        for row in self:
            row.planned_amount = row.gross_quantity * row.unit_rate

    @api.model_create_multi
    def create(self, values_list):
        refuse_read_only(self.env)
        if has_server_defaults(self.env, _PLAN_STAMPS | _PLAN_DERIVED) or any(set(vals) & (_PLAN_STAMPS | _PLAN_DERIVED) for vals in values_list):
            raise AccessError(_('Create draft plans; approval identities and dates are assigned by actions.'))
        records = super().create(values_list)
        records.project_id._jakh_assert_open()
        return records

    def write(self, values):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if set(values) & (_PLAN_STAMPS | _PLAN_DERIVED) or self.filtered(lambda row: row.state != 'draft'):
            raise AccessError(_('Submitted material plans are locked. Prepare a replacement plan for changes.'))
        self.project_id._jakh_assert_open()
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Retain submitted material plans and their source evidence.'))
        return super().unlink()

    @api.constrains('budget_line_id', 'study_revision_id', 'specification_revision_id', 'submittal_revision_id',
                    'method_revision_id', 'itp_revision_id', 'waste_percent', 'spare_quantity', 'unit_rate', 'replaces_id', 'rate_date')
    def _check_scope(self):
        for row in self:
            if row.budget_line_id.cost_type != 'material' or not row.product_id or not row.uom_id:
                raise ValidationError(_('Choose a material budget line with a specific product and unit.'))
            if row.uom_id != row.product_id.uom_id or row.product_id.tracking not in ('lot', 'serial'):
                raise ValidationError(_('Use the stock unit and a lot- or serial-tracked material product.'))
            for revision in (row.study_revision_id | row.specification_revision_id | row.submittal_revision_id
                             | row.method_revision_id | row.itp_revision_id):
                if revision.project_id != row.project_id:
                    raise ValidationError(_('All source documents must belong to this project.'))
            for value in (row.waste_percent, row.spare_quantity, row.sudo().unit_rate):
                _positive(self.env, value, zero=True)
            if row.waste_percent > 100 or row.product_id.tracking == 'serial' and row.spare_quantity % 1:
                raise ValidationError(_('Allowances must be at most 100%; serialised spares must be whole pieces.'))
            if row.replaces_id and (row.replaces_id == row or row.replaces_id.budget_line_id != row.budget_line_id):
                raise ValidationError(_('A replacement must retain the same material budget line.'))
            if row.rate_date > fields.Date.context_today(row):
                raise ValidationError(_('A rate source date cannot be in the future.'))

    def _validate_evidence(self, installation=False):
        self.ensure_one()
        _current_revision(self.study_revision_id, self.project_id)
        _current_revision(self.specification_revision_id, self.project_id, 'specification')
        _current_revision(self.submittal_revision_id, self.project_id, 'submittal')
        if installation:
            _current_revision(self.method_revision_id, self.project_id, 'method')
            _current_revision(self.itp_revision_id, self.project_id, 'itp')

    def action_submit(self):
        refuse_read_only(self.env)
        for row in self:
            lock_records(row, touch=True)
            row.project_id._jakh_assert_open()
            if row.state != 'draft' or not row.allocation_ids:
                raise UserError(_('Submit a draft plan with its quantities broken down by location.'))
            row._validate_evidence()
            if (row.waste_percent or row.spare_quantity) and not (row.allowance_reason or '').strip():
                raise UserError(_('Explain the allowance and maintenance spares before submitting.'))
            if row.replaces_id and not (row.revision_reason or '').strip():
                raise UserError(_('Explain why this approved material plan is being replaced.'))
            super(MaterialPlan, row).write({'state': 'review', 'submitted_by': self.env.uid, 'submitted_at': fields.Datetime.now()})
        return True

    def action_approve(self):
        refuse_read_only(self.env)
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self:
            # Shared WBS row version serialises plans for the same material.
            lock_records(row.wbs_id, budget=True, touch=True)
            lock_records(row, touch=True)
            row.project_id._jakh_assert_open()
            if row.state != 'review' or self.env.uid in (row.create_uid.id, row.submitted_by.id):
                raise UserError(_('A different authorised person must approve the submitted material plan.'))
            row._validate_evidence()
            _positive(self.env, row.unit_rate)
            current = self.search([('wbs_id', '=', row.wbs_id.id), ('product_id', '=', row.product_id.id), ('state', '=', 'approved')])
            if current != row.replaces_id:
                raise UserError(_('Link the current approved plan as the replacement source.'))
            budget = row.budget_line_id
            if (row.uom_id.compare(row.gross_quantity, budget.quantity)
                    or row.currency_id.compare_amounts(row.planned_amount, budget.amount)):
                raise UserError(_('The planned purchase quantity and amount must match the budget line. Use an approved budget revision for released budgets.'))
            if current:
                super(MaterialPlan, current).write({'state': 'superseded'})
            super(MaterialPlan, row).write({'state': 'approved', 'approved_by': self.env.uid, 'approved_at': fields.Datetime.now()})
            self.env['jakh.audit.event']._append(row.company_id, 'material_plan.approved', row,
                {'quantity': row.gross_quantity, 'study': row.study_revision_id.id, 'replaces': row.replaces_id.id})
        return True

    def _require_current(self):
        self.ensure_one()
        self.check_access('read')
        if self.state != 'approved':
            raise UserError(_('Use the current approved material plan.'))
        self.project_id._jakh_assert_open()
        self._validate_evidence()
        if self.uom_id.compare(self.gross_quantity, self.budget_line_id.quantity):
            raise UserError(_('The budget quantity changed. Review a replacement material plan before further procurement or use.'))
        if self.currency_id.compare_amounts(self.sudo().planned_amount, self.budget_line_id.sudo().amount):
            raise UserError(_('The budget amount changed. Review the material plan rate basis before further procurement or use.'))

    @api.model
    def _for_demand(self, wbs, product):
        # Control discovery must not disappear when the caller cannot read a plan.
        # Return through normal rights before inspecting any protected fields.
        ids = self.sudo().search([('wbs_id', '=', wbs.id), ('product_id', '=', product.id), ('state', '=', 'approved')]).ids
        plans = self.browse(ids)
        plans.check_access('read')
        return plans

    def action_open_installations(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Installation history'), 'res_model': 'jakh.material.installation',
                'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('plan_id', '=', self.id)], 'context': {'default_plan_id': self.id}}


class MaterialPlanAllocation(models.Model):
    _name = 'jakh.material.plan.allocation'
    _description = 'Material quantity by floor or zone'
    _check_company_auto = True
    plan_id = fields.Many2one('jakh.material.plan', required=True, ondelete='cascade', check_company=True)
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    location_id = fields.Many2one('jakh.project.location', required=True, check_company=True, ondelete='restrict')
    quantity = fields.Float(string='Required quantity', required=True, digits=(16, 6), min_display_digits=2)
    takeoff_reference = fields.Char(string='Drawing / schedule / measurement reference', required=True)
    _unique_place = models.Constraint('UNIQUE(plan_id, location_id)', 'Use one quantity allocation per location in a plan.')

    def _editable(self, parents):
        refuse_read_only(self.env)
        lock_records(parents, touch=True)
        parents.project_id._jakh_assert_open()
        if parents.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Submitted quantity breakdowns are locked with their plan.'))

    @api.model_create_multi
    def create(self, values):
        if has_server_defaults(self.env, {'company_id'}) or any('company_id' in vals for vals in values):
            raise AccessError(_('Allocation company follows its plan.'))
        self._editable(creation_parents(self, values, 'plan_id', 'jakh.material.plan'))
        return super().create(values)

    def write(self, values):
        self._editable(self.plan_id)
        if set(values) & {'plan_id', 'company_id'}:
            raise AccessError(_('Quantity allocations cannot be moved between plans.'))
        return super().write(values)

    def unlink(self):
        self._editable(self.plan_id)
        return super().unlink()

    @api.constrains('plan_id', 'location_id', 'quantity')
    def _check_scope(self):
        for row in self:
            _positive(self.env, row.quantity)
            if row.location_id.project_id != row.plan_id.project_id:
                raise ValidationError(_('The floor or zone must belong to the material plan project.'))
            if row.plan_id.product_id.tracking == 'serial' and row.quantity % 1:
                raise ValidationError(_('Serialised material quantities must be whole pieces.'))


class MaterialInspectionResult(models.Model):
    _inherit = 'jakh.assurance.case'
    material_result = fields.Selection([('accepted', 'Accepted'), ('rejected', 'Rejected')], string='Material / installation result', tracking=True)
    consultant_reference = fields.Char(string='Consultant / authorised inspection response', tracking=True,
        help='Reference to the attached signed response; recording it does not imply an external consultant signed in.')
    material_receipt_line_id = fields.Many2one('stock.move.line', string='Inspected receipt lot / serial', check_company=True, ondelete='restrict')
    material_installation_id = fields.Many2one('jakh.material.installation', string='Inspected installation', check_company=True, ondelete='restrict')

    def action_close(self):
        for row in self.filtered('material_result'):
            if row.kind != 'inspection' or not (row.consultant_reference or '').strip():
                raise UserError(_('Record the authorised inspection response reference before closing a material inspection.'))
            if bool(row.material_receipt_line_id) == bool(row.material_installation_id):
                raise UserError(_('Bind the inspection to exactly one receipt movement or installed item.'))
        return super().action_close()


class MaterialDocumentRevisionName(models.Model):
    _inherit = 'jakh.document.revision'

    @api.depends('name', 'document_id.code', 'document_id.name')
    def _compute_display_name(self):
        # Five different source documents called only "C" are not useful evidence.
        for row in self:
            row.display_name = ' — '.join(filter(None, [row.document_id.code, row.document_id.name, row.name]))


class MaterialBatchRelease(models.Model):
    _name = 'jakh.material.batch.release'
    _description = 'Material receipt inspection release'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _check_company_auto = True
    _rec_name = 'receipt_line_id'
    plan_id = fields.Many2one('jakh.material.plan', required=True, check_company=True, ondelete='restrict')
    project_id = fields.Many2one(related='plan_id.project_id', store=True)
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    receipt_line_id = fields.Many2one('stock.move.line', string='Received lot / serial movement', required=True,
                                     check_company=True, ondelete='restrict')
    lot_id = fields.Many2one(related='receipt_line_id.lot_id', store=True)
    receipt_reference = fields.Char(related='receipt_line_id.picking_id.name', string='Goods receipt reference')
    inspection_id = fields.Many2one('jakh.assurance.case', required=True, check_company=True, ondelete='restrict')
    manufacturer_batch = fields.Char(string='Manufacturer batch / certificate reference', required=True)
    state = fields.Selection([('draft', 'Quarantine / awaiting inspection'), ('released', 'Released for use')],
                             default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    released_by = fields.Many2one('res.users', readonly=True, copy=False)
    released_at = fields.Datetime(readonly=True, copy=False)
    _unique_receipt = models.Constraint('UNIQUE(receipt_line_id)', 'A receipt movement has one material inspection release.')

    @api.model_create_multi
    def create(self, values):
        protected = {'state', 'released_by', 'released_at'} | _RELEASE_DERIVED
        if has_server_defaults(self.env, protected) or any(set(vals) & protected for vals in values):
            raise AccessError(_('Receipt release identities and status are assigned by the release action.'))
        refuse_read_only(self.env)
        return super().create(values)

    def write(self, values):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if set(values) & ({'state', 'released_by', 'released_at'} | _RELEASE_DERIVED) or self.filtered(lambda row: row.state != 'draft'):
            raise AccessError(_('Released receipt evidence is immutable.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Retain released receipt inspections.'))
        return super().unlink()

    def action_release(self):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality', 'group_manager'])
        for row in self:
            lock_records(row, touch=True)
            row.plan_id._require_current()
            line = row.receipt_line_id
            line.check_access('read')
            request = line.move_id.purchase_line_id.order_id.jakh_request_id
            if (row.state != 'draft' or line.state != 'done' or not line.lot_id or line.quantity <= 0
                    or line.product_id != row.plan_id.product_id or line.company_id != row.company_id
                    or line.location_id.usage != 'supplier' or line.location_dest_id.usage != 'internal'
                    or request.project_id != row.project_id or request.wbs_id != row.plan_id.wbs_id):
                raise UserError(_('Release an actual completed supplier receipt for this project, WBS and material.'))
            _check_inspection(row.inspection_id, row.plan_id, 'accepted', receipt_line=line)
            super(MaterialBatchRelease, row).write({'state': 'released', 'released_by': self.env.uid, 'released_at': fields.Datetime.now()})
        return True


def _check_inspection(case, plan, result, location=None, receipt_line=None, installation=None):
    case.check_access('read')
    if (not case or case.project_id != plan.project_id or case.wbs_id != plan.wbs_id or case.kind != 'inspection'
            or case.state != 'closed' or case.material_result != result or not case.consultant_reference
            or location and case.location_id != location or receipt_line and case.material_receipt_line_id != receipt_line
            or installation and case.material_installation_id != installation):
        raise UserError(plan.env._('Select a closed inspection with the matching result, project, WBS, location and authorised response.'))


class MaterialInstallation(models.Model):
    _name = 'jakh.material.installation'
    _description = 'Material installation and replacement history'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _check_company_auto = True
    _rec_name = 'opening'
    _order = 'id desc'
    _jakh_audit_fields = ('plan_id', 'opening', 'location_id', 'issue_line_id', 'quantity', 'inspection_id', 'ncr_id', 'disposition_line_id')
    plan_id = fields.Many2one('jakh.material.plan', required=True, check_company=True, ondelete='restrict')
    project_id = fields.Many2one(related='plan_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    product_id = fields.Many2one(related='plan_id.product_id')
    location_id = fields.Many2one('jakh.project.location', string='Floor / zone', required=True, check_company=True, ondelete='restrict')
    opening = fields.Char(string='Opening / installation position', required=True, index=True)
    quantity = fields.Float(required=True, default=1, digits=(16, 6), min_display_digits=2)
    issue_line_id = fields.Many2one('stock.move.line', string='Actual issue lot / serial', required=True, check_company=True, ondelete='restrict')
    lot_id = fields.Many2one(related='issue_line_id.lot_id', store=True)
    batch_release_id = fields.Many2one('jakh.material.batch.release', string='Receipt inspection release', required=True, check_company=True, ondelete='restrict')
    receipt_line_id = fields.Many2one(related='batch_release_id.receipt_line_id')
    issue_reference = fields.Char(related='issue_line_id.picking_id.name', string='Stock issue reference')
    receipt_reference = fields.Char(related='batch_release_id.receipt_reference', string='Goods receipt reference')
    replaces_id = fields.Many2one('jakh.material.installation', string='Replaces removed installation', check_company=True, ondelete='restrict', copy=False)
    inspection_id = fields.Many2one('jakh.assurance.case', string='Installation inspection', check_company=True, ondelete='restrict', tracking=True)
    ncr_id = fields.Many2one('jakh.assurance.case', string='Defect / non-conformance', check_company=True, ondelete='restrict')
    removal_reason = fields.Text(string='Removal / replacement reason')
    disposition = fields.Selection([('rework', 'Removed for rework'), ('return', 'Supplier / store return'),
                                    ('scrap', 'Scrapped')], string='Removed item disposition')
    disposition_line_id = fields.Many2one('stock.move.line', string='Completed return / scrap movement', check_company=True, ondelete='restrict')
    state = fields.Selection([('draft', 'Ready to install'), ('installed', 'Awaiting inspection'), ('accepted', 'Accepted'),
                              ('rejected', 'Rejected / action required'), ('removed', 'Removed')], default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    installed_by = fields.Many2one('res.users', readonly=True, copy=False)
    installed_at = fields.Datetime(readonly=True, copy=False)
    decided_by = fields.Many2one('res.users', readonly=True, copy=False)
    decided_at = fields.Datetime(readonly=True, copy=False)
    removed_by = fields.Many2one('res.users', readonly=True, copy=False)
    removed_at = fields.Datetime(readonly=True, copy=False)
    decision_ids = fields.One2many('jakh.material.installation.decision', 'installation_id', string='Inspection decisions')
    loss_cost_entry_id = fields.Many2one('jakh.project.control.entry', string='Posted scrap cost source',
                                       readonly=True, copy=False, check_company=True, groups='jakh_core.group_financial')
    loss_review_pending = fields.Boolean(compute='_compute_loss_review', string='Scrap cost needs Finance review')

    @api.depends('state', 'disposition', 'loss_cost_entry_id')
    def _compute_loss_review(self):
        for row in self:
            row.loss_review_pending = row.state == 'removed' and row.disposition == 'scrap' and not row.sudo().loss_cost_entry_id

    @api.model_create_multi
    def create(self, values):
        refuse_read_only(self.env)
        if has_server_defaults(self.env, _INSTALL_STAMPS | _INSTALL_DERIVED) or any(set(vals) & (_INSTALL_STAMPS | _INSTALL_DERIVED) for vals in values):
            raise AccessError(_('Create draft installations; installation and decision history is server assigned.'))
        return super().create(values)

    def write(self, values):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if set(values) & (_INSTALL_STAMPS | _INSTALL_DERIVED):
            raise AccessError(_('Use installation actions to record progress.'))
        allowed = {'inspection_id', 'ncr_id', 'removal_reason', 'disposition', 'disposition_line_id'}
        if self.filtered(lambda row: row.state != 'draft') and set(values) - allowed:
            raise AccessError(_('Installed material identity and location are locked. Record removal and a replacement instead.'))
        if self.filtered(lambda row: row.state == 'removed'):
            raise AccessError(_('Retain the removed installation unchanged.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Retain installation and replacement history.'))
        return super().unlink()

    @api.constrains('plan_id', 'location_id', 'quantity', 'opening', 'replaces_id', 'inspection_id', 'ncr_id')
    def _check_scope(self):
        for row in self:
            _positive(self.env, row.quantity)
            if row.location_id.project_id != row.project_id or not (row.opening or '').strip():
                raise ValidationError(_('Give the installation position and a floor or zone of this project.'))
            if row.product_id.tracking == 'serial' and row.quantity != 1:
                raise ValidationError(_('Record each serialised window or assembly as one piece.'))
            if row.replaces_id and (row.replaces_id == row or row.replaces_id.project_id != row.project_id
                    or row.replaces_id.location_id != row.location_id or row.replaces_id.opening.strip().casefold() != row.opening.strip().casefold()):
                raise ValidationError(_('A replacement must retain the original project, floor and opening.'))
            for case in row.inspection_id | row.ncr_id:
                if case.project_id != row.project_id or case.wbs_id != row.plan_id.wbs_id or case.location_id != row.location_id:
                    raise ValidationError(_('Inspection and defect evidence must match the project, WBS and installation location.'))

    def _transition(self, values):
        # Private helper: ORM caller retains all record rules, no sudo capability.
        result = super().write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'material_installation.' + row.state, row,
                                               {'lot': row.lot_id.id, 'quantity': row.quantity})
        return result

    def action_install(self):
        refuse_read_only(self.env)
        require_role(self.env, EDITORS)
        for row in self:
            lock_records(row.project_id, budget=True, touch=True)
            lock_records(row.plan_id.wbs_id, budget=True, touch=True)
            lock_records(row, touch=True)
            row.plan_id._require_current()
            row.plan_id._validate_evidence(installation=True)
            line = row.issue_line_id
            line.check_access('read')
            lock_records(line.lot_id, budget=True, touch=True)
            release = row.batch_release_id
            demand = line.move_id.jakh_material_request_id
            if (row.state != 'draft' or line.state != 'done' or line.quantity <= 0 or not line.lot_id
                    or line.product_id != row.product_id or line.company_id != row.company_id
                    or line.move_id.jakh_material_return_id or line.location_id.usage != 'internal'
                    or line.location_dest_id.usage != 'inventory' or demand.project_id != row.project_id
                    or demand.wbs_id != row.plan_id.wbs_id or demand.location_id != row.location_id
                    or release.state != 'released' or release.project_id != row.project_id
                    or release.plan_id.product_id != row.product_id or release.lot_id != line.lot_id):
                raise UserError(_('Installation needs a completed issue to this floor and a released receipt of the same material lot or serial.'))
            active = self.search([('project_id', '=', row.project_id.id), ('state', 'in', ['installed', 'accepted', 'rejected'])])
            if any(item.location_id == row.location_id and item.opening.strip().casefold() == row.opening.strip().casefold() for item in active):
                raise UserError(_('This opening already has an installation. Record removal before replacement.'))
            if row.product_id.tracking == 'serial' and self.search_count([('lot_id', '=', line.lot_id.id), ('state', 'in', ['installed', 'accepted', 'rejected'])]):
                raise UserError(_('This serial number is already installed.'))
            if row.replaces_id and row.replaces_id.state != 'removed':
                raise UserError(_('Remove the previous installation before recording its replacement.'))
            returns = self.env['stock.move.line'].search([('move_id.origin_returned_move_id', '=', line.move_id.id),
                ('lot_id', '=', line.lot_id.id), ('state', '=', 'done')])
            returned = sum(item.uom_id._compute_quantity(item.quantity, line.uom_id) for item in returns)
            consumed = self.search([('issue_line_id', '=', line.id), '|', ('state', 'in', ['installed', 'accepted', 'rejected']),
                                    '&', ('state', '=', 'removed'), ('disposition', '=', 'scrap')])
            used = sum(consumed.mapped('quantity'))
            available = line.uom_id._compute_quantity(line.quantity - returned, row.plan_id.uom_id)
            if row.plan_id.uom_id.compare(used + row.quantity, available) > 0:
                raise UserError(_('Installed quantity exceeds this issue after recorded returns.'))
            receipt_used = self.search([('batch_release_id', '=', release.id), ('state', 'in', ['installed', 'accepted', 'rejected'])])
            receipt_quantity = release.receipt_line_id.uom_id._compute_quantity(release.receipt_line_id.quantity, row.plan_id.uom_id)
            if row.plan_id.uom_id.compare(sum(receipt_used.mapped('quantity')) + row.quantity, receipt_quantity) > 0:
                raise UserError(_('Installation exceeds the quantity covered by this receipt inspection.'))
            required = sum(row.plan_id.allocation_ids.filtered(lambda item: item.location_id == row.location_id).mapped('quantity'))
            installed = sum(active.filtered(lambda item: item.product_id == row.product_id and item.location_id == row.location_id).mapped('quantity'))
            if row.plan_id.uom_id.compare(installed + row.quantity, required) > 0:
                raise UserError(_('Installation exceeds the approved required quantity for this floor or zone.'))
            row._transition({'state': 'installed', 'installed_by': self.env.uid, 'installed_at': fields.Datetime.now()})
        return True

    def action_record_inspection(self):
        refuse_read_only(self.env)
        require_role(self.env, ['group_manager', 'group_quality'])
        for row in self:
            lock_records(row, touch=True)
            row.project_id._jakh_assert_open()
            if row.state not in ('installed', 'rejected'):
                raise UserError(_('Inspect an installed item or reinspect rejected work after correction.'))
            result = row.inspection_id.material_result
            if result not in ('accepted', 'rejected'):
                raise UserError(_('The inspection must explicitly accept or reject the installation.'))
            _check_inspection(row.inspection_id, row.plan_id, result, row.location_id, installation=row)
            if row.state == 'rejected' and (row.inspection_id in row.decision_ids.inspection_id
                    or row.decided_at and row.inspection_id.closed_at < row.decided_at):
                raise UserError(_('Reinspection needs a newly completed inspection; keep the original rejection in history.'))
            if result == 'rejected' and (not row.ncr_id or row.ncr_id.kind not in ('ncr', 'snag')):
                raise UserError(_('Link a defect or non-conformance before recording a rejection.'))
            self.env['jakh.material.installation.decision'].with_context(_material_decision=_DECISION).create({
                'installation_id': row.id, 'inspection_id': row.inspection_id.id, 'result': result,
                'decided_by': self.env.uid, 'decided_at': fields.Datetime.now()})
            row._transition({'state': result, 'decided_by': self.env.uid, 'decided_at': fields.Datetime.now()})
        return True

    def action_remove(self):
        refuse_read_only(self.env)
        require_role(self.env, ['group_manager', 'group_quality', 'group_project_manager'])
        for row in self:
            lock_records(row.plan_id.wbs_id, budget=True, touch=True)
            lock_records(row, touch=True)
            row.project_id._jakh_assert_open()
            if row.state not in ('installed', 'accepted', 'rejected') or not (row.removal_reason or '').strip() or not row.disposition:
                raise UserError(_('Give the removal reason and disposition for an installed item.'))
            if row.disposition != 'rework':
                movement = row.disposition_line_id
                movement.check_access('read')
                if (not movement or movement.state != 'done' or movement.product_id != row.product_id
                        or movement.company_id != row.company_id or movement.lot_id != row.lot_id
                        or movement.uom_id._compute_quantity(movement.quantity, row.plan_id.uom_id) < row.quantity):
                    raise UserError(_('Link the completed stock disposition for the same serial or lot and quantity.'))
                if row.disposition == 'return' and movement.move_id.origin_returned_move_id != row.issue_line_id.move_id:
                    raise UserError(_('Use the reviewed return of the original material issue.'))
                if row.disposition == 'scrap' and (not movement.move_id.is_scrap or movement.location_dest_id.usage != 'inventory'):
                    raise UserError(_('Link the completed native scrap operation; this action never posts a second stock or cost entry.'))
                if row.disposition == 'scrap':
                    returned = self.env['stock.move.line'].search([('move_id.origin_returned_move_id', '=', row.issue_line_id.move_id.id),
                        ('state', '=', 'done'), ('lot_id', '=', row.lot_id.id), ('location_dest_id', '=', movement.location_id.id)])
                    if sum(item.uom_id._compute_quantity(item.quantity, row.plan_id.uom_id) for item in returned) < row.quantity:
                        raise UserError(_('First reverse the original issue through its reviewed return to quarantine, then use native scrap there. Do not expense the installed item twice.'))
                others = self.search([('id', '!=', row.id), ('disposition_line_id', '=', movement.id), ('state', '=', 'removed')])
                if row.plan_id.uom_id.compare(sum(others.mapped('quantity')) + row.quantity,
                        movement.uom_id._compute_quantity(movement.quantity, row.plan_id.uom_id)) > 0:
                    raise UserError(_('This disposition quantity is already used by another removal.'))
            row._transition({'state': 'removed', 'removed_by': self.env.uid, 'removed_at': fields.Datetime.now()})
        return True

    def action_record_scrap_cost(self):
        """Reconcile an existing posted native expense; never create another journal."""
        refuse_read_only(self.env)
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self:
            lock_records(row, touch=True)
            if row.state != 'removed' or row.disposition != 'scrap':
                raise UserError(_('Record the completed removal and scrap before reconciling its posted cost.'))
            if row.loss_cost_entry_id:
                continue
            move = row.disposition_line_id.move_id
            journal = move.account_move_id
            expense = journal.line_ids.filtered(lambda line:
                line.account_id.account_type in ('expense', 'expense_direct_cost') and line.balance > 0)
            if (journal.state != 'posted' or len(expense) != 1 or move.quantity != row.quantity
                    or len(move.move_line_ids) != 1 or not move.is_scrap or journal.stock_move_ids != move):
                raise UserError(_('Finance must identify one posted native scrap expense for exactly this removed quantity.'))
            demand = row.issue_line_id.move_id.jakh_material_request_id
            entry = self.env['jakh.project.control.entry']._record(name=move.reference or row.opening,
                company=row.company_id, project=row.project_id, wbs=row.plan_id.wbs_id, entry_type='actual_cost',
                amount=expense.balance, quantity=row.quantity, source_model=move._name, source_id=move.id,
                source_key='stock.move:%s:material_scrap' % move.id, entry_date=journal.date,
                contract=demand.contract_line_id.contract_id, contract_line=demand.contract_line_id,
                location=row.location_id, discipline=demand.discipline_id, cost_type='material', cost_source='loss')
            entry._attach_posting(expense)
            charged = expense.sudo()
            # A supplier's price that arrived before this step is posted already. The project takes it with the loss.
            later = self.env['account.move.line'].sudo().search([
                ('stock_move_id', '=', move.id), ('parent_state', '=', 'posted'), ('move_id', '!=', journal.id)]).move_id
            for change in later:
                charged |= change.line_ids.filtered(
                    lambda line, move=move, account=expense.account_id: line.stock_move_id == move and line.account_id == account)
                move.sudo()._jakh_charge_price_change(change)
            account = row.project_id.sudo().account_id
            if account:
                charged.with_context(_jakh_material_posting=_MATERIAL_POST).analytic_distribution = {str(account.id): 100}
            super(MaterialInstallation, row).write({'loss_cost_entry_id': entry.id})
        return True


_DECISION = object()


class MaterialInstallationDecision(models.Model):
    _name = 'jakh.material.installation.decision'
    _description = 'Immutable material installation inspection decision'
    _check_company_auto = True
    installation_id = fields.Many2one('jakh.material.installation', required=True, check_company=True, ondelete='restrict')
    company_id = fields.Many2one(related='installation_id.company_id', store=True)
    inspection_id = fields.Many2one('jakh.assurance.case', required=True, check_company=True, ondelete='restrict')
    result = fields.Selection([('accepted', 'Accepted'), ('rejected', 'Rejected')], required=True)
    decided_by = fields.Many2one('res.users', required=True)
    decided_at = fields.Datetime(required=True)
    _unique_inspection = models.Constraint('UNIQUE(inspection_id)', 'An installation inspection cannot be reused for a different item or decision.')

    @api.model_create_multi
    def create(self, values):
        if self.env.context.get('_material_decision') is not _DECISION:
            raise AccessError(_('Inspection decisions are recorded only through installation actions.'))
        return super().create(values)

    def write(self, values):
        raise AccessError(_('Inspection decision history is immutable.'))

    def unlink(self):
        raise AccessError(_('Retain every inspection decision.'))


class PlannedPurchase(models.Model):
    _inherit = 'jakh.purchase.request'

    def action_release(self):
        for request in self:
            lock_records(request.wbs_id, budget=True, touch=True)
            for line in request.line_ids:
                plan = self.env['jakh.material.plan']._for_demand(request.wbs_id, line.product_id)
                if not plan:
                    continue
                plan._require_current()
                if line.uom_id != plan.uom_id:
                    raise UserError(_('Controlled material procurement must use the approved plan stock unit.'))
                ordered = self.env['purchase.order.line'].search([('order_id.jakh_request_id.wbs_id', '=', request.wbs_id.id),
                    ('product_id', '=', line.product_id.id), ('order_id.state', '!=', 'cancel'),
                    ('order_id.jakh_request_id', '!=', request.id)])
                quantity = sum(item.uom_id._compute_quantity(item._jakh_expected_quantity(), plan.uom_id) for item in ordered)
                quantity += sum(request.line_ids.filtered(lambda item: item.product_id == line.product_id).mapped('quantity'))
                if plan.uom_id.compare(quantity, plan.gross_quantity) > 0:
                    raise UserError(_('Procurement exceeds the approved material plan including allowance and spares. Review the budget and plan revision.'))
        return super().action_release()


class PlannedMaterialIssue(models.Model):
    _inherit = 'stock.move'

    def _action_done(self, *args, **kwargs):
        for move in self.filtered(lambda item: item.jakh_material_request_id and not item.jakh_material_return_id):
            demand = move.jakh_material_request_id
            lock_records(demand.wbs_id, budget=True, touch=True)
            plan = self.env['jakh.material.plan']._for_demand(demand.wbs_id, move.product_id)
            if not plan:
                continue
            plan._require_current()
            reserved = self.search([('jakh_material_request_id.wbs_id', '=', demand.wbs_id.id),
                ('product_id', '=', move.product_id.id), ('state', '!=', 'cancel')])
            quantity = 0
            for item in reserved:
                if item.jakh_material_return_id and item.state != 'done':
                    continue
                amount = item.quantity if item.state == 'done' else item.product_uom_qty
                quantity += (-1 if item.jakh_material_return_id else 1) * item.uom_id._compute_quantity(amount, plan.uom_id)
            losses = self.env['jakh.material.installation'].search([('plan_id.wbs_id', '=', demand.wbs_id.id),
                ('product_id', '=', move.product_id.id), ('state', '=', 'removed'), ('disposition', '=', 'scrap')])
            quantity += sum(losses.mapped('quantity'))
            if plan.uom_id.compare(quantity, plan.gross_quantity - plan.spare_quantity) > 0:
                raise UserError(_('Material issues exceed the installation quantity and approved allowance. Maintenance spares remain reserved.'))
            for line in move.move_line_ids.filtered(lambda item: item.quantity > 0):
                release = self.env['jakh.material.batch.release'].search([('project_id', '=', demand.project_id.id),
                    ('plan_id.wbs_id', '=', demand.wbs_id.id), ('lot_id', '=', line.lot_id.id), ('state', '=', 'released')], limit=1)
                if not line.lot_id or not release:
                    raise UserError(_('This lot or serial is on quality hold. Release its receipt inspection before issue.'))
                released = self.env['jakh.material.batch.release'].search([('project_id', '=', demand.project_id.id),
                    ('plan_id.wbs_id', '=', demand.wbs_id.id), ('lot_id', '=', line.lot_id.id), ('state', '=', 'released')])
                released_quantity = sum(item.receipt_line_id.uom_id._compute_quantity(item.receipt_line_id.quantity, plan.uom_id) for item in released)
                lot_issues = self.env['stock.move.line'].search([('move_id.jakh_material_request_id.wbs_id', '=', demand.wbs_id.id),
                    ('lot_id', '=', line.lot_id.id), ('state', '!=', 'cancel')])
                lot_quantity = sum((-1 if item.move_id.jakh_material_return_id else 1) * item.uom_id._compute_quantity(item.quantity, plan.uom_id)
                    for item in lot_issues if not item.move_id.jakh_material_return_id or item.state == 'done')
                if plan.uom_id.compare(lot_quantity, released_quantity) > 0:
                    raise UserError(_('Issue quantity exceeds the inspected and released quantity of this lot or serial.'))
        return super()._action_done(*args, **kwargs)


class MaterialBudgetNavigation(models.Model):
    _inherit = 'jakh.wbs.budget.line'
    material_plan_ids = fields.One2many('jakh.material.plan', 'budget_line_id', string='Material plan history')
    active_material_plan_id = fields.Many2one('jakh.material.plan', compute='_compute_material_plan', string='Approved material plan')
    plan_waste_percent = fields.Float(related='active_material_plan_id.waste_percent', string='Approved plan allowance (%)')

    @api.depends('material_plan_ids.state')
    def _compute_material_plan(self):
        for row in self:
            row.active_material_plan_id = row.material_plan_ids.filtered(lambda plan: plan.state == 'approved')[:1]

    @api.depends('material_plan_ids.state', 'material_plan_ids.allocation_ids.quantity', 'material_plan_ids.waste_percent',
                 'material_plan_ids.installation_ids.state', 'material_plan_ids.installation_ids.disposition',
                 'material_plan_ids.installation_ids.quantity', 'product_id', 'wbs_id', 'quantity')
    def _compute_material_use(self):
        super()._compute_material_use()
        for line in self.filtered('active_material_plan_id'):
            plan = line.active_material_plan_id
            lost = sum(line.material_plan_ids.installation_ids.filtered(
                lambda item: item.state == 'removed' and item.disposition == 'scrap').mapped('quantity'))
            used = line.issued_quantity + lost
            permitted = plan.net_quantity + plan.waste_quantity
            line.issued_quantity = used
            line.remaining_quantity = permitted - used
            line.usage_percent = used / permitted * 100 if permitted else 0
            line.over_budget = line.uom_id.compare(used, permitted) > 0

    def write(self, values):
        if set(values) & {'product_id', 'uom_id', 'wbs_id'} and self.env['jakh.material.plan'].sudo().search_count([
                ('budget_line_id', 'in', self.ids), ('state', '!=', 'draft')]):
            raise UserError(_('Submitted material plans retain their product, unit and WBS identity. Create a separate budget line for a different material.'))
        return super().write(values)

    def action_open_material_plans(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': _('Material plan and budget basis'), 'res_model': 'jakh.material.plan',
                'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('budget_line_id', '=', self.id)], 'context': {'default_budget_line_id': self.id}}
