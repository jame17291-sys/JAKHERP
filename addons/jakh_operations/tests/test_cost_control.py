"""Cost control by WBS line and cost type (30 October 2026); fresh synthetic DB only."""
import re

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestCostControl(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        cls.manager = new_test_user(cls.env, login='jakh.cost.manager', groups='jakh_core.group_manager',
                                    context={'no_reset_password': True})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Cost control project', 'company_id': cls.company.id, 'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Blockwork', 'code': 'CC-01', 'project_id': cls.project.id, 'budget_amount': 1000,
            'budget_line_ids': [Command.create({'cost_type': 'material', 'name': 'Blocks', 'quantity': 100, 'unit_rate': 6}),
                                Command.create({'cost_type': 'labour', 'name': 'Masons', 'amount': 400})]})
        cls.wbs.action_release()
        cls.vendor = cls.env['res.partner'].create({'name': 'Cost control supplier', 'company_id': cls.company.id})
        cls.blocks = cls.env['product.product'].create({'name': 'Concrete block', 'type': 'consu', 'company_id': cls.company.id,
                                                        'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})

    def order(self, quantity, price):
        return self.env['purchase.order'].with_user(self.manager).create({
            'partner_id': self.vendor.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': self.blocks.id, 'product_qty': quantity, 'price_unit': price,
                                           'jakh_wbs_id': self.wbs.id, 'tax_ids': [Command.clear()]})]})

    def facts(self, line):
        return self.env['jakh.project.control.entry'].sudo().search(
            [('source_model', '=', line._name), ('source_id', '=', line.id), ('entry_type', '=', 'commitment')])

    def test_budget_lines_add_up_and_follow_quantity_times_rate(self):
        material = self.wbs.budget_line_ids.filtered(lambda line: line.cost_type == 'material')
        self.assertEqual(material.amount, 600)
        self.assertEqual(self.wbs.breakdown_amount, 1000)
        self.assertFalse(self.wbs.breakdown_difference)

    def test_direct_order_commits_against_the_wbs_with_its_cost_type(self):
        order = self.order(50, 6)
        line = order.order_line
        self.assertEqual(line.jakh_cost_type, 'material', 'Goods default to material')
        order.button_confirm()
        fact = self.facts(line)
        self.assertEqual((fact.amount, fact.cost_type, fact.wbs_id), (300, 'material', self.wbs))
        self.assertEqual(self.wbs.control_committed, 300)
        self.assertEqual(self.wbs.control_remaining, 700)
        self.assertIn(('المواد' if self.env.lang == 'ar_001' else 'Material'), self.wbs.cost_breakdown_html)
        line.write({'product_qty': 60})
        self.assertEqual(sum(self.facts(line).mapped('amount')), 360, 'Quantity changes move the commitment')
        order.button_cancel()
        self.assertEqual(sum(self.facts(line).mapped('amount')), 0, 'Cancelling releases it')
        self.assertEqual(self.wbs.control_committed, 0)

    def test_direct_order_receipts_and_bills_reach_the_wbs(self):
        """A line charged straight to a WBS line used to stop at its commitment (31 October 2026)."""
        order = self.order(30, 6)
        order.button_confirm()
        line = order.order_line
        for move in order.picking_ids.move_ids:
            move.write({'quantity': move.product_uom_qty, 'picked': True})
        order.picking_ids.move_ids._action_done()
        Entry = self.env['jakh.project.control.entry'].sudo()
        receipt = Entry.search([('wbs_id', '=', self.wbs.id), ('entry_type', '=', 'receipt')])
        self.assertEqual((receipt.amount, receipt.cost_type, receipt.partner_id), (180, 'material', self.vendor))
        self.assertEqual(self.wbs.control_received, 180)

        def account(code, name, kind, reconcile=False):
            return self.env['account.account'].create({'code': code, 'name': name, 'account_type': kind, 'reconcile': reconcile,
                                                       'company_ids': [Command.set(self.company.ids)]})
        expense = account('CCT902', 'Direct block cost', 'expense_direct_cost')
        self.vendor.property_account_payable_id = account('CCT904', 'Direct payables', 'liability_payable', True)
        journal = self.env['account.journal'].create({'name': 'Direct purchases', 'code': 'CCTP', 'type': 'purchase', 'company_id': self.company.id})
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_date': fields.Date.today(), 'journal_id': journal.id,
            'invoice_line_ids': [Command.create({'name': line.name, 'purchase_line_id': line.id, 'product_id': self.blocks.id,
                                                 'account_id': expense.id, 'quantity': 30, 'price_unit': 6, 'tax_ids': [Command.clear()]})]})
        bill.action_post()
        actual = Entry.search([('wbs_id', '=', self.wbs.id), ('entry_type', '=', 'actual_cost')])
        self.assertEqual((actual.amount, actual.cost_type, actual.account_move_line_id), (180, 'material', bill.invoice_line_ids))
        self.wbs.invalidate_recordset()
        self.assertEqual(self.wbs.control_actual, 180)
        self.assertEqual(self.wbs.control_committed, 180, 'The commitment stays as the order value')

    def test_a_line_without_a_wbs_reaches_no_project(self):
        order = self.env['purchase.order'].with_user(self.manager).create({
            'partner_id': self.vendor.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': self.blocks.id, 'product_qty': 5, 'price_unit': 6, 'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        for move in order.picking_ids.move_ids:
            move.write({'quantity': move.product_uom_qty, 'picked': True})
        order.picking_ids.move_ids._action_done()
        self.assertFalse(order.order_line._jakh_cost_target())
        self.assertFalse(self.env['jakh.project.control.entry'].sudo().search(
            [('source_model', '=', 'stock.move'), ('source_id', 'in', order.picking_ids.move_ids.ids)]))

    def test_over_budget_orders_are_blocked_or_reported(self):
        order = self.order(200, 6)  # 1,200 against a 1,000 budget
        with self.assertRaises(UserError):
            order.button_confirm()
        self.company.jakh_budget_check = 'warn'
        order.button_confirm()
        self.assertEqual(sum(self.facts(order.order_line).mapped('amount')), 1200)
        self.assertTrue(any((
            'تتجاوز ميزانيته المتبقية'
            if self.env.lang == 'ar_001' else
            'exceeds its remaining budget') in (message.body or '') for message in order.message_ids))
        self.assertLess(self.wbs.control_variance, 0, 'Committed cost above budget shows as an expected overrun')

    def test_every_line_needs_a_wbs_when_the_company_requires_it(self):
        self.company.jakh_require_wbs_on_purchases = True
        order = self.env['purchase.order'].with_user(self.manager).create({
            'partner_id': self.vendor.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': self.blocks.id, 'product_qty': 1, 'price_unit': 6, 'tax_ids': [Command.clear()]})]})
        with self.assertRaises(UserError):
            order.button_confirm()
        order.order_line.jakh_wbs_id = self.wbs
        order.button_confirm()
        self.assertEqual(order.state, 'purchase')

    def test_screens_open_with_the_filters_they_name(self):
        """An opening filter that its search view does not have is ignored without a message (faults list, no. 10)."""
        action = self.env.ref('jakh_operations.action_budget_lines')
        self.assertEqual(action.search_view_id, self.env.ref('jakh_operations.budget_line_search'))
        owned = self.env['ir.model.data'].search([('model', '=', 'ir.actions.act_window'), ('module', '=like', 'jakh%')])
        names = {row.res_id: row.complete_name for row in owned}
        missing = []
        for row in self.env['ir.actions.act_window'].browse(names).exists():
            wanted = re.findall(r'search_default_(\w+)', row.context or '')
            if wanted and row.res_model in self.env:
                arch = self.env[row.res_model].get_view(row.search_view_id.id, 'search')['arch']
                known = {node.get('name') for node in etree.fromstring(arch).iter('filter', 'field')}
                missing += ['%s: %s' % (names[row.id], name) for name in wanted if name not in known]
        self.assertFalse(missing)
