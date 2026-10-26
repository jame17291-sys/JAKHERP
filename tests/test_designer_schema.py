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


    def conditional(self):
        value = layout()
        value['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'low', 'label': 'Low'}, {'value': 'high', 'label': 'High'}]},
            {'id': 'field_reason', 'label': "Why it's high", 'type': 'char', 'visibility': 'internal',
             'show_if': {'field': 'field_risk', 'operator': '=', 'value': 'high'},
             'require_if': {'field': 'field_risk', 'operator': '=', 'value': 'high'}},
            {'id': 'field_note', 'label': 'Note', 'type': 'text', 'visibility': 'internal',
             'show_if': {'field': 'state', 'operator': '!=', 'value': 'draft'}, 'require_if': 'always'},
            {'id': 'field_owner', 'label': 'Owner', 'type': 'many2one', 'visibility': 'internal', 'target': 'res.users',
             'show_if': {'field': 'field_reason', 'operator': 'set'}},
            {'id': 'field_cost', 'label': 'Cost', 'type': 'float', 'visibility': 'financial',
             'require_if': {'field': 'field_cost_flag', 'operator': '=', 'value': True}},
            {'id': 'field_cost_flag', 'label': "Costed", 'type': 'boolean', 'visibility': 'financial'}]
        return value

    def test_show_and_require_conditions_become_view_expressions(self):
        value = self.conditional()
        self.assertEqual(schema.validate_layout(value), value)
        tree = ET.fromstring(schema.inherited_arch(9, value))
        node = {item.get('name'): item for item in tree.findall('.//field')}
        self.assertEqual(node['x_jakh_d9_field_reason'].get('invisible'), "not (x_jakh_d9_field_risk == 'high')")
        self.assertEqual(node['x_jakh_d9_field_reason'].get('required'), "x_jakh_d9_field_risk == 'high'")
        self.assertEqual(node['x_jakh_d9_field_note'].get('invisible'), "not (state != 'draft')")
        self.assertEqual(node['x_jakh_d9_field_note'].get('required'), 'True')
        self.assertEqual(node['x_jakh_d9_field_owner'].get('invisible'), 'not (x_jakh_d9_field_reason)')
        self.assertEqual(node['x_jakh_d9_field_cost'].get('required'), 'x_jakh_d9_field_cost_flag == True')
        self.assertIsNone(node['x_jakh_d9_field_risk'].get('invisible'))
        for text in ("it's", 'say "x"', 'back\\slash'):
            quoted = self.conditional()
            quoted['tabs'][0]['sections'][0]['fields'][3]['show_if'] = {'field': 'field_reason', 'operator': '=', 'value': text}
            with self.subTest(text=text), self.assertRaises(ValueError):
                schema.validate_layout(quoted)
        plain = self.conditional()
        plain['tabs'][0]['sections'][0]['fields'][3]['show_if'] = {'field': 'field_reason', 'operator': '=', 'value': 'Late delivery'}
        expression = ET.fromstring(schema.inherited_arch(9, plain)).find(".//field[@name='x_jakh_d9_field_owner']").get('invisible')
        self.assertEqual(expression, "not (x_jakh_d9_field_reason == 'Late delivery')")

    def test_conditions_are_bounded_to_suitable_fields_and_values(self):
        bad = [
            (1, 'show_if', {'field': 'field_reason', 'operator': 'set'}),                    # itself
            (1, 'show_if', {'field': 'field_missing', 'operator': 'set'}),                   # unknown
            (1, 'show_if', {'field': 'field_cost', 'operator': '=', 'value': 3}),            # internal on financial
            (1, 'show_if', {'field': 'field_risk', 'operator': '=', 'value': 'medium'}),     # not a choice
            (1, 'show_if', {'field': 'field_risk', 'operator': '>', 'value': 'high'}),       # no such operator
            (1, 'show_if', {'field': 'field_risk', 'operator': 'set', 'value': 'high'}),     # set takes no value
            (1, 'show_if', {'field': 'field_risk', 'operator': '='}),                        # = needs a value
            (1, 'show_if', {'field': 'field_note', 'operator': 'set'}),                      # long text
            (1, 'show_if', {'field': 'field_owner', 'operator': '=', 'value': 5}),           # link: set / empty only
            (4, 'require_if', {'field': 'field_cost_flag', 'operator': 'set'}),              # checkbox: = only
            (4, 'require_if', {'field': 'field_cost_flag', 'operator': '=', 'value': 'yes'}),
            (1, 'show_if', {'field': 'state', 'operator': '=', 'value': 'Draft; drop'}),
            (1, 'show_if', {'field': 'field_risk', 'operator': '=', 'value': 'high', 'colour': 'red'}),
            (1, 'show_if', 'field_risk == "high"'),
            (1, 'require_if', 'sometimes'),
        ]
        for index, key, condition in bad:
            value = self.conditional()
            value['tabs'][0]['sections'][0]['fields'][index][key] = condition
            with self.subTest(key=key, condition=condition), self.assertRaises(ValueError):
                schema.validate_layout(value)


    def test_screen_definitions_are_bounded_to_reviewed_menus_roles_and_published_columns(self):
        screen = {'schema': 1, 'label': 'Site visitors', 'title_label': 'Visitor', 'menu': 'custom',
                  'readers': ['auditor', 'quality'], 'editors': ['quality'], 'columns': ['field_reason']}
        cleaned = schema.validate_screen(screen, ['field_reason', 'field_fee'])
        self.assertEqual(cleaned['readers'], ['quality', 'auditor'], 'roles keep the reviewed order')
        plant = schema.validate_screen(dict(screen, readers=['plant', 'storekeeper'], editors=['plant']), ['field_reason'])
        self.assertEqual((plant['readers'], plant['editors']), (['storekeeper', 'plant'], ['plant']))
        self.assertEqual(schema.screen_model(4), 'x_jakh_s4')
        for change in ({'menu': 'administration'}, {'menu': 'projects'}, {'readers': []}, {'editors': []},
                       {'readers': ['quality'], 'editors': ['planner']}, {'readers': ['auditor'], 'editors': ['auditor']},
                       {'readers': ['quality', 'quality']}, {'readers': ['base.group_system']}, {'columns': ['field_other']},
                       {'columns': ['f%d' % index for index in range(9)]}, {'label': ''}, {'title_label': 'x' * 101},
                       {'schema': 2}, {'domain': "[(1, '=', 1)]"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                schema.validate_screen(dict(screen, **change), ['field_reason'] + ['f%d' % index for index in range(9)])
        with self.assertRaises(ValueError):
            schema.validate_screen(screen, [])   # before publication a list shows only the title

    def test_screen_views_have_a_title_company_archive_and_chatter(self):
        screen = {'schema': 1, 'label': 'Site <visitors>', 'title_label': 'Visitor', 'menu': 'custom',
                  'readers': ['everyone'], 'editors': ['everyone'], 'columns': ['field_fee', 'field_reason']}
        registered = {'field_reason': {'visibility': 'internal'}, 'field_fee': {'visibility': 'financial'}}
        arches = schema.screen_arches(3, screen, 7, registered, 'مؤرشف')
        form, listing, search = (ET.fromstring(arches[kind]) for kind in ('form', 'list', 'search'))
        self.assertEqual(form.get('string'), 'Site <visitors>')
        self.assertTrue(form.findall('./sheet'), 'Form Designer extends /form/sheet')
        self.assertEqual([node.get('name') for node in form.iter('field')], ['x_name', 'x_company_id', 'x_active'])
        self.assertIsNotNone(form.find('./chatter'))
        self.assertEqual([(node.get('name'), node.get('groups')) for node in listing.iter('field')], [
            ('x_name', None), ('x_jakh_d7_field_fee', 'jakh_core.group_financial'),
            ('x_jakh_d7_field_reason', 'base.group_user'), ('x_company_id', 'base.group_multi_company')])
        self.assertEqual(search.find('filter').get('string'), 'مؤرشف')
        self.assertEqual(form.findall('.//button'), [])
        with self.assertRaises(ValueError):
            schema.screen_arches(3, screen)   # no columns before its form has published fields

if __name__ == '__main__': unittest.main()
