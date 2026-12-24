from lxml import etree

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class AppsPageCleanupTests(TransactionCase):
    """The Apps page is read-only module information without vendor promotion."""

    MODULE_ACTIONS = ('button_immediate_install', 'button_immediate_install_app', 'button_immediate_upgrade', 'button_uninstall_wizard')

    def arch(self, view_type):
        return self.env['ir.module.module'].get_views([(False, view_type)])['views'][view_type]['arch']

    def test_paid_vendor_placeholders_are_not_listed(self):
        action = self.env.ref('base.open_module_tree')
        modules = self.env['ir.module.module']
        self.assertEqual(action.domain, "[('to_buy', '=', False)]")
        self.assertTrue(modules.search_count([('to_buy', '=', True)]), 'Paid vendor placeholders exist to hide')
        listed = modules.search([('to_buy', '=', False)])
        self.assertTrue(listed)
        self.assertFalse(listed.filtered('to_buy'))
        self.assertIn(self.env.ref('base.module_jakh_core'), listed)

    def test_views_offer_no_install_upgrade_or_uninstall(self):
        for view_type in ('kanban', 'list', 'form'):
            with self.subTest(view_type=view_type):
                arch = self.arch(view_type)
                for name in self.MODULE_ACTIONS:
                    self.assertNotIn(f'name="{name}"', arch)
                self.assertNotIn('odoo.com', arch)
                self.assertNotIn('record.website.raw_value', arch)
                self.assertNotIn('name="website" widget', arch)

    def test_delivery_can_inherit_hidden_module_view_elements(self):
        for xmlid, path, attribute in (
            ('base.module_tree', "//field[@name='website']", 'column_invisible'),
            ('base.module_view_kanban', "//footer/button[@name='button_immediate_install']", 'invisible'),
        ):
            arch = self.env.ref(xmlid)._get_combined_arch()
            self.assertEqual(arch.xpath(path + '/@' + attribute), ['1'])
        self.assertNotIn('button_immediate_install', self.arch('kanban'))

    def test_every_card_keeps_module_info(self):
        kanban = etree.fromstring(self.arch('kanban'))
        info = kanban.xpath("//footer/a[@id='module_info']")
        self.assertEqual(len(info), 1)
        self.assertIsNone(info[0].get('invisible'))
        self.assertFalse(etree.fromstring(self.arch('list')).xpath('//header'))

    def test_module_page_keeps_attribution_without_vendor_marketing(self):
        form = self.arch('form')
        self.assertNotIn('name="description_html"', form)
        self.assertIn('name="author"', form)

    def test_unavailable_shortcuts_and_replacements_in_both_languages(self):
        # Resolve action IDs in this database. The numbers in the inventory are fixture-specific.
        provider = self.env.ref('stock.ir_module_module_action_delivery_provider_modules')
        resources = self.env.ref('resource.resource_resource_action_from_calendar')
        materials = self.env.ref('resource.action_resource_material_from_calendar')
        for lang in ('en_US', 'ar_001'):
            with self.subTest(lang=lang):
                def view(model, kind='form'):
                    return etree.fromstring(self.env[model].with_context(lang=lang).get_view(view_type=kind)['arch'])

                def hidden(arch, name):
                    buttons = arch.xpath('//button[@name=$name]', name=str(name))
                    self.assertTrue(buttons, name)
                    for button in buttons:
                        self.assertTrue(any(node.get('invisible') in ('1', 'True')
                                            for node in (button, *button.iterancestors())), name)

                hidden(view('crm.lead'), 'iap_enrich')
                settings = view('res.config.settings')
                hidden(settings, provider.id)
                hidden(settings, 'iap.iap_account_action')
                self.assertTrue(settings.xpath("//button[@name='action_view_delivery_methods']"))
                calendar = view('resource.calendar')
                hidden(calendar, resources.id)
                self.assertTrue(calendar.xpath("//button[@name='action_view_employees']"))
                self.assertTrue(calendar.xpath('//button[@name=$name]', name=str(materials.id)))
                purchase = view('purchase.order')
                self.assertTrue(purchase.xpath("//button[@name='action_view_picking']"))
                self.assertEqual(purchase.xpath("//button[@name='action_receive']/@invisible"), ['not show_receive_button'])
                self.assertFalse(self.env['purchase.order'].with_context(lang=lang).new({'state': 'purchase'}).show_receive_button)
                self.assertFalse(view('purchase.order', 'list').xpath(
                    "//button[@name='action_receive' and not(@invisible='1' or @invisible='True')]"))
