"""Cost control by WBS line and cost type (30 October 2026); fresh synthetic DB only."""
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestCostControl(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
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
        self.assertIn('Material', self.wbs.cost_breakdown_html)
        line.write({'product_qty': 60})
        self.assertEqual(sum(self.facts(line).mapped('amount')), 360, 'Quantity changes move the commitment')
        order.button_cancel()
        self.assertEqual(sum(self.facts(line).mapped('amount')), 0, 'Cancelling releases it')
        self.assertEqual(self.wbs.control_committed, 0)

    def test_over_budget_orders_are_blocked_or_reported(self):
        order = self.order(200, 6)  # 1,200 against a 1,000 budget
        with self.assertRaises(UserError):
            order.button_confirm()
        self.company.jakh_budget_check = 'warn'
        order.button_confirm()
        self.assertEqual(sum(self.facts(order.order_line).mapped('amount')), 1200)
        self.assertTrue(any('exceeds its remaining budget' in (message.body or '') for message in order.message_ids))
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
