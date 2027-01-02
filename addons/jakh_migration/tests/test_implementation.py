"""Implementation workbook: template, preview that changes nothing, import, re-import; synthetic DB only."""
import base64
import io

from openpyxl import Workbook, load_workbook

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..implementation import SHEETS


@tagged('post_install', '-at_install', 'jakh')
class TestImplementationWorkbook(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.director = new_test_user(cls.env, login='impl.director', groups='jakh_core.group_manager,product.group_product_manager', context=context)
        cls.engineer = new_test_user(cls.env, login='impl.engineer', groups='jakh_core.group_technical', context=context)
        cls.unit = cls.env.ref('uom.product_uom_unit').with_context(lang='en_US').name

    def workbook(self, data, formula=False):
        """An XLSX with the template's sheet titles and headers, filled with `data` {sheet key: [row dict]}."""
        book = Workbook()
        book.remove(book.active)
        for key, title, _ar, columns, _model in SHEETS:
            if key not in data:
                continue
            sheet = book.create_sheet(title)
            sheet.append([header + (' *' if required else '') for _c, header, _a, required in columns])
            sheet.append([header_ar for _c, _h, header_ar, _r in columns])
            for row in data[key]:
                sheet.append([row.get(column, '') for column, *_rest in columns])
            if formula:
                sheet['A3'] = '=1+1'
        output = io.BytesIO()
        book.save(output)
        return base64.b64encode(output.getvalue()).decode()

    def data(self, budget=900):
        return {
            'partners': [{'code': 'IMP-CL1', 'name': 'Synthetic implementation client', 'kind': 'client'},
                         {'code': 'IMP-SUP1', 'name': 'Synthetic implementation supplier', 'kind': 'supplier'}],
            'cost_codes': [{'code': 'IMP-CIV', 'name': 'Civil works'}, {'code': 'IMP-LAB', 'name': 'Masons', 'kind': 'labour'}],
            'products': [{'code': 'IMP-CEM', 'name': 'Synthetic cement', 'kind': 'material', 'unit': self.unit, 'cost': 12}],
            'projects': [{'name': 'Synthetic implementation project', 'client': 'IMP-CL1', 'manager': 'impl.director',
                          'start': '2026-01-05'}],
            'wbs': [{'project': 'Synthetic implementation project', 'code': 'IMP-1', 'name': 'Substructure',
                     'cost_code': 'IMP-CIV', 'budget': budget, 'release': 'yes'}],
            'contract_boq': [{'project': 'Synthetic implementation project', 'code': '1.1', 'name': 'Excavation',
                              'wbs': 'IMP-1', 'unit': self.unit, 'quantity': 10, 'rate': 80}],
            'opening_stock': [{'product': 'IMP-CEM', 'quantity': 40}],
        }

    def importer(self, upload, user=None):
        return self.env['jakh.implementation.import'].with_user(user or self.director).create(
            {'upload': upload, 'filename': 'implementation.xlsx'})

    def test_template_preview_import_and_reimport(self):
        record = self.importer(False)
        action = record.action_download_template()
        attachment = self.env['ir.attachment'].browse(int(action['url'].split('/')[3].split('?')[0]))
        book = load_workbook(io.BytesIO(attachment.raw))
        self.assertIn('Instructions', book.sheetnames)
        self.assertIn('WBS & budgets', book.sheetnames)
        self.assertEqual(book['Partners']['A1'].value, 'Code *')

        record = self.importer(self.workbook(self.data()))
        record.action_preview()
        self.assertIn(('لا توجد أخطاء' if self.env.lang == 'ar_001' else 'No errors'), record.result)
        self.assertFalse(self.env['res.partner'].search([('ref', '=', 'IMP-CL1')]), 'the preview changes nothing')
        with self.assertRaises(UserError):
            record.action_import()  # not reviewed yet
        record.reviewed = True
        record.action_import()
        project = self.env['project.project'].search([('name', '=', 'Synthetic implementation project')])
        self.assertEqual((project.partner_id.ref, project.user_id, project.date_start.isoformat()),
                         ('IMP-CL1', self.director, '2026-01-05'))
        wbs = self.env['jakh.wbs'].search([('project_id', '=', project.id), ('code', '=', 'IMP-1')])
        self.assertEqual((wbs.state, wbs.budget_amount, wbs.cost_code_id.code), ('released', 900, 'IMP-CIV'))
        codes = self.env['jakh.cost.code'].search([('code', 'in', ['IMP-CIV', 'IMP-LAB'])], order='code')
        self.assertEqual(codes.mapped('resource_type'), ['material', 'labour'], 'each code has its own type; material when left empty')
        contract = self.env['jakh.project.contract'].search([('project_id', '=', project.id)])
        self.assertEqual((contract.state, contract.line_ids.code, contract.line_ids.quantity, contract.line_ids.unit_price),
                         ('draft', '1.1', 10, 80))
        product = self.env['product.product'].search([('default_code', '=', 'IMP-CEM')])
        quant = self.env['stock.quant'].search([('product_id', '=', product.id), ('inventory_quantity_set', '=', True)])
        self.assertEqual((quant.inventory_quantity, quant.quantity), (40, 0), 'counted only; stores apply it')
        event = self.env['jakh.audit.event'].search([('resource_model', '=', record._name), ('resource_id', '=', record.id)])
        self.assertEqual(event.operation, 'implementation.import')

        again = self.importer(self.workbook(self.data()))
        again.action_preview()
        self.assertIn((
            'Partners: 0 جديد، 2 محدّث'
            if self.env.lang == 'ar_001' else
            'Partners: 0 new, 2 updated'), again.result)
        again.reviewed = True
        again.action_import()
        self.assertEqual(self.env['res.partner'].search_count([('ref', '=', 'IMP-CL1')]), 1, 'codes update, never duplicate')
        changed = self.importer(self.workbook(self.data(budget=1200)))
        changed.action_preview()
        self.assertIn(('مراجعة ميزانية' if self.env.lang == 'ar_001' else 'budget revision'), changed.result, 'a released WBS budget changes only through a revision')

    def test_row_errors_formulas_and_permissions(self):
        data = self.data()
        data['products'][0]['unit'] = 'No such unit'
        record = self.importer(self.workbook(data))
        record.action_preview()
        self.assertIn(('Products الصف 3' if self.env.lang == 'ar_001' else 'Products row 3'), record.result)
        record.reviewed = True
        with self.assertRaises(UserError):
            record.action_import()
        self.assertFalse(self.env['res.partner'].search([('ref', '=', 'IMP-CL1')]), 'one bad row imports nothing')
        with self.assertRaises(UserError):
            self.importer(self.workbook({'partners': data['partners']}, formula=True)).action_preview()
        with self.assertRaises(AccessError):
            self.importer(self.workbook({'partners': data['partners']}), user=self.engineer).action_preview()

    def test_cost_code_types_are_checked_and_an_empty_one_keeps_the_type(self):
        code = self.env['jakh.cost.code'].create({'code': 'IMP-PLANT', 'name': 'Plant', 'resource_type': 'equipment'})
        record = self.importer(self.workbook({'cost_codes': [{'code': 'IMP-PLANT', 'name': 'Plant and cranes'}]}))
        record.action_preview()
        record.reviewed = True
        record.action_import()
        self.assertEqual((code.name, code.resource_type), ('Plant and cranes', 'equipment'))
        record = self.importer(self.workbook({'cost_codes': [{'code': 'IMP-PLANT', 'name': 'Plant', 'kind': 'machines'}]}))
        record.action_preview()
        self.assertNotIn(('لا توجد أخطاء' if self.env.lang == 'ar_001' else 'No errors'), record.result)

    def test_data_centre_setup_subset_and_history(self):
        job = self.env['jakh.data.import.job'].with_user(self.director).create({'engine': 'setup', 'setup_sheet': 'partners',
            'upload': self.workbook({'partners': self.data()['partners']}), 'filename': 'partners.xlsx'})
        action = job.action_download()
        file = self.env['ir.attachment'].browse(int(action['url'].split('/')[3].split('?')[0]))
        book = load_workbook(io.BytesIO(file.raw.content))
        self.assertIn('Partners', book.sheetnames)
        self.assertNotIn('Users', book.sheetnames)
        job.action_preview()
        self.assertEqual(job.state, 'previewed', job.result)
        self.assertFalse(self.env['res.partner'].search([('ref', '=', 'IMP-CL1')]))
        job.reviewed = True
        job.action_import()
        self.assertEqual(job.state, 'done')
        self.assertEqual(job.summary['partners']['created'], 2)

    def test_data_centre_setup_selection_invalidates_and_refuses_other_sheets(self):
        job = self.env['jakh.data.import.job'].with_user(self.director).create({'engine': 'setup', 'setup_sheet': 'partners',
            'upload': self.workbook({'partners': self.data()['partners']}), 'filename': 'partners.xlsx'})
        job.action_preview()
        job.reviewed = True
        job.setup_sheet = 'products'
        self.assertEqual(job.state, 'draft')
        job.action_preview()
        self.assertEqual(job.state, 'attention')
        self.assertIn(('غير مشمولة' if self.env.lang == 'ar_001' else 'not included'), job.result)
