"""Verify catalogs through the native loader, not a custom translation table."""
import re

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.translate import code_translations


@tagged('post_install', '-at_install', 'jakh')
class TestJakhArabic(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        modules = cls.env['ir.module.module'].search([
            ('name', '=like', 'jakh_%'), ('state', '=', 'installed')
        ])
        modules._update_translations(['ar_001'], overwrite=True)

    def assertArabic(self, text):
        self.assertRegex(text, re.compile('[\u0600-\u06ff]'))

    def test_dashboard_labels_and_notice_follow_native_language_context(self):
        english = self.env['jakh.dashboard'].with_context(lang='en_US').get_data()
        arabic = self.env['jakh.dashboard'].with_context(lang='ar_001').get_data()
        self.assertEqual(len(english['cards']), len(arabic['cards']))
        self.assertTrue(arabic['cards'])
        for original, translated in zip(english['cards'], arabic['cards']):
            self.assertEqual(original['action'], translated['action'])
            self.assertEqual(original['domain'], translated['domain'])
            self.assertEqual(original['count'], translated['count'])
            self.assertNotEqual(original['label'], translated['label'])
            self.assertArabic(translated['label'])
        self.assertArabic(arabic['notice'])

    def test_native_and_custom_menu_overrides_load_from_arabic_catalog(self):
        expected = {
            'jakh_core.menu_dashboard': 'لوحة',
            'jakh_core.menu_assurance': 'الجودة',
            'stock.menu_stock_root': 'المخزون',
            'purchase.menu_purchase_root': 'المشتريات',
            'sale.sale_menu_root': 'المبيعات وعروض الأسعار',
            'contacts.menu_contacts': 'جهات الاتصال',
            'spreadsheet_dashboard.spreadsheet_dashboard_menu_root': 'لوحات المعلومات المحفوظة',
        }
        for xmlid, fragment in expected.items():
            record = self.env.ref(xmlid, raise_if_not_found=False)
            if record:
                self.assertIn(fragment, record.with_context(lang='ar_001').name, xmlid)

    def test_native_frontend_catalog_contains_dashboard_and_sidebar(self):
        for module, messages in {
            'jakh_core': ('Business & project overview', 'Open contributing records',
                          'Dashboard could not be loaded.', 'Missing required fields', 'No messages yet.'),
            'jakh_branding': ('Contracting & construction', 'Close navigation', 'Expand navigation'),
        }.items():
            if module not in self.env['ir.module.module']._installed():
                continue
            translated = {row['id']: row['string'] for row in
                          code_translations.get_web_translations(module, 'ar_001')['messages']}
            for message in messages:
                self.assertIn(message, translated)
                self.assertArabic(translated[message])

    def test_field_access_refusal_reads_in_arabic(self):
        """R44 fix: the engine's refusal to read a field ("You do not have enough rights to access the field ...")
        showed in English on Arabic screens: its catalogue has no Arabic for it. The same message now comes in Arabic;
        English keeps the engine's text; the check is unchanged."""
        partner = self.env['res.partner'].create({'name': 'Fictional contact for a field refusal'})
        field = partner._fields['is_in_call']   # the engine's own field for administrators only
        for login, groups in (('jakh.arabic.refusal', 'base.group_user'), ('jakh.arabic.refusal.debug', 'base.group_user,base.group_no_one')):
            user = new_test_user(self.env, login=login, groups=groups)
            with self.subTest(user=login):
                self.assertFalse(partner.with_user(user).has_field_access(field, 'read'))
                with self.assertRaises(AccessError) as arabic:
                    partner.with_user(user).with_context(lang='ar_001').is_in_call
                message = arabic.exception.args[0]
                self.assertTrue(message.startswith('ليست لديك صلاحيات كافية للوصول إلى الحقل "is_in_call" في '), message)
                self.assertIn('العملية: القراءة', message)
                kind = self.env['ir.model'].with_context(lang='ar_001')._get('res.partner').name
                rest = message.replace(kind, '').replace('is_in_call', '').replace('res.partner', '')
                if 'no_one' in groups:
                    self.assertIn('\nالمستخدم: %s\nالمجموعات: مسموح للمجموعات ' % user.id, message)
                    rest = rest.split('\nالمجموعات:')[0]
                self.assertIsNone(re.search('[A-Za-z]', rest), message)
                with self.assertRaises(AccessError) as english:
                    partner.with_user(user).with_context(lang='en_US').is_in_call
                self.assertTrue(english.exception.args[0].startswith(
                    'You do not have enough rights to access the field "is_in_call" on Contact (res.partner). '
                    'Please contact your system administrator.\n\nOperation: read'), english.exception.args[0])

    def test_opportunity_search_preserves_domain_and_english_after_arabic(self):
        from lxml import etree

        view_id = self.env.ref('crm.view_crm_case_opportunities_filter').id

        def assigned_filter(lang):
            model = self.env['crm.lead'].with_context(lang=lang)
            arch = model.get_view(view_id=view_id, view_type='search')['arch']
            return etree.fromstring(arch.encode()).xpath("//filter[@name='assigned_to_me']")[0]

        english = assigned_filter('en_US')
        arabic = assigned_filter('ar_001')
        self.assertArabic(arabic.get('string'))
        self.assertEqual(arabic.get('domain'), english.get('domain'))
        self.assertEqual(assigned_filter('en_US').get('string'), 'My Opportunities')
