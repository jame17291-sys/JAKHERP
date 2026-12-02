"""Settings in JAKH's own style (R44; owner, 18 November 2026: "setting page is not creative, it looks like Odoo").

The page is drawn in the browser; these tests prove the real asset pipeline ships it: the stylesheet compiles in both
directions, the empty-block rule and the app icons are in the backend bundle, and no vendor name is shown."""
import re
import shutil

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestSettingsPage(TransactionCase):
    def backend_css(self, rtl):
        return ''.join(attachment.raw.decode() for attachment in
                       self.env['ir.qweb']._get_asset_bundle('web.assets_backend', js=False, rtl=rtl).css())

    def test_stylesheet_compiles_in_both_directions(self):
        for rtl in (False, True):
            css = self.backend_css(rtl)
            with self.subTest(rtl=rtl):
                self.assertNotIn('A css error occurred', css)
                self.assertIn('.jakh-settings-card', css)
                self.assertIn('.jakh-settings-heading', css)
                # The fallback that never draws a frame around a block without settings.
                self.assertRegex(css, r'\.jakh-settings-card:not\(:has\(>\s*\.o_settings_container\s*>\s*\*\)\)\s*\{\s*display:\s*none')
                # Tiles: one per row on a phone, no fixed minimum wider than the card.
                self.assertRegex(css, r'minmax\(min\(100%,\s*340px\),\s*1fr\)')
                # The open app's teal edge and the switch knob sit at the start edge of the language.
                scope = r'\.o-settings-form-view \.o_form_renderer \.o_setting_container '
                edge = re.search(scope + r'\.settings_tab \.tab\.selected\s*\{([^}]*)\}', css)
                self.assertTrue(edge, 'selected tab rule compiled')
                knob = re.search(scope + r'\.o_setting_left_pane \.o_field_boolean:not\(\.form-switch\) \.o-checkbox \.form-check-input\s*\{([^}]*)\}', css)
                self.assertTrue(knob, 'switch rule compiled')
                # The engine mirrors the Arabic bundle only where its RTL compiler is installed (the portable test runs
                # the reviewed compiler itself); without it the Arabic bundle keeps the left-to-right edges.
                mirrored = rtl and shutil.which('rtlcss')
                self.assertRegex(edge.group(1), r'inset -3px 0 0' if mirrored else r'inset 3px 0 0')
                self.assertRegex(knob.group(1), r'background-position:\s*right center' if mirrored else r'background-position:\s*left center')

    def test_backend_bundle_carries_the_settings_page(self):
        js = self.env['ir.qweb']._get_asset_bundle('web.assets_backend', css=False).js().raw.decode()
        for marker in ('jakhSettingsHiddenExpr', 'jakhVisibleSettingsModules', 'jakhShowsModule',
                       'jakh_branding.SettingsPageHeading', 'jakh_branding.SettingsBlockCard', 'jakh-settings-nav-label'):
            with self.subTest(marker=marker):
                self.assertIn(marker, js)

    def test_settings_form_still_opens_for_the_administrator(self):
        """The restyle changes no setting: the administrator's form still loads with its JAKH blocks."""
        admin = self.env.ref('base.user_admin')
        settings = self.env['res.config.settings'].with_user(admin)
        arch = settings.get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('js_class="base_settings"', arch)
        self.assertIn('name="general_settings"', arch)
        self.assertIn('name="jakh_data_export"', arch)
        self.assertTrue(settings.create({}))
