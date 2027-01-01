import collections
import copy
import re

from lxml import etree

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..schema import (LINK_TARGETS, NAME, VISIBILITY, arch_terms, export_xml, field_name, filename_field, inherited_arch,
                      iter_fields, list_arch, search_arch, validate_layout)


# Additive customization only: never replace headers, smart buttons or approval controls, never
# remove or unrequire a field a business rule needs. Users/security/automation/transients are excluded.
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
# Original fields that are business controls of every form: never hidden or limited to roles.
CONTROL_FIELDS = frozenset({'state', 'company_id', 'currency_id', 'x_company_id', 'x_stage'})
# Attributes whose expressions may name other fields of the form.
EXPRESSION_ATTRIBUTES = ('invisible', 'readonly', 'required', 'column_invisible', 'domain', 'context', 'options')
WORD = re.compile(r'[a-z_][a-z0-9_]*')
FALSE_VALUES = ('', '0', 'False', 'false')
# After every extension of the product itself. Some arrange the boxes of a page in columns as late as 190; a custom box added
# before that stayed behind, without its name, while the preview showed it in the right place.
FORM_PRIORITY = 250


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

    def _arch(self, model, cache=None):
        """The base form's combined arch, computed once per request when a cache dict is given
        (speed, R44: the catalog computed it two to three times per form on every opening)."""
        if cache is not None and model in cache:
            return cache[model]
        arch = self._base_view(model)._get_combined_arch()
        if cache is not None:
            cache[model] = arch
        return arch

    def _target(self, model, cache=None):
        self._guard()
        view = self._base_view(model)
        if not view:
            raise ValidationError(self.env._('This model is outside the supported designer scope.'))
        self.env[model].check_access('read')
        if view.model != model or view.type != 'form' or view.inherit_id:
            raise ValidationError(self.env._('The supported base form is not available.'))
        if not self._arch(model, cache).xpath('/form/sheet'):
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
            raise ValidationError(self._schema_message(error)) from error

    def _schema_message(self, error):
        """A schema refusal in the person's language (schema.py stays free of the framework)."""
        message, *values = error.args or (str(error),)
        if not isinstance(message, str):
            return str(error)
        return self.env._(message, *values) if values else self.env._(message)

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
        # Every page load asks this for administrators: the model and access check only, never
        # the forms' combined archs (R44: that was a dozen form compilations per page load).
        # Opening the Designer still checks the form itself.
        models_ = sorted(model for model in self._candidate_models()
                         if model in self.env and self.env[model].has_access('read') and self._base_view(model))
        return {'forms': models_, 'reports': models_}

    @api.model
    def studio_overview(self):
        """What the Studio landing page shows under each tool, read with this administrator's own access."""
        self._guard()
        designs = self.search([])
        screens = self.env['jakh.designer.screen'].search([('model_id', '!=', False)])
        records = 0
        for screen in screens:
            Records = self.env[screen.model_id.model].with_context(active_test=False)
            if Records.has_access('read'):
                records += Records.search_count([])
        Rules = self.env['jakh.designer.automation']
        return {'forms_published': len(designs.filtered(lambda row: row.published_revision_id and row.target_model in TARGETS)),
                'fields': sum(len(row.registered_fields or {}) for row in designs),
                'screens_published': len(screens.filtered(lambda row: not row.hidden)), 'screen_records': records,
                'reports': self.env['jakh.designer.report'].search_count([]),
                'rules': Rules.search_count([]),
                'rules_enabled': Rules.search_count([('enabled', '=', True)]) if 'enabled' in Rules._fields else 0}

    def _candidate_models(self):
        return list(TARGETS) + [screen.model_id.model for screen in
                                self.env['jakh.designer.screen'].sudo().search([('model_id', '!=', False)])]

    def _catalog_entries(self, cache=None):
        """(model, label, base XML ID, is a custom screen) of the forms the user may design: the
        supported business forms, then the published custom screens (Screen Builder)."""
        entries = [(model, self.env._(label), xmlid, False) for model, (label, xmlid) in TARGETS.items()]
        entries += [(screen.model_id.model, screen.name, False, True) for screen in
                    self.env['jakh.designer.screen'].sudo().search([('model_id', '!=', False)])]
        allowed = []
        for entry in entries:
            try:
                self._target(entry[0], cache)
            except AccessError:
                continue
            allowed.append(entry)
        return allowed

    @api.model
    def get_catalog(self):
        self._guard()
        cache = {}
        models_ = []
        for model, label, xmlid, is_screen in self._catalog_entries(cache):
            amounts = self._amount_policy(model)
            models_.append({'model': model, 'label': label, 'base_xmlid': xmlid, 'screen': is_screen,
                            'amounts': bool(amounts), 'amounts_financial_only': amounts == 'financial',
                            'states': self._states(model, cache), 'lists': not is_screen})
        return {'models': models_, 'designs': [self._payload(row, details=False) for row in self.search([('target_model', 'in', [entry['model'] for entry in models_])])],
                'link_targets': self._link_targets(),
                'roles': self.env['jakh.designer.screen']._role_choices(),
                'arabic': bool(self._arabic_languages()),
                'scope': 'customer_database', 'company': self.env.company.display_name}

    def _arabic_languages(self):
        return [code for code, _name in self.env['res.lang'].get_installed() if code.startswith('ar')]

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

    def _amount_policy(self, model):
        """False: no amounts on this form; 'financial': its currency is shown only to some roles, so
        an amount is financial-only too (R44: an amount everyone sees showed without its currency on
        tender studies); True: amounts of either access."""
        name = self._currency_field(model)
        if not name:
            return False
        return 'financial' if self.env[model]._fields[name].groups else True

    def _link_company(self, model):
        """(the form's company field, link targets limited to that company) or (None, ())."""
        company_field = self._company_field(model)
        if company_field not in self.env[model]._fields:
            return None, ()
        return company_field, tuple(target for target in LINK_TARGETS if target != 'res.users'
                                    and target in self.env and 'company_id' in self.env[target]._fields)

    def _states(self, model, cache=None):
        """The status steps a condition may use: only when the supported form shows the status."""
        described = self.env[model].fields_get(['state'], attributes=['type', 'selection']).get('state')
        if not described or described['type'] != 'selection':
            return []
        if not self._arch(model, cache).xpath('//field[@name="state"]'):
            return []
        return [{'value': value, 'label': label} for value, label in described['selection']]

    def _original(self, model, cache=None, design=None):
        """What a layout may use of the original form: its tabs (a section can be placed inside one)
        and its own fields (a section can follow one; it can be renamed, hidden or limited to roles).

        How a field a business rule needs is kept (owner request, R44): a field is protected — it can
        be renamed but never hidden or limited to roles — when the model or the form requires it, when
        it is a business control (status, company, currency), or when another part of the form names it
        in a condition, domain or context (hiding it could break that rule). Limiting to roles is also
        refused when the field already has access groups, so a role list never widens who sees it.
        Only fields that appear once, directly in a group of the sheet, are offered. The form is read
        without this design's own published extension, so its renames, hides and roles are not mistaken
        for the original form's."""
        arch = self._live_combined(design) if design and design.published_revision_id else self._arch(model, cache)
        pages = [{'name': page.get('name'), 'label': page.get('string') or page.get('name')}
                 for page in arch.xpath('/form/sheet/notebook/page[@name]')
                 if NAME.fullmatch(page.get('name')) and not page.get('name').startswith('jakh_designer_')]
        described = self.env[model].fields_get(attributes=['string', 'required', 'type'])
        named = collections.Counter(node.get('name') for node in arch.xpath('//field[@name][not(ancestor::field)]'))
        words = collections.defaultdict(set)
        for node in arch.iter():
            for attribute in EXPRESSION_ATTRIBUTES:
                if node.get(attribute):
                    words[node].update(WORD.findall(node.get(attribute)))
        result = []
        for node in arch.xpath('/form/sheet//group/field[@name][not(ancestor::field)]'):
            name = node.get('name')
            if (not NAME.fullmatch(name) or named[name] != 1 or name.startswith('x_jakh_d') or name not in described
                    or node.getparent().tag != 'group' or node.xpath('ancestor::page[starts-with(@name, "jakh_designer_")]')):
                continue
            field = self.env[model]._fields[name]
            if name in CONTROL_FIELDS:
                protected = 'control'
            elif described[name].get('required') or (node.get('required') or '') not in FALSE_VALUES:
                protected = 'required'
            elif any(name in found for other, found in words.items() if other is not node):
                protected = 'rule'
            else:
                protected = False
            page = node.xpath('ancestor::page[1]')
            result.append({'name': name, 'label': node.get('string') or described[name]['string'],
                           'where': page and (page[0].get('string') or page[0].get('name')) or '',
                           'protected': protected, 'roles': not protected and not node.get('groups') and not field.groups})
        # Demo test 18 Dec 2026: two entries with the same label (such as "Preliminaries") looked like a
        # duplicate in the placement list, so repeated labels say which tab, or which field, they are.
        for rows in (pages, result):
            counts = collections.Counter(row['label'] for row in rows)
            for row in rows:
                if counts[row['label']] > 1:
                    row['label'] = '%s (%s)' % (row['label'], row.get('where') or row['name'])
            again = collections.Counter(row['label'] for row in rows)
            for row in rows:
                if again[row['label']] > 1:
                    row['label'] = '%s, %s' % (row['label'], row['name'])
        for row in result:
            row.pop('where', None)
        return {'pages': pages, 'fields': result}

    def _check_targets(self, design, layout, cache=None):
        """Links point at installed, readable record types; amounts need the form's currency; placed
        sections and original fields exist on the form and keep its business controls."""
        model = design.target_model
        available = {entry['model'] for entry in self._link_targets()}
        policy = self._amount_policy(model)
        for item in iter_fields(layout):
            if item['type'] == 'many2one' and item['target'] not in available:
                raise ValidationError(self.env._('This link field points at a record type that is not available here.'))
            if item['type'] == 'monetary' and not policy:
                raise ValidationError(self.env._('Amount fields need a form with its own currency.'))
            if item['type'] == 'monetary' and policy == 'financial' and item['visibility'] != 'financial':
                raise ValidationError(self.env._('On this form the currency is shown only to the financial data role, '
                                                 'so an amount must be financial-only too.'))
            if (item.get('in_list') or item.get('in_search')) and self._screen(model):
                raise ValidationError(self.env._('On a custom screen, choose list columns in Screen Builder; '
                                                 'every field of a screen can be searched there.'))
            for key in ('show_if', 'require_if'):
                condition = item.get(key)
                if isinstance(condition, dict) and condition['field'] == 'state':
                    steps = {step['value'] for step in self._states(model, cache)}
                    if condition['value'] not in steps:
                        raise ValidationError(self.env._('This form does not show a status with that step.'))
        placed = [section for tab in layout['tabs'] for section in tab['sections'] if section.get('place')]
        if not placed and not layout.get('existing'):
            return
        original = self._original(model, cache, design)
        pages = {page['name'] for page in original['pages']}
        fields_ = {field['name']: field for field in original['fields']}
        for section in placed:
            if section['place'].get('page', '') not in pages and section['place'].get('after', '') not in fields_:
                raise ValidationError(self.env._('Section “%s” is placed next to a tab or field this form does not offer.', section['label']))
        for entry in layout.get('existing', []):
            field = fields_.get(entry['name'])
            if not field:
                raise ValidationError(self.env._('Field “%s” of this form cannot be renamed or hidden here.', entry['name']))
            if (entry.get('hide') or entry.get('roles')) and field['protected']:
                raise ValidationError(self.env._('“%s” is needed by this form’s business rules: it can be renamed but never hidden.', field['label']))
            if entry.get('roles') and not field['roles']:
                raise ValidationError(self.env._('“%s” already has its own access, so it cannot be limited to roles here.', field['label']))

    def _published_layout(self, design):
        return design.published_revision_id.layout if design.published_revision_id else None

    def _draft_pending(self, design):
        """The saved draft has changes that are not on the live form (or in the last history entry)."""
        latest = design.revision_ids.sorted('id', reverse=True)[:1]
        return bool(latest) and design.draft_layout != latest.layout

    def _required_warnings(self, design, layout):
        """Fields that become "Required: Always" while existing records have them empty: people must
        fill them in before they can save those records or use their buttons (R44: no warning)."""
        published = {item['id']: item for item in iter_fields(self._published_layout(design) or {'tabs': []})}
        registered = design.registered_fields or {}
        Records = self.env[design.target_model].with_context(
            active_test=False, allowed_company_ids=self.env.user.company_ids.ids)
        warnings = []
        total = None
        for item in iter_fields(layout):
            # A checkbox or a number always has a value; text, choices, links, dates and files can be empty.
            if item.get('require_if') != 'always' or item['type'] in ('boolean', 'integer', 'float', 'monetary'):
                continue
            if published.get(item['id'], {}).get('require_if') == 'always':
                continue
            if item['id'] in registered:
                count = Records.search_count([(field_name(design.id, item['id']), '=', False)])
            else:
                total = Records.search_count([]) if total is None else total
                count = total
            if count:
                warnings.append({'field': item['id'], 'label': item['label'], 'records': count})
        return warnings

    def _payload(self, design, details=True):
        # Bug 7 (R44): the history showed the raw codes publish, revert and disable.
        labels = {'publish': self.env._('Version published'), 'revert': self.env._('Version restored'),
                  'disable': self.env._('Original form restored')}
        result = {'id': design.id, 'name': design.name, 'model': design.target_model,
            'version': design.version, 'layout': copy.deepcopy(design.draft_layout),
            'registered_fields': copy.deepcopy(design.registered_fields or {}),
            'published_revision_id': design.published_revision_id.id or False,
            'draft_pending': self._draft_pending(design),
            'history': [{'id': row.id, 'version': row.number, 'operation': row.operation,
                'operation_label': labels.get(row.operation, row.operation),
                'actor': row.create_uid.display_name,
                'at': fields.Datetime.to_string(row.create_date),
                'has_view': bool(row.view_id)} for row in design.revision_ids.sorted('id', reverse=True)]}
        if details:
            result['original'] = self._original(design.target_model, design=design)
            result['warnings'] = self._required_warnings(design, design.draft_layout)
            screen = self._screen(design.target_model)
            result['records_action'] = screen.action_id.id if screen else False
        return result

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
        """Published field types, access groups, choice values and links never change; labels, help,
        defaults and Arabic labels may (R44: a rename reaches every list, filter and picker)."""
        registered = design.registered_fields or {}
        for item in iter_fields(layout):
            previous = registered.get(item['id'])
            if not previous:
                continue
            values = lambda spec: [option['value'] for option in spec.get('options') or []]
            if any(previous.get(key) != item.get(key) for key in ('type', 'visibility', 'target')) or values(previous) != values(item):
                raise ValidationError(self.env._('Published field types, access groups, choices and links are immutable. Add a new field instead.'))

    def _translate(self, record, field, english, arabic, languages):
        """Write `english` and its Arabic in each installed Arabic language (English where there is none)."""
        if record.with_context(lang='en_US')[field] != english:
            record.with_context(lang='en_US').write({field: english})
        if languages and english:
            record.update_field_translations(field, {code: arabic or english for code in languages})

    def _describe(self, field, item, languages):
        """A custom field's label, help and choice labels, in English and Arabic."""
        self._translate(field, 'field_description', item['label'], item.get('label_ar'), languages)
        if (field.with_context(lang='en_US').help or False) != (item.get('help') or False):
            field.with_context(lang='en_US').write({'help': item.get('help') or False})
        if item.get('help'):
            self._translate(field, 'help', item['help'], item.get('help_ar'), languages)
        for option in item.get('options') or []:
            choice = field.selection_ids.filtered(lambda row: row.value == option['value'])
            if choice:
                self._translate(choice, 'name', option['label'], option.get('label_ar'), languages)

    def _ensure_fields(self, design, layout):
        self._check_field_identities(design, layout)
        self._check_targets(design, layout)
        registered = copy.deepcopy(design.registered_fields or {})
        metadata = self.env['ir.model.fields'].sudo().with_context(lang='en_US')
        languages = self._arabic_languages()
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
                # Bug 1 (R44): a rename used to change only this form. The field itself carries the
                # label every list, filter, export, report and automation picker reads.
                self._describe(existing, item, languages)
                spec = registered[item['id']]
                for key in ('label', 'label_ar', 'help', 'help_ar', 'default'):
                    if key in item:
                        spec[key] = item[key]
                    else:
                        spec.pop(key, None)
                if item.get('options'):
                    spec['options'] = copy.deepcopy(item['options'])
                continue
            if existing or name in self.env[design.target_model]._fields:
                raise ValidationError(self.env._('A custom field name conflicts with another customization.'))
            values = {'name': name, 'model_id': self.env['ir.model']._get_id(design.target_model),
                'field_description': item['label'], 'help': item.get('help') or False, 'ttype': item['type'], 'state': 'manual',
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
            elif item['type'] == 'binary':
                # A file keeps its name in a hidden companion field, so downloads are named.
                companion = filename_field(design.id, item['id'])
                if metadata.search_count([('model', '=', design.target_model), ('name', '=', companion)]):
                    raise ValidationError(self.env._('A custom field name conflicts with another customization.'))
                described = metadata.create({'name': companion, 'model_id': values['model_id'], 'ttype': 'char',
                    'field_description': self.with_context(lang='en_US').env._('%s (file name)', item['label']),
                    'state': 'manual', 'copied': False, 'groups': values['groups']})
                if languages:
                    described.update_field_translations('field_description', {code: self.with_context(lang=code).env._(
                        '%s (file name)', item.get('label_ar') or item['label']) for code in languages})
            field = metadata.create(values)
            self._describe(field, item, languages)
            registered[item['id']] = spec
        # Labels are read through a cache of field descriptions in each language.
        self.env.transaction.invalidate_ormcache('stable')
        return registered

    def _apply_defaults(self, design, layout):
        """Default values of custom fields for new records (all users and companies)."""
        Defaults = self.env['ir.default'].sudo()
        registered = design.registered_fields or {}
        for item in iter_fields(layout):
            name = field_name(design.id, item['id'])
            if 'default' in item:
                Defaults.set(design.target_model, name, item['default'])
            elif item['id'] in registered:
                # Only Form Designer sets defaults of its own fields: none in the layout, none at all.
                field = self.env['ir.model.fields']._get(design.target_model, name)
                Defaults.search([('field_id', '=', field.id), ('user_id', '=', False), ('company_id', '=', False),
                                 ('condition', '=', False)]).unlink()

    def _extra_views(self, view):
        """The list and search extensions published with a form extension (named after it)."""
        if not view:
            return self.env['ir.ui.view']
        return self.env['ir.ui.view'].sudo().with_context(active_test=False).search(
            [('name', '=like', view.name + '.%'), ('model', '=', view.model)])

    def _publish_extras(self, design, layout, view, languages):
        """Fields marked "show in lists" become optional columns of the form's lists and those marked
        "add to search filters" become search fields or filters (business forms; a custom screen
        does both in Screen Builder)."""
        if self._screen(design.target_model):
            return
        Views = self.env['ir.ui.view'].sudo().with_context(lang='en_US')
        terms = {item['label']: item['label_ar'] for item in iter_fields(layout) if item.get('label_ar')}
        for kind, arch in (('list', list_arch(design.id, layout)), ('search', search_arch(design.id, layout))):
            if not arch:
                continue
            bases = Views.search([('model', '=', design.target_model), ('type', '=', kind), ('mode', '=', 'primary'),
                                  ('inherit_id', '=', False)], order='priority, id', limit=12)
            if not bases:
                # The form's model has no view of this kind (it uses the generated default): a copy of that
                # default with the fields, active only while this publication is (named after it).
                default = getattr(self.env[design.target_model], '_get_default_%s_view' % kind)()
                arch = etree.tostring(Views.browse().apply_inheritance_specs(default, etree.fromstring(arch)), encoding='unicode')
                extra = Views.create({'name': f'{view.name}.{kind}.default', 'model': design.target_model, 'type': kind,
                                      'mode': 'primary', 'priority': 99, 'arch_db': arch})
                if kind == 'search' and languages and terms:
                    extra.update_field_translations('arch_db', {code: terms for code in languages})
                continue
            for base in bases:
                extra = Views.create({'name': f'{view.name}.{kind}.{base.id}', 'model': design.target_model,
                                      'inherit_id': base.id, 'mode': 'extension', 'priority': 99, 'arch_db': arch})
                if kind == 'search' and languages and terms:
                    extra.update_field_translations('arch_db', {code: terms for code in languages})

    @api.model
    def _refresh_screen(self, design):
        screen = self._screen(design.target_model)
        if screen and screen.published_definition:
            screen._write_arches(screen.published_definition)

    def _revision(self, design, operation, layout, view):
        revision = super(JakhDesignRevision, self.env['jakh.designer.revision'].sudo()).create({
            'design_id': design.id, 'number': design.version + 1, 'operation': operation,
            'layout': copy.deepcopy(layout), 'view_id': view.id if view else False,
            'company_id': self.env.company.id})
        design._internal_write({'published_revision_id': revision.id if view else False,
            'draft_layout': layout, 'version': design.version + 1})
        return revision

    @api.model
    def publish_design(self, design_id, expected_version, confirm_database_scope=False, confirm_existing_records=False):
        design = self._locked(design_id, expected_version)
        if confirm_database_scope is not True:
            raise UserError(self.env._('Confirm that publishing changes forms across this customer database.'))
        layout = self._validate(design.draft_layout)
        if not list(iter_fields(layout)) and not layout.get('existing'):
            raise ValidationError(self.env._('Add at least one custom field before publishing.'))
        warnings = self._required_warnings(design, layout)
        if warnings and confirm_existing_records is not True:
            raise UserError(self.env._('%(fields)s will be required on %(count)s existing records that have it empty: people must fill it '
                                       'in before they can save those records or use their buttons. Confirm this before publishing.',
                                       fields=', '.join('“%s”' % warning['label'] for warning in warnings),
                                       count=max(warning['records'] for warning in warnings)))
        registered = self._ensure_fields(design, layout)
        design._internal_write({'registered_fields': registered})
        self._apply_defaults(design, layout)
        old = design.published_revision_id.view_id
        if old:
            (old | self._extra_views(old)).sudo().write({'active': False})
        company_field, company_links = self._link_company(design.target_model)
        # Native view creation runs native XML/schema/field validation in the same
        # transaction. A failure rolls back fields, old activation and history.
        view = self.env['ir.ui.view'].sudo().with_context(lang='en_US').create({'name': f'jakh.designer.{design.id}.v{design.version + 1}',
            'model': design.target_model, 'inherit_id': design.base_view_id.id,
            'mode': 'extension', 'priority': FORM_PRIORITY, 'arch_db': inherited_arch(design.id, layout, company_field, company_links)})
        languages = self._arabic_languages()
        terms = arch_terms(layout)
        if languages and terms:
            view.update_field_translations('arch_db', {code: terms for code in languages})
        self._publish_extras(design, layout, view, languages)
        self._revision(design, 'publish', layout, view)
        self._refresh_screen(design)
        return self._payload(design)

    @api.model
    def revert_design(self, design_id, expected_version, revision_id=False, confirm_database_scope=False,
                      confirm_replace_draft=False):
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
            # Bug 3 (R44): restoring a version replaced the saved draft without a word.
            if self._draft_pending(design) and confirm_replace_draft is not True:
                raise UserError(self.env._('Your saved draft has changes that are not published. Restoring version %s '
                                           'replaces that draft; confirm to continue.', revision.number))
        current = design.published_revision_id.view_id
        if current:
            (current | self._extra_views(current)).sudo().write({'active': False})
        if revision:
            registered = self._ensure_fields(design, revision.layout)
            design._internal_write({'registered_fields': registered})
            self._apply_defaults(design, revision.layout)
            (revision.view_id | self._extra_views(revision.view_id)).sudo().write({'active': True})
            self._revision(design, 'revert', revision.layout, revision.view_id)
        else:
            self._revision(design, 'disable', design.draft_layout, False)
        self._refresh_screen(design)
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

    @api.model
    def records_action(self, design_id):
        """"Open records" of a design: a custom screen's own action (its context sets the record's
        company, so a new record can be saved; R44 bug 4), else the form's records."""
        self._guard()
        if type(design_id) is not int:
            raise ValidationError(self.env._('Invalid design.'))
        design = self.browse(design_id).exists()
        if not design:
            raise UserError(self.env._('The form design no longer exists.'))
        self._target(design.target_model)
        screen = self._screen(design.target_model)
        if screen:
            return screen._records_action()
        return {'type': 'ir.actions.act_window', 'name': design.name, 'res_model': design.target_model,
                'view_mode': 'list,form', 'views': [[False, 'list'], [False, 'form']], 'target': 'current'}

    def _live_combined(self, design):
        """The original form as everyone sees it now, without this design's own published extension."""
        base = design.base_view_id.sudo()   # view metadata only; the person's access is applied after
        exclude = set((design.published_revision_id.view_id | self._extra_views(design.published_revision_id.view_id)).ids)
        children = collections.defaultdict(list)
        for view in base._get_inheriting_views():
            children[view.inherit_id].append(view)
        hierarchy = collections.defaultdict(list)

        def walk(view):
            hierarchy[view.inherit_id].append(view)
            for child in children[view]:
                if child.mode != 'primary' and child.id not in exclude:
                    walk(child)
        walk(base)
        return base._combine(hierarchy)

    def _localized(self, layout):
        """A copy of the layout whose labels are the Arabic ones where they exist (values unchanged)."""
        layout = copy.deepcopy(layout)
        nodes = list(layout.get('existing', []))
        for tab in layout['tabs']:
            nodes.append(tab)
            for section in tab['sections']:
                nodes.append(section)
                for item in section['fields']:
                    nodes += [item, *item.get('options', [])]
        for node in nodes:
            if node.get('label_ar'):
                node['label'] = node['label_ar']
        return layout

    @api.model
    def preview_design(self, design_id, res_id=False):
        """The saved draft on a real record, for this administrator only (R44): the original form
        without this design's live extension, with the draft applied in memory, read-only, without
        buttons or chatter. Nothing is written; unpublished fields show where they will appear."""
        self._guard()
        if type(design_id) is not int or (res_id and type(res_id) is not int):
            raise ValidationError(self.env._('Invalid design.'))
        design = self.browse(design_id).exists()
        if not design:
            raise UserError(self.env._('The form design no longer exists.'))
        model = design.target_model
        self._target(model)
        Records = self.env[model]
        records = Records.search([], limit=20, order='id desc')
        record = Records.browse(res_id) if res_id and res_id in Records.search([('id', '=', res_id)]).ids else records[:1]
        result = {'records': [{'id': row.id, 'name': row.display_name} for row in records], 'res_id': record.id or False,
                  'arch': False, 'models': {}}
        if not record:
            return result
        layout = self._validate(design.draft_layout)
        if (self.env.lang or '').startswith('ar'):
            # The draft's own texts in Arabic, as publishing translates them.
            layout = self._localized(layout)
        company_field, company_links = self._link_company(model)
        arch = self._live_combined(design)
        spec = etree.fromstring(inherited_arch(design.id, layout, company_field, company_links,
                                               published=set(design.registered_fields or {})))
        base = design.base_view_id.sudo()
        arch = base.apply_inheritance_specs(arch, spec)
        arch_text, used = base.postprocess_and_fields(arch, model=model)
        used = Records._get_view_fields('form', used)
        node = self.env['ir.ui.view']._postprocess_access_rights(etree.fromstring(arch_text))
        for element in node.xpath('//button | //chatter | //header//widget'):
            element.getparent().remove(element)
        node.set('edit', '0')
        node.set('create', '0')
        node.set('delete', '0')
        result['arch'] = etree.tostring(node, encoding='unicode')
        result['models'] = {name: {'fields': self.env[name].fields_get(
            allfields=list(names), attributes=self.env['ir.ui.view']._get_view_field_attributes())} for name, names in used.items()}
        return result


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
