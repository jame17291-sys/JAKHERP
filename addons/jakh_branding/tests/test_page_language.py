"""Every page names its language on <html lang> (R40 browser check, 16 November 2026: it was empty)."""
from lxml import html

from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestPageLanguage(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')

    def page_language(self, url, signed_in=True):
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200, url)
        if signed_in:
            self.assertNotIn('/web/login', response.url, 'the page itself, not the sign-in page')
        return html.fromstring(response.content).getroottree().getroot().get('lang')

    def test_sign_in_page_names_the_chosen_language(self):
        self.assertEqual(self.page_language('/web/login?lang=en_US', signed_in=False), 'en-US')
        self.assertEqual(self.page_language('/web/login?lang=ar_001', signed_in=False), 'ar-001')

    def test_staff_screens_follow_the_person_language(self):
        user = new_test_user(self.env, 'jakh_page_language_staff', groups='base.group_user', lang='en_US')
        self.authenticate(user.login, user.login)
        self.assertEqual(self.page_language('/jakh'), 'en-US')
        user.write({'lang': 'ar_001'})
        self.assertEqual(self.page_language('/jakh'), 'ar-001')

    def test_portal_pages_follow_the_person_language(self):
        # The portal keeps the language it chose in its own cookie, so each person gets a fresh browser.
        for login, lang, expected in (('jakh_page_language_portal_ar', 'ar_001', 'ar-001'),
                                      ('jakh_page_language_portal_en', 'en_US', 'en-US')):
            with self.subTest(lang=lang):
                user = new_test_user(self.env, login, groups='base.group_portal', lang=lang)
                self.opener.cookies.clear()
                self.authenticate(user.login, user.login)
                response = self.url_open('/my')
                self.assertEqual(response.status_code, 200)
                document = html.fromstring(response.content)
                self.assertEqual(document.getroottree().getroot().get('lang'), expected)
                # The attribute names the language the page is really in: Arabic pages load the RTL styles.
                styles = ' '.join(document.xpath('//link[@rel="stylesheet"]/@href'))
                self.assertEqual('.rtl.' in styles, lang == 'ar_001', styles)


@tagged('post_install', '-at_install', 'jakh')
class TestEnglishDateLocale(TransactionCase):
    """English readable dates day first ("13 Nov"): the locale mapping ships in every bundle (17 November 2026)."""

    def test_staff_portal_and_public_bundles_carry_the_mapping(self):
        for bundle in ('web.assets_web', 'web.assets_frontend', 'mail.assets_public'):
            with self.subTest(bundle=bundle):
                js = self.env['ir.qweb']._get_asset_bundle(bundle, css=False).js().raw.decode()
                self.assertIn('jakhDateLocale', js)
                self.assertIn('"en-AE"', js)
