"""Excel templates and imports: coverage of every data-entry model, and the engine on core screens.

Fresh synthetic database only. Rows are imported by ordinary designation users with their own
rights; fixtures are created by the test administrator.
"""
from collections import Counter
import json

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.binary import BinaryBytes

from ..excel_registry import EXCLUDED, GROUPS, NATIVE_DATA_ENTRY, OTHER_IMPORTERS, PLANNED, SHEETS
from ..models.excel_transfer import TYPES
from .excel_helpers import download, preview_and_import, rows, upload

WORKFLOW = {'state', 'approved_by', 'approved_at', 'approved_by_id', 'revision', 'finance_approved_by', 'company_id'}


@tagged('post_install', '-at_install', 'jakh')
class TestExcelCoverage(TransactionCase):
    def test_every_data_entry_model_has_an_excel_decision(self):
        concrete = {name for name in self.env.registry if name.startswith('jakh.')
                    and not self.env[name]._abstract and not self.env[name]._transient}
        decided = Counter([*SHEETS, *OTHER_IMPORTERS, *EXCLUDED, *PLANNED])
        self.assertFalse(sorted(name for name, count in decided.items() if count > 1), 'A model is classified twice')
        missing = sorted(concrete - set(decided))
        self.assertFalse(missing, 'Data-entry models without an Excel decision; add each to excel_registry.py: %s' % missing)
        self.assertFalse(sorted(name for name in decided if name not in self.env.registry), 'Classified models that do not exist')
        self.assertLessEqual(set(NATIVE_DATA_ENTRY), set(PLANNED) | set(SHEETS) | set(OTHER_IMPORTERS))

    def test_sheet_definitions_name_real_editable_fields(self):
        for key, group in GROUPS.items():
            with self.subTest(group=key):
                self.assertTrue(set(group['sheets']) <= set(SHEETS))
                self.assertEqual(len({SHEETS[model]['title'][0] for model in group['sheets']}), len(group['sheets']))
        for model, spec in SHEETS.items():
            Model = self.env[model]
            with self.subTest(model=model):
                self.assertTrue(all(len(title) <= 31 for title in spec['title']))
                names = [name for name, _options in spec['columns']]
                self.assertEqual(len(names), len(set(names)))
                labels = [options.get('label') or (Model._fields[name].string,) for name, options in spec['columns']]
                self.assertEqual(len({label[0].lower() for label in labels}), len(labels), 'English headings are unique')
                for position, (name, options) in enumerate(spec['columns']):
                    field = Model._fields[name]
                    self.assertIn(field.type, TYPES, name)
                    self.assertTrue(field.store and not field.related and not field.compute, name)
                    self.assertNotIn(name, WORKFLOW, 'Workflow fields are never columns')
                    self.assertTrue(not field.readonly or options.get('info'), '%s is read-only' % name)
                    if options.get('within'):
                        target, path = options['within']
                        self.assertIn(target.split('.')[0], self.env[field.comodel_name]._fields)
                        self.assertIn(path.split('.')[0], names[:position], 'within refers to an earlier column')
                    for match in options.get('match', ()):
                        self.assertIn(match, self.env[field.comodel_name]._fields, (name, match))
                if spec.get('parent'):
                    self.assertIn(spec['parent'], names)
                if spec.get('editable'):
                    Model.search(spec['editable'], limit=1)


@tagged('post_install', '-at_install', 'jakh')
class TestExcelTransfer(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.company = cls.env.company
        cls.other_company = cls.env['res.company'].create({'name': 'QA Excel Other Company'})
        cls.director = new_test_user(cls.env, login='qa.excel.director', groups='jakh_core.group_manager', context=context,
                                     company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.technical = new_test_user(cls.env, login='qa.excel.technical', groups='jakh_core.group_technical', context=context,
                                      company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.project = cls.env['project.project'].create({'name': 'QA Excel Tower', 'company_id': cls.company.id})
        cls.foreign_project = cls.env['project.project'].create({'name': 'QA Excel Abroad', 'company_id': cls.other_company.id})
        cls.cost_code = cls.env['jakh.cost.code'].create({'code': 'QA-XL-CON', 'name': 'QA concrete', 'company_id': cls.company.id})
        cls.foreign_wbs = cls.env['jakh.wbs'].create({'code': 'QA-XL-AWAY', 'name': 'Away', 'project_id': cls.foreign_project.id})

    def transfer(self, user, group, **values):
        return self.env['jakh.excel.transfer'].with_user(user).create({'group_key': group, **values})

    def wbs(self):
        return self.env['jakh.wbs'].search([('project_id', '=', self.project.id)], order='code')

    def test_wbs_round_trip_creates_drafts_and_updates_by_id_or_code(self):
        transfer = self.transfer(self.director, 'wbs')
        book = download(transfer)
        sheet = book['WBS']
        self.assertEqual([cell.value for cell in sheet[1]],
                         ['JAKH ID', 'Project *', 'Code *', 'Name *', 'Sequence', 'Parent code', 'Cost code', 'Budget'])
        self.assertEqual(sheet['B2'].value, 'المشروع')
        sheet.append([None, 'QA Excel Tower', 'X1', 'Substructure', 10, None, 'QA-XL-CON', 1000])
        sheet.append([None, 'qa excel tower', 'X1.1', 'Piles', 20, 'X1', None, 400])
        upload(transfer, book)
        self.assertIn(('2 جديد' if self.env.lang == 'ar_001' else '2 new'), preview_and_import(transfer))
        parent, child = self.wbs()
        self.assertEqual((parent.code, parent.state, parent.cost_code_id, parent.budget_amount), ('X1', 'draft', self.cost_code, 1000))
        self.assertEqual((child.parent_id, child.budget_amount), (parent, 400))
        # The exported workbook carries each record's JAKH ID and imports again unchanged.
        again = self.transfer(self.director, 'wbs', record_ids=[parent.id, child.id])
        book = download(again)
        exported = rows(book['WBS'])
        self.assertEqual(sorted(row[0] for row in exported if row[1] == 'QA Excel Tower'), sorted([parent.id, child.id]))
        upload(again, book)
        self.assertIn((
            '0 جديد، 0 محدَّث، 2 دون تغيير'
            if self.env.lang == 'ar_001' else
            '0 new, 0 updated, 2 unchanged'), preview_and_import(again))
        # By ID: a new name. By code (no ID): a new budget, not a duplicate.
        third = self.transfer(self.director, 'wbs', record_ids=[parent.id, child.id])
        book = download(third)
        sheet = book['WBS']
        for row in sheet.iter_rows(min_row=3):
            if row[0].value == parent.id:
                row[3].value = 'Substructure works'
            if row[0].value == child.id:
                row[0].value = None
                row[7].value = 450
        upload(third, book)
        self.assertIn(('0 جديد، 2 محدَّث' if self.env.lang == 'ar_001' else '0 new, 2 updated'), preview_and_import(third))
        self.assertEqual((parent.name, child.budget_amount, len(self.wbs())), ('Substructure works', 450, 2))

    def test_budget_lines_import_with_their_wbs_line(self):
        wbs = self.env['jakh.wbs'].create({'code': 'QA-XL-BL', 'name': 'Budgeted', 'project_id': self.project.id, 'budget_amount': 1000})
        transfer = self.transfer(self.director, 'wbs')
        book = download(transfer)
        sheet = book['WBS budget lines']
        sheet.append([None, 'QA-XL-BL', 'Ready-mix concrete', 'Material', 'QA-XL-CON', None, None, 20, 30])
        upload(transfer, book)
        self.assertIn(('1 جديد' if self.env.lang == 'ar_001' else '1 new'), preview_and_import(transfer))
        line = wbs.budget_line_ids
        self.assertEqual((line.cost_type, line.cost_code_id, line.amount), ('material', self.cost_code, 600))
        wbs.with_user(self.director).action_release()
        again = self.transfer(self.director, 'wbs')
        book = download(again)
        for row in book['WBS budget lines'].iter_rows(min_row=3):
            if row[0].value == line.id:
                row[7].value = 25
        upload(again, book)
        again.action_preview()
        self.assertFalse(again.can_import)
        self.assertIn(('لم يعد هذا السجل مسودة' if self.env.lang == 'ar_001' else 'no longer a draft'), again.result)

    def test_preview_keeps_nothing_and_one_bad_row_blocks_the_import(self):
        transfer = self.transfer(self.director, 'wbs', include_existing=False)
        book = download(transfer)
        sheet = book['WBS']
        sheet.append([None, 'QA Excel Tower', 'Y1', 'Good', None, None, None, 10])
        sheet.append([None, 'QA Excel Tower', 'Y2', 'Bad budget', None, None, None, 'lots'])
        sheet.append([None, 'QA Excel Tower', 'Y3', 'Bad parent', None, 'NOPE', None, None])
        sheet.append([None, 'QA Excel Abroad', 'Y4', 'Other company', None, None, None, None])
        upload(transfer, book)
        transfer.action_preview()
        self.assertFalse(transfer.can_import)
        self.assertIn(('1 جديد' if self.env.lang == 'ar_001' else '1 new'), transfer.result)
        self.assertIn((
            'هيكل تجزئة العمل الصف 4: يجب أن يكون Budget رقمًا.'
            if self.env.lang == 'ar_001' else
            'WBS row 4: Budget must be a number.'), transfer.result)
        self.assertIn((
            'هيكل تجزئة العمل الصف 5: Parent code: لم يُعثر على «NOPE».'
            if self.env.lang == 'ar_001' else
            'WBS row 5: Parent code: “NOPE” was not found.'), transfer.result)
        self.assertIn((
            'هيكل تجزئة العمل الصف 6: Project: لم يُعثر على «QA Excel Abroad».'
            if self.env.lang == 'ar_001' else
            'WBS row 6: Project: “QA Excel Abroad” was not found.'), transfer.result)
        self.assertFalse(self.wbs(), 'the preview kept nothing')
        transfer.reviewed = True
        with self.assertRaises(UserError):
            transfer.action_import()
        self.assertFalse(self.wbs())

    def test_only_drafts_change(self):
        released = self.env['jakh.wbs'].create({'code': 'Z1', 'name': 'Released', 'project_id': self.project.id, 'budget_amount': 5})
        released.with_user(self.director).action_release()
        transfer = self.transfer(self.director, 'wbs', record_ids=released.ids)
        book = download(transfer)
        upload(transfer, book)
        transfer.action_preview()
        self.assertIn(('1 دون تغيير' if self.env.lang == 'ar_001' else '1 unchanged'), transfer.result)   # the released WBS, untouched
        sheet = book['WBS']
        for row in sheet.iter_rows(min_row=3):
            if row[0].value == released.id:
                row[7].value = 99
        upload(transfer, book)
        transfer.action_preview()
        self.assertIn((
            'لم يعد هذا السجل مسودة'
            if self.env.lang == 'ar_001' else
            'This record is no longer a draft'), transfer.result)
        self.assertEqual(released.budget_amount, 5)

    def test_choices_accept_english_or_arabic_labels_and_yes_no(self):
        transfer = self.transfer(self.director, 'cost_codes', include_existing=False)
        book = download(transfer)
        sheet = book['Cost codes']
        labels = dict(self.env['jakh.cost.code']._fields['resource_type']._description_selection(self.env))
        value, label = next(iter(labels.items()))
        sheet.append([None, 'QA-XL-A', 'A', None, label, 'Yes'])
        sheet.append([None, 'QA-XL-B', 'B', 'QA-XL-A', value, 'No'])
        sheet.append([None, 'QA-XL-C', 'C', None, 'not a type', 'maybe'])
        upload(transfer, book)
        transfer.action_preview()
        self.assertIn((
            '«not a type» ليست من الخيارات المتاحة'
            if self.env.lang == 'ar_001' else
            '“not a type” is not one of the choices'), transfer.result)
        sheet.delete_rows(5)
        upload(transfer, book)
        preview_and_import(transfer)
        codes = self.env['jakh.cost.code'].with_context(active_test=False).search([('code', 'in', ('QA-XL-A', 'QA-XL-B'))], order='code')
        self.assertEqual([(code.resource_type, code.active, code.parent_id.code) for code in codes],
                         [(value, True, False), (value, False, 'QA-XL-A')])

    def test_locations_link_parents_within_their_project(self):
        transfer = self.transfer(self.director, 'locations', include_existing=False)
        book = download(transfer)
        sheet = book['Locations']
        kinds = [value for value, _label in self.env['jakh.project.location']._fields['kind']._description_selection(self.env)]
        sheet.append([None, 'QA Excel Tower', 'B1', 'Block 1', kinds[0], None, 'Yes'])
        sheet.append([None, 'QA Excel Tower', 'B1-F1', 'Floor 1', kinds[-1], 'B1', 'Yes'])
        upload(transfer, book)
        preview_and_import(transfer)
        floor = self.env['jakh.project.location'].search([('code', '=', 'B1-F1')])
        self.assertEqual(floor.parent_id.code, 'B1')

    def test_price_columns_follow_the_role(self):
        transfer = self.transfer(self.technical, 'wbs', include_existing=False)
        book = download(transfer)
        self.assertNotIn('Budget', [cell.value for cell in book['WBS'][1]])
        director_book = download(self.transfer(self.director, 'wbs', include_existing=False))
        director_book['WBS'].append([None, 'QA Excel Tower', 'P1', 'Priced', None, None, None, 7])
        upload(transfer, director_book)
        transfer.action_preview()
        self.assertIn((
            'تم تجاهل العمود Budget'
            if self.env.lang == 'ar_001' else
            'the column Budget was ignored'), transfer.result)

    def test_formulas_and_other_files_are_refused(self):
        transfer = self.transfer(self.director, 'wbs', include_existing=False)
        book = download(transfer)
        book['WBS'].append([None, 'QA Excel Tower', 'F1', 'Formula', None, None, None, '=1+1'])
        upload(transfer, book)
        with self.assertRaisesRegex(UserError, ('معادلة' if self.env.lang == 'ar_001' else 'formula')):
            transfer.action_preview()
        transfer.write({'upload': BinaryBytes(b'not a workbook'), 'filename': 'notes.xlsx'})
        with self.assertRaisesRegex(UserError, ('ليس ملف XLSX قابلًا للقراءة' if self.env.lang == 'ar_001' else 'not a readable XLSX')):
            transfer.action_preview()

    def test_other_companies_are_neither_exported_nor_changed(self):
        transfer = self.transfer(self.director, 'wbs')
        book = download(transfer)
        self.assertNotIn(self.foreign_wbs.id, [row[0] for row in rows(book['WBS'])])
        book['WBS'].append([self.foreign_wbs.id, 'QA Excel Tower', 'QA-XL-AWAY', 'Taken over', None, None, None, None])
        upload(transfer, book)
        transfer.action_preview()
        self.assertIn((
            'لا يوجد سجل بمعرّف JAKH رقم %s في هذه الشركة'
            if self.env.lang == 'ar_001' else
            'No record with JAKH ID %s in this company') % self.foreign_wbs.id, transfer.result)

    def test_downloads_and_imports_are_audited(self):
        transfer = self.transfer(self.director, 'wbs', include_existing=False)
        book = download(transfer)
        book['WBS'].append([None, 'QA Excel Tower', 'A1', 'Audited', None, None, None, None])
        upload(transfer, book, filename='audited.xlsx')
        preview_and_import(transfer)
        events = self.env['jakh.audit.event'].search([('actor_id', '=', self.director.id), ('operation', 'in', ('export.xlsx', 'import.xlsx'))])
        details = {event.operation: json.loads(event.details) for event in events}
        self.assertEqual(details['export.xlsx']['source'], 'excel template')
        self.assertEqual(details['import.xlsx']['sheets'], {'WBS': {'created': 1, 'updated': 0, 'unchanged': 0}})
        self.assertEqual(details['import.xlsx']['file'], 'audited.xlsx')

    def test_every_covered_list_shows_the_excel_button(self):
        action = self.env.ref('jakh_core.action_excel_transfer')
        for key, group in GROUPS.items():
            with self.subTest(group=key):
                arch = self.env[group['sheets'][0]].with_user(self.director).get_views([(False, 'list')])['views']['list']['arch']
                self.assertIn('name="%d"' % action.id, arch)
                self.assertIn("'jakh_excel_group': '%s'" % key, arch)
        form = self.env['jakh.excel.transfer'].with_user(self.technical).get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('action_download', form)

    def test_the_list_buttons_open_the_right_group(self):
        Transfer = self.env['jakh.excel.transfer'].with_user(self.director)
        wbs = self.env['jakh.wbs'].create({'code': 'L1', 'name': 'Listed', 'project_id': self.project.id})
        values = Transfer.with_context(active_model='jakh.wbs', active_ids=[wbs.id]).default_get(['group_key', 'record_ids'])
        self.assertEqual(values, {'group_key': 'wbs', 'record_ids': [wbs.id]})
        transfer = Transfer.create(values)
        self.assertEqual([row[0] for row in rows(download(transfer)['WBS'])], [wbs.id])
