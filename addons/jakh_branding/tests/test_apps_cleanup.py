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
