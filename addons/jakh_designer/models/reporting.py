"""Report Builder: permission-aware list reports over the Studio catalogue.

R44 (18 November 2026, owner: "study the studio again, can it be improved? does it work correctly?"):
- the column list offers what people see on the record's own form and list, with the screen's own labels
  (fields hidden by the views, such as "Show Receive Button", are no longer offered; reports saved earlier
  keep working);
- linked columns and filters by name (project, customer, vendor, the project's manager and client), read with
  the reader's own rights: a linked record the reader may not open reads "Restricted";
- totals per currency, subtotals per group, sorting by any stored column, typed filter values, a preview
  before saving, three-decimal currencies (KWD, BHD, OMR) in Excel, labels and local times in CSV;
- HTML print and PDF are audited like CSV and Excel;
- a report can be shared with chosen designations: each reader runs it with their own rights;
- every company the person has is offered, not only the companies selected in the switcher;
- records without a company (shared by every company) are included.
"""
import base64
import csv
import io
import math
from datetime import timezone as utc_zone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import xlsxwriter
from lxml import etree

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date, format_datetime, formatLang


SCALAR_TYPES = {'char', 'text', 'boolean', 'integer', 'float', 'monetary', 'date', 'datetime', 'selection'}
NUMERIC_TYPES = {'integer', 'float', 'monetary'}
OPERATORS = {'=', '!=', 'ilike', '>', '>=', '<', '<=', 'set', 'not_set'}
LINK_OPERATORS = {'=', '!=', 'ilike', 'set', 'not_set'}
TECHNICAL_PREFIXES = ('message_', 'activity_', 'jakh_process_', 'access_', 'rating_',
                      'avatar_', 'image_', 'kanban_', 'decoration_', 'alias_')
TECHNICAL_FIELDS = {'display_name', 'icon', 'color', 'has_message', 'is_favorite',
                    'phone_sanitized', 'email_normalized', 'is_email_bounced'}
# Always offered next to what the forms show: when a record was made or changed, and by whom.
AUDIT_FIELDS = ('create_date', 'write_date')
# Record types a linked column or filter may name (by their name, read with the reader's rights). Never
# accounting, security or technical records.
LINK_MODELS = {'project.project', 'res.partner', 'res.users', 'crm.lead', 'sale.order', 'purchase.order',
               'jakh.project.contract', 'jakh.estimate', 'jakh.wbs', 'jakh.purchase.request', 'jakh.document',
               'jakh.discipline', 'jakh.project.location', 'jakh.cost.code', 'crm.stage', 'crm.team',
               'project.project.stage', 'hr.department', 'hr.employee', 'product.product', 'product.template'}
# A project link also offers the project's manager and client.
PROJECT_LINKS = (('user_id', 'res.users'), ('partner_id', 'res.partner'))
LEGACY_ORDERS = {'id asc', 'id desc', 'create_date asc', 'create_date desc'}
STATIC_FALSE = {'1', 'True', 'true'}
PREVIEW_LIMIT = 200
EXPORT_LIMIT = 1000


def money_number_format(decimals):
    """The Excel number format of an amount: its own currency's decimals (KWD, BHD and OMR have three)."""
    return '#,##0' + ('.' + '0' * decimals if decimals else '')


def with_code(text, code):
    """An amount with its currency code once (a currency whose symbol is its code, such as AED, is not repeated)."""
    return text if not code or code in text else text + ' ' + code


def link_key(*path):
    """A linked column: the linked record's name, e.g. project_id.display_name or project_id.user_id.display_name."""
    return '.'.join(path) + '.display_name'


def link_path(key):
    return key[:-len('.display_name')].split('.') if isinstance(key, str) and key.endswith('.display_name') else None


class JakhDesignerReport(models.Model):
    _name = 'jakh.designer.report'
    _description = 'JAKH Permission Aware Report Definition'
    _order = 'name, id'

    name = fields.Char(required=True, readonly=True)
    target_model = fields.Char(required=True, readonly=True)
    spec = fields.Json(required=True, readonly=True)
    version = fields.Integer(default=1, readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True, ondelete='restrict')
    owner_id = fields.Many2one('res.users', required=True, readonly=True, ondelete='restrict')
    # R44: designations whose people may run this report with their own rights.
    share_preset_ids = fields.Many2many('jakh.access.preset', 'jakh_designer_report_share_rel', 'report_id', 'preset_id',
                                        string='Shared with designations', readonly=True)

    def _guard(self):
        self.env['jakh.designer.design']._guard()

    # ------------------------------------------------------------------ catalogue

    def _view_labels(self, model):
        """{field: label} of the fields people see on the record's own form and list: top-level fields the views
        do not always hide, with the label the screen gives them ('' when the view keeps the field's own)."""
        Model = self.env[model]
        base = self.env['jakh.designer.design']._base_view(model)
        labels = {}
        for view_id, view_type in ((base.id if base else False, 'form'), (False, 'list')):
            try:
                arch = etree.fromstring(Model.get_view(view_id, view_type)['arch'])
            except (ValueError, etree.XMLSyntaxError):
                continue
            for node in arch.iter('field'):
                ancestors = list(node.iterancestors())
                if any(parent.tag == 'field' for parent in ancestors):
                    continue  # a line of a list inside the form: another record type
                if any(item.get('invisible') in STATIC_FALSE for item in [node] + ancestors) \
                        or node.get('column_invisible') in STATIC_FALSE:
                    continue
                if any(parent.tag == 'button' or parent.get('name') == 'button_box' for parent in ancestors) \
                        or node.get('widget') in ('statinfo', 'handle'):
                    continue  # a smart button's count or a list's drag handle, not information about the record
                name = node.get('name')
                if not name or name.endswith('_count') or 'warning' in name or name.endswith('_warn'):
                    continue
                if not labels.get(name):
                    labels[name] = (node.get('string') or '').strip()
        return labels

    def _field_catalog(self, model, viewer=False):
        """Columns a report on ``model`` may use, read with this person's own rights.

        Every readable scalar field still validates (reports saved before R44 keep working), but only the fields
        the forms and lists show (``offered``) are listed to choose from. Linked columns name a record of a
        reviewed type. ``viewer``: a person running a report shared with their designation (no Studio rights)."""
        if viewer:
            self.env[model].check_access('read')
        else:
            # A supported business form or a published custom screen, readable by this administrator.
            self.env['jakh.designer.design']._target(model)
        # fields_get honors field groups. Do not sudo this call or data reads.
        available = self.env[model].fields_get(attributes=['string', 'type', 'selection', 'currency_field', 'digits',
                                                           'relation', 'sortable', 'store', 'help'])
        shown = self._view_labels(model)
        catalog = {}
        for key, item in available.items():
            if (item['type'] not in SCALAR_TYPES or key in TECHNICAL_FIELDS or key.startswith(TECHNICAL_PREFIXES)
                    or (item['type'] == 'monetary' and item.get('currency_field') not in available)):
                continue
            technical = (item.get('help') or '').lower().startswith('technical')
            catalog[key] = {'string': shown.get(key) or item['string'], 'type': item['type'],
                            'selection': item.get('selection') or [], 'currency_field': item.get('currency_field'),
                            'digits': item.get('digits'), 'sortable': bool(item.get('sortable') and item.get('store')),
                            'offered': (key in shown or key in AUDIT_FIELDS or key.startswith('x_')) and not technical}
        for key in shown:
            item = available.get(key)
            if not item or item['type'] != 'many2one' or item.get('relation') not in LINK_MODELS:
                continue
            Linked = self.env[item['relation']]
            if not Linked.has_access('read'):
                continue
            label = shown[key] or item['string']
            catalog[link_key(key)] = {'string': label, 'type': 'link', 'relation': item['relation'], 'selection': [],
                                      'currency_field': None, 'digits': None, 'offered': True,
                                      'sortable': bool(item.get('sortable') and item.get('store'))}
            if item['relation'] == 'project.project':
                project_fields = Linked.fields_get(attributes=['string', 'type', 'relation'])
                for sub, relation in PROJECT_LINKS:
                    if project_fields.get(sub, {}).get('relation') == relation and self.env[relation].has_access('read'):
                        catalog[link_key(key, sub)] = {
                            'string': '%s › %s' % (label, project_fields[sub]['string']), 'type': 'link', 'relation': relation,
                            'selection': [], 'currency_field': None, 'digits': None, 'offered': True, 'sortable': False}
        return catalog

    def _validated_spec(self, model, spec, viewer=False):
        catalog = self._field_catalog(model, viewer=viewer)
        if not isinstance(spec, dict) or set(spec) != {'columns', 'group_by', 'filters', 'order'}:
            raise ValidationError(self.env._('Unsupported report definition.'))
        columns = spec['columns']
        if (not isinstance(columns, list) or not 1 <= len(columns) <= 12
                or any(not isinstance(key, str) for key in columns) or len(set(columns)) != len(columns)):
            raise ValidationError(self.env._('Select between 1 and 12 distinct columns.'))
        if any(not isinstance(key, str) or key not in catalog for key in columns):
            raise AccessError(self.env._('A selected report field is unavailable to your role.'))
        if not isinstance(spec['group_by'], str):
            raise ValidationError(self.env._('Choose a supported grouping column.'))
        if spec['group_by'] and (spec['group_by'] not in columns or catalog[spec['group_by']]['type'] in {'text', 'float', 'monetary'}):
            raise ValidationError(self.env._('Group by a selected text, status, number or date column.'))
        order = spec['order']
        if not isinstance(order, str) or order not in LEGACY_ORDERS:
            key, _sep, direction = order.partition(' ') if isinstance(order, str) else ('', '', '')
            if direction not in ('asc', 'desc') or key not in catalog or not catalog[key]['sortable'] or key.count('.') > 1:
                raise ValidationError(self.env._('Unsupported report ordering.'))
        filters = spec['filters']
        if not isinstance(filters, list) or len(filters) > 8:
            raise ValidationError(self.env._('Use at most eight AND filters.'))
        domain = []
        for item in filters:
            if not isinstance(item, dict) or not {'field', 'operator', 'value'} <= set(item) <= {'field', 'operator', 'value', 'label'}:
                raise ValidationError(self.env._('Unsupported report filter.'))
            key, operator, value = item['field'], item['operator'], item['value']
            if not isinstance(key, str) or not isinstance(operator, str) or key not in catalog or operator not in OPERATORS:
                raise AccessError(self.env._('A report filter is unavailable to your role.'))
            domain.append(self._filter_term(catalog, key, operator, value))
        return catalog, domain

    def _filter_term(self, catalog, key, operator, value):
        kind = catalog[key]['type']
        path = link_path(key)
        target = '.'.join(path) if path else key
        if operator in ('set', 'not_set'):
            if kind == 'boolean':
                raise ValidationError(self.env._('A filter has an invalid value.'))
            return (target, '!=' if operator == 'set' else '=', False)
        if kind == 'link':
            if operator not in LINK_OPERATORS:
                raise ValidationError(self.env._('Linked records are filtered by equals, does not equal or contains.'))
            if operator == 'ilike':
                if not isinstance(value, str) or not value.strip() or len(value) > 200:
                    raise ValidationError(self.env._('A filter has an invalid value.'))
                return (target, 'ilike', value.strip())
            if type(value) is not int or value < 1:
                raise ValidationError(self.env._('Choose the linked record of the filter.'))
            return (target, operator, value)
        if operator == 'ilike' and kind not in {'char', 'text'}:
            raise ValidationError(self.env._('Contains applies only to text columns.'))
        try:
            if kind in NUMERIC_TYPES:
                value = int(value) if kind == 'integer' else float(value)
                if not math.isfinite(value): raise ValueError()
            elif kind == 'boolean':
                if value not in (True, False, 'true', 'false'): raise ValueError()
                value = value is True or value == 'true'
            elif not isinstance(value, str) or len(value) > 200:
                raise ValueError()
            elif kind == 'date':
                fields.Date.to_date(value)
            elif kind == 'datetime':
                fields.Datetime.to_datetime(value)
            elif kind == 'selection' and value not in dict(catalog[key]['selection']):
                raise ValueError()
        except (TypeError, ValueError, OverflowError) as error:
            raise ValidationError(self.env._('A filter has an invalid value.')) from error
        return (key, operator, value)

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._('Use the report builder to save a definition.'))

    def write(self, values):
        raise AccessError(self.env._('Use the report builder to save a definition.'))

    def unlink(self):
        raise AccessError(self.env._('Report definitions cannot be deleted here.'))

    def _user_companies(self):
        """Every company this person has, not only those selected in the company switcher."""
        return self.env.user.company_ids

    def _presets(self):
        Preset = self.env['jakh.access.preset'].sudo()  # reference names of designations, for the share choice
        return [{'id': preset.id, 'name': preset.name} for preset in Preset.search([('available', '=', True)], order='name')]

    @api.model
    def get_report_catalog(self):
        self._guard()
        companies = self._user_companies()
        catalog = self.env['jakh.designer.design'].get_catalog()
        rows = self.with_context(allowed_company_ids=companies.ids).search([('company_id', 'in', companies.ids)])
        return {'models': [{**entry, 'fields': self._field_catalog(entry['model'])} for entry in catalog['models']],
            'companies': [{'id': company.id, 'name': company.display_name} for company in companies],
            'reports': [{'id': row.id, 'name': row.name, 'model': row.target_model, 'spec': row.spec,
                'company_id': row.company_id.id, 'version': row.version,
                'company': row.company_id.display_name, 'shared_with': row.sudo().share_preset_ids.ids} for row in rows],
            'presets': self._presets(), 'current_company': self.env.company.id,
            'pdf_ready': self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') == 'true'}

    def _get_definition(self, report_id):
        """The report as its owner (an administrator) or a person of a designation it is shared with may open it."""
        if type(report_id) is not int:
            raise ValidationError(self.env._('Invalid report definition.'))
        if self.env.user.has_group('base.group_system'):
            companies = self._user_companies()
            row = self.with_context(allowed_company_ids=companies.ids).browse(report_id).exists()
            if row:
                row.check_access('read')
            if not row or row.company_id not in companies:
                raise AccessError(self.env._('The report is outside your selected companies.'))
            return row
        return self._shared_definition(report_id)

    def _shared_definition(self, report_id):
        """A report shared with this person's designation, in one of their companies. Only the definition is read
        elevated (name, columns, filters: never business data); every record is read with their own rights."""
        user = self.env.user
        row = self.sudo().browse(report_id).exists()
        preset = user.jakh_access_preset_id
        if (not user._is_internal() or not row or not preset or preset not in row.share_preset_ids
                or row.company_id not in user.company_ids):
            raise AccessError(self.env._('This report is not shared with your designation.'))
        return row

    def _is_viewer(self):
        return not self.env.user.has_group('base.group_system')

    @api.model
    def save_report(self, name, model, company_id, spec, report_id=False, expected_version=False, shared_with=None):
        self._guard()
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise ValidationError(self.env._('Enter a report name of 1 to 100 characters.'))
        if type(company_id) is not int or company_id not in self._user_companies().ids:
            raise AccessError(self.env._('Choose one of your companies.'))
        self._validated_spec(model, spec)
        values = {'name': name.strip(), 'target_model': model, 'company_id': company_id, 'spec': spec}
        if shared_with is not None:
            if not isinstance(shared_with, list) or any(type(item) is not int for item in shared_with) or len(shared_with) > 50:
                raise ValidationError(self.env._('Choose the designations to share with.'))
            presets = self.env['jakh.access.preset'].sudo().browse(shared_with).exists().filtered('available')
            if len(presets) != len(set(shared_with)):
                raise ValidationError(self.env._('Choose the designations to share with.'))
            values['share_preset_ids'] = [(6, 0, presets.ids)]
        shared_before = []
        if report_id:
            row = self._get_definition(report_id)
            shared_before = sorted(row.sudo().share_preset_ids.ids)
            self.env.cr.execute('SELECT id FROM jakh_designer_report WHERE id = %s FOR UPDATE', [row.id])
            row.invalidate_recordset()
            if type(expected_version) is not int or row.version != expected_version:
                raise UserError(self.env._('The report was changed. Reload before saving.'))
            values['version'] = row.version + 1
            super(JakhDesignerReport, row.sudo()).write(values)
        else:
            values['owner_id'] = self.env.uid
            row = super(JakhDesignerReport, self.sudo()).create(values)
        if 'share_preset_ids' in values and sorted(row.sudo().share_preset_ids.ids) != shared_before:
            self.env['jakh.audit.event']._append(row.company_id, 'report.share', row, {
                'designations': sorted(row.sudo().share_preset_ids.mapped('code')), 'source': 'report builder'})
        return {'id': row.id, 'version': row.version}

    # ------------------------------------------------------------------ data

    @api.model
    def preview_report(self, model, company_id, spec, limit=PREVIEW_LIMIT):
        """Live records of an unsaved definition (Report Builder's preview before saving)."""
        self._guard()
        if type(company_id) is not int or company_id not in self._user_companies().ids:
            raise AccessError(self.env._('Choose one of your companies.'))
        company = self.env['res.company'].browse(company_id)
        return self._report_data(self.env._('Preview'), model, company, spec, limit)

    @api.model
    def get_report_data(self, report_id, limit=PREVIEW_LIMIT):
        row = self._get_definition(report_id)
        return self._report_data(row.name, row.target_model, row.company_id, row.spec, limit, viewer=self._is_viewer())

    def _company_domain(self, model, company):
        """Records of the report's company and records shared by every company (no company)."""
        name = self.env['jakh.designer.design']._company_field(model)
        if name not in self.env[model]._fields:
            return []
        return ['|', (name, '=', company.id), (name, '=', False)]

    def _report_data(self, name, model, company, spec, limit, viewer=False):
        if type(limit) is not int or not 1 <= limit <= EXPORT_LIMIT:
            raise ValidationError(self.env._('Report previews allow up to 1,000 records.'))
        catalog, domain = self._validated_spec(model, spec, viewer=viewer)
        target = self.env[model].with_company(company).with_context(allowed_company_ids=[company.id])
        domain = self._company_domain(model, company) + domain
        order = spec['order']
        key, _sep, direction = order.partition(' ')
        if order not in LEGACY_ORDERS:
            path = link_path(key)
            order = '%s %s, id %s' % (path[0] if path else key, direction, direction)
        records = target.search(domain, limit=limit, order=order)
        columns = spec['columns']
        scalar = [key for key in columns if catalog[key]['type'] != 'link']
        currency_fields = {catalog[key]['currency_field'] for key in scalar if catalog[key]['type'] == 'monetary'}
        # Read each actual native currency dependency under the caller's ACLs.
        # A signed company-currency amount can differ from invoice currency in
        # the same record; never substitute the report company's currency.
        selected = list(dict.fromkeys(scalar + sorted(currency_fields)))
        values = records.read(selected) if selected else [{'id': record.id} for record in records]
        currency_ids = {value[key][0] for value in values for key in currency_fields if value[key]}
        currencies = self.env['res.currency'].browse(sorted(currency_ids))
        currencies.check_access('read')
        codes = {currency['id']: currency['name'] for currency in currencies.read(['name'])}
        links = {key: self._link_names(records, link_path(key)) for key in columns if catalog[key]['type'] == 'link'}
        tz = self.env.context.get('tz') or self.env.user.tz or 'UTC'
        for value in values:
            display, currency_codes, decimals = {}, {}, {}
            for key in columns:
                kind = catalog[key]['type']
                if kind == 'link':
                    value[key] = links[key].get(value['id'], '')
                    display[key] = value[key]
                    continue
                raw = value[key]
                if kind == 'monetary':
                    reference = value[catalog[key]['currency_field']]
                    currency = currencies.browse(reference[0]) if reference else currencies.browse()
                    code = codes.get(currency.id, '') if currency else ''
                    currency_codes[key] = code
                    decimals[key] = currency.decimal_places if currency else 2
                    display[key] = (with_code(formatLang(self.env, raw, currency_obj=currency), code)
                        if currency else self.env._('Currency unavailable'))
                elif kind == 'boolean':
                    display[key] = self.env._('Yes') if raw else self.env._('No')
                elif raw is False or raw is None:
                    display[key] = ''
                elif kind == 'selection':
                    display[key] = dict(catalog[key].get('selection') or []).get(raw, str(raw))
                elif kind == 'integer':
                    display[key] = formatLang(self.env, raw, digits=0)
                elif kind == 'float':
                    digits = catalog[key].get('digits')
                    display[key] = formatLang(self.env, raw, digits=digits[1] if digits else 2)
                elif kind == 'date':
                    display[key] = format_date(self.env, raw)
                elif kind == 'datetime':
                    display[key] = format_datetime(self.env, raw, tz=tz, dt_format='short')
                else:
                    display[key] = str(raw)
            # Keep selected raw values (including numeric zero and False) for
            # CSV. Display strings are text, never executable HTML fragments.
            for dependency in currency_fields - set(columns):
                value.pop(dependency, None)
            value['_display'] = display
            value['_currency_codes'] = currency_codes
            value['_decimals'] = decimals
        total = target.search_count(domain)
        result = {'name': name, 'model': model, 'company': company.display_name,
            'columns': [{'key': key, 'label': catalog[key]['string'], 'type': catalog[key]['type']} for key in columns],
            'rows': values, 'group_by': spec['group_by'], 'total': total,
            'limit': limit, 'at': fields.Datetime.to_string(fields.Datetime.now()),
            'at_local': format_datetime(self.env, fields.Datetime.now(), tz=tz),
            'shared_note': bool(self._company_domain(model, company))}
        groups = {}
        for value in values:
            label = value['_display'][spec['group_by']] if spec['group_by'] else ''
            groups.setdefault(label, []).append(value)
        result['groups'] = [{'name': label, 'rows': rows, 'totals': self._totals(rows, result['columns'], currencies)}
                            for label, rows in groups.items()]
        result['totals'] = self._totals(values, result['columns'], currencies)
        result['totals_cover_all'] = total <= len(values)
        return result

    def _link_names(self, records, path):
        """{record id: linked record's name} along ``path``, read with the reader's own rights; a linked record they
        may not open reads "Restricted" (never its name)."""
        restricted = self.env._('Restricted')
        names = {}
        current = {record.id: record for record in records}  # report record id -> record at this step of the path
        for name in path:
            if not current:
                break
            sources = self.env[next(iter(current.values()))._name].browse(sorted({record.id for record in current.values()}))
            # Only the linked ids are used from this read; the names come from records the reader may open.
            values = {row['id']: row[name] for row in sources.read([name])}
            linked = self.env[sources._fields[name].comodel_name]
            readable = set(linked.browse(sorted({value[0] for value in values.values() if value}))._filtered_access('read').ids)
            following = {}
            for origin, record in current.items():
                value = values.get(record.id)
                if not value:
                    names[origin] = ''
                elif value[0] not in readable:
                    names[origin] = restricted
                else:
                    following[origin] = linked.browse(value[0])
            current = following
        for origin, record in current.items():
            names[origin] = record.display_name or ''
        return names

    def _totals(self, rows, columns, currencies):
        """Sums of the number and amount columns over ``rows``: amounts per currency, never mixed."""
        result = {}
        for column in columns:
            key, kind = column['key'], column['type']
            if kind not in NUMERIC_TYPES:
                continue
            sums = {}
            for row in rows:
                value = row.get(key)
                if isinstance(value, bool) or value is None:
                    continue
                code = row['_currency_codes'].get(key, '') if kind == 'monetary' else ''
                sums[code] = sums.get(code, 0) + value
            entries = []
            for code, amount in sorted(sums.items()):
                if kind == 'monetary':
                    currency = currencies.filtered(lambda item, code=code: item.name == code)[:1]
                    text = with_code(formatLang(self.env, amount, currency_obj=currency), code) if currency else str(amount)
                elif kind == 'integer':
                    text = formatLang(self.env, amount, digits=0)
                else:
                    text = formatLang(self.env, amount, digits=2)
                entries.append({'currency': code, 'value': amount, 'display': text})
            result[key] = entries
        return result

    # ------------------------------------------------------------------ outputs

    def _local(self, value):
        try:
            timezone = ZoneInfo(self.env.context.get('tz') or self.env.user.tz or 'UTC')
        except (ZoneInfoNotFoundError, ValueError):
            timezone = utc_zone.utc
        return fields.Datetime.to_datetime(value).replace(tzinfo=utc_zone.utc).astimezone(timezone).replace(tzinfo=None)

    @api.model
    def export_csv(self, report_id):
        data = self.get_report_data(report_id, EXPORT_LIMIT)
        stream = io.StringIO(newline='')
        writer = csv.writer(stream)
        headers = []
        for column in data['columns']:
            headers.append(column['label'])
            if column['type'] == 'monetary':
                headers.append(column['label'] + ' · ' + self.env._('Currency'))
        def safe_cell(value):
            if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')):
                return "'" + value
            return value
        writer.writerow([safe_cell(header) for header in headers])
        for row in data['rows']:
            values = []
            for column in data['columns']:
                value = row[column['key']]
                if value is False and column['type'] != 'boolean':
                    value = ''
                elif column['type'] == 'selection':
                    value = row['_display'][column['key']]  # the label people read, not the stored key
                elif column['type'] == 'datetime':
                    value = fields.Datetime.to_string(self._local(value))  # the reader's time zone, not UTC
                values.append(safe_cell(value))
                if column['type'] == 'monetary':
                    values.append(safe_cell(row['_currency_codes'][column['key']]))
            writer.writerow(values)
        self._record_export(report_id, 'csv', data)
        return {'filename': f'jakh-report-{report_id}.csv', 'csv': '﻿' + stream.getvalue(),
                'truncated': data['total'] > EXPORT_LIMIT}

    @api.model
    def export_xlsx(self, report_id):
        data = self.get_report_data(report_id, EXPORT_LIMIT)
        output = io.BytesIO()
        # Text stays text: no formulas, links or numbers are inferred from strings.
        book = xlsxwriter.Workbook(output, {'in_memory': True, 'strings_to_formulas': False,
                                            'strings_to_urls': False, 'strings_to_numbers': False})
        rtl = (self.env.user.lang or '').startswith('ar')
        header = book.add_format({'bold': True, 'bg_color': '#E6F2EF', 'border': 1, 'text_wrap': True, 'valign': 'top'})
        formats = {'integer': book.add_format({'num_format': '#,##0'}),
                   'float': book.add_format({'num_format': '#,##0.00'}),
                   'date': book.add_format({'num_format': 'yyyy-mm-dd'}),
                   'datetime': book.add_format({'num_format': 'yyyy-mm-dd hh:mm'})}
        money = {}

        def money_format(decimals):
            # An amount keeps its own currency's decimals: KWD, BHD and OMR have three.
            if decimals not in money:
                money[decimals] = book.add_format({'num_format': money_number_format(decimals)})
            return money[decimals]
        sheet = book.add_worksheet(self.env._('Report'))
        if rtl:
            sheet.right_to_left()
        headers = []
        for column in data['columns']:
            headers.append((column['label'], column['type']))
            if column['type'] == 'monetary':
                headers.append((column['label'] + ' · ' + self.env._('Currency'), 'char'))
        for index, (label, kind) in enumerate(headers):
            sheet.write_string(0, index, label, header)
            sheet.set_column(index, index, 14 if kind in formats or kind in ('boolean', 'monetary') else 28)
        for line, row in enumerate(data['rows'], 1):
            index = 0
            for column in data['columns']:
                kind, value = column['type'], row[column['key']]
                if kind == 'boolean':
                    sheet.write_boolean(line, index, bool(value))
                elif value is False or value is None or value == '':
                    sheet.write_blank(line, index, None)
                elif kind == 'monetary':
                    sheet.write_number(line, index, value, money_format(row['_decimals'].get(column['key'], 2)))
                elif kind in {'integer', 'float'}:
                    sheet.write_number(line, index, value, formats[kind])
                elif kind == 'date':
                    sheet.write_datetime(line, index, fields.Date.to_date(value), formats['date'])
                elif kind == 'datetime':
                    sheet.write_datetime(line, index, self._local(value), formats['datetime'])
                else:
                    sheet.write_string(line, index, row['_display'][column['key']])
                index += 1
                if kind == 'monetary':
                    sheet.write_string(line, index, row['_currency_codes'][column['key']])
                    index += 1
        sheet.freeze_panes(1, 0)
        sheet.autofilter(0, 0, max(len(data['rows']), 1), len(headers) - 1)
        about = book.add_worksheet(self.env._('About'))
        if rtl:
            about.right_to_left()
        about.set_column(0, 0, 24, header)
        about.set_column(1, 1, 60)
        truncated = data['total'] > EXPORT_LIMIT
        for line, (label, value) in enumerate((
                (self.env._('Report'), data['name']), (self.env._('Company'), data['company']),
                (self.env._('Generated (UTC)'), data['at']),
                (self.env._('Records'), self.env._('%(shown)s of %(total)s', shown=len(data['rows']), total=data['total'])),
                (self.env._('Note'), self.env._('Only the first 1,000 records are included. Narrow the filters for a complete export.')
                    if truncated else self.env._('All matching records are included.')))):
            about.write_string(line, 0, label)
            about.write_string(line, 1, str(value))
        book.close()
        self._record_export(report_id, 'xlsx', data)
        return {'filename': f'jakh-report-{report_id}.xlsx', 'xlsx': base64.b64encode(output.getvalue()).decode(),
                'truncated': truncated}

    @api.model
    def _xlsx_money_format(self, currency):
        return money_number_format(currency.decimal_places)

    def _record_export(self, report_id, file_format, data):
        row = self.sudo().browse(report_id)  # the audit names the definition; the export was read with the caller's rights
        self.env['jakh.audit.event']._append(row.company_id, 'export.' + file_format, row, {
            'model': data['model'], 'records': len(data['rows']),
            'fields': [column['key'] for column in data['columns']], 'source': 'report builder'})

    @api.model
    def print_report(self, report_id, pdf=False):
        row = self._get_definition(report_id)
        if pdf:
            if self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') != 'true':
                raise UserError(self.env._('PDF export requires acceptance of this runtime. HTML print and CSV are available.'))
            return {'type': 'ir.actions.act_url', 'target': 'download', 'url': f'/jakh/designer/pdf/{row.id}'}
        return self.env.ref('jakh_designer.action_designer_report').report_action(row, config=False)

    # ------------------------------------------------------------------ shared reports

    @api.model
    def get_shared_reports(self):
        """Reports shared with this person's designation, in their companies (they run them with their own rights)."""
        user = self.env.user
        if not user._is_internal() or not user.jakh_access_preset_id:
            return []
        rows = self.sudo().search([('share_preset_ids', 'in', user.jakh_access_preset_id.ids),
                                   ('company_id', 'in', user.company_ids.ids)])
        return [{'id': row.id, 'name': row.name, 'model': row.target_model, 'company': row.company_id.display_name,
                 'model_label': self.env['ir.model']._get(row.target_model).name} for row in rows]

    @api.model
    def open_shared_report(self, report_id):
        """What a person of a shared designation sees: the definition's name and columns, then their own records."""
        row = self._get_definition(report_id)
        return {'id': row.id, 'name': row.name, 'model': row.target_model, 'company': row.company_id.display_name,
                'viewer': self._is_viewer(),
                'pdf_ready': self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') == 'true'}


class JakhReportCatalogueShared(models.Model):
    """The Reports hub lists the reports shared with the person's designation (no new menu)."""
    _inherit = 'jakh.report.catalogue'

    @api.model
    def get_catalogue(self):
        sections = super().get_catalogue()
        shared = self.env['jakh.designer.report'].get_shared_reports()
        if shared:
            sections.append({'key': 'jakh_shared_reports', 'label': self.env._('Shared with you'), 'entries': [{
                'code': 'S%d' % item['id'], 'name': item['name'],
                'purpose': self.env._('%(type)s in %(company)s, with your own access.', type=item['model_label'], company=item['company']),
                'audience': '', 'display': ['list'], 'exports': ['xlsx', 'csv'], 'level': '', 'frequency': '', 'native': False,
                'where': self.env._('Shared report'), 'menu_id': False, 'opens': False,
                'action_id': {'type': 'ir.actions.client', 'tag': 'jakh_report_builder', 'name': item['name'],
                              'context': {'jakh_report_id': item['id']}}} for item in shared]})
        return sections


class JakhDesignerReportPdfGate(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_designer.report_document'}

    def _jakh_check_pdf_source_access(self, report, source_ids):
        if report.report_name == 'jakh_designer.report_document':
            # Shared reports authorize their definition by designation. Data
            # still comes from the caller's own access in get_report_data().
            for report_id in source_ids:
                self.env['jakh.designer.report']._get_definition(report_id)
            return
        return super()._jakh_check_pdf_source_access(report, source_ids)

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        report = self._get_report(report_ref)
        if report.report_name == 'jakh_designer.report_document':
            if self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') != 'true':
                raise UserError(self.env._('PDF export requires acceptance of this runtime. HTML print and CSV are available.'))
            self = self.with_context(jakh_designer_output='pdf')
        return super()._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)


class JakhDesignerReportDocument(models.AbstractModel):
    _name = 'report.jakh_designer.report_document'
    _description = 'Permission Aware JAKH Report Output'

    @api.model
    def _get_report_values(self, docids, data=None):
        if len(docids) != 1:
            raise UserError(self.env._('Print one report at a time.'))
        Report = self.env['jakh.designer.report']
        report = Report._get_definition(docids[0])
        result = Report.get_report_data(report.id, EXPORT_LIMIT)
        # R44: printing (HTML or PDF) is audited like CSV and Excel.
        Report._record_export(report.id, self.env.context.get('jakh_designer_output') or 'html', result)
        return {'doc_ids': report.ids, 'doc_model': report._name, 'docs': report, 'result': result}
