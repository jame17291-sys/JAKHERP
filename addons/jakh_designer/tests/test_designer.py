import base64
import csv
import io
import json

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from lxml import etree
from openpyxl import load_workbook

from ..models.designer import TARGETS


@tagged('post_install', '-at_install', 'jakh', 'jakh_designer')
class TestDesigner(TransactionCase):
    def test_publish_revert_preserves_fields_and_original_controls(self):
        api = self.env['jakh.designer.design']
        design = api.create_design('jakh.wbs')
        data = design['layout']
        data['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_site', 'label': 'Site reference', 'type': 'char', 'visibility': 'internal'},
            {'id': 'field_cost', 'label': 'Reviewed allowance', 'type': 'float', 'visibility': 'financial'}]
        draft = api.save_draft(design['id'], design['version'], data)
        with self.assertRaises(UserError): api.publish_design(design['id'], draft['version'])
        published = api.publish_design(design['id'], draft['version'], True)
        record = api.browse(design['id'])
        view = record.published_revision_id.view_id
        self.assertTrue(view.active)
        self.assertEqual(view.inherit_id, self.env.ref('jakh_core.view_wbs_form'))
        field = self.env['ir.model.fields'].search([('model', '=', 'jakh.wbs'), ('name', '=', f'x_jakh_d{record.id}_field_cost')])
        self.assertEqual(field.groups, self.env.ref('jakh_core.group_financial'))
        self.assertFalse(field.required)
        arch = self.env.ref('jakh_core.view_wbs_form')._get_combined_arch()
        self.assertTrue(arch.xpath('//button[@name="action_release"]'))
        self.assertTrue(arch.xpath('//field[@name="project_id"]'))
        self.assertTrue(arch.xpath(f'//field[@name="x_jakh_d{record.id}_field_site"]'))
        with self.assertRaises(UserError): api.save_draft(record.id, draft['version'], data)
        disabled = api.revert_design(record.id, published['version'], False, True)
        self.assertFalse(view.active)
        self.assertTrue(field.exists())
        self.assertFalse(disabled['published_revision_id'])
        restored = api.revert_design(record.id, disabled['version'], published['published_revision_id'], True)
        self.assertTrue(view.active)
        self.assertTrue(restored['published_revision_id'])
        exported = api.export_design(record.id)
        self.assertIn('ir.model.fields', exported['xml'])

    def test_studio_shortcuts_list_exactly_the_catalog_models(self):
        """Performance review, 15 November 2026: the shortcuts ask on every page load, so they no
        longer build the whole catalog, but they still list exactly its models."""
        api = self.env['jakh.designer.design']
        catalog = sorted({entry['model'] for entry in api.get_catalog()['models']})
        self.assertTrue(catalog)
        self.assertEqual(api.studio_models(), {'forms': catalog, 'reports': catalog})
        self.assertEqual(api.studio_models()['forms'], sorted(set(api.studio_models()['forms'])))

    def test_admin_scope_and_metadata_tampering(self):
        user = self.env['res.users'].create({'name': 'Designer restricted user', 'login': 'designer-restricted-test',
            'group_ids': [Command.set([self.env.ref('base.group_user').id])]})
        api = self.env['jakh.designer.design']
        with self.assertRaises(AccessError): api.with_user(user).get_catalog()
        with self.assertRaises(AccessError): api.with_user(user).create_design('jakh.wbs')
        with self.assertRaises(ValidationError): api.create_design('res.users')
        with self.assertRaises(AccessError): api.create({'name': 'Bypass'})
        design = api.create_design('jakh.document')
        with self.assertRaises(AccessError): api.browse(design['id']).write({'registered_fields': {'bad': {}}})

    def test_native_schema_is_unchanged_until_publish(self):
        api = self.env['jakh.designer.design']
        design = api.create_design('jakh.document')
        data = design['layout']
        data['tabs'][0]['sections'][0]['fields'] = [{'id': 'field_note', 'label': 'Note', 'type': 'text', 'visibility': 'internal'}]
        api.save_draft(design['id'], design['version'], data)
        self.assertNotIn(f'x_jakh_d{design["id"]}_field_note', self.env['jakh.document']._fields)

    def _document(self, suffix='one'):
        project = self.env['project.project'].create({'name': 'Designer test ' + suffix, 'company_id': self.env.company.id})
        return self.env['jakh.document'].create({'name': '=formula sample', 'code': 'DES-' + suffix, 'project_id': project.id})

    def _automation_api(self, suffix):
        # TransactionCase's uid1 is the inactive native system identity. Real
        # rules run as an active enrolled administrator with normal model ACLs.
        owner = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Designer automation ' + suffix, 'login': 'designer-automation-' + suffix,
            'active': True, 'group_ids': [Command.set([self.env.ref('jakh_core.group_platform_owner').id])],
            'company_id': self.env.company.id, 'company_ids': [Command.set(self.env.companies.ids)]})
        return self.env['jakh.designer.automation'].with_user(owner).with_context(allowed_company_ids=self.env.companies.ids)

    def test_report_live_rows_csv_and_direct_pdf_gate(self):
        document = self._document()
        api = self.env['jakh.designer.report']
        spec = {'columns': ['name', 'code'], 'group_by': '', 'filters': [{'field': 'code', 'operator': '=', 'value': document.code}], 'order': 'id asc'}
        report = api.save_report('Document test', 'jakh.document', self.env.company.id, spec)
        data = api.get_report_data(report['id'])
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['rows'][0]['code'], document.code)
        self.assertIn("'=formula sample", api.export_csv(report['id'])['csv'])
        layout = self.env.company.external_report_layout_id
        action = api.print_report(report['id'])
        self.assertEqual(action['type'], 'ir.actions.report')
        self.assertEqual(action['report_type'], 'qweb-html')
        self.assertEqual(self.env.company.external_report_layout_id, layout)
        html, _ = self.env['ir.actions.report']._render_qweb_html('jakh_designer.report_document', [report['id']])
        self.assertIn(document.code, html.decode())
        self.assertIn('=formula sample', html.decode())
        self.env['ir.config_parameter'].sudo().set_str('jakh_designer.pdf_accepted', 'false')
        with self.assertRaises(UserError):
            self.env['ir.actions.report']._render_qweb_pdf('jakh_designer.report_document', [report['id']])
        spec['columns'] = ['project_id']
        with self.assertRaises(AccessError): api.save_report('Unsafe relation', 'jakh.document', self.env.company.id, spec)

    def test_report_monetary_uses_each_native_currency_field_and_keeps_zero_false(self):
        company_currency = self.env.company.currency_id
        foreign = self.env.ref('base.EUR') if company_currency != self.env.ref('base.EUR') else self.env.ref('base.USD')
        foreign.active = True
        journal = self.env['account.journal'].create({'name': 'Designer currency report', 'code': 'DJRC',
            'type': 'general', 'company_id': self.env.company.id})
        foreign_move = self.env['account.move'].create({'journal_id': journal.id, 'company_id': self.env.company.id,
            'currency_id': foreign.id, 'ref': '=DJR(1)', 'date': '2026-10-17'})
        self.env['account.move'].create({'journal_id': journal.id, 'company_id': self.env.company.id,
            'currency_id': company_currency.id, 'ref': 'DJR company', 'date': '2026-10-17'})
        api = self.env['jakh.designer.report'].with_context(lang='en_US', tz='Asia/Dubai')
        fields_ = api._field_catalog('account.move')
        self.assertNotIn('message_has_error_counter', fields_)
        self.assertNotIn('activity_exception_icon', fields_)
        self.assertNotIn('jakh_process_counts', fields_)
        self.assertIn('create_date', fields_)
        self.assertIn('write_date', fields_)
        spec = {'columns': ['ref', 'amount_total', 'amount_total_signed', 'is_move_sent', 'date'],
            'group_by': '', 'filters': [{'field': 'ref', 'operator': 'ilike', 'value': 'DJR'}], 'order': 'id asc'}
        report = api.save_report('Two currencies', 'account.move', self.env.company.id, spec)
        data = api.get_report_data(report['id'])
        self.assertEqual(data['total'], 2)
        row = next(value for value in data['rows'] if value['id'] == foreign_move.id)
        self.assertEqual(row['_currency_codes']['amount_total'], foreign.name)
        self.assertEqual(row['_currency_codes']['amount_total_signed'], company_currency.name)
        self.assertIn(foreign.name, row['_display']['amount_total'])
        self.assertIn(company_currency.name, row['_display']['amount_total_signed'])
        self.assertEqual(row['amount_total'], 0.0)
        self.assertIn('0.00', row['_display']['amount_total'])
        self.assertIs(row['is_move_sent'], False)
        self.assertEqual(row['_display']['is_move_sent'], 'No')
        self.assertEqual(row['_display']['date'], '17/10/2026', 'English reads day/month/year')
        rows = list(csv.reader(io.StringIO(api.export_csv(report['id'])['csv'].lstrip('\ufeff'))))
        self.assertEqual(len(rows[0]), 7)
        self.assertEqual(rows[1][0], "'=DJR(1)")
        self.assertEqual(rows[1][1:5], ['0.0', foreign.name, '0.0', company_currency.name])
        self.assertEqual(rows[1][5], 'False')
        self.assertEqual(rows[1][6], '2026-10-17')
        exported = api.export_xlsx(report['id'])
        self.assertFalse(exported['truncated'])
        book = load_workbook(io.BytesIO(base64.b64decode(exported['xlsx'])))
        sheet = book.worksheets[0]
        self.assertEqual(sheet.max_column, 7)
        cells = next(row for row in sheet.iter_rows(min_row=2) if row[0].value == '=DJR(1)')
        self.assertEqual(cells[0].data_type, 's')
        self.assertEqual([cell.value for cell in cells[1:5]], [0, foreign.name, 0, company_currency.name])
        self.assertIs(cells[5].value, False)
        self.assertEqual(cells[6].value.date().isoformat(), '2026-10-17')
        self.assertIn('2 of 2', [cell.value for cell in book.worksheets[1]['B']])
        events = self.env['jakh.audit.event'].search([('resource_model', '=', 'jakh.designer.report'),
                                                      ('resource_id', '=', report['id'])])
        self.assertEqual(sorted(events.mapped('operation')), ['export.csv', 'export.xlsx'])
        self.assertEqual(json.loads(events[0].details)['records'], 2)

    def test_changed_rule_reenable_and_idempotent_activity(self):
        document = self._document('changed')
        api = self._automation_api('changed')
        spec = {'trigger': 'changed', 'watch_field': 'name', 'action': 'activity', 'field': '', 'value': '', 'summary': 'Review changed document'}
        rule = api.save_rule('Changed document review', 'jakh.document', self.env.company.id, spec)
        api.set_enabled(rule['id'], True)
        row = api.browse(rule['id'])
        self.assertEqual(row.cron_id.user_id, api.env.user)
        api.set_enabled(row.id, False)
        api.set_enabled(row.id, True)
        self.assertEqual(row.activation, 2)
        document.write({'name': 'Updated drawing'})
        api.run_rule_now(row.id)
        done = self.env['jakh.designer.automation.receipt'].search_count([('rule_id', '=', row.id), ('status', '=', 'done')])
        self.assertEqual(done, 1)
        api.run_rule_now(row.id)
        self.assertEqual(self.env['jakh.designer.automation.receipt'].search_count([('rule_id', '=', row.id), ('status', '=', 'done')]), 1)
        document.write({'name': 'Another change'})
        api.run_rule_now(row.id)
        document.write({'name': 'Updated drawing'})
        api.run_rule_now(row.id)
        self.assertEqual(self.env['jakh.designer.automation.receipt'].search_count([('rule_id', '=', row.id), ('status', '=', 'done')]), 3)
        api.set_enabled(row.id, False)
        self.assertFalse(row.cron_id.active)

    def test_created_rule_does_not_retroactively_process_existing_records(self):
        existing = self._document('before-enable')
        api = self._automation_api('created')
        spec = {'trigger': 'created', 'watch_field': '', 'action': 'activity', 'field': '', 'value': '', 'summary': 'Review new document'}
        result = api.save_rule('Created document review', 'jakh.document', self.env.company.id, spec)
        api.set_enabled(result['id'], True)
        created = self._document('after-enable')
        api.run_rule_now(result['id'])
        receipts = self.env['jakh.designer.automation.receipt']
        self.assertFalse(receipts.search_count([('rule_id', '=', result['id']), ('resource_id', '=', existing.id), ('status', '=', 'done')]))
        self.assertEqual(receipts.search_count([('rule_id', '=', result['id']), ('resource_id', '=', created.id), ('status', '=', 'done')]), 1)
        api.run_rule_now(result['id'])
        self.assertEqual(receipts.search_count([('rule_id', '=', result['id']), ('status', '=', 'done')]), 1)

    def test_native_owner_read_rules(self):
        owner = self.env['res.users'].create({'name': 'Designer owner', 'login': 'designer-owner-test',
            'group_ids': [Command.set([self.env.ref('jakh_core.group_platform_owner').id])],
            'company_id': self.env.company.id, 'company_ids': [Command.set(self.env.companies.ids)]})
        other = self.env['res.users'].create({'name': 'Other designer', 'login': 'designer-other-test',
            'group_ids': [Command.set([self.env.ref('jakh_core.group_platform_owner').id])],
            'company_id': self.env.company.id, 'company_ids': [Command.set(self.env.companies.ids)]})
        spec = {'columns': ['name'], 'group_by': '', 'filters': [], 'order': 'id asc'}
        report = self.env['jakh.designer.report'].with_user(owner).save_report('Private definition', 'jakh.document', self.env.company.id, spec)
        self.assertFalse(self.env['jakh.designer.report'].with_user(other).search([('id', '=', report['id'])]))
        with self.assertRaises(AccessError):
            self.env['jakh.designer.report'].with_user(other).browse(report['id']).read(['spec'])

    def test_native_order_form_keeps_header_and_workflow_controls(self):
        api = self.env['jakh.designer.design']
        design = api.create_design('sale.order')
        layout = design['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_site_reference', 'label': 'Site reference', 'type': 'char', 'visibility': 'internal'}]
        saved = api.save_draft(design['id'], design['version'], layout)
        api.publish_design(design['id'], saved['version'], True)
        arch = self.env.ref('sale.view_order_form')._get_combined_arch()
        self.assertTrue(arch.xpath('//header'))
        self.assertTrue(arch.xpath('//button[@name="action_confirm"]'))
        self.assertTrue(arch.xpath('//field[@name="order_line"]'))
        self.assertTrue(arch.xpath(f'//field[@name="x_jakh_d{design["id"]}_field_site_reference"]'))

    def test_all_twelve_forms_compile_with_ordinary_owner_and_preserve_controls(self):
        owner = self._automation_api('all-forms').env.user
        api = self.env['jakh.designer.design'].with_user(owner)
        self.assertEqual(len(TARGETS), 12)
        for model, (_label, xmlid) in TARGETS.items():
            with self.subTest(model=model):
                target = self.env[model].with_user(owner)
                base = self.env.ref(xmlid)
                before = etree.fromstring(target.get_view(view_id=base.id, view_type='form')['arch'])
                controls = {(node.tag, node.get('name'), node.get('type')) for node in before.xpath('//button')}
                required = {(node.get('name'), node.get('required')) for node in before.xpath('//field[@required]')}
                design = api.create_design(model)
                layout = design['layout']
                layout['tabs'][0]['sections'][0]['fields'] = [
                    {'id': 'field_reference', 'label': 'Additional reference', 'type': 'char', 'visibility': 'internal'}]
                saved = api.save_draft(design['id'], design['version'], layout)
                api.publish_design(design['id'], saved['version'], True)
                after = etree.fromstring(target.get_view(view_id=base.id, view_type='form')['arch'])
                self.assertTrue(controls <= {(node.tag, node.get('name'), node.get('type')) for node in after.xpath('//button')})
                self.assertTrue(required <= {(node.get('name'), node.get('required')) for node in after.xpath('//field[@required]')})
                self.assertTrue(after.xpath(f'//field[@name="x_jakh_d{design["id"]}_field_reference"]'))
                self.assertTrue(after.xpath('//sheet'))

    def test_dropdown_link_and_amount_fields_publish_as_native_fields(self):
        api = self.env['jakh.designer.design']
        currency_field = api._currency_field('jakh.estimate')
        self.assertTrue(currency_field, 'tender studies have their own currency')
        design = api.create_design('jakh.estimate')
        data = design['layout']
        data['tabs'][0]['sections'][0]['fields'] = [
            {'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'low', 'label': 'Low'}, {'value': 'high', 'label': 'High'}]},
            {'id': 'field_consultant', 'label': 'Consultant', 'type': 'many2one', 'visibility': 'internal',
             'target': 'res.partner'},
            {'id': 'field_bond', 'label': 'Bid bond', 'type': 'monetary', 'visibility': 'financial'}]
        draft = api.save_draft(design['id'], design['version'], data)
        published = api.publish_design(design['id'], draft['version'], True)
        prefix = 'x_jakh_d%d_' % design['id']
        Fields = self.env['ir.model.fields']

        def field(name):
            return Fields.search([('model', '=', 'jakh.estimate'), ('name', '=', prefix + name)])
        self.assertEqual((field('field_risk').ttype, field('field_risk').selection_ids.mapped('value')), ('selection', ['low', 'high']))
        self.assertEqual((field('field_consultant').ttype, field('field_consultant').relation, field('field_consultant').on_delete),
                         ('many2one', 'res.partner', 'set null'))
        self.assertEqual((field('field_bond').ttype, field('field_bond').currency_field), ('monetary', currency_field))
        self.assertEqual(field('field_bond').groups, self.env.ref('jakh_core.group_financial'))
        Estimate = self.env['jakh.estimate']
        self.assertEqual(Estimate._fields[prefix + 'field_bond'].currency_field, currency_field)
        arch = self.env.ref(TARGETS['jakh.estimate'][1])._get_combined_arch()
        self.assertEqual(arch.xpath(f'//field[@name="{prefix}field_consultant"]')[0].get('options'), "{'no_create': True}")
        self.assertTrue(arch.xpath(f'//field[@name="{prefix}field_risk"]'))
        # Published choices and links do not change; a new field is the way.
        for change in ({'options': [{'value': 'low', 'label': 'Low'}]}, {'target': 'res.users'}):
            layout = json.loads(json.dumps(published['layout']))
            item = next(entry for entry in layout['tabs'][0]['sections'][0]['fields'] if set(change) <= set(entry))
            item.update(change)
            with self.subTest(change=change), self.assertRaises(ValidationError):
                api.save_draft(design['id'], published['version'], layout)
        # An amount needs the form's own currency; a link only a supported record type.
        other = next(model for model in TARGETS if not api._currency_field(model))
        second = api.create_design(other)
        layout = second['layout']
        layout['tabs'][0]['sections'][0]['fields'] = [{'id': 'field_fee', 'label': 'Fee', 'type': 'monetary', 'visibility': 'internal'}]
        with self.assertRaises(ValidationError):
            api.save_draft(second['id'], second['version'], layout)
        layout['tabs'][0]['sections'][0]['fields'] = [{'id': 'field_group', 'label': 'Group', 'type': 'many2one',
                                                       'visibility': 'internal', 'target': 'res.groups'}]
        with self.assertRaises(ValidationError):
            api.save_draft(second['id'], second['version'], layout)
        self.assertIn({'model': 'res.partner', 'label': self.env['ir.model']._get('res.partner').name}, api.get_catalog()['link_targets'])

    def test_show_and_require_conditions_publish_as_view_expressions(self):
        api = self.env['jakh.designer.design']
        design = api.create_design('jakh.estimate')
        prefix = 'x_jakh_d%d_' % design['id']
        steps = [step['value'] for step in api._states('jakh.estimate')]
        data = design['layout']
        fields_ = [
            {'id': 'field_risk', 'label': 'Risk', 'type': 'selection', 'visibility': 'internal',
             'options': [{'value': 'low', 'label': 'Low'}, {'value': 'high', 'label': 'High'}]},
            {'id': 'field_reason', 'label': 'Why high', 'type': 'char', 'visibility': 'internal',
             'show_if': {'field': 'field_risk', 'operator': '=', 'value': 'high'},
             'require_if': {'field': 'field_risk', 'operator': '=', 'value': 'high'}}]
        if steps:
            fields_.append({'id': 'field_review', 'label': 'Review note', 'type': 'text', 'visibility': 'internal',
                            'show_if': {'field': 'state', 'operator': '!=', 'value': steps[0]}, 'require_if': 'always'})
        data['tabs'][0]['sections'][0]['fields'] = fields_
        draft = api.save_draft(design['id'], design['version'], data)
        if steps and self.env['jakh.estimate'].with_context(active_test=False).search_count([]):
            with self.assertRaises(UserError):
                api.publish_design(design['id'], draft['version'], True)
            api.publish_design(design['id'], draft['version'], True, confirm_existing_records=True)
        else:
            api.publish_design(design['id'], draft['version'], True)
        arch = self.env.ref(TARGETS['jakh.estimate'][1])._get_combined_arch()
        reason = arch.xpath(f'//field[@name="{prefix}field_reason"]')[0]
        self.assertEqual(reason.get('invisible'), f"not ({prefix}field_risk == 'high')")
        self.assertEqual(reason.get('required'), f"{prefix}field_risk == 'high'")
        if steps:
            review = arch.xpath(f'//field[@name="{prefix}field_review"]')[0]
            self.assertEqual((review.get('invisible'), review.get('required')), (f"not (state != '{steps[0]}')", 'True'))
            self.assertIn(steps[0], [step['value'] for step in next(model for model in api.get_catalog()['models']
                                                                     if model['model'] == 'jakh.estimate')['states']])
        # The form view still loads with the expressions (native view validation ran at publish).
        self.assertIn(prefix + 'field_reason', self.env['jakh.estimate'].get_views([(False, 'form')])['models']['jakh.estimate']['fields'])
        bad_step = json.loads(json.dumps(data))
        bad_step['tabs'][0]['sections'][0]['fields'][1]['show_if'] = {'field': 'state', 'operator': '=', 'value': 'no_such_step'}
        with self.assertRaises(ValidationError):
            api.save_draft(design['id'], api.browse(design['id']).version, bad_step)
        stateless = next((model for model in TARGETS if not api._states(model)), None)
        if stateless:
            other = api.create_design(stateless)
            layout = other['layout']
            layout['tabs'][0]['sections'][0]['fields'] = [
                {'id': 'field_a', 'label': 'A', 'type': 'char', 'visibility': 'internal',
                 'show_if': {'field': 'state', 'operator': '=', 'value': 'draft'}}]
            with self.assertRaises(ValidationError):
                api.save_draft(other['id'], other['version'], layout)
