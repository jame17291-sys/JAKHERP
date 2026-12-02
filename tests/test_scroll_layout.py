"""Keep the dashboard and module navigation independently scrollable."""
import ast
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree as ET

from test_label_layout import compiled_rules, sass


ADDONS = Path(__file__).resolve().parents[1] / 'addons'
DASHBOARD = 'body.o_web_client > .o_action_manager > .jakh-dashboard.o_action'
NATIVE_ACTION = 'html .o_web_client > .o_action_manager > .o_action'
NATIVE_MOBILE_ACTION = f'{NATIVE_ACTION}:not(.o_action_delegate_scroll)'


def action_specificity(selector):
    """Specificity for these pinned native/custom action selectors only."""
    selector = re.sub(r':not\(([^()]*)\)', r'\1', selector)
    if any(character in selector for character in '[:#'):
        raise AssertionError('Unsupported selector in action-specificity fixture')
    classes = len(re.findall(r'\.[\w-]+', selector))
    rest = re.sub(r'\.[\w-]+', '', selector)
    elements = re.findall(r'\b[a-zA-Z][\w-]*\b', rest)
    return 0, classes, len(elements)


@unittest.skipUnless(sass is not None, 'Optional libsass compiler is not installed')
class TestCompiledScrollLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = tuple(compiled_rules(sass.compile(
            filename=str(ADDONS / 'jakh_core/static/src/theme.scss'), output_style='expanded',
        )))
        cls.home = tuple(compiled_rules(sass.compile(
            filename=str(ADDONS / 'jakh_core/static/src/home.scss'), output_style='expanded',
        )))
        cls.sidebar = tuple(compiled_rules(sass.compile(
            filename=str(ADDONS / 'jakh_branding/static/src/sidebar.scss'), output_style='expanded',
        )))

    def declarations(self, rules, selector, media=()):
        matching = [rule for rule in rules if rule.media == media and selector in rule.selectors]
        self.assertTrue(matching, f'Missing compiled selector {selector!r} in {media!r}')
        result = {}
        for rule in matching:
            for name, declaration in rule.declarations.items():
                if name not in result or declaration[1] or not result[name][1]:
                    result[name] = declaration
        return result

    def test_home_area_and_report_hub_own_scrolling_without_flex_shrink(self):
        for kind in ('jakh-home', 'jakh-area'):
            selector = f'body.o_web_client > .o_action_manager > .{kind}.o_action'
            declarations = self.declarations(self.home, selector)
            for name, value in {'display': 'block', 'height': '100%', 'min-height': '0',
                                'min-width': '0', 'overflow-y': 'auto', 'overflow-x': 'hidden',
                                'scrollbar-width': 'auto', 'scrollbar-gutter': 'stable'}.items():
                self.assertEqual(declarations.get(name), (value, False), (kind, name))
            self.assertGreater(action_specificity(selector), action_specificity(NATIVE_ACTION))
            self.assertEqual(action_specificity(selector), action_specificity(NATIVE_MOBILE_ACTION))
            self.assertEqual(self.declarations(self.home, selector + '::-webkit-scrollbar')['display'], ('block', False))
        template = ET.parse(ADDONS / 'jakh_core/static/src/home.xml')
        hub = template.find("./t[@t-name='jakh_core.ReportHub']/main")
        self.assertIn('jakh-area', hub.get('class').split())
        self.assertIn('o_action', hub.get('class').split())

    def test_every_jakh_page_root_owns_its_scrolling(self):
        """18 November 2026: My Work > Documentation could not be scrolled below "Terms and calculations": its
        root had overflow but not the action's full height. Every JAKH client action that renders its own content
        (a template root carrying o_action) is a scroll root, through one shared rule."""
        selector = 'body.o_web_client > .o_action_manager > .jakh-scroll-root.o_action'
        declarations = self.declarations(self.home, selector)
        for name, value in {'display': 'block', 'height': '100%', 'min-height': '0', 'min-width': '0',
                            'overflow-y': 'auto', 'overflow-x': 'hidden'}.items():
            self.assertEqual(declarations.get(name), (value, False), name)
        self.assertEqual(action_specificity(selector), action_specificity(DASHBOARD))
        covered = {'jakh-scroll-root', 'jakh-home', 'jakh-area', 'jakh-dashboard'}
        roots = []
        for path in sorted(ADDONS.glob('*/static/src/**/*.xml')):
            for template in ET.parse(path).getroot().iter('t'):
                if not template.get('t-name'):
                    continue
                for child in template:
                    classes = (child.get('class') or '').split()
                    if 'o_action' in classes:
                        roots.append((path.relative_to(ADDONS).as_posix(), template.get('t-name')))
                        self.assertTrue(covered & set(classes), (path.name, template.get('t-name'), classes))
        names = {name for _path, name in roots}
        self.assertLessEqual({'jakh_core.Guides', 'jakh_core.DataCentre', 'jakh_core.Dashboard', 'jakh_core.Home', 'jakh_core.Approvals',
                              'jakh_designer.FormDesigner', 'jakh_designer.ScreenBuilder'}, names, roots)

    def test_scroll_boxes_hold_what_they_scroll(self):
        """R44 fix (18 November 2026): My Approvals and the construction dashboards scrolled sideways on a phone (595
        to 906 px at 390 px) although their tables scroll in their own boxes: a header's screen-reader label
        (.visually-hidden, position: absolute) escaped the unpositioned boxes. Every JAKH page root and table box is
        positioned, through one shared rule."""
        roots = [f'body.o_web_client > .o_action_manager > .{kind}.o_action'
                 for kind in ('jakh-home', 'jakh-area', 'jakh-scroll-root', 'jakh-dashboard')]
        boxes = ['.o_action_manager .jakh-overview', '.o_action_manager .jakh-overview-table-wrap'] + [
            f'.o_action_manager .{kind} .table-responsive'
            for kind in ('jakh-home', 'jakh-area', 'jakh-scroll-root', 'jakh-dashboard', 'jakh-overview')]
        for selector in roots + boxes:
            self.assertEqual(self.declarations(self.home, selector).get('position'), ('relative', False), selector)
        # Each sideways table box in a JAKH screen is one of those boxes.
        for path in sorted(ADDONS.glob('*/static/src/**/*.xml')):
            for classes in re.findall(r'class="([^"]*table-(?:responsive|wrap)[^"]*)"', path.read_text()):
                self.assertTrue({'table-responsive', 'jakh-overview-table-wrap'} & set(classes.split()), (path.name, classes))
        # The construction dashboards' table starts every cell of a row on one line, as every list does: on a phone
        # its names wrap, and middle-aligned figures floated below them.
        overview = tuple(compiled_rules(sass.compile(
            filename=str(ADDONS / 'jakh_operations/static/src/construction_overview.scss'), output_style='expanded')))
        for selector in ('.jakh-overview-table-wrap th', '.jakh-overview-table-wrap td'):
            self.assertEqual(self.declarations(overview, selector).get('vertical-align'), ('top', False), selector)
        # Its figures share one right edge in Arabic too, as the native lists keep them (the RTL compiler leaves it).
        self.assertEqual(self.declarations(overview, '.jakh-overview-table-wrap .jakh-number').get('text-align'), ('right', False))
        self.assertIn('/*rtl:ignore*/ text-align: right;',
                      (ADDONS / 'jakh_operations/static/src/construction_overview.scss').read_text())

    def test_dashboard_is_a_constrained_natural_flow_scroll_container(self):
        declarations = self.declarations(self.theme, DASHBOARD)
        for name, value in {
            'display': 'block', 'height': '100%', 'min-height': '0', 'min-width': '0',
            'overflow-y': 'auto', 'overflow-x': 'hidden',
            'scrollbar-width': 'auto', 'scrollbar-gutter': 'stable',
        }.items():
            self.assertEqual(declarations.get(name), (value, False), name)
        # Do not restore the old min-height:100% or flex-column section sizing
        # through a shorter or responsive rule.
        for rule in self.theme:
            if any(selector in ('.jakh-dashboard', DASHBOARD) for selector in rule.selectors):
                if 'min-height' in rule.declarations:
                    self.assertEqual(rule.declarations['min-height'][0], '0')
                if 'display' in rule.declarations:
                    self.assertEqual(rule.declarations['display'][0], 'block')

    def test_override_beats_native_desktop_and_ties_mobile_specificity(self):
        # The old .jakh-dashboard rule lost against the native three-class
        # selector. Mobile adds a class through :not(); equal specificity is
        # intentional because JAKH's normal backend assets load after web.
        self.assertEqual(action_specificity(DASHBOARD), (0, 4, 1))
        self.assertGreater(action_specificity(DASHBOARD), action_specificity(NATIVE_ACTION))
        self.assertEqual(action_specificity(DASHBOARD), action_specificity(NATIVE_MOBILE_ACTION))
        manifest = ast.literal_eval((ADDONS / 'jakh_core/__manifest__.py').read_text())
        self.assertIn('web', manifest['depends'])
        self.assertIn('jakh_core/static/src/theme.scss', manifest['assets']['web.assets_backend'])
        self.assertFalse(any(isinstance(asset, (list, tuple)) and
                             'jakh_core/static/src/theme.scss' in asset
                             for asset in manifest['assets']['web.assets_backend']))

    def test_desktop_scrollbars_are_not_hidden_by_native_action_rules(self):
        scrollbar = self.declarations(self.theme, f'{DASHBOARD}::-webkit-scrollbar')
        self.assertEqual(scrollbar.get('display'), ('block', False))
        self.assertEqual(scrollbar.get('width'), ('10px', False))
        self.assertIn('background', self.declarations(self.theme, f'{DASHBOARD}::-webkit-scrollbar-thumb'))
        self.assertIn('background', self.declarations(self.theme, f'{DASHBOARD}::-webkit-scrollbar-track'))
        for rule in self.theme:
            if any(selector.startswith(DASHBOARD) for selector in rule.selectors):
                self.assertNotEqual(rule.declarations.get('scrollbar-width', ('', False))[0], 'none')
                self.assertNotEqual(rule.declarations.get('display', ('', False))[0], 'none')

    def test_sidebar_nav_scrolls_with_stationary_brand_and_footer(self):
        sidebar = self.declarations(self.sidebar, '.jakh_sidebar')
        for name, value in {'position': 'fixed', 'inset-block': '0', 'min-height': '0',
                            'display': 'flex', 'flex-direction': 'column'}.items():
            self.assertEqual(sidebar.get(name), (value, False), name)
        nav = self.declarations(self.sidebar, '.jakh_sidebar_navigation')
        for name, value in {'flex': '1 1 auto', 'min-height': '0', 'overflow-y': 'auto',
                            'overflow-x': 'hidden'}.items():
            self.assertEqual(nav.get(name), (value, False), name)
        for selector in ('.jakh_sidebar_brand', '.jakh_sidebar_footer'):
            self.assertEqual(self.declarations(self.sidebar, selector).get('flex-shrink'), ('0', False))

    def test_scrolling_changes_are_not_applied_to_other_actions_or_the_page(self):
        for rule in self.theme:
            for selector in rule.selectors:
                if '.o_action_manager' in selector:
                    self.assertTrue(selector == DASHBOARD or selector.startswith(f'{DASHBOARD}::'), selector)
                if any(rule.declarations.get(name, ('', False))[0] in ('auto', 'scroll')
                       for name in ('overflow', 'overflow-y')):
                    self.assertEqual(selector, DASHBOARD)
        for rule in self.sidebar:
            for selector in rule.selectors:
                if selector.startswith('body') and '.o_action_manager' not in selector and ' ' not in selector:
                    # The existing mobile drawer lock is deliberate. No global
                    # page scrolling is enabled to work around the dashboard.
                    for name in ('overflow', 'overflow-y'):
                        self.assertNotIn(rule.declarations.get(name, ('', False))[0], ('auto', 'scroll'))
                if selector.endswith('> .o_action_manager'):
                    self.assertFalse({'overflow', 'overflow-y', 'overflow-x'}.intersection(rule.declarations))


class TestDashboardScrollTarget(unittest.TestCase):
    def test_native_action_class_and_keyboard_focus_target_remain_on_dashboard_root(self):
        tree = ET.parse(ADDONS / 'jakh_core/static/src/dashboard.xml')
        template = tree.find("t[@t-name='jakh_core.Dashboard']")
        main = template.find('main')
        self.assertIsNotNone(main)
        self.assertTrue({'jakh-dashboard', 'o_action'}.issubset(main.get('class', '').split()))
        self.assertEqual(main.get('tabindex'), '-1')
        self.assertIsNotNone(main.find("section[@aria-labelledby='jakh-modules-heading']"))
        self.assertIsNotNone(main.find(".//section[@aria-labelledby='jakh-overview-heading']"))
        self.assertIsNotNone(main.find(".//footer[@class='jakh-dashboard-footer']"))


if __name__ == '__main__':
    unittest.main()
