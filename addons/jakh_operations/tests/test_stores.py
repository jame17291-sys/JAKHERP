"""Site stores (30 October 2026): a project's own store, multi-item material requests and
budgeted against issued material quantities."""
from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestStores(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='jakh.stores.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        cls.storekeeper = new_test_user(cls.env, login='jakh.stores.keeper', groups='jakh_core.group_storekeeper', context={'no_reset_password': True})
        cls.company = cls.env.company
        Account = cls.env['account.account']
        income = Account.create({'name': 'Stores revenue', 'code': 'STR905', 'account_type': 'income', 'company_ids': [Command.set(cls.company.ids)]})
        receivable = Account.create({'name': 'Stores receivables', 'code': 'STR904', 'account_type': 'asset_receivable', 'reconcile': True,
                                     'company_ids': [Command.set(cls.company.ids)]})
        sales = cls.env['account.journal'].create({'name': 'Stores sales', 'code': 'STRS', 'type': 'sale', 'company_id': cls.company.id})
        customer = cls.env['res.partner'].create({'name': 'Stores client', 'property_account_receivable_id': receivable.id})
        # Perpetual valuation, as site issues require (see test_material_completion).
        inventory = Account.create({'name': 'Stores inventory', 'code': 'STR901', 'account_type': 'asset_current', 'company_ids': [Command.set(cls.company.ids)]})
        expense = Account.create({'name': 'Stores site consumption', 'code': 'STR902', 'account_type': 'expense_direct_cost',
                                  'company_ids': [Command.set(cls.company.ids)]})
        stock_journal = cls.env['account.journal'].create({'name': 'Stores valuation', 'code': 'STRV', 'type': 'general', 'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': inventory.id})
        category = cls.env['product.category'].create({'name': 'Stores perpetual materials', 'property_valuation': 'real_time',
            'property_cost_method': 'standard', 'property_stock_valuation_account_id': inventory.id, 'property_account_expense_categ_id': expense.id})
        cls.cement = cls.env['product.product'].create({'name': 'Stores cement', 'type': 'consu', 'is_storable': True, 'standard_price': 10,
                                                        'categ_id': category.id})
        cls.steel = cls.env['product.product'].create({'name': 'Stores rebar', 'type': 'consu', 'is_storable': True, 'standard_price': 20,
                                                       'categ_id': category.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Marina stores project', 'company_id': cls.company.id,
                                                                                'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Substructure', 'code': 'STR-01', 'project_id': cls.project.id, 'budget_amount': 1000,
            'budget_line_ids': [Command.create({'cost_type': 'material', 'name': 'Cement', 'product_id': cls.cement.id, 'quantity': 4,
                                                'unit_rate': 10, 'uom_id': cls.cement.uom_id.id})]})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Stores contract', 'project_id': cls.project.id, 'partner_id': customer.id, 'journal_id': sales.id, 'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'STR-BOQ', 'name': 'Raft foundation', 'wbs_id': cls.wbs.id, 'quantity': 10, 'unit_price': 100,
                                         'uom_id': cls.cement.uom_id.id})]})
        cls.location = cls.env['jakh.project.location'].with_user(cls.manager).create({'name': 'Tower A', 'code': 'TA', 'project_id': cls.project.id,
                                                                                      'kind': 'building'})
        cls.contract.line_ids.write({'location_id': cls.location.id})
        cls.contract.action_activate()
        cls.consumption = cls.env['stock.location'].create({'name': 'Stores consumption', 'usage': 'inventory', 'company_id': cls.company.id,
                                                           'valuation_account_id': expense.id})

    def test_site_store_is_created_once_per_project(self):
        self.project.with_user(self.manager).action_jakh_create_store()
        store = self.project.jakh_warehouse_id
        self.assertTrue(store)
        self.assertEqual(store.company_id, self.company)
        self.assertEqual(store.jakh_project_ids, self.project)
        self.project.with_user(self.manager).action_jakh_create_store()
        self.assertEqual(self.project.jakh_warehouse_id, store)
        stock = self.project.with_user(self.manager).action_jakh_store_stock()
        self.assertIn(('location_id', 'child_of', store.view_location_id.id), stock['domain'])
        # Items lent to the project are held beside the store's stock, never inside it (plan E5, critique 33).
        lent = self.project.jakh_returnable_location_id
        self.assertEqual((lent.usage, lent.location_id, lent.jakh_returnable_project_id), ('internal', store.view_location_id, self.project))
        self.assertFalse(self.env['stock.location'].search_count([('id', '=', lent.id), ('id', 'child_of', store.lot_stock_id.id)]))
        self.assertIn(('location_id.jakh_returnable_project_id', '=', False), stock['domain'])
        other = self.env['project.project'].with_user(self.manager).create({'name': 'Marina stores annex', 'company_id': self.company.id})
        other.with_user(self.manager).action_jakh_create_store()
        self.assertNotEqual(other.jakh_warehouse_id.code, store.code)

    def test_a_multi_item_request_submits_one_request_per_material(self):
        self.project.with_user(self.manager).action_jakh_create_store()
        Batch = self.env['jakh.material.request.batch'].with_user(self.manager)
        batch = Batch.new({'project_id': self.project.id})
        batch._onchange_project_store()
        self.assertEqual(batch.source_location_id, self.project.jakh_warehouse_id.lot_stock_id)
        batch = Batch.create({
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'contract_line_id': self.contract.line_ids.id, 'location_id': self.location.id,
            'source_location_id': self.project.jakh_warehouse_id.lot_stock_id.id, 'consumption_location_id': self.consumption.id,
            'reason': 'Raft pour, zone 1',
            'line_ids': [Command.create({'product_id': self.cement.id, 'quantity': 3}),
                         Command.create({'product_id': self.steel.id, 'quantity': 2, 'note': 'T16 bars'})]})
        self.assertTrue(batch.name.startswith('SMR-'))
        self.assertEqual(batch.state, 'draft')
        batch.action_submit()
        requests = batch.request_ids
        self.assertEqual(len(requests), 2)
        self.assertEqual(sorted(requests.mapped('name')), [batch.name + '/01', batch.name + '/02'])
        self.assertEqual(set(requests.mapped('state')), {'submitted'})
        self.assertEqual(batch.state, 'submitted')
        self.assertIn('T16 bars', requests.filtered(lambda row: row.product_id == self.steel).reason)
        with self.assertRaises(AccessError):
            batch.write({'reason': 'Changed after submission'})
        with self.assertRaises(AccessError):
            requests[:1].with_user(self.manager).write({'batch_id': False})
        with self.assertRaises(AccessError):
            Batch.with_user(self.storekeeper).create({'project_id': self.project.id})
        requests.with_user(self.manager).action_cancel()
        self.assertEqual(batch.state, 'cancelled')

    def test_material_budget_lines_compare_budgeted_and_issued_quantity(self):
        line = self.wbs.budget_line_ids
        self.assertEqual((line.issued_quantity, line.remaining_quantity, line.over_budget), (0, 4, False))
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        warehouse.int_type_id.write({'active': True})
        self.env['stock.quant']._update_available_quantity(self.cement, warehouse.lot_stock_id, 10)
        demand = self.env['jakh.material.request'].with_user(self.manager).create({
            'name': 'Cement for raft', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'contract_line_id': self.contract.line_ids.id,
            'location_id': self.location.id, 'product_id': self.cement.id, 'quantity': 5, 'source_location_id': warehouse.lot_stock_id.id,
            'consumption_location_id': self.consumption.id, 'reason': 'Raft pour.'})
        demand.action_submit(); demand.action_approve()
        issue = self.env['stock.picking'].browse(demand.action_prepare_issue()['res_id'])
        issue.move_ids.write({'quantity': 5, 'picked': True})
        issue.move_ids._action_done()
        line.invalidate_recordset()
        self.assertEqual(line.issued_quantity, 5)
        self.assertEqual(line.remaining_quantity, -1)
        self.assertAlmostEqual(line.usage_percent, 125)
        self.assertTrue(line.over_budget)
        line.with_context(jakh_budget_line_system=True).sudo().write({'wastage_percent': 30})
        line.invalidate_recordset()
        self.assertFalse(line.over_budget)

    def test_products_and_wastage_are_linked_after_release_without_touching_amounts(self):
        project_manager = new_test_user(self.env, login='jakh.stores.pm', groups='jakh_core.group_project_manager', context={'no_reset_password': True})
        self.project.message_subscribe(partner_ids=project_manager.partner_id.ids)
        line = self.wbs.budget_line_ids.with_user(project_manager)
        line.write({'product_id': self.steel.id, 'wastage_percent': 10})
        self.assertEqual((line.product_id, line.wastage_percent), (self.steel, 10))
        with self.assertRaises(AccessError):
            line.write({'quantity': 8})
        with self.assertRaises(AccessError):
            self.wbs.budget_line_ids.with_user(self.manager).write({'unit_rate': 99})  # released: through a budget revision
