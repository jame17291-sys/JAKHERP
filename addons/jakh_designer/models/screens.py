"""Custom screens: a new record type with its own list, form and menu, from reviewed choices.

The record type is a native custom model (x_jakh_s<id>) with a title, a company and an
archive flag, and the chatter for notes and attachments; its form fields are added in Form
Designer like any supported form. Access is native (ir.access): a permission for each reviewed
JAKH role and one company restriction. Records are archived, never deleted; a screen is hidden,
never removed.

R44: statuses with a status bar, automatic numbers, kanban and calendar views, every published
field searchable, and English/Arabic names. Approval rules are not offered for screens (see
docs/JAKH-DESIGNER.md): the approval engine needs a document's own status field, submit and
approve methods and approver roles, which a custom record type does not have.
"""
import copy

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..schema import ACCESS_GROUPS, SCREEN_GROUPS, SCREEN_MENUS, screen_arches, screen_model, validate_screen

MENU_PARENTS = {'custom': 'jakh_designer.menu_custom_screens', 'assurance': 'jakh_core.menu_assurance',
                'estimates': 'jakh_estimate.menu_estimates', 'reports': 'jakh_core.menu_reports'}
assert set(MENU_PARENTS) == set(SCREEN_MENUS) and set(ACCESS_GROUPS) == set(SCREEN_GROUPS)
VIEW_KINDS = ('form', 'list', 'search', 'kanban', 'calendar')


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
        published = self.published_definition or {}
        return {'id': self.id, 'name': self.name, 'version': self.version, 'definition': copy.deepcopy(self.definition),
                'model': self.model_id.model or False, 'published': bool(self.model_id), 'hidden': self.hidden,
                'design_id': design.id if design else False, 'action_id': self.action_id.id or False,
                'fields': [{'id': key, 'label': spec['label'], 'type': spec['type'], 'visibility': spec['visibility']}
                           for key, spec in registered.items()],
                # A published status keeps its value: it can be renamed or moved, never removed.
                'published_stages': [stage['value'] for stage in published.get('stages') or []],
                'history': [{'id': row.id, 'version': row.number, 'operation': row.operation,
                             'actor': row.create_uid.display_name, 'at': fields.Datetime.to_string(row.create_date)}
                            for row in self.revision_ids.sorted('id', reverse=True)]}

    @api.model
    def _role_choices(self):
        everyone = self.env._('All internal users')
        return [{'key': key, 'label': everyone if key == 'everyone' else self.env.ref(xmlid).name,
                 'read_only': key == 'auditor'} for key, xmlid in ACCESS_GROUPS.items()]

    @api.model
    def get_screen_catalog(self):
        self._guard()
        return {'screens': [row._payload() for row in self.search([])],
                'menus': [{'key': key, 'label': self.env.ref(xmlid).name} for key, xmlid in MENU_PARENTS.items()],
                'groups': self._role_choices(),
                'arabic': bool(self.env['jakh.designer.design']._arabic_languages()),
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
        dates = [key for key, spec in registered.items() if spec['type'] in ('date', 'datetime')]
        try:
            canonical = validate_screen(definition, list(registered), dates)
        except (ValueError, TypeError) as error:
            raise ValidationError(self.env['jakh.designer.design']._schema_message(error)) from error
        kept = {stage['value'] for stage in canonical.get('stages') or []}
        removed = [stage['label'] for stage in (self.published_definition or {}).get('stages') or [] if stage['value'] not in kept]
        if removed:
            raise ValidationError(self.env._('Published statuses keep their records: rename or move “%s”, but do not remove it.',
                                             '”, “'.join(removed)))
        return canonical

    # ---------------------------------------------------------------- drafts

    @api.model
    def create_screen(self, label, label_ar=False):
        self._guard()
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise ValidationError(self.env._('Name the screen in 1 to 100 characters.'))
        definition = {'schema': 1, 'label': label.strip(), 'title_label': self.env._('Name'), 'menu': 'custom',
                      'readers': ['everyone'], 'editors': ['everyone'], 'columns': []}
        if label_ar:
            definition['label_ar'] = label_ar
        try:
            definition = validate_screen(definition, [])
        except (ValueError, TypeError) as error:
            raise ValidationError(self.env['jakh.designer.design']._schema_message(error)) from error
        screen = super(JakhDesignerScreen, self.sudo()).create({
            'name': definition['label'], 'definition': definition, 'company_id': self.env.company.id})
        return screen._payload()

    @api.model
    def save_screen(self, screen_id, expected_version, definition):
        screen = self._locked(screen_id, expected_version)
        canonical = screen._validate(definition)
        screen._internal_write({'definition': canonical, 'name': canonical['label'], 'version': screen.version + 1})
        return screen._payload()

    # ---------------------------------------------------------------- publication

    def _languages(self):
        return self.env['jakh.designer.design']._arabic_languages()

    def _translate(self, record, field, english, arabic):
        self.env['jakh.designer.design']._translate(record, field, english, arabic, self._languages())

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
        screen._apply_stages(definition)
        screen._apply_numbering(definition)
        Fields = self.env['ir.model.fields'].sudo()
        screen._translate(Fields.search([('model_id', '=', screen.model_id.id), ('name', '=', 'x_name')]), 'field_description',
                          definition['title_label'], definition.get('title_label_ar'))
        screen._translate(screen.model_id.sudo(), 'name', definition['label'], definition.get('label_ar'))
        screen._write_arches(definition)
        screen._translate(screen.action_id.sudo(), 'name', definition['label'], definition.get('label_ar'))
        screen.menu_id.sudo().write({'active': True, 'parent_id': self.env.ref(MENU_PARENTS[definition['menu']]).id,
                                     'group_ids': [(6, 0, screen._groups(definition['readers']).ids)]})
        screen._translate(screen.menu_id.sudo(), 'name', definition['label'], definition.get('label_ar'))
        self.env.transaction.invalidate_ormcache('stable')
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
        english = self.with_context(lang='en_US').env._
        model = self.env['ir.model'].sudo().with_context(lang='en_US').create({
            'name': definition['label'], 'model': model_name, 'state': 'manual', 'order': 'id desc',
            'is_mail_thread': True, 'is_mail_activity': True,   # notes, attachments and to-dos
            'field_id': [
                (0, 0, {'name': 'x_name', 'field_description': definition['title_label'], 'ttype': 'char',
                        'required': True, 'copied': True, 'state': 'manual'}),
                (0, 0, {'name': 'x_company_id', 'field_description': english('Company'), 'ttype': 'many2one',
                        'relation': 'res.company', 'required': True, 'on_delete': 'restrict', 'state': 'manual'}),
                (0, 0, {'name': 'x_active', 'field_description': english('Active'), 'ttype': 'boolean', 'state': 'manual'})]})
        # Bug 7 (R44): the two fixed column labels were English only.
        for code in self._languages():
            local = self.with_context(lang=code).env._
            for name, word in (('x_company_id', local('Company')), ('x_active', local('Active'))):
                model.field_id.filtered(lambda row: row.name == name).update_field_translations('field_description', {code: word})
        self.env['ir.default'].sudo().set(model_name, 'x_active', True)
        # The first views have the title, company and archive flag only; statuses, numbers and the
        # calendar are added with their fields (publish_screen writes every view again).
        arches = screen_arches(self.id, {key: value for key, value in definition.items()
                                         if key not in ('stages', 'numbering', 'calendar')})
        views = self.env['ir.ui.view'].sudo().with_context(lang='en_US')
        created = {kind: views.create({'name': f'jakh.screen.{self.id}.{kind}', 'model': model_name, 'type': kind,
                                       'mode': 'primary', 'priority': 16, 'arch_db': arches[kind]})
                   for kind in ('form', 'list', 'search')}
        action = self.env['ir.actions.act_window'].sudo().with_context(lang='en_US').create({
            'name': definition['label'], 'res_model': model_name, 'view_mode': 'list,form',
            'search_view_id': created['search'].id,
            'context': "{'default_x_company_id': allowed_company_ids[0]}"})
        menu = self.env['ir.ui.menu'].sudo().with_context(lang='en_US').create({
            'name': definition['label'], 'parent_id': self.env.ref(MENU_PARENTS[definition['menu']]).id,
            'action': f'ir.actions.act_window,{action.id}', 'sequence': 90})
        self._internal_write({'model_id': model.id, 'form_view_id': created['form'].id, 'list_view_id': created['list'].id,
                              'search_view_id': created['search'].id, 'action_id': action.id, 'menu_id': menu.id})

    def _apply_stages(self, definition):
        """Statuses are a dropdown field (x_stage) shown as a status bar, a list badge and kanban
        columns; new records start at the first one."""
        stages = definition.get('stages') or []
        Fields = self.env['ir.model.fields'].sudo().with_context(lang='en_US')
        field = Fields.search([('model_id', '=', self.model_id.id), ('name', '=', 'x_stage')], limit=1)
        if not stages and not field:
            return
        english = self.with_context(lang='en_US').env._('Status')
        if not field:
            field = Fields.create({'name': 'x_stage', 'model_id': self.model_id.id, 'field_description': english,
                                   'ttype': 'selection', 'state': 'manual', 'copied': False, 'group_expand': True,
                                   'selection_ids': [(0, 0, {'value': stage['value'], 'name': stage['label'], 'sequence': index})
                                                     for index, stage in enumerate(stages)]})
        else:
            Choices = self.env['ir.model.fields.selection'].sudo().with_context(lang='en_US')
            for index, stage in enumerate(stages):
                choice = field.selection_ids.filtered(lambda row: row.value == stage['value'])
                if choice:
                    if (choice.name, choice.sequence) != (stage['label'], index):
                        choice.write({'name': stage['label'], 'sequence': index})
                else:
                    Choices.create({'field_id': field.id, 'value': stage['value'], 'name': stage['label'], 'sequence': index})
        languages = self._languages()
        if languages:
            field.update_field_translations('field_description', {code: self.with_context(lang=code).env._('Status') for code in languages})
        for stage in stages:
            choice = field.selection_ids.filtered(lambda row: row.value == stage['value'])
            self._translate(choice, 'name', stage['label'], stage.get('label_ar'))
        if stages:
            self.env['ir.default'].sudo().set(self.model_id.model, 'x_stage', stages[0]['value'])

    def _apply_numbering(self, definition):
        """Automatic numbers: a read-only x_number filled from the screen's own sequence when a record
        is created (jakh.designer.screen.record)."""
        numbering = definition.get('numbering')
        Sequences = self.env['ir.sequence'].sudo()
        code = self.model_id.model + '.number'
        sequence = Sequences.search([('code', '=', code)], limit=1)
        if not numbering:
            return
        Fields = self.env['ir.model.fields'].sudo().with_context(lang='en_US')
        if not Fields.search_count([('model_id', '=', self.model_id.id), ('name', '=', 'x_number')]):
            field = Fields.create({'name': 'x_number', 'model_id': self.model_id.id, 'ttype': 'char', 'state': 'manual',
                                   'field_description': self.with_context(lang='en_US').env._('Number'),
                                   'readonly': True, 'copied': False, 'index': 'btree'})
            languages = self._languages()
            if languages:
                field.update_field_translations('field_description', {code: self.with_context(lang=code).env._('Number') for code in languages})
        if sequence:
            if sequence.prefix != numbering['prefix']:
                sequence.write({'prefix': numbering['prefix']})
        else:
            Sequences.create({'name': '%s numbers' % definition['label'], 'code': code, 'prefix': numbering['prefix'],
                              'padding': 4, 'company_id': False, 'implementation': 'standard'})

    def _write_arches(self, definition):
        """Every view of the screen from its definition and its form's published fields (also after
        Form Designer publishes, so new fields can be searched and shown on cards)."""
        design, registered = self._published_fields()
        local = self.with_context(lang='en_US').env._
        english = {'archived': local('Archived'), 'status': local('Status')}
        arches = screen_arches(self.id, definition, design.id if design else None, registered, english['archived'], english)
        Views = self.env['ir.ui.view'].sudo().with_context(lang='en_US', active_test=False)
        model = self.model_id.model
        for kind in VIEW_KINDS:
            view = self[f'{kind}_view_id'] if kind in ('form', 'list', 'search') else Views.search(
                [('name', '=', f'jakh.screen.{self.id}.{kind}'), ('model', '=', model)], limit=1)
            if kind not in arches:
                if view and view.active:
                    view.write({'active': False})
                continue
            if view:
                view.write({'arch_db': arches[kind], 'active': True})
            else:
                view = Views.create({'name': f'jakh.screen.{self.id}.{kind}', 'model': model, 'type': kind,
                                     'mode': 'primary', 'priority': 16, 'arch_db': arches[kind]})
            self._translate_arch(view, definition, english)
        modes = ['list', 'kanban'] + (['calendar'] if 'calendar' in arches else []) + ['form']
        self.action_id.sudo().write({'view_mode': ','.join(modes)})

    def _translate_arch(self, view, definition, english):
        """The views' own texts in each installed Arabic language: the screen name, the fixed words."""
        languages = self._languages()
        if not languages:
            return
        terms = {}
        for code in languages:
            local = self.with_context(lang=code).env._
            terms[code] = {english['archived']: local('Archived'), english['status']: local('Status')}
            if definition.get('label_ar'):
                terms[code][definition['label']] = definition['label_ar']
        view.update_field_translations('arch_db', terms)

    def _records_action(self):
        """The screen's own window action (its context sets the record's company)."""
        return self.action_id.id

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


class JakhDesignerScreenRecord(models.AbstractModel):
    """Behaviour every custom screen's record type shares (methods only, never fields): its
    automatic number. Added to x_jakh_s* record types when the registry builds them."""
    _name = 'jakh.designer.screen.record'
    _description = 'JAKH custom screen record'

    @api.model_create_multi
    def create(self, vals_list):
        if 'x_number' in self._fields:
            # A refused record draws no number: the person's own right to add records is checked first.
            self.check_access('create')
            # The screen's own number sequence: advancing it is part of creating a record the person
            # may create.
            sequence = self.env['ir.sequence'].sudo().search([('code', '=', self._name + '.number')], limit=1)
            if sequence:
                for vals in vals_list:
                    if not vals.get('x_number'):
                        vals['x_number'] = sequence.next_by_id()
        return super().create(vals_list)


class IrModel(models.Model):
    _inherit = 'ir.model'

    @api.model
    def _instanciate_attrs(self, model_data):
        attrs = super()._instanciate_attrs(model_data)
        if model_data['model'].startswith('x_jakh_s') and model_data['model'][8:].isdigit():
            parents = attrs.get('_inherit') or []
            parents = [parents] if isinstance(parents, str) else list(parents)
            attrs['_inherit'] = parents + ['jakh.designer.screen.record']
        return attrs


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
