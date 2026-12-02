"""The R43 demo data fixes (scripts/demo_walkthrough_fixes.py) on synthetic records.

Findings 6 and 10 of the demo walkthrough of 17 November 2026: View-as accounts named in business records,
purchase orders without VAT, a concrete supplier delivering windows, "[SHOW-…]" codes and "4:00 AM" expected
arrivals. The phase's helpers run here on a synthetic database; the whole phase (require_demo, the seeded
sales demo, replay) runs in the release's demo phase on the copy of the live data.
"""
import os
import datetime
import importlib
from pathlib import Path
import sys

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')


def fixes():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_walkthrough_fixes')


@tagged('post_install', '-at_install', 'jakh')
class TestDemoWalkthroughFixes(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.F = fixes()
        cls.company = cls.env.company
        owner = cls.env.ref('base.user_admin')
        cls.owner = cls.env(user=owner, context={'allowed_company_ids': cls.company.ids})
        preset = cls.env.ref('jakh_core.access_preset_project_manager')
        setup = cls.owner['jakh.access.setup'].create({
            'name': 'Omar Farouk', 'login': 'view-as.project_manager', 'email': False, 'designation': preset.name,
            'preset_id': preset.id, 'project_scope': 'company', 'company_ids': [Command.set(cls.company.ids)],
            'company_id': cls.company.id, 'lang': 'en_US', 'reason': 'Synthetic View-as account'})
        setup.action_preview()
        setup.action_apply()
        cls.persona = setup.target_user_id.sudo()
        cls.persona.write({'jakh_view_as_demo': True, 'name': 'Demo · Project Manager'})
        cls.project = cls.env['project.project'].with_context(mail_create_nolog=True).create({
            'name': 'Synthetic Marina Gate', 'company_id': cls.company.id, 'user_id': cls.persona.id})
        cls.task = cls.env['project.task'].with_context(mail_create_nolog=True).create({
            'name': 'Synthetic facade task', 'project_id': cls.project.id, 'user_ids': [Command.set(cls.persona.ids)]})
        cls.tax = cls.env['account.tax'].create({'name': 'Synthetic purchase VAT 5%', 'amount': 5, 'amount_type': 'percent',
                                                 'type_tax_use': 'purchase', 'company_id': cls.company.id})
        cls.vendor = cls.env['res.partner'].create({'name': cls.F.VENDOR[0], 'is_company': True, 'company_id': cls.company.id,
                                                    'supplier_rank': 1})
        cls.product = cls.env['product.product'].create({'name': 'W01 double-glazed window', 'default_code': 'SHOW-W01',
                                                         'company_id': cls.company.id, 'type': 'consu',
                                                         'supplier_taxes_id': [Command.clear()]})
        cls.order = cls.env['purchase.order'].create({'partner_id': cls.vendor.id, 'company_id': cls.company.id, 'order_line': [Command.create({
            'product_id': cls.product.id, 'name': 'W01 windows', 'product_qty': 7, 'price_unit': 1200, 'tax_ids': [Command.clear()],
            'date_planned': datetime.datetime(2026, 11, 14, 0, 0)})]})
        cls.wbs = cls.env['jakh.wbs'].create({'name': 'Facade / W01 windows', 'code': 'SHOW-WIN', 'project_id': cls.project.id})

    def test_view_as_accounts_leave_business_records_for_named_colleagues(self):
        personas = self.F.view_as_users(self.env)
        self.assertIn(self.persona, personas)
        found = self.F.referenced(self.env, personas)
        self.assertEqual(found[('project.project', 'user_id')][self.persona.id], self.project.ids)
        self.assertIn(self.task.id, found[('project.task', 'user_ids')][self.persona.id])
        colleague, created = self.F.staff_for(self.owner, self.persona, self.company)
        self.assertTrue(created)
        self.assertEqual((colleague.name, colleague.login), ('Omar Farouk', 'staff.project_manager'))
        self.assertFalse(colleague.jakh_view_as_demo or colleague.share or colleague.email)
        self.assertEqual(colleague.jakh_access_preset_id, self.persona.jakh_access_preset_id, 'the same designation')
        self.assertEqual(self.F.staff_for(self.owner, self.persona, self.company), (colleague, False), 'created once')
        before = self.env['mail.message'].search_count([('model', '=', 'project.project'), ('res_id', '=', self.project.id)])
        moved = self.F.reassign(self.env, found, {self.persona.id: colleague})
        self.assertEqual(moved['project.project.user_id'], 1)
        self.assertEqual(self.project.user_id, colleague)
        self.assertEqual(self.task.user_ids, colleague)
        self.assertEqual(self.persona.name, 'Demo · Project Manager', 'the View-as account itself is unchanged')
        self.assertFalse(self.F.referenced(self.env, personas))
        self.assertEqual(self.env['mail.message'].search_count([('model', '=', 'project.project'), ('res_id', '=', self.project.id)]),
                         before, 'no tracking message names anyone as having changed the project')

    def test_purchase_orders_vendor_codes_and_times(self):
        self.assertEqual(self.order.amount_total, 8400)
        vat = self.F.purchase_vat(self.env, self.company)
        self.assertGreaterEqual(vat['lines'], 1)
        self.order.invalidate_recordset()
        self.assertEqual(len(self.order.order_line.tax_ids), 1)
        self.assertEqual(self.order.order_line.tax_ids.amount, 5)
        self.assertEqual((self.order.amount_untaxed, self.order.amount_tax, self.order.amount_total), (8400, 420, 8820))
        self.assertEqual(self.product.supplier_taxes_id.amount, 5)
        renamed = self.F.vendor(self.env, self.company)
        self.assertEqual((renamed['renamed'], self.vendor.name), (True, 'Gulf Building Supplies Trading'))
        cleared = self.F.codes(self.env, self.company)
        self.assertEqual(cleared['wbs_renamed'], {'SHOW-WIN': 'FAC-W01'})
        self.product.invalidate_recordset()
        self.assertFalse(self.product.default_code)
        self.assertNotIn('[', self.product.display_name)
        self.assertEqual(self.wbs.code, 'FAC-W01')
        times = self.F.day_times(self.env, self.company)
        self.assertGreaterEqual(times['purchase.order.line.date_planned'], 1)
        self.order.invalidate_recordset()
        arrival = fields.Datetime.context_timestamp(self.env['res.users'].with_context(tz='Asia/Dubai'), self.order.order_line.date_planned)
        self.assertEqual((arrival.date(), arrival.strftime('%H:%M')), (datetime.date(2026, 11, 14), '08:00'))

    def test_renaming_a_supplier_with_posted_bills_changes_only_their_display_name(self):
        from expand_sales_demo import financial_baseline
        company = self.company
        expense = self.env['account.account'].create({'code': 'R43X01', 'name': 'R43 expense', 'account_type': 'expense',
                                                      'company_ids': [(6, 0, company.ids)]})
        journal = self.env['account.journal'].create({'name': 'R43 purchases', 'code': 'R43P', 'type': 'purchase', 'company_id': company.id,
                                                      'default_account_id': expense.id})
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'journal_id': journal.id,
                                                'company_id': company.id, 'invoice_date': fields.Date.today(),
                                                'invoice_line_ids': [Command.create({'name': 'Ready-mix concrete', 'quantity': 1,
                                                                                     'price_unit': 900, 'account_id': expense.id, 'tax_ids': []})]})
        bill.action_post()
        self.assertEqual(bill.invoice_partner_display_name, self.F.VENDOR[0])
        self.env.flush_all()
        before = financial_baseline(self.env)
        renamed = self.F.vendor(self.env, self.company)
        self.env.flush_all()
        names = self.F.facts_changed(before, financial_baseline(self.env), self.F.VENDOR[1], renamed['partner_id'], self.env)
        self.assertIsInstance(names, set, names)
        self.assertIn(bill.id, names)
        bill.invalidate_recordset()
        self.assertEqual((bill.state, bill.amount_total, bill.invoice_partner_display_name), ('posted', 900, self.F.VENDOR[1]))

    def test_only_the_renamed_suppliers_display_name_may_change_in_accounting(self):
        before = {'account_move': {1: {'commercial_partner_id': 7, 'invoice_partner_display_name': 'Gulf Readymix Concrete', 'amount_total': 5}},
                  'account_move_line': {}, 'jakh_project_control_entry': {}}
        renamed = {'account_move': {1: {'commercial_partner_id': 7, 'invoice_partner_display_name': 'Gulf Building Supplies Trading', 'amount_total': 5}},
                   'account_move_line': {}, 'jakh_project_control_entry': {}}
        self.assertEqual(self.F.facts_changed(before, renamed, 'Gulf Building Supplies Trading', 7, self.env), {1})
        amount = {**renamed, 'account_move': {1: {**renamed['account_move'][1], 'amount_total': 6}}}
        self.assertIsInstance(self.F.facts_changed(before, amount, 'Gulf Building Supplies Trading', 7, self.env), str)
        other = {**renamed, 'account_move': {1: {**renamed['account_move'][1], 'commercial_partner_id': 8}}}
        self.assertIsInstance(self.F.facts_changed(before, other, 'Gulf Building Supplies Trading', 7, self.env), str)
        added = {**before, 'jakh_project_control_entry': {5: {}}}
        self.assertIsInstance(self.F.facts_changed(before, added, 'Gulf Building Supplies Trading', 7, self.env), str)
