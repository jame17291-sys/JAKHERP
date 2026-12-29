"""Report catalogue, Reports hub and report datasets (R2, 31 October 2026); fresh synthetic DB only.

The hub lists each person only the reports they may open from their own workspace, never one not
built yet. The cost analysis adds up to the CVR's revised budget and the ledger's facts, the
portfolio summary to the dashboard's figures, and the ledger-to-accounts reconciliation flags cost
posted to a project account that project control does not have."""
import ast
import importlib.util
from collections import Counter
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.service.model import call_kw
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.models.workspace import DEFAULT_WORKSPACES, REPORTS

# The 87 report entries plus six construction dashboards of the plan (design 3.4 with critique 57's statuses, plus F05, Z08 and Z09),
# and the Procurement dashboard D7 (R45).
CODES = ('D1 D2 D3 D4 D5 D6 D7 E01 E02 E03 E04 C01 C02 C03 C04 C05 C06 C07 C08 C09 C10 C11 K01 K02 K03 K04 K05 K06 K07 K08 K09 K10 '
         'F01 F02 F03 F04 F05 P01 P02 P03 P04 P05 P06 S01 S02 S03 S04 S05 S06 Q01 Q02 Q03 Q04 Q05 Q06 Q07 Q08 Q09 Q10 '
         'Q11 Q12 Q13 Q14 M01 M02 M03 M04 U01 U02 U03 U04 H01 H02 H03 H04 H05 H06 L01 L02 L03 L04 L05 L06 T01 T02 T03 T04 '
         'Z01 Z02 Z03 Z04 Z05 Z06 Z07 Z08 Z09').split()
PLAN = {'keep': 4, 'improve': 8, 'move': 1, 'merge': 5, 'link': 31, 'build': 37, 'later': 10}


@tagged('post_install', '-at_install', 'jakh')
class TestReportCatalogue(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.catalogue.administrator', groups='base.group_system',
                                          context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.manager = new_test_user(cls.env, login='qa.catalogue.manager', groups='jakh_core.group_manager',
                                    context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        Project = cls.env['project.project'].with_user(cls.manager)
        cls.tower = Project.create({'name': 'QA catalogue tower', 'company_id': cls.company.id, 'user_id': cls.manager.id})
        cls.villa = Project.create({'name': 'QA catalogue villa', 'company_id': cls.company.id, 'user_id': cls.manager.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.manager)
        cls.frame = Wbs.create({'name': 'Frame', 'code': 'QRC-01', 'project_id': cls.tower.id, 'budget_amount': 1000})
        cls.finishes = Wbs.create({'name': 'Finishes', 'code': 'QRC-02', 'project_id': cls.tower.id, 'budget_amount': 500})
        cls.villa_works = Wbs.create({'name': 'Villa works', 'code': 'QRC-V1', 'project_id': cls.villa.id, 'budget_amount': 300})
        # The frame's budget is broken down in part: 100 of its 1,000 has no cost type yet.
        cls.env['jakh.wbs.budget.line'].with_user(cls.manager).create([
            {'wbs_id': cls.frame.id, 'cost_type': 'material', 'name': 'Concrete and rebar', 'amount': 600},
            {'wbs_id': cls.frame.id, 'cost_type': 'labour', 'name': 'Frame gangs', 'amount': 300}])
        (cls.frame | cls.finishes | cls.villa_works).action_release()
        Entry = cls.env['jakh.project.control.entry'].with_user(cls.manager)

        def fact(key, wbs, entry_type, amount, cost_type, **values):
            values.setdefault('source_model', wbs.project_id._name)
            values.setdefault('source_id', wbs.project_id.id)
            return Entry._record(name='QA ' + key, company=cls.company, project=wbs.project_id, wbs=wbs, entry_type=entry_type,
                                 amount=amount, source_key='qa-catalogue:' + key, cost_type=cost_type, **values)
        # A budget revision without a cost type and one with, costs of each kind, and revenue.
        fact('revision-untyped', cls.frame, 'budget_revision', 250, False)
        fact('revision-labour', cls.frame, 'budget_revision', 50, 'labour')
        fact('commitment', cls.frame, 'commitment', 400, 'material')
        fact('receipt', cls.frame, 'receipt', 120, 'material')
        fact('actual', cls.frame, 'actual_cost', 150, 'material')
        fact('certified', cls.frame, 'certified_revenue', 900, False)
        fact('untyped-commitment', cls.finishes, 'commitment', 70, False)
        # An overhead share recorded before facts carried their cost source: the source document
        # names it, so the view derives "overhead" (the ledger itself is never rewritten).
        cls.overhead = fact('overhead', cls.finishes, 'actual_cost', 80, 'other', source_model='jakh.cost.allocation.line',
                            source_id=2147480000)
        fact('villa-actual', cls.villa_works, 'actual_cost', 30, 'material')
        cls.Analysis = cls.env['jakh.project.cost.analysis']

    def ref(self, xmlid):
        return self.env.ref(xmlid, raise_if_not_found=False)

    def person(self, code, login, projects=None):
        """A user set up through the access wizard; with ``projects``, limited to those projects."""
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        scope = {'project_scope': 'assigned', 'project_ids': [Command.set(projects.ids)]} if projects else {'project_scope': 'company'}
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)],
            'company_id': self.company.id, 'name': login, 'login': login, **scope,
            'designation': code, 'lang': 'en_US', 'reason': 'Synthetic report catalogue acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def hub(self, user, lang='en_US'):
        """The Reports hub's entries for ``user``, by code."""
        sections = self.env['jakh.report.catalogue'].with_user(user).with_context(lang=lang).get_catalogue()
        return {entry['code']: entry for section in sections for entry in section['entries']}

    def visible(self, user):
        return {key for key in self.env['ir.ui.menu'].with_user(user).load_menus(False) if isinstance(key, int)}

    # ------------------------------------------------------------------ catalogue

    def test_catalogue_lists_every_report_of_the_plan(self):
        entries = self.env['jakh.report.catalogue'].search([])
        extra = ['Q15', 'Q16'] + (['Z10'] if 'jakh.health.run' in self.env else [])
        if 'jakh.fabrication.release' in self.env:  # The optional fabrication workshop brings its own reports.
            extra += ['W01', 'W02', 'W03', 'W04', 'W05', 'W06', 'W07', 'W08']
        self.assertEqual(sorted(entries.mapped('code')), sorted(CODES + extra))
        self.assertEqual(Counter(entries.mapped('plan_status')), Counter(PLAN) + Counter(build=len(extra)))
        # Reports not built yet are listed for the plan only (critique 62).
        later = entries.filtered(lambda entry: entry.status == 'later')
        self.assertLessEqual(entries.filtered(lambda entry: entry.plan_status == 'later'), later)
        self.assertFalse(later.filtered('home_menu_id') or later.filtered('action_ref'), 'A report not built yet links nowhere')
        self.assertEqual(self.ref('jakh_core.action_area_reports').tag, 'jakh_report_hub')
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module'].search([('name', '=like', 'jakh_%'), ('state', '=', 'installed')]
                                            )._update_translations(['ar_001'], overwrite=True)
        checked = 0
        for entry in entries - later:
            with self.subTest(code=entry.code):
                action = entry._jakh_action()
                if not action:
                    # A soft integration whose module is not installed yet (My Dashboard, board).
                    self.assertTrue(entry.action_ref and entry.native, 'A dead link in the catalogue')
                    self.assertFalse(self.env['ir.module.module'].search([('name', '=', entry.action_ref.split('.')[0]),
                                                                          ('state', '=', 'installed')]))
                    continue
                menu = entry._jakh_home_menu(action)
                self.assertTrue(menu, 'Every available report says where it lives')
                self.assertEqual(menu.action, action)
                # A report opens a screen to read, never a dialog that enters or posts data.
                if action._name == 'ir.actions.act_window':
                    self.assertNotEqual(action.target, 'new', 'A data-entry dialog catalogued as a report')
                self.assertTrue(entry.purpose and entry.audience)
                xmlid = menu.get_external_id()[menu.id]
                if xmlid.startswith('jakh_'):
                    # One name per report: the hub reads exactly like the menu, in both languages.
                    checked += 1
                    for lang in ('en_US', 'ar_001'):
                        self.assertEqual(entry.with_context(lang=lang).name, menu.with_context(lang=lang).name, lang)
                self.assertNotEqual(entry.with_context(lang='ar_001').purpose, entry.with_context(lang='en_US').purpose)
        self.assertGreaterEqual(checked, 35)

    def test_hub_shows_each_designation_its_own_reports(self):
        later = set(self.env['jakh.report.catalogue'].search([('status', '=', 'later')]).mapped('code'))
        director = self.person('director', 'qa.catalogue.director')
        shown = self.hub(director)
        self.assertLessEqual({'E01', 'E02', 'C01', 'C02', 'C11', 'K03', 'F01', 'F05', 'Z08', 'Z09'}, set(shown))
        self.assertFalse(set(shown) & later, 'The hub lists a report that does not exist yet')
        visible = self.visible(director)
        for code, entry in shown.items():
            with self.subTest(code=code):
                self.assertIn(entry['menu_id'], visible)
                menu = self.env['ir.ui.menu'].with_context(lang='en_US').browse(entry['menu_id'])
                self.assertEqual(entry['where'].split(' › ')[-1], menu.name, 'Where it lives ends at its own menu')
                self.assertGreater(len(entry['where'].split(' › ')), 1)
        self.assertEqual(shown['C02']['where'].split(' › ')[-1], 'Budget vs committed vs actual by cost type')
        self.assertFalse(shown['C01']['action_id'], 'Opened through its menu, so the area and breadcrumbs follow')
        self.assertEqual(shown['C01']['opens'], self.ref('jakh_operations.action_project_control_report').id)
        self.env['res.lang']._activate_lang('ar_001')
        arabic = self.hub(director, 'ar_001')
        self.assertEqual(set(arabic), set(shown))
        # Project managers: project reports, not the finance controls.
        manager = self.person('project_manager', 'qa.catalogue.pm')
        shown = self.hub(manager)
        self.assertLessEqual({'E01', 'C01', 'C02', 'C08', 'Q03', 'H01'}, set(shown))
        self.assertFalse({'Z08', 'F05', 'F01', 'Z04'} & set(shown))
        # Quantity surveyors: not the whole Reports area, but the cost reports the plan names them
        # for are in their workspace, so the hub (which follows it, critique 63) lists them.
        surveyor = self.person('quantity_surveyor', 'qa.catalogue.qs')
        shown = self.hub(surveyor)
        self.assertNotIn(REPORTS, DEFAULT_WORKSPACES['quantity_surveyor'])
        self.assertLessEqual({'C01', 'C02', 'C03', 'C04', 'C05', 'C09', 'K01', 'K03'}, set(shown))
        self.assertFalse({'E01', 'Z08', 'F05'} & set(shown))
        # The plant designation sees quantities only: its bookings and maintenance, no cost report.
        plant = self.person('plant_manager', 'qa.catalogue.plant')
        shown = self.hub(plant)
        self.assertIn('Q03', shown)
        self.assertFalse({'C01', 'C02', 'E01', 'Z09'} & set(shown))
        # Finance: the controls and the native accounting reports.
        accountant = self.person('project_accountant', 'qa.catalogue.accountant')
        self.assertLessEqual({'Z08', 'Z09', 'F05', 'E01', 'C02'}, set(self.hub(accountant)))
        if not self.ref('board.open_board_my_dash_action'):
            self.assertNotIn('Z03', self.hub(director), 'My Dashboard waits for the board module')

    def test_hub_reads_actions_per_model_not_per_entry(self):
        """Performance review, 15 November 2026: the hub read each entry's action on its own, two
        queries per entry (about 160 per load). Its actions are now read once per action model."""
        director = self.person('director', 'qa.catalogue.queries')
        Catalogue = self.env['jakh.report.catalogue'].with_user(director)
        first = Catalogue.get_catalogue()  # also fills the per-user menu cache
        entries = sum(len(section['entries']) for section in first)
        self.assertGreater(entries, 40)
        self.env.invalidate_all()
        start = self.env.cr.sql_log_count
        again = Catalogue.get_catalogue()
        queries = self.env.cr.sql_log_count - start
        self.assertEqual(again, first, 'The hub lists the same reports, in the same order')
        self.assertLess(queries, entries, '%d queries for %d reports: actions are read one entry at a time again' % (queries, entries))

    def test_hub_checks_groups_action_rights_and_model_access(self):
        Catalogue = self.env['jakh.report.catalogue']
        cvr = self.ref('jakh_operations.menu_project_control_report')
        bookings = self.ref('jakh_operations.menu_resource_assignments')
        restricted = self.env['ir.actions.act_window'].create({'name': 'QA administrators only', 'res_model': 'jakh.wbs',
                                                               'group_ids': [Command.set(self.ref('base.group_system').ids)]})
        self.env['ir.model.data'].create({'module': 'jakh_operations', 'name': 'qa_catalogue_restricted', 'model': restricted._name,
                                          'res_id': restricted.id})
        Catalogue.create([
            {'code': 'X01', 'name': 'QA finance only', 'section': 'project_cost', 'home_menu_id': cvr.id,
             'group_ids': [Command.set(self.ref('jakh_core.group_finance').ids)]},
            {'code': 'X02', 'name': 'QA restricted action', 'section': 'project_cost', 'home_menu_id': cvr.id,
             'action_ref': 'jakh_operations.qa_catalogue_restricted'},
            {'code': 'X03', 'name': 'QA cost analysis from bookings', 'section': 'plant', 'home_menu_id': bookings.id,
             'action_ref': 'jakh_operations.action_cost_analysis'},
            {'code': 'X04', 'name': 'QA not built', 'section': 'project_cost', 'home_menu_id': cvr.id, 'status': 'later'},
            {'code': 'X05', 'name': 'QA retired', 'section': 'project_cost', 'home_menu_id': cvr.id, 'status': 'deprecated'},
            {'code': 'X06', 'name': 'QA missing module', 'section': 'system', 'action_ref': 'qa_not_installed.action'},
        ])
        manager = self.person('project_manager', 'qa.catalogue.rights.pm')
        accountant = self.person('accountant', 'qa.catalogue.rights.accountant')
        plant = self.person('plant_manager', 'qa.catalogue.rights.plant')
        pm_codes, finance_codes, plant_codes = set(self.hub(manager)), set(self.hub(accountant)), set(self.hub(plant))
        self.assertNotIn('X01', pm_codes)
        self.assertIn('X01', finance_codes)
        self.assertFalse({'X02', 'X04', 'X05', 'X06'} & (pm_codes | finance_codes))
        # The bookings menu shows for plant, but the report's model needs financial-data rights.
        self.assertIn(bookings.id, self.visible(plant))
        self.assertNotIn('X03', plant_codes)
        self.assertIn('X03', pm_codes)
        self.assertTrue(self.hub(manager)['X03']['action_id'], 'Another action than its menu\'s opens directly')
        # The catalogue is shipped by modules: people read it and never change it.
        with self.assertRaises(AccessError):
            Catalogue.with_user(self.administrator).search([('code', '=', 'X01')]).write({'name': 'Changed'})
        with self.assertRaises(AccessError):
            Catalogue.with_user(self.manager).create({'code': 'X09', 'name': 'QA', 'section': 'system'})

    def test_new_report_menus_reach_their_designations(self):
        accountant = self.person('project_accountant', 'qa.catalogue.reach.accountant')
        menus = {menu['xmlid'] for key, menu in self.env['ir.ui.menu'].with_user(accountant).load_menus(False).items() if isinstance(key, int)}
        for xmlid in ('jakh_operations.menu_portfolio_summary', 'jakh_operations.menu_ledger_reconciliation',
                      'jakh_operations.menu_data_quality', 'jakh_operations.menu_vat_summary', 'jakh_operations.menu_cost_by_type'):
            self.assertIn(xmlid, menus)
        manager = self.person('project_manager', 'qa.catalogue.reach.pm')
        menus = {menu['xmlid'] for key, menu in self.env['ir.ui.menu'].with_user(manager).load_menus(False).items() if isinstance(key, int)}
        self.assertIn('jakh_operations.menu_portfolio_summary', menus)
        self.assertNotIn('jakh_operations.menu_ledger_reconciliation', menus)
        director = self.person('director', 'qa.catalogue.reach.director')
        menus = {menu['xmlid'] for key, menu in self.env['ir.ui.menu'].with_user(director).load_menus(False).items() if isinstance(key, int)}
        self.assertIn('jakh_core.menu_report_catalogue', menus)
        # Labour charged to projects (L02) is a list in Projects & Budgets > Analysis, which the
        # project manager's and project accountant's workspaces list.
        self.assertIn('jakh_resources.menu_labour_charged', menus)
        for user in (manager, accountant):
            self.assertIn('L02', self.hub(user))
        action = self.ref('jakh_resources.action_labour_charged')
        self.assertEqual((action.res_model, action.target, action.domain), ('jakh.project.actual.feed', 'current',
                                                                             "[('source_system', '=', 'timesheet')]"))

    def test_reports_hub_reaches_designations_without_a_reports_menu(self):
        """Reports opens the hub, which lists reports of every area the workspace shows: it is there
        whenever the hub has an entry for the person, though the workspace lists nothing under Reports."""
        Menu = self.env['ir.ui.menu']
        reports = self.ref(REPORTS)
        sections = set(Menu.search([('id', 'child_of', reports.id), ('id', '!=', reports.id)]).ids)
        certified = set(Menu.search([('id', 'child_of', self.ref('jakh_operations.menu_construction_dashboards').id)]).ids)
        sections -= certified
        board = self.ref('board.menu_board_my_dash')
        expected = {'plant_manager': {'Q03', 'Q11'}, 'estimator': {'T01', 'T02'}, 'procurement': {'P01'}, 'storekeeper': {'D4'}}
        for code, codes in expected.items():
            user = self.person(code, 'qa.catalogue.hubreach.' + code)
            shown, visible = set(self.hub(user)), self.visible(user)
            with self.subTest(designation=code):
                self.assertNotIn(REPORTS, DEFAULT_WORKSPACES[code])
                self.assertTrue(shown)
                self.assertLessEqual(codes, shown)
                self.assertIn(reports.id, visible, 'The Reports hub is out of reach')
                if not board:
                    self.assertFalse(sections & visible, 'Only the hub: the Reports sections stay outside the workspace')
        # A workspace with nothing the hub lists keeps no empty Reports page.
        storekeeper = self.env['res.users'].search([('login', '=', 'qa.catalogue.hubreach.storekeeper')])
        storekeeper.jakh_access_preset_id.write({'workspace_customized': True,
                                                 'workspace_menu_ids': [Command.set(self.ref('jakh_core.menu_dashboard').ids)]})
        personal = {'Z03'} if board else set()
        if self.ref('hr_expense.menu_hr_expense_root'):
            personal.add('L06')
        self.assertEqual(set(self.hub(storekeeper)), personal, 'Essential personal dashboards and own expenses stay reachable')
        if personal:
            self.assertIn(reports.id, self.visible(storekeeper))
        else:
            self.assertNotIn(reports.id, self.visible(storekeeper))

    def test_audiences_name_only_people_who_reach_the_report(self):
        """'Who uses it' is a promise: a designation the audience names finds the report in its own hub."""
        entries = self.env['jakh.report.catalogue'].with_context(lang='en_US').search([('status', '=', 'standard')])
        checked = 0
        for words, code in (('quantity surveyors', 'quantity_surveyor'), ('plant team', 'plant_manager')):
            shown = set(self.hub(self.person(code, 'qa.catalogue.audience.' + code)))
            for entry in entries.filtered(lambda entry: words in (entry.audience or '').lower() and entry._jakh_action()):
                checked += 1
                with self.subTest(designation=code, code=entry.code):
                    self.assertIn(entry.code, shown)
        self.assertGreaterEqual(checked, 10)

    def test_a_folder_shown_for_an_essential_menu_does_not_list_its_report(self):
        """My Dashboard (board, with the next base image) is shown in every workspace, and with it its
        folder, Saved Dashboards, which opens the dashboards too. The Saved Dashboards report (Z02)
        lives on the folder's own page, so it still follows the workspace."""
        saved = self.ref('spreadsheet_dashboard.spreadsheet_dashboard_menu_root')
        page = self.ref('spreadsheet_dashboard.spreadsheet_dashboard_menu_dashboard')
        if not (saved and page):
            self.skipTest('Saved Dashboards come from spreadsheet_dashboard')
        entry = self.env['jakh.report.catalogue'].search([('code', '=', 'Z02')])
        self.assertEqual(entry._jakh_home_menu(entry._jakh_action()), page)
        if not self.ref('board.menu_board_my_dash'):
            # A stand-in for My Dashboard while the base image does not carry board.
            stand_in = self.env['ir.ui.menu'].create({'name': 'QA My Dashboard', 'parent_id': saved.id, 'sequence': 5,
                                                      'action': 'ir.actions.client,%d' % self.ref('jakh_core.action_home').id})
            self.env['ir.model.data'].create({'module': 'board', 'name': 'menu_board_my_dash', 'model': 'ir.ui.menu', 'res_id': stand_in.id})
        surveyor = self.person('quantity_surveyor', 'qa.catalogue.folder.qs')
        self.assertIn(saved.id, self.visible(surveyor))
        self.assertNotIn(page.id, self.visible(surveyor))
        self.assertNotIn('Z02', self.hub(surveyor), 'Saved Dashboards is not in this workspace')
        self.assertIn('Z02', self.hub(self.person('director', 'qa.catalogue.folder.director')))

    # ------------------------------------------------------------------ datasets

    def test_cost_analysis_reconciles_to_the_cvr_and_the_ledger(self):
        Analysis = self.Analysis.with_user(self.manager)
        rows = Analysis.search([('project_id', '=', self.tower.id)])
        self.assertEqual(len(rows.ids), len(set(rows.ids)))
        report = self.env['jakh.project.control.report'].with_user(self.manager).create({'project_id': self.tower.id})
        report.action_generate()
        cvr = report.line_ids
        self.assertAlmostEqual(sum(rows.mapped('budget')), sum(cvr.mapped('revised_budget')))
        self.assertAlmostEqual(sum(rows.mapped('budget')), 1000 + 500 + 250 + 50)
        Entry = self.env['jakh.project.control.entry']
        for column, entry_type in (('commitment', 'commitment'), ('receipt', 'receipt'), ('actual', 'actual_cost'),
                                   ('certified', 'certified_revenue'), ('billed', 'billed_revenue')):
            ledger = sum(Entry.search([('project_id', '=', self.tower.id), ('entry_type', '=', entry_type)]).mapped('amount'))
            self.assertAlmostEqual(sum(rows.mapped(column)), ledger, msg=column)
        self.assertAlmostEqual(sum(rows.mapped('commitment')), sum(cvr.mapped('commitments')))
        self.assertAlmostEqual(sum(rows.mapped('actual')), sum(cvr.mapped('actual_cost')))
        # By cost type: the budget lines, typed revisions, and everything else "Not by cost type"
        # (the frame's 100 not broken down, the unbroken finishes budget and the untyped revision).
        budget = dict(Analysis._read_group([('project_id', '=', self.tower.id)], ['cost_type'], ['budget:sum']))
        self.assertEqual({key: round(value, 2) for key, value in budget.items() if value},
                         {'material': 600.0, 'labour': 350.0, 'unallocated': 850.0})
        untyped = rows.filtered(lambda row: row.cost_type == 'unallocated')
        self.assertAlmostEqual(sum(untyped.mapped('commitment')), 70)
        self.assertAlmostEqual(sum(untyped.mapped('certified')), 900)
        # The overhead share recorded without a cost source shows the one its source document gives.
        self.assertFalse(self.overhead.cost_source)
        overhead = rows.filtered(lambda row: row.wbs_id == self.finishes and row.actual)
        self.assertEqual(overhead.cost_source, 'overhead')
        self.assertFalse(rows.filtered(lambda row: row.budget and row.cost_source), 'Budget has no cost source')

    def test_datasets_follow_project_scope_and_financial_rights(self):
        scoped = self.person('project_manager', 'qa.catalogue.scoped', projects=self.tower)
        rows = self.Analysis.with_user(scoped).search([])
        self.assertTrue(rows)
        self.assertEqual(rows.project_id, self.tower, 'Other projects stay hidden')
        self.assertAlmostEqual(sum(rows.mapped('budget')), 1800)
        plant = self.person('plant_manager', 'qa.catalogue.noncost')
        self.assertFalse(plant.has_group('jakh_core.group_financial'))
        for model in ('jakh.project.cost.analysis', 'jakh.project.portfolio.summary', 'jakh.ledger.reconciliation',
                      'jakh.data.quality.issue', 'jakh.vat.return.summary'):
            with self.subTest(model=model), self.assertRaises(AccessError):
                self.env[model].with_user(plant).search([])
            self.assertEqual(self.env[model]._fields.get('budget', self.env[model]._fields.get('amount', self.env[model]._fields.get(
                'revised_budget', self.env[model]._fields.get('difference', self.env[model]._fields.get('tax_amount'))))).groups,
                'jakh_core.group_financial', model)
        for model in ('jakh.ledger.reconciliation', 'jakh.vat.return.summary'):
            with self.subTest(model=model), self.assertRaises(AccessError):
                self.env[model].with_user(scoped).search([])
        # The portfolio summary carries the dashboard's figures and is refreshed, never entered.
        Summary = self.env['jakh.project.portfolio.summary']
        self.assertGreaterEqual(Summary._jakh_refresh(), 2)
        expected = self.env['jakh.construction.control'].with_user(self.manager)._summary(self.tower, fields.Date.context_today(Summary))
        row = Summary.with_user(self.manager).search([('project_id', '=', self.tower.id)])
        self.assertAlmostEqual(row.revised_budget, expected['revised_budget'])
        self.assertAlmostEqual(row.revised_budget, 1800)
        self.assertAlmostEqual(row.actual, expected['actual_cost'])
        self.assertAlmostEqual(row.margin, expected['forecast_margin'])
        self.assertEqual(Summary.with_user(scoped).search([]).project_id, self.tower)
        with self.assertRaises(AccessError):
            row.with_user(self.manager).write({'actual': 0})
        with self.assertRaises(AccessError):
            Summary.with_user(self.manager).create({'project_id': self.villa.id, 'company_id': self.company.id})
        # The hourly threshold run refreshes it; an archived project leaves it.
        self.villa.write({'active': False})
        self.env['jakh.project.threshold.policy']._cron_evaluate()
        self.assertFalse(Summary.search([('project_id', '=', self.villa.id)]))

    def test_portfolio_refresh_button_runs_as_the_list_calls_it(self):
        """Refresh now is a list-header button: the client calls it with the selected rows, usually none."""
        Summary = self.env['jakh.project.portfolio.summary']
        director = self.person('director', 'qa.catalogue.refresh.director')
        self.assertEqual(call_kw(Summary.with_user(director), 'action_refresh_now', [[]], {}),
                         {'type': 'ir.actions.client', 'tag': 'soft_reload'})
        rows = Summary.search([('project_id', 'in', (self.tower | self.villa).ids)])
        self.assertEqual(rows.project_id, self.tower | self.villa)
        self.assertEqual(call_kw(Summary.with_user(director), 'action_refresh_now', [rows.ids], {})['tag'], 'soft_reload')
        manager = self.person('project_manager', 'qa.catalogue.refresh.pm')
        with self.assertRaises(AccessError):
            call_kw(Summary.with_user(manager), 'action_refresh_now', [[]], {})

    def test_reconciliation_flags_posted_cost_missing_from_project_control(self):
        # Each construction project has its own analytic account (its accounting cost centre).
        account = self.tower.account_id
        self.assertTrue(account)
        Account = self.env['account.account']
        expense = Account.create({'name': 'QA catalogue site cost', 'code': 'QRC901', 'account_type': 'expense_direct_cost',
                                  'company_ids': [Command.set(self.company.ids)]})
        accrual = Account.create({'name': 'QA catalogue accruals', 'code': 'QRC902', 'account_type': 'liability_current',
                                  'company_ids': [Command.set(self.company.ids)]})
        journal = self.env['account.journal'].create({'name': 'QA catalogue journal', 'code': 'QRCJ', 'type': 'general',
                                                      'company_id': self.company.id})
        today = fields.Date.context_today(self.Analysis)
        last_month = today - relativedelta(months=1)

        def post(amount, date):
            move = self.env['account.move'].create({'move_type': 'entry', 'journal_id': journal.id, 'date': date, 'line_ids': [
                Command.create({'name': 'QA site cost', 'account_id': expense.id, 'debit': amount,
                                'analytic_distribution': {str(account.id): 100}}),
                Command.create({'name': 'QA site cost', 'account_id': accrual.id, 'credit': amount})]})
            move.action_post()
            return move
        # Last month the posted cost and project control agree; this month 270 was posted to the
        # project account without reaching project control (the direct-PO defect, critique 31).
        post(120, last_month)
        self.env['jakh.project.control.entry'].with_user(self.manager)._record(
            name='QA last month', company=self.company, project=self.tower, wbs=self.frame, entry_type='actual_cost', amount=120,
            source_model='project.project', source_id=self.tower.id, source_key='qa-catalogue:last-month', entry_date=last_month,
            cost_type='material')
        post(500, today)
        finance = self.person('project_accountant', 'qa.catalogue.reconciliation')
        Reconciliation = self.env['jakh.ledger.reconciliation'].with_user(finance)
        rows = Reconciliation.search([('project_id', '=', self.tower.id)])
        current = rows.filtered(lambda row: row.date == today.replace(day=1))
        previous = rows.filtered(lambda row: row.date == last_month.replace(day=1))
        self.assertEqual((current.gl_cost, current.ledger_cost, current.difference, current.status), (500, 230, 270, 'difference'))
        self.assertEqual((previous.difference, previous.status), (0, 'matched'))
        villa = Reconciliation.search([('project_id', '=', self.villa.id)])
        self.assertEqual((villa.gl_cost, villa.ledger_cost, villa.difference, villa.status), (0, 30, -30, 'difference'))
        self.assertEqual(len(rows.ids), len(set(rows.ids)))

    def test_data_quality_lists_what_cost_reports_cannot_classify(self):
        Issue = self.env['jakh.data.quality.issue'].with_user(self.manager)
        untyped = Issue.search([('kind', '=', 'cost_without_type'), ('project_id', '=', self.tower.id)])
        self.assertEqual(untyped.mapped('amount'), [70])
        self.assertEqual(untyped.res_model, 'jakh.project.control.entry')
        self.assertEqual(untyped.action_open_record()['res_id'], untyped.res_id)
        unbroken = Issue.search([('kind', '=', 'budget_not_by_type'), ('project_id', '=', self.tower.id)])
        self.assertEqual({row.wbs_id: row.amount for row in unbroken}, {self.frame: 100, self.finishes: 500})

    def test_cost_analysis_nets_an_old_requisition_release_against_its_commitment(self):
        """A requisition cancelled before 31 October 2026 released its commitment under the requisition,
        without a cost type or source. Its key names the cost line, so the analysis lands it under the
        commitment's cost type and source and the two net to nothing; data quality does not list it."""
        Entry = self.env['jakh.project.control.entry'].with_user(self.manager)
        common = {'company': self.company, 'project': self.villa, 'wbs': self.villa_works, 'entry_type': 'commitment'}
        cost_id, request_id = 2147480001, 2147480002
        # Source documents that no longer resolve record no cost source, as facts did before then.
        Entry._record(name='QA requisition', amount=1000, cost_type='material', source_model='jakh.purchase.request.cost',
                      source_id=cost_id, source_key='jakh.purchase.request.cost:%d:approved_commitment' % cost_id, **common)
        release = Entry._record(name='QA requisition cancellation', amount=-1000, cost_type=False, source_model='jakh.purchase.request',
                                source_id=request_id, source_key='jakh.purchase.request:%d:commitment_reversal:%d' % (request_id, cost_id),
                                **common)
        self.assertFalse(release.cost_type or release.cost_source)
        rows = self.Analysis.with_user(self.manager).search([('project_id', '=', self.villa.id)])
        committed = rows.filtered(lambda row: row.cost_type == 'material' and row.cost_source == 'purchase')
        self.assertEqual(len(committed), 1)
        self.assertAlmostEqual(committed.commitment, 0)
        self.assertFalse(rows.filtered(lambda row: row.commitment and (row.cost_type == 'unallocated' or row.cost_source == 'other')))
        Issue = self.env['jakh.data.quality.issue'].with_user(self.manager)
        self.assertFalse(Issue.search([('kind', '=', 'cost_without_type'), ('res_id', '=', release.id)]))
        # A release whose commitment is missing still shows as not by cost type, and is listed.
        orphan = Entry._record(name='QA orphan cancellation', amount=-50, cost_type=False, source_model='jakh.purchase.request',
                               source_id=request_id, source_key='jakh.purchase.request:%d:commitment_reversal:2147480009' % request_id, **common)
        rows = self.Analysis.with_user(self.manager).search([('project_id', '=', self.villa.id), ('cost_type', '=', 'unallocated')])
        self.assertAlmostEqual(sum(rows.mapped('commitment')), -50)
        self.assertTrue(Issue.search([('kind', '=', 'cost_without_type'), ('res_id', '=', orphan.id)]))

    def test_vat_summary_adds_up_tagged_items_by_box_and_return_period(self):
        """F05 reads the tax tags of posted journal items by box of a UAE return, signed as the return
        shows them: a box formula starting with '-' (sales) turns the ledger's credits positive. Working
        figures only; it posts and files nothing."""
        Account = self.env['account.account']

        def account(code, kind):
            return Account.create({'name': 'QA VAT ' + code, 'code': code, 'account_type': kind, 'company_ids': [Command.set(self.company.ids)]})
        sales, purchases = account('QRV901', 'income'), account('QRV902', 'expense')
        output_vat, input_vat = account('QRV903', 'liability_current'), account('QRV904', 'asset_current')
        clearing = account('QRV905', 'asset_current')
        journal = self.env['account.journal'].create({'name': 'QA VAT journal', 'code': 'QRVJ', 'type': 'general', 'company_id': self.company.id})

        def tax_report(country, boxes):
            report = self.env['account.report'].create({'name': 'QA VAT return ' + country.code, 'country_id': country.id})
            lines = {code: self.env['account.report.line'].create({
                'name': 'QA box ' + code, 'code': code, 'report_id': report.id, 'sequence': sequence, 'expression_ids': [
                    Command.create({'label': 'base', 'engine': 'tax_tags', 'formula': base}),
                    Command.create({'label': 'tax', 'engine': 'tax_tags', 'formula': tax})]})
                for sequence, (code, base, tax) in enumerate(boxes)}
            return report, lines
        uae = self.env.ref('base.ae')
        report, boxes = tax_report(uae, [('uae_1b', '-QRVAT1B', '-QRVAT1T'), ('uae_9', 'QRVAT9B', 'QRVAT9T')])
        # Another country's return with the same box formulas: its tags are its own and stay out.
        saudi = self.env.ref('base.sa')
        tax_report(saudi, [('QRVSA1', '-QRVAT1B', '-QRVAT1T')])
        Tag = self.env['account.account.tag'].with_context(active_test=False)

        def tag(name, country=uae):
            found = Tag.search([('name', '=', name), ('country_id', '=', country.id), ('applicability', '=', 'taxes')])
            self.assertEqual(len(found), 1, name)
            return found

        def post(date, lines, draft=False):
            move = self.env['account.move'].create({'move_type': 'entry', 'journal_id': journal.id, 'date': date, 'line_ids': [
                Command.create({'name': 'QA VAT', 'account_id': account.id, 'debit': max(amount, 0), 'credit': max(-amount, 0),
                                'tax_tag_ids': [Command.set(tags.ids)]}) for account, amount, tags in lines]})
            if not draft:
                move.action_post()
            return move
        first, second = date(2026, 2, 10), date(2026, 4, 5)
        # 10 February: a sale of 1,000 with 50 VAT and a purchase of 400 with 20 VAT.
        post(first, [(sales, -1000, tag('QRVAT1B')), (output_vat, -50, tag('QRVAT1T')), (purchases, 400, tag('QRVAT9B')),
                     (input_vat, 20, tag('QRVAT9T')), (clearing, 630, Tag)])
        # 5 April: a sale of 300 with 15 VAT, a credit note of 100 with 5 VAT, an item tagged for the
        # Saudi return, and a draft that is not posted.
        post(second, [(sales, -300, tag('QRVAT1B')), (output_vat, -15, tag('QRVAT1T')), (sales, 100, tag('QRVAT1B')),
                      (output_vat, 5, tag('QRVAT1T')), (sales, -999, tag('QRVAT1B', saudi)), (clearing, 1209, Tag)])
        post(second, [(sales, -777, tag('QRVAT1B')), (clearing, 777, Tag)], draft=True)
        accountant = self.person('accountant', 'qa.catalogue.vat')
        Summary = self.env['jakh.vat.return.summary'].with_user(accountant)
        # Calendar quarters: January to March and April to June. Every box of the return is listed in
        # each period, at 0 when it has no entries (finding 2 of the 18 December 2026 demo test).
        self.company.jakh_vat_period_start = '1'
        self.env.flush_all()
        rows = Summary.search([('report_id', '=', report.id)])
        q1, q2 = date(2026, 1, 1), date(2026, 4, 1)
        self.assertEqual({(row.box, row.date): (row.base_amount, row.tax_amount) for row in rows}, {
            ('uae_1b', q1): (1000, 50), ('uae_9', q1): (400, 20), ('uae_1b', q2): (200, 10), ('uae_9', q2): (0, 0)})
        self.assertEqual(len(rows), 4, 'One row per box and return period')
        self.assertEqual(len(set(rows.ids)), 4)
        first_period = rows.filtered(lambda row: row.date == q1)
        self.assertEqual(set(first_period.mapped('period')), {'2026-01 to 2026-03'})
        self.assertEqual(set(first_period.mapped('period_end')), {date(2026, 3, 31)})
        self.assertEqual(sum(first_period.mapped('output_tax_amount')), 50, 'Box 8')
        self.assertEqual(sum(first_period.mapped('input_tax_amount')), 20, 'Box 11')
        self.assertEqual(sum(first_period.mapped('net_tax_amount')), 30, 'Box 14')
        self.assertEqual(sum(rows.filtered(lambda row: row.date == q2).mapped('net_tax_amount')), 10)
        self.assertEqual(rows.filtered(lambda row: row.box == 'uae_9')[:1].report_line_id, boxes['uae_9'])
        # Periods staggered by the Federal Tax Authority, February to April: both dates fall in one period.
        self.company.jakh_vat_period_start = '2'
        self.env.flush_all()
        rows = Summary.search([('report_id', '=', report.id)])
        self.assertEqual({(row.box, row.date, row.period): (row.base_amount, row.tax_amount) for row in rows}, {
            ('uae_1b', date(2026, 2, 1), '2026-02 to 2026-04'): (1200, 60), ('uae_9', date(2026, 2, 1), '2026-02 to 2026-04'): (400, 20)})
        self.assertEqual(sum(rows.mapped('net_tax_amount')), 40)

    def test_upgrade_moves_cost_by_type_favourites_and_renews_renamed_arabic(self):
        """The 20.0.6.3.0 upgrade script, run on this database: favourites of the removed ledger pivot
        follow Cost ledger detail, and renamed menus drop their old Arabic so the catalog supplies it."""
        ledger = self.ref('jakh_operations.action_commitments_by_supplier')
        stand_in = self.env['ir.actions.act_window'].create({'name': 'Cost by cost type', 'res_model': 'jakh.project.control.entry'})
        self.env['ir.model.data'].create({'module': 'jakh_operations', 'name': 'action_cost_by_type', 'model': stand_in._name,
                                          'res_id': stand_in.id})
        favourite = self.env['ir.filters'].create({'name': 'Material by WBS line', 'model_id': 'jakh.project.control.entry',
                                                   'action_id': stand_in.id, 'domain': "[('cost_type', '=', 'material')]"})
        everything = self.env['ir.filters'].create({'name': 'Everything by month', 'model_id': 'jakh.project.control.entry',
                                                    'action_id': stand_in.id, 'domain': '[]'})
        self.env['res.lang']._activate_lang('ar_001')
        menu = self.ref('jakh_operations.menu_cost_snapshots')
        menu.with_context(lang='ar_001').write({'name': 'لقطات التكلفة'})
        path = get_module_path('jakh_operations') + '/migrations/20.0.6.3.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_operations_post_migrate_20_0_6_3_0', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.6.2.0')
        self.env.invalidate_all()
        self.assertEqual(favourite.action_id.id, ledger.id)
        # The new screen also lists receipts: moved favourites keep the old screen's own limit.
        self.assertEqual(favourite.domain, "[('entry_type', 'in', ['commitment', 'actual_cost']), ('cost_type', '=', 'material')]")
        self.assertEqual(everything.domain, "[('entry_type', 'in', ['commitment', 'actual_cost'])]")
        self.assertEqual(set(self.env['jakh.project.control.entry'].search(ast.literal_eval(favourite.domain)).mapped('entry_type')),
                         {'commitment', 'actual_cost'})
        stand_in.unlink()
        self.assertTrue(favourite.exists(), 'Removing the old action no longer deletes the favourite')
        self.assertEqual(menu.with_context(lang='ar_001').name, 'Month-end cost history', 'Old Arabic cleared for the catalog')
