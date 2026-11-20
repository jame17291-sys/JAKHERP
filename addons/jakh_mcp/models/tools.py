"""Tools for AI apps. Each runs as the signed-in person through the normal ORM.

Record rules, company scope, field groups (finance, HR) and designation access apply as
they do on screen; nothing here uses sudo for business data. Only the listed business
models are offered, only scalar, link and list fields, and never technical, binary or
secret-looking fields. The read tools create, change, approve, post, pay or delete nothing.

The draft tools (DRAFT_TOOLS) are offered only on a connection the person allowed to prepare
drafts (controllers/mcp.py). They go through jakh_core's Excel engine like a filled workbook:
a preview that is always rolled back, then an import of exactly the previewed rows, all or
none, drafts only, recorded in Business Audit. They never approve, post, pay or delete.

The Designer tools (DESIGNER_TOOLS) are offered on such a connection to a Settings
administrator when jakh_designer is installed. They use the Designer's own controlled API:
form layouts are saved as drafts (save_draft, version-checked) and never published here;
report definitions are saved private to their owner and previewed with the person's rights.
"""
import re
from datetime import date, datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext

from odoo.addons.jakh_core.excel_registry import GROUPS, SHEETS

# The business records an assistant may read, in the order the contracting flow uses them.
MODELS = (
    'crm.lead', 'jakh.estimate', 'jakh.estimate.line', 'sale.order', 'sale.order.line',
    'project.project', 'project.task', 'jakh.wbs', 'jakh.cost.code', 'jakh.project.location',
    'jakh.project.contract', 'jakh.project.contract.line', 'jakh.project.variation', 'jakh.project.budget.revision',
    'jakh.project.forecast', 'jakh.project.cash.forecast', 'jakh.project.schedule.progress',
    'jakh.project.threshold.alert', 'jakh.bank.guarantee', 'jakh.project.final.account',
    'jakh.purchase.request', 'jakh.purchase.request.line', 'purchase.order', 'purchase.order.line',
    'jakh.material.request', 'jakh.material.return', 'jakh.site.receipt', 'jakh.site.diary',
    'jakh.resource.assignment', 'jakh.site.resource',
    'jakh.subcontract.application', 'jakh.subcontract.payment.certificate', 'jakh.subcontract.amendment',
    'jakh.subcontract.service.entry',
    'jakh.payment.certificate', 'jakh.payment.certificate.line', 'account.move', 'account.move.line', 'account.payment',
    'jakh.document', 'jakh.document.revision', 'jakh.assurance.case',
    'res.partner', 'product.product', 'stock.picking', 'stock.quant', 'maintenance.equipment',
    'hr.employee.public', 'account.analytic.line',
)
SCALAR = {'char', 'text', 'html', 'boolean', 'integer', 'float', 'monetary', 'date', 'datetime', 'selection'}
LINKS = {'many2one', 'one2many', 'many2many'}
NUMERIC = {'integer', 'float', 'monetary'}
OPERATORS = {'=', '!=', '>', '>=', '<', '<=', 'ilike', 'not ilike', 'in', 'not in'}
GRANULARITY = {'day', 'week', 'month', 'quarter', 'year'}
TECHNICAL_PREFIXES = ('message_', 'activity_', 'jakh_process_', 'access_', 'rating_', 'avatar_', 'image_',
                      'kanban_', 'decoration_', 'alias_', 'website_message', '__')
TECHNICAL_FIELDS = {'icon', 'color', 'has_message', 'is_favorite', 'phone_sanitized', 'email_normalized',
                    'is_email_bounced', 'write_uid', 'create_uid'}
SECRET = re.compile(r'token|password|secret|signature|api_?key|totp|hash|private_key')
MAX_TEXT = 4000
MAX_IDS = 100
MAX_LIMIT = 200
MAX_READ = 50
DEFAULT_FIELDS = 20
MAX_IMPORT_ROWS = 500   # per sheet and call; a workbook may hold 10,000
MAX_CELL = 2000


class ToolInputError(ValueError):
    """The assistant asked for something the tool cannot do; the message tells it what to change."""


def _plain(value):
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%dT%H:%M:%SZ')
    if isinstance(value, date):
        return value.isoformat()
    return value


class McpTools(models.AbstractModel):
    _name = 'jakh.mcp.tools'
    _description = 'Read-only tools for AI connections'

    # ------------------------------------------------------------------ catalog

    def _offered_models(self):
        """Offered models this person can read, in MODELS order."""
        result = []
        for name in MODELS:
            if name in self.env and self.env[name].has_access('read'):
                result.append(name)
        return result

    def _offered_model(self, name):
        if not isinstance(name, str) or name not in MODELS or name not in self.env:
            raise ToolInputError('Unknown model. Call list_models for the models you can read.')
        if not self.env[name].has_access('read'):
            raise ToolInputError('Your role cannot read %s.' % name)
        return self.env[name]

    def _field_catalog(self, Model):
        """Readable fields: fields_get applies field groups (finance, HR) for this person."""
        described = Model.fields_get(attributes=['string', 'type', 'selection', 'relation', 'help', 'required',
                                                 'store', 'currency_field'])
        result = {}
        for name, item in described.items():
            if (name in TECHNICAL_FIELDS or name.startswith(TECHNICAL_PREFIXES) or SECRET.search(name)
                    or item['type'] not in SCALAR | LINKS):
                continue
            result[name] = item
        result.pop('display_name', None)
        return result

    def _chosen_fields(self, Model, catalog, requested):
        if requested is None:
            names = [name for name, item in catalog.items() if item.get('store') and item['type'] not in {'one2many', 'many2many', 'html', 'text'}]
            return names[:DEFAULT_FIELDS]
        if not isinstance(requested, list) or not requested or len(requested) > 40:
            raise ToolInputError('fields must be a list of 1 to 40 field names from describe_model.')
        unknown = [name for name in requested if not isinstance(name, str) or name not in catalog]
        if unknown:
            raise ToolInputError('Unknown or unreadable fields: %s. Call describe_model.' % ', '.join(map(str, unknown[:10])))
        return list(dict.fromkeys(requested))

    # ------------------------------------------------------------------ values

    def _scalar(self, value):
        if value is None or isinstance(value, (bool, int, float)):
            return value
        if isinstance(value, str) and len(value) <= 200:
            return value
        raise ToolInputError('Filter values must be text (at most 200 characters), numbers, true/false or null.')

    def _build_domain(self, catalog, filters, search):
        domain = []
        if search not in (None, ''):
            if not isinstance(search, str) or len(search) > 200:
                raise ToolInputError('search must be text of at most 200 characters.')
            domain.append(('display_name', 'ilike', search))
        if filters in (None, []):
            return domain
        if not isinstance(filters, list) or len(filters) > 10:
            raise ToolInputError('filters must be a list of at most 10 conditions.')
        for item in filters:
            if not isinstance(item, dict) or set(item) - {'field', 'operator', 'value'} or 'field' not in item:
                raise ToolInputError('Each filter is {"field", "operator", "value"}.')
            name, operator, value = item['field'], item.get('operator', '='), item.get('value')
            if name != 'id' and name not in catalog:
                raise ToolInputError('Cannot filter on %r. Call describe_model.' % name)
            if operator not in OPERATORS:
                raise ToolInputError('Supported operators: ' + ', '.join(sorted(OPERATORS)))
            if operator in ('in', 'not in'):
                if not isinstance(value, list) or len(value) > MAX_LIMIT:
                    raise ToolInputError('"in" and "not in" need a list of at most 200 values.')
                value = [self._scalar(entry) for entry in value]
            else:
                value = self._scalar(value)
            domain.append((name, operator, value))
        return domain

    def _output_value(self, item, value):
        kind = item['type']
        if kind == 'many2one':
            return {'id': value[0], 'name': value[1]} if value else None
        if kind in ('one2many', 'many2many'):
            return {'ids': value[:MAX_IDS], 'count': len(value)}
        if kind == 'html':
            value = html2plaintext(value or '') if value else ''
        if isinstance(value, str) and len(value) > MAX_TEXT:
            return value[:MAX_TEXT] + ' …'
        if value is False and kind not in ('boolean', 'integer', 'float', 'monetary'):
            return None
        return _plain(value)

    def _output_rows(self, records, catalog, names):
        currencies = sorted({catalog[name]['currency_field'] for name in names
                             if catalog[name]['type'] == 'monetary' and catalog[name].get('currency_field') in catalog})
        read = list(dict.fromkeys(names + currencies))
        rows = []
        for values in records.read(['display_name'] + read):
            row = {'id': values['id'], 'display_name': values.get('display_name')}
            for name in read:
                row[name] = self._output_value(catalog[name], values[name])
            rows.append(row)
        return rows

    def _company_env(self, company_id):
        if company_id in (None, ''):
            return self
        if type(company_id) is not int or company_id not in self.env.user.company_ids.ids:
            raise ToolInputError('company_id must be one of your companies (see get_context).')
        return self.with_context(allowed_company_ids=[company_id])

    def _order_clause(self, catalog, order):
        if order in (None, ''):
            return None
        if not isinstance(order, str) or len(order) > 120:
            raise ToolInputError('order is like "date desc" or "name asc, id desc".')
        parts = []
        for chunk in order.split(',')[:3]:
            words = chunk.split()
            if not 1 <= len(words) <= 2 or (words[0] != 'id' and (words[0] not in catalog or not catalog[words[0]].get('store'))) \
                    or (len(words) == 2 and words[1].lower() not in ('asc', 'desc')):
                raise ToolInputError('Order by stored fields from describe_model, each followed by asc or desc.')
            parts.append(' '.join(words))
        return ', '.join(parts)

    # ------------------------------------------------------------------ tools

    def _tool_get_context(self):
        user = self.env.user
        tz = user.tz or 'UTC'
        return {
            'user': {'id': user.id, 'name': user.name, 'language': user.lang, 'time_zone': tz,
                     'designation': user.sudo().jakh_access_preset_id.name or user.jakh_designation or None},
            'companies': [{'id': company.id, 'name': company.name, 'currency': company.currency_id.name}
                          for company in user.company_ids],
            'default_company_id': user.company_id.id,
            'today': fields.Date.context_today(self).isoformat(),
            'access': ('read the records and fields your role can see, and prepare drafts through the Excel import '
                       '(list_import_screens, preview_import, import_drafts); nothing can be approved, posted, paid or deleted'
                       if self.env.context.get('jakh_mcp_drafts') else
                       'read-only: the records and fields your role can see; nothing can be created, changed, approved, posted, paid or deleted'),
        }

    def _tool_list_models(self):
        IrModel = self.env['ir.model']
        return {'models': [{'model': name, 'label': IrModel._get(name).name} for name in self._offered_models()]}

    def _tool_describe_model(self, model):
        Model = self._offered_model(model)
        catalog = self._field_catalog(Model)
        described = []
        for name, item in catalog.items():
            entry = {'name': name, 'label': item['string'], 'type': item['type']}
            if item.get('relation'):
                entry['relation'] = item['relation']
                entry['relation_readable'] = item['relation'] in MODELS
            if item.get('selection'):
                entry['options'] = [{'value': value, 'label': label} for value, label in item['selection']]
            if item.get('help'):
                entry['help'] = item['help'][:300]
            if item.get('required'):
                entry['required'] = True
            if not item.get('store'):
                entry['stored'] = False
            described.append(entry)
        return {'model': model, 'label': self.env['ir.model']._get(model).name, 'fields': described,
                'default_fields': self._chosen_fields(Model, catalog, None)}

    def _tool_search_records(self, model, filters=None, search=None, fields=None, order=None, limit=50, offset=0,
                             company_id=None):
        tools = self._company_env(company_id)
        Model = tools._offered_model(model)
        catalog = tools._field_catalog(Model)
        names = tools._chosen_fields(Model, catalog, fields)
        domain = tools._build_domain(catalog, filters, search)
        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT or type(offset) is not int or offset < 0:
            raise ToolInputError('limit is 1 to 200 and offset is 0 or more.')
        records = Model.search(domain, limit=limit, offset=offset, order=tools._order_clause(catalog, order))
        return {'model': model, 'total': Model.search_count(domain), 'offset': offset,
                'records': tools._output_rows(records, catalog, names)}

    def _tool_read_records(self, model, ids, fields=None):
        Model = self._offered_model(model)
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_READ or any(type(item) is not int for item in ids):
            raise ToolInputError('ids is a list of 1 to 50 record ids.')
        catalog = self._field_catalog(Model)
        names = self._chosen_fields(Model, catalog, fields)
        records = Model.browse(list(dict.fromkeys(ids))).exists()
        records.check_access('read')
        return {'model': model, 'records': self._output_rows(records, catalog, names),
                'missing': sorted(set(ids) - set(records.ids))}

    def _tool_summarize_records(self, model, group_by, measures=None, filters=None, search=None, limit=100, company_id=None):
        tools = self._company_env(company_id)
        Model = tools._offered_model(model)
        catalog = tools._field_catalog(Model)
        if not isinstance(group_by, list) or not 1 <= len(group_by) <= 2:
            raise ToolInputError('group_by is a list of 1 or 2 fields; dates may add a period, like "date:month".')
        groups = []
        for entry in group_by:
            name, _colon, period = entry.partition(':') if isinstance(entry, str) else ('', '', '')
            item = catalog.get(name)
            if not item or not item.get('store') or item['type'] not in {'char', 'boolean', 'selection', 'many2one', 'date', 'datetime', 'integer'}:
                raise ToolInputError('Group by stored text, status, link or date fields (describe_model).')
            if period and (item['type'] not in ('date', 'datetime') or period not in GRANULARITY):
                raise ToolInputError('Date periods: ' + ', '.join(sorted(GRANULARITY)))
            groups.append(name + (':' + period if period else (':month' if item['type'] in ('date', 'datetime') else '')))
        measures = measures or []
        if not isinstance(measures, list) or len(measures) > 5 or any(
                not isinstance(name, str) or catalog.get(name, {}).get('type') not in NUMERIC or not catalog[name].get('store')
                for name in measures):
            raise ToolInputError('measures is a list of at most 5 stored number or amount fields.')
        # Amounts in different currencies are never added together: group by their currency as well.
        for name in measures:
            currency = catalog[name].get('currency_field')
            if catalog[name]['type'] == 'monetary' and currency in catalog and currency not in [item.split(':')[0] for item in groups]:
                groups.append(currency)
        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
            raise ToolInputError('limit is 1 to 200 groups.')
        domain = tools._build_domain(catalog, filters, search)
        aggregates = ['__count'] + [name + ':sum' for name in measures]
        rows = Model.formatted_read_group(domain, groupby=groups, aggregates=aggregates, limit=limit)
        result = []
        for row in rows:
            entry = {'count': row['__count']}
            for key in groups:
                value = row.get(key)
                # Links come back as (id, name), date periods as (start, label).
                entry[key] = {'value': _plain(value[0]), 'label': value[1]} if isinstance(value, tuple) else _plain(value)
            for name in measures:
                entry[name] = row.get(name + ':sum')
            result.append(entry)
        return {'model': model, 'group_by': groups, 'groups': result, 'truncated': len(rows) >= limit}

    def _tool_get_role_centre(self, period='month'):
        if period not in ('month', 'quarter', 'year'):
            raise ToolInputError('period is month, quarter or year.')
        try:
            return self.env['jakh.dashboard'].get_role_centre(period)
        except AccessError as error:
            raise ToolInputError(str(error)) from error

    # ------------------------------------------------------------------ drafts through the Excel import

    def _import_screen(self, screen):
        group = GROUPS.get(screen) if isinstance(screen, str) else None
        if not group or not all(model in self.env for model in group['sheets']):
            raise ToolInputError('Unknown screen. Call list_import_screens for the screens you can import.')
        return group

    def _tool_list_import_screens(self):
        Transfer = self.env['jakh.excel.transfer']
        screens = []
        for key, group in GROUPS.items():
            if not all(model in self.env for model in group['sheets']) or not self.env[group['sheets'][0]].has_access('create'):
                continue
            try:
                sheets = Transfer.new({'group_key': key})._sheets()
            except AccessError:
                continue
            entry = {'screen': key, 'title': group['title'][0], 'sheets': []}
            if group.get('note') == 'boq_intake':
                entry['note'] = "A tender study's BOQ lines are not imported here: the study's Import BOQ (reviewed intake) is for them."
            for model, spec, columns in sheets:
                described = []
                defaults = self.env[model].default_get([column.name for column in columns])
                for column in columns:
                    item = {'column': column.label, 'field': column.name, 'type': column.kind}
                    if column.required and column.name not in defaults:
                        item['required'] = True
                    if column.key:
                        item['identifies'] = 'With JAKH ID blank, a row with an existing code updates that record.'
                    if column.info:
                        item['reference_only'] = True
                    if column.selection:
                        item['choices'] = [label for _value, label in column.selection]
                    if column.kind == 'many2one':
                        item['type'] = 'link'
                        item['links_to'] = self.env['ir.model']._get(column.relation).name
                        item['type_it_as'] = ' or '.join(column.match) + ', exactly as in JAKH ERP, or #123 for JAKH ID 123'
                        if column.within:
                            item['looked_up_within'] = 'the same row\'s %s' % column.within[1].split('.')[0]
                    if column.kind == 'date':
                        item['format'] = 'YYYY-MM-DD'
                    described.append(item)
                entry['sheets'].append({'sheet': spec['title'][0], 'model': model,
                                        'columns': [{'column': 'JAKH ID', 'field': 'id', 'type': 'integer',
                                                     'note': 'Blank for a new record; the id of a record to change.'}] + described})
            screens.append(entry)
        return {'screens': screens, 'data_centre': {'action': 'jakh_core.action_data_centre', 'history': 'jakh_core.action_data_import_jobs',
                'scope': 'Module draft imports use the same engine as Excel. Setup and specialist workflows stay in their reviewed UI.'}, 'rules': (
            'Rows become drafts with the screen\'s defaults; only drafts can be changed; workflow fields are not columns. '
            'Send rows to preview_import first, fix every reported row, then import_drafts with the preview_id.')}

    def _checked_rows(self, group, rows):
        if not isinstance(rows, dict) or not rows:
            raise ToolInputError('rows is an object: {"<sheet>": [{"<column>": value, ...}, ...]}.')
        names = {}
        for model in group['sheets']:
            for name in (model, *SHEETS[model]['title']):
                names[name.strip().lower()] = model
        checked, seen = {}, set()
        for sheet, items in rows.items():
            model = names.get(sheet.strip().lower()) if isinstance(sheet, str) else None
            if not model:
                raise ToolInputError('Unknown sheet %r for this screen; use a sheet from list_import_screens.' % sheet)
            if model in seen:
                raise ToolInputError('Sheet %r is given twice.' % sheet)
            seen.add(model)
            if not isinstance(items, list) or not 1 <= len(items) <= MAX_IMPORT_ROWS:
                raise ToolInputError('Each sheet is a list of 1 to %d rows.' % MAX_IMPORT_ROWS)
            for number, item in enumerate(items, 1):
                if not isinstance(item, dict) or len(item) > 60:
                    raise ToolInputError('%s row %d must be an object of column: value.' % (sheet, number))
                for key, value in item.items():
                    if not isinstance(key, str) or not (value is None or isinstance(value, (str, int, float, bool))):
                        raise ToolInputError('%s row %d: values are text, numbers, true/false or null.' % (sheet, number))
                    if isinstance(value, str) and len(value) > MAX_CELL:
                        raise ToolInputError('%s row %d: a value is longer than %d characters.' % (sheet, number, MAX_CELL))
            checked[sheet] = items
        return checked

    def _preview_result(self, transfer, summary, errors, notes, can_import):
        title = transfer._title
        return {'preview_id': transfer.id if can_import else None, 'can_import': can_import,
                'sheets': {title(SHEETS[model]['title']): counts for model, counts in summary.items()},
                'errors': errors[:200], 'issues': transfer.issues or [], 'notes': notes,
                'next': ('Nothing was saved. Call import_drafts with this preview_id to keep exactly these rows.' if can_import else
                         'Nothing was saved. Fix the rows listed in errors (row numbers count the rows you sent, from 1) and preview again.'
                         if errors else 'Nothing was saved and nothing would change.')}

    def _tool_preview_import(self, screen, rows, company_id=None):
        tools = self._company_env(company_id)
        group = tools._import_screen(screen)
        checked = tools._checked_rows(group, rows)
        company = tools.env.company
        transfer = tools.env['jakh.excel.transfer'].create({
            'group_key': screen, 'company_id': company.id, 'mcp_rows': checked,
            'filename': 'AI connection: %s' % (tools.env.context.get('jakh_mcp_client') or 'API key')})
        summary, errors, notes, can_import = transfer._mcp_preview()
        return tools._preview_result(transfer, summary, errors, notes, can_import)

    def _tool_import_drafts(self, preview_id):
        if type(preview_id) is not int:
            raise ToolInputError('preview_id is the number preview_import returned.')
        transfer = self.env['jakh.excel.transfer'].browse(preview_id).exists()
        if not transfer or transfer.create_uid != self.env.user or not transfer.mcp_rows:
            raise ToolInputError('No preview with this preview_id; call preview_import again.')
        if transfer.state == 'done':
            raise ToolInputError('These rows were already imported.')
        summary, notes = transfer._mcp_import(self.env.context.get('jakh_mcp_client'))
        return {'imported': True, 'sheets': {transfer._title(SHEETS[model]['title']): counts for model, counts in summary.items()},
                'notes': notes, 'next': 'The records are drafts. People review, submit and approve them on their screens.'}

    # ------------------------------------------------------------------ Designer drafts (Settings administrators)

    def _tool_list_designer_items(self):
        Design, Report = self.env['jakh.designer.design'], self.env['jakh.designer.report']
        catalog = Design.get_catalog()
        designs = {design['model']: design for design in catalog['designs']}
        forms = []
        for entry in catalog['models']:
            design = designs.get(entry['model'])
            forms.append({'model': entry['model'], 'label': entry['label'], 'custom_screen': entry.get('screen', False),
                          'design_id': design['id'] if design else None,
                          'version': design['version'] if design else None,
                          'published': bool(design and design['published_revision_id']),
                          'amounts': entry.get('amounts', False),
                          'status_steps': [step['value'] for step in entry.get('states', [])],
                          'draft_layout': design['layout'] if design else None,
                          'published_field_types': {key: spec['type'] for key, spec in (design['registered_fields'] if design else {}).items()}})
        reports = Report.search([('company_id', 'in', self.env.companies.ids)])
        return {
            'forms': forms,
            'form_rules': ('A layout is {"schema": 1, "tabs": [{"id", "label", "sections": [{"id", "label", "fields": '
                           '[{"id", "label", "type", "visibility"}]}]}]}: 1-10 tabs, 1-20 sections per tab, at most 30 '
                           'sections and 80 fields; ids are unique, lowercase, start with a letter, at most 24 letters, digits '
                           'or _; labels 1-100 characters; type is char, text, boolean, integer, float, date, datetime, '
                           'selection (a dropdown: add "options": [1-30 {"value": a lowercase id, "label"}]), many2one (a link: '
                           'add "target": one of link_targets) or monetary (an amount in the form\'s own currency, only on '
                           'forms whose amounts is true); visibility is internal or financial. The fields are added to the '
                           'form; the original form stays. Published choices and links cannot change either. A field may '
                           'also have "show_if" and "require_if" ("always", or a condition): a condition is {"field": another '
                           'field id of the layout or "state" (only forms with status_steps), "operator": "=", "!=", "set" or '
                           '"not_set", "value" for = and != only}; dropdowns, text and dates take all four, links set/not_set, '
                           'checkboxes = true/false, numbers = and !=, the status = and != a step; text values have no quotes '
                           'or backslashes; a field for everyone cannot depend on a financial field. '
                           'A field type that was published cannot change. Pass the design\'s version as expected_version.'),
            'reports': [{'id': row.id, 'name': row.name, 'model': row.target_model, 'company_id': row.company_id.id,
                         'version': row.version, 'spec': row.spec} for row in reports],
            'report_models': [{'model': entry['model'], 'label': entry['label'], 'custom_screen': entry.get('screen', False)}
                              for entry in catalog['models']],
            'link_targets': catalog.get('link_targets', []),
            'next': 'Forms are only saved as drafts: a Settings administrator previews and publishes them in Administration, '
                    'Form Designer. Report definitions are private to you; call describe_report_fields before save_report.'}

    def _tool_describe_report_fields(self, model):
        if not isinstance(model, str):
            raise ToolInputError('model is one of report_models from list_designer_items.')
        fields_ = self.env['jakh.designer.report']._field_catalog(model)
        return {'model': model, 'fields': [
            {'name': name, 'label': item['string'], 'type': item['type'],
             **({'options': [label for _value, label in item['selection']]} if item.get('selection') else {})}
            for name, item in sorted(fields_.items())],
            'spec_rules': ('spec is {"columns": [1-12 distinct field names], "group_by": "" or one selected column that is '
                           'not text, float or monetary, "filters": [at most 8 {"field", "operator", "value"}; operators '
                           '= != ilike > >= < <=; ilike only for text], "order": "id asc", "id desc", "create_date asc" or '
                           '"create_date desc"}.')}

    def _tool_save_form_draft(self, model, layout, expected_version=None):
        Design = self.env['jakh.designer.design']
        if not isinstance(model, str):
            raise ToolInputError('model is one of forms from list_designer_items.')
        existing = Design.search([('target_model', '=', model)], limit=1)
        if existing and expected_version is None:
            raise ToolInputError('This form already has a design: pass its version from list_designer_items as expected_version.')
        design = Design.create_design(model) if not existing else {'id': existing.id, 'version': existing.version}
        saved = Design.save_draft(design['id'], expected_version if existing else design['version'], layout)
        return {'design_id': saved['id'], 'version': saved['version'], 'published': bool(saved['published_revision_id']),
                'next': 'Saved as a draft only: the form people use has not changed. A Settings administrator previews '
                        'the draft and publishes it in Administration, Form Designer.'}

    def _tool_save_report(self, name, model, spec, company_id=None, report_id=None, expected_version=None):
        Report = self.env['jakh.designer.report']
        company = company_id if company_id is not None else self.env.company.id
        saved = Report.save_report(name, model, company, spec, report_id=report_id or False,
                                   expected_version=expected_version if expected_version is not None else False)
        data = Report.get_report_data(saved['id'], limit=20)
        columns = [column['key'] for column in data['columns']]
        return {'report_id': saved['id'], 'version': saved['version'], 'total_records': data['total'],
                'columns': [{'field': column['key'], 'label': column['label']} for column in data['columns']],
                'preview': [{key: row['_display'].get(key, '') for key in columns} for row in data['rows']],
                'next': 'Saved as your private report definition (preview: the first 20 records). Open it in '
                        'Administration, Report Builder to export it to Excel or CSV, or to print it.'}

    def _tool_list_form_assignments(self, grant):
        return {
            'assignments': self.env['jakh.mcp.implementation']._available_drafts(grant),
            'layout_example': {'schema': 1, 'tabs': [{
                'id': 'tab_site', 'label': 'Site details', 'sections': [{
                    'id': 'section_site', 'label': 'Site', 'fields': [
                        {'id': 'field_crew', 'label': 'Crew size', 'type': 'integer', 'visibility': 'internal'},
                    ],
                }],
            }]},
            'next': 'Review the whole proposed layout with the person before submitting it. Start from the assignment’s '
                    'base_layout when provided. A Settings administrator reviews it before sending it to Form Designer.',
        }

    def _tool_submit_form_proposal(self, assignment_id, layout, *, grant):
        return self.env['jakh.mcp.implementation']._submit(grant, assignment_id, layout)

    @api.model
    def _run_tool(self, name, arguments, *, grant=None):
        method = getattr(self, '_tool_' + name, None) if name in TOOLS else None
        if method is None:
            raise ToolInputError('Unknown tool %r.' % name)
        if not isinstance(arguments, dict):
            raise ToolInputError('arguments must be an object.')
        allowed = TOOLS[name]['inputSchema'].get('properties', {})
        unknown = set(arguments) - set(allowed)
        if unknown:
            raise ToolInputError('Unknown arguments: ' + ', '.join(sorted(unknown)))
        if name in IMPLEMENTATION_TOOLS:
            return method(**arguments, grant=grant)
        return method(**arguments)


_FILTERS = {'type': 'array', 'maxItems': 10, 'description': 'AND conditions on fields from describe_model.',
            'items': {'type': 'object', 'required': ['field'], 'additionalProperties': False, 'properties': {
                'field': {'type': 'string'}, 'operator': {'type': 'string', 'enum': sorted(OPERATORS)},
                'value': {'description': 'Text, number, true/false, null, or a list for in / not in. Dates as YYYY-MM-DD.'}}}}
_MODEL = {'type': 'string', 'description': 'A model name from list_models, for example "jakh.payment.certificate".'}
_FIELDS = {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 40,
           'description': 'Field names from describe_model. Omit for the usual fields.'}
_SEARCH = {'type': 'string', 'maxLength': 200, 'description': 'Text the record name contains.'}
_COMPANY = {'type': 'integer', 'description': 'Only this company (an id from get_context). Omit for all your companies.'}
_READ = {'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False}
_DRAFTS = {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False}
_ROWS = {'type': 'object', 'description': (
    'The rows per sheet: {"<sheet>": [{"<column>": value, ...}, ...]}. Sheets and columns as list_import_screens names '
    'them (the column heading or its field). JAKH ID blank or left out for a new record. Values are text, numbers, '
    'true/false or null; links as their code or name, or #123; dates YYYY-MM-DD. At most 500 rows per sheet.'),
    'additionalProperties': {'type': 'array', 'items': {'type': 'object'}}}


def _tool(name, title, description, properties=None, required=(), annotations=_READ):
    schema = {'type': 'object', 'properties': properties or {}, 'additionalProperties': False}
    if required:
        schema['required'] = list(required)
    return name, {'name': name, 'title': title, 'description': description, 'inputSchema': schema,
                  'annotations': dict(annotations, title=title)}


TOOLS = dict([
    _tool('get_context', 'Who am I', 'The signed-in person, their designation, companies, language and today\'s date. '
          'Call this first; every other tool sees exactly what this person can see in JAKH ERP.'),
    _tool('list_models', 'List record types', 'The kinds of business records this person can read '
          '(tenders, BOQ, contracts, certificates, purchase requests, invoices, site diaries, quality cases and more).'),
    _tool('describe_model', 'Describe a record type', 'Fields of one record type: names, labels, types, status options '
          'and links, to choose fields, filters and groupings.', {'model': _MODEL}, ['model']),
    _tool('search_records', 'Search records', 'Find records with filters and return chosen fields. '
          'Returns the total number of matches and at most 200 records per call (use offset for more).',
          {'model': _MODEL, 'filters': _FILTERS, 'search': _SEARCH, 'fields': _FIELDS,
           'order': {'type': 'string', 'description': 'Like "date desc" or "name asc, id desc".'},
           'limit': {'type': 'integer', 'minimum': 1, 'maximum': MAX_LIMIT, 'default': 50},
           'offset': {'type': 'integer', 'minimum': 0, 'default': 0}, 'company_id': _COMPANY}, ['model']),
    _tool('read_records', 'Read records', 'Read up to 50 records by id with chosen fields.',
          {'model': _MODEL, 'ids': {'type': 'array', 'items': {'type': 'integer'}, 'minItems': 1, 'maxItems': MAX_READ},
           'fields': _FIELDS}, ['model', 'ids']),
    _tool('summarize_records', 'Summarize records', 'Count records and add up amounts, grouped by one or two fields '
          '(dates by day, week, month, quarter or year). Amounts in different currencies are kept apart.',
          {'model': _MODEL, 'group_by': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': 2,
                                         'description': 'Like ["project_id"] or ["date:month", "state"].'},
           'measures': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 5,
                        'description': 'Number or amount fields to add up.'},
           'filters': _FILTERS, 'search': _SEARCH,
           'limit': {'type': 'integer', 'minimum': 1, 'maximum': MAX_LIMIT, 'default': 100}, 'company_id': _COMPANY},
          ['model', 'group_by']),
    _tool('get_role_centre', 'Role centre', 'The person\'s role centre: key figures with the previous period and trend, '
          'and reminders of what waits for them (certificates, unbilled work, overdue invoices and more).',
          {'period': {'type': 'string', 'enum': ['month', 'quarter', 'year'], 'default': 'month'}}),
    _tool('list_import_screens', 'List import screens', 'The data-entry screens this person can prepare drafts on '
          '(tender studies, contracts with their BOQ, WBS, cost codes, locations, disciplines, purchase requests and more), '
          'with each sheet\'s columns: required ones, choices, and how to type links. Call this before preview_import.'),
    _tool('preview_import', 'Preview drafts', 'Check rows for one screen exactly as the Excel import would, and save nothing: '
          'per sheet how many records would be new, updated or unchanged, and every row that cannot be imported with the '
          'reason. Returns a preview_id when every row is valid. A preview is kept for about an hour.',
          {'screen': {'type': 'string', 'description': 'A screen from list_import_screens, for example "cost_codes".'},
           'rows': _ROWS, 'company_id': _COMPANY}, ['screen', 'rows']),
    _tool('import_drafts', 'Import the previewed drafts', 'Import exactly the rows of one valid preview, all of them or none: '
          'new records are drafts, and only drafts change. Nothing is submitted, approved, posted, paid or deleted; people do '
          'that on their screens. Recorded in Business Audit.',
          {'preview_id': {'type': 'integer', 'description': 'The preview_id preview_import returned.'}}, ['preview_id'],
          annotations=_DRAFTS),
])
_LAYOUT = {'type': 'object', 'description': 'The whole form layout, as form_rules in list_designer_items describes it.'}
_SPEC = {'type': 'object', 'description': 'The report definition, as spec_rules in describe_report_fields describes it.'}
TOOLS.update([
    _tool('list_designer_items', 'List Designer forms and reports', 'The forms the Form Designer can extend (with each '
          'one\'s draft layout, version and whether it is published), the layout rules, your saved report definitions and '
          'the record types reports can use. Settings administrators only.'),
    _tool('describe_report_fields', 'Report fields', 'The fields a report on one record type can show, group or filter on, '
          'and the rules for a report definition.', {'model': _MODEL}, ['model']),
    _tool('save_form_draft', 'Save a form draft', 'Save extra fields, sections and tabs for one supported form as the '
          'Form Designer\'s draft. Nothing changes on the form people use: a Settings administrator previews and publishes '
          'the draft. Replaces the whole draft layout.',
          {'model': _MODEL, 'layout': _LAYOUT,
           'expected_version': {'type': 'integer', 'description': 'The design\'s version from list_designer_items (omit only '
                                                                  'when the form has no design yet).'}},
          ['model', 'layout'], annotations=_DRAFTS),
    _tool('save_report', 'Save a report definition', 'Save a private report definition (columns, grouping, filters, order) '
          'for one company and preview its first 20 records with your own rights. Pass report_id and expected_version to '
          'change one of your saved reports.',
          {'name': {'type': 'string', 'maxLength': 100}, 'model': _MODEL, 'spec': _SPEC, 'company_id': _COMPANY,
           'report_id': {'type': 'integer'}, 'expected_version': {'type': 'integer'}},
          ['name', 'model', 'spec'], annotations=_DRAFTS),
])
# Offered only on a connection the person allowed to prepare drafts (controllers/mcp.py); the
# Designer tools also need a Settings administrator and jakh_designer.
DRAFT_TOOLS = ('list_import_screens', 'preview_import', 'import_drafts')
DESIGNER_TOOLS = ('list_designer_items', 'describe_report_fields', 'save_form_draft', 'save_report')
TOOLS.update([
    _tool('list_form_assignments', 'List assigned form drafts',
          'List the form drafts assigned to this connection, with the starting layout and expiry.', {}),
    _tool('submit_form_proposal', 'Submit a form draft for review',
          'Submit one complete Form Designer layout to the owner for review. It does not change the ERP form.',
          {'assignment_id': {'type': 'integer'},
           'layout': {'type': 'object', 'description': 'The complete layout. See list_form_assignments for an example.'}},
          ['assignment_id', 'layout'], annotations=_DRAFTS),
])
IMPLEMENTATION_TOOLS = ('list_form_assignments', 'submit_form_proposal')
