"""Actual-menu/view coverage and least-privilege metadata on a synthetic target."""
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import file_path


@tagged('post_install', '-at_install', 'jakh')
class TestDocumentation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='qa.documentation.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        cls.technical = new_test_user(cls.env, login='qa.documentation.technical', groups='jakh_core.group_technical', context={'no_reset_password': True})
        cls.portal = new_test_user(cls.env, login='qa.documentation.portal', groups='base.group_portal', context={'no_reset_password': True})

    def test_index_covers_every_visible_menu_and_has_valid_articles(self):
        D = self.env['jakh.documentation'].with_user(self.manager)
        result = D.get_index()
        menus = D._menus()
        self.assertEqual({row['id'] for row in result['screens']}, set(menus))
        keys = {row['key'] for row in result['articles']}
        self.assertGreaterEqual(len(keys), 39)
        self.assertTrue(all(row['article'] in keys for row in result['screens']))
        self.assertTrue(all(row['path'] for row in result['screens']))

    def test_hidden_menu_and_external_user_cannot_request_reference(self):
        D = self.env['jakh.documentation'].with_user(self.technical)
        visible = D._menus()
        hidden = self.env['ir.ui.menu'].search([('id', 'not in', list(visible))], limit=1)
        self.assertTrue(hidden)
        with self.assertRaises(AccessError): D.get_screen(hidden.id)
        with self.assertRaises(AccessError): D.get_screen('1')
        with self.assertRaises(AccessError): D.get_screen(True)
        with self.assertRaises(AccessError): D.with_user(self.portal).get_index()

    def test_native_tabs_line_items_and_field_permissions(self):
        D = self.env['jakh.documentation'].with_user(self.technical)
        # Deliberately name a protected field in raw XML. It must not be documented
        # merely because somebody put its name in a view.
        result = D._describe_arch(D.env['jakh.wbs'], '<form><notebook><page string="Work"><field name="name"/><field name="budget_amount"/></page></notebook></form>')
        self.assertEqual([r['name'] for r in result['fields']], ['name'])
        self.assertEqual(result['tabs'][0]['title'], 'Work')
        manager = D.with_user(self.manager)
        result = manager._describe_arch(manager.env['jakh.wbs'], '<form><notebook><page string="Work"><field name="name"/><field name="budget_amount"/></page></notebook></form>')
        self.assertEqual({r['name'] for r in result['fields']}, {'name','budget_amount'})
        self.assertNotIn('value', result['fields'][0])

    def test_reference_loads_real_wbs_view_without_reading_business_rows(self):
        D = self.env['jakh.documentation'].with_user(self.manager)
        menu = self.env.ref('jakh_core.menu_wbs')
        result = D.get_screen(menu.id)
        self.assertTrue(result['tabs'])
        fields = [field for tab in result['tabs'] for field in tab['fields']]
        self.assertIn('name', [r['name'] for r in fields])
        self.assertTrue(all(row['help'] for row in fields))
        self.assertFalse(result['warnings'])

    def test_arabic_content_is_complete_and_not_an_english_title_fallback(self):
        result = self.env['jakh.documentation'].with_user(self.manager).with_context(lang='ar_001').get_index()
        self.assertEqual(result['labels']['title'], 'الوثائق')
        self.assertEqual(result['articles'][0]['title'], 'مساحة العمل والتنقل والعمل الشخصي')
        self.assertTrue(all(len(row['steps']) >= 5 for row in result['articles']))
        pictures = next(row for row in result['articles'] if row['key'] == 'contract')['pictures']
        self.assertTrue(pictures[0]['src'].endswith('-ar.webp'))
        self.assertTrue(file_path(pictures[0]['src'].lstrip('/')))
