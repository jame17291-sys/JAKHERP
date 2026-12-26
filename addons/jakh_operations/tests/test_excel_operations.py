"""Excel templates and imports for contracts with their BOQ and for purchase requests with lines.

Fresh synthetic database only; rows are imported by a construction director with their own rights.
"""
from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.tests.excel_helpers import download, preview_and_import, rows, upload


@tagged('post_install', '-at_install', 'jakh')
class TestExcelOperations(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        company = cls.env.company
        cls.director = new_test_user(cls.env, login='qa.excel.ops.director', groups='jakh_core.group_manager', context=context,
                                     company_id=company.id, company_ids=[Command.set(company.ids)])
        cls.client = cls.env['res.partner'].create({'name': 'QA Excel Client', 'ref': 'QA-XL-CLIENT'})
        cls.project = cls.env['project.project'].create({'name': 'QA Excel Mall', 'company_id': company.id, 'partner_id': cls.client.id})
        cls.second = cls.env['project.project'].create({'name': 'QA Excel Clinic', 'company_id': company.id, 'partner_id': cls.client.id})
        cls.wbs = cls.env['jakh.wbs'].create({'code': 'M1', 'name': 'Structure', 'project_id': cls.project.id})
        cls.second_wbs = cls.env['jakh.wbs'].create({'code': 'M1', 'name': 'Structure', 'project_id': cls.second.id})
        cls.unit = cls.env.ref('uom.product_uom_unit')
        cls.product = cls.env['product.product'].create({'name': 'QA Excel cement', 'default_code': 'QA-XL-CEM', 'uom_id': cls.unit.id})

    def transfer(self, group, **values):
        return self.env['jakh.excel.transfer'].with_user(self.director).create({'group_key': group, **values})

    def test_a_contract_and_its_boq_in_one_workbook(self):
        transfer = self.transfer('contracts', include_existing=False)
        book = download(transfer)
        self.assertEqual(book.sheetnames, [('التعليمات' if self.env.lang == 'ar_001' else 'Instructions'), 'Lists', 'Contracts', 'Contract BOQ'])
        heads = [cell.value for cell in book['Contracts'][1]]
        self.assertEqual(heads[:4], ['JAKH ID', 'Project *', 'Contract *', 'Client *'])
        self.assertNotIn('State', heads)
        unit = self.unit.with_context(lang='en_US').name
        book['Contracts'].append([None, 'QA Excel Mall', 'QA Mall main contract', 'QA-XL-CLIENT', 5, 1000])
        book['Contract BOQ'].append([None, 'QA Mall main contract', 'B-01', 'Concrete', 'M1', unit, 120, 350])
        book['Contract BOQ'].append([None, 'QA Mall main contract', 'B-02', 'Rebar', 'M1', unit, 10, 4000])
        upload(transfer, book)
        result = preview_and_import(transfer)
        self.assertIn(('العقود: 1 جديد' if self.env.lang == 'ar_001' else 'Contracts: 1 new'), result)
        self.assertIn(('جدول كميات العقد: 2 جديد' if self.env.lang == 'ar_001' else 'Contract BOQ: 2 new'), result)
        contract = self.env['jakh.project.contract'].search([('name', '=', 'QA Mall main contract')])
        self.assertEqual((contract.state, contract.partner_id, contract.retention_percent), ('draft', self.client, 5))
        self.assertEqual(sorted(contract.line_ids.mapped('code')), ['B-01', 'B-02'])
        self.assertEqual(contract.line_ids.mapped('wbs_id'), self.wbs, 'the WBS code was found in the contract project')
        # Once active, its BOQ no longer changes from Excel; unchanged rows still pass.
        contract.sudo()._transition(state='active')
        again = self.transfer('contracts', record_ids=contract.ids)
        book = download(again)
        upload(again, book)
        again.action_preview()
        self.assertIn((
            'جدول كميات العقد: 0 جديد، 0 محدَّث، 2 دون تغيير'
            if self.env.lang == 'ar_001' else
            'Contract BOQ: 0 new, 0 updated, 2 unchanged'), again.result)
        for row in book['Contract BOQ'].iter_rows(min_row=3):
            if row[2].value == 'B-01':
                row[6].value = 999
        upload(again, book)
        again.action_preview()
        self.assertIn((
            'لم يعد هذا السجل مسودة'
            if self.env.lang == 'ar_001' else
            'This record is no longer a draft'), again.result)
        self.assertEqual(contract.line_ids.filtered(lambda line: line.code == 'B-01').quantity, 120)

    def test_headers_with_the_same_name_are_linked_by_jakh_id(self):
        Contract = self.env['jakh.project.contract'].with_user(self.director)
        first = Contract.create({'name': 'Main contract', 'project_id': self.project.id, 'partner_id': self.client.id})
        second = Contract.create({'name': 'Main contract', 'project_id': self.second.id, 'partner_id': self.client.id})
        first.write({'line_ids': [Command.create({'code': 'L1', 'name': 'One', 'wbs_id': self.wbs.id, 'uom_id': self.unit.id,
                                                  'quantity': 1, 'unit_price': 1})]})
        second.write({'line_ids': [Command.create({'code': 'L1', 'name': 'One', 'wbs_id': self.second_wbs.id, 'uom_id': self.unit.id,
                                                   'quantity': 1, 'unit_price': 1})]})
        transfer = self.transfer('contracts', record_ids=[first.id, second.id])
        book = download(transfer)
        self.assertEqual(sorted(row[1] for row in rows(book['Contract BOQ'])), sorted(['#%d' % first.id, '#%d' % second.id]))
        for row in book['Contract BOQ'].iter_rows(min_row=3):
            row[0].value = None   # no IDs: the #ID contract and the BOQ code find each line
            row[6].value = 2
        upload(transfer, book)
        self.assertIn((
            'جدول كميات العقد: 0 جديد، 2 محدَّث'
            if self.env.lang == 'ar_001' else
            'Contract BOQ: 0 new, 2 updated'), preview_and_import(transfer))
        self.assertEqual((first.line_ids.quantity, second.line_ids.quantity), (2, 2))

    def test_purchase_requests_with_lines_and_only_drafts_change(self):
        transfer = self.transfer('purchase_requests', include_existing=False)
        book = download(transfer)
        unit = self.unit.with_context(lang='en_US').name
        book['Purchase requests'].append([None, 'QA Excel Mall', 'QA cement for level 1', 'M1', '2026-11-30', 'MP-01'])
        book['Request lines'].append([None, 'QA cement for level 1', 'QA-XL-CEM', 'Cement bags', unit, 40])
        book['Request lines'].append([None, 'QA cement for level 1', 'QA excel cement', 'More bags', unit, 10])
        upload(transfer, book)
        self.assertIn(('بنود الطلبات: 2 جديد' if self.env.lang == 'ar_001' else 'Request lines: 2 new'), preview_and_import(transfer))
        request = self.env['jakh.purchase.request'].search([('name', '=', 'QA cement for level 1')])
        self.assertEqual((request.state, request.wbs_id, str(request.required_date)), ('draft', self.wbs, '2026-11-30'))
        self.assertEqual(sorted(request.line_ids.mapped('quantity')), [10, 40])
        self.assertEqual(request.line_ids.product_id, self.product, 'by internal reference or by name')
        request.sudo()._transition(state='submitted')
        again = self.transfer('purchase_requests')
        book = download(again)
        for row in book['Request lines'].iter_rows(min_row=3):
            row[5].value = (row[5].value or 0) + 1
        upload(again, book)
        again.action_preview()
        self.assertIn((
            'لم يعد هذا السجل مسودة'
            if self.env.lang == 'ar_001' else
            'This record is no longer a draft'), again.result)
        self.assertEqual(sorted(request.line_ids.mapped('quantity')), [10, 40])
