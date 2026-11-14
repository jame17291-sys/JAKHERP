"""The top bar beside the JAKH sidebar never widens the page or hides behind the menu button."""
import ast
from pathlib import Path
import re
import unittest

from test_label_layout import compiled_rules, sass

ADDONS = Path(__file__).resolve().parents[1] / 'addons'
NAVBAR = 'body.o_web_client.jakh-sidebar-enabled .o_main_navbar'
PHONE = ('(max-width: 767px)',)
COMPACT = ('(min-width: 768px) and (max-width: 1199.98px)',)
NARROW = ('(min-width: 768px) and (max-width: 899.98px)',)


def compile_rules(relative):
    css = sass.compile(filename=str(ADDONS / relative), output_style='expanded')
    # Font declarations are not selector rules; the layout rules are what matter here.
    return tuple(compiled_rules(re.sub(r'@font-face\s*\{[^}]*\}', '', css)))


@unittest.skipUnless(sass is not None, 'Optional libsass compiler is not installed')
class TestTopBarLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sidebar = compile_rules('jakh_branding/static/src/sidebar.scss')
        cls.readability = compile_rules('jakh_branding/static/src/readability.scss')
        cls.view_as = compile_rules('jakh_branding/static/src/view_as.scss')
        cls.home = compile_rules('jakh_core/static/src/home.scss')
        cls.ai = compile_rules('jakh_ai/static/src/ai_panel.scss')

    def value(self, rules, selector, name, media=()):
        values = [rule.declarations[name] for rule in rules
                  if rule.media == media and selector in rule.selectors and name in rule.declarations]
        self.assertTrue(values, f'Missing {selector} {name} in {media}')
        return values[-1]

    def test_bar_never_widens_the_page_beside_the_fixed_sidebar(self):
        self.assertEqual(self.value(self.sidebar, NAVBAR, 'min-width'), ('0', False))
        self.assertEqual(self.value(self.sidebar, NAVBAR, 'overflow-x'), ('clip', False))
        self.assertEqual(self.value(self.sidebar, f'{NAVBAR} .o_switch_company_menu .oe_topbar_name', 'max-width'),
                         ('180px', False))

    def test_phone_bar_clears_the_fixed_menu_button_after_readability_padding(self):
        manifest = ast.literal_eval((ADDONS / 'jakh_branding/__manifest__.py').read_text())
        assets = manifest['assets']['web.assets_backend']
        # readability.scss loads later with equal specificity, so it must carry the phone gap itself.
        self.assertLess(assets.index('jakh_branding/static/src/sidebar.scss'),
                        assets.index('jakh_branding/static/src/readability.scss'))
        self.assertEqual(self.value(self.readability, NAVBAR, 'padding-inline'), ('22px', False))
        self.assertEqual(self.value(self.readability, NAVBAR, 'padding-inline', PHONE), ('60px 8px', False))
        toggle = '.jakh_sidebar_mobile_toggle'
        self.assertEqual(self.value(self.sidebar, toggle, 'inset-inline-start', PHONE), ('8px', False))
        self.assertEqual(self.value(self.sidebar, toggle, 'width', PHONE), ('40px', False))

    def test_buttons_compact_in_stages_on_narrower_windows(self):
        self.assertEqual(self.value(self.home, '.jakh-search-button', 'min-width'), ('200px', False))
        self.assertEqual(self.value(self.home, '.jakh-search-button', 'min-width', COMPACT), ('0', False))
        self.assertEqual(self.value(self.home, '.jakh-search-button kbd', 'display', COMPACT), ('none', False))
        self.assertEqual(self.value(self.home, '.jakh-search-button .jakh-search-label', 'display', NARROW), ('none', False))
        wide = ('(max-width: 1199.98px)',)
        for rules, selector in ((self.ai, '.o_main_navbar .jakh_ai_button .jakh_ai_trigger_text'),
                                (self.view_as, '.o_main_navbar .jakh_view_as_label'),
                                (self.view_as, '.o_main_navbar .jakh_view_as_button span')):
            with self.subTest(selector=selector):
                self.assertEqual(self.value(rules, selector, 'display', wide), ('none', False))


if __name__ == '__main__':
    unittest.main()
