"""Three money faults found while filming the training lessons (1 January 2027): a requisition priced after it was sent
skipped Finance, the budget stop ignored subcontracts, and a UAE customer without an emirate was quoted no VAT."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestMoneyControls(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        user = lambda login, *groups: new_test_user(cls.env, login='money.' + login, groups=','.join(groups), context=context)
        cls.director = user('director', 'jakh_core.group_manager')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.pm_two = user('pm.two', 'jakh_core.group_project_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.buyer = user('buyer', 'jakh_core.group_procurement')
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'Money controls', 'company_id': cls.env.company.id, 'user_id': cls.pm.id})
        cls.project.sudo().message_subscribe(partner_ids=(cls.engineer | cls.buyer).partner_id.ids)
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.director).create({
            'name': 'Lighting and ventilation', 'code': 'MC-01', 'project_id': cls.project.id, 'budget_amount': 232600})
        cls.wbs.action_release()
        cls.supplier = cls.env['res.partner'].create({'name': 'Money controls supplier'})
        cls.lamp, cls.work = cls.env['product.product'].create([
            {'name': 'Light fitting', 'type': 'consu'}, {'name': 'Ventilation subcontract', 'type': 'service'}])

    def rules(self):
        group = lambda name: self.env.ref('jakh_core.group_' + name).id
        step = lambda name, code, number: Command.create({'name': name, 'sequence': number, 'approver_kind': 'group', 'group_id': group(code)})
        return self.env['jakh.approval.rule'].with_user(self.director).create([
            {'name': 'Up to 50,000', 'sequence': 1, 'document_model': 'jakh.purchase.request', 'amount_max': 50000,
             'step_ids': [step('Project manager', 'project_manager', 1)]},
            {'name': 'Over 50,000', 'sequence': 2, 'document_model': 'jakh.purchase.request', 'amount_min': 50000.01,
             'step_ids': [step('Project manager', 'project_manager', 1), step('Finance', 'finance', 2)]}])

    def requisition(self, product, quantity=1, user=None):
        return self.env['jakh.purchase.request'].with_user(user or self.pm).create({
            'name': 'MC request', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'material_plan_reference': 'Plan MC',
            'line_ids': [Command.create({'name': product.name, 'product_id': product.id, 'quantity': quantity, 'uom_id': product.uom_id.id})]})

    def price(self, request, amount):
        request.with_user(self.buyer).supplier_id = self.supplier
        line = request.line_ids
        cost = self.env['jakh.purchase.request.cost'].with_user(self.buyer).search([('line_id', '=', line.id)])
        if cost:
            cost.unit_price = amount / line.quantity
        else:
            cost.create({'line_id': line.id, 'unit_price': amount / line.quantity})

    def route(self, request):
        return self.env['jakh.approval.request'].sudo().search(
            [('res_model', '=', request._name), ('res_id', '=', request.id)], order='id desc', limit=1)

    # Approvals ------------------------------------------------------------------------------------------------

    def test_price_added_after_sending_goes_to_finance(self):
        small, large = self.rules()
        request = self.requisition(self.lamp, 100)
        request.action_submit()
        first = self.route(request)
        self.assertEqual((first.rule_id, first.amount), (small, 0))
        self.price(request, 76000)
        route = self.route(request)
        self.assertEqual((route.rule_id, route.amount, route.submitted_by_id, route.state), (large, 76000, self.pm, 'pending'))
        self.assertEqual(first.state, 'cancelled')
        self.assertFalse(first.activity_ids.exists(), 'The to-dos of the old route close')
        history = request.message_ids.filtered(lambda message: 'Over 50,000' in (message.body or ''))
        self.assertTrue(history)
        self.assertNotIn('76', ''.join(history.mapped('body')), 'People without financial access read the history')
        with self.assertRaises(AccessError):
            request.with_user(self.pm).action_approve()  # the submitter
        request.with_user(self.pm_two).action_approve()
        self.assertEqual((request.state, route.step_id.name), ('submitted', 'Finance'), 'The project manager alone no longer approves it')
        request.with_user(self.finance).action_approve()
        self.assertEqual((request.state, route.state), ('approved', 'approved'))

    def test_route_restarts_when_quantity_or_price_leaves_the_band(self):
        small, large = self.rules()
        request = self.requisition(self.lamp, 100)
        self.price(request, 60000)
        request.action_submit()
        route = self.route(request)
        self.assertEqual(route.rule_id, large)
        request.with_user(self.pm_two).action_approve()
        # Still over 50,000: the same route goes on, and the decision made counts.
        self.price(request, 70000)
        self.assertEqual((self.route(request), route.amount, route.step_id.name), (route, 70000, 'Finance'))
        # The engineer, who sees no price, changes the quantity; the value follows into the other band.
        request.line_ids.with_user(self.engineer).quantity = 10
        self.assertEqual((self.route(request).rule_id, self.route(request).amount), (small, 7000))
        request.line_ids.with_user(self.engineer).quantity = 200
        again = self.route(request)
        self.assertEqual((again.rule_id, again.step_id.name), (large, 'Project manager'))
        self.assertFalse(again.decision_ids, 'The approval given for another value does not count')

    def test_rule_that_starts_above_zero_applies_once_priced(self):
        small, large = self.rules()
        small.active = False
        request = self.requisition(self.lamp, 10)
        request.action_submit()
        self.assertFalse(self.route(request), 'Nothing covers a requisition without a price')
        self.price(request, 60000)
        route = self.route(request)
        self.assertEqual((route.rule_id, route.submitted_by_id), (large, self.pm), 'Whoever sent it is still its submitter')
        # No rule covers it again: it keeps its own approval, as it would if sent at that value.
        self.price(request, 20000)
        self.assertEqual(self.route(request).state, 'cancelled')
        request.with_user(self.pm_two).action_approve()
        self.assertEqual(request.state, 'approved')

    def test_pricing_a_draft_starts_nothing(self):
        self.rules()
        request = self.requisition(self.lamp)
        self.price(request, 76000)
        self.assertFalse(self.route(request))

    # Budget ---------------------------------------------------------------------------------------------------

    def approve(self, product, amount):
        request = self.requisition(product)
        self.price(request, amount)
        request.action_submit()
        request.with_user(self.finance).action_approve()
        return request

    def test_budget_counts_orders_charged_directly_and_subcontracts(self):
        order = self.env['purchase.order'].with_user(self.director).create({
            'partner_id': self.supplier.id, 'order_line': [Command.create({
                'name': 'Ventilation', 'product_id': self.work.id, 'product_qty': 1, 'price_unit': 175050, 'tax_ids': [Command.clear()],
                'jakh_wbs_id': self.wbs.id})]})
        order.button_confirm()
        Entry = self.env['jakh.project.control.entry'].sudo()
        self.assertEqual(Entry._sum(self.wbs, ['commitment']), 175050)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.approve(self.lamp, 76000)
        fits = self.approve(self.lamp, 57550)
        self.assertEqual((fits.state, Entry._sum(self.wbs, ['commitment'])), ('approved', 232600), 'Exactly the budget is allowed')
        # What is cancelled is free again.
        fits.with_user(self.director).action_cancel()
        self.assertEqual(self.approve(self.lamp, 57000).state, 'approved')

    def test_budget_counts_approved_subcontract_amendments(self):
        subcontract = self.approve(self.work, 150000)
        subcontract.with_user(self.director).action_release()
        order = subcontract.sudo().purchase_order_id
        order.button_confirm()
        variation = self.env['jakh.project.variation'].with_user(self.director).create({
            'name': 'More ducts', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'variation_type': 'subcontract',
            'effect': 'addition', 'partner_id': self.supplier.id, 'description': 'Extra ducts', 'uom_id': self.work.uom_id.id,
            'quantity': 1, 'unit_price': 25050, 'date': fields.Date.today()})
        variation.action_submit(); variation.action_price(); variation.action_approve()
        amendment = self.env['jakh.subcontract.amendment'].with_user(self.director).create({
            'name': 'AM-01', 'variation_id': variation.id, 'purchase_line_id': order.order_line.id, 'reason': 'Extra ducts'})
        amendment.action_submit(); amendment.action_approve()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.approve(self.lamp, 76000)
        self.assertEqual(self.approve(self.lamp, 57550).state, 'approved')


@tagged('post_install', '-at_install', 'jakh')
class TestHomeVat(TransactionCase):
    def company(self, emirate):
        company = self.env['res.company'].create({
            'name': 'Home VAT ' + emirate, 'country_id': self.env.ref('base.ae').id, 'state_id': self.env.ref('base.state_ae_' + emirate).id})
        self.env.user.company_ids |= company
        self.env['account.chart.template'].try_loading('ae', company)
        return company

    def quotation(self, company, state=None, country='base.ae'):
        customer = self.env['res.partner'].create({
            'name': 'Home VAT customer', 'country_id': self.env.ref(country).id, 'state_id': state and self.env.ref(state).id})
        product = self.env['product.product'].with_company(company).create({
            'name': 'Small job', 'type': 'service', 'company_id': company.id, 'taxes_id': [Command.set(company.account_sale_tax_id.ids)]})
        return self.env['sale.order'].with_company(company).with_context(allowed_company_ids=company.ids).create({
            'partner_id': customer.id, 'company_id': company.id,
            'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 1, 'price_unit': 8400})]})

    def test_every_uae_customer_is_charged_vat(self):
        for emirate in ('du', 'az'):
            company = self.company(emirate)
            order = self.quotation(company)
            self.assertEqual(order.fiscal_position_id.country_id.code, 'AE')
            self.assertFalse(order.fiscal_position_id.state_ids)
            self.assertEqual((order.amount_untaxed, order.amount_tax), (8400, 420))
            self.assertEqual(order.order_line.tax_ids, company.account_sale_tax_id, 'The tax of the seller’s emirate')
            invoice = self.env['account.move'].with_company(company).create({
                'move_type': 'out_invoice', 'partner_id': order.partner_id.id, 'company_id': company.id,
                'invoice_line_ids': [Command.create({'product_id': order.order_line.product_id.id, 'quantity': 1, 'price_unit': 8400})]})
            self.assertEqual(invoice.amount_tax, 420)
            # An address with an emirate takes that emirate's tax, whichever emirate the seller is in.
            for other in ('sh', 'du', 'az', 'rk'):
                order = self.quotation(company, 'base.state_ae_' + other)
                self.assertEqual(order.amount_tax, 420)
                self.assertEqual(order.order_line.tax_ids.fiscal_position_ids.state_ids.mapped('code'), [other.upper()])
            abroad = self.quotation(company, country='base.in')
            self.assertEqual(abroad.amount_tax, 0)
            self.assertEqual(len(abroad.order_line.tax_ids), 1, 'The export is marked for the VAT return')

    def test_purchase_vat_stays_for_a_supplier_in_an_emirate(self):
        company = self.company('du')
        product = self.env['product.product'].with_company(company).create({
            'name': 'Cement', 'type': 'consu', 'company_id': company.id,
            'supplier_taxes_id': [Command.set(company.account_purchase_tax_id.ids)]})
        for state in (False, 'base.state_ae_du', 'base.state_ae_sh'):
            supplier = self.env['res.partner'].create({
                'name': 'Home VAT supplier', 'country_id': self.env.ref('base.ae').id, 'state_id': state and self.env.ref(state).id})
            bill = self.env['account.move'].with_company(company).with_context(allowed_company_ids=company.ids).create({
                'move_type': 'in_invoice', 'partner_id': supplier.id, 'company_id': company.id, 'invoice_date': fields.Date.today(),
                'invoice_line_ids': [Command.create({'product_id': product.id, 'quantity': 1, 'price_unit': 1000})]})
            self.assertEqual(bill.amount_tax, 50)

    def bill(self, company, supplier, taxes):
        return self.env['account.move'].with_company(company).with_context(allowed_company_ids=company.ids).create({
            'move_type': 'in_invoice', 'partner_id': supplier.id, 'company_id': company.id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Skip hire', 'quantity': 1, 'price_unit': 1000, 'tax_ids': [Command.set(taxes.ids)]})]})

    def test_a_supplier_who_is_not_registered_charges_no_vat(self):
        company = self.company('du')
        supplier = self.env['res.partner'].create({
            'name': 'Small transport', 'country_id': self.env.ref('base.ae').id, 'state_id': self.env.ref('base.state_ae_sh').id})
        product = self.env['product.product'].with_company(company).create({
            'name': 'Transport', 'type': 'service', 'company_id': company.id,
            'supplier_taxes_id': [Command.set(company.account_purchase_tax_id.ids)]})
        def order():
            with Form(self.env['purchase.order'].with_company(company).with_context(allowed_company_ids=company.ids)) as form:
                form.partner_id = supplier
                with form.order_line.new() as line:
                    line.product_id = product
                    line.price_unit = 1000
            return form.save()
        self.assertEqual(order().amount_tax, 50)
        bill = self.bill(company, supplier, company.account_purchase_tax_id)
        self.assertTrue(bill.jakh_trn_missing, 'Nobody can claim VAT back without the number of the supplier')
        supplier.vat = '100354632100003'
        self.assertFalse(bill.jakh_trn_missing)
        supplier.write({'vat': False, 'jakh_not_vat_registered': True})
        self.assertEqual(order().amount_tax, 0)
        later = self.env['account.move'].with_company(company).with_context(allowed_company_ids=company.ids).create({
            'move_type': 'in_invoice', 'partner_id': supplier.id, 'company_id': company.id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'product_id': product.id, 'quantity': 1, 'price_unit': 1000})]})
        self.assertEqual(later.amount_tax, 0)
        self.assertFalse(later.jakh_trn_missing)
        supplier.country_id = supplier.state_id = False
        self.assertEqual(order().amount_tax, 0, 'Also without a country on the contact')
        # What we sell to them is taxed as before.
        quotation = self.env['sale.order'].with_company(company).with_context(allowed_company_ids=company.ids).create({
            'partner_id': supplier.id, 'company_id': company.id,
            'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 1, 'price_unit': 100,
                                           'tax_ids': [Command.set(company.account_sale_tax_id.ids)]})]})
        self.assertEqual(quotation.amount_tax, 5)

    def test_a_reverse_charge_inside_the_uae_stays(self):
        company = self.company('du')
        reverse = self.env['account.chart.template'].with_company(company).ref('uae_purchase_tax_reverse_charge')
        positions = self.env['account.fiscal.position'].search([('company_id', '=', company.id), ('country_id.code', '=', 'AE')])
        self.assertEqual(len(positions), 9)
        for position in positions:
            self.assertEqual(position.map_tax(reverse), reverse)
            self.assertNotIn(reverse, position.map_tax(company.account_purchase_tax_id), 'Only where somebody chose it')
        supplier = self.env['res.partner'].create({'name': 'Scrap dealer', 'country_id': self.env.ref('base.ae').id})
        bill = self.bill(company, supplier, reverse)
        self.assertEqual((bill.invoice_line_ids.tax_ids, bill.amount_tax), (reverse, 0))
        self.assertFalse(bill.jakh_trn_missing)

    def test_zero_rated_sale_keeps_its_mark(self):
        company = self.company('du')
        zero = self.env['account.chart.template'].with_company(company).ref('uae_sale_tax_0')
        for state in (False, 'base.state_ae_du'):
            order = self.quotation(company, state)
            self.assertEqual(order.fiscal_position_id.map_tax(zero), zero)

    def test_an_existing_company_is_corrected_once(self):
        company = self.company('du')
        general = self.env['account.fiscal.position'].search(
            [('company_id', '=', company.id), ('country_id.code', '=', 'AE'), ('state_ids', '=', False), ('jakh_unregistered', '=', False)])
        home = company.account_sale_tax_id
        general.tax_ids -= home
        self.assertEqual(self.quotation(company).amount_tax, 0, 'The fault')
        company._jakh_complete_uae_taxes()
        self.assertEqual(self.quotation(company).amount_tax, 420)
        taxes = self.env['account.tax'].search([('company_id', '=', company.id)])
        before = {tax: (tax.fiscal_position_ids, tax.original_tax_ids) for tax in taxes}
        company._jakh_complete_uae_taxes()
        self.assertEqual({tax: (tax.fiscal_position_ids, tax.original_tax_ids) for tax in taxes}, before)
        # Moving the company's tax to another emirate moves the one used for an address without an emirate.
        sharjah = self.env['account.chart.template'].with_company(company).ref('uae_sale_tax_5_sharjah')
        company.account_sale_tax_id = sharjah
        self.assertEqual(general.map_tax(home), sharjah)
