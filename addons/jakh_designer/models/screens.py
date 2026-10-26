"""Custom screens: a new record type with its own list, form and menu, from reviewed choices.

The record type is a native custom model (x_jakh_s<id>) with a title, a company and an
archive flag, and the chatter for notes and attachments; its form fields are added in Form
Designer like any supported form. Access is native (ir.access): a permission for each reviewed
JAKH role and one company restriction. Records are archived, never deleted; a screen is hidden,
never removed.
"""
import copy

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..schema import SCREEN_GROUPS, SCREEN_MENUS, screen_arches, screen_model, validate_screen

MENU_PARENTS = {'custom': 'jakh_designer.menu_custom_screens', 'assurance': 'jakh_core.menu_assurance',
                'estimates': 'jakh_estimate.menu_estimates', 'reports': 'jakh_core.menu_reports'}
ACCESS_GROUPS = {'everyone': 'base.group_user', 'manager': 'jakh_core.group_manager',
                 'project_manager': 'jakh_core.group_project_manager', 'technical': 'jakh_core.group_technical',
                 'quality': 'jakh_core.group_quality', 'estimator': 'jakh_core.group_estimator',
                 'commercial': 'jakh_core.group_commercial', 'commercial_reviewer': 'jakh_core.group_commercial_reviewer',
                 'planner': 'jakh_core.group_planner', 'procurement': 'jakh_core.group_procurement',
                 'storekeeper': 'jakh_core.group_storekeeper', 'plant': 'jakh_core.group_plant',
                 'document_controller': 'jakh_core.group_document_controller',
                 'finance': 'jakh_core.group_finance', 'auditor': 'jakh_core.group_auditor'}
assert set(MENU_PARENTS) == set(SCREEN_MENUS) and set(ACCESS_GROUPS) == set(SCREEN_GROUPS)


class JakhDesignerScreen(models.Model):
    _name = 'jakh.designer.screen'
    _description = 'JAKH Custom Screen'
    _order = 'name, id'

    name = fields.Char(required=True, readonly=True)
    definition = fields.Json(required=True, readonly=True)
    version = fields.Integer(default=1, readonly=True)
    model_id = fields.Many2one('ir.model', readonly=True, ondelete='set null')
    form_view_id = fields.Many2one('ir.ui.view', readonly=True, ondelete='restrict')
    list_view_id = fields.Many2one('ir.ui.view', readonly=True, ondelete='restrict')
    search_view_id = fields.Many2one('ir.ui.view', readonly=True, ondelete='restrict')
    action_id = fields.Many2one('ir.actions.act_window', readonly=True, ondelete='restrict')
    menu_id = fields.Many2one('ir.ui.menu', readonly=True, ondelete='restrict')
    # The ir.access records this screen manages (its permissions and its company restriction).
    access_record_ids = fields.Json(default=list, readonly=True)
    hidden = fields.Boolean(default=False, readonly=True)
    published_definition = fields.Json(readonly=True)
    revision_ids = fields.One2many('jakh.designer.screen.revision', 'screen_id', readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)

    def _guard(self):
        self.env['jakh.designer.design']._guard()

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._('Use the controlled Screen Builder actions.'))

    def write(self, values):
        raise AccessError(self.env._('Use the controlled Screen Builder actions.'))

    def unlink(self):
        raise AccessError(self.env._('Custom screens and their records cannot be deleted here.'))

    def _internal_write(self, values):
        return super(JakhDesignerScreen, self.sudo()).write(values)

    # ---------------------------------------------------------------- catalog and payloads

    def _design(self):
        return self.env['jakh.designer.design'].search([('target_model', '=', self.model_id.model)], limit=1) if self.model_id else None

    def _published_fields(self):
        design = self._design()
        return (design, copy.deepcopy(design.registered_fields or {})) if design else (None, {})

    def _payload(self):
        design, registered = self._published_fields()
        return {'id': self.id, 'name': self.name, 'version': self.version, 'definition': copy.deepcopy(self.definition),
                'model': self.model_id.model or False, 'published': bool(self.model_id), 'hidden': self.hidden,
                'design_id': design.id if design else False,
                'fields': [{'id': key, 'label': spec['label'], 'type': spec['type'], 'visibility': spec['visibility']}
                           for key, spec in registered.items()],
                'history': [{'id': row.id, 'version': row.number, 'operation': row.operation,
                             'actor': row.create_uid.display_name, 'at': fields.Datetime.to_string(row.create_date)}
                            for row in self.revision_ids.sorted('id', reverse=True)]}

    @api.model
    def get_screen_catalog(self):
        self._guard()
        everyone = self.env._('All internal users')
        return {'screens': [row._payload() for row in self.search([])],
                'menus': [{'key': key, 'label': self.env.ref(xmlid).name} for key, xmlid in MENU_PARENTS.items()],
                'groups': [{'key': key, 'label': everyone if key == 'everyone' else self.env.ref(xmlid).name,
                            'read_only': key == 'auditor'} for key, xmlid in ACCESS_GROUPS.items()],
                'max_columns': 8, 'company': self.env.company.display_name}

    def _locked(self, screen_id, expected_version=None):
        self._guard()
        if type(screen_id) is not int or screen_id < 1:
            raise ValidationError(self.env._('Invalid screen.'))
        screen = self.browse(screen_id).exists()
        if not screen:
            raise UserError(self.env._('The custom screen no longer exists.'))
        self.env.cr.execute('SELECT id FROM jakh_designer_screen WHERE id = %s FOR UPDATE', [screen.id])
        screen.invalidate_recordset()
        if expected_version is not None and (type(expected_version) is not int or expected_version != screen.version):
            raise UserError(self.env._('Another administrator changed this screen. Reload before saving.'))
        return screen

    def _validate(self, definition):
        _design, registered = self._published_fields()
        try:
            return validate_screen(definition, list(registered))
        except (ValueError, TypeError) as error:
            raise ValidationError(str(error)) from error

    # ---------------------------------------------------------------- drafts

    @api.model
    def create_screen(self, label):
        self._guard()
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise ValidationError(self.env._('Name the screen in 1 to 100 characters.'))
        definition = {'schema': 1, 'label': label.strip(), 'title_label': self.env._('Name'), 'menu': 'custom',
                      'readers': ['everyone'], 'editors': ['everyone'], 'columns': []}
        screen = super(JakhDesignerScreen, self.sudo()).create({
            'name': label.strip(), 'definition': validate_screen(definition, []), 'company_id': self.env.company.id})
        return screen._payload()

    @api.model
    def save_screen(self, screen_id, expected_version, definition):
        screen = self._locked(screen_id, expected_version)
        canonical = screen._validate(definition)
        screen._internal_write({'definition': canonical, 'name': canonical['label'], 'version': screen.version + 1})
        return screen._payload()

    # ---------------------------------------------------------------- publication

    @api.model
    def publish_screen(self, screen_id, expected_version, confirm_database_scope=False):
        screen = self._locked(screen_id, expected_version)
        if confirm_database_scope is not True:
            raise UserError(self.env._('Confirm that publishing adds this screen across this customer database.'))
        definition = screen._validate(screen.definition)
        if not screen.model_id:
            screen._create_record_type(definition)
        screen._apply_access(definition)
        if not screen._design():
            # Its form joins Form Designer, where the screen's own fields are added.
            self.env['jakh.designer.design'].create_design(screen.model_id.model)
        design, registered = screen._published_fields()
        archived = self.env._('Archived')
        arches = screen_arches(screen.id, definition, design.id if design else None, registered, archived)
        sudo = self.env['ir.model.fields'].sudo()
        sudo.search([('model_id', '=', screen.model_id.id), ('name', '=', 'x_name')]).write(
            {'field_description': definition['title_label']})
        screen.model_id.sudo().write({'name': definition['label']})
        for kind in ('form', 'list', 'search'):
            screen[f'{kind}_view_id'].sudo().write({'arch_db': arches[kind]})
        screen._translate_archived(archived)
        screen.action_id.sudo().write({'name': definition['label']})
        screen.menu_id.sudo().write({'name': definition['label'], 'active': True,
                                     'parent_id': self.env.ref(MENU_PARENTS[definition['menu']]).id,
                                     'group_ids': [(6, 0, screen._groups(definition['readers']).ids)]})
        screen._internal_write({'published_definition': definition, 'hidden': False})
        screen._revision('publish', definition)
        return screen._payload()

    def _groups(self, keys):
        groups = self.env['res.groups']
        for key in keys:
            groups |= self.env.ref(ACCESS_GROUPS[key])
        return groups | self.env.ref('base.group_system')

    def _create_record_type(self, definition):
        model_name = screen_model(self.id)
        if model_name in self.env or self.env['ir.model'].sudo().search_count([('model', '=', model_name)]):
            raise ValidationError(self.env._('A record type with this screen\'s name already exists.'))
        model = self.env['ir.model'].sudo().create({
            'name': definition['label'], 'model': model_name, 'state': 'manual', 'order': 'id desc',
            'is_mail_thread': True, 'is_mail_activity': True,   # notes, attachments and to-dos
            'field_id': [
                (0, 0, {'name': 'x_name', 'field_description': definition['title_label'], 'ttype': 'char',
                        'required': True, 'copied': True, 'state': 'manual'}),
                (0, 0, {'name': 'x_company_id', 'field_description': 'Company', 'ttype': 'many2one',
                        'relation': 'res.company', 'required': True, 'on_delete': 'restrict', 'state': 'manual'}),
                (0, 0, {'name': 'x_active', 'field_description': 'Active', 'ttype': 'boolean', 'state': 'manual'})]})
        self.env['ir.default'].sudo().set(model_name, 'x_active', True)
        arches = screen_arches(self.id, definition)
        views = self.env['ir.ui.view'].sudo()
        created = {kind: views.create({'name': f'jakh.screen.{self.id}.{kind}', 'model': model_name, 'type': kind,
                                       'mode': 'primary', 'priority': 16, 'arch_db': arches[kind]})
                   for kind in ('form', 'list', 'search')}
        action = self.env['ir.actions.act_window'].sudo().create({
            'name': definition['label'], 'res_model': model_name, 'view_mode': 'list,form',
            'search_view_id': created['search'].id,
            'context': "{'default_x_company_id': allowed_company_ids[0]}"})
        menu = self.env['ir.ui.menu'].sudo().create({
            'name': definition['label'], 'parent_id': self.env.ref(MENU_PARENTS[definition['menu']]).id,
            'action': f'ir.actions.act_window,{action.id}', 'sequence': 90})
        self._internal_write({'model_id': model.id, 'form_view_id': created['form'].id, 'list_view_id': created['list'].id,
                              'search_view_id': created['search'].id, 'action_id': action.id, 'menu_id': menu.id})

    def _apply_access(self, definition):
        """Readers read; editors read, add and change; Settings administrators read; nobody deletes
        (records are archived). One restriction keeps every operation inside the person's companies."""
        rows = self.env['ir.access'].sudo()
        rows.browse(self.access_record_ids or []).exists().unlink()
        editors = set(definition['editors'])
        values = [{'name': f'Custom screen {self.id}: {key}', 'model_id': self.model_id.id,
                   'group_id': self.env.ref(ACCESS_GROUPS[key]).id, 'operation': 'cru' if key in editors else 'r'}
                  for key in definition['readers']]
        values.append({'name': f'Custom screen {self.id}: Settings administrators', 'model_id': self.model_id.id,
                       'group_id': self.env.ref('base.group_system').id, 'operation': 'r'})
        values.append({'name': f'Custom screen {self.id}: company scope', 'model_id': self.model_id.id,
                       'operation': 'cru', 'domain': "[('x_company_id', 'in', company_ids)]"})
        self._internal_write({'access_record_ids': rows.create(values).ids})

    def _translate_archived(self, archived):
        """The search view's one fixed word, in each installed language."""
        translations = {}
        for code, _name in self.env['res.lang'].get_installed():
            if code != 'en_US':
                translations[code] = {archived: self.with_context(lang=code).env._('Archived')}
        if translations:
            self.search_view_id.sudo().update_field_translations('arch_db', translations)

    def _revision(self, operation, definition):
        super(JakhDesignerScreenRevision, self.env['jakh.designer.screen.revision'].sudo()).create({
            'screen_id': self.id, 'number': self.version + 1, 'operation': operation,
            'definition': copy.deepcopy(definition), 'company_id': self.env.company.id})
        self._internal_write({'version': self.version + 1})

    @api.model
    def hide_screen(self, screen_id, expected_version, hidden, confirm_database_scope=False):
        """Hide the menu or show it again; the records and their access stay as they are."""
        screen = self._locked(screen_id, expected_version)
        if confirm_database_scope is not True:
            raise UserError(self.env._('Confirm the customer database scope before hiding or showing a screen.'))
        if type(hidden) is not bool or not screen.model_id:
            raise ValidationError(self.env._('Publish the screen first.'))
        screen.menu_id.sudo().write({'active': not hidden})
        screen._internal_write({'hidden': hidden})
        screen._revision('hide' if hidden else 'show', screen.published_definition)
        return screen._payload()


class JakhDesignerScreenRevision(models.Model):
    _name = 'jakh.designer.screen.revision'
    _description = 'JAKH Custom Screen Publication Audit'
    _order = 'id desc'

    screen_id = fields.Many2one('jakh.designer.screen', required=True, readonly=True, ondelete='restrict')
    number = fields.Integer(required=True, readonly=True)
    operation = fields.Selection([('publish', 'Published'), ('hide', 'Hidden'), ('show', 'Shown')], required=True, readonly=True)
    definition = fields.Json(required=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._('Screen history is managed by Screen Builder.'))

    def write(self, values):
        raise AccessError(self.env._('Screen history is immutable.'))

    def unlink(self):
        raise AccessError(self.env._('Screen history is immutable.'))
