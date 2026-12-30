"""Settings in JAKH's own style and without empty sections (R44, 18 November 2026).

Owner: "setting page is not creative, it looks like Odoo, localize it to JAKH ERP style"; of Maintenance: "there is
nothing displayed in the maintenance setting? why? follow best practices". Static checks of the templates, the
stylesheet (compiled, and through the reviewed RTL compiler when available) and the Maintenance block."""
import ast
import os
from pathlib import Path
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET

import polib

from test_label_layout import compiled_rules, sass

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / 'addons/jakh_branding'
RESOURCES = ROOT / 'addons/jakh_resources'
TEMPLATES = BRANDING / 'static/src/frontend_cleanup.xml'
SCRIPT = BRANDING / 'static/src/frontend_cleanup.js'
STYLES = BRANDING / 'static/src/settings_page.scss'
MAINTENANCE = RESOURCES / 'views/maintenance_settings_views.xml'
COMPILER = Path(os.environ.get('JAKH_RTLCSS', str(ROOT / 'deploy/rtlcss/node_modules/.bin/rtlcss')))
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None
RTL_CONFIG = NATIVE / 'odoo/addons/base/data/rtlcss.json' if NATIVE else None
TRANSLATED_ATTRIBUTES = ('placeholder', 'aria-label', 'title', 'alt', 'string', 'help')


def template(name):
    node = ET.parse(TEMPLATES).getroot().find(f"t[@t-name='{name}']")
    assert node is not None, name
    return node


def catalog(addon):
    return {entry.msgid: entry for entry in polib.pofile(str(ROOT / 'addons' / addon / 'i18n/ar.po'))}


def visible_strings(node):
    """Text and translated attributes of new template content (not the xpath expressions)."""
    strings = set()
    for element in node.iter():
        if element.tag in ('xpath', 'attribute', 'field'):
            continue
        for value in (element.text, *(element.get(name) for name in TRANSLATED_ATTRIBUTES)):
            if value and value.strip() and not value.strip().startswith('$'):
                strings.add(' '.join(value.split()))
    return strings


class TestSettingsTemplates(unittest.TestCase):
    def test_app_list_hides_apps_with_nothing_to_show_and_keeps_native_condition(self):
        for name, expr in (('jakh_branding.SettingsTabIcons', "//a[hasclass('tab')]"),
                           ('jakh_branding.SettingsMobileTabIcons', '//DropdownItem')):
            with self.subTest(template=name):
                xpath = next(node for node in template(name).findall('xpath') if node.get('expr') == expr)
                condition = xpath.find("attribute[@name='t-if']")
                self.assertEqual(condition.text, '!module.isVisible and this.jakhShowsModule(module)')

    def test_heading_names_the_app_and_keeps_the_scroll_area(self):
        heading = template('jakh_branding.SettingsPageHeading')
        self.assertEqual(heading.get('t-inherit'), 'web.SettingsPage')
        self.assertEqual(heading.get('t-inherit-mode'), 'extension')
        classes = heading.find("xpath[@expr=\"//div[hasclass('settings')]\"]/attribute[@name='class']")
        self.assertEqual(classes.get('add'), 'jakh-settings-page')
        self.assertNotIn('settings', classes.get('remove').split(), 'The scrolled area keeps its native class and ref')
        headers = heading.findall('.//header')
        self.assertEqual([header.get('t-if') or header.get('t-elif') for header in headers],
                         ['this.state.search.value', 'this.selectedModule()'])
        self.assertEqual(headers[1].find('.//h1').get('t-out'), 'this.selectedModule().string')
        self.assertEqual(headers[1].find(".//p[@class='jakh-settings-lead']").get('t-out'), 'this.jakhSettingsLead')

    def test_each_block_is_one_card_with_the_native_parts(self):
        card = template('jakh_branding.SettingsBlockCard')
        self.assertEqual(card.get('t-inherit'), 'web.SettingsBlock')
        wrap, move = card.findall('xpath')
        self.assertEqual(wrap.get('position'), 'replace')
        section = wrap.find('section')
        self.assertEqual((section.get('class'), section.text), ('jakh-settings-card', '$0'), 'The native container itself is wrapped')
        self.assertEqual(move.get('position'), 'before')
        self.assertEqual([(node.get('expr'), node.get('position')) for node in move], [('//h2', 'move'), ('//h3', 'move')])

    def test_search_field_says_what_it_searches(self):
        attributes = template('jakh_branding.SettingsSearchField').find('xpath')
        self.assertEqual({node.get('name'): node.text for node in attributes},
                         {'placeholder': 'Search settings', 'aria-label': 'Search settings'})

    def test_every_new_string_has_arabic_and_no_vendor_name(self):
        messages = catalog('jakh_branding')
        strings = set()
        for name in ('jakh_branding.SettingsTabIcons', 'jakh_branding.SettingsPageHeading', 'jakh_branding.SettingsSearchField'):
            strings |= visible_strings(template(name))
        for node in template('jakh_branding.SettingsSearchField').iter('attribute'):
            strings.add(node.text)
        tab_label = template('jakh_branding.SettingsTabIcons').find(".//attribute[@name='aria-label']")
        strings.add(tab_label.text)
        strings |= set(re.findall(r'_t\(\s*"([^"]+)"', SCRIPT.read_text()))
        self.assertGreaterEqual(len(strings), 7)
        for message in strings:
            with self.subTest(message=message):
                self.assertNotIn('Odoo', message)
                self.assertIn(message, messages)
                self.assertTrue(messages[message].msgstr)
                self.assertTrue(any(path.startswith('code:addons/jakh_branding/static/src/frontend_cleanup.')
                                    for path, _line in messages[message].occurrences))

    def test_stylesheet_is_in_the_backend_bundle_after_the_interior_standard(self):
        manifest = ast.literal_eval((BRANDING / '__manifest__.py').read_text())
        backend = manifest['assets']['web.assets_backend']
        self.assertEqual(manifest['version'], '20.0.1.22.11')
        self.assertLess(backend.index('jakh_branding/static/src/interior.scss'),
                        backend.index('jakh_branding/static/src/settings_page.scss'))
        # Comments may quote the owner; nothing the stylesheet draws names the vendor.
        self.assertNotIn('Odoo', re.sub(r'//[^\n]*', '', STYLES.read_text()))


@unittest.skipUnless(sass is not None, 'Optional libsass compiler is not installed')
class TestSettingsStylesheet(unittest.TestCase):
    ROOT_SELECTOR = 'body.o_web_client .o_base_settings_view.o-settings-form-view .o_form_renderer .o_setting_container'

    @classmethod
    def setUpClass(cls):
        cls.css = sass.compile(filename=str(STYLES), output_style='expanded')
        cls.rules = tuple(compiled_rules(cls.css))

    def declarations(self, selector, media=(), rules=None):
        found = {}
        for rule in rules or self.rules:
            if selector in rule.selectors and rule.media == media:
                found.update(rule.declarations)
        self.assertTrue(found, f'Missing compiled selector {selector!r} {media!r}')
        return found

    def test_blocks_are_cards_and_empty_blocks_draw_nothing(self):
        card = self.declarations(f'{self.ROOT_SELECTOR} .jakh-settings-card')
        self.assertEqual(card['background'], ('#fff', False))
        self.assertEqual(card['border-radius'], ('15px', False))
        for state in (':not(:has(> .o_settings_container > *))', ':not(:has(> .o_settings_container:not(.d-none)))'):
            with self.subTest(state=state):
                self.assertEqual(self.declarations(f'{self.ROOT_SELECTOR} .jakh-settings-card{state}')['display'], ('none', False))

    def test_settings_are_tiles_that_never_overflow_a_phone(self):
        grid = self.declarations(f'{self.ROOT_SELECTOR} .jakh-settings-card > .o_settings_container')
        self.assertEqual(grid['display'], ('grid', False))
        self.assertEqual(grid['grid-template-columns'], ('repeat(auto-fit, minmax(min(100%, 340px), 1fr))', False))
        phone = self.declarations(f'{self.ROOT_SELECTOR} .jakh-settings-card > .o_settings_container', ('(max-width: 767.98px)',))
        self.assertEqual(phone['grid-template-columns'], ('minmax(0, 1fr)', False))
        tile = self.declarations(f'{self.ROOT_SELECTOR} .jakh-settings-card .o_setting_box')
        self.assertEqual(tile['display'], ('flex', False))
        self.assertEqual(tile['max-width'], ('none', False))

    def test_switches_reuse_the_native_check_box(self):
        switch = self.declarations(f'{self.ROOT_SELECTOR} .o_setting_left_pane .o_field_boolean:not(.form-switch) .o-checkbox .form-check-input')
        self.assertEqual(switch['background-position'], ('left center', False))
        checked = self.declarations(f'{self.ROOT_SELECTOR} .o_setting_left_pane .o_field_boolean:not(.form-switch) .o-checkbox .form-check-input:checked')
        self.assertEqual(checked['background-position'], ('right center', False))

    @unittest.skipUnless(COMPILER.is_file() and RTL_CONFIG is not None and RTL_CONFIG.is_file(),
                         'Requires the reviewed rtlcss and JAKH_NATIVE_SOURCE')
    def test_arabic_mirrors_the_physical_edges_once(self):
        converted = subprocess.run([str(COMPILER), '-c', str(RTL_CONFIG), '-'], input=self.css, capture_output=True,
                                   text=True, check=True, timeout=30).stdout
        rtl = tuple(compiled_rules(converted))
        selected = self.declarations(f'{self.ROOT_SELECTOR} .settings_tab .tab.selected', rules=rtl)
        self.assertTrue(selected['box-shadow'][0].startswith('inset -3px 0 0'), selected['box-shadow'])
        switch = self.declarations(f'{self.ROOT_SELECTOR} .o_setting_left_pane .o_field_boolean:not(.form-switch) .o-checkbox', rules=rtl)
        self.assertEqual(switch['padding-right'], ('2.55em', False))
        self.assertEqual(switch['padding-left'], ('0', False))
        knob = self.declarations(f'{self.ROOT_SELECTOR} .o_setting_left_pane .o_field_boolean:not(.form-switch) .o-checkbox .form-check-input', rules=rtl)
        self.assertEqual(knob['background-position'], ('right center', False))
        grid = self.declarations(f'{self.ROOT_SELECTOR} .jakh-settings-card > .o_settings_container', rules=rtl)
        self.assertEqual(grid['grid-template-columns'], ('repeat(auto-fit, minmax(min(100%, 340px), 1fr))', False))


class TestMaintenanceSettingsBlock(unittest.TestCase):
    def test_block_offers_the_existing_lists_only(self):
        root = ET.parse(MAINTENANCE).getroot()
        (record,) = root.findall('record')
        self.assertEqual(record.find("field[@name='inherit_id']").get('ref'), 'maintenance.res_config_settings_view_form')
        xpath = record.find("field[@name='arch']/xpath")
        self.assertEqual((xpath.get('expr'), xpath.get('position')), ("//app[@name='maintenance']", 'inside'))
        (block,) = xpath.findall('block')
        self.assertTrue(block.get('title') and block.get('help'))
        self.assertIsNone(block.get('invisible'))
        targets = []
        for setting in block.findall('setting'):
            self.assertTrue(setting.get('string') and setting.get('help'))
            self.assertIsNone(setting.get('invisible'))
            self.assertEqual(setting.findall('.//field'), [], 'No new setting field')
            (button,) = setting.findall('button')
            self.assertEqual((button.get('type'), button.get('icon'), button.get('class')), ('action', 'east', 'btn-link'))
            targets.append(re.fullmatch(r'%\((.+)\)d', button.get('name')).group(1))
        self.assertEqual(targets, ['maintenance.maintenance_team_action_settings', 'maintenance.hr_equipment_category_action',
                                   'maintenance.hr_equipment_category_action', 'maintenance.hr_equipment_stage_action'])
        plant = block.find("setting[@id='jakh_plant_categories']/button")
        self.assertEqual(plant.get('context'), "{'search_default_jakh_categories': 1}")
        self.assertIn('name="jakh_categories"', (RESOURCES / 'views/plant_category_views.xml').read_text())
        manifest = ast.literal_eval((RESOURCES / '__manifest__.py').read_text())
        self.assertIn('views/maintenance_settings_views.xml', manifest['data'])
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (20, 0, 1, 22, 0))
        self.assertNotIn('menuitem', MAINTENANCE.read_text())

    def test_block_strings_have_arabic(self):
        messages = catalog('jakh_resources')
        strings = visible_strings(ET.parse(MAINTENANCE).getroot().find("record/field[@name='arch']"))
        self.assertEqual(len(strings), 14)
        for message in strings:
            with self.subTest(message=message):
                self.assertNotIn('Odoo', message)
                self.assertTrue(messages[message].msgstr)
                self.assertTrue(any(path.startswith('model_terms:ir.ui.view,arch_db:jakh_resources.maintenance_settings_setup')
                                    for path, _line in messages[message].occurrences))


if __name__ == '__main__':
    unittest.main()
