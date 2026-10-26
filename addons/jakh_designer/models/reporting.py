import base64
import csv
import io
import math
from datetime import timezone as utc_zone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import xlsxwriter

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date, format_datetime, formatLang

from .designer import TARGETS

SCALAR_TYPES = {'char', 'text', 'boolean', 'integer', 'float', 'monetary', 'date', 'datetime', 'selection'}
OPERATORS = {'=', '!=', 'ilike', '>', '>=', '<', '<='}
TECHNICAL_PREFIXES = ('message_', 'activity_', 'jakh_process_', 'access_', 'rating_',
                      'avatar_', 'image_', 'kanban_', 'decoration_', 'alias_')
TECHNICAL_FIELDS = {'display_name', 'icon', 'color', 'has_message', 'is_favorite',
                    'phone_sanitized', 'email_normalized', 'is_email_bounced'}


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

    def _guard(self):
        self.env['jakh.designer.design']._guard()

    def _field_catalog(self, model):
        self.env['jakh.designer.design']._target(model)
        if model not in TARGETS:   # custom screens keep their company elsewhere (x_company_id)
            raise ValidationError(self.env._('Reports and automations cover the supported business forms; custom screens are not offered yet.'))
        # fields_get honors field groups. Do not sudo this call or data reads.
        available = self.env[model].fields_get(attributes=['string', 'type', 'selection', 'currency_field', 'digits'])
        return {key: item for key, item in available.items()
            if item['type'] in SCALAR_TYPES and key not in TECHNICAL_FIELDS
            and not key.startswith(TECHNICAL_PREFIXES)
            and (item['type'] != 'monetary' or item.get('currency_field') in available)}

    def _validated_spec(self, model, spec):
        catalog = self._field_catalog(model)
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
        if not isinstance(spec['order'], str) or spec['order'] not in {'id asc', 'id desc', 'create_date asc', 'create_date desc'}:
            raise ValidationError(self.env._('Unsupported report ordering.'))
        filters = spec['filters']
        if not isinstance(filters, list) or len(filters) > 8:
            raise ValidationError(self.env._('Use at most eight AND filters.'))
        domain = []
        for item in filters:
            if not isinstance(item, dict) or set(item) != {'field', 'operator', 'value'}:
                raise ValidationError(self.env._('Unsupported report filter.'))
            key, operator, value = item['field'], item['operator'], item['value']
            if not isinstance(key, str) or not isinstance(operator, str) or key not in catalog or operator not in OPERATORS:
                raise AccessError(self.env._('A report filter is unavailable to your role.'))
            kind = catalog[key]['type']
            if operator == 'ilike' and kind not in {'char', 'text'}:
                raise ValidationError(self.env._('Contains applies only to text columns.'))
            try:
                if kind in {'integer', 'float', 'monetary'}:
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
            except (TypeError, ValueError, OverflowError) as error:
                raise ValidationError(self.env._('A filter has an invalid value.')) from error
            domain.append((key, operator, value))
        return catalog, domain

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._('Use the report builder to save a definition.'))

    def write(self, values):
        raise AccessError(self.env._('Use the report builder to save a definition.'))

    def unlink(self):
        raise AccessError(self.env._('Report definitions cannot be deleted here.'))

    @api.model
    def get_report_catalog(self):
        self._guard()
        catalog = self.env['jakh.designer.design'].get_catalog()
        return {'models': [{**entry, 'fields': self._field_catalog(entry['model'])} for entry in catalog['models']
                           if not entry['screen']],
            'companies': [{'id': company.id, 'name': company.display_name} for company in self.env.companies],
            'reports': [{'id': row.id, 'name': row.name, 'model': row.target_model, 'spec': row.spec,
                'company_id': row.company_id.id, 'version': row.version} for row in self.search([('company_id', 'in', self.env.companies.ids)])],
            'pdf_ready': self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') == 'true'}

    def _get_definition(self, report_id):
        self._guard()
        if type(report_id) is not int:
            raise ValidationError(self.env._('Invalid report definition.'))
        row = self.browse(report_id).exists()
        if row:
            row.check_access('read')
        if not row or row.company_id not in self.env.companies:
            raise AccessError(self.env._('The report is outside your selected companies.'))
        return row

    @api.model
    def save_report(self, name, model, company_id, spec, report_id=False, expected_version=False):
        self._guard()
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise ValidationError(self.env._('Enter a report name of 1 to 100 characters.'))
        if type(company_id) is not int or company_id not in self.env.companies.ids:
            raise AccessError(self.env._('Choose one of your selected companies.'))
        self._validated_spec(model, spec)
        values = {'name': name.strip(), 'target_model': model, 'company_id': company_id, 'spec': spec}
        if report_id:
            row = self._get_definition(report_id)
            self.env.cr.execute('SELECT id FROM jakh_designer_report WHERE id = %s FOR UPDATE', [row.id])
            row.invalidate_recordset()
            if type(expected_version) is not int or row.version != expected_version:
                raise UserError(self.env._('The report was changed. Reload before saving.'))
            values['version'] = row.version + 1
            super(JakhDesignerReport, row.sudo()).write(values)
        else:
            values['owner_id'] = self.env.uid
            row = super(JakhDesignerReport, self.sudo()).create(values)
        return {'id': row.id, 'version': row.version}

    @api.model
    def get_report_data(self, report_id, limit=200):
        row = self._get_definition(report_id)
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValidationError(self.env._('Report previews allow up to 1,000 records.'))
        catalog, domain = self._validated_spec(row.target_model, row.spec)
        target = self.env[row.target_model].with_company(row.company_id).with_context(allowed_company_ids=[row.company_id.id])
        domain = [('company_id', '=', row.company_id.id)] + domain
        records = target.search(domain, limit=limit, order=row.spec['order'])
        currency_fields = {catalog[key]['currency_field'] for key in row.spec['columns'] if catalog[key]['type'] == 'monetary'}
        # Read each actual native currency dependency under the caller's ACLs.
        # A signed company-currency amount can differ from invoice currency in
        # the same record; never substitute the report company's currency.
        selected = list(dict.fromkeys(row.spec['columns'] + sorted(currency_fields)))
        values = records.read(selected)
        currency_ids = {value[key][0] for value in values for key in currency_fields if value[key]}
        currencies = self.env['res.currency'].browse(sorted(currency_ids))
        currencies.check_access('read')
        codes = {currency['id']: currency['name'] for currency in currencies.read(['name'])}
        for value in values:
            display, currency_codes = {}, {}
            for key in row.spec['columns']:
                kind, raw = catalog[key]['type'], value[key]
                if kind == 'monetary':
                    reference = value[catalog[key]['currency_field']]
                    currency = currencies.browse(reference[0]) if reference else currencies.browse()
                    code = codes.get(currency.id, '') if currency else ''
                    currency_codes[key] = code
                    display[key] = (formatLang(self.env, raw, currency_obj=currency) + ' ' + code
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
                    display[key] = format_datetime(self.env, raw, tz=self.env.context.get('tz') or self.env.user.tz or 'UTC')
                else:
                    display[key] = str(raw)
            # Keep selected raw values (including numeric zero and False) for
            # CSV. Display strings are text, never executable HTML fragments.
            for dependency in currency_fields - set(row.spec['columns']):
                value.pop(dependency, None)
            value['_display'] = display
            value['_currency_codes'] = currency_codes
        result = {'name': row.name, 'model': row.target_model, 'company': row.company_id.display_name,
            'columns': [{'key': key, 'label': catalog[key]['string'], 'type': catalog[key]['type']} for key in row.spec['columns']],
            'rows': values, 'group_by': row.spec['group_by'], 'total': target.search_count(domain),
            'limit': limit, 'at': fields.Datetime.to_string(fields.Datetime.now())}
        groups = {}
        for value in values:
            key = value['_display'][row.spec['group_by']] if row.spec['group_by'] else ''
            groups.setdefault(key, []).append(value)
        result['groups'] = [{'name': name, 'rows': rows} for name, rows in groups.items()]
        return result

    @api.model
    def export_csv(self, report_id):
        data = self.get_report_data(report_id, 1000)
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
                values.append(safe_cell(value))
                if column['type'] == 'monetary':
                    values.append(safe_cell(row['_currency_codes'][column['key']]))
            writer.writerow(values)
        self._record_export(report_id, 'csv', data)
        return {'filename': f'jakh-report-{report_id}.csv', 'csv': '\ufeff' + stream.getvalue(),
                'truncated': data['total'] > 1000}

    @api.model
    def export_xlsx(self, report_id):
        data = self.get_report_data(report_id, 1000)
        output = io.BytesIO()
        # Text stays text: no formulas, links or numbers are inferred from strings.
        book = xlsxwriter.Workbook(output, {'in_memory': True, 'strings_to_formulas': False,
                                            'strings_to_urls': False, 'strings_to_numbers': False})
        rtl = (self.env.user.lang or '').startswith('ar')
        header = book.add_format({'bold': True, 'bg_color': '#E6F2EF', 'border': 1, 'text_wrap': True, 'valign': 'top'})
        formats = {'integer': book.add_format({'num_format': '#,##0'}),
                   'float': book.add_format({'num_format': '#,##0.00'}),
                   'monetary': book.add_format({'num_format': '#,##0.00'}),
                   'date': book.add_format({'num_format': 'yyyy-mm-dd'}),
                   'datetime': book.add_format({'num_format': 'yyyy-mm-dd hh:mm'})}
        try:
            timezone = ZoneInfo(self.env.context.get('tz') or self.env.user.tz or 'UTC')
        except (ZoneInfoNotFoundError, ValueError):
            timezone = utc_zone.utc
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
            sheet.set_column(index, index, 14 if kind in formats or kind == 'boolean' else 28)
        for line, row in enumerate(data['rows'], 1):
            index = 0
            for column in data['columns']:
                kind, value = column['type'], row[column['key']]
                if kind == 'boolean':
                    sheet.write_boolean(line, index, bool(value))
                elif value is False or value is None:
                    sheet.write_blank(line, index, None)
                elif kind in {'integer', 'float', 'monetary'}:
                    sheet.write_number(line, index, value, formats[kind])
                elif kind == 'date':
                    sheet.write_datetime(line, index, fields.Date.to_date(value), formats['date'])
                elif kind == 'datetime':
                    local = fields.Datetime.to_datetime(value).replace(tzinfo=utc_zone.utc).astimezone(timezone)
                    sheet.write_datetime(line, index, local.replace(tzinfo=None), formats['datetime'])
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
        truncated = data['total'] > 1000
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

    def _record_export(self, report_id, file_format, data):
        row = self.browse(report_id)
        self.env['jakh.audit.event']._append(row.company_id, 'export.' + file_format, row, {
            'model': data['model'], 'records': len(data['rows']),
            'fields': [column['key'] for column in data['columns']], 'source': 'report builder'})

    @api.model
    def print_report(self, report_id, pdf=False):
        row = self._get_definition(report_id)
        if pdf and self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') != 'true':
            raise UserError(self.env._('PDF export requires acceptance of this runtime. HTML print and CSV are available.'))
        action = self.env.ref('jakh_designer.action_designer_report').report_action(row, config=False)
        action['report_type'] = 'qweb-pdf' if pdf else 'qweb-html'
        return action


class JakhDesignerReportPdfGate(models.Model):
    _inherit = 'ir.actions.report'

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        report = self._get_report(report_ref)
        if (report.report_name == 'jakh_designer.report_document'
                and self.env['ir.config_parameter'].sudo().get_str('jakh_designer.pdf_accepted') != 'true'):
            raise UserError(self.env._('PDF export requires acceptance of this runtime. HTML print and CSV are available.'))
        return super()._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)


class JakhDesignerReportDocument(models.AbstractModel):
    _name = 'report.jakh_designer.report_document'
    _description = 'Permission Aware JAKH Report Output'

    @api.model
    def _get_report_values(self, docids, data=None):
        if len(docids) != 1:
            raise UserError(self.env._('Print one report at a time.'))
        report = self.env['jakh.designer.report']._get_definition(docids[0])
        return {'doc_ids': report.ids, 'doc_model': report._name, 'docs': report,
                'result': report.get_report_data(report.id, 1000)}
