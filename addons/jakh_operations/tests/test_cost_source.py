"""Cost source and category cost types on the project-control ledger (31 October 2026).

New facts say where their cost comes from; facts recorded before stay empty and are never
rewritten. Stock issued from a site store takes its product category's cost type, except on a
preliminaries WBS line, which wins."""
import ast
import re

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models.cost_control import product_cost_type


@tagged('post_install', '-at_install', 'jakh')
class TestCostSource(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='jakh.costsource.manager', groups='jakh_core.group_manager',
                                    context={'no_reset_password': True})
        cls.company = cls.env.company
        Account = cls.env['account.account']
        income = Account.create({'name': 'Cost source revenue', 'code': 'CSR905', 'account_type': 'income',
                                 'company_ids': [Command.set(cls.company.ids)]})
        receivable = Account.create({'name': 'Cost source receivables', 'code': 'CSR904', 'account_type': 'asset_receivable',
                                     'reconcile': True, 'company_ids': [Command.set(cls.company.ids)]})
        sales = cls.env['account.journal'].create({'name': 'Cost source sales', 'code': 'CSRS', 'type': 'sale', 'company_id': cls.company.id})
        customer = cls.env['res.partner'].create({'name': 'Cost source client', 'property_account_receivable_id': receivable.id})
        # Perpetual valuation, as site issues require (see test_material_completion).
        inventory = Account.create({'name': 'Cost source inventory', 'code': 'CSR901', 'account_type': 'asset_current',
                                    'company_ids': [Command.set(cls.company.ids)]})
        cls.expense = Account.create({'name': 'Cost source consumption', 'code': 'CSR902', 'account_type': 'expense_direct_cost',
                                      'company_ids': [Command.set(cls.company.ids)]})
        stock_journal = cls.env['account.journal'].create({'name': 'Cost source valuation', 'code': 'CSRV', 'type': 'general',
                                                           'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': inventory.id})
        valuation = {'property_valuation': 'real_time', 'property_cost_method': 'standard',
                     'property_stock_valuation_account_id': inventory.id, 'property_account_expense_categ_id': cls.expense.id}
        Category = cls.env['product.category']
        cls.ppe_category = Category.create({'name': 'QA site PPE', 'jakh_cost_type': 'preliminaries',
                                            'jakh_tracking_class': 'consumable', **valuation})
        cls.materials = Category.create({'name': 'QA site materials', **valuation})
        props = Category.create({'name': 'QA props', 'jakh_cost_type': 'equipment', 'jakh_tracking_class': 'returnable', **valuation})
        cls.prop_parts = Category.create({'name': 'QA prop parts', 'parent_id': props.id, **valuation})
        Product = cls.env['product.product']
        cls.helmet = Product.create({'name': 'QA safety helmet', 'type': 'consu', 'is_storable': True, 'standard_price': 10,
                                     'categ_id': cls.ppe_category.id})
        cls.cement = Product.create({'name': 'QA bagged cement', 'type': 'consu', 'is_storable': True, 'standard_price': 20,
                                     'categ_id': cls.materials.id})
        cls.prop_pin = Product.create({'name': 'QA prop pin', 'type': 'consu', 'is_storable': True, 'standard_price': 2,
                                       'categ_id': cls.prop_parts.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'QA cost source tower', 'company_id': cls.company.id,
                                                                                'user_id': cls.manager.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.manager)
        cls.works = Wbs.create({'name': 'Frame', 'code': 'CSR-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.prelims = Wbs.create({'name': 'Site establishment', 'code': 'CSR-P1', 'project_id': cls.project.id, 'budget_amount': 1000,
                                  'jakh_is_prelims': True, 'prelims_charge_type': 'time_related', 'jakh_exclude_from_progress': True})
        (cls.works | cls.prelims).action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'QA cost source contract', 'project_id': cls.project.id, 'partner_id': customer.id, 'journal_id': sales.id,
            'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'CSR-BOQ', 'name': 'Frame', 'wbs_id': cls.works.id, 'quantity': 10, 'unit_price': 100,
                                         'uom_id': cls.cement.uom_id.id}),
                         Command.create({'code': 'CSR-PRE', 'name': 'Preliminaries', 'wbs_id': cls.prelims.id, 'quantity': 1,
                                         'unit_price': 1000, 'uom_id': cls.cement.uom_id.id})]})
        cls.building = cls.env['jakh.project.location'].with_user(cls.manager).create({'name': 'Tower', 'code': 'CST', 'project_id': cls.project.id,
                                                                                      'kind': 'building'})
        cls.contract.line_ids.write({'location_id': cls.building.id})
        cls.contract.action_activate()
        cls.consumption = cls.env['stock.location'].create({'name': 'Cost source consumption', 'usage': 'inventory',
                                                           'company_id': cls.company.id, 'valuation_account_id': cls.expense.id})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.warehouse.int_type_id.write({'active': True})
        for product in (cls.helmet, cls.cement, cls.prop_pin):
            cls.env['stock.quant']._update_available_quantity(product, cls.warehouse.lot_stock_id, 50)

    def issue(self, product, wbs, quantity=2):
        """Issue a product from the main store to a WBS line; return its ledger fact."""
        line = self.contract.line_ids.filtered(lambda row: row.wbs_id == wbs)
        demand = self.env['jakh.material.request'].with_user(self.manager).create({
            'name': 'QA issue %s' % product.name, 'project_id': self.project.id, 'wbs_id': wbs.id, 'contract_line_id': line.id,
            'location_id': self.building.id, 'product_id': product.id, 'quantity': quantity,
            'source_location_id': self.warehouse.lot_stock_id.id, 'consumption_location_id': self.consumption.id, 'reason': 'QA issue'})
        demand.action_submit(); demand.action_approve()
        picking = self.env['stock.picking'].browse(demand.action_prepare_issue()['res_id'])
        picking.move_ids.write({'quantity': quantity, 'picked': True})
        picking.move_ids._action_done()
        return self.env['jakh.project.control.entry'].search([('source_model', '=', 'stock.move'), ('source_id', 'in', picking.move_ids.ids)])

    def test_issues_take_their_category_cost_type_and_a_preliminaries_line_wins(self):
        helmets = self.issue(self.helmet, self.works)
        self.assertEqual((helmets.entry_type, helmets.cost_type, helmets.cost_source), ('actual_cost', 'preliminaries', 'stock_issue'))
        # A category without a cost type takes its parent's.
        pins = self.issue(self.prop_pin, self.works)
        self.assertEqual(pins.cost_type, 'equipment')
        # Without any category cost type an issue is material, as before.
        cement = self.issue(self.cement, self.works)
        self.assertEqual(cement.cost_type, 'material')
        # Issued to a preliminaries WBS line, it is preliminaries whatever its category says.
        on_prelims = self.issue(self.cement, self.prelims)
        self.assertEqual((on_prelims.wbs_id, on_prelims.cost_type, on_prelims.cost_source), (self.prelims, 'preliminaries', 'stock_issue'))
        self.assertEqual(self.issue(self.prop_pin, self.prelims).cost_type, 'preliminaries')

    def test_preliminaries_flags_on_wbs_lines(self):
        cabins = self.env['jakh.wbs'].with_user(self.manager).create({
            'name': 'Cabins', 'code': 'CSR-P2', 'project_id': self.project.id, 'jakh_is_prelims': True, 'prelims_charge_type': 'fixed'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.works.with_user(self.manager).write({'prelims_charge_type': 'removal'})
        # Clearing the flag clears its charge; a released line can be flagged for later costs.
        cabins.with_user(self.manager).write({'jakh_is_prelims': False})
        self.assertFalse(cabins.prelims_charge_type)
        self.works.with_user(self.manager).write({'jakh_exclude_from_progress': True})
        self.assertTrue(self.works.jakh_exclude_from_progress)
        # "Budget by cost type" filters preliminaries: their cost type, or any line of a preliminaries WBS line.
        guards = self.env['jakh.wbs'].with_user(self.manager).create({
            'name': 'Security', 'code': 'CSR-P3', 'project_id': self.project.id, 'jakh_is_prelims': True})
        Budget = self.env['jakh.wbs.budget.line'].with_user(self.manager)
        guard_staff = Budget.create({'wbs_id': guards.id, 'cost_type': 'labour', 'name': 'Guards', 'amount': 300})
        hoarding = Budget.create({'wbs_id': cabins.id, 'cost_type': 'preliminaries', 'name': 'Hoarding', 'amount': 200})
        concrete = Budget.create({'wbs_id': cabins.id, 'cost_type': 'material', 'name': 'Concrete', 'amount': 100})
        arch = self.env.ref('jakh_operations.budget_line_search').arch
        domain = ast.literal_eval(re.search(r'<filter name="preliminaries"[^>]* domain="([^"]+)"', arch).group(1).replace('&apos;', "'"))
        found = Budget.search(domain + [('project_id', '=', self.project.id)])
        self.assertIn(guard_staff, found)
        self.assertIn(hoarding, found)
        self.assertNotIn(concrete, found)

    def test_purchase_defaults_follow_the_category_and_the_preliminaries_line(self):
        self.assertEqual(self.ppe_category._jakh_tracking_class(), 'consumable')
        self.assertEqual(self.prop_parts._jakh_tracking_class(), 'returnable')
        self.assertEqual(product_cost_type(self.helmet), 'preliminaries')
        self.assertEqual(product_cost_type(self.prop_pin), 'equipment')
        self.assertEqual(product_cost_type(self.cement), 'material')
        self.assertEqual(product_cost_type(self.cement, self.prelims), 'preliminaries')
        service = self.env['product.product'].create({'name': 'QA crane service', 'type': 'service'})
        self.assertEqual(product_cost_type(service), 'subcontract')
        Request = self.env['jakh.purchase.request'].with_user(self.manager)
        for wbs, product, expected in ((self.prelims, self.cement, 'preliminaries'), (self.works, self.helmet, 'preliminaries'),
                                       (self.works, self.cement, 'material')):
            request = Request.create({
                'name': 'QA site establishment', 'project_id': self.project.id, 'wbs_id': wbs.id,
                'material_plan_reference': 'QA plan', 'required_date': fields.Date.today(),
                'line_ids': [Command.create({'name': product.name, 'product_id': product.id, 'quantity': 3, 'uom_id': product.uom_id.id})]})
            self.assertEqual(request.line_ids.cost_type, expected, wbs.code + ' ' + product.name)

    def test_new_facts_record_their_source_and_older_facts_stay_empty(self):
        Entry = self.env['jakh.project.control.entry'].with_user(self.manager)
        values = dict(name='QA older fact', company=self.company, project=self.project, wbs=self.works, entry_type='commitment',
                      amount=100, source_model=self.project._name, source_id=self.project.id, source_key='qa-cost-source:older')
        older = Entry._record(**values)
        self.assertEqual(older.cost_source, 'other')
        # A fact recorded before the column existed has no cost source. A replay of it keeps it so:
        # the ledger is never rewritten, and reports derive the source from source_model.
        self.env.cr.execute('UPDATE jakh_project_control_entry SET cost_source = NULL WHERE id = %s', [older.id])
        older.invalidate_recordset(['cost_source'])
        self.assertEqual(Entry._record(**values), older)
        self.assertFalse(older.cost_source)
        with self.assertRaises(AccessError):
            older.write({'cost_source': 'purchase'})
        # Given explicitly, the cost source is kept; an unknown one, or an unknown dimension, is refused.
        hired = Entry._record(**{**values, 'source_key': 'qa-cost-source:hired', 'cost_source': 'hire_in'})
        self.assertEqual(hired.cost_source, 'hire_in')
        with self.assertRaises(ValidationError):
            Entry._record(**{**values, 'source_key': 'qa-cost-source:bad', 'cost_source': 'gift'})
        with self.assertRaises(ValidationError):
            Entry._record(**{**values, 'source_key': 'qa-cost-source:dimension', 'dimensions': {'not_a_dimension': 1}})
        # Revenue, forecasts and budget facts have no cost source.
        forecast = Entry._record(**{**values, 'source_key': 'qa-cost-source:forecast', 'entry_type': 'forecast_final_cost'})
        self.assertFalse(forecast.cost_source)

    def test_cost_sources_follow_the_source_document(self):
        Entry = self.env['jakh.project.control.entry']
        Feed = self.env['jakh.project.actual.feed'].with_user(self.manager)
        values = {'name': 'QA crew week', 'source_system': 'verified', 'actual_type': 'labour', 'external_id': 'QA-CSR-LAB',
                  'source_reference': 'QA timesheet', 'project_id': self.project.id, 'wbs_id': self.works.id,
                  'resource_reference': 'QA crew', 'quantity': 8, 'amount': 400}
        feed = Feed.create(values)
        self.assertEqual(Entry._jakh_infer_cost_source('actual_cost', feed._name, feed), 'labour')
        self.assertEqual(Entry._jakh_infer_cost_type('actual_cost', feed._name, feed), 'labour')
        plant = Feed.create({**values, 'external_id': 'QA-CSR-PLANT', 'actual_type': 'plant', 'source_system': 'plant',
                             'cost_type': 'preliminaries', 'resource_reference': 'QA site cabin'})
        self.assertEqual(Entry._jakh_infer_cost_source('actual_cost', plant._name, plant), 'internal_hire')
        # The feed's own cost type wins, such as preliminaries for a site cabin booked as plant.
        self.assertEqual(Entry._jakh_infer_cost_type('actual_cost', plant._name, plant), 'preliminaries')
        self.assertFalse(Entry._jakh_infer_cost_source('certified_revenue', feed._name, feed))
        supplier = self.env['res.partner'].create({'name': 'QA plant hire supplier'})
        service = self.env['product.product'].create({'name': 'QA excavator hire', 'type': 'service'})
        order = self.env['purchase.order'].create({'partner_id': supplier.id, 'order_line': [
            Command.create({'product_id': service.id, 'product_qty': 1, 'price_unit': 300, 'jakh_wbs_id': self.works.id,
                            'jakh_cost_type': 'equipment'}),
            Command.create({'product_id': self.cement.id, 'product_qty': 1, 'price_unit': 20, 'jakh_wbs_id': self.works.id}),
            Command.create({'product_id': service.id, 'product_qty': 1, 'price_unit': 400, 'jakh_wbs_id': self.works.id,
                            'jakh_cost_type': 'subcontract'})]})
        hire, goods, subcontract = order.order_line
        self.assertEqual(Entry._jakh_infer_cost_source('commitment', hire._name, hire), 'hire_in')
        self.assertEqual(Entry._jakh_infer_cost_source('commitment', goods._name, goods), 'purchase')
        self.assertEqual(Entry._jakh_infer_cost_source('commitment', subcontract._name, subcontract), 'subcontract')
        order.button_confirm()
        facts = Entry.search([('source_model', '=', 'purchase.order.line'), ('source_id', 'in', order.order_line.ids)])
        self.assertEqual(sorted(facts.mapped('cost_source')), ['hire_in', 'purchase', 'subcontract'])
