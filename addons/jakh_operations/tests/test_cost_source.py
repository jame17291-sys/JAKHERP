"""Cost source and category cost types on the project-control ledger (31 October 2026).

New facts say where their cost comes from; facts recorded before stay empty and are never
rewritten. Stock issued from a site store takes its product category's cost type, except on a
preliminaries WBS line, which wins."""
import ast
import re

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models.cost_control import product_cost_type


@tagged('post_install', '-at_install', 'jakh')
class TestCostSource(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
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
        # Tools counted by quantity may be issued; returnable items are lent, never issued (plan E5).
        props = Category.create({'name': 'QA props', 'jakh_cost_type': 'equipment', 'jakh_tracking_class': 'quantity_tool', **valuation})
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
        # Services bought for site establishment: plant hire (an equipment category), guarding (no
        # category cost type, so a subcontract) and waste collection (seeded preliminaries services).
        hire = Category.create({'name': 'QA plant hire services', 'jakh_cost_type': 'equipment', 'jakh_tracking_class': 'service'})
        cls.generator = Product.create({'name': 'QA generator hire', 'type': 'service', 'categ_id': hire.id, 'purchase_method': 'receive'})
        cls.guarding = Product.create({'name': 'QA site guarding', 'type': 'service', 'purchase_method': 'receive'})
        cls.waste = Product.create({'name': 'QA skip collection', 'type': 'service', 'purchase_method': 'receive',
                                    'categ_id': cls.env.ref('jakh_operations.product_category_cleaning_services').id})
        cls.supplier = cls.env['res.partner'].create({'name': 'QA site establishment supplier'})
        cls.clearing = Account.create({'name': 'Cost source plant clearing', 'code': 'CSR903', 'account_type': 'liability_current',
                                       'company_ids': [Command.set(cls.company.ids)]})
        cls.cost_journal = stock_journal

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

    def return_issue(self, issue_fact, quantity=1):
        """Return part of an issue to the store through an approved return; return its ledger fact."""
        document = self.env['jakh.material.return'].with_user(self.manager).create({
            'name': 'QA return', 'issue_move_id': issue_fact.source_id, 'quantity': quantity,
            'reason': 'QA unused site material returned to stores.'})
        evidence = self.env['ir.attachment'].with_user(self.manager).create({
            'name': 'QA return evidence.txt', 'raw': b'QA return evidence', 'res_model': document._name, 'res_id': document.id})
        document.write({'evidence_attachment_ids': [Command.set(evidence.ids)]})
        document.action_submit(); document.action_approve()
        picking = self.env['stock.picking'].with_user(self.manager).browse(document.action_prepare_picking()['res_id'])
        picking.move_ids.write({'quantity': quantity, 'picked': True})
        picking.move_ids._action_done()
        return self.env['jakh.project.control.entry'].search([('source_model', '=', 'stock.move'), ('source_id', 'in', picking.move_ids.ids)])

    def requisition(self, wbs, products, quantity=2, price=50):
        """A priced, submitted requisition for ``products`` on ``wbs``."""
        request = self.env['jakh.purchase.request'].with_user(self.manager).create({
            'name': 'QA site establishment', 'project_id': self.project.id, 'wbs_id': wbs.id,
            'material_plan_reference': 'QA mobilisation plan', 'supplier_id': self.supplier.id,
            'line_ids': [Command.create({'name': product.name, 'product_id': product.id, 'quantity': quantity,
                                         'uom_id': product.uom_id.id}) for product in products]})
        for line in request.line_ids:
            self.env['jakh.purchase.request.cost'].with_user(self.manager).create({'line_id': line.id, 'unit_price': price})
        request.action_submit()
        return request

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
        self.assertEqual(self.prop_parts._jakh_tracking_class(), 'quantity_tool')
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

    def test_a_return_credits_the_cost_type_its_issue_was_charged_to(self):
        cement = self.issue(self.cement, self.works)
        helmets = self.issue(self.helmet, self.works)
        self.assertEqual((cement.cost_type, helmets.cost_type), ('material', 'preliminaries'))
        # A helmet issue recorded before 31 October 2026 has no cost source.
        self.env.cr.execute('UPDATE jakh_project_control_entry SET cost_source = NULL WHERE id = %s', [helmets.id])
        helmets.invalidate_recordset(['cost_source'])
        # Later the categories change and the WBS line is flagged preliminaries.
        self.materials.write({'jakh_cost_type': 'equipment'})
        self.ppe_category.write({'jakh_cost_type': 'material'})
        self.works.with_user(self.manager).write({'jakh_is_prelims': True})
        cement_return = self.return_issue(cement)
        self.assertEqual((cement_return.amount, cement_return.cost_type, cement_return.cost_source), (-20, 'material', 'stock_issue'))
        helmet_return = self.return_issue(helmets)
        self.assertEqual((helmet_return.amount, helmet_return.cost_type, helmet_return.cost_source), (-10, 'preliminaries', False))
        # Each cost type nets to what is still on site; a new issue follows the new rules.
        Entry = self.env['jakh.project.control.entry']
        for fact, remaining in ((cement, 20), (helmets, 10)):
            facts = Entry.search([('wbs_id', '=', self.works.id), ('entry_type', '=', 'actual_cost'), ('cost_type', '=', fact.cost_type)])
            self.assertEqual(sum(facts.mapped('amount')), remaining, fact.cost_type)
        self.assertEqual(self.issue(self.cement, self.works).cost_type, 'preliminaries')

    def test_preliminaries_purchases_keep_their_cost_source_and_service_entries_follow_their_line(self):
        Entry = self.env['jakh.project.control.entry']
        request = self.requisition(self.prelims, self.generator | self.guarding | self.waste)
        self.assertEqual(set(request.line_ids.mapped('cost_type')), {'preliminaries'})
        request.action_approve()
        commitments = Entry.search([('source_model', '=', 'jakh.purchase.request.cost'), ('source_id', 'in', request.cost_ids.ids)])
        by_product = {fact.notes: (fact.cost_type, fact.cost_source) for fact in commitments}
        # A preliminaries line decides the cost type only: a hire is still hired in, guarding a subcontract.
        self.assertEqual(by_product, {'QA generator hire': ('preliminaries', 'hire_in'), 'QA site guarding': ('preliminaries', 'subcontract'),
                                      'QA skip collection': ('preliminaries', 'purchase')})
        request.action_release()
        order = request.purchase_order_id
        order.button_confirm()
        generator, guarding, _waste = order.order_line
        self.assertEqual((generator.jakh_cost_type, generator.jakh_requires_ses), ('preliminaries', True))
        # Service entries are received in their order line's cost type and source, as committed.
        Service = self.env['jakh.subcontract.service.entry'].with_user(self.manager)
        entries = Service.create([{'name': 'QA generator days', 'purchase_line_id': generator.id, 'quantity': 2, 'notes': 'QA on site.'},
                                  {'name': 'QA guard shifts', 'purchase_line_id': guarding.id, 'quantity': 2, 'notes': 'QA on site.'}])
        entries.action_submit(); entries.action_approve()
        receipts = Entry.search([('source_model', '=', entries._name), ('source_id', 'in', entries.ids)])
        self.assertEqual(sorted((fact.cost_type, fact.cost_source) for fact in receipts),
                         [('preliminaries', 'hire_in'), ('preliminaries', 'subcontract')])
        # A reversal nets against its receipt as recorded, here one from before 31 October 2026 under
        # the old rule (always subcontract, no cost source).
        receipt = receipts.filtered(lambda fact: fact.source_id == entries[0].id)
        self.env.cr.execute("UPDATE jakh_project_control_entry SET cost_type = 'subcontract', cost_source = NULL WHERE id = %s", [receipt.id])
        receipt.invalidate_recordset(['cost_type', 'cost_source'])
        reversal = self.env['jakh.subcontract.service.reversal'].with_user(self.manager).create({
            'name': 'QA generator day not worked', 'service_entry_id': entries[0].id, 'quantity': 1, 'reason': 'QA breakdown day.'})
        reversal.action_submit(); reversal.action_approve()
        credit = Entry.search([('source_model', '=', reversal._name), ('source_id', '=', reversal.id)])
        self.assertEqual((credit.amount, credit.cost_type, credit.cost_source), (-50, 'subcontract', False))

    def test_a_cancelled_requisition_releases_only_what_it_committed(self):
        Entry = self.env['jakh.project.control.entry']
        # Priced but never approved: nothing was committed, so nothing is released.
        submitted = self.requisition(self.works, self.cement)
        submitted.action_cancel()
        self.assertEqual(submitted.state, 'cancelled')
        self.assertFalse(Entry.search([('wbs_id', '=', self.works.id), ('entry_type', '=', 'commitment')]))
        # Approved, then the category changes and the WBS line is flagged preliminaries: the approved
        # line keeps its cost type, and its release nets against the commitment as recorded.
        approved = self.requisition(self.works, self.cement)
        approved.action_approve()
        commitment = Entry.search([('source_model', '=', 'jakh.purchase.request.cost'), ('source_id', '=', approved.cost_ids.id)])
        self.assertEqual((commitment.amount, commitment.cost_type, commitment.cost_source), (100, 'material', 'purchase'))
        self.materials.write({'jakh_cost_type': 'equipment'})
        self.works.with_user(self.manager).write({'jakh_is_prelims': True})
        self.assertEqual(approved.line_ids.cost_type, 'material')
        approved.action_cancel()
        release = Entry.search([('source_model', '=', 'jakh.purchase.request'), ('source_id', '=', approved.id)])
        self.assertEqual((release.amount, release.cost_type, release.cost_source), (-100, 'material', 'purchase'))

    def test_line_cost_types_follow_the_wbs_line_picked_after_the_product(self):
        with Form(self.env['purchase.order']) as order:
            order.partner_id = self.supplier
            with order.order_line.new() as line:
                line.product_id = self.cement
                self.assertEqual(line.jakh_cost_type, 'material')
                line.jakh_wbs_id = self.prelims
                self.assertEqual(line.jakh_cost_type, 'preliminaries')
                line.jakh_wbs_id = self.works
                self.assertEqual(line.jakh_cost_type, 'material')
                line.price_unit = 20
            with order.order_line.new() as line:
                line.product_id = self.generator
                # A cost type a person chose stays when the WBS line changes.
                line.jakh_cost_type = 'other'
                line.jakh_wbs_id = self.prelims
                self.assertEqual(line.jakh_cost_type, 'other')
                line.price_unit = 30
        cement, generator = order.record.order_line
        self.assertEqual((cement.jakh_cost_type, generator.jakh_cost_type), ('material', 'other'))
        # Flagging a WBS line preliminaries changes the draft lines charged to it ...
        self.works.with_user(self.manager).write({'jakh_is_prelims': True})
        self.assertEqual(cement.jakh_cost_type, 'preliminaries')
        self.works.with_user(self.manager).write({'jakh_is_prelims': False})
        self.assertEqual(cement.jakh_cost_type, 'material')
        order.record.button_confirm()
        commitment = self.env['jakh.project.control.entry'].search([('source_model', '=', cement._name), ('source_id', '=', cement.id)])
        self.assertEqual((commitment.cost_type, commitment.cost_source), ('material', 'purchase'))
        # ... but not the lines of a confirmed order, which keep the cost type they committed.
        self.works.with_user(self.manager).write({'jakh_is_prelims': True})
        self.assertEqual(cement.jakh_cost_type, 'material')
        # A requisition's lines follow its WBS line too, while it is being prepared.
        self.works.with_user(self.manager).write({'jakh_is_prelims': False})
        with Form(self.env['jakh.purchase.request'].with_user(self.manager)) as request:
            request.name = 'QA cabins'
            request.project_id = self.project
            request.wbs_id = self.works
            request.material_plan_reference = 'QA plan'
            with request.line_ids.new() as line:
                line.product_id = self.prop_pin
                line.quantity = 4
                self.assertEqual(line.cost_type, 'equipment')
            request.wbs_id = self.prelims
        self.assertEqual(request.record.line_ids.cost_type, 'preliminaries')
        request.record.write({'wbs_id': self.works.id})
        self.assertEqual(request.record.line_ids.cost_type, 'equipment')

    def test_a_correction_entered_in_the_form_keeps_its_original_cost_type(self):
        Feed = self.env['jakh.project.actual.feed'].with_user(self.manager)
        values = {'name': 'QA cabin month', 'source_system': 'verified', 'actual_type': 'plant', 'cost_type': 'preliminaries',
                  'external_id': 'QA-CSR-CABIN', 'source_reference': 'QA cabin log', 'project_id': self.project.id,
                  'wbs_id': self.prelims.id, 'resource_reference': 'QA site cabin', 'quantity': 30, 'amount': 300,
                  'journal_id': self.cost_journal.id, 'expense_account_id': self.expense.id, 'offset_account_id': self.clearing.id}
        original = Feed.create(values)
        original.action_submit(); original.action_accept()
        # Choosing the original in the form shows its cost type; another one is refused, by name.
        form = Form(Feed)
        form.source_system = 'verified'
        form.actual_type = 'plant'
        form.effect = 'credit'
        form.correction_of_id = original
        self.assertEqual(form.cost_type, 'preliminaries')
        for name in ('name', 'source_reference', 'resource_reference'):
            setattr(form, name, values[name])
        form.external_id = 'QA-CSR-CABIN-D'
        form.project_id = self.project
        form.wbs_id = self.prelims
        form.amount = 10
        form.correction_reason = 'QA wrong cost type'
        form.cost_type = 'equipment'
        with self.assertRaisesRegex(ValidationError, ('نوع التكلفة' if self.env.lang == 'ar_001' else 'cost type')), self.cr.savepoint():
            form.save()
        # The web client sends an empty cost type for a new correction; it takes its original's.
        correction = Feed.create({**values, 'external_id': 'QA-CSR-CABIN-C', 'quantity': 3, 'amount': 30, 'cost_type': False,
                                  'effect': 'credit', 'correction_of_id': original.id, 'correction_reason': 'QA three days off hire.'})
        self.assertEqual(correction.cost_type, 'preliminaries')
        correction.action_submit(); correction.action_accept()
        Entry = self.env['jakh.project.control.entry']
        facts = Entry.search([('source_model', '=', Feed._name), ('source_id', 'in', (original | correction).ids)])
        self.assertEqual(sorted((fact.amount, fact.cost_type, fact.cost_source) for fact in facts),
                         [(-30, 'preliminaries', 'internal_hire'), (300, 'preliminaries', 'internal_hire')])
