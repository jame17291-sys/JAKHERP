"""Demobilisation and final closure (1 November 2026, plan M4; design 2.3 closeout row and 2.4; owner decisions 8 and 9).
Fresh synthetic database only.

"Start demobilisation" on a mobilisation plan lists everything still on the site from the project's records: the
machines booked to it, its hire-ins, the items lent to it and its store's stock. Each line follows its record (on a
transfer, off-hire requested, gone); the return transfer takes the machines and items back to the yard; the plan's
removal items are raised; and the plan is demobilised only once the site is cleared and its demobilisation tasks are
done. Final closure of the project waits for the same: returnable items still on site, a transfer still open or a
demobilisation task still to do keep the final account from being approved. The clock is frozen on 2 November 2026."""
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestDemobilisation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.demob.' + login, groups=groups, context=context, **companies)
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.planner = user('planner', 'jakh_core.group_planner')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.plant_two = user('plant.two', 'jakh_core.group_plant')
        cls.buyer = user('buyer', 'jakh_core.group_procurement')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA demobilisation site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        Account = cls.env['account.account']
        accounts = [Command.set(cls.company.ids)]
        cls.cost = Account.create({'name': 'QA demob plant cost', 'code': 'QDM901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.recovery = Account.create({'name': 'QA demob plant recovered', 'code': 'QDM902', 'account_type': 'expense', 'company_ids': accounts})
        cls.inventory = Account.create({'name': 'QA demob inventory', 'code': 'QDM903', 'account_type': 'asset_current', 'company_ids': accounts})
        cls.receivable = Account.create({'name': 'QA demob receivables', 'code': 'QDM904', 'account_type': 'asset_receivable', 'reconcile': True,
                                         'company_ids': accounts})
        cls.income = Account.create({'name': 'QA demob revenue', 'code': 'QDM905', 'account_type': 'income', 'company_ids': accounts})
        cls.liquidity = Account.create({'name': 'QA demob bank', 'code': 'QDM906', 'account_type': 'asset_cash', 'company_ids': accounts})
        cls.journal = cls.env['account.journal'].create({'name': 'QA demob charges', 'code': 'QDMJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        stock_journal = cls.env['account.journal'].create({'name': 'QA demob valuation', 'code': 'QDMV', 'type': 'general',
                                                           'company_id': cls.company.id})
        cls.sales = cls.env['account.journal'].create({'name': 'QA demob sales', 'code': 'QDMS', 'type': 'sale', 'company_id': cls.company.id,
                                                       'default_account_id': cls.income.id})
        cls.bank = cls.env['account.journal'].create({'name': 'QA demob bank', 'code': 'QDMB', 'type': 'bank', 'company_id': cls.company.id,
                                                      'default_account_id': cls.liquidity.id})
        cls.method = cls.bank.inbound_payment_method_line_ids.filtered(lambda row: row.code == 'manual')[:1]
        cls.method.payment_account_id = cls.liquidity
        plan = cls.env['account.analytic.plan'].create({'name': 'QA demob departments'})
        centre = cls.env['account.analytic.account'].create({'name': 'QA demob plant department', 'plan_id': plan.id,
                                                             'company_id': cls.company.id})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.yard = cls.warehouse.lot_stock_id
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False, 'jakh_capex_threshold': 0, 'jakh_equipment_fast_limit': 0,
                           'jakh_hire_reminder_days': 3, 'account_stock_journal_id': stock_journal.id,
                           'account_stock_valuation_id': cls.inventory.id, 'jakh_plant_analytic_account_id': centre.id,
                           'jakh_plant_yard_location_id': cls.yard.id})
        valuation = {'property_valuation': 'real_time', 'property_cost_method': 'standard',
                     'property_stock_valuation_account_id': cls.inventory.id, 'property_account_expense_categ_id': cls.cost.id}
        Category = cls.env['product.category']
        scaffold = Category.create({'name': 'QA demob scaffold', 'jakh_tracking_class': 'returnable', 'jakh_cost_type': 'equipment', **valuation})
        consumables = Category.create({'name': 'QA demob consumables', 'jakh_tracking_class': 'consumable', **valuation})
        hire = Category.create({'name': 'QA demob plant hire', 'jakh_tracking_class': 'service', 'jakh_cost_type': 'equipment'})
        Product = cls.env['product.product']
        cls.tube = Product.create({'name': 'QA demob scaffold tube', 'type': 'consu', 'is_storable': True, 'standard_price': 50,
                                   'categ_id': scaffold.id})
        cls.cement = Product.create({'name': 'QA demob cement bag', 'type': 'consu', 'is_storable': True, 'standard_price': 20,
                                     'categ_id': consumables.id})
        cls.skip_removal = Product.create({'name': 'QA demob skip removal', 'type': 'service', 'categ_id': consumables.id})
        cls.generator_hire = Product.create({'name': 'QA demob generator hire', 'type': 'service', 'categ_id': hire.id})
        cls.env['stock.quant']._update_available_quantity(cls.tube, cls.yard, 100)
        cls.supplier = cls.env['res.partner'].create({'name': 'QA demob generator hirers'})
        cls.client = cls.env['res.partner'].create({'name': 'QA demob client', 'property_account_receivable_id': cls.receivable.id})
        cls.excavators = cls.env.ref('jakh_resources.equipment_type_excavators')
        cls.generators = cls.env.ref('jakh_resources.equipment_type_generators')
        cls.digger = cls.machine('QA demob excavator')
        cls.digger_two = cls.machine('QA demob second excavator')
        rate = cls.env['jakh.equipment.rate'].with_user(cls.finance).create({'basis': 'day', 'unit_rate': 500, 'date_from': date(2026, 7, 1),
                                                                             'category_id': cls.excavators.id})
        rate.action_submit()
        rate.with_user(cls.controller).action_approve()
        cls.project = cls.site('QA demob villa', 'QA-DMB')
        cls.frame = cls.project.jakh_wbs_ids.filtered(lambda line: not line.jakh_is_prelims)
        cls.prelims = cls.project.jakh_wbs_ids.filtered('jakh_is_prelims')

    @classmethod
    def machine(cls, name):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': cls.excavators.id, 'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({
            'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-DMB-' + name.upper().replace(' ', '-'),
            'cost_journal_id': cls.journal.id, 'expense_account_id': cls.cost.id, 'clearing_account_id': cls.recovery.id})
        return equipment

    @classmethod
    def site(cls, name, code):
        """A project managed by the project manager, with a released frame line and a preliminaries line, and its store."""
        project = cls.env['project.project'].with_user(cls.director).create({
            'name': name, 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        frame = Wbs.create({'name': name + ' frame', 'code': code + '-F', 'project_id': project.id, 'budget_amount': 900000})
        prelims = Wbs.create({'name': name + ' establishment', 'code': code + '-P', 'project_id': project.id, 'budget_amount': 900000,
                              'jakh_is_prelims': True, 'prelims_heading': 'site_establishment', 'prelims_charge_type': 'time_related'})
        (frame | prelims).action_release()
        project.with_user(cls.pm).action_jakh_create_store()
        project.with_user(cls.director).jakh_returnable_wbs_id = prelims
        return project

    # Helpers.

    def consent(self, transfer):
        """Submitted by the plant team; the projects' manager and another plant user consent."""
        transfer.with_user(self.plant).action_submit()
        if transfer.from_project_id:
            transfer.with_user(self.pm).action_release()
        if transfer.to_project_id:
            transfer.with_user(self.pm).action_accept()
        transfer.with_user(self.plant_two).action_plant_approve()
        return transfer

    def move(self, transfer, out, arrive):
        transfer.with_user(self.plant).write({'dispatched_at': out})
        transfer.with_user(self.plant).action_dispatch()
        transfer.with_user(self.plant).write({'received_at': arrive})
        transfer.with_user(self.plant).action_receive()
        return transfer

    def lend(self, project, quantity):
        """Lend scaffold tubes from the yard to ``project``, received on 1 October 2026."""
        loan = self.env['jakh.equipment.transfer'].with_user(self.plant).create({
            'to_project_id': project.id, 'planned_at': dubai(date(2026, 10, 1), 8), 'transport_mode': 'supplier',
            'line_ids': [Command.create({'product_id': self.tube.id, 'quantity': quantity})]})
        return self.move(self.consent(loan), dubai(date(2026, 10, 1), 8), dubai(date(2026, 10, 1), 12))

    def book(self, equipment, start, end, allocate=True):
        booking = self.env['jakh.resource.assignment'].with_user(self.director).create({
            'name': 'QA demob booking ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': self.project.id,
            'wbs_id': self.frame.id, 'start_at': start, 'end_at': end, 'site_reference': 'QA plot'})
        if allocate:
            booking.action_approve()
        return booking

    def hire_in(self):
        """A generator hired for the project from 15 October to 30 November 2026, on hire from 15 October."""
        requisition = self.env['jakh.purchase.request'].with_user(self.pm).create({
            'name': 'QA demob generator', 'project_id': self.project.id, 'wbs_id': self.frame.id, 'required_date': date(2026, 10, 15),
            'material_plan_reference': 'QA power plan', 'supplier_id': self.supplier.id,
            'line_ids': [Command.create({'name': 'QA 100 kVA generator', 'product_id': self.generator_hire.id,
                                         'uom_id': self.generator_hire.uom_id.id, 'jakh_acquisition': 'hire', 'hire_units': 1,
                                         'hire_from': date(2026, 10, 15), 'hire_to': date(2026, 11, 30), 'hire_rate_basis': 'day'})]})
        for line in requisition.line_ids:
            self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': 200})
        requisition.with_user(self.buyer).action_submit()
        requisition.with_user(self.director).action_approve()
        requisition.with_user(self.buyer).action_release()
        requisition.sudo().purchase_order_id.with_user(self.buyer).button_confirm()
        hire = requisition.sudo().purchase_order_id.order_line.jakh_hire_order_id
        hire.with_user(self.plant).write({'on_hire_at': dubai(date(2026, 10, 15), 8), 'equipment_category_id': self.generators.id})
        hire.with_user(self.plant).action_on_hire()
        return hire

    def plan(self, project, tasks=('QA site handed back',), removal=False):
        """An approved mobilisation plan of ``project`` with demobilisation tasks, and removal items when asked."""
        plan = self.env['jakh.mobilisation.plan'].with_user(self.pm).create({
            'project_id': project.id, 'mobilisation_date': date(2026, 10, 1), 'duration_months': 6,
            'wbs_id': project.jakh_wbs_ids.filtered('jakh_is_prelims').id})
        for name in tasks:
            self.env['jakh.mobilisation.task'].with_user(self.pm).create({'plan_id': plan.id, 'stage': 'demobilisation', 'name': name})
        if removal:
            for name, product in (('QA skip taken away', self.skip_removal), ('QA transport back to the yard', False)):
                self.env['jakh.mobilisation.item'].with_user(self.pm).create({
                    'plan_id': plan.id, 'name': name, 'product_id': product.id if product else False, 'charge_type': 'removal',
                    'prelims_heading': 'site_establishment', 'wbs_id': plan.wbs_id.id, 'unit_cost': 900})
        plan.action_submit()
        plan.with_user(self.director).action_approve()
        return plan

    def lines(self, plan):
        lines = plan.sudo().demob_line_ids
        lines.invalidate_recordset()
        return {(line.kind, line.name): line for line in lines}

    # Tests.

    def test_start_demobilisation_lists_every_open_item(self):
        self.lend(self.project, 40)
        store = self.project.jakh_warehouse_id.lot_stock_id
        self.env['stock.quant']._update_available_quantity(self.cement, store, 25)
        digger = self.book(self.digger, dubai(date(2026, 10, 1), 7), dubai(date(2027, 3, 31), 18))
        draft = self.book(self.digger_two, dubai(date(2026, 12, 1), 7), dubai(date(2027, 1, 31), 18), allocate=False)
        hire = self.hire_in()
        unit = hire.sudo().resource_ids
        self.assertEqual(len(unit), 1)
        plan = self.plan(self.project, removal=True)
        # Demobilisation starts from a plan whose requests are raised: the project's manager or a Director starts it.
        with self.assertRaisesRegex(UserError, 'mobilising or mobilised'), self.cr.savepoint():
            plan.action_start_demobilisation()
        plan.action_create_requests()
        self.assertEqual(plan.state, 'mobilising')
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_start_demobilisation()
        plan.action_start_demobilisation()
        self.assertEqual((plan.state, plan.demobilisation_started_by), ('demobilising', self.pm))
        lines = self.lines(plan)
        # Every machine booked, the hire-in, the items lent and the store's stock; the hired unit's booking goes with its hire-in.
        self.assertEqual(set(lines), {('booking', self.digger.jakh_resource_ids.display_name),
                                      ('booking', self.digger_two.jakh_resource_ids.display_name),
                                      ('hire', '%s · %s' % (hire.name, self.generator_hire.display_name)),
                                      ('returnable', self.tube.display_name), ('stock', self.cement.display_name)})
        self.assertNotIn(unit, plan.sudo().demob_line_ids.assignment_id.resource_id)
        self.assertEqual({line.status for line in lines.values()}, {'open'})
        tubes = lines['returnable', self.tube.display_name]
        self.assertEqual((tubes.quantity, tubes.remaining_quantity, tubes.status_detail), (40, 40, '40 Units on site'))
        self.assertEqual(lines['stock', self.cement.display_name].status_detail, '25 Units in the site store')
        self.assertEqual(lines['booking', self.digger.jakh_resource_ids.display_name].sudo().assignment_id, digger)
        # Removal items are raised now: the skip's removal on a draft requisition needed today; the transport, which
        # names no product, is left to procurement or the return transfer's haulage, as the plan's history says.
        skip = plan.item_ids.filtered(lambda item: item.name == 'QA skip taken away')
        requisition = skip.sudo().purchase_line_id.request_id
        self.assertEqual((requisition.state, requisition.required_date, skip.status), ('draft', date(2026, 11, 2), 'requested'))
        self.assertIn('No product is named for QA transport back to the yard', ' '.join(plan.message_ids.mapped('body')))
        # Checking again lists nothing twice; the site is not cleared.
        plan.action_refresh_demobilisation()
        self.assertEqual(len(plan.sudo().demob_line_ids), 5)
        with self.assertRaisesRegex(UserError, 'The site is not cleared yet: Site store: 25 Units'), self.cr.savepoint():
            plan.action_mark_demobilised()
        # The return transfer takes the excavator and the tubes back to the yard; the draft booking and the hired unit stay.
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_prepare_return_transfer()
        transfer = self.env['jakh.equipment.transfer'].browse(plan.with_user(self.plant).action_prepare_return_transfer()['res_id'])
        self.assertEqual((transfer.from_project_id, transfer.to_project_id, transfer.state, transfer.transport_charge_to),
                         (self.project, self.env['project.project'], 'draft', 'releasing'))
        self.assertEqual(transfer.line_ids.equipment_id, self.digger)
        items = transfer.line_ids.filtered('product_id')
        self.assertEqual((items.product_id, items.quantity), (self.tube, 40))
        with self.assertRaisesRegex(UserError, 'No machine or item'), self.cr.savepoint():
            plan.with_user(self.plant).action_prepare_return_transfer()
        lines = self.lines(plan)
        self.assertEqual((lines['returnable', self.tube.display_name].status, lines['returnable', self.tube.display_name].transfer_id),
                         ('under_way', transfer))
        self.assertEqual(lines['booking', self.digger.jakh_resource_ids.display_name].status, 'under_way')
        transfer.with_user(self.plant).write({'transport_mode': 'supplier'})
        self.move(self.consent(transfer), dubai(date(2026, 11, 2), 8), dubai(date(2026, 11, 2), 9))
        lines = self.lines(plan)
        self.assertEqual(lines['booking', self.digger.jakh_resource_ids.display_name].status, 'done', 'Dispatch ends and completes its booking')
        self.assertEqual(digger.state, 'completed')
        self.assertEqual((lines['returnable', self.tube.display_name].status, lines['returnable', self.tube.display_name].status_detail),
                         ('done', 'Nothing left on the site'))
        # The plant team off-hires the generator and records its collection; Finance closes it.
        self.assertEqual(lines['hire', '%s · %s' % (hire.name, self.generator_hire.display_name)].status, 'open')
        hire.with_user(self.plant).write({'off_hire_at': dubai(date(2026, 11, 1), 8), 'off_hire_reference': 'QA-OFF-7'})
        hire.with_user(self.plant).action_request_off_hire()
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 1), 12)})
        hire.with_user(self.plant).action_collect()
        lines = self.lines(plan)
        self.assertEqual(lines['hire', '%s · %s' % (hire.name, self.generator_hire.display_name)].status, 'under_way')
        hire.with_user(self.finance).write({'close_reason': 'QA supplier waived the October days'})
        hire.with_user(self.finance).action_close()
        draft.with_user(self.director).action_cancel()
        # Stores move the cement to the yard.
        self.env['stock.quant']._update_available_quantity(self.cement, store, -25)
        self.env['stock.quant']._update_available_quantity(self.cement, self.yard, 25)
        lines = self.lines(plan)
        self.assertEqual({line.status for line in lines.values()}, {'done'})
        # The demobilisation task and the removal requisition are still to do.
        with self.assertRaisesRegex(UserError, 'Demobilisation task of %s: QA site handed back' % plan.name), self.cr.savepoint():
            plan.action_mark_demobilised()
        plan.task_ids.with_user(self.pm).action_mark_done()
        with self.assertRaisesRegex(UserError, 'Removal items not fulfilled yet: QA skip taken away'), self.cr.savepoint():
            plan.action_mark_demobilised()
        requisition.with_user(self.director).action_cancel()
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_mark_demobilised()
        plan.action_mark_demobilised()
        self.assertEqual((plan.state, plan.demobilised_by), ('demobilised', self.pm))
        # Its lines are listed by the plan only.
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.sudo().demob_line_ids[:1].with_user(self.director).write({'quantity': 1})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.demobilisation.line'].with_user(self.director).create({'plan_id': plan.id, 'kind': 'stock'})
        self.assertTrue(plan.with_user(self.plant).demob_line_ids)
        self.assertTrue(self.env['jakh.audit.event'].search_count([('resource_model', '=', plan._name), ('resource_id', '=', plan.id),
                                                                   ('operation', '=', 'mobilisation_plan.demobilisation')]))

    def test_final_closure_waits_for_returnable_items_on_site(self):
        project = self.site('QA demob closing site', 'QA-DMC')
        frame = project.jakh_wbs_ids.filtered(lambda line: not line.jakh_is_prelims)
        contract = self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA demob closing contract', 'project_id': project.id, 'partner_id': self.client.id, 'journal_id': self.sales.id,
            'income_account_id': self.income.id,
            'line_ids': [Command.create({'name': 'Complete scope', 'code': 'QA-DMC-BOQ', 'wbs_id': frame.id, 'quantity': 10,
                                         'unit_price': 100, 'uom_id': self.env.ref('uom.product_uom_unit').id})]})
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(self.director).create({'name': 'QA final certificate',
                                                                                            'contract_id': contract.id})
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': 10})
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        certificate.invoice_id.action_post()
        wizard = self.env['account.payment.register'].with_user(self.director).with_context(
            active_model='account.move', active_ids=certificate.invoice_id.ids).create({
                'journal_id': self.bank.id, 'payment_method_line_id': self.method.id, 'payment_date': fields.Date.today()})
        wizard._create_payments()
        self.lend(project, 30)
        plan = self.plan(project)
        final = self.env['jakh.project.final.account'].with_user(self.director).create({
            'name': 'QA demob final account', 'contract_id': contract.id, 'reason': 'QA scope complete and settled.'})
        final.action_submit()
        # Returnable items still on site keep the project from closing, and so does the demobilisation task still to do.
        left = project._jakh_open_on_site()
        self.assertEqual([item['kind'] for item in left], ['returnable', 'task'])
        with self.assertRaisesRegex(UserError, 'Clear the site before final closure: Returnable items on site: 30 Units of QA demob scaffold '
                                               'tube; Demobilisation task of %s: QA site handed back' % plan.name), self.cr.savepoint():
            final.action_approve()
        back = self.env['jakh.equipment.transfer'].with_user(self.plant).create({
            'from_project_id': project.id, 'planned_at': dubai(date(2026, 11, 2), 8), 'transport_mode': 'supplier',
            'line_ids': [Command.create({'product_id': self.tube.id, 'quantity': 30})]})
        self.consent(back)
        back.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 11, 2), 8)})
        back.with_user(self.plant).action_dispatch()
        plan.task_ids.with_user(self.pm).action_mark_done()
        # In transit, the items are off the site but the transfer is still open.
        with self.assertRaisesRegex(UserError, 'Clear the site before final closure: Transfer %s: In transit' % back.name), self.cr.savepoint():
            final.action_approve()
        back.with_user(self.plant).write({'received_at': dubai(date(2026, 11, 2), 9)})
        back.with_user(self.plant).action_receive()
        self.assertFalse(project._jakh_open_on_site())
        final.action_approve()
        final.action_close()
        self.assertEqual((final.state, contract.state), ('closed', 'closed'))
        self.assertTrue(project.jakh_workflow_closed)

    def test_store_stock_and_allocated_bookings_are_named_at_closure(self):
        store = self.project.jakh_warehouse_id.lot_stock_id
        self.env['stock.quant']._update_available_quantity(self.cement, store, 12)
        booking = self.book(self.digger, dubai(date(2026, 10, 1), 7), dubai(date(2027, 3, 31), 18))
        hire = self.hire_in()
        left = self.project._jakh_open_on_site()
        self.assertEqual([item['kind'] for item in left], ['stock', 'booking', 'hire'])
        self.assertEqual(left[0]['label'], 'Site store: 12 Units of QA demob cement bag')
        self.assertEqual(left[1]['record'], booking)
        self.assertIn('Allocated, ending 2027-03-31 18:00', left[1]['label'])
        self.assertEqual(left[2]['label'], 'Hire-in %s of QA demob generator hirers: On hire' % hire.name)
        # Items lent to the project are not store stock: the store's own stock and its returnable items are told apart.
        self.lend(self.project, 5)
        kinds = [item['kind'] for item in self.project._jakh_open_on_site()]
        self.assertEqual(kinds, ['stock', 'returnable', 'booking', 'hire'])
