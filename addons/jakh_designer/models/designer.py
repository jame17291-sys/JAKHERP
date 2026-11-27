import copy

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..schema import LINK_TARGETS, VISIBILITY, export_xml, field_name, inherited_arch, iter_fields, validate_layout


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

    def _screen(self, model):
        """The published custom screen whose record type is `model`, if any."""
        if not isinstance(model, str) or not model.startswith('x_jakh_s'):
            return self.env['jakh.designer.screen']
        return self.env['jakh.designer.screen'].sudo().search([('model_id.model', '=', model)], limit=1)

    def _company_field(self, model):
        """The field holding a record's company: a custom screen keeps it in x_company_id."""
        return 'x_company_id' if self._screen(model) else 'company_id'

    def _base_view(self, model):
        """The form a design extends: a supported business form or a custom screen's own form."""
        if isinstance(model, str) and model in TARGETS:
            return self.env.ref(TARGETS[model][1])
        return self._screen(model).form_view_id or None

    def _target(self, model):
        self._guard()
        view = self._base_view(model)
        if not view:
            raise ValidationError(self.env._('This model is outside the supported designer scope.'))
        self.env[model].check_access('read')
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
    def studio_models(self):
        """Forms Form Designer can change and models Report Builder can report on, for the
        Studio shortcuts on forms and lists. Settings administrators only."""
        self._guard()
        # Report Builder offers the same models as Form Designer (its catalog builds on this one).
        # Every page load asks this for administrators: the model check only, not the whole
        # catalog's states, designs and link targets (performance review, 15 November 2026).
        models_ = sorted({model for model, _label, _xmlid, _is_screen in self._catalog_entries()})
        return {'forms': models_, 'reports': models_}

    def _catalog_entries(self):
        """(model, label, base XML ID, is a custom screen) of the forms the user may design: the
        supported business forms, then the published custom screens (Screen Builder)."""
        entries = [(model, self.env._(label), xmlid, False) for model, (label, xmlid) in TARGETS.items()]
        entries += [(screen.model_id.model, screen.name, False, True) for screen in
                    self.env['jakh.designer.screen'].sudo().search([('model_id', '!=', False)])]
        allowed = []
        for entry in entries:
            try:
                self._target(entry[0])
            except AccessError:
                continue
            allowed.append(entry)
        return allowed

    @api.model
    def get_catalog(self):
        self._guard()
        models_ = [{'model': model, 'label': label, 'base_xmlid': xmlid, 'screen': is_screen,
                    'amounts': bool(self._currency_field(model)), 'states': self._states(model)}
                   for model, label, xmlid, is_screen in self._catalog_entries()]
        return {'models': models_, 'designs': [self._payload(row) for row in self.search([('target_model', 'in', [entry['model'] for entry in models_])])],
                'link_targets': self._link_targets(),
                'scope': 'customer_database', 'company': self.env.company.display_name}

    def _link_targets(self):
        """The supported link targets installed here that this administrator can read."""
        IrModel = self.env['ir.model']
        return [{'model': model, 'label': IrModel._get(model).name} for model in LINK_TARGETS
                if model in self.env and self.env[model].has_access('read')]

    def _currency_field(self, model):
        """The form's own currency field an amount uses, or None when the form has none."""
        for name in ('currency_id', 'company_currency_id'):
            field = self.env[model]._fields.get(name)
            if field and field.type == 'many2one' and field.comodel_name == 'res.currency':
                return name
        return None

    def _states(self, model):
        """The status steps a condition may use: only when the supported form shows the status."""
        described = self.env[model].fields_get(['state'], attributes=['type', 'selection']).get('state')
        if not described or described['type'] != 'selection':
            return []
        if not self._base_view(model)._get_combined_arch().xpath('//field[@name="state"]'):
            return []
        return [{'value': value, 'label': label} for value, label in described['selection']]

    def _check_targets(self, design, layout):
        """Links point at installed, readable record types; amounts need the form's currency."""
        available = {entry['model'] for entry in self._link_targets()}
        for item in iter_fields(layout):
            if item['type'] == 'many2one' and item['target'] not in available:
                raise ValidationError(self.env._('This link field points at a record type that is not available here.'))
            if item['type'] == 'monetary' and not self._currency_field(design.target_model):
                raise ValidationError(self.env._('Amount fields need a form with its own currency.'))
            for key in ('show_if', 'require_if'):
                condition = item.get(key)
                if isinstance(condition, dict) and condition['field'] == 'state':
                    steps = {step['value'] for step in self._states(design.target_model)}
                    if condition['value'] not in steps:
                        raise ValidationError(self.env._('This form does not show a status with that step.'))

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
        name = TARGETS[model][0] if model in TARGETS else self._screen(model).name
        design = super(JakhDesign, self.sudo()).create({'name': name, 'target_model': model,
            'base_view_id': view.id, 'draft_layout': layout, 'company_id': self.env.company.id})
        return self._payload(design)

    @api.model
    def save_draft(self, design_id, expected_version, layout):
        design = self._locked(design_id, expected_version)
        canonical = self._validate(layout)
        self._check_field_identities(design, canonical)
        self._check_targets(design, canonical)
        design._internal_write({'draft_layout': canonical, 'version': design.version + 1})
        return self._payload(design)

    def _check_field_identities(self, design, layout):
        registered = design.registered_fields or {}
        for item in iter_fields(layout):
            previous = registered.get(item['id'])
            if previous and any(previous.get(key) != item.get(key) for key in ('type', 'visibility', 'options', 'target')):
                raise ValidationError(self.env._('Published field types, access groups, choices and links are immutable. Add a new field instead.'))

    def _ensure_fields(self, design, layout):
        self._check_field_identities(design, layout)
        self._check_targets(design, layout)
        registered = copy.deepcopy(design.registered_fields or {})
        metadata = self.env['ir.model.fields'].sudo()
        for item in iter_fields(layout):
            name = field_name(design.id, item['id'])
            existing = metadata.search([('model', '=', design.target_model), ('name', '=', name)], limit=1)
            if item['id'] in registered:
                if (not existing or existing.state != 'manual' or existing.ttype != item['type']
                        or (item['type'] == 'many2one' and existing.relation != item['target'])):
                    raise ValidationError(self.env._('A published custom field was changed outside Form Designer.'))
                expected_group = self.env.ref(VISIBILITY[item['visibility']])
                if set(existing.groups.ids) != {expected_group.id}:
                    raise ValidationError(self.env._('Custom field access groups changed outside Form Designer.'))
                continue
            if existing or name in self.env[design.target_model]._fields:
                raise ValidationError(self.env._('A custom field name conflicts with another customization.'))
            values = {'name': name, 'model_id': self.env['ir.model']._get_id(design.target_model),
                'field_description': item['label'], 'ttype': item['type'], 'state': 'manual',
                'required': False, 'readonly': False, 'copied': False,
                'groups': [(6, 0, [self.env.ref(VISIBILITY[item['visibility']]).id])]}
            spec = copy.deepcopy(item)
            if item['type'] == 'selection':
                values['selection_ids'] = [(0, 0, {'value': option['value'], 'name': option['label'], 'sequence': index})
                                           for index, option in enumerate(item['options'])]
            elif item['type'] == 'many2one':
                values.update(relation=item['target'], on_delete='set null')
            elif item['type'] == 'monetary':
                spec['currency_field'] = values['currency_field'] = self._currency_field(design.target_model)
            metadata.create(values)
            registered[item['id']] = spec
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
        if design.target_model not in TARGETS:
            raise UserError(self.env._('XML export covers the supported business forms; a custom screen is not exported yet.'))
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
