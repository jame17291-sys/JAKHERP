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
        # (Files, 'binary', are supported since R44: see test_r44_files_defaults_lists_and_filters.)
        for field_type in ['many2one', 'html', 'selection', 'python', 'one2many', 'many2many']:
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



    # ------------------------------------------------------------------ R44

    def test_r44_arabic_text_conditions_are_written_without_escapes(self):
        """Bug 5: repr() wrote a right-to-left mark or a zero-width joiner as \\u200f, which the web
        client's expression reader decodes only in u'' strings, so the condition never matched."""
        value = self.conditional()
        text = 'نعم\u200f\u200dتم'
        value['tabs'][0]['sections'][0]['fields'][3]['show_if'] = {'field': 'field_reason', 'operator': '=', 'value': text}
        expression = ET.fromstring(schema.inherited_arch(9, value)).find(".//field[@name='x_jakh_d9_field_owner']").get('invisible')
        self.assertEqual(expression, "not (x_jakh_d9_field_reason == '%s')" % text)
        self.assertNotIn('\\', expression)
        self.assertEqual(schema.literal(text), "'%s'" % text)
        self.assertEqual(schema.literal(3), '3')
        self.assertEqual(schema.literal(True), 'True')
        for bad in ("it's", 'a\\b', '\ud800', 'line\nbreak'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                schema.literal(bad)

    def test_r44_fields_shown_only_when_each_other_is_filled_in_are_refused(self):
        """Bug 6: two fields could hide each other forever."""
        value = self.conditional()
        fields = value['tabs'][0]['sections'][0]['fields']
        fields[0]['show_if'] = {'field': 'field_owner', 'operator': 'set'}      # risk <- owner <- reason <- risk
        fields[1]['show_if'] = {'field': 'field_risk', 'operator': '=', 'value': 'high'}
        with self.assertRaises(ValueError) as caught:
            schema.validate_layout(value)
        self.assertIn('would ever show', str(caught.exception))
        two = self.conditional()
        two['tabs'][0]['sections'][0]['fields'][0]['show_if'] = {'field': 'field_reason', 'operator': 'set'}
        with self.assertRaises(ValueError):
            schema.validate_layout(two)
        # A chain is fine, and so is a required-when cycle (one of them must be filled in).
        chain = self.conditional()
        chain['tabs'][0]['sections'][0]['fields'][0]['require_if'] = {'field': 'field_reason', 'operator': 'set'}
        self.assertTrue(schema.validate_layout(chain))
        self.assertEqual(schema.show_cycle({'a': {'show_if': {'field': 'b'}}, 'b': {'show_if': {'field': 'c'}}, 'c': {}}), [])

    def test_r44_arabic_labels_help_and_terms(self):
        value = layout()
        value['tabs'][0]['label_ar'] = 'تفاصيل'
        value['tabs'][0]['sections'][0]['label_ar'] = 'الموقع'
        field = value['tabs'][0]['sections'][0]['fields'][0]
        field.update(label_ar='مرجع الموقع', help='Where the work happens', help_ar='مكان العمل')
        value['tabs'][0]['sections'][0]['fields'].append({'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
            'options': [{'value': 'low', 'label': 'Low', 'label_ar': 'منخفض'}, {'value': 'high', 'label': 'High', 'label_ar': ''}]})
        cleaned = schema.validate_layout(value)
        self.assertEqual(cleaned['tabs'][0]['sections'][0]['fields'][2]['options'][1], {'value': 'high', 'label': 'High'},
                         'an empty Arabic label is left out')
        self.assertEqual(schema.arch_terms(value), {'تفاصيل & details': 'تفاصيل', 'Site': 'الموقع', 'Site <reference>': 'مرجع الموقع'})
        for key, bad in (('label_ar', 'x' * 101), ('help', 'x' * 301), ('help_ar', '\x00'), ('colour', 'red')):
            broken = layout(); broken['tabs'][0]['sections'][0]['fields'][0][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                schema.validate_layout(broken)

    def test_r44_files_defaults_lists_and_filters(self):
        value = layout()
        fields = value['tabs'][0]['sections'][0]['fields']
        fields[0].update(default='North gate', in_list=True, in_search=True)
        fields[1].update(default=12.5, in_list=True)
        fields += [{'id': 'field_file', 'label': 'Permit scan', 'type': 'binary', 'visibility': 'internal'},
                   {'id': 'field_done', 'label': 'Done', 'type': 'boolean', 'visibility': 'internal', 'default': True, 'in_search': True},
                   {'id': 'field_due', 'label': 'Due', 'type': 'date', 'visibility': 'internal', 'in_search': True}]
        self.assertEqual(schema.validate_layout(value), value)
        form = ET.fromstring(schema.inherited_arch(4, value))
        file_node = form.find(".//field[@name='x_jakh_d4_field_file']")
        self.assertEqual(file_node.get('filename'), 'x_jakh_d4_field_file_fname')
        self.assertEqual(form.find(".//field[@name='x_jakh_d4_field_file_fname']").get('invisible'), 'True')
        listing = ET.fromstring(schema.list_arch(4, value))
        self.assertEqual(listing[0].get('expr'), '/list')
        self.assertEqual([(node.get('name'), node.get('optional'), node.get('groups')) for node in listing.iter('field')],
                         [('x_jakh_d4_field_site', 'show', 'base.group_user'), ('x_jakh_d4_field_cost', 'show', 'jakh_core.group_financial')])
        search = ET.fromstring(schema.search_arch(4, value))
        self.assertEqual([node.get('name') for node in search.iter('field')], ['x_jakh_d4_field_site'])
        filters = {node.get('name'): node for node in search.iter('filter')}
        self.assertEqual(filters['jakh_x_jakh_d4_field_done'].get('domain'), "[('x_jakh_d4_field_done', '=', True)]")
        self.assertEqual(filters['jakh_x_jakh_d4_field_due'].get('date'), 'x_jakh_d4_field_due')
        self.assertIsNone(schema.list_arch(4, layout()))
        bad = [({'type': 'binary', 'in_list': True}, 'file column'), ({'type': 'binary', 'in_search': True}, 'file filter'),
               ({'type': 'text', 'in_list': True}, 'long text column'), ({'type': 'date', 'default': '2026-01-01'}, 'date default'),
               ({'type': 'binary', 'default': 'x'}, 'file default'), ({'type': 'integer', 'default': 1.5}, 'decimal in whole number'),
               ({'type': 'char', 'in_list': 'yes'}, 'flag not boolean')]
        for change, why in bad:
            broken = layout(); broken['tabs'][0]['sections'][0]['fields'][0].update(change)
            with self.subTest(why=why), self.assertRaises(ValueError):
                schema.validate_layout(broken)
        conditional = self.conditional()
        conditional['tabs'][0]['sections'][0]['fields'][3]['show_if'] = {'field': 'field_file', 'operator': 'set'}
        conditional['tabs'][0]['sections'][0]['fields'].append({'id': 'field_file', 'label': 'File', 'type': 'binary', 'visibility': 'internal'})
        with self.assertRaises(ValueError):
            schema.validate_layout(conditional)   # a file is never a condition
        choice = layout()
        choice['tabs'][0]['sections'][0]['fields'][0] = {'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
            'options': [{'value': 'low', 'label': 'Low'}], 'default': 'medium'}
        with self.assertRaises(ValueError):
            schema.validate_layout(choice)

    def test_r44_sections_placed_in_original_tabs_or_after_original_fields(self):
        value = layout()
        value['tabs'][0]['sections'][0]['place'] = {'after': 'partner_id'}
        value['tabs'][0]['sections'].append({'id': 'section_extra', 'label': 'Extra', 'fields': [
            {'id': 'field_extra', 'label': 'Extra', 'type': 'char', 'visibility': 'internal'}], 'place': {'page': 'other_info'}})
        value['tabs'].append({'id': 'tab_more', 'label': 'More', 'sections': [{'id': 'section_more', 'label': 'More', 'fields': [
            {'id': 'field_more', 'label': 'More', 'type': 'char', 'visibility': 'internal'}]}]})
        tree = ET.fromstring(schema.inherited_arch(5, value))
        targets = [(node.get('expr'), node.get('position')) for node in tree.findall('./xpath')]
        self.assertEqual(targets, [('/form/sheet', 'inside'), ("//field[@name='partner_id'][not(ancestor::field)]", 'after'),
                                   ("//page[@name='other_info']", 'inside')])
        notebook_pages = tree.findall('./xpath/notebook/page')
        self.assertEqual([page.get('string') for page in notebook_pages], ['More'], 'only unplaced sections fill Studio tabs')
        after = tree.findall('./xpath')[1]
        self.assertEqual([node.get('name') for node in after], ['x_jakh_d5_field_site', 'x_jakh_d5_field_cost'])
        for place in ({'after': "x'] | //button[@name='"}, {'page': 'Other Info'}, {'before': 'name'}, {'page': 'a', 'after': 'b'}, 'name'):
            broken = layout(); broken['tabs'][0]['sections'][0]['place'] = place
            with self.subTest(place=place), self.assertRaises(ValueError):
                schema.validate_layout(broken)

    def test_r44_original_fields_renamed_hidden_or_limited_to_roles(self):
        value = layout()
        value['existing'] = [{'name': 'client_order_ref', 'label': 'Client reference', 'label_ar': 'مرجع العميل'},
                             {'name': 'note', 'hide': True}, {'name': 'origin', 'roles': ['quality', 'manager']}]
        cleaned = schema.validate_layout(value)
        self.assertEqual(cleaned['existing'][2]['roles'], ['manager', 'quality'], 'roles keep the reviewed order')
        tree = ET.fromstring(schema.inherited_arch(6, value))
        attributes = {node.get('expr'): {item.get('name'): item.text for item in node} for node in tree.findall('./xpath')
                      if node.get('position') == 'attributes'}
        self.assertEqual(attributes["//field[@name='client_order_ref'][not(ancestor::field)]"], {'string': 'Client reference'})
        self.assertEqual(attributes["//field[@name='note'][not(ancestor::field)]"], {'invisible': 'True'})
        self.assertEqual(attributes["//field[@name='origin'][not(ancestor::field)]"],
                         {'groups': 'jakh_core.group_manager,jakh_core.group_quality,base.group_system'})
        self.assertEqual(schema.arch_terms(value)['Client reference'], 'مرجع العميل')
        for existing in ([{'name': 'note'}], [{'name': 'note', 'hide': True, 'roles': ['quality']}], [{'name': 'note', 'roles': ['everyone']}],
                         [{'name': 'note', 'roles': ['base.group_system']}], [{'name': 'note', 'label_ar': 'ملاحظة'}],
                         [{'name': 'Note', 'hide': True}], [{'name': 'note', 'hide': True}, {'name': 'note', 'hide': True}],
                         [{'name': 'note', 'hide': 'yes'}], [{'name': 'note', 'required': '0'}]):
            broken = layout(); broken['existing'] = existing
            with self.subTest(existing=existing), self.assertRaises(ValueError):
                schema.validate_layout(broken)

    def test_r44_preview_shows_unpublished_fields_as_placeholders(self):
        value = self.conditional()
        tree = ET.fromstring(schema.inherited_arch(9, value, published={'field_risk'}))
        self.assertEqual([node.get('name') for node in tree.iter('field')], ['x_jakh_d9_field_risk'])
        self.assertEqual(len(tree.findall('.//div')), 5)
        self.assertNotIn('invisible', tree.find('.//field').attrib)

    def test_r44_links_are_limited_to_the_record_company(self):
        value = layout()
        value['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_partner', 'label': 'Consultant', 'type': 'many2one', 'visibility': 'internal', 'target': 'res.partner'},
            {'id': 'field_user', 'label': 'Engineer', 'type': 'many2one', 'visibility': 'internal', 'target': 'res.users'}]
        tree = ET.fromstring(schema.inherited_arch(3, value, 'company_id', ('res.partner', 'project.project')))
        nodes = {node.get('name'): node for node in tree.iter('field')}
        self.assertEqual(nodes['x_jakh_d3_field_partner'].get('domain'), "[('company_id', 'in', [company_id, False])]")
        self.assertIsNone(nodes['x_jakh_d3_field_user'].get('domain'))
        self.assertIsNone(ET.fromstring(schema.inherited_arch(3, value)).find('.//field').get('domain'))

    def test_r44_screen_statuses_numbers_cards_calendar_and_search(self):
        screen = {'schema': 1, 'label': 'Toolbox talks', 'label_ar': 'محادثات السلامة', 'title_label': 'Topic', 'menu': 'custom',
                  'readers': ['everyone'], 'editors': ['everyone'], 'columns': ['field_date', 'field_crew'],
                  'stages': [{'value': 'planned', 'label': 'Planned', 'label_ar': 'مخطط'}, {'value': 'done', 'label': 'Done'}],
                  'numbering': {'prefix': 'TBT-'}, 'calendar': 'field_date'}
        registered = {'field_date': {'type': 'date', 'visibility': 'internal', 'label': 'Talk date'},
                      'field_crew': {'type': 'integer', 'visibility': 'internal', 'label': 'Crew'},
                      'field_signed': {'type': 'boolean', 'visibility': 'internal', 'label': 'Signed'},
                      'field_sheet': {'type': 'binary', 'visibility': 'internal', 'label': 'Sheet'}}
        arches = schema.screen_arches(8, screen, 2, registered, 'مؤرشف')
        self.assertEqual(sorted(arches), ['calendar', 'form', 'kanban', 'list', 'search'])
        form = ET.fromstring(arches['form'])
        self.assertEqual(form.find('./header/field').attrib, {'name': 'x_stage', 'widget': 'statusbar', 'options': "{'clickable': '1'}"})
        self.assertEqual(form.find('.//field[@name="x_number"]').get('readonly'), 'True')
        self.assertTrue(form.findall('./sheet'))
        listing = ET.fromstring(arches['list'])
        self.assertEqual([node.get('name') for node in listing.iter('field')],
                         ['x_number', 'x_name', 'x_jakh_d2_field_date', 'x_jakh_d2_field_crew', 'x_stage', 'x_company_id'])
        search = ET.fromstring(arches['search'])
        self.assertEqual([node.get('name') for node in search.iter('field')], ['x_name', 'x_number', 'x_jakh_d2_field_crew', 'x_stage'])
        self.assertEqual({node.get('name') for node in search.iter('filter')},
                         {'jakh_x_jakh_d2_field_date', 'jakh_x_jakh_d2_field_signed', 'archived', 'group_stage'})
        kanban = ET.fromstring(arches['kanban'])
        self.assertEqual(kanban.get('default_group_by'), 'x_stage')
        self.assertEqual([node.get('name') for node in kanban.iter('field')], ['x_number', 'x_name', 'x_jakh_d2_field_date', 'x_jakh_d2_field_crew'])
        self.assertEqual(ET.fromstring(arches['calendar']).get('date_start'), 'x_jakh_d2_field_date')
        plain = dict(screen, columns=[]); [plain.pop(key) for key in ('stages', 'numbering', 'calendar')]
        arches = schema.screen_arches(8, plain, 2, registered)
        self.assertNotIn('calendar', arches)
        self.assertIsNone(ET.fromstring(arches['form']).find('./header'))
        self.assertIsNone(ET.fromstring(arches['kanban']).get('default_group_by'))
        for change in ({'stages': [{'value': 'a', 'label': 'A'}, {'value': 'a', 'label': 'B'}]},
                       {'stages': [{'value': 'Done', 'label': 'Done'}]}, {'stages': [{'value': 's%d' % n, 'label': 'S'} for n in range(13)]},
                       {'numbering': {'prefix': 'tbt-'}}, {'numbering': {'prefix': 'TOO-LONG-PREFIX'}}, {'numbering': {'prefix': 'A', 'padding': 9}},
                       {'calendar': 'field_crew'}, {'calendar': 'field_missing'}, {'label_ar': 'x' * 101}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                schema.validate_screen(dict(screen, **change), list(registered), ['field_date'])


if __name__ == '__main__': unittest.main()
