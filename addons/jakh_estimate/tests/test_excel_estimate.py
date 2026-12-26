"""Excel templates and imports for tender studies (their BOQ lines use the reviewed BOQ intake).

Fresh synthetic database only; rows are imported by an estimator with their own rights.
"""
from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.tests.excel_helpers import download, preview_and_import, rows, upload


@tagged('post_install', '-at_install', 'jakh')
class TestExcelTenderStudies(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        company = cls.env.company
        cls.estimator = new_test_user(cls.env, login='qa.excel.estimator', groups='jakh_core.group_estimator', context=context,
                                      company_id=company.id, company_ids=[Command.set(company.ids)])
        cls.customer = cls.env['res.partner'].create({'name': 'QA Excel Developer', 'ref': 'QA-XL-DEV'})

    def transfer(self, **values):
        return self.env['jakh.excel.transfer'].with_user(self.estimator).create({'group_key': 'tender_studies', **values})

    def test_studies_are_created_as_drafts_and_found_again_by_reference(self):
        transfer = self.transfer(include_existing=False)
        self.assertIn(('استيراد جدول الكميات' if self.env.lang == 'ar_001' else 'Import BOQ'), transfer.note)
        book = download(transfer)
        sheet = book['Tender studies']
        heads = [cell.value for cell in sheet[1]]
        self.assertEqual(heads[:4], ['JAKH ID', 'Reference', 'Title *', 'Customer *'])
        self.assertIn('Overhead (%)', heads, 'an estimator sees prices')
        sheet.append([None, None, 'QA Excel villa compound', 'QA-XL-DEV', None, 'qa.excel.estimator', None, 3, None, None, 10, 8])
        upload(transfer, book)
        self.assertIn(('1 جديد' if self.env.lang == 'ar_001' else '1 new'), preview_and_import(transfer))
        study = self.env['jakh.estimate'].search([('title', '=', 'QA Excel villa compound')])
        self.assertEqual((study.state, study.partner_id, study.estimator_id, study.unit_count, study.profit_percent),
                         ('draft', self.customer, self.estimator, 3, 8))
        self.assertNotEqual(study.name, 'New', 'the reference comes from the sequence, never from Excel')
        # Found by its reference without the JAKH ID.
        again = self.transfer()
        book = download(again)
        for row in book['Tender studies'].iter_rows(min_row=3):
            if row[1].value == study.name:
                row[0].value = None
                row[2].value = 'QA Excel villa compound, phase 1'
        upload(again, book)
        self.assertIn(('0 جديد، 1 محدَّث' if self.env.lang == 'ar_001' else '0 new, 1 updated'), preview_and_import(again))
        self.assertEqual(study.title, 'QA Excel villa compound, phase 1')
        # In review the study is locked.
        self.env.cr.execute("UPDATE jakh_estimate SET state = 'review' WHERE id = %s", [study.id])
        study.invalidate_recordset(['state'])
        third = self.transfer()
        book = download(third)
        for row in book['Tender studies'].iter_rows(min_row=3):
            if row[0].value == study.id:
                row[2].value = 'Changed in review'
        upload(third, book)
        third.action_preview()
        self.assertIn((
            'لم يعد هذا السجل مسودة'
            if self.env.lang == 'ar_001' else
            'This record is no longer a draft'), third.result)
        self.assertEqual([row[1] for row in rows(book['Tender studies']) if row[0] == study.id], [study.name])

    def test_hidden_opportunity_is_omitted_and_preserved_on_import(self):
        lead = self.env['crm.lead'].create({
            'name': 'QA private opportunity', 'type': 'opportunity', 'user_id': self.env.user.id,
        })
        study = self.env['jakh.estimate'].with_user(self.estimator).create({
            'title': 'QA restricted link', 'partner_id': self.customer.id,
            'estimator_id': self.estimator.id, 'opportunity_id': lead.id,
        })
        self.assertFalse(lead.with_user(self.estimator).has_access('read'))
        for lang in ('en_US', 'ar_001'):
            with self.subTest(lang=lang):
                transfer = self.transfer(record_ids=study.ids).with_context(lang=lang)
                book = download(transfer)
                sheet = book.worksheets[-1]
                self.assertEqual(sheet['A3'].value, study.id)
                self.assertIsNone(sheet['E3'].value)
                sheet['C3'] = 'QA restricted link ' + lang
                upload(transfer, book)
                preview_and_import(transfer)
                self.assertEqual(study.title, 'QA restricted link ' + lang)
                self.assertEqual(study.opportunity_id, lead)
