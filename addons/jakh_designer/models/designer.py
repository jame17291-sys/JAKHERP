import copy

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..schema import VISIBILITY, export_xml, field_name, inherited_arch, iter_fields, validate_layout


# Additive customization only: never replace headers, existing fields, smart
# buttons or approval controls. Users/security/automation/transients are excluded.
TARGETS = {
    'jakh.estimate': ('Tender studies', 'jakh_estimate.view_estimate_form'),
    'jakh.project.contract': ('Project contracts', 'jakh_operations.contract_form'),
    'jakh.purchase.request': ('Purchase requests', 'jakh_operations.request_form'),
    'jakh.payment.certificate': ('Owner certificates', 'jakh_operations.certificate_form'),
    'jakh.wbs': ('WBS and budgets', 'jakh_core.view_wbs_form'),
    'jakh.document': ('Drawings and specifications', 'jakh_assurance.view_document_form'),
    'jakh.assurance.case': ('Quality and HSE', 'jakh_assurance.view_case_form'),
    'sale.order': ('Sales orders', 'sale.view_order_form'),
    'purchase.order': ('Purchase orders', 'purchase.purchase_order_form'),
    'project.project': ('Projects', 'project.edit_project'),
    'crm.lead': ('Opportunities', 'crm.crm_lead_view_form'),
    'account.move': ('Invoices and journal entries', 'account.view_move_form'),
}


class JakhDesign(models.Model):
    _name = 'jakh.designer.design'
    _description = 'JAKH Controlled Form Design'
    _order = 'name, id'

    name = fields.Char(required=True, readonly=True)
    target_model = fields.Char(required=True, readonly=True, index=True)
    base_view_id = fields.Many2one('ir.ui.view', required=True, readonly=True, ondelete='restrict')
    draft_layout = fields.Json(required=True, readonly=True)
    registered_fields = fields.Json(default=dict, readonly=True)
    version = fields.Integer(default=1, readonly=True)
    published_revision_id = fields.Many2one('jakh.designer.revision', readonly=True, ondelete='restrict')
    revision_ids = fields.One2many('jakh.designer.revision', 'design_id', readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)

    _one_per_model = models.Constraint('UNIQUE(target_model)', 'A model already has a form design.')

    def _guard(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only Settings administrators can use Form Designer.'))

    def _target(self, model):
        self._guard()
        if not isinstance(model, str) or model not in TARGETS:
            raise ValidationError(self.env._('This model is outside the supported designer scope.'))
        self.env[model].check_access('read')
        view = self.env.ref(TARGETS[model][1])
        if view.model != model or view.type != 'form' or view.inherit_id:
            raise ValidationError(self.env._('The supported base form is not available.'))
        if not view._get_combined_arch().xpath('/form/sheet'):
            raise ValidationError(self.env._('The supported form needs a sheet.'))
        return view

    def _locked(self, design_id, expected_version=None):
        self._guard()
        if type(design_id) is not int or design_id < 1:
            raise ValidationError(self.env._('Invalid design.'))
        design = self.browse(design_id).exists()
        if not design:
            raise UserError(self.env._('The form design no longer exists.'))
        design.check_access('read')
        self._target(design.target_model)
        self.env.cr.execute('SELECT id FROM jakh_designer_design WHERE id = %s FOR UPDATE', [design.id])
        design.invalidate_recordset()
        if expected_version is not None and (
                type(expected_version) is not int or expected_version != design.version):
            raise UserError(self.env._('Another administrator changed this design. Reload before saving.'))
        return design

    def _validate(self, layout):
        try:
            return validate_layout(layout)
        except (ValueError, TypeError) as error:
            raise ValidationError(str(error)) from error

    def _internal_write(self, values):
        # Never trust a context flag as authorization for protected metadata.
        return super(JakhDesign, self.sudo()).write(values)

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._('Use the controlled Form Designer actions.'))

    def write(self, values):
        raise AccessError(self.env._('Use the controlled Form Designer actions.'))

    def unlink(self):
        raise AccessError(self.env._('Design history and custom field data cannot be deleted here.'))

    @api.model
    def get_catalog(self):
        self._guard()
        models_ = []
        for model, (label, xmlid) in TARGETS.items():
            try:
                self._target(model)
            except AccessError:
                continue
            models_.append({'model': model, 'label': self.env._(label), 'base_xmlid': xmlid})
        return {'models': models_, 'designs': [self._payload(row) for row in self.search([('target_model', 'in', [entry['model'] for entry in models_])])],
                'scope': 'customer_database', 'company': self.env.company.display_name}

    def _payload(self, design):
        return {'id': design.id, 'name': design.name, 'model': design.target_model,
            'version': design.version, 'layout': copy.deepcopy(design.draft_layout),
            'registered_fields': copy.deepcopy(design.registered_fields or {}),
            'published_revision_id': design.published_revision_id.id or False,
            'history': [{'id': row.id, 'version': row.number, 'operation': row.operation,
                'actor': row.create_uid.display_name,
                'at': fields.Datetime.to_string(row.create_date),
                'has_view': bool(row.view_id)} for row in design.revision_ids.sorted('id', reverse=True)]}

    @api.model
    def create_design(self, model):
        view = self._target(model)
        existing = self.search([('target_model', '=', model)], limit=1)
        if existing:
            return self._payload(existing)
        layout = {'schema': 1, 'tabs': [{'id': 'tab_details', 'label': self.env._('Additional details'),
            'sections': [{'id': 'section_details', 'label': self.env._('Custom information'), 'fields': []}]}]}
        design = super(JakhDesign, self.sudo()).create({'name': TARGETS[model][0], 'target_model': model,
            'base_view_id': view.id, 'draft_layout': layout, 'company_id': self.env.company.id})
        return self._payload(design)

    @api.model
    def save_draft(self, design_id, expected_version, layout):
        design = self._locked(design_id, expected_version)
        canonical = self._validate(layout)
        self._check_field_identities(design, canonical)
        design._internal_write({'draft_layout': canonical, 'version': design.version + 1})
        return self._payload(design)

    def _check_field_identities(self, design, layout):
        registered = design.registered_fields or {}
        for item in iter_fields(layout):
            previous = registered.get(item['id'])
            if previous and any(previous[key] != item[key] for key in ('type', 'visibility')):
                raise ValidationError(self.env._('Published field types and access groups are immutable. Add a new field instead.'))

    def _ensure_fields(self, design, layout):
        self._check_field_identities(design, layout)
        registered = copy.deepcopy(design.registered_fields or {})
        metadata = self.env['ir.model.fields'].sudo()
        for item in iter_fields(layout):
            name = field_name(design.id, item['id'])
            existing = metadata.search([('model', '=', design.target_model), ('name', '=', name)], limit=1)
            if item['id'] in registered:
                if not existing or existing.state != 'manual' or existing.ttype != item['type']:
                    raise ValidationError(self.env._('A published custom field was changed outside Form Designer.'))
                expected_group = self.env.ref(VISIBILITY[item['visibility']])
                if set(existing.groups.ids) != {expected_group.id}:
                    raise ValidationError(self.env._('Custom field access groups changed outside Form Designer.'))
                continue
            if existing or name in self.env[design.target_model]._fields:
                raise ValidationError(self.env._('A custom field name conflicts with another customization.'))
            metadata.create({'name': name, 'model_id': self.env['ir.model']._get_id(design.target_model),
                'field_description': item['label'], 'ttype': item['type'], 'state': 'manual',
                'required': False, 'readonly': False, 'copied': False,
                'groups': [(6, 0, [self.env.ref(VISIBILITY[item['visibility']]).id])]})
            registered[item['id']] = copy.deepcopy(item)
        return registered

    def _revision(self, design, operation, layout, view):
        revision = super(JakhDesignRevision, self.env['jakh.designer.revision'].sudo()).create({
            'design_id': design.id, 'number': design.version + 1, 'operation': operation,
            'layout': copy.deepcopy(layout), 'view_id': view.id if view else False,
            'company_id': self.env.company.id})
        design._internal_write({'published_revision_id': revision.id if view else False,
            'draft_layout': layout, 'version': design.version + 1})
        return revision

    @api.model
    def publish_design(self, design_id, expected_version, confirm_database_scope=False):
        design = self._locked(design_id, expected_version)
        if confirm_database_scope is not True:
            raise UserError(self.env._('Confirm that publishing changes forms across this customer database.'))
        layout = self._validate(design.draft_layout)
        if not list(iter_fields(layout)):
            raise ValidationError(self.env._('Add at least one custom field before publishing.'))
        registered = self._ensure_fields(design, layout)
        old = design.published_revision_id.view_id
        if old:
            old.sudo().write({'active': False})
        # Native view creation runs native XML/schema/field validation in the same
        # transaction. A failure rolls back fields, old activation and history.
        view = self.env['ir.ui.view'].sudo().create({'name': f'jakh.designer.{design.id}.v{design.version + 1}',
            'model': design.target_model, 'inherit_id': design.base_view_id.id,
            'mode': 'extension', 'priority': 99, 'arch_db': inherited_arch(design.id, layout)})
        design._internal_write({'registered_fields': registered})
        self._revision(design, 'publish', layout, view)
        return self._payload(design)

    @api.model
    def revert_design(self, design_id, expected_version, revision_id=False, confirm_database_scope=False):
        design = self._locked(design_id, expected_version)
        if confirm_database_scope is not True:
            raise UserError(self.env._('Confirm the customer database scope before reverting.'))
        revision = self.env['jakh.designer.revision']
        if revision_id:
            if type(revision_id) is not int:
                raise ValidationError(self.env._('Invalid revision.'))
            revision = revision.browse(revision_id).exists()
            if not revision or revision.design_id != design or not revision.view_id:
                raise ValidationError(self.env._('Choose a published revision of this form.'))
        current = design.published_revision_id.view_id
        if current:
            current.sudo().write({'active': False})
        if revision:
            self._ensure_fields(design, revision.layout)
            revision.view_id.sudo().write({'active': True})
            self._revision(design, 'revert', revision.layout, revision.view_id)
        else:
            self._revision(design, 'disable', design.draft_layout, False)
        return self._payload(design)

    @api.model
    def export_design(self, design_id):
        design = self._locked(design_id)
        if not design.published_revision_id:
            raise UserError(self.env._('Publish a design before exporting it.'))
        layout = design.published_revision_id.layout
        xml = export_xml(design.id, design.name, design.target_model, TARGETS[design.target_model][1],
                         layout, design.registered_fields or {})
        return {'filename': f'jakh-form-{design.id}.xml', 'xml': xml}


class JakhDesignRevision(models.Model):
    _name = 'jakh.designer.revision'
    _description = 'JAKH Form Publication Audit'
    _order = 'id desc'

    design_id = fields.Many2one('jakh.designer.design', required=True, readonly=True, ondelete='restrict')
    number = fields.Integer(required=True, readonly=True)
    operation = fields.Selection([('publish', 'Published'), ('revert', 'Reverted'), ('disable', 'Disabled')], required=True, readonly=True)
    layout = fields.Json(required=True, readonly=True)
    view_id = fields.Many2one('ir.ui.view', readonly=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', required=True, readonly=True)

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._('Publication history is managed by Form Designer.'))

    def write(self, values):
        raise AccessError(self.env._('Publication history is immutable.'))

    def unlink(self):
        raise AccessError(self.env._('Publication history is immutable.'))
