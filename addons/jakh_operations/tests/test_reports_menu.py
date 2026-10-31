"""Reports clean-up (R1, 31 October 2026): a grouped Reports hub, an Analysis card in every area,
one name per report and no lost way in for any designation; fresh synthetic DB only."""
import re

from lxml import etree

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.models.dashboard import ROLE_FAMILIES
from odoo.addons.jakh_core.models.workspace import DEFAULT_WORKSPACES, REPORTS

ARABIC = re.compile('[؀-ۿ]')
# The only set-up screen allowed in Reports (critique 61): what runs when, for the reports there.
SCHEDULES = 'jakh_operations.menu_report_schedules'
# Reports that left the Reports area. A designation that reached them there still reaches them.
MOVED_REPORTS = {
    'jakh_operations.menu_financial_report': 'account.menu_finance_reports',
    'jakh_operations.menu_forecasts': 'jakh_core.menu_wbs',
    'jakh_operations.menu_cash_forecasts': 'jakh_core.menu_wbs',
    'jakh_operations.menu_budget_lines': 'jakh_core.menu_wbs',
    'jakh_operations.menu_project_threshold_alerts': 'jakh_core.menu_construction',
}
# Each area's Analysis sub-menu and a report it holds.
ANALYSIS = {
    'jakh_core.menu_area_projects': ('jakh_operations.menu_projects_analysis', 'jakh_operations.menu_forecast_analysis'),
    'jakh_operations.menu_area_commercial': ('jakh_operations.menu_commercial_analysis', 'jakh_operations.menu_certificate_register'),
    'jakh_core.menu_area_procurement': ('jakh_operations.menu_procurement_analysis', 'jakh_operations.menu_requisition_analysis'),
    'jakh_core.menu_area_stores': ('jakh_operations.menu_stores_analysis', 'jakh_operations.menu_material_request_analysis'),
    'jakh_operations.menu_area_plant': ('jakh_operations.menu_plant_analysis', 'jakh_operations.menu_allocation_analysis'),
    'jakh_core.menu_assurance': ('jakh_assurance.menu_site_analysis', 'jakh_operations.menu_site_diary_analysis'),
    'jakh_operations.menu_area_subcontracts': ('jakh_operations.menu_subcontracts_analysis', 'jakh_operations.menu_service_entry_analysis'),
}
# Models whose data screens showed count-only pivots before (design 3.3, "Analysis views to write").
ANALYSED_MODELS = (
    'jakh.project.variation', 'jakh.project.forecast', 'jakh.project.cash.forecast', 'jakh.project.schedule.progress',
    'jakh.project.actual.feed', 'jakh.subcontract.service.entry', 'jakh.change.event', 'jakh.claim',
    'jakh.payment.certificate', 'jakh.assurance.case', 'jakh.document.revision', 'jakh.resource.assignment',
    'jakh.approval.request', 'jakh.purchase.request', 'jakh.material.request', 'jakh.site.diary',
)


@tagged('post_install', '-at_install', 'jakh')
class TestReportsMenu(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.reports.administrator', groups='base.group_system',
                                          context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.Menu = cls.env['ir.ui.menu'].with_context(active_test=False)

    def ref(self, xmlid):
        return self.env.ref(xmlid, raise_if_not_found=False)

    def xmlid(self, record):
        return record.get_external_id().get(record.id, '')

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)],
            'company_id': self.company.id, 'project_scope': 'company', 'name': login, 'login': login,
            'designation': code, 'lang': 'en_US', 'reason': 'Synthetic reports acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def visible(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {menu['xmlid'] for key, menu in menus.items() if isinstance(key, int)}

    def report_menus(self):
        """Every active menu under Reports and under each area's Analysis sub-menu."""
        roots = self.Menu.browse([self.ref('jakh_core.menu_reports').id] + [
            menu.id for menu in (self.ref(analysis) for analysis, _report in ANALYSIS.values()) if menu])
        return self.Menu.search([('id', 'child_of', roots.ids), ('active', '=', True)])

    def creatable(self, action):
        """True when the action opens a view where a record can be created."""
        Model = self.env[action.res_model]
        if Model._transient:
            return False
        modes = [mode for mode in action.view_mode.split(',') if mode in ('list', 'kanban', 'form')]
        views = Model.get_views([(action.view_id.id if action.view_id.type == mode else False, mode) for mode in modes])['views']
        for mode in modes:
            create = etree.fromstring(views[mode]['arch']).get('create')
            if create not in ('0', 'false', 'False'):
                return True
        return False

    def test_reports_hold_reports_only_grouped_by_section(self):
        reports = self.ref('jakh_core.menu_reports')
        below = self.Menu.search([('id', 'child_of', reports.id), ('id', '!=', reports.id), ('active', '=', True)])
        checked = 0
        for menu in below.filtered('action'):
            xmlid = self.xmlid(menu)
            if xmlid == SCHEDULES or menu.action._name != 'ir.actions.act_window':
                continue
            checked += 1
            with self.subTest(menu=xmlid):
                self.assertFalse(self.creatable(menu.action), 'A data-entry or configuration screen sits under Reports')
        self.assertGreaterEqual(checked, 8)
        # Report screens sit in section sub-menus; only Scheduled reports stands on its own.
        for menu in reports.child_id.filtered(lambda child: child.action and not child.child_id):
            self.assertEqual(self.xmlid(menu), SCHEDULES)
        for xmlid in ('jakh_operations.menu_project_control_report', 'jakh_operations.menu_construction_reports',
                      'jakh_operations.menu_unbilled_reports', 'jakh_operations.menu_cashflow_report',
                      'jakh_operations.menu_control_entries'):
            self.assertIn(self.ref(xmlid).parent_id.parent_id, reports, xmlid)
        for xmlid, parent in MOVED_REPORTS.items():
            if self.ref(parent):
                self.assertEqual(self.ref(xmlid).parent_id, self.ref(parent), xmlid)
        self.assertEqual(self.ref('jakh_operations.menu_cashflow_policies').parent_id, self.ref('account.menu_finance_configuration'))
        dashboards = self.ref('spreadsheet_dashboard.spreadsheet_dashboard_menu_configuration')
        if dashboards:
            self.assertEqual(dashboards.parent_id, self.ref('jakh_core.menu_administration'), 'Dashboard set-up left Reports')

    def test_duplicate_menus_are_gone_and_their_shared_actions_stay(self):
        for xmlid in ('jakh_operations.menu_variation_register', 'jakh_operations.action_variation_register',
                      'jakh_assurance.menu_quality_reports', 'jakh_core.menu_journals', 'jakh_core.action_journals',
                      'jakh_operations.menu_company_cashflow'):
            self.assertFalse(self.ref(xmlid), xmlid)
        # Role centres still open these (critique 58).
        for xmlid in ('jakh_operations.action_company_cashflow', 'jakh_assurance.action_document_turnaround'):
            self.assertTrue(self.ref(xmlid), xmlid)
        progress = self.Menu.search([('action', '=', 'ir.actions.act_window,%d' % self.ref('jakh_operations.action_schedule_progress').id)])
        self.assertEqual(progress, self.ref('jakh_operations.menu_schedule_progress'))
        self.assertEqual(progress.parent_id, self.ref('jakh_operations.menu_schedule'))
        self.assertEqual(progress.with_context(lang='en_US').name, 'Schedule progress')
        # Directors and project managers reach the register through Site resources (critique 5).
        self.assertTrue(self.ref('jakh_operations.menu_site_resources').active)

    def test_every_area_shows_an_analysis_card_with_real_views(self):
        director = self.person('director', 'qa.reports.director')
        visible = self.visible(director)
        for area, (analysis, report) in ANALYSIS.items():
            with self.subTest(area=area):
                menu = self.ref(analysis)
                self.assertEqual(menu.parent_id, self.ref(area))
                self.assertFalse(menu.action, 'A sub-menu: the area page shows it as a card of links')
                self.assertEqual(self.ref(report).parent_id, menu)
                self.assertIn(analysis, visible)
                self.assertIn(report, visible)
                self.assertIn(self.ref(report).action.view_mode.split(',')[0], ('pivot', 'graph'), 'Analysis first')
        for model in ANALYSED_MODELS:
            with self.subTest(model=model):
                views = self.env[model].get_views([(False, 'pivot'), (False, 'graph')])['views']
                self.assertTrue(views['pivot']['id'] and views['graph']['id'], 'Written views, not the count-only default')

    def test_report_and_analysis_menus_have_arabic_names(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module'].search([('name', '=like', 'jakh_%'), ('state', '=', 'installed')]
                                            )._update_translations(['ar_001'], overwrite=True)
        renamed = ('spreadsheet_dashboard.spreadsheet_dashboard_menu_root', 'spreadsheet_dashboard.spreadsheet_dashboard_menu_configuration')
        menus = self.report_menus() | self.Menu.browse([menu.id for menu in map(self.ref, (*MOVED_REPORTS, *renamed)) if menu])
        checked = 0
        for menu in menus:
            xmlid = self.xmlid(menu)
            if not (xmlid.startswith('jakh_') or xmlid in renamed):
                continue  # native menus keep their own catalogs
            checked += 1
            with self.subTest(menu=xmlid):
                english, arabic = menu.with_context(lang='en_US').name, menu.with_context(lang='ar_001').name
                self.assertRegex(arabic, ARABIC, english)
                self.assertNotEqual(arabic, english)
        self.assertGreaterEqual(checked, 25)

    def test_role_centre_shortcuts_use_the_menu_names(self):
        """One name per report: a shortcut to a JAKH screen reads exactly like its menu, in both languages."""
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module'].search([('name', '=like', 'jakh_%'), ('state', '=', 'installed')]
                                            )._update_translations(['ar_001'], overwrite=True)
        checked = 0
        for preset in self.env['jakh.access.preset'].search([('available', '=', True), ('code', 'in', list(ROLE_FAMILIES))]):
            user = self.person(preset.code, 'qa.reports.centre.' + preset.code)
            Dashboard = self.env['jakh.dashboard'].with_user(user)
            english = (Dashboard.with_context(lang='en_US').get_role_centre('month') or {}).get('reports', [])
            arabic = (Dashboard.with_context(lang='ar_001').get_role_centre('month') or {}).get('reports', [])
            self.assertEqual([row['action'] for row in english], [row['action'] for row in arabic])
            for row_en, row_ar in zip(english, arabic):
                action = self.ref(row_en['action'])
                menus = self.Menu.search([('action', '=', '%s,%d' % (action._name, action.id)), ('active', '=', True)])
                menus = menus.filtered(lambda menu: self.xmlid(menu).startswith('jakh_'))
                if not menus:
                    continue  # a native screen, or a variant without a menu of its own (company cash flow)
                checked += 1
                with self.subTest(designation=preset.code, shortcut=row_en['label']):
                    self.assertIn(row_en['label'], menus.with_context(lang='en_US').mapped('name'))
                    self.assertIn(row_ar['label'], menus.with_context(lang='ar_001').mapped('name'))
        self.assertGreaterEqual(checked, 25)

    def test_every_designation_still_reaches_its_reports(self):
        reports = self.ref('jakh_core.menu_reports')
        checked, users = 0, {}
        for preset in self.env['jakh.access.preset'].search([('available', '=', True)]):
            code = preset.code
            user = users[code] = self.person(code, 'qa.reports.reach.' + code)
            allowed = self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()
            visible = self.visible(user)
            workspace = DEFAULT_WORKSPACES.get(code)
            had_reports = workspace is None or REPORTS in workspace
            for xmlid in MOVED_REPORTS:
                menu = self.ref(xmlid)
                if had_reports and menu.id in allowed:
                    checked += 1
                    with self.subTest(designation=code, menu=xmlid):
                        self.assertIn(xmlid, visible, 'A report this designation reached in Reports is out of reach')
            if had_reports:
                for menu in self.Menu.search([('id', 'child_of', reports.id), ('action', '!=', False)]):
                    if menu.id in allowed:
                        with self.subTest(designation=code, menu=self.xmlid(menu)):
                            self.assertIn(self.xmlid(menu), visible)
        self.assertTrue(checked)
        # Each area's analysis reaches the people who work in it.
        for code, xmlid in (('quantity_surveyor', 'jakh_operations.menu_certificate_register'),
                            ('procurement', 'jakh_operations.menu_requisition_analysis'),
                            ('storekeeper', 'jakh_operations.menu_material_request_analysis'),
                            ('plant_manager', 'jakh_operations.menu_allocation_analysis'),
                            ('subcontractor_manager', 'jakh_operations.menu_service_entry_analysis'),
                            ('quality_hse', 'jakh_assurance.menu_document_reports'),
                            ('document_controller', 'jakh_assurance.menu_document_reports'),
                            ('project_accountant', 'jakh_operations.menu_forecast_analysis'),
                            ('planner', 'jakh_operations.menu_allocation_analysis')):
            if code in users:
                with self.subTest(designation=code, menu=xmlid):
                    self.assertIn(xmlid, self.visible(users[code]))
