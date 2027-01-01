"""R44 Studio: the review's bugs and risks, and the new form and screen features (18 November 2026)."""
import json
from unittest.mock import patch

from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools.safe_eval import safe_eval

from ..models.designer import CONTROL_FIELDS, TARGETS

AR = 'ar_001'


@tagged('post_install', '-at_install', 'jakh', 'jakh_designer')
class TestStudioR44(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang(AR)
        cls.other_company = cls.env['res.company'].create({'name': 'Studio R44 second company'})
        companies = cls.env.company | cls.other_company

        def user(login, *groups):
            return cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': login, 'login': login, 'active': True,
                'group_ids': [Command.set([cls.env.ref(xmlid).id for xmlid in ('base.group_user', *groups)])],
                'company_id': cls.env.company.id, 'company_ids': [Command.set(companies.ids)]})
        # TransactionCase's uid1 is the inactive system identity; real calls run as enrolled people.
        cls.admin = user('studio-r44-admin', 'jakh_core.group_platform_owner')
        cls.editor = user('studio-r44-editor', 'jakh_core.group_quality')
        cls.reader = user('studio-r44-reader', 'jakh_core.group_planner')

    def designs(self, lang='en_US'):
        return self.env['jakh.designer.design'].with_user(self.admin).with_context(
            lang=lang, allowed_company_ids=(self.env.company | self.other_company).ids)

    def screens(self, lang='en_US'):
        return self.env['jakh.designer.screen'].with_user(self.admin).with_context(
            lang=lang, allowed_company_ids=(self.env.company | self.other_company).ids)

    def publish(self, model, fields_, **layout_extra):
        api = self.designs()
        design = api.create_design(model)
        layout = dict(design['layout'], **layout_extra)
        layout['tabs'][0]['sections'][0]['fields'] = fields_
        saved = api.save_draft(design['id'], design['version'], layout)
        return api, api.publish_design(design['id'], saved['version'], True, True)

    def field(self, model, design_id, key):
        return self.env['ir.model.fields'].search([('model', '=', model), ('name', '=', 'x_jakh_d%d_%s' % (design_id, key))])

    def screen(self, **definition):
        api = self.screens()
        screen = api.create_screen('Toolbox talks')
        saved = api.save_screen(screen['id'], screen['version'], dict(screen['definition'], readers=['quality', 'planner'],
                                                                        editors=['quality'], **definition))
        return api, api.publish_screen(saved['id'], saved['version'], True)

    # ------------------------------------------------------------------ bugs

    def test_bug1_rename_reaches_every_list_filter_picker_and_export(self):
        api, published = self.publish('jakh.wbs', [
            {'id': 'field_site', 'label': 'Site reference', 'type': 'char', 'visibility': 'internal'},
            {'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'low', 'label': 'Low'}, {'value': 'high', 'label': 'High'}]}])
        layout = published['layout']
        site, risk = layout['tabs'][0]['sections'][0]['fields']
        site.update(label='Site code', label_ar='رمز الموقع', help='The client site code', help_ar='رمز موقع العميل')
        risk['options'][1].update(label='Severe', label_ar='شديد')
        saved = api.save_draft(published['id'], published['version'], layout)
        api.publish_design(published['id'], saved['version'], True)
        name = 'x_jakh_d%d_field_site' % published['id']
        metadata = self.field('jakh.wbs', published['id'], 'field_site')
        self.assertEqual(metadata.with_context(lang='en_US').field_description, 'Site code')
        self.assertEqual(metadata.with_context(lang=AR).field_description, 'رمز الموقع')
        # Lists, filters, exports and the report/automation pickers read the field's own description.
        self.assertEqual(self.env['jakh.wbs'].with_context(lang='en_US').fields_get([name])[name]['string'], 'Site code')
        self.assertEqual(self.env['jakh.wbs'].with_context(lang=AR).fields_get([name])[name]['string'], 'رمز الموقع')
        self.assertEqual(self.env['jakh.wbs'].with_context(lang=AR).fields_get([name])[name]['help'], 'رمز موقع العميل')
        risk_name = 'x_jakh_d%d_field_risk' % published['id']
        self.assertEqual(dict(self.env['jakh.wbs'].with_context(lang=AR).fields_get([risk_name])[risk_name]['selection'])['high'], 'شديد')
        record = self.env['jakh.designer.design'].browse(published['id'])
        self.assertEqual(record.registered_fields['field_site']['label'], 'Site code')
        self.assertEqual(record.registered_fields['field_site']['label_ar'], 'رمز الموقع')
        self.assertIn('<field name="field_description">Site code</field>', api.export_design(published['id'])['xml'])
        # A choice's value never changes; its label may.
        layout = api.create_design('jakh.wbs')['layout']
        layout['tabs'][0]['sections'][0]['fields'][1]['options'][1]['value'] = 'severe'
        with self.assertRaises(ValidationError):
            api.save_draft(published['id'], record.version, layout)

    def test_bug1_screen_columns_follow_a_rename(self):
        api, screen = self.screen()
        designs = self.designs()
        design = designs.create_design(screen['model'])
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [{'id': 'crew', 'label': 'Crew size', 'type': 'integer', 'visibility': 'internal'}]
        published = designs.publish_design(design['id'], designs.save_draft(design['id'], design['version'], layout)['version'], True)
        current = api.browse(screen['id'])._payload()
        api.publish_screen(screen['id'], api.save_screen(screen['id'], current['version'], dict(current['definition'], columns=['crew']))['version'], True)
        layout = published['layout']
        layout['tabs'][0]['sections'][0]['fields'][0]['label'] = 'Workers present'
        designs.publish_design(design['id'], designs.save_draft(design['id'], published['version'], layout)['version'], True)
        self.assertEqual(api.browse(screen['id'])._payload()['fields'][0]['label'], 'Workers present')
        listing = self.env[screen['model']].with_user(self.editor).get_views([(False, 'list')])
        self.assertEqual(listing['models'][screen['model']]['fields']['x_jakh_d%d_crew' % design['id']]['string'], 'Workers present')

    def test_bug3_restoring_a_version_asks_before_replacing_a_saved_draft(self):
        api, published = self.publish('jakh.document', [{'id': 'field_a', 'label': 'A', 'type': 'char', 'visibility': 'internal'}])
        first = published['published_revision_id']
        layout = published['layout']
        layout['tabs'][0]['sections'][0]['fields'].append({'id': 'field_b', 'label': 'B', 'type': 'char', 'visibility': 'internal'})
        draft = api.save_draft(published['id'], published['version'], layout)
        self.assertTrue(draft['draft_pending'])
        with self.assertRaises(UserError):
            api.revert_design(published['id'], draft['version'], first, True)
        self.assertEqual(len(api.browse(published['id']).draft_layout['tabs'][0]['sections'][0]['fields']), 2, 'the draft is kept')
        restored = api.revert_design(published['id'], draft['version'], first, True, True)
        self.assertEqual(len(restored['layout']['tabs'][0]['sections'][0]['fields']), 1)
        self.assertFalse(restored['draft_pending'])
        # "Restore original form" keeps the draft, so it needs no confirmation.
        disabled = api.revert_design(published['id'], restored['version'], False, True)
        self.assertFalse(disabled['published_revision_id'])

    def test_bug4_open_records_sets_the_company_so_a_new_record_saves(self):
        api, screen = self.screen()
        self.assertTrue(screen['action_id'])
        designs = self.designs()
        design = designs.create_design(screen['model'])
        self.assertEqual(designs.records_action(design['id']), screen['action_id'])
        action = self.env['ir.actions.act_window'].browse(screen['action_id'])
        context = safe_eval(action.context, {'allowed_company_ids': [self.other_company.id, self.env.company.id]})
        self.assertEqual(context, {'default_x_company_id': self.other_company.id})
        Records = self.env[screen['model']].with_user(self.editor).with_context(
            allowed_company_ids=[self.other_company.id, self.env.company.id], **context)
        record = Records.create({'x_name': 'Working at height'})
        self.assertEqual(record.x_company_id, self.other_company)
        business = designs.records_action(designs.create_design('jakh.document')['id'])
        self.assertEqual((business['res_model'], business['type']), ('jakh.document', 'ir.actions.act_window'))

    def test_bug5_arabic_text_conditions_keep_their_marks_in_the_view(self):
        text = 'عاجل‏'
        api, published = self.publish('jakh.estimate', [
            {'id': 'field_note', 'label': 'Note', 'type': 'char', 'visibility': 'internal'},
            {'id': 'field_reason', 'label': 'Reason', 'type': 'char', 'visibility': 'internal',
             'show_if': {'field': 'field_note', 'operator': '=', 'value': text}}])
        view = api.browse(published['id']).published_revision_id.view_id
        node = etree.fromstring(view.arch_db).xpath('//field[@name="x_jakh_d%d_field_reason"]' % published['id'])[0]
        self.assertEqual(node.get('invisible'), "not (x_jakh_d%d_field_note == '%s')" % (published['id'], text))
        self.assertNotIn('\\u', view.arch_db)

    def test_bug6_fields_hiding_each_other_are_refused(self):
        api = self.designs()
        design = api.create_design('jakh.document')
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_a', 'label': 'A', 'type': 'char', 'visibility': 'internal', 'show_if': {'field': 'field_b', 'operator': 'set'}},
            {'id': 'field_b', 'label': 'B', 'type': 'char', 'visibility': 'internal', 'show_if': {'field': 'field_a', 'operator': 'set'}}]
        with self.assertRaises(ValidationError):
            api.save_draft(design['id'], design['version'], layout)

    def test_bug7_fixed_labels_and_history_in_arabic(self):
        api, screen = self.screen()
        model = screen['model']
        fields_ = self.env[model].with_context(lang=AR).fields_get(['x_company_id', 'x_active'])
        self.assertEqual(fields_['x_company_id']['string'], 'الشركة')
        self.assertEqual(fields_['x_active']['string'], 'نشط')
        designs = self.designs(AR)
        published = self.publish('jakh.document', [{'id': 'field_a', 'label': 'A', 'type': 'char', 'visibility': 'internal'}])[1]
        history = designs.create_design('jakh.document')['history']
        self.assertEqual(history[0]['operation'], 'publish')
        self.assertEqual(history[0]['operation_label'], 'نُشر الإصدار')
        self.assertTrue(published)

    # ------------------------------------------------------------------ risks

    def test_required_always_on_existing_records_needs_confirmation(self):
        project = self.env['project.project'].create({'name': 'Required risk', 'company_id': self.env.company.id})
        self.env['jakh.document'].create({'name': 'Old drawing', 'code': 'REQ-1', 'project_id': project.id})
        api = self.designs()
        design = api.create_design('jakh.document')
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [{'id': 'field_permit', 'label': 'Permit', 'type': 'char',
                                                       'visibility': 'internal', 'require_if': 'always'}]
        saved = api.save_draft(design['id'], design['version'], layout)
        self.assertEqual([warning['label'] for warning in saved['warnings']], ['Permit'])
        self.assertGreaterEqual(saved['warnings'][0]['records'], 1)
        with self.assertRaises(UserError):
            api.publish_design(design['id'], saved['version'], True)
        published = api.publish_design(design['id'], saved['version'], True, True)
        self.assertFalse(published['warnings'], 'once published as required, nothing new to confirm')

    def test_links_are_limited_to_the_record_company(self):
        api, published = self.publish('jakh.document', [
            {'id': 'field_vendor', 'label': 'Vendor', 'type': 'many2one', 'visibility': 'internal', 'target': 'res.partner'}])
        arch = self.env['jakh.document'].with_user(self.admin).get_views([(False, 'form')])['views']['form']['arch']
        node = etree.fromstring(arch).xpath('//field[@name="x_jakh_d%d_field_vendor"]' % published['id'])[0]
        self.assertEqual(node.get('domain'), "[('company_id', 'in', [company_id, False])]")

    def test_amount_follows_a_financial_only_currency(self):
        api = self.designs()
        self.assertTrue(self.env['jakh.estimate']._fields['currency_id'].groups, 'tender studies show their currency to finance only')
        entry = next(item for item in api.get_catalog()['models'] if item['model'] == 'jakh.estimate')
        self.assertTrue(entry['amounts_financial_only'])
        design = api.create_design('jakh.estimate')
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [{'id': 'field_bond', 'label': 'Bond', 'type': 'monetary', 'visibility': 'internal'}]
        with self.assertRaises(ValidationError):
            api.save_draft(design['id'], design['version'], layout)
        layout['tabs'][0]['sections'][0]['fields'][0]['visibility'] = 'financial'
        self.assertTrue(api.save_draft(design['id'], design['version'], layout))

    def test_studio_shortcuts_never_compile_forms_on_page_load(self):
        View = type(self.env['ir.ui.view'])
        with patch.object(View, '_get_combined_arch', side_effect=AssertionError('compiled a form')):
            result = self.designs().studio_models()
        self.assertIn('jakh.estimate', result['forms'])
        self.assertEqual(sorted(result['forms']), sorted({entry['model'] for entry in self.designs().get_catalog()['models']}))

    def test_catalog_compiles_each_form_once(self):
        View = type(self.env['ir.ui.view'])
        original = View._get_combined_arch
        calls = []

        def counted(view):
            calls.append(view.id)
            return original(view)
        with patch.object(View, '_get_combined_arch', counted):
            self.designs().get_catalog()
        self.assertEqual(len(calls), len(set(calls)), 'each base form is compiled once per catalog')

    # ------------------------------------------------------------------ forms

    def test_sections_inside_original_tabs_and_after_original_fields(self):
        api = self.designs()
        design = api.create_design('sale.order')
        original = design['original']
        page = next(item['name'] for item in original['pages'])
        after = next(item['name'] for item in original['fields'] if item['name'] == 'payment_term_id') \
            if any(item['name'] == 'payment_term_id' for item in original['fields']) else original['fields'][0]['name']
        layout = design['layout']
        layout['tabs'][0]['sections'] = [
            {'id': 'section_after', 'label': 'Site', 'place': {'after': after},
             'fields': [{'id': 'field_gate', 'label': 'Gate', 'type': 'char', 'visibility': 'internal'}]},
            {'id': 'section_page', 'label': 'Handover', 'place': {'page': page},
             'fields': [{'id': 'field_handover', 'label': 'Handover note', 'type': 'text', 'visibility': 'internal'}]}]
        saved = api.save_draft(design['id'], design['version'], layout)
        api.publish_design(design['id'], saved['version'], True)
        arch = self.env.ref('sale.view_order_form')._get_combined_arch()
        gate = arch.xpath('//field[@name="x_jakh_d%d_field_gate"]' % design['id'])[0]
        self.assertEqual(gate.getprevious().get('name'), after)
        self.assertTrue(arch.xpath('//page[@name="%s"]//field[@name="x_jakh_d%d_field_handover"]' % (page, design['id'])))
        self.assertFalse(arch.xpath('//notebook[@name="jakh_designer_%d"]' % design['id']), 'no empty Studio tabs')
        self.assertTrue(arch.xpath('//button[@name="action_confirm"]'))
        bad = json.loads(json.dumps(layout))
        bad['tabs'][0]['sections'][0]['place'] = {'after': 'order_line'}
        with self.assertRaises(ValidationError):
            api.save_draft(design['id'], api.browse(design['id']).version, bad)

    def test_a_new_box_stands_where_the_preview_shows_it_on_every_form(self):
        api = self.designs()
        for model, (label, xmlid) in TARGETS.items():
            design = api.create_design(model)
            # The last named boxes of the page are those that a page with two columns moves.
            for after in {design['original']['fields'][0]['name'], design['original']['fields'][-1]['name'],
                          *(item['name'] for item in design['original']['fields'] if item['name'] == 'required_date')}:
                with self.subTest(model=model, after=after), self.cr.savepoint() as savepoint:
                    layout = json.loads(json.dumps(design['layout']))
                    layout['tabs'][0]['sections'] = [{'id': 'section_after', 'label': 'Site', 'place': {'after': after},
                                                      'fields': [{'id': 'field_gate', 'label': 'Gate', 'type': 'char', 'visibility': 'internal'}]}]
                    saved = api.save_draft(design['id'], design['version'], layout)
                    api.publish_design(design['id'], saved['version'], True)
                    arch = self.env.ref(xmlid).with_context(lang='en_US')._get_combined_arch()
                    gate = arch.xpath('//field[@name="x_jakh_d%d_field_gate"]' % design['id'])[0]
                    self.assertEqual(gate.getprevious().get('name'), after)
                    savepoint.rollback()

    def test_a_site_engineer_fills_a_box_added_to_the_purchase_request(self):
        """The box could be typed in, and saving was refused: the form lets site engineers change quantities only."""
        api, design = self.publish('jakh.purchase.request', [{'id': 'field_gate', 'label': 'Gate', 'type': 'char', 'visibility': 'internal'}])
        name = 'x_jakh_d%d_field_gate' % design['id']
        engineer = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Studio engineer', 'login': 'studio-r44-engineer',
            'group_ids': [Command.set([self.env.ref('base.group_user').id, self.env.ref('jakh_core.group_technical').id])]})
        project = self.env['project.project'].create({
            'name': 'Studio project', 'company_id': self.env.company.id, 'privacy_visibility': 'employees'})
        project.message_subscribe(engineer.partner_id.ids)
        wbs = self.env['jakh.wbs'].create({'name': 'Studio works', 'code': 'ST-1', 'project_id': project.id})
        request = self.env['jakh.purchase.request'].with_user(engineer).create({
            'name': 'Studio request', 'project_id': project.id, 'wbs_id': wbs.id, 'material_plan_reference': 'Plan'})
        request.write({name: 'Gate 4'})
        self.assertEqual(request[name], 'Gate 4')
        with self.assertRaises(AccessError):
            request.write({name: 'Gate 5', 'wbs_id': wbs.id})

    def test_rename_hide_and_roles_keep_business_controls(self):
        api = self.designs()
        design = api.create_design('jakh.document')
        fields_ = {item['name']: item for item in design['original']['fields']}
        protected = [item for item in fields_.values() if item['protected']]
        free = [item for item in fields_.values() if not item['protected'] and item['roles']]
        self.assertTrue(protected and free, fields_)
        for item in protected:
            self.assertIn(item['protected'], ('required', 'control', 'rule'))
            field = self.env['jakh.document']._fields[item['name']]
            if field.required and item['name'] not in CONTROL_FIELDS:
                self.assertEqual(item['protected'], 'required')
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = []
        layout['existing'] = [{'name': protected[0]['name'], 'hide': True}]
        with self.assertRaises(ValidationError):
            api.save_draft(design['id'], design['version'], layout)
        layout['existing'] = [{'name': protected[0]['name'], 'label': 'Renamed control', 'label_ar': 'اسم جديد'},
                              {'name': free[0]['name'], 'roles': ['quality']}]
        if len(free) > 1:
            layout['existing'].append({'name': free[1]['name'], 'hide': True})
        saved = api.save_draft(design['id'], design['version'], layout)
        published = api.publish_design(design['id'], saved['version'], True)
        base = self.env.ref(TARGETS['jakh.document'][1])
        arch = base.with_context(lang='en_US')._get_combined_arch()
        node = arch.xpath('//field[@name="%s"][not(ancestor::field)]' % protected[0]['name'])[0]
        self.assertEqual(node.get('string'), 'Renamed control')
        self.assertIn('jakh_core.group_quality', arch.xpath('//field[@name="%s"][not(ancestor::field)]' % free[0]['name'])[0].get('groups'))
        ar = self.env['jakh.document'].with_user(self.admin).with_context(lang=AR).get_views([(base.id, 'form')])['views']['form']['arch']
        self.assertIn('اسم جديد', ar)
        # The planner (not quality) no longer sees the limited field; the editor (quality) does.
        planner = self.env['jakh.document'].with_user(self.reader).get_views([(base.id, 'form')])['views']['form']['arch']
        quality = self.env['jakh.document'].with_user(self.editor).get_views([(base.id, 'form')])['views']['form']['arch']
        limited = '//field[@name="%s"][not(ancestor::field)]' % free[0]['name']
        self.assertFalse(etree.fromstring(planner).xpath(limited))
        self.assertTrue(etree.fromstring(quality).xpath(limited))
        self.assertTrue(published['published_revision_id'])
        # The published renames, roles and hides are not mistaken for the original form's own: publishing again works.
        again = api.create_design('jakh.document')
        self.assertEqual({item['name']: item['label'] for item in again['original']['fields']}[protected[0]['name']], protected[0]['label'])
        self.assertTrue({item['name']: item for item in again['original']['fields']}[free[0]['name']]['roles'])
        saved = api.save_draft(design['id'], again['version'], again['layout'])
        self.assertTrue(api.publish_design(design['id'], saved['version'], True)['published_revision_id'])

    def test_lists_search_help_defaults_and_files(self):
        api, published = self.publish('jakh.document', [
            {'id': 'field_gate', 'label': 'Gate', 'label_ar': 'البوابة', 'type': 'char', 'visibility': 'internal',
             'in_list': True, 'in_search': True, 'default': 'North gate', 'help': 'Where deliveries arrive'},
            {'id': 'field_checked', 'label': 'Checked', 'type': 'boolean', 'visibility': 'internal', 'in_search': True, 'default': True},
            {'id': 'field_scan', 'label': 'Permit scan', 'type': 'binary', 'visibility': 'internal'}])
        prefix = 'x_jakh_d%d_' % published['id']
        Documents = self.env['jakh.document'].with_user(self.admin)
        listing = Documents.get_views([(False, 'list')])['views']['list']['arch']
        self.assertIn(prefix + 'field_gate', listing)
        search = Documents.get_views([(False, 'search')])['views']['search']['arch']
        self.assertIn(prefix + 'field_gate', search)
        self.assertIn('jakh_' + prefix + 'field_checked', search)
        defaults = Documents.default_get([prefix + 'field_gate', prefix + 'field_checked'])
        self.assertEqual(defaults, {prefix + 'field_gate': 'North gate', prefix + 'field_checked': True})
        self.assertEqual(Documents.fields_get([prefix + 'field_gate'])[prefix + 'field_gate']['help'], 'Where deliveries arrive')
        self.assertEqual(Documents.with_context(lang=AR).fields_get([prefix + 'field_gate'])[prefix + 'field_gate']['string'], 'البوابة')
        self.assertEqual(Documents._fields[prefix + 'field_scan'].type, 'binary')
        self.assertIn(prefix + 'field_scan_fname', Documents._fields)
        form = Documents.get_views([(False, 'form')])['views']['form']['arch']
        self.assertEqual(etree.fromstring(form).xpath('//field[@name="%sfield_scan"]' % prefix)[0].get('filename'), prefix + 'field_scan_fname')
        # Removing the default and the list column on the next publication removes them.
        layout = published['layout']
        gate = layout['tabs'][0]['sections'][0]['fields'][0]
        del gate['default'], gate['in_list']
        saved = api.save_draft(published['id'], published['version'], layout)
        api.publish_design(published['id'], saved['version'], True)
        self.assertNotIn(prefix + 'field_gate', Documents.default_get([prefix + 'field_gate']))
        self.assertNotIn(prefix + 'field_gate', Documents.get_views([(False, 'list')])['views']['list']['arch'])
        # Restoring the first version brings its list column back.
        record = api.browse(published['id'])
        first = record.revision_ids.sorted('id')[0]
        api.revert_design(published['id'], record.version, first.id, True)
        self.assertIn(prefix + 'field_gate', Documents.get_views([(False, 'list')])['views']['list']['arch'])

    def test_preview_with_a_real_record_is_read_only_and_changes_nothing(self):
        project = self.env['project.project'].create({'name': 'Preview project', 'company_id': self.env.company.id})
        document = self.env['jakh.document'].create({'name': 'Preview drawing', 'code': 'PRV-1', 'project_id': project.id})
        api, published = self.publish('jakh.document', [{'id': 'field_live', 'label': 'Live field', 'type': 'char', 'visibility': 'internal'}])
        layout = published['layout']
        layout['tabs'][0]['sections'][0]['fields'].append({'id': 'field_new', 'label': 'Not yet published', 'type': 'char', 'visibility': 'internal'})
        layout['tabs'][0]['label'] = 'Draft tab'
        saved = api.save_draft(published['id'], published['version'], layout)
        views_before = self.env['ir.ui.view'].search_count([])
        fields_before = self.env['ir.model.fields'].search_count([])
        preview = api.preview_design(published['id'], document.id)
        self.assertEqual(preview['res_id'], document.id)
        arch = etree.fromstring(preview['arch'])
        self.assertFalse(arch.xpath('//button'), 'no button can run in a preview')
        self.assertFalse(arch.xpath('//chatter'))
        self.assertEqual(arch.get('edit'), '0')
        self.assertEqual(len(arch.xpath('//notebook[@name="jakh_designer_%d"]' % published['id'])), 1, 'the live extension is replaced, not doubled')
        self.assertTrue(arch.xpath('//page[@string="Draft tab"]'))
        self.assertIn('Not yet published', preview['arch'])
        # In Arabic the draft's Arabic labels show, as publishing translates them.
        layout = api.browse(published['id']).draft_layout
        layout['tabs'][0]['label_ar'] = 'تبويب المسودة'
        saved = api.save_draft(published['id'], saved['version'], layout)
        arabic = self.designs(AR).preview_design(published['id'], document.id)
        self.assertTrue(etree.fromstring(arabic['arch']).xpath('//page[@string="تبويب المسودة"]'))
        self.assertIn('x_jakh_d%d_field_live' % published['id'], preview['models']['jakh.document']['fields'])
        self.assertEqual((self.env['ir.ui.view'].search_count([]), self.env['ir.model.fields'].search_count([])), (views_before, fields_before))
        self.assertNotIn('x_jakh_d%d_field_new' % published['id'], self.env['jakh.document']._fields)
        self.assertEqual(api.browse(published['id']).version, saved['version'])
        with self.assertRaises(AccessError):
            self.env['jakh.designer.design'].with_user(self.editor).preview_design(published['id'], document.id)

    # ------------------------------------------------------------------ screens

    def test_screen_statuses_numbers_cards_calendar_and_search(self):
        api, screen = self.screen(label_ar='محادثات السلامة', title_label_ar='الموضوع',
                                  stages=[{'value': 'planned', 'label': 'Planned', 'label_ar': 'مخطط'},
                                          {'value': 'done', 'label': 'Done', 'label_ar': 'منجز'}],
                                  numbering={'prefix': 'TBT-'})
        model = screen['model']
        designs = self.designs()
        design = designs.create_design(model)
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'talk_date', 'label': 'Talk date', 'label_ar': 'تاريخ المحادثة', 'type': 'date', 'visibility': 'internal'},
            {'id': 'crew', 'label': 'Crew', 'type': 'integer', 'visibility': 'internal'},
            {'id': 'sheet', 'label': 'Signed sheet', 'type': 'binary', 'visibility': 'internal'}]
        designs.publish_design(design['id'], designs.save_draft(design['id'], design['version'], layout)['version'], True)
        current = api.browse(screen['id'])._payload()
        definition = dict(current['definition'], columns=['talk_date', 'crew'], calendar='talk_date')
        published = api.publish_screen(screen['id'], api.save_screen(screen['id'], current['version'], definition)['version'], True)
        Records = self.env[model].with_user(self.editor).with_context(allowed_company_ids=[self.env.company.id],
                                                                      default_x_company_id=self.env.company.id)
        first = Records.create({'x_name': 'Ladders'})
        second = Records.create({'x_name': 'Hot work'})
        self.assertEqual((first.x_number, second.x_number), ('TBT-0001', 'TBT-0002'))
        self.assertEqual(first.x_stage, 'planned')
        first.write({'x_stage': 'done'})
        self.assertEqual(dict(self.env[model].with_context(lang=AR).fields_get(['x_stage'])['x_stage']['selection'])['done'], 'منجز')
        views = self.env[model].with_user(self.editor).get_views([(False, 'kanban'), (False, 'calendar'), (False, 'search'), (False, 'form')])
        self.assertEqual(etree.fromstring(views['views']['kanban']['arch']).get('default_group_by'), 'x_stage')
        self.assertEqual(etree.fromstring(views['views']['calendar']['arch']).get('date_start'), 'x_jakh_d%d_talk_date' % design['id'])
        self.assertIn('x_jakh_d%d_crew' % design['id'], views['views']['search']['arch'])
        self.assertTrue(etree.fromstring(views['views']['form']['arch']).xpath('//header/field[@name="x_stage"][@widget="statusbar"]'))
        action = self.env['ir.actions.act_window'].browse(published['action_id'])
        self.assertEqual(action.view_mode, 'list,kanban,calendar,form')
        self.assertEqual(self.env['ir.ui.menu'].browse(api.browse(screen['id']).menu_id.id).with_context(lang=AR).name, 'محادثات السلامة')
        self.assertEqual(self.env[model].with_context(lang=AR).fields_get(['x_name'])['x_name']['string'], 'الموضوع')
        self.assertEqual(Records.search([('x_number', '=', 'TBT-0002')]), second)
        # A published status keeps its records: rename or move it, never remove it.
        current = api.browse(screen['id'])._payload()
        with self.assertRaises(ValidationError):
            api.save_screen(screen['id'], current['version'], dict(current['definition'], stages=[{'value': 'planned', 'label': 'Planned'}]))
        moved = dict(current['definition'], stages=[{'value': 'done', 'label': 'Closed'}, {'value': 'planned', 'label': 'Planned'},
                                                    {'value': 'checked', 'label': 'Checked'}])
        api.publish_screen(screen['id'], api.save_screen(screen['id'], current['version'], moved)['version'], True)
        selection = self.env[model].fields_get(['x_stage'])['x_stage']['selection']
        self.assertEqual([tuple(item) for item in selection], [('done', 'Closed'), ('planned', 'Planned'), ('checked', 'Checked')])
        self.assertEqual(first.x_stage, 'done')
        self.assertEqual(published['published_stages'], ['planned', 'done'])

    def test_records_of_a_screen_keep_their_access(self):
        api, screen = self.screen(numbering={'prefix': 'VIS-'})
        model = screen['model']
        with self.assertRaises(AccessError):
            self.env[model].with_user(self.reader).with_context(default_x_company_id=self.env.company.id).create({'x_name': 'Reader'})
        record = self.env[model].with_user(self.editor).create({'x_name': 'Editor', 'x_company_id': self.env.company.id})
        self.assertEqual(record.x_number, 'VIS-0001', 'a refused record draws no number')

    def test_landing_page_counts_and_action(self):
        action = self.env.ref('jakh_designer.action_area_studio')
        self.assertEqual((action.tag, action.params), ('jakh_studio_home', {'menu_xmlid': 'jakh_designer.menu_area_studio'}))
        self.assertEqual(self.env.ref('jakh_designer.menu_area_studio').action, action)
        before = self.designs().studio_overview()
        self.publish('jakh.document', [{'id': 'field_a', 'label': 'A', 'type': 'char', 'visibility': 'internal'}])
        api, screen = self.screen()
        self.env[screen['model']].with_user(self.editor).create({'x_name': 'One', 'x_company_id': self.env.company.id})
        after = self.designs().studio_overview()
        self.assertEqual(after['forms_published'], before['forms_published'] + 1)
        self.assertEqual(after['screens_published'], before['screens_published'] + 1)
        self.assertEqual(after['screen_records'], before['screen_records'] + 1)
        self.assertEqual(set(after), {'forms_published', 'fields', 'screens_published', 'screen_records', 'reports', 'rules', 'rules_enabled'})
        with self.assertRaises(AccessError):
            self.env['jakh.designer.design'].with_user(self.editor).studio_overview()
