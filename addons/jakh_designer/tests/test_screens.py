from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh', 'jakh_designer')
class TestScreens(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.other_company = cls.env['res.company'].create({'name': 'Screens second company'})
        companies = cls.env.company | cls.other_company

        def user(login, *groups):
            return cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': login, 'login': login, 'active': True,
                'group_ids': [Command.set([cls.env.ref(xmlid).id for xmlid in ('base.group_user', *groups)])],
                'company_id': cls.env.company.id, 'company_ids': [Command.set(companies.ids)]})
        # TransactionCase's uid1 is the inactive system identity; real calls run as enrolled people.
        cls.admin = user('screens-admin', 'jakh_core.group_platform_owner')
        # A Settings administrator with no business role: reads every custom screen, edits none.
        cls.settings_admin = user('screens-settings', 'base.group_system')
        cls.editor = user('screens-editor', 'jakh_core.group_quality')
        # The auditor role is assigned only through Users & Access; planning reads here instead.
        cls.reader = user('screens-reader', 'jakh_core.group_planner')
        cls.outsider = user('screens-outsider', 'jakh_core.group_storekeeper')
        cls.plant = user('screens-plant', 'jakh_core.group_plant')

    def _api(self, who=None):
        return self.env['jakh.designer.screen'].with_user(who or self.admin).with_context(
            allowed_company_ids=(self.env.company | self.other_company).ids)

    def _published(self, readers=('quality', 'planner'), editors=('quality',), menu='custom'):
        api = self._api()
        screen = api.create_screen('Site visitors')
        definition = dict(screen['definition'], title_label='Visitor', menu=menu,
                          readers=list(readers), editors=list(editors))
        saved = api.save_screen(screen['id'], screen['version'], definition)
        return api, api.publish_screen(saved['id'], saved['version'], True)

    def test_publish_creates_a_record_type_with_list_form_menu_and_access(self):
        api, screen = self._published()
        model = screen['model']
        self.assertEqual(model, 'x_jakh_s%d' % screen['id'])
        row = api.browse(screen['id'])
        self.assertEqual(row.menu_id.parent_id, self.env.ref('jakh_designer.menu_custom_screens'))
        self.assertEqual(set(row.menu_id.group_ids.mapped(lambda group: group.get_external_id()[group.id])),
                         {'jakh_core.group_quality', 'jakh_core.group_planner', 'base.group_system'})
        self.assertEqual(row.action_id.res_model, model)
        self.assertEqual(self.env[model]._rec_name, 'x_name')
        self.assertEqual(self.env['ir.model']._get(model).field_id.filtered(lambda field: field.name == 'x_name').field_description, 'Visitor')
        # The editor adds a record in their current company; it defaults to active.
        Records = self.env[model].with_user(self.editor).with_context(allowed_company_ids=[self.env.company.id])
        record = Records.create({'x_name': 'Inspector A', 'x_company_id': self.env.company.id})
        self.assertTrue(record.x_active)
        record.write({'x_name': 'Inspector B'})
        record.message_post(body='Arrived at gate 2')
        with self.assertRaises(AccessError):
            record.unlink()
        record.write({'x_active': False})   # archived, never deleted
        # A reader reads but never changes; another role sees nothing.
        seen = self.env[model].with_user(self.reader).with_context(active_test=False).search([])
        self.assertEqual(seen, record.with_user(self.reader))
        with self.assertRaises(AccessError):
            seen.write({'x_name': 'Changed by a reader'})
        with self.assertRaises(AccessError):
            self.env[model].with_user(self.outsider).search([])
        # Company scope: a record in the other company is invisible from this one.
        other = self.env[model].with_user(self.editor).with_context(allowed_company_ids=[self.other_company.id]).create(
            {'x_name': 'Other site', 'x_company_id': self.other_company.id})
        self.assertNotIn(other.id, Records.search([]).ids)
        with self.assertRaises(AccessError):
            Records.create({'x_name': 'Wrong company', 'x_company_id': self.other_company.id})
        # The list, form and search views load for the editor.
        views = self.env[model].with_user(self.editor).get_views([(False, 'list'), (False, 'form'), (False, 'search')])
        self.assertIn('x_name', views['models'][model]['fields'])
        self.assertEqual([entry['operation'] for entry in screen['history']], ['publish'])

    def test_form_fields_come_from_form_designer_and_become_list_columns(self):
        api, screen = self._published()
        model = screen['model']
        designs = self.env['jakh.designer.design'].with_user(self.admin)
        catalog = designs.get_catalog()
        entry = next(item for item in catalog['models'] if item['model'] == model)
        self.assertTrue(entry['screen'])
        self.assertFalse(entry['amounts'])
        design = designs.create_design(model)
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_reason', 'label': 'Reason for visit', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'inspection', 'label': 'Inspection'}, {'value': 'delivery', 'label': 'Delivery'}]},
            {'id': 'field_fee', 'label': 'Visit fee', 'type': 'float', 'visibility': 'financial',
             'show_if': {'field': 'field_reason', 'operator': '=', 'value': 'inspection'}}]
        saved = designs.save_draft(design['id'], design['version'], layout)
        designs.publish_design(design['id'], saved['version'], True)
        current = api.browse(screen['id'])._payload()
        self.assertEqual({field['id'] for field in current['fields']}, {'field_reason', 'field_fee'})
        definition = dict(current['definition'], columns=['field_reason', 'field_fee'])
        saved = api.save_screen(screen['id'], current['version'], definition)
        published = api.publish_screen(screen['id'], saved['version'], True)
        listing = self.env[model].with_user(self.editor).get_views([(False, 'list')])
        arch = listing['views']['list']['arch']
        self.assertIn('x_jakh_d%d_field_reason' % design['id'], arch)
        # The financial column is shown only to the financial data role.
        self.assertNotIn('x_jakh_d%d_field_fee' % design['id'], arch)
        form = self.env[model].with_user(self.editor).get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('x_jakh_d%d_field_reason' % design['id'], form)
        # A column must be a published field of this screen's form.
        with self.assertRaises(ValidationError):
            api.save_screen(screen['id'], published['version'], dict(definition, columns=['field_other']))
        # XML export covers the supported business forms only.
        with self.assertRaises(UserError):
            designs.export_design(design['id'])

    def test_reports_and_automations_cover_custom_screens(self):
        api, screen = self._published()
        model = screen['model']
        self.assertTrue(self.env['ir.model']._get(model).is_mail_activity)
        designs = self.env['jakh.designer.design'].with_user(self.admin)
        design = designs.create_design(model)
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'reason', 'label': 'Reason for visit', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'inspection', 'label': 'Inspection'}, {'value': 'delivery', 'label': 'Delivery'}]},
            {'id': 'note', 'label': 'Gate note', 'type': 'char', 'visibility': 'internal'}]
        saved = designs.save_draft(design['id'], design['version'], layout)
        designs.publish_design(design['id'], saved['version'], True)
        reason, note = 'x_jakh_d%d_reason' % design['id'], 'x_jakh_d%d_note' % design['id']
        Records = self.env[model].with_user(self.editor).with_context(allowed_company_ids=[self.env.company.id])
        first = Records.create({'x_name': 'Inspector A', 'x_company_id': self.env.company.id, reason: 'inspection'})
        Records.create({'x_name': 'Driver B', 'x_company_id': self.env.company.id, reason: 'delivery'})
        self.env[model].with_user(self.editor).with_context(allowed_company_ids=[self.other_company.id]).create(
            {'x_name': 'Other site', 'x_company_id': self.other_company.id, reason: 'delivery'})
        # Report Builder: the screen's title and published fields, one company's records.
        companies = (self.env.company | self.other_company).ids
        Reports = self.env['jakh.designer.report'].with_user(self.admin).with_context(allowed_company_ids=companies)
        entry = next(item for item in Reports.get_report_catalog()['models'] if item['model'] == model)
        self.assertTrue(entry['screen'])
        self.assertTrue({'x_name', reason, note} <= set(entry['fields']))
        self.assertNotIn('x_company_id', entry['fields'])
        report = Reports.save_report('Visitors by reason', model, self.env.company.id, {
            'columns': ['x_name', reason], 'group_by': reason, 'filters': [], 'order': 'id asc'})
        data = Reports.get_report_data(report['id'])
        self.assertEqual(data['total'], 2)
        self.assertEqual([row['x_name'] for row in data['rows']], ['Inspector A', 'Driver B'])
        self.assertEqual([group['name'] for group in data['groups']], ['Inspection', 'Delivery'])
        self.assertTrue(Reports.export_xlsx(report['id'])['xlsx'])
        # Automations act with the owner's rights; a Settings administrator only reads this screen.
        # (The platform owner could act: Construction Director includes Quality / HSE, an editor here.)
        owner = self.settings_admin
        Rules = self.env['jakh.designer.automation'].with_user(owner).with_context(allowed_company_ids=companies)
        self.assertFalse(next(item for item in Rules.get_automation_catalog()['models'] if item['model'] == model)['can_act'])
        todo = {'trigger': 'created', 'watch_field': '', 'action': 'activity', 'field': '', 'value': '', 'summary': 'Brief the visitor'}
        with self.assertRaises(AccessError):
            Rules.save_rule('Brief new visitors', model, self.env.company.id, todo)
        quality = self.env.ref('jakh_core.group_quality')
        owner.write({'group_ids': [Command.link(quality.id)]})   # now holds an editing role
        self.assertTrue(next(item for item in Rules.get_automation_catalog()['models'] if item['model'] == model)['can_act'])
        rule = Rules.save_rule('Brief new visitors', model, self.env.company.id, todo)
        Rules.set_enabled(rule['id'], True)   # the records already there are the baseline
        newcomer = Records.create({'x_name': 'Surveyor C', 'x_company_id': self.env.company.id})
        Rules.run_rule_now(rule['id'])
        self.assertEqual(newcomer.activity_ids.mapped('summary'), ['Brief the visitor'])
        self.assertEqual(newcomer.activity_ids.user_id, owner)
        self.assertFalse(first.activity_ids)
        changed = Rules.save_rule('Note inspections', model, self.env.company.id, {
            'trigger': 'changed', 'watch_field': reason, 'action': 'custom_field', 'field': note,
            'value': 'Check the inspection badge', 'summary': ''})
        Rules.set_enabled(changed['id'], True)
        newcomer.write({reason: 'inspection'})
        Rules.run_rule_now(changed['id'])
        self.assertEqual(newcomer[note], 'Check the inspection badge')
        self.assertFalse(first[note])
        # Taking the editing role away pauses the rule instead of failing every five minutes.
        owner.write({'group_ids': [Command.unlink(quality.id)]})
        result = Rules.run_rule_now(rule['id'])
        self.assertEqual(result['last_error'], (
            'لم تعد القاعدة تجتاز فحوصها؛ أُوقفت القاعدة مؤقتاً.'
            if self.env.lang == 'ar_001' else
            'The rule no longer passes its checks; rule paused.'))
        self.assertFalse(Rules.browse(rule['id']).enabled)

    def test_republish_changes_access_menu_and_labels_and_hide_keeps_records(self):
        api, screen = self._published(readers=('quality',), editors=('quality',))
        model = screen['model']
        record = self.env[model].with_user(self.editor).with_context(allowed_company_ids=[self.env.company.id]).create(
            {'x_name': 'Kept', 'x_company_id': self.env.company.id})
        definition = dict(screen['definition'], label='Visitors log', menu='assurance',
                          readers=['quality', 'storekeeper'], editors=['storekeeper'])
        saved = api.save_screen(screen['id'], screen['version'], definition)
        published = api.publish_screen(screen['id'], saved['version'], True)
        row = api.browse(screen['id'])
        self.assertEqual((row.menu_id.name, row.menu_id.parent_id), ('Visitors log', self.env.ref('jakh_core.menu_assurance')))
        self.assertEqual(self.env['ir.model']._get(model).name, 'Visitors log')
        with self.assertRaises(AccessError):
            record.with_user(self.editor).write({'x_name': 'Quality now reads only'})
        self.assertEqual(self.env[model].with_user(self.outsider).search([]).ids, [record.id])
        hidden = api.hide_screen(screen['id'], published['version'], True, True)
        self.assertTrue(hidden['hidden'])
        self.assertFalse(row.menu_id.active)
        self.assertTrue(record.exists())
        shown = api.hide_screen(screen['id'], hidden['version'], False, True)
        self.assertTrue(row.menu_id.active)
        self.assertEqual([entry['operation'] for entry in shown['history']], ['show', 'hide', 'publish', 'publish'])

    def test_plant_coordination_can_keep_a_screen(self):
        groups = {item['key']: item['label'] for item in self._api().get_screen_catalog()['groups']}
        self.assertEqual(groups['plant'], (
            'تنسيق الآليات والمعدات'
            if self.env.lang == 'ar_001' else
            'Plant and equipment coordination'))
        api, screen = self._published(readers=('plant', 'storekeeper'), editors=('plant',))
        model = screen['model']
        row = api.browse(screen['id'])
        self.assertIn(self.env.ref('jakh_core.group_plant'), row.menu_id.group_ids)
        Records = self.env[model].with_user(self.plant).with_context(allowed_company_ids=[self.env.company.id])
        inspection = Records.create({'x_name': 'Crane 25 t: weekly check', 'x_company_id': self.env.company.id})
        inspection.write({'x_name': 'Crane 25 t: weekly check passed'})
        # Stores read the checks; quality (not chosen here) sees nothing.
        self.assertEqual(self.env[model].with_user(self.outsider).search([]).ids, [inspection.id])
        with self.assertRaises(AccessError):
            inspection.with_user(self.outsider).write({'x_name': 'Changed by stores'})
        with self.assertRaises(AccessError):
            self.env[model].with_user(self.editor).search([])

    def test_only_settings_administrators_and_bounded_definitions(self):
        for who in (self.editor, self.reader):
            with self.assertRaises(AccessError):
                self._api(who).get_screen_catalog()
            with self.assertRaises(AccessError):
                self._api(who).create_screen('Not allowed')
        api = self._api()
        screen = api.create_screen('Bounded')
        for change in ({'menu': 'administration'}, {'readers': []}, {'readers': ['quality'], 'editors': ['planner']},
                       {'readers': ['auditor'], 'editors': ['auditor']}, {'readers': ['quality', 'quality']},
                       {'columns': ['field_a']}, {'label': ''}, {'domain': "[(1, '=', 1)]"}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                api.save_screen(screen['id'], screen['version'], dict(screen['definition'], **change))
        with self.assertRaises(UserError):
            api.publish_screen(screen['id'], screen['version'])   # the database scope is not confirmed
        with self.assertRaises(UserError):
            api.save_screen(screen['id'], screen['version'] + 1, screen['definition'])   # stale version
        with self.assertRaises(AccessError):
            api.browse(screen['id']).write({'name': 'Direct write'})
        with self.assertRaises(AccessError):
            api.browse(screen['id']).unlink()
        catalog = api.get_screen_catalog()
        self.assertEqual([item['key'] for item in catalog['menus']], ['custom', 'assurance', 'estimates', 'reports'])
        self.assertTrue(next(item for item in catalog['groups'] if item['key'] == 'auditor')['read_only'])
