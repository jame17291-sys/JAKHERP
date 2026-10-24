"""Read-only tools for AI apps. Each runs as the signed-in person through the normal ORM.

Record rules, company scope, field groups (finance, HR) and designation access apply as
they do on screen; nothing here uses sudo for business data. Only the listed business
models are offered, only scalar, link and list fields, and never technical, binary or
secret-looking fields. No tool creates, changes, approves, posts, pays or deletes.
"""
import re
from datetime import date, datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext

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
            'access': 'read-only: the records and fields your role can see; nothing can be created, changed, approved, posted, paid or deleted',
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

    @api.model
    def _run_tool(self, name, arguments):
        method = getattr(self, '_tool_' + name, None) if name in TOOLS else None
        if method is None:
            raise ToolInputError('Unknown tool %r.' % name)
        if not isinstance(arguments, dict):
            raise ToolInputError('arguments must be an object.')
        allowed = TOOLS[name]['inputSchema'].get('properties', {})
        unknown = set(arguments) - set(allowed)
        if unknown:
            raise ToolInputError('Unknown arguments: ' + ', '.join(sorted(unknown)))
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


def _tool(name, title, description, properties=None, required=()):
    schema = {'type': 'object', 'properties': properties or {}, 'additionalProperties': False}
    if required:
        schema['required'] = list(required)
    return name, {'name': name, 'title': title, 'description': description, 'inputSchema': schema,
                  'annotations': dict(_READ, title=title)}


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
])
