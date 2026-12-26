"""Navigation areas and the global search (30 October 2026); fresh synthetic DB only."""
from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.models.foundation import (
    ADMINISTRATION_APPS, FINANCE_ONLY_MARGIN_ACTIONS, FINANCE_ONLY_MARGIN_BUTTONS, FINANCE_ONLY_MARGIN_MENUS, NATIVE_APPS,
    PROCUREMENT_ANALYSIS_MENUS)


@tagged('post_install', '-at_install', 'jakh')
class TestJakhNavigation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.navigation.administrator', groups='base.group_system',
                                          context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])

    def ref(self, xmlid):
        return self.env.ref(xmlid, raise_if_not_found=False)

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)],
            'company_id': self.company.id, 'project_scope': 'company', 'name': login, 'login': login,
            'designation': code, 'lang': 'en_US', 'reason': 'Synthetic navigation acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def visible(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {menu['xmlid'] for key, menu in menus.items() if isinstance(key, int)}

    def roots(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {menus[menu_id]['xmlid'] for menu_id in menus['root']['children']}

    def test_empty_business_views_never_generate_fake_sample_records(self):
        from lxml import etree
        user = new_test_user(self.env, login='qa.navigation.empty.owner',
                             groups='base.group_system,jakh_core.group_platform_owner',
                             context={'no_reset_password': True}, company_id=self.company.id,
                             company_ids=[Command.set(self.company.ids)])
        for model, types in (('project.project', ('kanban', 'list')),
                             ('crm.lead', ('kanban', 'graph', 'pivot')),
                             ('account.move', ('list',)),
                             ('project.task', ('kanban', 'list'))):
            for lang in ('en_US', 'ar_001'):
                for view_type in types:
                    with self.subTest(model=model, lang=lang, view_type=view_type):
                        arch = etree.fromstring(self.env[model].with_user(user).with_context(lang=lang).get_view(view_type=view_type)['arch'])
                        self.assertFalse(arch.xpath('//*[@sample and @sample != "0" and @sample != "false"]'))

    def test_native_apps_follow_functional_groups_with_jakh_documents_inside(self):
        for xmlid, name, _sequence, area in NATIVE_APPS:
            menu = self.ref(xmlid)
            if menu:
                with self.subTest(app=xmlid):
                    self.assertEqual(menu.parent_id, self.ref(area) if area else self.env['ir.ui.menu'])
                    self.assertEqual(menu.with_context(lang='en_US').name, name)
        placed = {
            'jakh_operations.menu_purchase_requests': 'jakh_core.menu_area_procurement',
            'jakh_operations.menu_material_requests': 'jakh_core.menu_area_stores',
            'jakh_operations.menu_site_receipts': 'jakh_core.menu_area_stores',
            'jakh_core.menu_wbs': 'jakh_core.menu_area_projects',
            'jakh_workflow.menu_project_onboarding': 'jakh_core.menu_area_projects',
            'jakh_operations.menu_payment_certificates': 'jakh_operations.menu_area_commercial',
            'jakh_operations.menu_ses': 'jakh_operations.menu_area_subcontracts',
            'jakh_operations.menu_plant_registers': 'jakh_operations.menu_area_plant',
            'jakh_operations.menu_plant_register': 'jakh_operations.menu_plant_registers',
            'jakh_operations.menu_site_diaries': 'jakh_core.menu_assurance',
            'jakh_designer.menu_designer': 'jakh_designer.menu_area_studio',
            'jakh_core.menu_users_access': 'jakh_core.menu_administration',
        }
        for xmlid, parent in placed.items():
            menu, area = self.ref(xmlid), self.ref(parent)
            if menu and area:
                with self.subTest(menu=xmlid):
                    self.assertEqual(menu.parent_id, area)

    def test_grouping_is_idempotent_and_preserves_native_actions_and_groups(self):
        menus=[self.ref(xmlid) for xmlid, _name, _seq, _area in NATIVE_APPS]
        before={menu.id:(menu.action,menu.group_ids) for menu in menus if menu}
        for _ in range(2):self.env['ir.ui.menu']._jakh_configure_module_menus()
        for menu in menus:
            if menu:self.assertEqual((menu.action,menu.group_ids),before[menu.id])
        for xmlid in ('crm.crm_menu_root','sale.sale_menu_root','jakh_estimate.menu_estimates'):
            menu=self.ref(xmlid)
            if menu:self.assertEqual(menu.parent_id,self.ref('jakh_core.menu_area_sales'))

    def test_engine_menus_and_pages_read_in_sentence_case_and_keep_their_translations(self):
        """Owner, 18 December 2026: the engine's menus capitalised every word beside JAKH's sentence case."""
        menu = self.ref('purchase.menu_purchase_rfq')
        if not menu:
            self.skipTest('Purchase is not installed')
        self.env['res.lang']._activate_lang('ar_001')
        menu.with_context(lang='en_US').write({'name': 'Requests for Quotation'})
        menu.action.with_context(lang='en_US').write({'name': 'Requests for Quotation'})
        menu.update_field_translations('name', {'ar_001': 'طلبات عروض الأسعار'})
        self.env['ir.ui.menu']._jakh_configure_module_menus()
        self.assertEqual(menu.with_context(lang='en_US').name, 'Requests for quotation')
        self.assertEqual(menu.action.with_context(lang='en_US').name, 'Requests for quotation')
        self.assertEqual(menu.with_context(lang='ar_001').name, 'طلبات عروض الأسعار', 'Arabic is kept')
        # Names JAKH chose itself keep their own capitals.
        for xmlid, name, _sequence, _area in NATIVE_APPS:
            if chosen := self.ref(xmlid):
                self.assertEqual(chosen.with_context(lang='en_US').name, name)

    def test_menu_move_repairs_stale_subtree_paths_without_changing_actions_or_groups(self):
        Menu = self.env['ir.ui.menu']
        first = Menu.create({'name': 'Synthetic source folder'})
        second = Menu.create({'name': 'Synthetic destination folder'})
        branch = Menu.create({'name': 'Synthetic branch', 'parent_id': first.id})
        leaf = Menu.create({'name': 'Synthetic leaf', 'parent_id': branch.id,
                            'action': self.env.ref('jakh_core.action_dashboard')._name + ',' + str(self.env.ref('jakh_core.action_dashboard').id),
                            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        before = (leaf.action, leaf.group_ids)
        # Reproduce the stored-path failure independently of platform collation.
        self.env.cr.execute("UPDATE ir_ui_menu SET parent_path='999999999/' WHERE id=%s", [leaf.id])
        leaf.invalidate_recordset(['parent_path'])
        branch.write({'parent_id': second.id})
        self.assertEqual(branch.parent_path, second.parent_path + str(branch.id) + '/')
        self.assertEqual(leaf.parent_path, branch.parent_path + str(leaf.id) + '/')
        self.assertEqual((leaf.action, leaf.group_ids), before)
        self.assertEqual(leaf.parent_id, branch)
        self.assertEqual(Menu._jakh_repair_menu_paths(), 0, 'A consistent tree needs no rebuild')

    def test_custom_hr_workspace_keeps_training_after_reparenting(self):
        training=self.ref('jakh_resources.menu_training_root')
        hr=self.ref('hr.menu_hr_root')
        preset=self.env['jakh.access.preset'].search([('code','=','hr_manager')],limit=1)
        if not (training and hr and preset):self.skipTest('Optional HR resources are not installed')
        preset.write({'workspace_customized':True,'workspace_menu_ids':[Command.set(hr.ids)]})
        self.env['ir.ui.menu']._jakh_configure_module_menus()
        self.assertIn(training,preset.workspace_menu_ids)
        self.assertIn(hr,preset.workspace_menu_ids)
        self.assertEqual(training.parent_id,self.ref('jakh_core.menu_area_people'))

    def test_nothing_installed_stays_folded_into_administration(self):
        administration = self.env.ref('jakh_core.menu_administration')
        # Simulate a database configured before 30 October 2026: a native app folded away.
        calendar = self.ref('calendar.mail_menu_calendar')
        calendar.write({'parent_id': administration.id})
        self.env['ir.ui.menu']._jakh_configure_module_menus()
        self.assertEqual(calendar.parent_id, self.ref('jakh_core.menu_area_productivity'), 'Calendar returns to Productivity')
        allowed = {self.ref(xmlid) for xmlid, _sequence in ADMINISTRATION_APPS} - {None}
        for child in administration.child_id:
            xmlid = child.get_external_id().get(child.id, '')
            if not xmlid.startswith('jakh_'):
                self.assertIn(child, allowed, xmlid)

    def test_administrators_see_every_area(self):
        owner = new_test_user(self.env, login='qa.navigation.owner', groups='jakh_core.group_platform_owner',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        roots = self.roots(owner)
        for xmlid in ('jakh_core.menu_construction', 'jakh_core.menu_area_sales', 'jakh_core.menu_area_people', 'jakh_core.menu_area_productivity', 'jakh_core.menu_area_projects',
                      'jakh_operations.menu_area_commercial', 'jakh_core.menu_area_procurement',
                      'jakh_operations.menu_area_subcontracts', 'jakh_core.menu_area_stores', 'jakh_operations.menu_area_plant',
                      'jakh_core.menu_assurance', 'account.menu_finance', 'jakh_core.menu_reports',
                      'jakh_designer.menu_area_studio', 'jakh_core.menu_administration'):
            if self.ref(xmlid) and self.ref(xmlid).child_id:
                self.assertIn(xmlid, roots)

    def test_areas_without_an_open_section_are_hidden(self):
        storekeeper = self.person('storekeeper', 'qa.navigation.storekeeper')
        roots = self.roots(storekeeper)
        self.assertIn('jakh_core.menu_area_stores', roots)
        self.assertIn('jakh_core.menu_construction', roots)
        for xmlid in ('jakh_operations.menu_area_commercial', 'jakh_operations.menu_area_subcontracts',
                      'jakh_designer.menu_area_studio', 'jakh_core.menu_administration', 'account.menu_finance'):
            self.assertNotIn(xmlid, roots, xmlid)
        visible = self.visible(storekeeper)
        for xmlid in ('jakh_operations.menu_site_receipts', 'jakh_operations.menu_material_requests'):
            if self.ref(xmlid):
                self.assertIn(xmlid, visible)
        surveyor = self.person('quantity_surveyor', 'qa.navigation.qs')
        roots = self.roots(surveyor)
        self.assertIn('jakh_operations.menu_area_commercial', roots, 'A commercial designation sees its area')
        self.assertIn('jakh_core.menu_area_productivity', roots)
        self.assertIn('calendar.mail_menu_calendar', self.visible(surveyor), 'Calendar remains in every workspace')

    def test_native_margins_are_for_finance_only(self):
        """Owner decision 15: outside finance, the CVR is the only project margin anyone sees."""
        margins = [xmlid for xmlid in FINANCE_ONLY_MARGIN_MENUS if self.ref(xmlid)]
        if not margins:
            self.skipTest('Native project margins are not installed')
        finance = self.env.ref('jakh_core.group_finance')
        manager = self.person('project_manager', 'qa.navigation.margins.pm')
        director = self.person('director', 'qa.navigation.margins.director')
        for xmlid in margins:
            with self.subTest(menu=xmlid):
                self.assertEqual(self.ref(xmlid).group_ids, finance)
                self.assertIn(xmlid, self.visible(director))
                self.assertNotIn(xmlid, self.visible(manager))
        # An update of the upstream module links its own group again; they stay hidden.
        project_managers = self.env.ref('project.group_project_manager')
        for xmlid in margins:
            self.ref(xmlid).write({'group_ids': [Command.link(project_managers.id)]})
        for xmlid in margins:
            self.assertNotIn(xmlid, self.visible(manager))
        project = self.env['project.project'].create({'name': 'Synthetic margins project'})
        for xmlid in FINANCE_ONLY_MARGIN_ACTIONS:
            action = self.ref(xmlid)
            if action:
                with self.subTest(button=xmlid):
                    self.assertEqual(action.groups_ids, finance)
                    action.write({'groups_ids': [Command.link(project_managers.id)]})
                    self.assertFalse(action.with_user(manager).with_context(active_id=project.id).is_visible)
        # The Real Costs and Estimated Costs buttons on the project form, shown to project managers
        # natively, need Finance as well; the Director holds both.
        buttons = [name for name in FINANCE_ONLY_MARGIN_BUTTONS if hasattr(self.env['project.project'], name)]
        self.assertTrue(buttons)

        def form(user):
            return self.env['project.project'].with_user(user).get_views([(False, 'form')])['views']['form']['arch']
        for name in buttons:
            with self.subTest(button=name):
                self.assertNotIn('name="%s"' % name, form(manager))
                self.assertIn('name="%s"' % name, form(director))

    def test_procurement_officers_read_native_purchase_analysis(self):
        """Owner decision 16: read-only purchase analysis for procurement officers."""
        if not self.ref('purchase.purchase_report'):
            self.skipTest('Native purchase reporting is not installed')
        officer = self.person('procurement', 'qa.navigation.procurement')
        visible = self.visible(officer)
        for xmlid in PROCUREMENT_ANALYSIS_MENUS:
            self.assertIn(xmlid, visible)
        Report = self.env['purchase.report'].with_user(officer)
        self.assertTrue(Report.has_access('read'))
        self.assertFalse(Report.has_access('write') or Report.has_access('create'), 'Read only')
        store = self.person('storekeeper', 'qa.navigation.no.purchase')
        self.assertNotIn('purchase.purchase_report', self.visible(store))

    def test_global_search_finds_documents_by_name_and_number_with_user_rights(self):
        project = self.env['project.project'].create({'name': 'Synthetic Marina Tower 7731'})
        Search = self.env['jakh.global.search'].with_user(self.administrator)
        found = Search.jakh_search('Marina Tower')
        self.assertIn(('project.project', project.id), {(row['model'], row['id']) for row in found})
        row = next(row for row in found if row['id'] == project.id and row['model'] == 'project.project')
        self.assertEqual((row['type'], row['prefix'], row['icon']), ('المشروع' if self.env.lang == 'ar_001' else 'Project', 'prj', 'assignment'))
        self.assertIn(project.id, [row['id'] for row in Search.jakh_search('٧٧٣١') if row['model'] == 'project.project'],
                      'Arabic-Indic digits find the same document')
        scoped = Search.jakh_search('prj: 7731')
        self.assertTrue(scoped and {row['model'] for row in scoped} == {'project.project'}, 'A prefix narrows the type')
        self.assertEqual(Search.jakh_search('7'), [], 'At least two characters')
        self.assertEqual(Search.jakh_search('zz-no-such-document-zz'), [], 'Types without a name field never match everything')
        self.assertEqual(Search.jakh_search('prj:'), [])
        storekeeper = self.person('storekeeper', 'qa.navigation.search.store')
        models = {row['model'] for row in self.env['jakh.global.search'].with_user(storekeeper).jakh_search('Synthetic')}
        for model in models:
            self.assertTrue(self.env[model].with_user(storekeeper).has_access('read'), model)
        self.assertNotIn('account.move', models)
