"""Report Builder R44 (18 November 2026): curated and linked columns, totals per currency, sorting, typed filters,
preview, sharing with designations, three-decimal currencies, CSV labels and local times, audited print, companies."""
import base64
import csv
import io
import json

from openpyxl import load_workbook

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh', 'jakh_designer')
class TestReportBuilderR44(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.admin = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Report owner', 'login': 'report-owner-r44', 'tz': 'Asia/Dubai',
            'group_ids': [Command.set([cls.env.ref('jakh_core.group_platform_owner').id])],
            'company_id': cls.company.id, 'company_ids': [Command.set([cls.company.id])]})
        cls.Report = cls.env['jakh.designer.report'].with_user(cls.admin).with_context(lang='en_US', tz='Asia/Dubai')
        cls.vendor = cls.env['res.partner'].create({'name': 'R44 vendor'})
        cls.project = cls.env['project.project'].create({'name': 'R44 report project', 'company_id': cls.company.id,
                                                         'user_id': cls.admin.id})
        cls.product = cls.env['product.product'].create({'name': 'R44 item', 'type': 'consu'})

    def order(self, currency, price, project=None):
        return self.env['purchase.order'].create({
            'partner_id': self.vendor.id, 'company_id': self.company.id, 'currency_id': currency.id, 'partner_ref': 'R44-PO',
            'project_id': (project or self.project).id,
            'order_line': [Command.create({'product_id': self.product.id, 'product_qty': 1, 'price_unit': price})]})

    def spec(self, columns, filters=(), group_by='', order='id asc'):
        return {'columns': list(columns), 'group_by': group_by, 'filters': list(filters), 'order': order}

    def test_curated_columns_hide_technical_fields_and_offer_linked_records(self):
        catalog = self.Report._field_catalog('purchase.order')
        offered = {item['string'] for item in catalog.values() if item['offered']}
        for technical in ('Show Receive Button', 'Jakh External Scope', 'Default Sales Price Include'):
            self.assertNotIn(technical, offered)
        self.assertFalse([item for item in catalog.values() if item['offered'] and item['string'].lower().startswith('technical')])
        self.assertEqual(catalog['partner_id.display_name']['string'], 'Vendor')
        self.assertEqual(catalog['project_id.display_name']['type'], 'link')
        self.assertIn('project_id.user_id.display_name', catalog, "The project's manager")
        self.assertIn('project_id.partner_id.display_name', catalog, "The project's client")
        self.assertNotIn('order_count', catalog)

    def test_linked_columns_filters_sorting_totals_per_currency_and_preview(self):
        eur = self.env.ref('base.EUR') if self.company.currency_id != self.env.ref('base.EUR') else self.env.ref('base.USD')
        eur.active = True
        local = self.company.currency_id
        self.order(local, 100.0); self.order(local, 50.0); self.order(eur, 70.0)
        spec = self.spec(['name', 'partner_id.display_name', 'project_id.display_name', 'amount_untaxed'],
                         [{'field': 'project_id.display_name', 'operator': '=', 'value': self.project.id, 'label': self.project.name},
                          {'field': 'partner_id.display_name', 'operator': 'ilike', 'value': 'R44 vend'}],
                         group_by='project_id.display_name', order='amount_untaxed desc')
        reports = self.Report.search_count([])
        data = self.Report.preview_report('purchase.order', self.company.id, spec)
        self.assertEqual(self.Report.search_count([]), reports, 'A preview saves nothing')
        self.assertEqual(data['total'], 3)
        self.assertEqual([row['partner_id.display_name'] for row in data['rows']], ['R44 vendor'] * 3)
        self.assertEqual([row['amount_untaxed'] for row in data['rows']], [100.0, 70.0, 50.0], 'Sorted by the amount')
        totals = {item['currency']: item['value'] for item in data['totals']['amount_untaxed']}
        self.assertEqual(totals, {local.name: 150.0, eur.name: 70.0}, 'Amounts are totalled per currency, never mixed')
        self.assertEqual(data['groups'][0]['name'], self.project.name)
        self.assertEqual(len(data['groups'][0]['totals']['amount_untaxed']), 2)
        with self.assertRaises(ValidationError):
            self.Report.preview_report('purchase.order', self.company.id, self.spec(['name'], order='project_id.user_id.display_name asc'))
        with self.assertRaises(ValidationError):
            self.Report.preview_report('purchase.order', self.company.id, self.spec(['name'], [
                {'field': 'project_id.display_name', 'operator': '=', 'value': 'not an id'}]))
        with self.assertRaises(ValidationError):
            self.Report.preview_report('purchase.order', self.company.id, self.spec(['name'], [
                {'field': 'state', 'operator': '=', 'value': 'no-such-status'}]))

    def test_linked_record_the_reader_may_not_open_reads_restricted(self):
        private = self.env['project.project'].create({'name': 'R44 private project', 'company_id': self.company.id,
                                                      'privacy_visibility': 'followers'})
        reader = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'R44 reader', 'login': 'report-reader-r44',
            'group_ids': [Command.set([self.env.ref('project.group_project_user').id, self.env.ref('purchase.group_purchase_user').id])],
            'company_id': self.company.id, 'company_ids': [Command.set([self.company.id])]})
        order = self.order(self.company.currency_id, 10.0, project=private)
        names = self.env['jakh.designer.report'].with_user(reader)._link_names(order.with_user(reader), ['project_id'])
        self.assertEqual(names[order.id], 'مقيّد' if self.env.lang == 'ar_001' else 'Restricted')
        self.assertEqual(self.Report._link_names(order.with_user(self.admin), ['project_id'])[order.id], private.name)

    def test_three_decimal_currency_csv_labels_local_times_and_audited_print(self):
        kwd = self.env.ref('base.KWD')
        kwd.active = True
        self.assertEqual(kwd.decimal_places, 3)
        self.order(kwd, 12.345); self.order(self.company.currency_id, 5.0)
        spec = self.spec(['name', 'amount_total', 'state', 'create_date'], [{'field': 'partner_ref', 'operator': '=', 'value': 'R44-PO'}])
        report = self.Report.save_report('Decimals', 'purchase.order', self.company.id, spec)
        book = load_workbook(io.BytesIO(base64.b64decode(self.Report.export_xlsx(report['id'])['xlsx'])))
        formats = {row[2].value: row[1].number_format for row in book.worksheets[0].iter_rows(min_row=2)}
        self.assertEqual(formats[kwd.name], '#,##0.000', 'Kuwaiti dinar amounts keep three decimals')
        self.assertEqual(formats[self.company.currency_id.name], '#,##0.' + '0' * self.company.currency_id.decimal_places)
        rows = list(csv.reader(io.StringIO(self.Report.export_csv(report['id'])['csv'].lstrip('﻿'))))
        states = dict(self.env['purchase.order']._fields['state']._description_selection(self.Report.env))
        self.assertIn(rows[1][3], states.values(), 'CSV writes the status people read, not its stored key')
        order = self.env['purchase.order'].search([('partner_ref', '=', 'R44-PO')], order='id asc', limit=1)
        created = order.create_date.replace(microsecond=0)
        self.assertNotEqual(rows[1][4], str(created), 'CSV times are local, not UTC')
        self.Report.with_context(tz='Asia/Dubai')
        html, _ = self.env['ir.actions.report'].with_user(self.admin)._render_qweb_html('jakh_designer.report_document', [report['id']])
        self.assertIn('Decimals', html.decode())
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', 'jakh.designer.report'), ('resource_id', '=', report['id'])])
        self.assertEqual(sorted(events.mapped('operation')), ['export.csv', 'export.html', 'export.xlsx'],
                         'Printing is audited like CSV and Excel')
        self.assertEqual(json.loads(events.filtered(lambda event: event.operation == 'export.html').details)['records'], 2)

    def test_sharing_with_a_designation_runs_with_the_readers_own_rights(self):
        preset = self.env['jakh.access.preset'].sudo().search([('available', '=', True)], limit=1)
        viewer = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'R44 shared reader', 'login': 'report-shared-r44',
            'group_ids': [Command.set([self.env.ref('purchase.group_purchase_user').id])],
            'company_id': self.company.id, 'company_ids': [Command.set([self.company.id])]})
        # Designations are applied through Users & Access; the test records one directly.
        self.env.cr.execute('UPDATE res_users SET jakh_access_preset_id = %s WHERE id = %s', [preset.id, viewer.id])
        viewer.invalidate_recordset()
        self.order(self.company.currency_id, 20.0)
        spec = self.spec(['name', 'partner_id.display_name'], [{'field': 'partner_ref', 'operator': '=', 'value': 'R44-PO'}])
        report = self.Report.save_report('Shared orders', 'purchase.order', self.company.id, spec, shared_with=[preset.id])
        Viewer = self.env['jakh.designer.report'].with_user(viewer)
        self.assertEqual([item['id'] for item in Viewer.get_shared_reports()], [report['id']])
        hub = self.env['jakh.report.catalogue'].with_user(viewer).get_catalogue()
        shared = next(section for section in hub if section['key'] == 'jakh_shared_reports')
        self.assertEqual(shared['entries'][0]['action_id']['context'], {'jakh_report_id': report['id']})
        self.assertTrue(Viewer.open_shared_report(report['id'])['viewer'])
        self.assertEqual(Viewer.get_report_data(report['id'])['total'], 1)
        Viewer.export_csv(report['id'])
        event = self.env['jakh.audit.event'].sudo().search([('resource_id', '=', report['id']), ('operation', '=', 'export.csv')])
        self.assertEqual(event.actor_id, viewer)
        with self.assertRaises(AccessError):
            Viewer.save_report('Mine', 'purchase.order', self.company.id, spec)
        self.Report.save_report('Shared orders', 'purchase.order', self.company.id, spec, report['id'], 1, shared_with=[])
        with self.assertRaises(AccessError):
            Viewer.get_report_data(report['id'])
        self.assertFalse(Viewer.get_shared_reports())

    def test_every_company_of_the_person_is_offered(self):
        other = self.env['res.company'].create({'name': 'R44 second company'})
        self.admin.write({'company_ids': [Command.link(other.id)]})
        Report = self.Report.with_context(allowed_company_ids=[self.company.id])
        saved = Report.save_report('Other company', 'jakh.document', other.id, self.spec(['name']))
        catalog = Report.get_report_catalog()
        self.assertEqual({item['id'] for item in catalog['companies']}, {self.company.id, other.id})
        self.assertIn(saved['id'], [item['id'] for item in catalog['reports']])
        self.assertEqual(Report.get_report_data(saved['id'])['company'], other.display_name)

    def test_records_without_a_company_are_included(self):
        shared = self.env['project.project'].create({'name': 'R44 shared by all', 'company_id': False})
        data = self.Report.preview_report('project.project', self.company.id, self.spec(['name'], [
            {'field': 'name', 'operator': 'ilike', 'value': 'R44 shared by all'}]))
        self.assertEqual([row['id'] for row in data['rows']], [shared.id])
