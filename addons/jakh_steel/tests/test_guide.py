from odoo.tests import TransactionCase, tagged

from ..models.documentation import guide


@tagged('post_install', '-at_install', 'jakh')
class TestGuide(TransactionCase):
    def test_every_screen_has_a_page_in_both_languages(self):
        menus = self.env['ir.ui.menu'].sudo().search([]).get_external_id()
        own = {name for name in menus.values() if name.startswith('jakh_steel.')}
        self.assertEqual({menu for row in guide() for menu in row['menus']}, own)
        concrete = {name for name, model in self.registry.items() if name.startswith('jakh.steel.') and not model._abstract}
        self.assertEqual({model for row in guide() for model in row['models']}, concrete)
        for row in guide():
            for lang in ('en', 'ar'):
                with self.subTest(page=row['key'], lang=lang):
                    self.assertGreaterEqual(len(row['steps'][lang]), 5)
                    self.assertGreaterEqual(len(row['checks'][lang]), 3)
                    self.assertGreaterEqual(len(row['terms'][lang]), 4)
            for part in ('steps', 'checks', 'terms'):
                self.assertEqual(len(row[part]['en']), len(row[part]['ar']))
            self.assertRegex(row['title']['ar'], '[\u0600-\u06ff]')

    def test_the_pages_open_in_the_application(self):
        for lang, word in (('en_US', 'Mill certificates'), ('ar_001', 'شهادات مصنع الفولاذ')):
            library = self.env['jakh.documentation'].with_user(self.env.ref('base.user_admin')).with_context(lang=lang)
            self.assertIn(word, [row['title'] for row in library._articles()])
