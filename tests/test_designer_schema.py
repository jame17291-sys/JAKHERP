"""Exercise the user-controlled layout boundary without an Odoo database."""
import copy
import importlib.util
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET

SPEC = importlib.util.spec_from_file_location('jakh_designer_schema', Path(__file__).resolve().parents[1] / 'addons/jakh_designer/schema.py')
schema = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(schema)


def layout():
    return {'schema': 1, 'tabs': [{'id': 'tab_details', 'label': 'تفاصيل & details', 'sections': [
        {'id': 'section_site', 'label': 'Site', 'fields': [
            {'id': 'field_site', 'label': 'Site <reference>', 'type': 'char', 'visibility': 'internal'},
            {'id': 'field_cost', 'label': 'Cost', 'type': 'float', 'visibility': 'financial'}]}]}]}


class TestDesignerSchema(unittest.TestCase):
    def test_detached_roundtrip_and_no_user_xpath(self):
        source = layout()
        cleaned = schema.validate_layout(source)
        self.assertEqual(cleaned, source)
        cleaned['tabs'][0]['label'] = 'changed'
        self.assertNotEqual(cleaned, source)
        xml = schema.inherited_arch(12, source)
        tree = ET.fromstring(xml)
        self.assertEqual(tree[0].attrib, {'expr': '/form/sheet', 'position': 'inside'})
        fields = tree.findall('.//field')
        self.assertEqual(fields[0].get('name'), 'x_jakh_d12_field_site')
        self.assertEqual(fields[0].get('string'), 'Site <reference>')
        self.assertEqual(fields[1].get('groups'), 'jakh_core.group_financial')
        self.assertEqual(tree.findall('.//button'), [])
        self.assertNotIn('position="replace"', xml)

    def test_reject_executable_unknown_and_unsafe_fields(self):
        for key in ['xpath', 'compute', 'domain', 'readonly', 'required', 'groups', 'on_change']:
            value = layout()
            value['tabs'][0]['sections'][0]['fields'][0][key] = '__import__("os")'
            with self.subTest(key=key), self.assertRaises(ValueError):
                schema.validate_layout(value)
        # A dropdown without choices or a link without a target is incomplete; the rest are unsupported.
        for field_type in ['many2one', 'binary', 'html', 'selection', 'python', 'one2many', 'many2many']:
            value = layout(); value['tabs'][0]['sections'][0]['fields'][0]['type'] = field_type
            with self.subTest(field_type=field_type), self.assertRaises(ValueError):
                schema.validate_layout(value)

    def test_identifier_uniqueness_and_bounds(self):
        for identifier in ['../field', 'name"/><button', 'x' * 25, 'FIELD', 'id with spaces']:
            value = layout(); value['tabs'][0]['sections'][0]['fields'][0]['id'] = identifier
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                schema.validate_layout(value)
        value = layout(); value['tabs'][0]['id'] = 'field_site'
        with self.assertRaises(ValueError): schema.validate_layout(value)
        value = layout(); value['schema'] = True
        with self.assertRaises(ValueError): schema.validate_layout(value)
        value = layout(); value['tabs'][0]['label'] = '\x00bad'
        with self.assertRaises(ValueError): schema.validate_layout(value)
        value = layout(); value['tabs'][0]['label'] = 'x' * 101
        with self.assertRaises(ValueError): schema.validate_layout(value)

    def test_export_contains_definitions_and_native_inheritance(self):
        source = layout()
        registered = {field['id']: copy.deepcopy(field) for field in schema.iter_fields(source)}
        registered['field_retained'] = {'id': 'field_retained', 'label': 'Retained', 'type': 'text', 'visibility': 'internal'}
        xml = schema.export_xml(12, 'My design', 'jakh.wbs', 'jakh_core.view_wbs_form', source, registered)
        tree = ET.fromstring(xml)
        records = tree.findall('./data/record')
        self.assertEqual(len(records), 4)
        self.assertIn('x_jakh_d12_field_retained', xml)
        self.assertEqual(records[-1].find("field[@name='inherit_id']").get('ref'), 'jakh_core.view_wbs_form')
        self.assertNotIn('<function', xml)
        self.assertNotIn('ir.access', xml)


    def test_dropdown_link_and_amount_fields(self):
        value = layout()
        value['tabs'][0]['sections'][0]['fields'] += [
            {'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'low', 'label': 'Low'}, {'value': 'high', 'label': 'High <!>'}]},
            {'id': 'field_engineer', 'label': 'Site engineer', 'type': 'many2one', 'visibility': 'internal',
             'target': 'res.users'},
            {'id': 'field_bond', 'label': 'Bond', 'type': 'monetary', 'visibility': 'financial'}]
        self.assertEqual(schema.validate_layout(value), value)
        tree = ET.fromstring(schema.inherited_arch(7, value))
        link = tree.find(".//field[@name='x_jakh_d7_field_engineer']")
        self.assertEqual(link.get('options'), "{'no_create': True}")
        exported = schema.export_xml(7, 'Contracts', 'jakh.project.contract', 'jakh_operations.contract_form', value, {
            'field_risk': value['tabs'][0]['sections'][0]['fields'][2],
            'field_engineer': value['tabs'][0]['sections'][0]['fields'][3],
            'field_bond': dict(value['tabs'][0]['sections'][0]['fields'][4], currency_field='currency_id')})
        self.assertIn("[('low', 'Low'), ('high', 'High &lt;!&gt;')]", exported)
        self.assertIn('<field name="relation">res.users</field>', exported)
        self.assertIn('<field name="currency_field">currency_id</field>', exported)

    def test_choices_and_link_targets_are_bounded(self):
        def with_field(extra):
            value = layout()
            value['tabs'][0]['sections'][0]['fields'][0] = {'id': 'field_x', 'label': 'X', 'visibility': 'internal', **extra}
            return value
        for options in ([], [{'value': 'Low', 'label': 'Low'}], [{'value': 'a', 'label': 'A'}, {'value': 'a', 'label': 'B'}],
                        [{'value': 'a', 'label': ''}], [{'value': 'a', 'label': 'A', 'colour': 'red'}],
                        [{'value': 'c%d' % index, 'label': 'C'} for index in range(31)], 'low,high'):
            with self.subTest(options=options), self.assertRaises(ValueError):
                schema.validate_layout(with_field({'type': 'selection', 'options': options}))
        for target in ('res.groups', 'ir.config_parameter', 'account.move', 'res.users.apikeys', ['res.partner']):
            with self.subTest(target=target), self.assertRaises(ValueError):
                schema.validate_layout(with_field({'type': 'many2one', 'target': target}))
        for extra in ({'type': 'char', 'options': [{'value': 'a', 'label': 'A'}]}, {'type': 'monetary', 'target': 'res.partner'},
                      {'type': 'selection', 'options': [{'value': 'a', 'label': 'A'}], 'target': 'res.partner'}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                schema.validate_layout(with_field(extra))


if __name__ == '__main__': unittest.main()
