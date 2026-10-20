"""Presentation identity checks; no database or customer records are accessed.

Set JAKH_NATIVE_SOURCE to exercise the pinned framework's actual inheritance
engine. Native-source and RTL checks report skips if their optional tools are
absent; ordinary structural checks remain portable.
"""
import ast
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
from xml.etree import ElementTree as ET

from test_label_layout import compiled_rules, sass


ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / 'addons/jakh_branding'
NATIVE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None
COMPILER = Path(os.environ.get('JAKH_RTLCSS', str(ROOT / 'deploy/rtlcss/node_modules/.bin/rtlcss')))
HELP_ACTIONS = {
    'crm.crm_case_form_view_salesteams_opportunity',
    'stock.ir_module_module_action_delivery_provider_modules',
    'stock.action_location_form', 'stock.action_orderpoint',
    'account.action_bank_statement_tree', 'account.action_credit_statement_tree',
    'account.res_partner_action_supplier_bills', 'account.res_partner_action_customer',
    'account.res_partner_action_supplier', 'purchase.act_res_partner_2_supplier_invoices',
    'base.action_res_company_form', 'base.action_partner_form',
    'base.action_partner_customer_form', 'base.action_partner_supplier_form',
}


class TestIdentityPresentationBoundary(unittest.TestCase):
    def test_assets_and_data_are_registered_once(self):
        manifest = ast.literal_eval((BRANDING / '__manifest__.py').read_text())
        self.assertEqual(manifest['data'].count('views/ui_identity_views.xml'), 1)
        assets = manifest['assets']['web.assets_backend']
        for extension in ('js', 'xml', 'scss'):
            name = f'jakh_branding/static/src/ui_identity.{extension}'
            self.assertEqual(assets.count(name), 1, name)
        public = manifest['assets']['web.assets_frontend']
        for extension in ('js', 'xml'):
            name = f'jakh_branding/static/src/public_identity.{extension}'
            self.assertEqual(public.count(name), 1, name)

    def test_action_help_updates_cannot_modify_records_or_business_configuration(self):
        root = ET.parse(BRANDING / 'views/ui_identity_views.xml').getroot()
        actions = [record for record in root.findall('record')
                   if record.get('model') == 'ir.actions.act_window']
        self.assertEqual({record.get('id') for record in actions}, HELP_ACTIONS)
        for record in actions:
            with self.subTest(action=record.get('id')):
                self.assertEqual(len(record), 1)
                self.assertEqual(record[0].attrib, {'name': 'help', 'type': 'html'})
                self.assertNotRegex(''.join(record.itertext()), r'\bOdoo\b')
                self.assertFalse(record.findall('.//function'))
                self.assertFalse(record.findall('.//button'))
        # No record-wide search, database update or arbitrary DOM rewriting is
        # needed to change these named interface surfaces.
        javascript = (BRANDING / 'static/src/ui_identity.js').read_text()
        self.assertNotRegex(javascript, r'\b(?:MutationObserver|TreeWalker|innerHTML|textContent)\b')
        self.assertNotRegex(javascript, r'\b(?:orm|rpc)\s*\.|\bfetch\s*\(|\.replaceAll\s*\(')

    def test_svg_replacements_are_local_decorative_assets(self):
        for name in ('empty_records.svg', 'empty_inventory.svg', 'empty_ledger.svg'):
            with self.subTest(asset=name):
                path = BRANDING / 'static/img' / name
                root = ET.parse(path).getroot()
                self.assertEqual(root.tag, '{http://www.w3.org/2000/svg}svg')
                self.assertEqual(len(root.get('viewBox').split()), 4)
                for node in root.iter():
                    self.assertNotIn(node.tag.rsplit('}', 1)[-1],
                                     {'script', 'image', 'foreignObject', 'text', 'style'})
                    for attribute, value in node.attrib.items():
                        self.assertFalse(attribute.lower().startswith('on'))
                        self.assertNotIn('href', attribute)
                        self.assertNotIn('url(', value)


@unittest.skipUnless(sass is not None, 'Requires the optional libsass compiler')
class TestCompiledIdentityIllustrations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = sass.compile(filename=str(BRANDING / 'static/src/ui_identity.scss'),
                               output_style='expanded')
        cls.rules = tuple(compiled_rules(cls.css))

    def test_all_decorative_empty_help_sources_get_replacement_art(self):
        expected = {
            '.o_view_nocontent_smiling_face::before': 'empty_records.svg',
            '.o_view_nocontent_neutral_face::before': 'empty_records.svg',
            '.o_view_nocontent_empty_folder::before': 'empty_records.svg',
            '.o_view_nocontent_smiling_face.o_view_nocontent_stock::before': 'empty_inventory.svg',
            '.o_empty_folder_image::before': 'empty_records.svg',
            '.o_view_nocontent_barcode_scanner::before': 'empty_inventory.svg',
            '.o_view_nocontent_replenishment::before': 'empty_inventory.svg',
            '.o_view_nocontent_services_and_material::before': 'empty_inventory.svg',
            '.o_view_nocontent_multi_ledger': 'empty_ledger.svg',
        }
        actual = {selector: rule.declarations
                  for rule in self.rules for selector in rule.selectors}
        self.assertEqual(len(actual), len(expected))
        for ending, asset in expected.items():
            matches = [declarations for selector, declarations in actual.items()
                       if selector.endswith(' ' + ending)]
            with self.subTest(selector=ending):
                self.assertEqual(len(matches), 1)
                declarations = matches[0]
                self.assertIn(f'/jakh_branding/static/img/{asset}', declarations['background'][0])
                self.assertIn('/contain', declarations['background'][0].replace(' ', ''))
                self.assertEqual(declarations['max-width'], ('100%', False))
                self.assertEqual(declarations['content'], ('""', False))
        for selector, declarations in actual.items():
            self.assertTrue(selector.startswith('body.o_web_client '))
            self.assertNotRegex(selector, r'(?:^|[\s>])(?:img|input|button|a)(?:[\s.:[>]|$)')
            self.assertFalse({'color', 'font-size', 'visibility', 'filter', 'opacity',
                              'pointer-events', 'overflow'}.intersection(declarations))
        self.assertNotIn('/web/static/img/', self.css)
        self.assertNotIn('/stock/static/img/', self.css)

    @unittest.skipUnless(NATIVE and COMPILER.is_file(), 'Requires native RTL config and actual rtlcss')
    def test_native_rtl_compiler_preserves_direction_neutral_illustration_layout(self):
        config = NATIVE / 'odoo/addons/base/data/rtlcss.json'
        result = subprocess.run([str(COMPILER), '-c', str(config), '-'],
                                input=self.css, text=True, capture_output=True, check=True)
        before = [(rule.selectors, rule.declarations, rule.media) for rule in self.rules]
        after = [(rule.selectors, rule.declarations, rule.media)
                 for rule in compiled_rules(result.stdout)]
        self.assertEqual(after, before)


@unittest.skipUnless(NATIVE, 'Set JAKH_NATIVE_SOURCE for actual pinned-template inheritance')
class TestPinnedNativeIdentityInheritance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(NATIVE))
        from lxml import etree
        from odoo.tools.template_inheritance import apply_inheritance_specs
        # Registers the pinned engine's actual hasclass XPath extension.
        from odoo.addons.base.models.ir_ui_view import _hasclass
        cls.etree = etree
        cls.apply_specs = staticmethod(apply_inheritance_specs)
        cls.templates = {}
        cls.records = {}
        modules = {'base', 'base_setup', 'web', 'crm', 'project', 'stock', 'account', 'purchase', 'portal'}
        for module in modules:
            addon = NATIVE / 'odoo/addons' / module
            for path in addon.glob('static/src/**/*.xml'):
                for node in etree.parse(str(path)).xpath('//*[@t-name]'):
                    cls.templates[node.get('t-name')] = node
            for directory in ('views', 'data'):
                for path in (addon / directory).rglob('*.xml'):
                    for record in etree.parse(str(path)).xpath('//record[@id]'):
                        external_id = record.get('id')
                        if '.' not in external_id:
                            external_id = f'{module}.{external_id}'
                        cls.records[external_id] = record

    def test_source_matches_pinned_version(self):
        locked = json.loads((ROOT / 'vendor.lock.json').read_text())['odoo']['version']
        package_info = (NATIVE / 'PKG-INFO').read_text()
        self.assertRegex(package_info, rf'(?m)^Version: {re.escape(locked)}$')

    def test_owl_inheritance_runs_with_native_engine_and_preserves_template_identity(self):
        root = self.etree.parse(str(BRANDING / 'static/src/ui_identity.xml'))
        for extension in root.xpath('//*[@t-inherit]'):
            parent_name = extension.get('t-inherit')
            with self.subTest(template=parent_name):
                self.assertTrue(parent_name in self.templates, f'Missing native template: {parent_name}')
                native = copy.deepcopy(self.templates[parent_name])
                attributes = dict(native.attrib)
                result = self.apply_specs(native, copy.deepcopy(list(extension)))
                self.assertEqual(dict(result.attrib), attributes)
                content = ''.join(result.itertext())
                self.assertNotRegex(content, r'\bOdoo\b')
                if parent_name == 'crm.PromoteMailPluginsDialog':
                    self.assertFalse(result.xpath('.//iframe'))
                    self.assertEqual(len(result.xpath('.//Dialog')), 1)
                    self.assertEqual(result.xpath('.//a/@href'), ['/jakh/help'])
                elif parent_name == 'project.example.customerfeedback':
                    self.assertEqual(result.get('id'), self.templates[parent_name].get('id'))

    def test_named_action_overrides_resolve_to_native_window_actions(self):
        root = self.etree.parse(str(BRANDING / 'views/ui_identity_views.xml'))
        for override in root.xpath("//record[@model='ir.actions.act_window']"):
            external_id = override.get('id')
            with self.subTest(action=external_id):
                self.assertTrue(external_id in self.records, f'Missing native action: {external_id}')
                self.assertEqual(self.records[external_id].get('model'), 'ir.actions.act_window')
                self.assertEqual(override.xpath('field/@name'), ['help'])

    def test_native_form_conditions_and_action_buttons_survive_prose_changes(self):
        root = self.etree.parse(str(BRANDING / 'views/ui_identity_views.xml'))
        for override in root.xpath("//record[@model='ir.ui.view']"):
            parent_name = override.find("field[@name='inherit_id']").get('ref')
            with self.subTest(view=parent_name, override=override.get('id')):
                native_record = self.records[parent_name]
                arch = native_record.find("field[@name='arch']")
                native = copy.deepcopy(arch[0])
                extension = override.find("field[@name='arch']")
                before = [(node.tag, {key: value for key, value in node.attrib.items()
                                      if key != 'placeholder'})
                          for node in native.iter() if node.tag in {'field', 'button'}]
                conditions = [dict(node.attrib) for node in native.xpath(".//*[@invisible]")]
                result = self.apply_specs(native, copy.deepcopy(list(extension)))
                after = [(node.tag, {key: value for key, value in node.attrib.items()
                                     if key != 'placeholder'})
                         for node in result.iter() if node.tag in {'field', 'button'}]
                self.assertEqual(after, before)
                self.assertEqual([dict(node.attrib) for node in result.xpath(".//*[@invisible]")],
                                 conditions)

    def test_portal_key_prompt_changes_placeholder_without_touching_scopes_or_expiry(self):
        extension = self.etree.parse(str(BRANDING / 'static/src/public_identity.xml')).xpath('//*[@t-inherit]')[0]
        native = copy.deepcopy(self.templates[extension.get('t-inherit')])
        before = copy.deepcopy(native)
        result = self.apply_specs(native, copy.deepcopy(list(extension)))
        description = result.xpath(".//input[@name='description']")[0]
        self.assertEqual(description.get('placeholder'), 'e.g. "Project integration"')
        description.set('placeholder', before.xpath(".//input[@name='description']/@placeholder")[0])
        self.assertEqual(self.etree.tostring(result), self.etree.tostring(before))


if __name__ == '__main__':
    unittest.main()
