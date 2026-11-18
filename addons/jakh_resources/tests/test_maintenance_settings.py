"""Maintenance settings are never empty (R44; owner, 18 November 2026: "there is nothing displayed in the maintenance
setting? why? follow best practices"). The tab leads to the lists that shape maintenance, through the existing list
actions, for the people the app already shows its settings to; no new menu, field or access."""
from lxml import etree

from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

SHORTCUTS = {
    'jakh_maintenance_teams': ('maintenance.maintenance_team_action_settings', 'maintenance.team', None),
    'jakh_equipment_categories': ('maintenance.hr_equipment_category_action', 'maintenance.equipment.category', None),
    'jakh_plant_categories': ('maintenance.hr_equipment_category_action', 'maintenance.equipment.category', 'jakh_categories'),
    'jakh_maintenance_stages': ('maintenance.hr_equipment_stage_action', 'maintenance.stage', None),
}


@tagged('post_install', '-at_install', 'jakh')
class TestMaintenanceSettings(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='qa.maintenance.settings', name='QA maintenance settings manager',
                                    groups='base.group_system,maintenance.group_equipment_manager')
        cls.administrator = new_test_user(cls.env, login='qa.settings.only', name='QA settings administrator',
                                          groups='base.group_system')

    def settings_tree(self, user, lang='en_US'):
        arch = self.env['res.config.settings'].with_user(user).with_context(lang=lang).get_views([(False, 'form')])['views']['form']['arch']
        return etree.fromstring(arch)

    def test_maintenance_tab_leads_to_its_lists(self):
        app = self.settings_tree(self.manager).find(".//app[@name='maintenance']")
        self.assertIsNotNone(app, 'Maintenance managers with settings access see the Maintenance tab')
        block = app.find("block[@name='jakh_maintenance_setup']")
        self.assertIsNotNone(block)
        self.assertEqual(block.get('title'), 'Plant and maintenance setup')
        self.assertTrue(block.get('help'))
        self.assertIsNone(block.get('invisible'))
        settings = {setting.get('id'): setting for setting in block.findall('setting')}
        self.assertEqual(set(settings), set(SHORTCUTS))
        for setting_id, (xmlid, model, search_filter) in SHORTCUTS.items():
            with self.subTest(setting=setting_id):
                setting = settings[setting_id]
                self.assertTrue(setting.get('string') and setting.get('help'))
                self.assertIsNone(setting.get('invisible'), 'Always shown: the tab is never empty')
                self.assertEqual(setting.findall('.//field'), [], 'No new setting field')
                (button,) = setting.findall('button')
                self.assertEqual(button.get('type'), 'action')
                action = self.env.ref(xmlid)
                self.assertEqual(int(button.get('name')), action.id)
                self.assertEqual(action.res_model, model)
                self.assertTrue(self.env[model].with_user(self.manager).has_access('read'))
                if search_filter:
                    self.assertIn("'search_default_%s': 1" % search_filter, button.get('context'))
                    search = self.env[model].get_views([(False, 'search')])['views']['search']['arch']
                    self.assertIn('name="%s"' % search_filter, search, 'The filter the shortcut opens on exists')

    def test_paid_add_on_offer_stays_hidden(self):
        """The engine's worksheet offer is still shown only when that add-on is installed."""
        app = self.settings_tree(self.manager).find(".//app[@name='maintenance']")
        offer = app.find(".//field[@name='module_maintenance_worksheet']/..")
        self.assertEqual(offer.get('invisible'), 'not module_maintenance_worksheet')
        self.assertFalse(self.env['res.config.settings'].create({}).module_maintenance_worksheet)

    def test_access_is_unchanged(self):
        """Settings administrators who do not manage maintenance still see no Maintenance tab."""
        self.assertIsNone(self.settings_tree(self.administrator).find(".//app[@name='maintenance']"))

    def test_arabic_labels(self):
        if 'ar_001' not in dict(self.env['res.lang'].get_installed()):
            self.skipTest('Arabic is not installed in this database')
        block = self.settings_tree(self.manager, 'ar_001').find(".//block[@name='jakh_maintenance_setup']")
        self.assertEqual(block.get('title'), 'إعداد الآليات والصيانة')
        self.assertEqual(block.find("setting[@id='jakh_maintenance_stages']").get('string'), 'مراحل الصيانة')
        self.assertEqual(block.find("setting[@id='jakh_plant_categories']/button").get('string'), 'فتح فئات الآليات')
