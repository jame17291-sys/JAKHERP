"""Landed costs (30 October 2026): freight and customs spread over received goods, into stock
value for stocked goods and to the WBS line for the rest."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestLandedCosts(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.manager = new_test_user(cls.env, login='jakh.landed.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        def account(code, name, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind, 'reconcile': reconcile,
                                                      'company_ids': [Command.set(cls.company.ids)]})
        cls.inventory = account('LCT901', 'Landed inventory', 'asset_current')
        cls.expense = account('LCT902', 'Landed material cost', 'expense_direct_cost')
        cls.freight = account('LCT903', 'Freight clearing', 'expense')
        payable = account('LCT904', 'Landed payables', 'liability_payable', True)
        stock_journal = cls.env['account.journal'].create({'name': 'Landed stock', 'code': 'LCTS', 'type': 'general', 'company_id': cls.company.id})
        cls.journal = cls.env['account.journal'].create({'name': 'Landed costs', 'code': 'LCTJ', 'type': 'general', 'company_id': cls.company.id})
        cls.purchases = cls.env['account.journal'].create({'name': 'Landed purchases', 'code': 'LCTP', 'type': 'purchase', 'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        category = cls.env['product.category'].create({'name': 'Landed average materials', 'property_valuation': 'real_time',
            'property_cost_method': 'average', 'property_stock_valuation_account_id': cls.inventory.id,
            'property_account_expense_categ_id': cls.expense.id})
        cls.steel = cls.env['product.product'].create({'name': 'Landed rebar', 'type': 'consu', 'is_storable': True, 'categ_id': category.id,
                                                       'supplier_taxes_id': [Command.clear()]})
        cls.tiles = cls.env['product.product'].create({'name': 'Landed tiles', 'type': 'consu', 'categ_id': category.id,
                                                       'supplier_taxes_id': [Command.clear()]})
        cls.vendor = cls.env['res.partner'].create({'name': 'Landed supplier', 'property_account_payable_id': payable.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Landed tower', 'company_id': cls.company.id,
                                                                                'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Frame', 'code': 'LCT-01', 'project_id': cls.project.id,
                                                                      'budget_amount': 10000})
        cls.wbs.action_release()

    def receive(self):
        order = self.env['purchase.order'].with_user(self.manager).create({
            'partner_id': self.vendor.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': self.steel.id, 'product_qty': 10, 'price_unit': 10, 'jakh_wbs_id': self.wbs.id,
                                           'tax_ids': [Command.clear()]}),
                           Command.create({'product_id': self.tiles.id, 'product_qty': 30, 'price_unit': 10, 'jakh_wbs_id': self.wbs.id,
                                           'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        for move in order.picking_ids.move_ids:
            move.write({'quantity': move.product_uom_qty, 'picked': True})
        order.picking_ids.move_ids._action_done()
        return order

    def charge(self, amount=40):
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_date': fields.Date.today(), 'journal_id': self.purchases.id,
            'invoice_line_ids': [Command.create({'name': 'Sea freight', 'account_id': self.freight.id, 'quantity': 1, 'price_unit': amount,
                                                 'tax_ids': [Command.clear()]})]})
        bill.action_post()
        return bill.invoice_line_ids

    def landed(self, order, charges):
        return self.env['jakh.landed.cost'].with_user(self.manager).create({
            'description': 'Sea freight, shipment 14', 'order_ids': [Command.set(order.ids)], 'charge_line_ids': [Command.set(charges.ids)],
            'journal_id': self.journal.id})

    def test_stocked_goods_take_their_share_into_average_cost_and_the_rest_reaches_the_wbs(self):
        order = self.receive()
        landed = self.landed(order, self.charge())
        self.assertTrue(landed.name.startswith('LC-'))
        self.assertEqual(landed.amount, 40)
        landed.action_compute()
        shares = {line.product_id: (line.amount, line.treatment) for line in landed.line_ids}
        self.assertEqual(shares, {self.steel: (10, 'stock'), self.tiles: (30, 'cost')})
        landed.action_post()
        self.assertEqual(landed.state, 'done')
        move = landed.move_id
        self.assertEqual((move.state, sum(move.line_ids.mapped('debit'))), ('posted', 40))
        self.assertEqual(move.line_ids.filtered(lambda line: line.account_id == self.freight).balance, -40)
        self.assertEqual(move.line_ids.filtered(lambda line: line.account_id == self.inventory).balance, 10)
        receipt = order.order_line.filtered(lambda line: line.product_id == self.steel).move_ids
        self.assertEqual(receipt.value, 110)
        self.assertAlmostEqual(self.steel.with_company(self.company).standard_price, 11)
        tiles = landed.line_ids.filtered(lambda line: line.product_id == self.tiles)
        fact = self.env['jakh.project.control.entry'].search([('source_model', '=', tiles._name), ('source_id', '=', tiles.id)])
        self.assertEqual((fact.amount, fact.wbs_id, fact.cost_type, fact.entry_type), (30, self.wbs, 'material', 'actual_cost'))
        self.assertEqual(fact.account_move_line_id.move_id, move)
        # Project cost is posted to the project's analytic account, as its bills are, so the
        # ledger-to-accounts reconciliation finds it on both sides.
        self.assertTrue(self.project.account_id)
        self.assertEqual(fact.account_move_line_id.analytic_distribution, {str(self.project.account_id.id): 100})
        self.assertFalse(move.line_ids.filtered(lambda line: line.account_id == self.inventory).analytic_distribution)
        month = self.env['jakh.ledger.reconciliation'].search([('project_id', '=', self.project.id),
                                                               ('date', '=', landed.date.replace(day=1))])
        self.assertEqual((month.gl_cost, month.ledger_cost, month.status), (30, 30, 'matched'))
        with self.assertRaises(UserError):
            landed.write({'description': 'Changed'})

    def test_a_charge_is_allocated_once_and_by_quantity_on_request(self):
        order = self.receive()
        charges = self.charge(80)
        first = self.landed(order, charges)
        first.write({'split_method': 'by_quantity'})
        first.action_compute()
        self.assertEqual(sorted(first.line_ids.mapped('amount')), [20, 60])
        first.action_post()
        second = self.landed(order, charges)
        second.action_compute()
        with self.assertRaises(UserError):
            second.action_post()

    def test_posted_landed_costs_keep_their_shares_and_journal(self):
        order = self.receive()
        landed = self.landed(order, self.charge())
        landed.action_compute(); landed.action_post()
        with self.assertRaises(AccessError):
            landed.line_ids[:1].with_user(self.manager).unlink()
        with self.assertRaises(UserError):
            landed.move_id.button_draft()
        with self.assertRaises(UserError):
            landed.move_id._reverse_moves()

    def test_a_charge_already_on_a_wbs_line_is_not_spread_again(self):
        order = self.receive()
        charge = self.charge()
        # The bill line already reached the project (as a direct project bill would).
        self.env['jakh.project.control.entry'].with_user(self.manager)._record(
            name='Freight', company=self.company, project=self.project, wbs=self.wbs, entry_type='actual_cost', amount=40,
            source_model=charge._name, source_id=charge.id, source_key='%s:%s:actual_cost' % (charge._name, charge.id))
        landed = self.landed(order, charge)
        landed.action_compute()
        with self.assertRaises(UserError):
            landed.action_post()
