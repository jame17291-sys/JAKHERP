"""Exports and history of the month end (plan R3, 1 November 2026; critique 60): the CVR and the month-end
cost history open as XLSX and company-branded PDF with the CVR's totals; each snapshot records its cost by
cost type in its own table, its WIP schedule and its earned value, all locked with its approval, while the
months approved before keep their lines and start the trend; the month-end project pack attaches one
XLSX and one PDF to the approved snapshot; and the new reports reach the people they are for.
Fresh synthetic database only."""
import io
from datetime import date, timedelta
from zipfile import ZipFile

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN
from ..models.cost_snapshot import month_end
from ..models.pdf_renderer import _chromium_binary
from ..models.reporting_workflow import _totals

SEPTEMBER, OCTOBER = date(2026, 9, 30), date(2026, 10, 31)


@tagged('post_install', '-at_install', 'jakh')
class TestMonthEnd(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.monthend.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.planner = user('planner', 'jakh_core.group_planner')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.procurement = user('procurement', 'jakh_core.group_procurement')
        cls.estimator = user('estimator', 'jakh_core.group_estimator')

        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': 'QA month end ' + kind, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        receivable, income = account('QME901', 'asset_receivable', True), account('QME902', 'income')
        sales = cls.env['account.journal'].create({'name': 'QA month end sales', 'code': 'QMES', 'type': 'sale',
                                                   'company_id': cls.company.id, 'default_account_id': income.id})
        client = cls.env['res.partner'].create({'name': 'QA month end client', 'property_account_receivable_id': receivable.id})
        cls.supplier = cls.env['res.partner'].create({'name': 'QA month end concrete supplier'})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA month end tower', 'company_id': cls.company.id, 'user_id': cls.pm.id, 'privacy_visibility': 'employees'})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        # The frame's 7,000 is broken down in part: 3,000 has no cost type. Site set-up is a preliminaries line.
        cls.frame = Wbs.create({'name': 'Frame', 'code': 'QME-01', 'project_id': cls.project.id, 'budget_amount': 7000,
                                'budget_line_ids': [Command.create({'name': 'Concrete', 'cost_type': 'material', 'amount': 4000})]})
        cls.prelims = Wbs.create({'name': 'Site set-up', 'code': 'QME-02', 'project_id': cls.project.id, 'budget_amount': 2000,
                                  'jakh_is_prelims': True, 'prelims_charge_type': 'time_related'})
        (cls.frame | cls.prelims).action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.director).create({
            'name': 'QA month end contract', 'project_id': cls.project.id, 'partner_id': client.id, 'journal_id': sales.id,
            'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'QME-BOQ', 'name': 'Frame works', 'wbs_id': cls.frame.id, 'quantity': 10,
                                         'unit_price': 1200, 'uom_id': cls.env.ref('uom.product_uom_unit').id,
                                         'source_line_uuid': 'qa-month-end-01', 'original_budget_total': 7000,
                                         'original_cost_total': 7000, 'original_direct_unit_cost': 700})]})
        cls.contract.action_activate()
        cls.Snapshot = cls.env['jakh.cost.snapshot']

    def fact(self, kind, amount, key, day, cost_type=False, wbs=None, partner=False):
        wbs = wbs or self.frame
        return self.env['jakh.project.control.entry'].with_user(self.director)._record(
            name='QA month end ' + key, company=self.company, project=self.project, wbs=wbs, entry_type=kind, amount=amount,
            source_model=wbs._name, source_id=wbs.id, source_key='qa-month-end:' + key, entry_date=day, cost_type=cost_type,
            partner=partner)

    def september(self):
        """September: a labour budget revision, a concrete order, cost, certification, billing and accepted progress."""
        self.fact('budget_revision', 1000, 'revision', date(2026, 9, 5), 'labour')
        self.fact('commitment', 3000, 'order', date(2026, 9, 10), 'material', partner=self.supplier)
        self.fact('actual_cost', 2500, 'september-cost', date(2026, 9, 20), 'material', partner=self.supplier)
        self.fact('certified_revenue', 2400, 'september-certified', date(2026, 9, 25))
        self.fact('billed_revenue', 2000, 'september-billed', date(2026, 9, 28))
        self.fact('actual_cost', 300, 'prelims-cost', date(2026, 9, 21), 'preliminaries', wbs=self.prelims)
        self.fact('certified_revenue', 200, 'prelims-certified', date(2026, 9, 25), wbs=self.prelims)
        status = self.env['jakh.project.schedule.progress'].with_user(self.director).create({
            'project_id': self.project.id, 'wbs_id': self.frame.id, 'source_system': 'verified', 'external_id': 'QME-progress-09',
            'source_reference': 'QA September measurement', 'as_of_date': SEPTEMBER, 'planned_value': 3000, 'earned_value': 2500,
            'progress_percent': 30})
        status.action_submit(); status.action_accept()
        snapshot = self.Snapshot.with_user(self.finance)._take(self.project, date(2026, 9, 15))
        self.assertEqual(snapshot.period, SEPTEMBER)
        return snapshot

    def october(self):
        self.fact('actual_cost', 2200, 'october-cost', date(2026, 10, 12), 'labour')
        self.fact('billed_revenue', 5000, 'october-billed', date(2026, 10, 30))
        return self.Snapshot.with_user(self.finance)._take(self.project, OCTOBER)

    def sheets(self, content):
        with ZipFile(io.BytesIO(bytes(content))) as archive:
            workbook = archive.read('xl/workbook.xml').decode()
            sheets = {name: archive.read(name).decode() for name in archive.namelist() if name.startswith('xl/worksheets/sheet')}
            strings = archive.read('xl/sharedStrings.xml').decode() if 'xl/sharedStrings.xml' in archive.namelist() else ''
            images = [name for name in archive.namelist() if name.startswith('xl/media/image')]
        return workbook, sheets, strings, images

    def _history_titles(self):
        if self.env.lang == 'ar_001':
            return ['سجل التكلفة في نهاية الشهر', 'حسب نوع التكلفة', 'جدول الأعمال قيد التنفيذ', 'القيمة المكتسبة']
        return ['Month-end cost history', 'By cost type', 'WIP schedule', 'Earned value']

    def _expected_label(self, english, arabic):
        return arabic if self.env.lang == 'ar_001' else english

    def html(self, report, records, user=None, lang='en_US'):
        content, _format = self.env['ir.actions.report'].with_user(user or self.finance).with_context(lang=lang)._render_qweb_html(
            report, records.ids)
        return content.decode()

    def person(self, code, login):
        """A user set up through the access wizard with the designation's own workspace."""
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic month-end acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    # ------------------------------------------------------------------ exports

    def test_cvr_exports_open_and_carry_the_cvr_totals(self):
        self.september()
        report = self.env['jakh.project.control.report'].with_user(self.pm).create({'project_id': self.project.id, 'as_of_date': OCTOBER})
        report.action_generate()
        totals = _totals(report._calculation_rows(self.project, OCTOBER))
        self.assertEqual((totals['revised_budget'], totals['commitments'], totals['actual_cost'], totals['billed_revenue']),
                         (10000, 3000, 2800, 2000))
        self.assertEqual(sum(report.line_ids.mapped('revised_budget')), totals['revised_budget'])
        action = report.action_export_xlsx()
        attachment = self.env['ir.attachment'].with_user(self.pm).browse(int(action['url'].split('/')[3].split('?')[0]))
        self.assertEqual((attachment.res_model, attachment.res_id, attachment.public), (report._name, report.id, False))
        workbook, sheets, strings, images = self.sheets(attachment.raw)
        self.assertIn('name="CVR"', workbook)
        cvr = sheets['xl/worksheets/sheet1.xml']
        for amount in (10000, 3000, 2800, 12000, 2000):
            self.assertIn('<v>%s</v>' % amount, cvr, 'The total row carries the CVR totals')
        self.assertIn(self._expected_label('Project total', 'إجمالي المشروع'), strings)
        self.assertTrue(images, 'Company-branded: the company logo heads the first sheet')
        # The PDF carries the report's one name and the same totals, under the reader's own access.
        html = self.html('jakh_operations.report_project_control', report, self.pm)
        self.assertIn('Project cost &amp; forecast (CVR)', html)
        self.assertIn('10,000.00', html)
        self.assertIn('2,800.00', html)
        with self.assertRaises(AccessError):
            self.env['report.jakh_operations.project_control_document'].with_user(self.engineer)._get_report_values(report.ids)
        # Arabic: right to left in the workbook and the page.
        arabic = report.with_context(lang='ar_001')
        attachment = self.env['ir.attachment'].browse(int(arabic.action_export_xlsx()['url'].split('/')[3].split('?')[0]))
        self.assertIn('rightToLeft="1"', self.sheets(attachment.sudo().raw)[1]['xl/worksheets/sheet1.xml'])
        self.assertIn('dir="rtl"', self.html('jakh_operations.report_project_control', report, self.pm, 'ar_001'))
        self.assertEqual(report.action_print_pdf()['type'] in ('ir.actions.report', 'ir.actions.act_url'), True)

    # ------------------------------------------------------------------ history by cost type, WIP and earned value

    def test_snapshots_record_cost_types_wip_and_earned_value_locked_with_approval(self):
        september = self.september()
        self.assertEqual((september.history_detail, september.trend_start), (True, False))
        types = {line.cost_type: line for line in september.type_line_ids}
        self.assertEqual({key: (line.revised, line.committed, line.actual) for key, line in types.items()},
                         {'material': (4000, 3000, 2500), 'labour': (1000, 0, 0), 'preliminaries': (0, 0, 300),
                          'unallocated': (5000, 0, 0)})
        # The cost-type rows reconcile to the CVR and to the snapshot's own WBS lines (critique 30).
        cvr = _totals(self.env['jakh.project.control.report'].with_user(self.pm)._calculation_rows(self.project, SEPTEMBER))
        lines = september.type_line_ids
        self.assertEqual((sum(lines.mapped('revised')), sum(lines.mapped('committed')), sum(lines.mapped('actual')),
                          sum(lines.mapped('certified')), sum(lines.mapped('billed'))),
                         (cvr['revised_budget'], cvr['commitments'], cvr['actual_cost'], cvr['certified_revenue'], cvr['billed_revenue']))
        self.assertEqual((september.revised, september.actual), (10000, 2800))
        # WIP (K10): 2,800 of a 10,000 forecast is 28% complete; 28% of the 12,000 contract is earned; 2,000 billed.
        self.assertEqual((september.contract_value, september.forecast, september.percent_complete, september.earned_revenue,
                          september.billed, september.over_billing, september.under_billing),
                         (12000, 10000, 28, 3360, 2000, 0, 1360))
        self.assertEqual((september.estimated_margin, september.earned_margin, september.revenue_this_period), (2000, 560, 3360))
        # Earned value (C06) from the accepted progress at the month end.
        self.assertEqual((september.planned_value, september.earned_value, round(september.schedule_performance_index, 4),
                          round(september.cost_performance_index, 4)), (3000, 2500, 0.8333, 0.8929))
        september.with_user(self.finance).action_approve()
        frozen = september.line_ids.read(['wbs_id', 'revised', 'committed', 'actual', 'forecast', 'certified', 'actual_movement'])
        # Approval takes the month once more, then locks it.
        frozen_types = september.type_line_ids.read(['cost_type', 'revised', 'committed', 'actual', 'actual_movement'])
        self.assertEqual(len(frozen_types), 4)
        frozen_wip = september.read(['earned_revenue', 'over_billing', 'under_billing', 'planned_value', 'revised'])
        # A commitment dated in September after its approval, and October's cost and billing.
        self.fact('commitment', 400, 'late-commitment', date(2026, 9, 29), 'material', partner=self.supplier)
        october = self.october()
        self.assertEqual((october.previous_id, october.trend_start), (september, False))
        types = {line.cost_type: line for line in october.type_line_ids}
        self.assertEqual((types['material'].committed, types['material'].committed_movement, types['labour'].actual_movement,
                          types['material'].actual_movement), (3400, 400, 2200, 0))
        # Over-billing: 5,000 of 10,000 spent earns 6,000 of the contract against 7,000 billed.
        self.assertEqual((october.percent_complete, october.earned_revenue, october.billed, october.over_billing,
                          october.under_billing, october.revenue_this_period), (50, 6000, 7000, 1000, 0, 2640))
        cvr = _totals(self.env['jakh.project.control.report'].with_user(self.pm)._calculation_rows(self.project, OCTOBER))
        self.assertEqual((sum(october.type_line_ids.mapped('committed')), sum(october.type_line_ids.mapped('actual'))),
                         (cvr['commitments'], cvr['actual_cost']))
        # The approved September is unchanged and stays locked: lines, cost types and WIP.
        self.env.invalidate_all()
        self.assertEqual(september.line_ids.read(['wbs_id', 'revised', 'committed', 'actual', 'forecast', 'certified', 'actual_movement']), frozen)
        self.assertEqual(september.type_line_ids.read(['cost_type', 'revised', 'committed', 'actual', 'actual_movement']), frozen_types)
        self.assertEqual(september.read(['earned_revenue', 'over_billing', 'under_billing', 'planned_value', 'revised']), frozen_wip)
        self.Snapshot.with_user(self.finance)._take(self.project, SEPTEMBER)
        self.assertEqual(september.type_line_ids.read(['cost_type', 'revised', 'committed', 'actual', 'actual_movement']), frozen_types)
        with self.assertRaises(UserError):
            september.with_user(self.finance).action_refresh()
        for operation in (lambda: september.type_line_ids.sudo().write({'actual': 1}), lambda: september.type_line_ids.sudo().unlink(),
                          lambda: october.type_line_ids.write({'actual': 1})):
            with self.assertRaises(AccessError), self.cr.savepoint():
                operation()
        # Earned value and S-curve: three series a month, cumulative.
        curve = self.env['jakh.earned.value'].with_user(self.planner).search([('project_id', '=', self.project.id)])
        self.assertEqual(sorted((row.period, row.series, row.amount) for row in curve),
                         sorted([(SEPTEMBER, 'planned', 3000), (SEPTEMBER, 'earned', 2500), (SEPTEMBER, 'actual', 2800),
                                 (OCTOBER, 'planned', 3000), (OCTOBER, 'earned', 2500), (OCTOBER, 'actual', 5000)]))
        with self.assertRaises(AccessError):
            self.env['jakh.earned.value'].with_user(self.engineer).search([])
        # From a month: its project's movement month by month, by WBS line and by cost type.
        self.assertEqual(september.action_open_type_movement()['domain'], [('project_id', '=', self.project.id)])
        self.assertEqual(september.action_open_wbs_movement()['res_model'], 'jakh.cost.snapshot.line')
        # WIP schedule: the selected months as one XLSX and one PDF, one company at a time.
        months = september | october
        action = months.with_user(self.finance).action_export_wip_xlsx()
        workbook, sheets, strings, _images = self.sheets(self.env['ir.attachment'].with_user(self.finance).browse(
            int(action['url'].split('/')[3].split('?')[0])).raw)
        self.assertIn(self._expected_label('WIP schedule', 'جدول الأعمال قيد التنفيذ'), workbook)
        for amount in (3360, 6000, 1360, 1000, 2640):
            self.assertIn('<v>%s</v>' % amount, sheets['xl/worksheets/sheet1.xml'])
        # Amounts to date of one project's two months are not two contracts: only the revenue earned in each month adds up.
        for amount in (9360, 24000, 9000):
            self.assertNotIn('<v>%s</v>' % amount, sheets['xl/worksheets/sheet1.xml'])
        total = months.with_user(self.finance).sorted('period')._jakh_wip_section()['total']
        self.assertEqual((total['project'], total['revenue_this_period'], total['contract_value'], total['earned_revenue'],
                          total['over_billing']), (self._expected_label('Earned in these months', 'المكتسب في هذه الأشهر'), 6000, False, False, False))
        self.assertIn(self._expected_label('Earned in these months', 'المكتسب في هذه الأشهر'), strings)
        html = self.html('jakh_operations.report_wip_schedule', months)
        self.assertIn('WIP schedule', html)
        self.assertIn('6,000.00', html)
        self.assertIn('QA month end tower', html)

    def test_the_trend_starts_after_months_approved_without_cost_types(self):
        september = self.september()
        september.with_user(self.finance).action_approve()
        # As approved before this release: no cost types, WIP or earned value. Nothing is backfilled.
        self.cr.execute('DELETE FROM jakh_cost_snapshot_type WHERE snapshot_id = %s', [september.id])
        self.cr.execute('UPDATE jakh_cost_snapshot SET history_detail = false, earned_revenue = NULL WHERE id = %s', [september.id])
        self.env.invalidate_all()
        lines = september.line_ids.read(['revised', 'actual', 'forecast'])
        october = self.october()
        self.assertTrue(october.trend_start)
        self.assertTrue(october.type_line_ids)
        self.assertFalse(any(october.type_line_ids.mapped('actual_movement') + october.type_line_ids.mapped('committed_movement')),
                         'The first month by cost type has no movement of its own')
        self.assertEqual((october.earned_revenue, october.revenue_this_period), (6000, 0))
        # Its WBS lines still compare with September's, which keep their values.
        self.assertEqual(sum(october.line_ids.mapped('actual_movement')), 2200)
        self.assertEqual(september.line_ids.read(['revised', 'actual', 'forecast']), lines)
        self.assertFalse(september.type_line_ids)
        self.assertEqual(set(self.env['jakh.earned.value'].search([('project_id', '=', self.project.id)]).mapped('period')), {OCTOBER})
        # The month-end cost history of September exports its WBS lines only.
        sections = september.with_user(self.finance)._jakh_history_payload()['sections']
        self.assertEqual([section['title'] for section in sections], [self._expected_label('Month-end cost history', 'سجل التكلفة في نهاية الشهر')])

    def test_month_end_cost_history_exports(self):
        september = self.september()
        payload = september.with_user(self.pm)._jakh_history_payload()
        self.assertEqual([section['title'] for section in payload['sections']],
                         self._history_titles())
        action = september.with_user(self.pm).action_export_xlsx()
        attachment = self.env['ir.attachment'].with_user(self.pm).browse(int(action['url'].split('/')[3].split('?')[0]))
        # A one-off file for the person exporting, not one more attachment of the snapshot.
        self.assertEqual((attachment.res_model, attachment.res_id), (september._name, 0))
        self.assertFalse(self.env['ir.attachment'].with_user(self.finance).search([('id', '=', attachment.id)]))
        workbook, sheets, strings, _images = self.sheets(attachment.raw)
        for name in self._history_titles():
            self.assertIn('name="%s"' % name, workbook)
        self.assertIn('<v>10000</v>', sheets['xl/worksheets/sheet1.xml'], 'The revised budget total of the month')
        self.assertIn('<v>3360</v>', sheets['xl/worksheets/sheet3.xml'], 'Revenue earned')
        html = self.html('jakh_operations.report_cost_snapshot', september, self.pm)
        for text in ('Month-end cost history', 'By cost type', 'Under-billing', '3,360.00', '10,000.00'):
            self.assertIn(text, html)
        self.assertEqual(september.with_user(self.pm).action_print_pdf()['type'] in ('ir.actions.report', 'ir.actions.act_url'), True)
        with self.assertRaises(AccessError):
            september.with_user(self.engineer).action_export_xlsx()

    # ------------------------------------------------------------------ month-end pack

    def test_the_month_end_pack_attaches_to_the_approved_snapshot(self):
        september = self.september()
        Variation = self.env['jakh.project.variation'].with_user(self.director)
        unit = self.env.ref('uom.product_uom_unit').id
        Variation.create({'name': 'QA extra columns', 'project_id': self.project.id, 'wbs_id': self.frame.id, 'date': date(2026, 9, 12),
                          'description': 'Two more columns', 'quantity': 2, 'unit_price': 450, 'uom_id': unit})
        Variation.create({'name': 'QA lintel omitted', 'project_id': self.project.id, 'wbs_id': self.frame.id, 'date': date(2026, 9, 14),
                          'description': 'One lintel omitted', 'effect': 'omission', 'quantity': 1, 'unit_price': 450, 'uom_id': unit})
        wizard = self.env['jakh.month.end.pack'].with_user(self.pm).create({'project_id': self.project.id, 'period': date(2026, 9, 3)})
        self.assertFalse(wizard.snapshot_id)
        with self.assertRaises(UserError):
            wizard.action_prepare()
        with self.assertRaises(UserError):
            september.with_user(self.finance).action_prepare_pack()
        september.with_user(self.finance).action_approve()
        # A commitment dated in September and recorded after its approval: the live CVR has it, the locked month does not.
        self.fact('commitment', 400, 'late-commitment', date(2026, 9, 29), 'material', partner=self.supplier)
        live = _totals(self.env['jakh.project.control.report'].with_user(self.pm)._calculation_rows(self.project, SEPTEMBER))
        self.assertEqual((live['commitments'], september.committed), (3400, 3000))
        wizard.invalidate_recordset()
        self.assertEqual(wizard.snapshot_id, september)
        if _chromium_binary():
            wizard = wizard.with_context(force_report_rendering=True)
        wizard.action_prepare()
        pack_xlsx, pack_pdf = september.pack_xlsx_id, september.pack_pdf_id
        self.assertEqual((pack_xlsx.res_model, pack_xlsx.res_id, pack_xlsx.res_field, pack_pdf.res_model, pack_pdf.res_id, pack_pdf.res_field),
                         (september._name, september.id, 'pack_xlsx_id', september._name, september.id, 'pack_pdf_id'))
        self.assertEqual((september.pack_prepared_by, september.state), (self.pm, 'approved'))
        workbook, sheets, strings, images = self.sheets(pack_xlsx.with_user(self.finance).raw)
        for name in ('CVR', *self._history_titles(),
                     self._expected_label('Commitments by supplier', 'الالتزامات حسب المورد'),
                     self._expected_label('Variations', 'التغييرات'),
                     self._expected_label('Project cash flow', 'التدفق النقدي للمشروع'),
                     self._expected_label('Preliminaries recovery', 'استرداد الأعمال التمهيدية')):
            self.assertIn('name="%s"' % name, workbook)
        self.assertIn('<v>10000</v>', sheets['xl/worksheets/sheet1.xml'], 'The CVR total at the month end')
        self.assertIn('<v>3000</v>', sheets['xl/worksheets/sheet1.xml'], 'Commitments as approved')
        for name, sheet in sheets.items():
            self.assertNotIn('<v>3400</v>', sheet, 'Every sheet reports the month as approved: %s' % name)
        self.assertIn('QA month end concrete supplier', strings)
        self.assertIn('QA extra columns', strings)
        self.assertIn(self._expected_label('As recorded when the month was approved', 'كما سُجّل عند اعتماد الشهر'), strings)
        self.assertTrue(images)
        # The PDF: a real one where the approved browser is installed; native tests otherwise render its HTML.
        document = bytes(pack_pdf.with_user(self.finance).raw)
        if _chromium_binary():
            self.assertTrue(document.startswith(b'%PDF-') and pack_pdf.name.endswith('.pdf'))
        else:
            self.assertIn(self._expected_label('Month-end project pack', 'حزمة المشروع لنهاية الشهر').encode(), document)
            self.assertIn(self._expected_label('Preliminaries recovery', 'استرداد الأعمال التمهيدية').encode(), document)
        payload = september.with_user(self.finance)._jakh_pack_payload()
        sections = {section['title']: section for section in payload['sections']}
        cvr = sections[self._expected_label('Project cost & forecast (CVR)', 'تكلفة المشروع وتوقعاته (CVR)')]
        self.assertEqual((cvr['total']['commitments'], cvr['total']['actual_cost'], cvr['total']['revised_budget']),
                         (september.committed, september.actual, september.revised))
        self.assertEqual([(row['supplier'], row['committed'], row['actual']) for row in sections[self._expected_label('Commitments by supplier', 'الالتزامات حسب المورد')]['rows']],
                         [('QA month end concrete supplier', 3000, 2500), (self._expected_label('No supplier', 'بلا مورد'), 0, 300)])
        self.assertEqual([(row['wbs'], row['actual_cost'], row['certified_revenue'], row['balance'])
                          for row in sections[self._expected_label('Preliminaries recovery', 'استرداد الأعمال التمهيدية')]['rows']], [(self.prelims.display_name, 300, 200, -100)])
        # The register keeps its sign: an omission is negative, as stored and as the note says.
        self.assertEqual([(row['name'], row['amount']) for row in sections[self._expected_label('Variations', 'التغييرات')]['rows']],
                         [('QA extra columns', 900), ('QA lintel omitted', -450)])
        # Six months of cash: the pack's month and the five after it.
        self.assertEqual([row['period'] for row in sections[self._expected_label('Project cash flow', 'التدفق النقدي للمشروع')]['rows']],
                         ['2026-09', '2026-10', '2026-11', '2026-12', '2027-01', '2027-02'])
        self.assertTrue(self.env['jakh.audit.event'].search([('operation', '=', 'cost_snapshot.pack_prepared'),
                                                             ('resource_id', '=', september.id), ('actor_id', '=', self.pm.id)]))
        self.assertEqual(september.with_user(self.finance).action_download_pack_xlsx()['url'], '/web/content/%s?download=true' % pack_xlsx.id)
        # Only the pack's roles and auditors read its files. The snapshot's other readers (people with financial data
        # whose role opens neither the CVR, the variations nor the cash forecasts) neither list nor download them.
        auditor = self.person('auditor', 'qa.monthend.auditor')
        for user in (self.finance, self.director, auditor):
            with self.subTest(reader=user.login):
                (pack_xlsx | pack_pdf).with_user(user).check_access('read')
        self.assertEqual(september.with_user(auditor).action_download_pack_pdf()['url'], '/web/content/%s?download=true' % pack_pdf.id)
        for user in (self.planner, self.estimator, self.procurement):
            with self.subTest(outsider=user.login):
                Attachment = self.env['ir.attachment'].with_user(user)
                self.assertFalse(Attachment.search([('res_model', '=', september._name), ('res_id', '=', september.id)]))
                self.assertFalse(Attachment.search([('id', 'in', (pack_xlsx | pack_pdf).ids)]))
                with self.assertRaises(AccessError):
                    pack_xlsx.with_user(user).check_access('read')
                with self.assertRaises(AccessError):
                    september.with_user(user).action_download_pack_pdf()
        for user in (self.planner, self.estimator):
            self.assertTrue(september.with_user(user).has_access('read'), 'They read the month itself')
        # A second pack keeps the first with the snapshot, as restricted, and links the latest.
        september.with_user(self.director).action_prepare_pack()
        self.assertNotEqual(september.pack_xlsx_id, pack_xlsx)
        self.assertEqual(self.env['ir.attachment'].search_count([('res_model', '=', september._name), ('res_id', '=', september.id),
                                                                 ('res_field', 'in', ('pack_xlsx_id', 'pack_pdf_id'))]), 4)
        # Only the pack's roles prepare it, and only from the snapshot they may read.
        for user in (self.planner, self.engineer):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                september.with_user(user).action_prepare_pack()
        # A member of Finance whose business records are read-only prepares nothing, even through the server.
        reader = new_test_user(self.env, login='qa.monthend.readonly', groups='jakh_core.group_finance', company_id=self.company.id,
                               company_ids=[Command.set(self.company.ids)],
                               context={'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True})
        reader.with_context(_jakh_access_apply=_APPLY_TOKEN).write({'jakh_access_managed': True, 'jakh_access_readonly': True})
        latest = september.pack_xlsx_id
        with self.assertRaisesRegex(AccessError, ('للقراءة فقط' if self.env.lang == 'ar_001' else 'read-only')), self.cr.savepoint():
            september.with_user(reader).action_prepare_pack()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.month.end.pack'].with_user(reader).create({'project_id': self.project.id, 'period': SEPTEMBER})
        self.assertEqual(september.pack_xlsx_id, latest)

    def test_the_wip_schedule_reconciles_to_the_cvr(self):
        """K10 takes the CVR's forecast final cost and forecast margin, while the snapshot's WBS lines keep their own
        forecast at completion. Amounts to date add up across projects at one month end; the WIP list and pivot add up
        only the revenue earned in each month."""
        self.september()
        # Site set-up spends 2,300 of its 2,000 budget with no approved forecast: the CVR's forecast never stays below
        # what was spent (finding 7, 18 December 2026 demo test), so it forecasts the 2,300 spent.
        self.fact('actual_cost', 2000, 'prelims-overrun', date(2026, 9, 22), 'preliminaries', wbs=self.prelims)
        september = self.Snapshot.with_user(self.finance)._take(self.project, SEPTEMBER)
        cvr = _totals(self.env['jakh.project.control.report'].with_user(self.pm)._calculation_rows(self.project, SEPTEMBER))
        self.assertEqual((cvr['forecast_final_cost'], cvr['forecast_margin'], cvr['actual_cost']), (10300, 1700, 4800))
        self.assertEqual(september.forecast, 10300, 'The WBS lines keep their own forecast at completion')
        # 4,800 of the CVR's 10,300 is 46.60%: 5,592.23 of the 12,000 contract earned; the estimated margin is the CVR's.
        self.assertEqual((september.forecast_final_cost, september.estimated_margin, september.actual, september.percent_complete,
                          september.earned_revenue, september.earned_margin), (10300, 1700, 4800, 46.6, 5592.23, 792.23))
        # One month end across two projects: amounts to date add up.
        annex_project = self.env['project.project'].with_user(self.director).create({
            'name': 'QA month end annex', 'company_id': self.company.id, 'user_id': self.pm.id, 'privacy_visibility': 'employees'})
        annex = self.env['jakh.wbs'].with_user(self.director).create({'name': 'Annex', 'code': 'QME-A1', 'project_id': annex_project.id,
                                                                     'budget_amount': 1000})
        annex.action_release()
        self.env['jakh.project.control.entry'].with_user(self.director)._record(
            name='QA month end annex cost', company=self.company, project=annex_project, wbs=annex, entry_type='actual_cost', amount=500,
            source_model=annex._name, source_id=annex.id, source_key='qa-month-end:annex-cost', entry_date=date(2026, 9, 18),
            cost_type='material')
        annex_september = self.Snapshot.with_user(self.finance)._take(annex_project, SEPTEMBER)
        total = (september | annex_september).with_user(self.finance)._jakh_wip_section()['total']
        self.assertEqual((total['project'], total['contract_value'], total['forecast_final_cost'], total['actual'], total['earned_revenue'],
                          total['revenue_this_period']), (self._expected_label('Total', 'الإجمالي'), 12000, 11300, 5300, 5592.23, 5592.23))
        self.assertIsNone(september.with_user(self.finance)._jakh_wip_section()['total'])
        # On screen the WIP list opens grouped by month end and sums only the revenue earned in the month; so does the pivot.
        def summed(xmlid, attribute, value=None):
            arch = etree.fromstring(self.env.ref(xmlid).arch)
            return [node.get('name') for node in arch.iter('field') if node.get(attribute) and (value is None or node.get(attribute) == value)]
        self.assertEqual(summed('jakh_operations.wip_schedule_list', 'sum'), ['revenue_this_period'])
        self.assertEqual(summed('jakh_operations.wip_schedule_pivot', 'type', 'measure'), ['revenue_this_period'])
        self.assertEqual(summed('jakh_operations.cost_snapshot_list', 'sum'), ['actual_movement', 'forecast_movement'])
        self.assertIn("'search_default_group_period': 1", self.env.ref('jakh_operations.action_wip_schedule').context)

    def test_projects_take_a_month_end_snapshot_from_their_action_menu(self):
        """A project the monthly run missed (its WBS came later) gets last month's snapshot from the projects' Action
        menu: Directors, Finance and project managers only."""
        action = self.env.ref('jakh_operations.action_take_cost_snapshot')
        self.assertEqual((action.binding_model_id.model, action.binding_view_types), ('project.project', 'list,form'))
        self.assertEqual(action.group_ids, self.env.ref('jakh_core.group_manager') | self.env.ref('jakh_core.group_finance')
                         | self.env.ref('jakh_core.group_project_manager'))
        today = fields.Date.context_today(self.Snapshot)
        last_month = date(today.year, today.month, 1) - timedelta(days=1)
        context = {'active_model': 'project.project', 'active_ids': self.project.ids, 'active_id': self.project.id}
        with self.assertRaises(AccessError):
            action.with_user(self.engineer).with_context(context).run()
        result = action.with_user(self.pm).with_context(context).run()
        snapshot = self.Snapshot.search([('project_id', '=', self.project.id), ('period', '=', month_end(last_month))])
        self.assertEqual((len(snapshot), snapshot.state, snapshot.history_detail), (1, 'draft', True))
        self.assertEqual((result['res_model'], result['domain']), (snapshot._name, [('id', 'in', snapshot.ids)]))

    # ------------------------------------------------------------------ menus and catalogue

    def test_the_new_reports_reach_the_people_they_are_for(self):
        self.assertFalse(self.env.ref('jakh_operations.menu_cost_movement', raise_if_not_found=False),
                         'Monthly cost movement merged into Month-end cost history (C05)')
        self.assertTrue(self.env.ref('jakh_operations.action_cost_movement'))
        catalogue = self.env['jakh.report.catalogue'].search([('code', 'in', ('C01', 'C05', 'C06', 'K10'))])
        self.assertEqual(set(catalogue.mapped('status')), {'standard'})
        self.assertEqual({entry.code: entry.exports for entry in catalogue if entry.code in ('C01', 'C05', 'K10')},
                         {'C01': 'xlsx,pdf', 'C05': 'xlsx,pdf', 'K10': 'xlsx,pdf'})
        wip, curve = self.env.ref('jakh_operations.menu_wip_schedule'), self.env.ref('jakh_operations.menu_earned_value')
        expected = {'director': ({'C05', 'C06', 'K10'}, {wip, curve}), 'project_accountant': ({'C05', 'C06', 'K10'}, {wip, curve}),
                    'project_manager': ({'C05', 'C06'}, {curve}), 'planner': ({'C06'}, {curve})}
        for code, (reports, menus) in expected.items():
            with self.subTest(designation=code):
                person = self.person(code, 'qa.monthend.reach.' + code)
                visible = {key for key in self.env['ir.ui.menu'].with_user(person).load_menus(False) if isinstance(key, int)}
                self.assertEqual({menu for menu in (wip, curve) if menu.id in visible}, menus)
                hub = {entry['code'] for section in self.env['jakh.report.catalogue'].with_user(person).get_catalogue()
                       for entry in section['entries']}
                self.assertLessEqual(reports, hub)
                self.assertFalse({'C06', 'K10'} - reports & hub, 'Not listed for people it is not for')
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module'].search([('name', '=', 'jakh_operations')])._update_translations(['ar_001'], overwrite=True)
        for menu in (wip, curve):
            self.assertNotEqual(menu.with_context(lang='ar_001').name, menu.with_context(lang='en_US').name)
