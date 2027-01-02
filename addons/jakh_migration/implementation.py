"""Implementation workbook: export one Excel template, fill it, import it.

The workbook holds what an implementation sets up: users and designations,
partners, cost codes, products, projects, WBS and budgets, contract BOQ lines,
employees, equipment and opening stock. The preview runs the import itself
inside a savepoint that is always rolled back, so it shows exactly what the
import would do. The import then runs in one transaction through the normal
ORM and the existing actions with the importing director's own rights; no
write guard is bypassed. Re-importing updates records by their code instead
of duplicating them. Opening receivables, payables and ledger balances are
not imported; opening stock arrives as counted quantities that stores apply.
"""
from datetime import date, datetime
import io
import math
import zipfile

from openpyxl import load_workbook
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name

from odoo import _, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

MAX_UPLOAD = 20 * 1024 * 1024
MAX_ROWS = 10000
YES = ('yes', 'y', 'true', '1', 'نعم')

# (sheet key, English title, Arabic title, columns, model that must be installed)
# columns: (key, English header, Arabic header, required)
SHEETS = [
    ('users', 'Users', 'المستخدمون', [
        ('name', 'Name', 'الاسم', True), ('login', 'Login (email)', 'اسم الدخول (البريد)', True),
        ('designation', 'Designation code', 'رمز المسمى الوظيفي', True), ('lang', 'Language', 'اللغة', False),
        ('scope', 'Project scope', 'نطاق المشاريع', False), ('projects', 'Projects (separated by ;)', 'المشاريع (مفصولة بـ ;)', False),
    ], 'res.users'),
    ('partners', 'Partners', 'الشركاء', [
        ('code', 'Code', 'الرمز', True), ('name', 'Name', 'الاسم', True), ('kind', 'Type', 'النوع', True),
        ('email', 'Email', 'البريد', False), ('phone', 'Phone', 'الهاتف', False), ('vat', 'Tax ID (TRN)', 'الرقم الضريبي', False),
        ('city', 'City', 'المدينة', False),
    ], 'res.partner'),
    ('cost_codes', 'Cost codes', 'رموز التكلفة', [
        ('code', 'Code', 'الرمز', True), ('name', 'Name', 'الاسم', True), ('kind', 'Type', 'النوع', False),
    ], 'jakh.cost.code'),
    ('products', 'Products', 'المنتجات', [
        ('code', 'Code', 'الرمز', True), ('name', 'Name', 'الاسم', True), ('kind', 'Type', 'النوع', True),
        ('unit', 'Unit', 'الوحدة', True), ('cost', 'Cost', 'التكلفة', False),
    ], 'product.product'),
    ('projects', 'Projects', 'المشاريع', [
        ('name', 'Name', 'الاسم', True), ('client', 'Client code', 'رمز العميل', False),
        ('manager', 'Manager login', 'دخول مدير المشروع', False), ('start', 'Start date', 'تاريخ البدء', False),
        ('end', 'End date', 'تاريخ الانتهاء', False),
    ], 'project.project'),
    ('wbs', 'WBS & budgets', 'هيكل تجزئة العمل والميزانيات', [
        ('project', 'Project', 'المشروع', True), ('code', 'Code', 'الرمز', True), ('name', 'Name', 'الاسم', True),
        ('parent', 'Parent code', 'رمز الأب', False), ('cost_code', 'Cost code', 'رمز التكلفة', False),
        ('budget', 'Budget', 'الميزانية', False), ('release', 'Release (yes/no)', 'اعتماد (نعم/لا)', False),
    ], 'jakh.wbs'),
    ('contract_boq', 'Contract BOQ', 'جدول كميات العقد', [
        ('project', 'Project', 'المشروع', True), ('code', 'BOQ code', 'رمز البند', True),
        ('name', 'Description', 'الوصف', True), ('wbs', 'WBS code', 'رمز هيكل تجزئة العمل', True),
        ('unit', 'Unit', 'الوحدة', True), ('quantity', 'Quantity', 'الكمية', True), ('rate', 'Rate', 'سعر الوحدة', False),
    ], 'jakh.project.contract'),
    ('employees', 'Employees', 'الموظفون', [
        ('name', 'Name', 'الاسم', True), ('job', 'Job title', 'المسمى الوظيفي', False),
        ('department', 'Department', 'القسم', False), ('email', 'Work email', 'بريد العمل', False),
        ('login', 'User login', 'دخول المستخدم', False), ('start', 'Start date', 'تاريخ التعيين', False),
    ], 'hr.employee'),
    ('equipment', 'Equipment', 'المعدات', [
        ('name', 'Name', 'الاسم', True), ('category', 'Category', 'الفئة', False),
        ('serial', 'Serial number', 'الرقم التسلسلي', False), ('cost', 'Cost', 'التكلفة', False),
    ], 'maintenance.equipment'),
    ('opening_stock', 'Opening stock', 'المخزون الافتتاحي', [
        ('product', 'Product code', 'رمز المنتج', True), ('quantity', 'Quantity', 'الكمية', True),
    ], 'stock.quant'),
]
CHOICES = {
    ('partners', 'kind'): ('client', 'supplier', 'subcontractor'),
    ('cost_codes', 'kind'): ('material', 'labour', 'equipment', 'subcontract', 'preliminaries', 'other'),
    ('products', 'kind'): ('material', 'service'),
    ('users', 'lang'): ('en_US', 'ar_001'),
    ('users', 'scope'): ('company', 'assigned'),
    ('wbs', 'release'): ('yes', 'no'),
}


# Fictional inputs for the initial setup example. The workbook shows user and
# stock columns, but leaves these rows empty so they need an explicit choice.
SETUP_EXAMPLES = {
    'partners': {'code': 'EXAMPLE-CLIENT', 'name': 'Example Crescent Properties', 'kind': 'client'},
    'cost_codes': {'code': 'EXAMPLE-MAT', 'name': 'Façade materials', 'kind': 'material'},
    'products': {'code': 'EXAMPLE-BRACKET', 'name': 'Galvanized support bracket',
                 'kind': 'material', 'unit': 'Units', 'cost': 35},
    'projects': {'name': 'EXAMPLE Crescent Tower', 'client': 'EXAMPLE-CLIENT'},
    'wbs': {'project': 'EXAMPLE Crescent Tower', 'code': 'EXAMPLE-FACADE',
            'name': 'Façade bracket installation', 'cost_code': 'EXAMPLE-MAT', 'budget': 840, 'release': 'no'},
    'contract_boq': {'project': 'EXAMPLE Crescent Tower', 'code': 'EXAMPLE-FAC-010',
                     'name': 'Supply and install support brackets', 'wbs': 'EXAMPLE-FACADE',
                     'unit': 'Units', 'quantity': 24, 'rate': 52},
    'employees': {'name': 'Example Site Engineer', 'job': 'Site Engineer',
                  'email': 'site.engineer@example.invalid'},
    'equipment': {'name': 'Example Scissor Lift', 'serial': 'EXAMPLE-LIFT-01'},
}


SEPARATE_SETUP_EXAMPLES = {
    'users': {'name': 'Example Site Engineer', 'login': 'site.engineer@example.invalid',
              'designation': 'site_engineer', 'lang': 'en_US', 'scope': 'assigned',
              'projects': 'EXAMPLE Crescent Tower'},
    'opening_stock': {'product': 'EXAMPLE-BRACKET', 'quantity': 24},
}


class RowError(Exception):
    """One row could not be applied; the message is shown with its sheet and row."""


def _text(value):
    if value is None:
        return ''
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _number(value, label):
    if value in (None, ''):
        return None
    try:
        result = float(value)
        if not math.isfinite(result):
            raise ValueError()
        return result
    except (TypeError, ValueError):
        raise RowError(_('%s must be a number.', label)) from None


def _date(value, label):
    if value in (None, ''):
        return False
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return fields.Date.to_date(_text(value))
    except ValueError:
        raise RowError(_('%s must be a date (YYYY-MM-DD).', label)) from None


class ImplementationImport(models.Model):
    _name = 'jakh.implementation.import'
    _description = 'Implementation workbook'
    _order = 'id desc'

    name = fields.Char(default=lambda self: _('Implementation workbook'), required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    include_existing = fields.Boolean(string='Include existing records',
                                      help='Fill the template with the records that already exist, to update them.')
    upload = fields.Binary(string='Filled workbook', attachment=True)
    filename = fields.Char()
    state = fields.Selection([('draft', 'Draft'), ('previewed', 'Previewed'), ('done', 'Imported')], default='draft',
                             required=True, readonly=True, string='Status')
    reviewed = fields.Boolean(string='I reviewed the preview')
    result = fields.Text(readonly=True)
    issues = fields.Json(readonly=True)

    # ------------------------------------------------------------------ access

    def _require_director(self):
        if not self.env.user.has_group('jakh_core.group_manager') or self.company_id not in self.env.companies:
            raise AccessError(_('A construction director imports implementation data into an allowed company.'))

    def _sheets(self):
        """The datasets this database supports (HR, maintenance and stock sheets need their apps)."""
        chosen = self.env.context.get('jakh_setup_sheet', 'all')
        return [sheet for sheet in SHEETS if sheet[4] in self.env and (chosen == 'all' or chosen == sheet[0])]

    # ------------------------------------------------------------------ template

    def action_download_template(self):
        return self._download_workbook()

    def _download_workbook(self, example=False):
        self.ensure_one()
        self._require_director()
        if not example and self.include_existing and not self.env.user.has_group('base.group_allow_export'):
            raise AccessError(_('Your role cannot export existing records. Download a blank template instead.'))
        data = self._template_bytes(example=example)
        attachment = self.env['ir.attachment'].create({
            'name': ('JAKH implementation workbook - %s.xlsx' % _('filled example') if example
                     else 'JAKH implementation workbook.xlsx'), 'raw': data, 'res_model': self._name, 'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})
        self.env['jakh.audit.event']._append(self.company_id, 'export.xlsx', self, {
            'source': 'implementation example' if example else 'implementation workbook',
            'existing_records': self.include_existing and not example})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}

    def _template_bytes(self, example=False):
        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False})
        rtl = (self.env.lang or '').startswith('ar')
        bold = book.add_format({'bold': True, 'bg_color': '#E6F2EF', 'border': 1})
        hint = book.add_format({'italic': True, 'font_color': '#52646A'})
        info = book.add_format({'text_wrap': True, 'valign': 'top'})
        instructions = book.add_worksheet('Instructions')
        if rtl:
            instructions.right_to_left()
        instructions.set_column(0, 0, 110, info)
        directions = self._instructions()
        if example:
            directions.insert(1, _(
                'Fictional example. Replace the sample values before importing. Match linked codes across sheets. '
                'In the complete workbook, users and opening stock start empty and require their own reviewed inputs.'))
        for row, line in enumerate(directions):
            instructions.write(row, 0, line)
        lists = book.add_worksheet('Lists')
        lists.hide()
        named = {} if example else self._list_values()
        for column, (key, values) in enumerate(sorted(named.items())):
            lists.write(0, column, key)
            for row, value in enumerate(values, 1):
                lists.write(row, column, value)
            named[key] = '=Lists!$%s$2:$%s$%d' % (xl_col_to_name(column), xl_col_to_name(column), max(len(values), 1) + 1)
        selected = self.env.context.get('jakh_setup_sheet', 'all')
        for key, title, title_ar, columns, _model in self._sheets():
            sheet = book.add_worksheet(title)
            if rtl:
                sheet.right_to_left()
            for position, (column, header, header_ar, required) in enumerate(columns):
                sheet.write(0, position, header + (' *' if required else ''), bold)
                sheet.write(1, position, header_ar, hint)
                sheet.set_column(position, position, max(14, len(header) + 4))
                source = list(CHOICES[(key, column)]) if (key, column) in CHOICES else named.get(column)
                if source:
                    sheet.data_validation(2, position, MAX_ROWS, position, {'validate': 'list', 'source': source})
            sheet.freeze_panes(2, 0)
            rows = ()
            if example:
                sample = SETUP_EXAMPLES.get(key) or (
                    SEPARATE_SETUP_EXAMPLES.get(key) if selected == key else None)
                rows = (sample,) if sample else ()
            elif self.include_existing:
                rows = self._existing_rows(key)
            for row, values in enumerate(rows, 2):
                for position, (column, *_rest) in enumerate(columns):
                    sheet.write(row, position, values.get(column, ''))
        book.close()
        return output.getvalue()

    def _instructions(self):
        return [
            _('JAKH implementation workbook'),
            _('Fill one sheet per dataset from row 3. Row 1 holds the column names (* = required); row 2 explains them in Arabic.'),
            _('Use the codes as keys: importing the same code again updates the record instead of creating a duplicate.'),
            _('Order of import: users, partners, cost codes, products, projects, WBS & budgets, contract BOQ, employees, equipment, opening stock.'),
            _('Partners: Type is client, supplier or subcontractor. Products: Type is material or service; Unit must be an existing unit.'),
            _('Cost codes: Type is material, labour, equipment, subcontract, preliminaries or other. Left empty, a new code becomes material.'),
            _('WBS & budgets: a released WBS keeps its budget; change it later with a budget revision. Release = yes releases a draft WBS.'),
            _('Contract BOQ: lines go to the project\'s draft contract (created for the project\'s client when missing).'),
            _('Opening stock: counted quantities for the main warehouse; stores review and apply them in Inventory.'),
            _('Rights: you import with your own rights. Users need an administrator, products the product manager role, employees and equipment their HR and maintenance roles.'),
            _('Not imported: opening receivables, payables and ledger balances, passwords and payroll.'),
            _('Upload the filled workbook, press Preview, check the result, tick "I reviewed the preview" and press Import.'),
        ]

    def _list_values(self):
        # Codes only, for the drop-down list; reading them grants nothing.
        presets = self.env['jakh.access.preset'].sudo().search([('available', '=', True)], order='code')
        units = self.env['uom.uom'].with_context(lang='en_US').search([], order='name')
        return {'designation': presets.mapped('code'), 'unit': units.mapped('name')[:500]}

    def _existing_rows(self, key):
        company = self.company_id
        if key == 'partners':
            return [{'code': p.ref, 'name': p.name, 'kind': 'supplier' if p.supplier_rank else 'client', 'email': p.email or '', 'phone': p.phone or '',
                     'vat': p.vat or '', 'city': p.city or ''}
                    for p in self.env['res.partner'].search([('ref', '!=', False), ('company_id', 'in', [False, company.id])], limit=MAX_ROWS)]
        if key == 'cost_codes':
            return [{'code': c.code, 'name': c.name, 'kind': c.resource_type} for c in self.env['jakh.cost.code'].search([('company_id', '=', company.id)])]
        if key == 'products':
            return [{'code': p.default_code, 'name': p.name, 'kind': 'service' if p.type == 'service' else 'material',
                     'unit': p.uom_id.with_context(lang='en_US').name, 'cost': p.standard_price}
                    for p in self.env['product.product'].search([('default_code', '!=', False), ('company_id', 'in', [False, company.id])], limit=MAX_ROWS)]
        if key == 'projects':
            return [{'name': p.name, 'client': p.partner_id.ref or '', 'manager': p.user_id.login or '',
                     'start': fields.Date.to_string(p.date_start) if p.date_start else '', 'end': fields.Date.to_string(p.date) if p.date else ''}
                    for p in self.env['project.project'].search([('company_id', '=', company.id)])]
        if key == 'wbs':
            return [{'project': w.project_id.name, 'code': w.code, 'name': w.name, 'parent': w.parent_id.code or '',
                     'cost_code': w.cost_code_id.code or '', 'budget': w.budget_amount, 'release': 'yes' if w.state == 'released' else 'no'}
                    for w in self.env['jakh.wbs'].search([('company_id', '=', company.id)], order='project_id, sequence, id')]
        return []

    # ------------------------------------------------------------------ preview and import

    def action_preview(self):
        self.ensure_one()
        self._require_director()
        summary, errors = self._run(commit=False)
        self.write({'state': 'previewed', 'reviewed': False, 'result': self._report(summary, errors)})
        return True

    def action_import(self):
        self.ensure_one()
        self._require_director()
        if self.state != 'previewed' or not self.reviewed:
            raise UserError(_('Preview the workbook and confirm that you reviewed the result first.'))
        summary, errors = self._run(commit=True)
        self.write({'state': 'done', 'result': self._report(summary, errors)})
        self.env['jakh.audit.event']._append(self.company_id, 'implementation.import', self,
                                             {'file': self.filename or '', 'summary': summary})
        self.env['jakh.data.import.job']._record_setup_result(self, summary, self.result)
        return True

    def _run(self, commit):
        rows = self._parse()
        summary, errors, issues = {}, [], []
        savepoint = self.env.cr.savepoint(flush=True)
        try:
            for key, title, _ar, _columns, _model in self._sheets():
                if not rows.get(key):
                    continue
                created = updated = 0
                handler = getattr(self, '_apply_' + key)
                for number, values in rows[key]:
                    try:
                        with self.env.cr.savepoint():
                            outcome = handler(values)
                    except RowError as exc:
                        errors.append(_('%(sheet)s row %(row)s: %(error)s', sheet=title, row=number, error=str(exc)))
                        issues.append({'sheet': title, 'row': number, 'field': '', 'message': str(exc)})
                        continue
                    except (AccessError, UserError, ValidationError) as exc:
                        errors.append(_('%(sheet)s row %(row)s: %(error)s', sheet=title, row=number, error=exc.args[0] if exc.args else str(exc)))
                        issues.append({'sheet': title, 'row': number, 'field': '', 'message': str(exc)})
                        continue
                    created += outcome == 'created'
                    updated += outcome == 'updated'
                summary[key] = {'created': created, 'updated': updated}
            if commit and errors:
                raise UserError(_('Nothing was imported. Fix these rows and preview again:\n%s', '\n'.join(errors[:50])))
        finally:
            if commit and not errors:
                savepoint.close(rollback=False)
            else:
                savepoint.close(rollback=True)  # the preview never keeps anything
                self.env.invalidate_all()
        self.issues = issues
        return summary, errors

    def _report(self, summary, errors):
        titles = {key: title for key, title, *_rest in SHEETS}
        lines = [_('%(sheet)s: %(created)s new, %(updated)s updated', sheet=titles[key], created=counts['created'], updated=counts['updated'])
                 for key, counts in summary.items()]
        if not summary:
            lines.append(_('The workbook has no rows to import.'))
        if errors:
            lines += ['', _('%s rows need attention:', len(errors))] + errors[:200]
        else:
            lines += ['', _('No errors.')]
        return '\n'.join(lines)

    def _parse(self):
        """{sheet key: [(row number, {column: value})]} from the uploaded workbook; formulas are refused."""
        if not self.upload:
            raise UserError(_('Upload the filled workbook first.'))
        data = self.upload.content
        if len(data) > MAX_UPLOAD or not (self.filename or '').lower().endswith('.xlsx'):
            raise UserError(_('Use the XLSX workbook, no larger than 20 MiB.'))
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if len(archive.infolist()) > 5000 or sum(entry.file_size for entry in archive.infolist()) > 150 * 1024 * 1024:
                    raise UserError(_('The expanded workbook is too large.'))
            book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        except (zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
            raise UserError(_('The file is not a readable XLSX workbook.')) from exc
        result = {}
        try:
            titles = {title.lower(): (key, columns) for key, title, _ar, columns, _model in self._sheets()}
            titles.update({ar: (key, columns) for key, _t, ar, columns, _model in self._sheets()})
            for sheet in book.worksheets:
                match = titles.get(sheet.title.strip().lower()) or titles.get(sheet.title.strip())
                if not match:
                    if sheet.title not in ('Lists', 'Instructions') and any(
                            any(cell.value is not None for cell in row) for row in sheet.iter_rows(min_row=3)):
                        raise UserError(_('Sheet %s is not included in the selected setup dataset.', sheet.title))
                    continue
                key, columns = match
                labels = {}
                for column, header, header_ar, _required in columns:
                    labels[header.lower()] = column
                    labels[header_ar] = labels[header_ar.replace('ميزاني', 'موازن')] = column  # the word until January 2027
                iterator = sheet.iter_rows()
                header_cells = next(iterator, ())
                positions = {}
                for index, cell in enumerate(header_cells):
                    label = _text(cell.value).rstrip('*').strip()
                    column = labels.get(label.lower()) or labels.get(label)
                    if column:
                        positions[column] = index
                missing = [header for column, header, _ar, required in columns if required and column not in positions]
                if missing:
                    raise UserError(_('Sheet %(sheet)s is missing the columns: %(columns)s', sheet=sheet.title, columns=', '.join(missing)))
                rows = []
                for number, cells in enumerate(iterator, 2):
                    values = {column: cells[index].value if index < len(cells) else None for column, index in positions.items()}
                    if not any(_text(value) for value in values.values()):
                        continue
                    if number == 2 and all(_text(values.get(column)).replace('موازن', 'ميزاني') in ('', header_ar) for column, _h, header_ar, _r in columns):
                        continue  # the Arabic label row
                    if any(cells[index].data_type == 'f' for index in positions.values() if index < len(cells)):
                        raise UserError(_('Sheet %(sheet)s row %(row)s contains a formula. Paste values only.', sheet=sheet.title, row=number))
                    rows.append((number, values))
                    if len(rows) > MAX_ROWS:
                        raise UserError(_('Sheet %s has more than 10,000 rows.', sheet.title))
                result[key] = rows
        finally:
            book.close()
        return result

    # ------------------------------------------------------------------ datasets

    def _apply_users(self, values):
        if not self.env.user.has_group('base.group_system'):
            raise RowError(_('Only an administrator imports users and designations.'))
        login = _text(values.get('login')).lower()
        preset = self.env['jakh.access.preset'].search([('code', '=', _text(values.get('designation'))), ('available', '=', True)], limit=1)
        if not preset:
            raise RowError(_('Unknown or unavailable designation code.'))
        scope = _text(values.get('scope')) or preset.scope_default or 'company'
        names = [name.strip() for name in _text(values.get('projects')).split(';') if name.strip()]
        projects = self.env['project.project'].search([('name', 'in', names), ('company_id', '=', self.company_id.id)])
        if len(projects) != len(set(names)):
            raise RowError(_('Every listed project must exist once in this company.'))
        user = self.env['res.users'].with_context(active_test=False).search([('login', '=', login)], limit=1)
        if user and user.jakh_access_preset_id == preset and set(user.jakh_allowed_project_ids.ids) == set(projects.ids):
            return 'unchanged'
        setup = self.env['jakh.access.setup'].create({
            'target_user_id': user.id, 'name': _text(values.get('name')), 'login': login, 'email': login if '@' in login else False,
            'designation': preset.name, 'lang': _text(values.get('lang')) or 'en_US', 'preset_id': preset.id,
            'company_id': self.company_id.id, 'company_ids': [Command.set(self.company_id.ids)], 'project_scope': scope,
            'project_ids': [Command.set(projects.ids)], 'reason': _('Implementation workbook import')})
        setup.action_preview()
        setup.action_apply()
        return 'updated' if user else 'created'

    def _apply_partners(self, values):
        code, kind = _text(values.get('code')), _text(values.get('kind')).lower()
        if kind not in CHOICES[('partners', 'kind')]:
            raise RowError(_('Type must be client, supplier or subcontractor.'))
        vals = {'name': _text(values.get('name')), 'ref': code, 'is_company': True,
                'email': _text(values.get('email')) or False, 'phone': _text(values.get('phone')) or False,
                'vat': _text(values.get('vat')) or False, 'city': _text(values.get('city')) or False}
        vals['customer_rank' if kind == 'client' else 'supplier_rank'] = 1
        partner = self.env['res.partner'].search([('ref', '=', code), ('company_id', 'in', [False, self.company_id.id])], limit=1)
        if partner:
            partner.write(vals)
            return 'updated'
        self.env['res.partner'].create(vals)
        return 'created'

    def _apply_cost_codes(self, values):
        code, kind = _text(values.get('code')), _text(values.get('kind')).lower()
        if kind and kind not in CHOICES[('cost_codes', 'kind')]:
            raise RowError(_('Type must be material, labour, equipment, subcontract, preliminaries or other.'))
        vals = {'name': _text(values.get('name'))}
        if kind:
            vals['resource_type'] = kind
        record = self.env['jakh.cost.code'].search([('code', '=', code), ('company_id', '=', self.company_id.id)], limit=1)
        if record:
            record.write(vals)  # an empty Type keeps the type the code has
            return 'updated'
        self.env['jakh.cost.code'].create({**vals, 'code': code, 'company_id': self.company_id.id})
        return 'created'

    def _unit(self, value):
        name = _text(value)
        units = self.env['uom.uom'].with_context(lang='en_US').search([('name', '=', name)], limit=2) or \
            self.env['uom.uom'].with_context(lang='ar_001').search([('name', '=', name)], limit=2)
        if len(units) != 1:
            raise RowError(_('Unit "%s" must match one existing unit.', name))
        return units

    def _apply_products(self, values):
        code, kind = _text(values.get('code')), _text(values.get('kind')).lower()
        if kind not in CHOICES[('products', 'kind')]:
            raise RowError(_('Type must be material or service.'))
        vals = {'name': _text(values.get('name')), 'default_code': code, 'uom_id': self._unit(values.get('unit')).id,
                'type': 'service' if kind == 'service' else 'consu'}
        if kind == 'material' and 'is_storable' in self.env['product.template']._fields:
            vals['is_storable'] = True
        cost = _number(values.get('cost'), _('Cost'))
        if cost is not None:
            vals['standard_price'] = cost
        product = self.env['product.product'].search([('default_code', '=', code), ('company_id', 'in', [False, self.company_id.id])], limit=1)
        if product:
            product.write({key: value for key, value in vals.items() if key != 'type'})
            return 'updated'
        self.env['product.product'].create(vals)
        return 'created'

    def _project(self, name):
        project = self.env['project.project'].search([('name', '=', _text(name)), ('company_id', '=', self.company_id.id)], limit=2)
        if len(project) != 1:
            raise RowError(_('Project "%s" must exist once in this company.', _text(name)))
        return project

    def _apply_projects(self, values):
        name = _text(values.get('name'))
        vals = {'name': name, 'company_id': self.company_id.id}
        if _text(values.get('client')):
            client = self.env['res.partner'].search([('ref', '=', _text(values.get('client')))], limit=1)
            if not client:
                raise RowError(_('Unknown client code.'))
            vals['partner_id'] = client.id
        if _text(values.get('manager')):
            manager = self.env['res.users'].search([('login', '=', _text(values.get('manager')).lower())], limit=1)
            if not manager:
                raise RowError(_('Unknown manager login.'))
            vals['user_id'] = manager.id
        start, end = _date(values.get('start'), _('Start date')), _date(values.get('end'), _('End date'))
        if start:
            vals['date_start'] = start
        if end:
            vals['date'] = end
        project = self.env['project.project'].search([('name', '=', name), ('company_id', '=', self.company_id.id)], limit=1)
        if project:
            project.write(vals)
            return 'updated'
        project = self.env['project.project'].create(dict(vals, privacy_visibility='employees'))
        project._jakh_prepare_cost_centre()
        return 'created'

    def _apply_wbs(self, values):
        project = self._project(values.get('project'))
        code = _text(values.get('code'))
        Wbs = self.env['jakh.wbs']
        vals = {'name': _text(values.get('name'))}
        if _text(values.get('parent')):
            parent = Wbs.search([('project_id', '=', project.id), ('code', '=', _text(values.get('parent')))], limit=1)
            if not parent:
                raise RowError(_('The parent code must be listed above this row in the same project.'))
            vals['parent_id'] = parent.id
        if _text(values.get('cost_code')):
            cost = self.env['jakh.cost.code'].search([('code', '=', _text(values.get('cost_code'))), ('company_id', '=', self.company_id.id)], limit=1)
            if not cost:
                raise RowError(_('Unknown cost code.'))
            vals['cost_code_id'] = cost.id
        budget = _number(values.get('budget'), _('Budget'))
        wbs = Wbs.search([('project_id', '=', project.id), ('code', '=', code)], limit=1)
        outcome = 'updated' if wbs else 'created'
        if wbs and wbs.state == 'released':
            if budget is not None and budget != wbs.budget_amount:
                raise RowError(_('This WBS is released; change its budget with a budget revision.'))
            wbs.write({'name': vals['name']})
        elif wbs:
            wbs.write(dict(vals, **({'budget_amount': budget} if budget is not None else {})))
        else:
            wbs = Wbs.create(dict(vals, code=code, project_id=project.id, budget_amount=budget or 0))
        if _text(values.get('release')).lower() in YES and wbs.state == 'draft':
            wbs.action_release()
        return outcome

    def _apply_contract_boq(self, values):
        project = self._project(values.get('project'))
        if not project.partner_id:
            raise RowError(_('Give the project a client first (Projects sheet).'))
        Contract = self.env['jakh.project.contract']
        contract = Contract.search([('project_id', '=', project.id), ('state', '=', 'draft')], limit=1)
        if not contract:
            if Contract.search_count([('project_id', '=', project.id)]):
                raise RowError(_('The project\'s contract is already active; change its BOQ with a BOQ revision.'))
            contract = Contract.create({'name': _('Main contract — %s', project.name), 'project_id': project.id,
                                        'partner_id': project.partner_id.id})
        wbs = self.env['jakh.wbs'].search([('project_id', '=', project.id), ('code', '=', _text(values.get('wbs')))], limit=1)
        if not wbs:
            raise RowError(_('Unknown WBS code for this project.'))
        quantity = _number(values.get('quantity'), _('Quantity'))
        rate = _number(values.get('rate'), _('Rate'))
        vals = {'name': _text(values.get('name')), 'wbs_id': wbs.id, 'uom_id': self._unit(values.get('unit')).id,
                'quantity': quantity or 0, 'unit_price': rate or 0}
        code = _text(values.get('code'))
        line = contract.line_ids.filtered(lambda row: row.code == code)[:1]
        if line:
            line.write(vals)
            return 'updated'
        contract.write({'line_ids': [Command.create(dict(vals, code=code))]})
        return 'created'

    def _apply_employees(self, values):
        name = _text(values.get('name'))
        vals = {'name': name, 'company_id': self.company_id.id, 'job_title': _text(values.get('job')) or False,
                'work_email': _text(values.get('email')) or False}
        if _text(values.get('department')):
            Department = self.env['hr.department']
            department = Department.search([('name', '=', _text(values.get('department'))), ('company_id', '=', self.company_id.id)], limit=1)
            vals['department_id'] = (department or Department.create({'name': _text(values.get('department')), 'company_id': self.company_id.id})).id
        if _text(values.get('login')):
            user = self.env['res.users'].search([('login', '=', _text(values.get('login')).lower())], limit=1)
            if not user:
                raise RowError(_('Unknown user login.'))
            vals['user_id'] = user.id
        start = _date(values.get('start'), _('Start date'))
        employee = self.env['hr.employee'].search([('name', '=', name), ('company_id', '=', self.company_id.id)], limit=1)
        if employee:
            employee.write(vals)
            return 'updated'
        if start and 'contract_date_start' in self.env['hr.employee']._fields:
            vals.update(date_version=start, contract_date_start=start)
        self.env['hr.employee'].create(vals)
        return 'created'

    def _apply_equipment(self, values):
        name = _text(values.get('name'))
        vals = {'name': name, 'serial_no': _text(values.get('serial')) or False, 'company_id': self.company_id.id}
        cost = _number(values.get('cost'), _('Cost'))
        if cost is not None:
            vals['cost'] = cost
        if _text(values.get('category')):
            Category = self.env['maintenance.equipment.category']
            category = Category.search([('name', '=', _text(values.get('category')))], limit=1)
            vals['category_id'] = (category or Category.create({'name': _text(values.get('category'))})).id
        equipment = self.env['maintenance.equipment'].search([('name', '=', name), ('company_id', '=', self.company_id.id)], limit=1)
        if equipment:
            equipment.write(vals)
            return 'updated'
        self.env['maintenance.equipment'].create(vals)
        return 'created'

    def _apply_opening_stock(self, values):
        product = self.env['product.product'].search([('default_code', '=', _text(values.get('product')))], limit=1)
        if not product or not product.is_storable:
            raise RowError(_('The product must exist and be a stocked material.'))
        quantity = _number(values.get('quantity'), _('Quantity'))
        if quantity is None or quantity < 0:
            raise RowError(_('Quantity must be zero or more.'))
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company_id.id)], limit=1)
        if not warehouse:
            raise RowError(_('The company has no warehouse.'))
        Quant = self.env['stock.quant'].with_context(inventory_mode=True)
        quant = Quant.search([('product_id', '=', product.id), ('location_id', '=', warehouse.lot_stock_id.id)], limit=1)
        # A counted quantity only: stores review and apply it in Inventory.
        if quant:
            quant.write({'inventory_quantity': quantity})
            return 'updated'
        Quant.create({'product_id': product.id, 'location_id': warehouse.lot_stock_id.id, 'inventory_quantity': quantity})
        return 'created'
