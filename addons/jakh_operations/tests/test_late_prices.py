"""Supplier prices that arrive after the goods were used (29 December 2026). Fresh synthetic database only.

Material bought at one price is received, and part of it is issued to a project. The supplier then bills another
price, credits part of it or charges more. Three records must say the same afterwards: the stock value, the accounts
and the project's cost. The journals and cost entries posted before stay as they were; the difference is a new pair."""
import importlib.util
import json
from datetime import timedelta

from odoo import Command, fields
from odoo.addons.jakh_operations.models import late_prices, material_workflow
from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


def an_hour_passes(env, product):
    """Odoo dates stock to the second, and a test does everything in one."""
    env.flush_all()
    for table in ('stock_move', 'stock_move_line'):
        env.cr.execute("UPDATE %s SET date = date - INTERVAL '1 hour' WHERE product_id = %%s AND state = 'done'" % table, [product.id])
    env.invalidate_all()


def receive_unbilled(env, product, quantity, price, lot=False):
    """An ordinary order, received before its bill. For the tests of documents that keep the cost of a movement."""
    company = env.company
    payable = env['account.account'].create({'name': 'Late price supplier', 'code': 'LTP990', 'account_type': 'liability_payable',
                                             'reconcile': True, 'company_ids': [Command.set(company.ids)]})
    order = env['purchase.order'].create({
        'partner_id': env['res.partner'].create({'name': 'Late price supplier', 'property_account_payable_id': payable.id}).id,
        'order_line': [Command.create({'product_id': product.id, 'product_qty': quantity, 'price_unit': price, 'tax_ids': [Command.clear()]})]})
    order.button_confirm()
    move = order.picking_ids.move_ids
    move.write({'quantity': quantity, 'picked': True})
    if lot:
        move.move_line_ids.lot_id = lot
    move._action_done()
    an_hour_passes(env, product)
    return order


def bill_late(env, order, price, user):
    journal = env['account.journal'].create({'name': 'Late price bills', 'code': 'LTPZ', 'type': 'purchase', 'company_id': env.company.id})
    bill = env['account.move'].browse(order.with_context(default_journal_id=journal.id).action_create_invoice()['res_id'])
    bill.write({'invoice_date': fields.Date.context_today(bill)})
    bill.invoice_line_ids.price_unit = price
    bill.with_user(user).action_post()
    env.invalidate_all()
    return bill


class LatePriceCase(TransactionCase):
    cost_method, tracking = 'average', False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        user = lambda login, groups: new_test_user(cls.env, login='late.' + login, groups=groups, context={'no_reset_password': True})
        cls.manager = user('manager', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')

        def account(code, kind, reconcile=False):
            return cls.env['account.account'].create({'name': 'Late price ' + kind, 'code': code, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.inventory, cls.expense = account('LTP901', 'asset_current'), account('LTP902', 'expense_direct_cost')
        payable, receivable = account('LTP903', 'liability_payable', True), account('LTP904', 'asset_receivable', True)
        income, cls.freight = account('LTP905', 'income'), account('LTP906', 'expense')

        def journal(code, kind):
            return cls.env['account.journal'].create({'name': 'Late price ' + kind, 'code': code, 'type': kind, 'company_id': cls.company.id})
        cls.stock_journal, sales, cls.purchases = journal('LTPV', 'general'), journal('LTPS', 'sale'), journal('LTPB', 'purchase')
        cls.company.write({'account_stock_journal_id': cls.stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        cls.category = cls.env['product.category'].create({
            'name': 'Late price materials', 'property_valuation': 'real_time', 'property_cost_method': cls.cost_method,
            'property_stock_valuation_account_id': cls.inventory.id, 'property_account_expense_categ_id': cls.expense.id})
        cls.steel = cls.env['product.product'].create({
            'name': 'Late price steel', 'type': 'consu', 'is_storable': True, 'categ_id': cls.category.id, 'tracking': cls.tracking,
            'supplier_taxes_id': [Command.clear()], 'purchase_method': 'receive'})
        if cls.tracking == 'lot':
            cls.steel.product_tmpl_id.lot_valuated = True
        client = cls.env['res.partner'].create({'name': 'Late price client', 'property_account_receivable_id': receivable.id})
        cls.vendor = cls.env['res.partner'].create({'name': 'Late price supplier', 'property_account_payable_id': payable.id})
        cls.project, cls.wbs, cls.contract = cls.site('Tower', 'LTP-01', client, sales, income)
        cls.other, cls.other_wbs, cls.other_contract = cls.site('Villa', 'LTP-02', client, sales, income)
        warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        warehouse.int_type_id.active = True
        cls.store = warehouse.lot_stock_id
        cls.consumption = cls.env['stock.location'].create({
            'name': 'Late price consumption', 'usage': 'inventory', 'company_id': cls.company.id, 'valuation_account_id': cls.expense.id})

    @classmethod
    def site(cls, name, code, client, journal, income):
        project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Late price ' + name, 'company_id': cls.company.id, 'user_id': cls.manager.id, 'privacy_visibility': 'employees'})
        project._jakh_prepare_cost_centre()
        wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Structure', 'code': code, 'project_id': project.id, 'budget_amount': 100000})
        wbs.action_release()
        contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': name + ' contract', 'project_id': project.id, 'partner_id': client.id, 'journal_id': journal.id, 'income_account_id': income.id,
            'line_ids': [Command.create({'code': code, 'name': 'Steelwork', 'wbs_id': wbs.id, 'quantity': 10, 'unit_price': 1000,
                                         'uom_id': cls.env.ref('uom.product_uom_unit').id})]})
        contract.line_ids.location_id = cls.env['jakh.project.location'].with_user(cls.manager).create({
            'name': 'Building', 'code': code, 'project_id': project.id, 'kind': 'building'})
        contract.action_activate()
        return project, wbs, contract

    def time_passes(self):
        an_hour_passes(self.env, self.steel)

    def lot(self, name):
        return self.env['stock.lot'].search([('name', '=', name), ('product_id', '=', self.steel.id)]) or self.env['stock.lot'].create({
            'name': name, 'product_id': self.steel.id, 'company_id': self.company.id})

    def buy(self, quantity, price, lot='L1', **line):
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({'product_id': self.steel.id, 'product_qty': quantity, 'price_unit': price, 'tax_ids': [Command.clear()], **line})]})
        order.button_confirm()
        move = order.picking_ids.move_ids
        move.write({'quantity': quantity, 'picked': True})
        if self.tracking == 'lot':
            move.move_line_ids.lot_id = self.lot(lot)
        move._action_done()
        self.time_passes()
        return order

    def issue(self, quantity, wbs=None, lot='L1'):
        wbs = wbs or self.wbs
        contract = self.contract if wbs == self.wbs else self.other_contract
        demand = self.env['jakh.material.request'].with_user(self.manager).create({
            'name': 'Late price demand', 'project_id': wbs.project_id.id, 'wbs_id': wbs.id, 'contract_line_id': contract.line_ids.id,
            'location_id': contract.line_ids.location_id.id,
            'product_id': self.steel.id, 'quantity': quantity, 'source_location_id': self.store.id,
            'consumption_location_id': self.consumption.id, 'reason': 'Steelwork'})
        demand.action_submit()
        demand.action_approve()
        move = self.env['stock.picking'].with_user(self.manager).browse(demand.action_prepare_issue()['res_id']).move_ids
        move.write({'quantity': quantity, 'picked': True})
        if self.tracking == 'lot':
            move.move_line_ids.lot_id = self.lot(lot)
        move._action_done()
        self.time_passes()
        return move.sudo()

    def give_back(self, issue, quantity):
        document = self.env['jakh.material.return'].with_user(self.manager).create({
            'name': 'Late price return', 'issue_move_id': issue.id, 'quantity': quantity, 'reason': 'Not needed'})
        proof = self.env['ir.attachment'].with_user(self.manager).create({
            'name': 'Return.txt', 'raw': b'Unused', 'res_model': document._name, 'res_id': document.id})
        document.write({'evidence_attachment_ids': [Command.set(proof.ids)]})
        document.action_submit()
        document.action_approve()
        move = self.env['stock.picking'].with_user(self.manager).browse(document.action_prepare_picking()['res_id']).move_ids
        move.write({'quantity': quantity, 'picked': True})
        if self.tracking == 'lot':
            move.move_line_ids.lot_id = issue.move_line_ids.lot_id
        move._action_done()
        self.time_passes()
        return move.sudo()

    def bill(self, order, price=None, quantity=None, date=None, post=True):
        action = order.with_context(default_journal_id=self.purchases.id).action_create_invoice()
        bill = self.env['account.move'].browse(action['res_id'])
        bill.invoice_date = date or fields.Date.context_today(bill)
        line = bill.invoice_line_ids
        line.write({'price_unit': line.price_unit if price is None else price, 'quantity': quantity or line.quantity})
        # Finance posts it, as in real life, with no rights over the site's stock documents.
        bill = bill.with_user(self.finance)
        if post:
            bill.action_post()
            self.assertEqual(bill.state, 'posted')
        return bill

    def credit(self, bill, price, quantity=None):
        note = bill.sudo()._reverse_moves([{'invoice_date': bill.invoice_date, 'date': bill.date, 'journal_id': bill.journal_id.id}])
        note.invoice_line_ids.write({'price_unit': price, 'quantity': quantity or bill.invoice_line_ids.quantity})
        note = note.with_user(self.finance)
        note.action_post()
        self.assertEqual(note.state, 'posted')
        return note

    # What each record says.
    def ledger(self, account):
        self.env.flush_all()
        lines = self.env['account.move.line'].search([('parent_state', '=', 'posted'), ('account_id', '=', account.id)])
        return self.company.currency_id.round(sum(lines.mapped('balance')))

    def cost(self, project=None):
        return self.company.currency_id.round(sum(self.env['jakh.project.control.entry'].sudo().search([
            ('project_id', '=', (project or self.project).id), ('entry_type', '=', 'actual_cost')]).mapped('amount')))

    def on_account(self, project=None):
        """What the project's own account shows."""
        lines = self.env['account.analytic.line'].sudo().search([('account_id', '=', (project or self.project).sudo().account_id.id)])
        return self.company.currency_id.round(-sum(lines.mapped('amount')))

    def check(self, tower, stock, villa=0, unbilled=0):
        """The projects' cost and accounts, the consumption account, the stock value and the inventory account, which holds
        received stock once its supplier has billed it."""
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual((self.cost(), self.cost(self.other)), (tower, villa), 'Project cost')
        self.assertEqual((self.on_account(), self.on_account(self.other)), (tower, villa), 'Project account')
        self.assertEqual(self.ledger(self.expense), self.company.currency_id.round(tower + villa), 'Consumption account')
        self.assertEqual(self.company.currency_id.round(self.steel.total_value), stock, 'Stock value')
        self.assertEqual(self.ledger(self.inventory), stock - unbilled, 'Inventory account')


@tagged('post_install', '-at_install', 'jakh')
class TestLatePrices(LatePriceCase):

    def test_bill_above_the_order_price(self):
        order = self.buy(10, 10)
        self.issue(4)
        self.bill(order, 12)
        self.check(tower=48, stock=72)

    def test_bill_below_the_order_price(self):
        order = self.buy(10, 10)
        self.issue(4)
        self.bill(order, 7.5)
        self.check(tower=30, stock=45)

    def test_same_price_that_is_no_whole_cent(self):
        order = self.buy(3, 10.005)
        self.issue(1)
        self.bill(order)
        self.assertAlmostEqual(self.ledger(self.inventory) + self.ledger(self.expense), 30.02)
        self.check(tower=self.cost(), stock=self.ledger(self.inventory))

    def test_bill_for_a_later_receipt_of_mixed_stock(self):
        """Average cost mixes both receipts, so the issue used some of each."""
        self.bill(self.buy(10, 10))
        later = self.buy(10, 10)
        self.issue(10)
        self.bill(later, 20)
        self.check(tower=150, stock=150)

    def test_two_projects_share_the_difference(self):
        order = self.buy(10, 10)
        self.issue(4)
        self.issue(5, self.other_wbs)
        self.bill(order, 12)
        self.check(tower=48, villa=60, stock=12)

    def test_goods_returned_from_site(self):
        order = self.buy(10, 10)
        issue = self.issue(4)
        self.give_back(issue, 1)
        self.issue(2, self.other_wbs)
        self.bill(order, 12)
        self.check(tower=36, villa=24, stock=60)

    def test_bill_taken_back_and_posted_again(self):
        order = self.buy(10, 10)
        self.issue(4)
        bill = self.bill(order, 12)
        bill.button_draft()
        self.assertEqual(self.cost(), 40)
        bill.invoice_line_ids.price_unit = 11
        bill.action_post()
        self.check(tower=44, stock=66)

    def test_part_bills(self):
        order = self.buy(10, 10)
        self.issue(4)
        self.bill(order, 12, 5)
        self.assertEqual(self.cost(), 44)
        self.bill(order, 12, 5)
        self.check(tower=48, stock=72)

    def test_credit_for_the_price_only(self):
        order = self.buy(10, 10)
        self.issue(4)
        bill = self.bill(order, 12)
        self.credit(bill, 2)
        self.check(tower=40, stock=60)

    def test_credit_before_the_goods_are_used(self):
        order = self.buy(10, 12)
        self.credit(self.bill(order, 12), 2)
        self.check(tower=0, stock=100)
        self.issue(4)
        self.check(tower=40, stock=60)

    def test_debit_note_for_the_price_only(self):
        order = self.buy(10, 10)
        self.issue(4)
        bill = self.bill(order, 10)
        wizard = self.env['account.debit.note'].with_context(active_model='account.move', active_ids=bill.ids).create({
            'date': bill.date, 'copy_lines': True, 'journal_id': self.purchases.id})
        note = self.env['account.move'].browse(wizard.create_debit()['res_id'])
        note.invoice_line_ids.price_unit = 2
        note.with_user(self.finance).action_post()
        self.assertEqual(note.state, 'posted')
        self.check(tower=48, stock=72)

    def test_order_price_corrected_before_the_bill(self):
        order = self.buy(10, 10)
        self.issue(4)
        order.order_line.price_unit = 12
        self.assertEqual(self.cost(), 48)
        self.bill(order)
        self.check(tower=48, stock=72)

    def test_more_ordered_after_some_was_used(self):
        order = self.buy(3, 3.335)
        self.issue(1)
        order.order_line.product_qty = 5
        self.env.invalidate_all()
        self.assertEqual(self.cost(), self.ledger(self.expense))
        self.bill(order)
        self.check(tower=self.cost(), stock=self.ledger(self.inventory))

    def test_what_was_posted_stays_and_the_difference_names_its_source(self):
        order = self.buy(10, 10)
        issue = self.issue(4)
        journal, facts = issue.account_move_id, self.env['jakh.project.control.entry'].sudo()
        mine = [('source_model', '=', 'stock.move'), ('source_id', '=', issue.id), ('entry_type', '=', 'actual_cost')]
        fact = facts.search(mine)

        def posted():
            return (journal.line_ids.read(['balance', 'account_id', 'write_date']), fact.read(['amount', 'quantity', 'write_date']))
        before = posted()
        bill = self.bill(order, 12)
        self.env.invalidate_all()
        self.assertEqual(posted(), before)
        added = facts.search(mine) - fact
        self.assertEqual((added.amount, added.quantity, added.date), (8, 0, bill.date))
        for name in ('project_id', 'wbs_id', 'contract_line_id', 'location_id', 'cost_type', 'cost_source'):
            self.assertEqual(added[name], fact[name], name)
        entry = added.account_move_line_id.move_id
        self.assertEqual((entry.state, entry.journal_id, entry.date), ('posted', self.stock_journal, bill.date))
        self.assertIn(bill.name, entry.ref)
        self.assertEqual(entry.line_ids.stock_move_id, issue)
        self.assertEqual(entry.create_uid, self.finance)
        self.assertIn(entry.name, ''.join(map(str, bill.sudo().message_ids.mapped('body'))))

    def test_nothing_is_posted_when_the_price_is_as_ordered(self):
        order = self.buy(10, 10)
        self.issue(4)
        entries = self.env['account.move'].search_count([('journal_id', '=', self.stock_journal.id)])
        self.bill(order)
        self.assertEqual(self.env['account.move'].search_count([('journal_id', '=', self.stock_journal.id)]), entries)
        self.check(tower=40, stock=60)

    def test_an_old_bill_is_corrected_on_the_day_of_the_issue(self):
        order = self.buy(10, 10)
        issue = self.issue(4)
        self.bill(order, 12, date=fields.Date.context_today(self.env.user) - timedelta(days=45))
        entry = self.env['account.move.line'].search([('stock_move_id', '=', issue.id)]).move_id - issue.account_move_id
        self.assertEqual(entry.date, issue.account_move_id.date)
        self.check(tower=48, stock=72)

    def test_a_bill_of_a_locked_month(self):
        today = fields.Date.context_today(self.env.user)
        order = self.buy(10, 10)
        self.issue(4)
        self.company.fiscalyear_lock_date = today - timedelta(days=30)
        bill = self.bill(order, 12, date=today - timedelta(days=45))
        self.assertGreater(bill.date, self.company.fiscalyear_lock_date)
        self.check(tower=48, stock=72)

    def test_the_messages_are_in_the_language_of_the_user(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module']._load_module_terms(['jakh_operations'], ['ar_001'], overwrite=True)
        self.finance.sudo().lang = 'ar_001'
        order = self.buy(10, 10)
        self.issue(4)
        self.project.with_user(self.manager)._jakh_set_closed(True)
        bill = self.bill(order, 12, post=False).with_context(lang='ar_001')
        bill.action_post()
        note = ''.join(map(str, bill.sudo().message_ids.mapped('body')))
        self.assertIn('استُخدم جزء من هذه البضاعة', note)
        self.assertIn('مغلق', note)
        entry = self.env['account.move.line'].search([('stock_move_id.product_id', '=', self.steel.id), ('account_id', '=', self.expense.id)]).move_id
        self.assertTrue([ref for ref in entry.mapped('ref') if ref and ref.startswith('تغيّر السعر')])

    def test_the_upgrade_corrects_billed_quantities(self):
        order = self.buy(10, 10)
        self.credit(self.bill(order), 2)
        untouched = self.buy(5, 10)
        self.env.flush_all()
        self.env.cr.execute('UPDATE purchase_order_line SET qty_invoiced = 0 WHERE order_id IN %s', [(order | untouched)._ids])
        self.env.invalidate_all()
        path = get_module_path('jakh_operations') + '/migrations/20.0.6.30.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('late_price_migration', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        journals = self.env['account.move'].search_count([])
        script.migrate(self.env.cr, '20.0.6.29.9')
        self.env.invalidate_all()
        self.assertEqual((order.order_line.qty_invoiced, order.order_line.qty_to_invoice), (10, 0))
        self.assertEqual((untouched.order_line.qty_invoiced, self.env['account.move'].search_count([])), (0, journals))

    def test_a_closed_project_keeps_its_cost(self):
        order = self.buy(10, 10)
        issue = self.issue(4)
        self.issue(5, self.other_wbs)
        self.project.with_user(self.manager)._jakh_set_closed(True)
        bill = self.bill(order, 12)
        self.env.invalidate_all()
        self.assertEqual((self.cost(), self.cost(self.other)), (40, 60))
        self.assertEqual((self.on_account(), self.on_account(self.other)), (40, 60))
        self.assertEqual((self.ledger(self.expense), self.ledger(self.inventory), issue.value), (108, 12, -48))
        self.assertIn(self.project.display_name, ''.join(map(str, bill.sudo().message_ids.mapped('body'))))

    def send_back(self, order, quantity):
        back = order.picking_ids._create_return()
        back.action_confirm()
        back.action_assign()
        back.move_ids.write({'quantity': quantity, 'picked': True})
        back.move_ids._action_done()
        self.time_passes()

    def test_goods_sent_back_before_the_bill(self):
        order = self.buy(10, 10)
        self.issue(4)
        self.send_back(order, 2)
        self.bill(order, 12, 8)
        self.check(tower=48, stock=48)

    def test_goods_sent_back_and_credited(self):
        order = self.buy(10, 10)
        self.issue(4)
        bill = self.bill(order, 12)
        self.send_back(order, 2)
        self.credit(bill, 12, 2)
        self.check(tower=48, stock=48)

    def test_goods_sent_back_while_others_are_not_billed(self):
        """Until every kept unit is billed, those without a bill keep the order price."""
        order = self.buy(10, 10)
        self.issue(4)
        self.send_back(order, 2)
        self.bill(order, 12, 5)
        self.assertEqual(self.cost(), 44)
        self.bill(order, 12, 3)
        self.check(tower=48, stock=48)

    def test_two_bills_posted_together(self):
        first, second = self.buy(10, 10), self.buy(10, 10)
        self.issue(10)
        bills = self.bill(first, 12, post=False) | self.bill(second, 14, post=False)
        bills.action_post()
        self.check(tower=130, stock=130)

    def test_billed_quantity_after_a_price_credit(self):
        order = self.buy(10, 10)
        bill = self.bill(order, 12)
        self.credit(bill, 2)
        line = order.order_line
        self.assertEqual((line.qty_invoiced, line.qty_to_invoice, order.invoice_status), (10, 0, 'invoiced'))
        self.credit(bill, 12)
        self.assertEqual((line.qty_invoiced, line.qty_to_invoice), (0, 10))

    def test_landed_cost_on_mixed_stock(self):
        self.bill(self.buy(10, 10))
        later = self.buy(10, 10)
        self.bill(later)
        self.issue(10)
        freight = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'invoice_date': fields.Date.today(), 'journal_id': self.purchases.id,
            'invoice_line_ids': [Command.create({'name': 'Freight', 'account_id': self.freight.id, 'quantity': 1, 'price_unit': 100,
                                                 'tax_ids': [Command.clear()]})]})
        freight.action_post()
        landed = self.env['jakh.landed.cost'].with_user(self.finance).create({
            'description': 'Freight', 'order_ids': [Command.set(later.ids)], 'charge_line_ids': [Command.set(freight.invoice_line_ids.ids)],
            'journal_id': self.stock_journal.id})
        landed.action_compute()
        landed.action_post()
        self.check(tower=150, stock=150)

    def test_the_issue_charges_the_project_and_the_bill_does_not(self):
        order = self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        bill = self.bill(order)
        self.assertEqual((bill.sudo().invoice_line_ids.account_id, bill.sudo().invoice_line_ids.analytic_distribution or {}), (self.inventory, {}))
        self.check(tower=0, stock=100)
        issue = self.issue(4)
        self.check(tower=40, stock=60)
        self.assertEqual({line.account_id: line.analytic_distribution or {} for line in issue.account_move_id.line_ids},
                         {self.expense: {str(self.project.sudo().account_id.id): 100}, self.inventory: {}})
        self.give_back(issue, 1)
        self.check(tower=30, stock=70)
        report = self.env['jakh.ledger.reconciliation'].search([('project_id', '=', self.project.id)])
        self.assertEqual((report.gl_cost, report.ledger_cost, report.status), (30, 30, 'matched'))

    def test_a_bill_never_charges_the_project_for_stock(self):
        """Also not when the order or the draft bill names the project, or when it is credited afterwards."""
        charge = {str(self.project.sudo().account_id.id): 100}
        order = self.buy(10, 10, analytic_distribution=charge)
        bill = self.bill(order, post=False)
        bill.sudo().invoice_line_ids.analytic_distribution = charge
        bill.action_post()
        self.issue(4)
        self.check(tower=40, stock=60)
        self.credit(bill, 10)
        self.check(tower=40, stock=60, unbilled=100)

    def test_odoo_transfer_costs_are_not_added(self):
        """Odoo can charge a project for a transfer by itself. The journal of the issue has charged it already."""
        self.bill(self.buy(10, 10))
        self.store.warehouse_id.int_type_id.analytic_costs = True
        self.issue(4)
        self.check(tower=40, stock=60)

    def charge_the_project_when_used(self):
        path = get_module_path('jakh_operations') + '/migrations/20.0.6.31.0/end-migrate.py'
        spec = importlib.util.spec_from_file_location('charge_project', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.6.30.0')

    def test_the_upgrade_moves_the_charge_from_the_bill_to_the_issue(self):
        project = {str(self.project.sudo().account_id.id): 100}
        order = self.buy(10, 10)
        issue = self.issue(4)
        bill = self.bill(order, 12)
        draft = self.bill(self.buy(10, 12), post=False)
        self.check(tower=48, stock=192, unbilled=120)
        # As it was before: the bill names the project, and the issue and its price difference do not.
        token = {'_jakh_material_posting': material_workflow._MATERIAL_POST}
        (bill | draft).sudo().invoice_line_ids.analytic_distribution = project
        self.env['account.move.line'].search([('stock_move_id', '=', issue.id)]).with_context(**token).analytic_distribution = False
        self.assertEqual(self.on_account(), 120)
        amounts = self.env['account.move.line'].search_read([], ['balance', 'account_id', 'date', 'move_id'])
        for _run in range(2):
            self.charge_the_project_when_used()
            self.check(tower=48, stock=192, unbilled=120)
            self.assertFalse(any((bill | draft).sudo().invoice_line_ids.mapped('analytic_distribution')))
        self.assertEqual(self.env['account.move.line'].search_read([], ['balance', 'account_id', 'date', 'move_id']), amounts)
        self.issue(1)
        self.check(tower=60, stock=180, unbilled=120)

    def test_the_upgrade_reaches_the_posted_bills_of_requested_material(self):
        """A posted bill of material that was requested for a project is sealed. The rehearsal on the demo's own data stopped on it."""
        request = self.env['jakh.purchase.request'].with_user(self.manager).create({
            'name': 'Late price requisition', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'material_plan_reference': 'Synthetic plan', 'supplier_id': self.vendor.id,
            'line_ids': [Command.create({'name': 'Steel', 'product_id': self.steel.id, 'quantity': 10, 'uom_id': self.steel.uom_id.id})]})
        order = self.buy(10, 10)
        line = self.bill(order, 10).sudo().invoice_line_ids
        # As a release before this one left it: the order line of the requisition, and the project on the posted bill.
        self.env.flush_all()
        self.env.cr.execute('UPDATE purchase_order_line SET jakh_request_line_id = %s WHERE id = %s', [request.line_ids.id, order.order_line.id])
        self.env.cr.execute('UPDATE account_move_line SET analytic_distribution = %s WHERE id = %s',
                            [json.dumps({str(self.project.sudo().account_id.id): 100}), line.id])
        self.env.invalidate_all()
        with self.assertRaises(AccessError), self.cr.savepoint():
            line.analytic_distribution = False
        self.charge_the_project_when_used()
        self.assertFalse(line.analytic_distribution)
        self.assertEqual((line.balance, line.parent_state), (100, 'posted'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            line.analytic_distribution = {str(self.project.sudo().account_id.id): 100}

    def test_other_edits_of_a_posted_issue_are_still_refused(self):
        order = self.buy(10, 10)
        issue = self.issue(4)
        for context in ({}, {'_jakh_repricing': True}, {'_jakh_repricing': {'before': {}, 'active': True}}):
            for values in ({'value': -1}, {'quantity': 3}, {'date': '2026-01-01 08:00:00'}):
                with self.subTest(context=context, values=values), self.assertRaises(AccessError), self.cr.savepoint():
                    issue.with_context(**context).write(values)
        token = late_prices._Repricing()
        token.active = False
        with self.assertRaises(AccessError), self.cr.savepoint():
            issue.with_context(_jakh_repricing=token).write({'value': -1})
        with self.assertRaises(AccessError), self.cr.savepoint():
            order.picking_ids.move_ids.with_user(self.manager).value_manual = 200

    def test_a_bill_opened_from_another_company(self):
        order = self.buy(10, 10)
        self.issue(4)
        elsewhere = self.env['res.company'].create({'name': 'Late price elsewhere'})
        self.finance.sudo().company_ids |= elsewhere
        bill = self.bill(order, 12, post=False)
        bill.with_context(allowed_company_ids=[elsewhere.id, self.company.id]).action_post()
        self.check(tower=48, stock=72)


@tagged('post_install', '-at_install', 'jakh')
class TestLatePricesFifo(LatePriceCase):
    cost_method = 'fifo'

    def test_bill_reaches_only_the_goods_it_paid_for(self):
        first, second = self.buy(5, 10), self.buy(5, 10)
        self.issue(4)
        self.issue(3, self.other_wbs)
        self.bill(first, 12)
        self.bill(second, 20)
        self.check(tower=48, villa=52, stock=60)


@tagged('post_install', '-at_install', 'jakh')
class TestLatePricesByLot(LatePriceCase):
    tracking = 'lot'

    def test_bill_reaches_only_its_own_lot(self):
        first, second = self.buy(5, 10, 'A'), self.buy(5, 10, 'B')
        self.issue(4, lot='A')
        self.issue(3, self.other_wbs, lot='B')
        self.bill(first, 12)
        self.bill(second, 20)
        self.check(tower=48, villa=60, stock=52)


@tagged('post_install', '-at_install', 'jakh')
class TestLatePricesStandard(LatePriceCase):
    cost_method = 'standard'

    def test_a_standard_cost_does_not_follow_the_bill(self):
        self.steel.standard_price = 10
        order = self.buy(10, 10)
        self.issue(4)
        self.bill(order, 12)
        self.assertEqual((self.cost(), self.ledger(self.expense)), (40, 40))
