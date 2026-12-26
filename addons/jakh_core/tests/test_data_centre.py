"""Data Centre imports use native engines and actual user rights on synthetic data."""
import io
from unittest.mock import patch
from openpyxl import load_workbook
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from .excel_helpers import download, upload


@tagged('post_install', '-at_install', 'jakh')
class TestDataCentre(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.manager = new_test_user(cls.env, login='data.manager', groups='jakh_core.group_manager', context=context)
        cls.reader = new_test_user(cls.env, login='data.reader', groups='jakh_core.group_technical', context=context)
        cls.portal = new_test_user(cls.env, login='data.portal', groups='base.group_portal', context=context)
        cls.other = cls.env['res.company'].create({'name': 'Synthetic data centre other company'})

    def job(self, user=None):
        return self.env['jakh.data.import.job'].with_user(user or self.manager).create({'group_key': 'cost_codes'})

    def test_extension_workbooks_cannot_advertise_unreadable_models(self):
        centre = self.env['jakh.data.centre'].with_user(self.reader)
        self.assertFalse(self.env['ir.mail_server'].with_user(self.reader).has_access('read'))
        entries = [
            {'key': 'restricted-extension', 'engine': 'specialist', 'models': ['jakh.cost.code', 'ir.mail_server']},
            {'key': 'readable-extension', 'engine': 'specialist', 'models': ['jakh.cost.code']},
        ]
        with patch.object(type(centre), '_additional_entries', return_value=entries):
            catalogue = centre.catalogue()['entries']
        self.assertNotIn('restricted-extension', {row['key'] for row in catalogue})
        self.assertIn('readable-extension', {row['key'] for row in catalogue})
        for row in catalogue:
            self.assertTrue(all(self.env[name].with_user(self.reader).has_access('read') for name in row['models']))

    def filled(self, job, code='DC-01'):
        book = download(job)
        book['Cost codes'].append([None, code, 'Data centre concrete', None])
        upload(job, book)
        return book

    def test_permission_catalogue_and_no_portal_access(self):
        for user in (self.manager, self.reader):
            for lang in ('en_US', 'ar_001'):
                scoped = self.env['jakh.data.centre'].with_user(user).with_context(lang=lang)
                for row in scoped.catalogue()['entries']:
                    self.assertTrue(all(scoped.env[name].has_access('read') for name in row['models']))
        centre = self.env['jakh.data.centre'].with_user(self.reader)
        entry = next(r for r in centre.catalogue()['entries'] if r['key'] == 'cost_codes')
        self.assertFalse(entry['can_import'])
        self.assertTrue(centre.open_entry('cost_codes', 'module'))
        with self.assertRaises(AccessError):
            centre.open_entry('not-a-dataset', 'module')
        with self.assertRaises(AccessError):
            self.env['jakh.data.centre'].with_user(self.portal).catalogue()
        with self.assertRaises(AccessError):
            self.env['jakh.data.import.job'].with_user(self.portal).create({'group_key': 'cost_codes'})

    def test_preview_atomic_import_repeat_and_durable_result(self):
        job = self.job()
        self.filled(job)
        job.action_preview()
        self.assertEqual(job.state, 'previewed', job.result)
        self.assertFalse(self.env['jakh.cost.code'].search([('code', '=', 'DC-01')]))
        with self.assertRaises(UserError):
            job.action_import()
        job.reviewed = True
        job.action_import()
        self.assertEqual(job.state, 'done')
        self.assertEqual(job.summary['jakh.cost.code']['created'], 1)
        with self.assertRaises(AccessError):
            job.write({'filename': 'replacement.xlsx'})
        with self.assertRaises(AccessError):
            job.unlink()
        again = self.job()
        self.filled(again)
        again.action_preview()
        self.assertEqual(again.summary['jakh.cost.code']['unchanged'], 1, again.result)
        again.reviewed = True
        again.action_import()
        self.assertEqual(self.env['jakh.cost.code'].search_count([('code', '=', 'DC-01')]), 1)

    def test_changed_workbook_invalidates_preview_and_failure_is_atomic(self):
        job = self.job()
        book = self.filled(job)
        job.action_preview()
        job.reviewed = True
        book['Cost codes'].append(['not-an-id', 'DC-BAD', 'Bad row', None])
        upload(job, book)
        self.assertEqual(job.state, 'draft')
        with self.assertRaises(UserError):
            job.action_import()
        job.action_preview()
        self.assertEqual(job.state, 'attention')
        self.assertFalse(self.env['jakh.cost.code'].search([('code', '=', 'DC-01')]))
        self.assertEqual(job.issues[0]['row'], 4)
        self.assertEqual(job.issues[0]['field'], 'JAKH ID')
        action = job.action_errors()
        file = self.env['ir.attachment'].browse(int(action['url'].split('/')[3].split('?')[0]))
        sheet = load_workbook(io.BytesIO(file.raw.content)).active
        self.assertEqual(sheet['B2'].value, 4)

    def test_owner_company_and_server_result_fields_cannot_be_forged(self):
        job = self.job()
        self.assertFalse(self.env['jakh.data.import.job'].with_user(self.reader).search([('id', '=', job.id)]))
        for vals in ({'state': 'done'}, {'source': 'MCP'}, {'preview_digest': 'forged'}):
            with self.assertRaises(AccessError):
                job.write(vals)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env['jakh.data.import.job'].with_user(self.manager).create({'group_key': 'cost_codes', 'company_id': self.other.id})
        with self.assertRaises(AccessError):
            self.env['jakh.data.import.job'].with_user(self.manager).create({'group_key': 'cost_codes', 'state': 'previewed'})

    def test_unknown_populated_sheet_is_not_silently_ignored(self):
        job = self.job()
        book = self.filled(job)
        sheet = book.create_sheet('Other module')
        sheet.append(['Heading'])
        sheet.append(['عنوان'])
        sheet.append(['Must not disappear'])
        upload(job, book)
        job.action_preview()
        self.assertEqual(job.state, 'attention')
        self.assertIn(('عملية استيراد مستقلة' if self.env.lang == 'ar_001' else 'separate import job'), job.result)

    def test_read_only_role_cannot_import_and_rights_are_rechecked(self):
        reader_job = self.job(self.reader)
        self.assertFalse(reader_job.can_import)
        with self.assertRaises(AccessError):
            reader_job.action_preview()
        job = self.job()
        self.filled(job)
        job.action_preview()
        job.reviewed = True
        self.manager.group_ids = [Command.set(self.reader.group_ids.ids)]
        with self.assertRaises((UserError, AccessError)):
            job.action_import()

    def test_original_excel_imports_also_appear_in_history(self):
        transfer = self.env['jakh.excel.transfer'].with_user(self.manager).create({'group_key': 'cost_codes', 'include_existing': False})
        self.filled(transfer, 'DC-ORIGINAL')
        transfer.action_preview()
        transfer.reviewed = True
        transfer.action_import()
        job = self.env['jakh.data.import.job'].with_user(self.manager).search([('source', '=', 'Excel')], limit=1)
        self.assertEqual(job.state, 'done')
        self.assertEqual(job.summary['jakh.cost.code']['created'], 1)

    def test_bilingual_view_and_arabic_template(self):
        job = self.job().with_context(lang='ar_001')
        views = job.get_views([(False, 'form'), (False, 'list')])
        self.assertIn('action_preview', views['views']['form']['arch'])
        book = download(job)
        self.assertTrue(book['Cost codes'].sheet_view.rightToLeft)
        self.assertEqual(book['Cost codes']['B2'].value, 'الرمز')

    def test_nonfinite_numbers_and_archived_keys(self):
        from types import SimpleNamespace
        from ..models.excel_transfer import RowError
        engine = self.env['jakh.excel.transfer'].new({'group_key': 'cost_codes'})
        for value in ('NaN', 'Infinity', '-Infinity'):
            with self.assertRaises(RowError):
                engine._convert(SimpleNamespace(kind='float', label='Quantity'), value, {}, self.env['jakh.cost.code'])
        code = self.env['jakh.cost.code'].create({'code': 'DC-ARCHIVE', 'name': 'Data centre concrete', 'active': False})
        job = self.job()
        self.filled(job, 'DC-ARCHIVE')
        job.action_preview()
        self.assertEqual(job.state, 'previewed', job.result)
        self.assertEqual(job.summary['jakh.cost.code']['unchanged'], 1)
        self.assertFalse(code.active)

    def test_changed_inputs_clear_visible_review_and_export_permission(self):
        job = self.job()
        self.filled(job)
        job.action_preview()
        job.reviewed = True
        form = job.new({'state': job.state, 'reviewed': True, 'result': job.result,
                        'preview_digest': job.preview_digest}, origin=job)
        form._onchange_inputs()
        self.assertEqual(form.state, 'draft')
        self.assertFalse(form.reviewed)
        self.assertFalse(form.result)
        self.assertFalse(form.preview_digest)
        reader_job = self.job(self.reader)
        reader_job.include_existing = True
        export_group = self.env.ref('base.group_allow_export')
        for parent in export_group.implied_by_ids:
            parent.implied_ids -= export_group
        self.reader.group_ids -= export_group
        self.assertFalse(self.reader.has_group('base.group_allow_export'))
        with self.assertRaises(AccessError):
            reader_job.action_download()
        reader_job.include_existing = False
        self.assertTrue(reader_job.action_download())
