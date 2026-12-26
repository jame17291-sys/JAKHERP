"""Preliminaries recovery (M03, plan M6, 1 November 2026): what preliminaries cost against what the client was certified
for them reconciles to the project-control ledger, the certified revenue and the CVR; preliminaries spread over the BOQ
(an indirect cost pool, critique 51) show their cost only; the XLSX carries the same totals; quantity surveyors reach it.
Fresh synthetic database only."""
import io
from zipfile import ZipFile

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestPrelimsRecovery(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.prelims.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.plant = user('plant', 'jakh_core.group_plant')

        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': 'QA prelims ' + kind, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        income = account('QPR902', 'income')
        account('QPR901', 'asset_receivable', True)
        sales = cls.env['account.journal'].create({'name': 'QA prelims sales', 'code': 'QPRS', 'type': 'sale',
                                                   'company_id': cls.company.id, 'default_account_id': income.id})
        client = cls.env['res.partner'].create({'name': 'QA prelims client'})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA prelims tower', 'company_id': cls.company.id, 'user_id': cls.director.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        # Site establishment, time-related, priced by the client as its own item; management and staff, fixed, priced into the
        # rates; and measured works carrying an indirect cost pool share ("Allocated site indirects").
        cls.site = Wbs.create({'name': 'Site establishment', 'code': 'QPR-P1', 'project_id': cls.project.id, 'budget_amount': 600,
                               'jakh_is_prelims': True, 'prelims_charge_type': 'time_related', 'prelims_heading': 'site_establishment'})
        cls.staff = Wbs.create({'name': 'Management and staff', 'code': 'QPR-P2', 'project_id': cls.project.id, 'budget_amount': 300,
                                'jakh_is_prelims': True, 'prelims_charge_type': 'fixed', 'prelims_heading': 'management_staff'})
        cls.works = Wbs.create({'name': 'Frame', 'code': 'QPR-01', 'project_id': cls.project.id, 'budget_amount': 1000,
                                'budget_line_ids': [Command.create({'name': 'Concrete', 'cost_type': 'material', 'amount': 900}),
                                                    Command.create({'name': 'Allocated site indirects', 'cost_type': 'preliminaries',
                                                                    'amount': 100})]})
        (cls.site | cls.staff | cls.works).action_release()
        unit = cls.env.ref('uom.product_uom_unit').id
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.director).create({
            'name': 'QA prelims contract', 'project_id': cls.project.id, 'partner_id': client.id, 'journal_id': sales.id,
            'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'QPR-PRE', 'name': 'Site establishment (monthly)', 'wbs_id': cls.site.id,
                                         'quantity': 12, 'unit_price': 50, 'uom_id': unit}),
                         Command.create({'code': 'QPR-BOQ', 'name': 'Frame works', 'wbs_id': cls.works.id, 'quantity': 1,
                                         'unit_price': 1200, 'uom_id': unit})]})
        cls.contract.action_activate()
        cls.item = cls.contract.line_ids.filtered(lambda line: line.wbs_id == cls.site)
        Entry = cls.env['jakh.project.control.entry'].with_user(cls.director)

        def fact(key, wbs, entry_type, amount, cost_type):
            return Entry._record(name='QA prelims ' + key, company=cls.company, project=cls.project, wbs=wbs, entry_type=entry_type,
                                 amount=amount, source_model=wbs._name, source_id=wbs.id, source_key='qa-prelims:' + key,
                                 cost_type=cost_type)
        fact('site-commitment', cls.site, 'commitment', 400, 'equipment')
        fact('site-actual', cls.site, 'actual_cost', 250, 'equipment')
        fact('staff-actual', cls.staff, 'actual_cost', 120, 'labour')
        fact('works-actual', cls.works, 'actual_cost', 500, 'material')
        fact('works-indirects', cls.works, 'actual_cost', 40, 'preliminaries')
        # Four months of site establishment (200) and half the frame (600) certified.
        certificate = cls.env['jakh.payment.certificate'].with_user(cls.director).create({'name': 'QA prelims IPC 1',
                                                                                          'contract_id': cls.contract.id})
        certificate.action_prepare_lines()
        for line in certificate.line_ids:
            line.cumulative_quantity = 4 if line.contract_line_id == cls.item else 0.5
        certificate.action_submit()
        certificate.action_approve()

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic preliminaries acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def test_recovery_reconciles_to_the_ledger_and_certified_revenue(self):
        Recovery = self.env['jakh.prelims.recovery'].with_user(self.director)
        rows = Recovery.search([('project_id', '=', self.project.id)])
        self.assertEqual(len(rows.ids), len(set(rows.ids)))
        section = rows.filtered(lambda row: row.recovered_through in ('boq_item', 'rates'))
        spread = rows.filtered(lambda row: row.recovered_through == 'spread')
        self.assertEqual(section.wbs_id, self.site | self.staff)
        # The preliminaries WBS lines: everything on them is the ledger's, and their certified revenue the certificate's.
        Entry = self.env['jakh.project.control.entry']
        prelims = self.site | self.staff
        for column, entry_type in (('commitment', 'commitment'), ('actual', 'actual_cost'), ('certified', 'certified_revenue'),
                                   ('billed', 'billed_revenue')):
            ledger = sum(Entry.search([('wbs_id', 'in', prelims.ids), ('entry_type', '=', entry_type)]).mapped('amount'))
            self.assertAlmostEqual(sum(section.mapped(column)), ledger, msg=column)
        self.assertAlmostEqual(sum(section.mapped('actual')), 370)
        self.assertAlmostEqual(sum(section.mapped('certified')), 200)
        self.assertAlmostEqual(sum(section.mapped('budget')), 900)
        # Recovered through the client's item: 200 certified against 250 cost; through the rates: cost only.
        item = section.filtered(lambda row: row.recovered_through == 'boq_item')
        self.assertEqual(item.wbs_id, self.site)
        self.assertEqual(set(item.mapped('charge_type')), {'time_related'})
        self.assertEqual(item.contract_line_id, self.item)
        self.assertEqual(set(item.mapped('measurement_method')), {'remeasured'})
        self.assertAlmostEqual(sum(item.mapped('balance')), 200 - 250)
        rates = section.filtered(lambda row: row.recovered_through == 'rates')
        self.assertEqual((rates.wbs_id, set(rates.mapped('charge_type'))), (self.staff, {'fixed'}))
        self.assertFalse(sum(rates.mapped('certified')))
        self.assertEqual(set(section.mapped('prelims_heading')), {'site_establishment', 'management_staff'})
        # The indirect cost pool spread over the BOQ (older projects): its budget line and its preliminaries-typed cost only,
        # never the measured work's own revenue or cost.
        self.assertEqual(spread.wbs_id, self.works)
        self.assertEqual((sum(spread.mapped('budget')), sum(spread.mapped('actual')), sum(spread.mapped('certified'))), (100, 40, 0))
        self.assertEqual(set(spread.mapped('charge_type')), {'unset'})
        # The same figures as the cost analysis, which reconciles to the CVR.
        Analysis = self.env['jakh.project.cost.analysis'].with_user(self.director)
        analysis = Analysis.search([('wbs_id', 'in', prelims.ids)])
        for column in ('budget', 'commitment', 'actual', 'certified'):
            self.assertAlmostEqual(sum(section.mapped(column)), sum(analysis.mapped(column)), msg=column)
        report = self.env['jakh.project.control.report'].with_user(self.director).create({'project_id': self.project.id})
        report.action_generate()
        cvr = report.line_ids.filtered(lambda line: line.wbs_id in prelims)
        self.assertAlmostEqual(sum(section.mapped('budget')), sum(cvr.mapped('revised_budget')))
        self.assertAlmostEqual(sum(section.mapped('actual')), sum(cvr.mapped('actual_cost')))
        self.assertAlmostEqual(sum(section.mapped('certified')), sum(cvr.mapped('certified_revenue')))

    def test_export_access_and_reach(self):
        Recovery = self.env['jakh.prelims.recovery'].with_user(self.director)
        rows = Recovery.search([('project_id', '=', self.project.id)])
        action = rows.action_export_xlsx()
        attachment = self.env['ir.attachment'].browse(int(action['url'].split('/')[-1].split('?')[0]))
        self.assertEqual(attachment.create_uid, self.director)
        with ZipFile(io.BytesIO(attachment.raw)) as archive:
            strings = archive.read('xl/sharedStrings.xml').decode()
        labels = (('استرداد الأعمال التمهيدية', 'المستخلص ناقص التكلفة', 'الإجمالي')
                  if self.env.lang == 'ar_001' else ('Preliminaries recovery', 'Certified less cost', 'Total'))
        for text in (*labels, 'Site establishment', 'Management and staff'):
            self.assertIn(text, strings)
        self.assertEqual(attachment.name, 'JAKH-preliminaries-recovery-%s.xlsx' % fields.Date.context_today(Recovery))
        # Amounts are financial data: the plant team does not read the report.
        with self.assertRaises(AccessError):
            self.env['jakh.prelims.recovery'].with_user(self.plant).search([])
        self.assertEqual(Recovery._fields['actual'].groups, 'jakh_core.group_financial')
        # Under Reports › Project cost & forecast; quantity surveyors (without the Reports area), project managers, Finance and
        # Directors find it in their hub, the plant team does not.
        menu = self.env.ref('jakh_operations.menu_prelims_recovery')
        self.assertEqual(menu.parent_id, self.env.ref('jakh_core.menu_reports_cost'))
        for code in ('quantity_surveyor', 'project_manager', 'project_accountant', 'director'):
            person = self.person(code, 'qa.prelims.hub.' + code)
            with self.subTest(designation=code):
                shown = {entry['code']: entry for section in self.env['jakh.report.catalogue'].with_user(person).get_catalogue()
                         for entry in section['entries']}
                self.assertIn('M03', shown)
                self.assertEqual(shown['M03']['where'].split(' › ')[-1], ('استرداد الأعمال التمهيدية' if self.env.lang == 'ar_001' else 'Preliminaries recovery'))
        plant = self.person('plant_manager', 'qa.prelims.hub.plant')
        self.assertNotIn('M03', {entry['code'] for section in self.env['jakh.report.catalogue'].with_user(plant).get_catalogue()
                                 for entry in section['entries']})
