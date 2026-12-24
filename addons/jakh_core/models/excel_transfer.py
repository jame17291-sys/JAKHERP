"""Excel templates and imports for data-entry screens; excel_registry.py says which and how.

One workbook per screen group: a sheet per model (a header and its lines), row 1 the English
column names (* = required), row 2 the Arabic ones, data from row 3. The JAKH ID column names
an existing record; a blank ID with a matching key (a code) updates that record; any other
row creates one, as a draft with the screen's own defaults. Workflow fields are never
columns, and a row may change only a record that matches its sheet's 'editable' domain.
The preview runs the whole import inside a savepoint that is always rolled back; the import
runs it again and keeps it only when every row is valid. Everything runs with the person's
own rights through the normal ORM; columns their role cannot see are not in the workbook.
"""
from collections import Counter
import math
from datetime import date, datetime
import io
import re
import zipfile

from openpyxl import load_workbook
from psycopg2 import IntegrityError
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare
from odoo.tools.sql import escape_like_value

from ..excel_examples import EXAMPLES
from ..excel_registry import GROUPS, MAX_ROWS, SHEETS

MAX_UPLOAD = 20 * 1024 * 1024
MAX_LIST = 300
ID_LABEL = ('JAKH ID', 'معرّف JAKH')
TYPES = {'char', 'text', 'integer', 'float', 'monetary', 'boolean', 'date', 'selection', 'many2one'}
YES = {'yes', 'y', 'true', '1', 'نعم'}
NO = {'no', 'n', 'false', '0', 'لا'}
RECORD_ID = re.compile(r'#(\d{1,12})')


class RowError(Exception):
    """One row cannot be applied; the message is shown with its sheet and row."""
    def __init__(self, message, column=''):
        super().__init__(message)
        self.column = column


def _text(value):
    if value is None:
        return ''
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _plain(label):
    return _text(label).rstrip('*').strip().lower()


class Column:
    """One sheet column: the field, its kind and headings, and its registry options."""

    def __init__(self, name, described, described_ar, options):
        self.name, self.options = name, options
        self.kind = described['type']
        self.relation = described.get('relation')
        self.selection = described.get('selection') or []
        self.selection_ar = (described_ar or described).get('selection') or self.selection
        self.info = bool(options.get('info'))
        self.key = bool(options.get('key'))
        self.required = bool(described.get('required')) and not self.info
        english, arabic = options.get('label') or (described['string'], (described_ar or described)['string'])
        self.label, self.label_ar = english, arabic
        self.match = options.get('match') or ('name',)
        self.within = options.get('within')


class ExcelTransfer(models.TransientModel):
    _name = 'jakh.excel.transfer'
    _description = 'Excel template and import for a data-entry screen'

    group_key = fields.Selection(selection='_selection_groups', string='Screen', required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company,
                                 domain=lambda self: [('id', 'in', self.env.companies.ids)])
    include_existing = fields.Boolean(string='Include current records', default=lambda self: self.env.user.has_group('base.group_allow_export'),
                                      help='Fill the workbook with the records you can see, to change them and import them again.')
    record_ids = fields.Json()
    upload = fields.Binary(string='Filled workbook', attachment=False)
    filename = fields.Char()
    state = fields.Selection([('draft', 'Draft'), ('previewed', 'Previewed'), ('done', 'Imported')],
                             default='draft', required=True, readonly=True, string='Status')
    reviewed = fields.Boolean(string='I reviewed the preview')
    can_import = fields.Boolean(readonly=True)
    result = fields.Text(readonly=True)
    issues = fields.Json(readonly=True)
    note = fields.Text(compute='_compute_note')

    def write(self, vals):
        if set(vals) & {'upload', 'group_key', 'company_id', 'record_ids'}:
            vals = dict(vals, state='draft', can_import=False, reviewed=False, result=False, issues=False)
        return super().write(vals)

    @api.onchange('upload')
    def _onchange_upload(self):
        self.update({'state': 'draft', 'can_import': False, 'reviewed': False, 'result': False})

    # ------------------------------------------------------------------ groups

    def _arabic(self):
        return (self.env.lang or '').startswith('ar')

    def _title(self, pair):
        return pair[1] if self._arabic() else pair[0]

    @api.model
    def _selection_groups(self):
        return [(key, self._title(group['title'])) for key, group in GROUPS.items()
                if all(model in self.env for model in group['sheets'])]

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        context = self.env.context
        group = context.get('jakh_excel_group')
        if not group and context.get('active_model'):
            group = next((key for key, item in GROUPS.items() if item['sheets'][0] == context['active_model']), None)
        if group in GROUPS:
            values['group_key'] = group
            if context.get('active_model') == GROUPS[group]['sheets'][0] and context.get('active_ids'):
                values['record_ids'] = [int(record_id) for record_id in context['active_ids']][:MAX_ROWS]
        return values

    @api.depends('group_key', 'record_ids')
    def _compute_note(self):
        for transfer in self:
            if not transfer.group_key:
                transfer.note = False
                continue
            group = GROUPS[transfer.group_key]
            lines = [self.env._('Sheets: %s', ', '.join(self._title(SHEETS[model]['title']) for model in group['sheets']))]
            if transfer.record_ids:
                lines.append(self.env._('Current records: the %s you selected.', len(transfer.record_ids)))
            if group.get('note') == 'boq_intake':
                lines.append(self.env._('BOQ lines of a tender study: open the study and use Import BOQ (the reviewed BOQ intake).'))
            transfer.note = '\n'.join(lines)

    def _scoped(self):
        self.ensure_one()
        if self.company_id not in self.env.companies:
            raise AccessError(self.env._('Choose one of your allowed companies.'))
        return self.with_company(self.company_id)

    def _sheets(self):
        """[(model, sheet spec, [Column])] of this group: only columns this person may use."""
        self.ensure_one()
        group = GROUPS[self.group_key]
        installed = dict(self.env['res.lang'].get_installed())
        result = []
        for model in group['sheets']:
            Model = self.env[model]
            if not Model.has_access('read'):
                raise AccessError(self.env._('Your role cannot read %s.', Model._description))
            attributes = ['string', 'type', 'selection', 'relation', 'required']
            described = Model.with_context(lang='en_US').fields_get(attributes=attributes)
            described_ar = Model.with_context(lang='ar_001').fields_get(attributes=attributes) if 'ar_001' in installed else described
            spec = SHEETS[model]
            columns = [Column(name, described[name], described_ar.get(name), options)
                       for name, options in spec['columns'] if name in described and described[name]['type'] in TYPES]
            result.append((model, spec, columns))
        return result

    def _hidden_labels(self, model, spec, columns):
        """Headings of columns this person's role cannot use (field groups), to say they were ignored."""
        present = {column.name for column in columns}
        labels = set()
        for name, options in spec['columns']:
            if name not in present:
                field = self.env[model]._fields.get(name)
                labels.update(_plain(label) for label in (options.get('label') or (field.string if field else name,)))
        return labels

    # ------------------------------------------------------------------ template

    def action_download(self):
        return self._download_workbook()

    def _download_workbook(self, example=False):
        transfer = self._scoped()
        if not example and self.include_existing and not self.env.user.has_group('base.group_allow_export'):
            raise AccessError(self.env._('Your role cannot export existing records. Download a blank template instead.'))
        data, exported = transfer._workbook(example=example)
        title = self._title(GROUPS[self.group_key]['title'])
        attachment = self.env['ir.attachment'].create({
            'name': 'JAKH %s%s.xlsx' % (title, ' - ' + self.env._('filled example') if example else ''), 'raw': data, 'res_model': self._name, 'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})
        self.env['jakh.audit.event']._append(self.company_id, 'export.xlsx', self.env['ir.model']._get(GROUPS[self.group_key]['sheets'][0]), {
            'source': 'excel example' if example else 'excel template', 'group': self.group_key, 'records': exported})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}

    def _workbook(self, example=False):
        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {'in_memory': True, 'strings_to_formulas': False,
                                            'strings_to_urls': False, 'strings_to_numbers': False})
        rtl = self._arabic()
        bold = book.add_format({'bold': True, 'bg_color': '#E6F2EF', 'border': 1})
        id_head = book.add_format({'bold': True, 'bg_color': '#EDEFF0', 'border': 1})
        hint = book.add_format({'italic': True, 'font_color': '#52646A'})
        info = book.add_format({'text_wrap': True, 'valign': 'top'})
        day = book.add_format({'num_format': 'yyyy-mm-dd'})
        as_text = book.add_format({'num_format': '@'})   # codes such as 1-2 stay text, never dates
        instructions = book.add_worksheet(self.env._('Instructions'))
        if rtl:
            instructions.right_to_left()
        instructions.set_column(0, 0, 110, info)
        directions = self._instructions()
        if example:
            directions.insert(1, self.env._(
                'Fictional example. Replace the sample data and references before importing. '
                'Create any referenced project, tender, client, product or WBS first.'))
        for row, line in enumerate(directions):
            instructions.write_string(row, 0, line)
        lists = book.add_worksheet('Lists')
        lists.hide()
        list_column = 0
        sheets = self._sheets()
        records = self._export_records(sheets) if self.include_existing and not example else {}
        examples = EXAMPLES[self.group_key] if example else {}
        repeated = {}   # (linked model, column) -> link texts used by more than one exported header
        for model, spec, columns in sheets:
            sheet = book.add_worksheet(spec['title'][0][:31])
            if rtl:
                sheet.right_to_left()
            sheet.write_string(0, 0, ID_LABEL[0], id_head)
            sheet.write_string(1, 0, ID_LABEL[1], hint)
            sheet.set_column(0, 0, 11)
            for position, column in enumerate(columns, 1):
                sheet.write_string(0, position, column.label + (' *' if column.required else ''), bold)
                sheet.write_string(1, position, column.label_ar, hint)
                sheet.set_column(position, position, max(14, len(column.label) + 4),
                                 as_text if column.kind in ('char', 'text', 'many2one') else None)
                values = self._choices(column) if not example or column.kind != 'many2one' else None
                if values:
                    for row, value in enumerate(values, 1):
                        lists.write_string(row, list_column, value)
                    letter = xl_col_to_name(list_column)
                    sheet.data_validation(2, position, MAX_ROWS + 1, position, {
                        'validate': 'list', 'source': '=Lists!$%s$2:$%s$%d' % (letter, letter, len(values) + 1),
                        'error_type': 'warning'})
                    list_column += 1
            sheet.freeze_panes(2, 1)
            for row, values in enumerate(examples.get(model, ()), 2):
                for position, column in enumerate(columns, 1):
                    if column.name in values:
                        sheet.write(row, position, values[column.name])
            for row, record in enumerate(records.get(model, []), 2):
                sheet.write_number(row, 0, record.id)
                for position, column in enumerate(columns, 1):
                    value = self._cell(column, record, records, repeated)
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        sheet.write_number(row, position, value)
                    elif isinstance(value, date):
                        sheet.write_datetime(row, position, datetime.combine(value, datetime.min.time()), day)
                    elif value not in (None, ''):
                        sheet.write_string(row, position, str(value))
        book.close()
        return output.getvalue(), sum(len(rows) for rows in records.values())

    def _instructions(self):
        lines = [
            self.env._('JAKH ERP Excel workbook: %s', self._title(GROUPS[self.group_key]['title'])),
            self.env._('Row 1 holds the column names (* = required) and row 2 the Arabic names. Enter data from row 3.'),
            self.env._('JAKH ID: leave it blank for a new record. A row with an ID, or with the code of an existing record, updates that record instead of adding a duplicate.'),
            self.env._('Only drafts change. A row that would change a submitted, approved or active record is refused; change those on their screen.'),
            self.env._('Links: type the code or the name exactly as in JAKH ERP; the drop-down lists show the choices. #123 means the record with JAKH ID 123.'),
            self.env._('Upload the workbook, press Preview, check the result, tick "I reviewed the preview" and press Import. Nothing changes before Import, and Import keeps nothing unless every row is valid.'),
            self.env._('You import with your own rights. Columns your role cannot see are not in this workbook. Formulas are refused: paste values only.'),
            self.env._('Blank optional cells leave existing values unchanged. To clear a value, use its business screen. No is an explicit Boolean value.'),
        ]
        if GROUPS[self.group_key].get('note') == 'boq_intake':
            lines.append(self.env._('BOQ lines of a tender study: open the study and use Import BOQ (the reviewed BOQ intake).'))
        return lines

    def _choices(self, column):
        """Values for the drop-down list of a column, or None."""
        if column.kind == 'selection':
            return [label for _value, label in (column.selection_ar if self._arabic() else column.selection)]
        if column.kind == 'boolean':
            return [self.env._('Yes'), self.env._('No')]
        if column.kind == 'many2one' and not column.within:
            Comodel = self.env[column.relation]
            if not Comodel.has_access('read'):
                return None
            domain = self._company_domain(Comodel)
            if Comodel.search_count(domain, limit=MAX_LIST + 1) > MAX_LIST:
                return None
            values = [self._link_text(column, record) for record in Comodel.search(domain, order='id')]
            return sorted({value for value in values if value})
        return None

    def _company_domain(self, Model):
        if Model._name == 'res.users':
            return [('company_ids', 'in', self.company_id.id)]
        field = Model._fields.get('company_id')
        if field and field.store:
            return [('company_id', 'in', [False, self.company_id.id])]
        project = Model._fields.get('project_id')
        if Model._name.startswith('jakh.') and project and project.required and project.comodel_name == 'project.project':
            return [('project_id.company_id', '=', self.company_id.id)]   # a record that belongs to a project
        return []

    def _export_records(self, sheets):
        """{model: records} for the workbook: the selected or visible headers, then their lines."""
        result = {}
        heads = None
        for model, spec, _columns in sheets:
            Model = self.env[model]
            if spec.get('parent'):
                if heads is None:
                    continue
                result[model] = Model.search([(spec['parent'], 'in', heads.ids)], limit=MAX_ROWS, order='id')
                continue
            if self.record_ids and model == GROUPS[self.group_key]['sheets'][0]:
                records = Model.search([('id', 'in', self.record_ids)] + self._company_domain(Model), order='id')
            else:
                records = Model.search(self._company_domain(Model), limit=MAX_ROWS, order='id')
            result[model] = records
            heads = records if heads is None else heads
        return result

    def _link_text(self, column, record):
        for name in column.match:
            if name in record._fields:
                try:
                    value = record[name]
                except AccessError:
                    continue
                if value:
                    return _text(value)
        return record.display_name

    def _cell(self, column, record, records, repeated):
        value = record[column.name]
        if column.kind == 'many2one':
            if not value:
                return ''
            # A study can be visible while its CRM opportunity is restricted.
            # Blank optional links retain their value on reimport.
            if value._name == 'crm.lead' and not value.has_access('read'):
                return ''
            text = self._link_text(column, value)
            # A header named like another exported header is written as #ID, so its lines find it.
            if value._name in records:
                if (value._name, column.name) not in repeated:
                    counts = Counter(self._link_text(column, row) for row in records[value._name])
                    repeated[value._name, column.name] = {name for name, count in counts.items() if count > 1}
                if text in repeated[value._name, column.name]:
                    return '#%d' % value.id
            return text
        if column.kind == 'selection':
            labels = dict(column.selection_ar if self._arabic() else column.selection)
            return labels.get(value, value or '')
        if column.kind == 'boolean':
            return self.env._('Yes') if value else self.env._('No')
        if column.kind == 'date':
            return value or ''
        if column.kind in ('integer', 'float', 'monetary'):
            return value or 0
        return value or ''

    # ------------------------------------------------------------------ preview and import

    def action_preview(self):
        transfer = self._scoped()
        summary, errors, notes = transfer._run(commit=False)
        self.write({'state': 'previewed', 'reviewed': False, 'can_import': not errors and any(summary.values()),
                    'result': self._report(summary, errors, notes)})
        return self._reopen()

    def action_import(self):
        transfer = self._scoped()
        if self.state != 'previewed' or not self.reviewed or not self.can_import:
            raise UserError(self.env._('Preview the workbook, fix every row it reports and confirm that you reviewed the result first.'))
        summary, errors, notes = transfer._run(commit=True)
        self.write({'state': 'done', 'can_import': False, 'result': self._report(summary, errors, notes)})
        self.env['jakh.audit.event']._append(self.company_id, 'import.xlsx', self.env['ir.model']._get(GROUPS[self.group_key]['sheets'][0]), {
            'group': self.group_key, 'file': (self.filename or '')[:200],
            'sheets': {SHEETS[model]['title'][0]: counts for model, counts in summary.items()}})
        self.env['jakh.data.import.job']._record_engine_result(self, summary, self.result, 'Excel')
        return self._reopen()

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'new', 'name': self.env._('Excel')}

    def _run(self, commit):
        sheets = self._sheets()
        rows, notes = self._parse(sheets)
        summary, errors, issues = {}, [], []
        savepoint = self.env.cr.savepoint(flush=True)
        try:
            for model, spec, columns in sheets:
                if not rows.get(model):
                    continue
                counts = {'created': 0, 'updated': 0, 'unchanged': 0}
                for number, values in rows[model]:
                    try:
                        with self.env.cr.savepoint():
                            outcome = self._apply(model, spec, columns, values)
                            self.env.flush_all()
                    except RowError as error:
                        errors.append(self._row_error(spec, number, str(error)))
                        issues.append({'sheet': self._title(spec['title']), 'row': number,
                                       'field': getattr(error, 'column', ''), 'message': str(error)})
                        continue
                    except (AccessError, UserError, ValidationError) as error:
                        errors.append(self._row_error(spec, number, error.args[0] if error.args else str(error)))
                        issues.append({'sheet': self._title(spec['title']), 'row': number, 'field': '', 'message': str(error)})
                        continue
                    except IntegrityError:
                        self.env.invalidate_all()
                        errors.append(self._row_error(spec, number, self.env._('This row conflicts with an existing record (a duplicate code?).')))
                        issues.append({'sheet': self._title(spec['title']), 'row': number, 'field': '',
                                       'message': self.env._('This row conflicts with an existing record (a duplicate code?).')})
                        continue
                    counts[outcome] += 1
                summary[model] = counts
            if commit and errors:
                raise UserError(self.env._('Nothing was imported. Fix these rows and preview again:\n%s', '\n'.join(errors[:50])))
        finally:
            if commit and not errors:
                savepoint.close(rollback=False)
            else:
                savepoint.close(rollback=True)   # a preview never keeps anything
                self.env.invalidate_all()
        self.write({'issues': issues})
        return summary, errors, notes

    def _row_error(self, spec, number, message):
        return self.env._('%(sheet)s row %(row)s: %(error)s', sheet=self._title(spec['title']), row=number, error=message)

    def _report(self, summary, errors, notes):
        lines = [self.env._('%(sheet)s: %(created)s new, %(updated)s updated, %(unchanged)s unchanged',
                            sheet=self._title(SHEETS[model]['title']), **counts) for model, counts in summary.items()]
        if not summary:
            lines.append(self.env._('The workbook has no rows to import.'))
        lines += notes
        if errors:
            lines += ['', self.env._('Rows that need attention: %s. Nothing will be imported until they are fixed.', len(errors))] + errors[:200]
        else:
            lines += ['', self.env._('No errors.')]
        return '\n'.join(lines)

    # ------------------------------------------------------------------ reading the workbook

    def _parse(self, sheets):
        """({model: [(row number, {column: value})]}, notes) from the upload; formulas are refused."""
        if not self.upload:
            raise UserError(self.env._('Upload the filled workbook first.'))
        data = self.upload.content
        if len(data) > MAX_UPLOAD or not (self.filename or '').lower().endswith('.xlsx'):
            raise UserError(self.env._('Use the XLSX workbook, no larger than 20 MiB.'))
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if len(archive.infolist()) > 5000 or sum(entry.file_size for entry in archive.infolist()) > 150 * 1024 * 1024:
                    raise UserError(self.env._('The expanded workbook is too large.'))
            book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        except (zipfile.BadZipFile, KeyError, ValueError, OSError) as error:
            raise UserError(self.env._('The file is not a readable XLSX workbook.')) from error
        rows, notes = {}, []
        titles = {}
        for model, spec, columns in sheets:
            for title in spec['title']:
                titles[title.strip().lower()[:31]] = (model, spec, columns)
        try:
            for worksheet in book.worksheets:
                match = titles.get(worksheet.title.strip().lower())
                if not match:
                    if worksheet.title not in ('Lists', 'Instructions', self.env._('Instructions')) and any(
                            any(cell.value is not None for cell in row) for row in worksheet.iter_rows(min_row=3)):
                        raise UserError(self.env._('Sheet %s does not belong to this dataset. Use a separate import job for that module.', worksheet.title))
                    continue
                model, spec, columns = match
                labels = {_plain(ID_LABEL[0]): 'id', _plain(ID_LABEL[1]): 'id', 'id': 'id'}
                for column in columns:
                    for label in (column.label, column.label_ar, column.name):
                        labels[_plain(label)] = column.name
                hidden = self._hidden_labels(model, spec, columns)
                iterator = worksheet.iter_rows()
                positions = {}
                for index, cell in enumerate(next(iterator, ())):
                    label = _plain(cell.value)
                    if label in labels:
                        positions[labels[label]] = index
                    elif label in hidden:
                        notes.append(self.env._('%(sheet)s: the column %(column)s was ignored; your role cannot change it.',
                                                sheet=worksheet.title, column=_text(cell.value)))
                missing = [column.label for column in columns if column.required and column.name not in positions]
                if missing:
                    raise UserError(self.env._('Sheet %(sheet)s is missing the columns: %(columns)s', sheet=worksheet.title, columns=', '.join(missing)))
                found = []
                for number, cells in enumerate(iterator, 2):
                    values = {name: cells[index].value if index < len(cells) else None for name, index in positions.items()}
                    texts = [_plain(value) for value in values.values() if _text(value)]
                    if not texts or all(text in labels for text in texts):
                        continue   # an empty row, or the Arabic heading row
                    if any(cells[index].data_type == 'f' for index in positions.values() if index < len(cells)):
                        raise UserError(self.env._('Sheet %(sheet)s row %(row)s contains a formula. Paste values only.', sheet=worksheet.title, row=number))
                    found.append((number, values))
                    if len(found) > MAX_ROWS:
                        raise UserError(self.env._('Sheet %s has more than 10,000 rows.', worksheet.title))
                rows[model] = found
        finally:
            book.close()
        return rows, notes

    # ------------------------------------------------------------------ one row

    def _apply(self, model, spec, columns, values):
        Model = self.env[model]
        record = Model.browse()
        if _text(values.get('id')):
            record = self._by_id(Model, values['id'])
        resolved, vals = {}, {}
        for column in columns:
            if column.name not in values:
                continue
            try:
                value = self._convert(column, values[column.name], resolved, record)
            except RowError as error:
                error.column = column.label
                raise
            resolved[column.name] = value
            if not column.info:
                vals[column.name] = value
        if not record:
            record = self._by_key(Model, spec, columns, resolved)
        if record:
            changed = {}
            for column in columns:
                if column.name not in vals:
                    continue
                value = vals[column.name]
                if self._empty(value) and column.required:
                    if column.name in Model.default_get([column.name]):
                        continue  # an omitted defaulted field does not erase an existing value
                    raise RowError(self.env._('%s is required.', column.label), column=column.label)
                if self._empty(value):
                    continue  # blank optional cells retain existing values, including Active
                if not self._same(column, record[column.name], value):
                    changed[column.name] = value.id if column.kind == 'many2one' else (False if value is None else value)
            if not changed:
                return 'unchanged'
            if spec.get('editable') and not record.filtered_domain(spec['editable']):
                raise RowError(self.env._('This record is no longer a draft; change it on its screen.'))
            record.write(changed)
            return 'updated'
        create = {name: (value.id if isinstance(value, models.BaseModel) else value)
                  for name, value in vals.items() if not self._empty(value)}
        field = Model._fields.get('company_id')
        if field and field.store and not field.related and 'company_id' not in create:
            create['company_id'] = self.company_id.id
        Model.create(create)
        return 'created'

    def _by_id(self, Model, value):
        text = _text(value)
        if not text.isdigit():
            raise RowError(self.env._('JAKH ID must be a number; leave it blank for a new record.'), column='JAKH ID')
        record = Model.with_context(active_test=False).search([('id', '=', int(text))] + self._company_domain(Model), limit=1)
        if not record:
            raise RowError(self.env._('No record with JAKH ID %s in this company.', text))
        return record

    def _by_key(self, Model, spec, columns, resolved):
        keys = [column for column in columns if column.key]
        if not keys or any(self._empty(resolved.get(column.name)) for column in keys):
            return Model.browse()
        domain = list(self._company_domain(Model))
        for column in keys:
            value = resolved[column.name]
            domain.append((column.name, '=', value.id if column.kind == 'many2one' else value))
        found = Model.with_context(active_test=False).search(domain, limit=2)
        if len(found) > 1:
            raise RowError(self.env._('More than one record has this code; use its JAKH ID.'))
        if not found and any(column.info for column in keys):
            raise RowError(self.env._('No record with this reference; leave the reference blank for a new record.'))
        return found

    @staticmethod
    def _empty(value):
        """An empty cell: None, or an empty link. False is a real value (No)."""
        return value is None or (isinstance(value, models.BaseModel) and not value)

    def _same(self, column, current, value):
        if column.kind == 'many2one':
            return current.id == (value.id if value else False)
        if column.kind in ('float', 'monetary'):
            return float_compare(current or 0.0, value or 0.0, precision_digits=6) == 0
        if column.kind == 'integer':
            return (current or 0) == (value or 0)
        if column.kind == 'boolean':
            return bool(current) == bool(value)
        return (current or False) == (value or False)

    def _convert(self, column, raw, resolved, record):
        text = _text(raw)
        if column.kind == 'many2one':
            return self._lookup(column, text, resolved, record) if text else self.env[column.relation]
        if not text:
            return None
        if column.kind in ('char', 'text'):
            return text
        if column.kind in ('integer', 'float', 'monetary'):
            if isinstance(raw, bool):
                raise RowError(self.env._('%s must be a number.', column.label))
            try:
                number = float(raw) if isinstance(raw, (int, float)) else float(text.replace(',', ''))
            except ValueError:
                raise RowError(self.env._('%s must be a number.', column.label)) from None
            if not math.isfinite(number):
                raise RowError(self.env._('%s must be a finite number.', column.label))
            if column.kind == 'integer':
                if not number.is_integer():
                    raise RowError(self.env._('%s must be a whole number.', column.label))
                return int(number)
            return number
        if column.kind == 'boolean':
            if isinstance(raw, bool):
                return raw
            lowered = text.lower()
            if lowered in YES or lowered == self.env._('Yes').lower():
                return True
            if lowered in NO or lowered == self.env._('No').lower():
                return False
            raise RowError(self.env._('%s must be Yes or No.', column.label))
        if column.kind == 'date':
            if isinstance(raw, datetime):
                return raw.date()
            if isinstance(raw, date):
                return raw
            try:
                return fields.Date.to_date(text)
            except ValueError:
                raise RowError(self.env._('%s must be a date (YYYY-MM-DD).', column.label)) from None
        if column.kind == 'selection':
            lowered = text.lower()
            for options in (column.selection, column.selection_ar):
                for value, label in options:
                    if lowered in (str(value).lower(), str(label).lower()):
                        return value
            raise RowError(self.env._('%(column)s: “%(value)s” is not one of the choices.', column=column.label, value=text))
        raise RowError(self.env._('%s cannot be imported.', column.label))

    def _lookup(self, column, text, resolved, record):
        Comodel = self.env[column.relation]
        domain = list(self._company_domain(Comodel))
        if column.within:
            target, path = column.within
            first, *rest = path.split('.')
            base = resolved.get(first)
            if base is None and record:
                base = record[first]
            for name in rest:
                base = base[name] if base else base
            if not base:
                raise RowError(self.env._('%s needs its parent first (the column it belongs to is empty).', column.label))
            domain.append((target, '=', base.id))
        identifier = RECORD_ID.fullmatch(text)
        if identifier:
            found = Comodel.search(domain + [('id', '=', int(identifier.group(1)))], limit=1)
            if found:
                return found
            raise RowError(self.env._('%(column)s: no record with JAKH ID %(value)s.', column=column.label, value=identifier.group(1)))
        for name in column.match:
            if name not in Comodel._fields:
                continue
            for lang in dict.fromkeys((self.env.lang or 'en_US', 'en_US')):
                found = Comodel.with_context(lang=lang).search(domain + [(name, '=ilike', escape_like_value(text))], limit=2)
                if len(found) > 1:
                    raise RowError(self.env._('%(column)s: more than one record matches “%(value)s”; use its code or #JAKH ID.',
                                              column=column.label, value=text))
                if found:
                    return found
        raise RowError(self.env._('%(column)s: “%(value)s” was not found.', column=column.label, value=text))
