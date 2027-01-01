"""Transfers between sites and items lent to projects (31 October 2026, plan E5; owner decisions 3, 5, 8, 10,
11 and 17; critique 10, 28, 33, 39, 40 and 43). Fresh synthetic database only.

A machine is charged to the releasing project up to its dispatch and to the receiving project from its
arrival, the days in transit to neither, and the releasing project's facts stay as they were; consent is
given on the transfer by both project managers and the plant team, never by its submitter; the budget
check runs when the transfer is approved, so arrival always books; transport is charged as decision 8 says
and reported as transport; material requests refuse lent items; items on loan are not stock to issue and
are charged by quantity and days, tools once; lost and damaged items are charged to the project that held
them, as the plant team confirms and Finance approves; returnable stock is written down each month with a
valued adjustment; the plant team runs all of it without new rights and sees no amounts.

The review fixes add: a machine moves on one open transfer at a time and an approved transfer holds it, a
transfer in transit is cancelled to the yard when its arrival cannot book, approved transfers count against
the receiving budget until they arrive and an early arrival is checked for what it adds, hours entered up to
dispatch are charged and metered, serial numbers move and are lost by number, charged months are not moved
into, a write-down posts only the figures it was prepared from, restocked items get a new life, and items on
site are shown per readable project. The clock is frozen on 2 November 2026: the bookings are dated."""
import ast
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.service.model import call_kw
from odoo.addons.jakh_operations.tests.test_late_prices import an_hour_passes, bill_late, receive_unbilled
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestTransfers(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.transfer.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.pm_a = user('pm.a', 'jakh_core.group_project_manager')
        cls.pm_b = user('pm.b', 'jakh_core.group_project_manager')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.plant_two = user('plant.two', 'jakh_core.group_plant')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA transfer site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False})
        Account = cls.env['account.account']
        accounts = [Command.set(cls.company.ids)]
        cls.cost = Account.create({'name': 'QA transfer plant cost', 'code': 'QTR901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.recovery = Account.create({'name': 'QA transfer plant recovered', 'code': 'QTR902', 'account_type': 'expense', 'company_ids': accounts})
        cls.inventory = Account.create({'name': 'QA transfer inventory', 'code': 'QTR903', 'account_type': 'asset_current', 'company_ids': accounts})
        cls.loss_account = Account.create({'name': 'QA returnables lost', 'code': 'QTR904', 'account_type': 'expense', 'company_ids': accounts})
        cls.writedown_account = Account.create({'name': 'QA returnables written down', 'code': 'QTR905', 'account_type': 'expense',
                                                'company_ids': accounts})
        cls.journal = cls.env['account.journal'].create({'name': 'QA transfer charges', 'code': 'QTRJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        stock_journal = cls.env['account.journal'].create({'name': 'QA transfer valuation', 'code': 'QTRV', 'type': 'general',
                                                           'company_id': cls.company.id})
        plan = cls.env['account.analytic.plan'].create({'name': 'QA transfer departments'})
        cls.centre = cls.env['account.analytic.account'].create({'name': 'QA transfer plant department', 'plan_id': plan.id,
                                                                 'company_id': cls.company.id})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.loss = cls.env['stock.location'].create({'name': 'QA lost returnables', 'usage': 'inventory', 'company_id': cls.company.id,
                                                     'valuation_account_id': cls.loss_account.id})
        cls.company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': cls.inventory.id,
                           'jakh_plant_analytic_account_id': cls.centre.id, 'jakh_plant_yard_location_id': cls.warehouse.lot_stock_id.id,
                           'jakh_returnable_journal_id': cls.journal.id, 'jakh_returnable_expense_account_id': cls.cost.id,
                           'jakh_returnable_recovery_account_id': cls.recovery.id, 'jakh_returnable_loss_location_id': cls.loss.id,
                           'jakh_returnable_writedown_account_id': cls.writedown_account.id, 'jakh_tool_assignment_percent': 10,
                           'jakh_tool_assignment_cap': 30})
        Project = cls.env['project.project'].with_user(cls.director)
        cls.site_a = Project.create({'name': 'QA transfer site A', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
                                     'user_id': cls.pm_a.id})
        cls.site_b = Project.create({'name': 'QA transfer site B', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
                                     'user_id': cls.pm_b.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        cls.wbs_a = Wbs.create({'name': 'QA site A frame', 'code': 'QA-TRF-A', 'project_id': cls.site_a.id, 'budget_amount': 900000})
        cls.wbs_b = Wbs.create({'name': 'QA site B frame', 'code': 'QA-TRF-B', 'project_id': cls.site_b.id, 'budget_amount': 900000})
        cls.prelims_b = Wbs.create({'name': 'QA site B establishment', 'code': 'QA-TRF-BP', 'project_id': cls.site_b.id,
                                    'budget_amount': 900000, 'jakh_is_prelims': True, 'prelims_charge_type': 'time_related'})
        cls.tight_b = Wbs.create({'name': 'QA site B tight line', 'code': 'QA-TRF-BT', 'project_id': cls.site_b.id, 'budget_amount': 1000})
        (cls.wbs_a | cls.wbs_b | cls.prelims_b | cls.tight_b).action_release()
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.crane, cls.crane_two = cls.machine('QA transferred crane'), cls.machine('QA second transferred crane')
        cls.Entry = cls.env['jakh.project.control.entry']
        cls.Charges = cls.env['jakh.resource.charge']
        # Items lent to projects: returnable scaffold and a tool counted by quantity, at perpetual valuation.
        cls.valuation = valuation = {'property_valuation': 'real_time', 'property_cost_method': 'standard',
                                     'property_stock_valuation_account_id': cls.inventory.id, 'property_account_expense_categ_id': cls.cost.id}
        Category = cls.env['product.category']
        cls.scaffolding = Category.create({'name': 'QA system scaffold', 'jakh_tracking_class': 'returnable', 'jakh_cost_type': 'equipment',
                                           **valuation})
        cls.tools = Category.create({'name': 'QA site power tools', 'jakh_tracking_class': 'quantity_tool', 'jakh_cost_type': 'equipment',
                                     **valuation})
        cls.consumables = Category.create({'name': 'QA site consumables', 'jakh_tracking_class': 'consumable', **valuation})
        Product = cls.env['product.product']
        cls.tube = Product.create({'name': 'QA scaffold tube 6 m', 'type': 'consu', 'is_storable': True, 'standard_price': 50,
                                   'categ_id': cls.scaffolding.id})
        cls.drill = Product.create({'name': 'QA breaker drill', 'type': 'consu', 'is_storable': True, 'standard_price': 500,
                                    'categ_id': cls.tools.id})
        cls.discs = Product.create({'name': 'QA cutting discs', 'type': 'consu', 'is_storable': True, 'standard_price': 5,
                                    'categ_id': cls.consumables.id})
        cls.haulage = Product.create({'name': 'QA low-bed haulage', 'type': 'service', 'purchase_method': 'purchase',
                                      'categ_id': cls.env.ref('jakh_operations.product_category_haulage').id})
        Quant = cls.env['stock.quant']
        for product, quantity in ((cls.tube, 100), (cls.drill, 5), (cls.discs, 50)):
            Quant._update_available_quantity(product, cls.warehouse.lot_stock_id, quantity)
        cls.haulier = cls.env['res.partner'].create({'name': 'QA low-bed haulier'})

    @classmethod
    def machine(cls, name):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': cls.cranes.id, 'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({
            'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-TRF-' + name.upper().replace(' ', '-'),
            'cost_journal_id': cls.journal.id, 'expense_account_id': cls.cost.id, 'clearing_account_id': cls.recovery.id})
        return equipment

    def card(self, **values):
        rate = self.env['jakh.equipment.rate'].with_user(self.finance).create({'basis': 'day', 'unit_rate': 1000, 'date_from': date(2026, 7, 1),
                                                                                **values})
        rate.action_submit()
        rate.with_user(self.controller).action_approve()
        return rate

    def book(self, equipment, project, wbs, start, end, user):
        booking = self.env['jakh.resource.assignment'].with_user(user).create({
            'name': 'QA hire ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': project.id,
            'wbs_id': wbs.id, 'start_at': start, 'end_at': end, 'site_reference': 'QA plot'})
        booking.action_approve()
        return booking

    def transfer(self, lines, source=None, target=None, wbs=None, planned=None, user=None, **values):
        return self.env['jakh.equipment.transfer'].with_user(user or self.plant).create({
            'from_project_id': source.id if source else False, 'to_project_id': target.id if target else False,
            'to_wbs_id': wbs.id if wbs else False, 'planned_at': planned or dubai(date(2026, 10, 16)),
            'line_ids': [Command.create(line) for line in lines], **values})

    def consent(self, transfer):
        """Submitted by the plant team; both project managers and another plant user consent."""
        transfer.with_user(self.plant).action_submit()
        if transfer.from_project_id:
            transfer.with_user(transfer.from_project_id.user_id).action_release()
        if transfer.to_project_id:
            transfer.with_user(transfer.to_project_id.user_id).action_accept()
        transfer.with_user(self.plant_two).action_plant_approve()
        return transfer

    def committed(self, booking):
        booking = booking.sudo()
        booking.invalidate_recordset(['committed_cost'])
        return booking.committed_cost

    def net(self, booking):
        totals = {}
        booking.invalidate_recordset(['charge_ids'])
        for charge in booking.charge_ids.filtered(lambda row: row.state != 'rejected'):
            totals[charge.period_start] = round(totals.get(charge.period_start, 0.0) + charge.amount, 2)
        return {start: amount for start, amount in totals.items() if amount}

    def where(self, equipment):
        return self.env['jakh.equipment.whereabouts'].with_user(self.director).search([('equipment_id', '=', equipment.id), ('headline', '=', True)])

    def store(self):
        """Site B's store, with its returnable items on site charged to its establishment line."""
        if not self.site_b.jakh_warehouse_id:
            self.site_b.with_user(self.pm_b).action_jakh_create_store()
            self.site_b.with_user(self.director).jakh_returnable_wbs_id = self.prelims_b
        return self.site_b.jakh_returnable_location_id

    def person(self, code, login, projects=None):
        """A user set up through the access wizard; with ``projects``, limited to those projects."""
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        scope = {'project_scope': 'assigned', 'project_ids': [Command.set(projects.ids)]} if projects else {'project_scope': 'company'}
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, **scope, 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic transfer acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def diary(self, project, day, worked, approver):
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': project.id, 'date': day, 'work_done': 'QA lifting steel',
            'manpower_line_ids': [Command.create({'trade': 'Riggers', 'count': 2})],
            'equipment_line_ids': [Command.create({'equipment_id': self.crane.id, 'hours': worked})]})
        diary.with_user(self.engineer).action_submit()
        diary.with_user(approver).action_approve()
        return diary

    def lend(self, quantity=40, drills=2, moment=None):
        """Lend scaffold tubes and drills from the yard to site B, received on 10 September 2026."""
        self.store()
        lines = [{'product_id': self.tube.id, 'quantity': quantity}] + ([{'product_id': self.drill.id, 'quantity': drills}] if drills else [])
        loan = self.consent(self.transfer(lines, target=self.site_b, transport_mode='supplier', planned=dubai(date(2026, 9, 10), 8)))
        loan.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 9, 10), 8)})
        loan.with_user(self.plant).action_dispatch()
        loan.with_user(self.plant).write({'received_at': moment or dubai(date(2026, 9, 10), 14)})
        loan.with_user(self.plant).action_receive()
        return loan

    def test_a_machine_is_charged_up_to_dispatch_and_from_arrival(self):
        self.card(category_id=self.cranes.id)
        booking_a = self.book(self.crane, self.site_a, self.wbs_a, dubai(date(2026, 8, 1)), dubai(date(2027, 1, 1)), self.pm_a)
        self.Charges.with_user(self.plant).action_jakh_prepare_charges()
        booking_a.charge_ids.feed_id.with_user(self.finance).action_accept()
        self.env.invalidate_all()
        # What site A was charged and committed before the transfer.
        sources = ['&', ('source_model', '=', 'jakh.resource.assignment'), ('source_id', '=', booking_a.id),
                   '&', ('source_model', '=', 'jakh.project.actual.feed'), ('source_id', 'in', booking_a.charge_ids.feed_id.ids)]
        before = {fact.id: (fact.entry_type, fact.amount, fact.date) for fact in self.Entry.search(['|'] + sources)}
        charges_before = {charge.id: (charge.period_start, charge.amount) for charge in booking_a.charge_ids}
        self.assertTrue(before and charges_before)

        transfer = self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 1, 1))}], self.site_a, self.site_b, self.wbs_b)
        self.assertEqual((transfer.transport_charge_to, transfer.transport_project_id), ('receiving', self.site_b))
        transfer.with_user(self.plant).action_submit()
        # Consent on the transfer (critique 10): never by its submitter; each project's own manager, or a Director.
        with self.assertRaises(UserError), self.cr.savepoint():
            transfer.with_user(self.plant).action_plant_approve()
        with self.assertRaises(AccessError), self.cr.savepoint():
            transfer.with_user(self.pm_b).action_release()
        transfer.with_user(self.pm_a).action_release()
        transfer.with_user(self.pm_b).action_accept()
        self.assertEqual(transfer.state, 'submitted')
        transfer.with_user(self.plant_two).action_plant_approve()
        self.assertEqual((transfer.state, transfer.released_by, transfer.accepted_by, transfer.plant_approved_by),
                         ('approved', self.pm_a, self.pm_b, self.plant_two))

        # Dispatched on 15 October: site A's booking ends then, its last month is charged up to then and the
        # commitment it no longer needs is released. Its earlier charges and facts stay as they were.
        transfer.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 15))})
        transfer.with_user(self.plant).action_dispatch()
        self.env.invalidate_all()
        self.assertEqual((transfer.state, transfer.dispatched_by, transfer.line_ids.assignment_out_id), ('in_transit', self.plant, booking_a))
        self.assertEqual((booking_a.state, booking_a.end_at), ('completed', dubai(date(2026, 10, 15))))
        self.assertEqual(self.net(booking_a), {date(2026, 8, 1): 26000, date(2026, 9, 1): 26000, date(2026, 10, 1): 12000})
        for charge in booking_a.charge_ids.filtered(lambda row: row.id in charges_before):
            self.assertEqual((charge.period_start, charge.amount), charges_before[charge.id])
        after = {fact.id: (fact.entry_type, fact.amount, fact.date) for fact in self.Entry.search(['|'] + sources)}
        self.assertEqual({key: after[key] for key in before}, before)
        self.assertEqual((self.committed(booking_a), booking_a.actual_cost), (64000, 64000))
        self.assertEqual((self.where(self.crane).status, self.where(self.crane).project_id), ('in_transit', self.env['project.project']))
        events = self.env['jakh.audit.event'].search([('resource_model', '=', transfer._name), ('resource_id', '=', transfer.id),
                                                      ('operation', '=', 'equipment_transfer.in_transit')])
        self.assertEqual(events.actor_id, self.plant)

        # Received on 17 October: site B's booking starts then, at the rate in force, and commits; the day in
        # transit is charged to neither project. The plant team allocates without rights on bookings.
        transfer.with_user(self.plant).write({'received_at': dubai(date(2026, 10, 17))})
        transfer.with_user(self.plant).action_receive()
        booking_b = transfer.line_ids.assignment_in_id
        self.assertEqual((transfer.state, booking_b.project_id, booking_b.wbs_id, booking_b.state, booking_b.approved_by, booking_b.rate_basis),
                         ('received', self.site_b, self.wbs_b, 'approved', self.plant, 'day'))
        self.assertEqual((booking_b.start_at, booking_b.end_at), (dubai(date(2026, 10, 17)), dubai(date(2027, 1, 1))))
        self.assertEqual(booking_b._jakh_charge_periods()[0][0], date(2026, 10, 17))
        commitment = self.Entry.search([('source_model', '=', booking_b._name), ('source_id', '=', booking_b.id), ('entry_type', '=', 'commitment')])
        self.assertEqual((commitment.project_id, commitment.cost_source, commitment.equipment_id), (self.site_b, 'internal_hire', self.crane))
        self.assertGreater(commitment.amount, 0)
        self.assertEqual((self.where(self.crane).status, self.where(self.crane).project_id), ('on_project', self.site_b))
        # The plant team ran it all without rights on bookings, and still cannot write one.
        with self.assertRaises(AccessError), self.cr.savepoint():
            booking_b.with_user(self.plant).write({'site_reference': 'QA changed'})
        with self.assertRaises(UserError), self.cr.savepoint():
            transfer.with_user(self.plant).action_cancel()

    def test_the_budget_check_runs_when_the_transfer_is_approved(self):
        self.card(category_id=self.cranes.id)
        # Site A holds the machine it releases.
        self.book(self.crane_two, self.site_a, self.wbs_a, dubai(date(2026, 8, 1)), dubai(date(2027, 1, 1)), self.pm_a)
        line = {'equipment_id': self.crane_two.id, 'booked_until': dubai(date(2027, 3, 1))}
        transfer = self.transfer([line], self.site_a, self.site_b, self.tight_b)
        transfer.with_user(self.plant).action_submit()
        transfer.with_user(self.pm_a).action_release()
        transfer.with_user(self.pm_b).action_accept()
        # Blocked at the last consent; the plant team is told which line, never the amounts (decision 2).
        with self.assertRaises(UserError) as refusal, self.cr.savepoint():
            transfer.with_user(self.plant_two).action_plant_approve()
        self.assertIn(self.tight_b.display_name, str(refusal.exception))
        self.assertNotIn('1,000', str(refusal.exception))
        self.assertEqual(transfer.state, 'submitted')
        # Warned instead, it is approved with a note; arrival then books whatever the budget mode says (critique 40).
        self.company.jakh_budget_check = 'warn'
        transfer.with_user(self.plant_two).action_plant_approve()
        self.assertEqual(transfer.state, 'approved')
        self.assertTrue(transfer.message_ids.filtered(lambda message: ('ميزانيته المتبقية' if self.env.lang == 'ar_001' else 'over its remaining budget') in (message.body or '')))
        self.company.jakh_budget_check = 'block'
        transfer.with_user(self.plant).action_dispatch()
        transfer.with_user(self.plant).action_receive()
        booking = transfer.line_ids.assignment_in_id
        self.assertEqual((booking.state, booking.wbs_id), ('approved', self.tight_b))
        self.assertGreater(self.committed(booking), self.tight_b.budget_amount)
        # From the yard nobody releases; a Director stands in for a manager, but not for the plant team too.
        lone = self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 3, 1))}], target=self.site_a, wbs=self.wbs_a,
                             transport_mode='supplier')
        self.assertFalse(lone.needs_release)
        lone.with_user(self.plant).action_submit()
        with self.assertRaises(UserError), self.cr.savepoint():
            lone.with_user(self.director).action_release()
        lone.with_user(self.director).action_accept()
        with self.assertRaises(UserError), self.cr.savepoint():
            lone.with_user(self.director).action_plant_approve()
        lone.with_user(self.pm_a).action_return_to_draft()
        self.assertEqual((lone.state, lone.accepted_by), ('draft', self.env['res.users']))

    def test_transport_is_charged_as_decision_8_says(self):
        inbound = self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 1, 1))}], self.site_a, self.site_b, self.wbs_b)
        back = self.transfer([{'equipment_id': self.crane_two.id}], source=self.site_b)
        loan = self.transfer([{'equipment_id': self.crane_two.id, 'booked_until': dubai(date(2027, 1, 1))}], target=self.site_a, wbs=self.wbs_a)
        self.assertEqual([(row.transport_charge_to, row.transport_project_id) for row in (inbound, back, loan)],
                         [('receiving', self.site_b), ('releasing', self.site_b), ('receiving', self.site_a)])
        with self.assertRaises(ValidationError), self.cr.savepoint():
            loan.with_user(self.plant).write({'transport_charge_to': 'releasing'})
        # The haulier's order line is raised on the paying project's WBS line and reported as transport.
        order = self.env['purchase.order'].create({'partner_id': self.haulier.id, 'company_id': self.company.id, 'order_line': [
            Command.create({'product_id': self.haulage.id, 'product_qty': 1, 'price_unit': 2500, 'jakh_wbs_id': self.prelims_b.id,
                            'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        commitment = self.Entry.search([('source_model', '=', 'purchase.order.line'), ('source_id', '=', order.order_line.id),
                                        ('entry_type', '=', 'commitment')])
        self.assertEqual((commitment.project_id, commitment.cost_source, commitment.amount), (self.site_b, 'transport', 2500))
        inbound.with_user(self.pm_b).write({'transport_purchase_line_id': order.order_line.id})
        self.assertEqual(inbound.sudo().transport_purchase_line_id, order.order_line)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            loan.with_user(self.pm_a).write({'transport_purchase_line_id': order.order_line.id})
        # Finance, who handles the haulier's order and bill, links it too; the plant team does not.
        inbound.with_user(self.pm_b).write({'transport_purchase_line_id': False})
        back.with_user(self.finance).write({'transport_purchase_line_id': order.order_line.id})
        self.assertEqual(back.sudo().transport_purchase_line_id, order.order_line)
        with self.assertRaises(AccessError), self.cr.savepoint():
            back.with_user(self.plant).write({'transport_purchase_line_id': False})
        # The plant team sees who pays for the move, not the order line and its price.
        self.assertNotIn('transport_purchase_line_id', self.env['jakh.equipment.transfer'].with_user(self.plant).fields_get())
        # Borrowing from a sister company is not a transfer (decision 17).
        sister = self.env['res.company'].create({'name': 'QA sister contractor'})
        other = self.env['project.project'].create({'name': 'QA sister site', 'company_id': sister.id})
        with self.assertRaisesRegex(ValidationError, ('كيان قانوني واحد' if self.env.lang == 'ar_001' else 'one legal entity')), self.cr.savepoint():
            self.env['jakh.equipment.transfer'].with_user(self.director).sudo().create({
                'from_project_id': other.id, 'to_project_id': self.site_a.id, 'to_wbs_id': self.wbs_a.id,
                'line_ids': [Command.create({'equipment_id': self.crane.id})]})

    def test_lent_items_are_not_issued_and_are_charged_by_quantity_and_days(self):
        self.card(product_category_id=self.scaffolding.id, basis='day', unit_rate=2)
        loan = self.lend()
        location = self.site_b.jakh_returnable_location_id
        store = self.site_b.jakh_warehouse_id
        # Items on loan are company stock outside the site store: not stock a material request can issue (critique 33).
        Quant = self.env['stock.quant']
        self.assertEqual((location.jakh_returnable_project_id, location.location_id), (self.site_b, store.view_location_id))
        self.assertEqual(Quant._get_available_quantity(self.tube, location), 40)
        self.assertEqual(Quant._get_available_quantity(self.tube, store.lot_stock_id), 0)
        self.assertEqual(Quant._get_available_quantity(self.tube, self.warehouse.lot_stock_id), 60)
        self.assertEqual(loan.sudo().line_ids.filtered('product_id').mapped('move_in_id.location_dest_id'), location)
        # Material requests refuse lent items, and do not issue from items on loan.
        contract = self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA site B contract', 'project_id': self.site_b.id, 'partner_id': self.haulier.id,
            'line_ids': [Command.create({'code': 'QA-B-1', 'name': 'Frame', 'wbs_id': self.wbs_b.id, 'quantity': 1, 'unit_price': 100,
                                         'uom_id': self.tube.uom_id.id})]})
        building = self.env['jakh.project.location'].with_user(self.director).create({'name': 'QA tower B', 'code': 'QTB',
                                                                                     'project_id': self.site_b.id, 'kind': 'building'})
        demand = {'name': 'QA tubes for the frame', 'project_id': self.site_b.id, 'wbs_id': self.wbs_b.id,
                  'contract_line_id': contract.line_ids.id, 'location_id': building.id, 'product_id': self.tube.id, 'quantity': 4,
                  'source_location_id': store.lot_stock_id.id, 'consumption_location_id': self.loss.id, 'reason': 'QA frame'}
        Request = self.env['jakh.material.request'].with_user(self.pm_b)
        with self.assertRaisesRegex(ValidationError, ('يُعار للمشاريع' if self.env.lang == 'ar_001' else 'lent to projects')), self.cr.savepoint():
            Request.create(demand)
        with self.assertRaisesRegex(ValidationError, ('لا تُصرف المواد المُعارة' if self.env.lang == 'ar_001' else 'not issued from')), self.cr.savepoint():
            Request.create(demand | {'product_id': self.discs.id, 'source_location_id': location.id})
        self.assertTrue(Request.create(demand | {'product_id': self.discs.id}))
        # Tools counted by quantity are charged once on arrival: 10% of 500 per drill, capped at 30 (decision 5).
        tool = self.Charges.search([('transfer_line_id', 'in', loan.line_ids.ids)])
        self.assertEqual((tool.kind, tool.basis, tool.quantity, tool.unit_rate, tool.amount, tool.period_start, tool.project_id, tool.wbs_id),
                         ('assignment', 'assignment', 2, 30, 60, date(2026, 9, 10), self.site_b, self.prelims_b))
        # Returnable items are charged by quantity and working days, month by month: 40 tubes from 10 September,
        # 18 working days of September.
        self.Charges.with_user(self.plant).action_jakh_prepare_charges()
        september = self.Charges.search([('product_id', '=', self.tube.id), ('stock_location_id', '=', location.id),
                                         ('period_start', '=', date(2026, 9, 1))])
        self.assertEqual((september.kind, september.basis, september.quantity, september.amount, september.cost_type, september.wbs_id),
                         ('returnable', 'day', 720, 1440, 'preliminaries', self.prelims_b))
        self.assertEqual(september.with_user(self.plant).quantity, 720)
        self.assertFalse({'amount', 'unit_rate'} & set(self.Charges.with_user(self.plant).fields_get()))
        feed = september.feed_id
        self.assertEqual((feed.expense_account_id, feed.offset_account_id, feed.unit_label), (self.cost, self.recovery, 'item days'))
        feed.with_user(self.finance).action_accept()
        fact = self.Entry.search([('source_model', '=', feed._name), ('source_id', '=', feed.id)])
        self.assertEqual((fact.amount, fact.cost_source, fact.project_id), (1440, 'internal_hire', self.site_b))
        # A month is charged once.
        self.Charges.with_user(self.plant).action_jakh_prepare_charges()
        self.assertEqual(len(self.Charges.search([('product_id', '=', self.tube.id), ('period_start', '=', date(2026, 9, 1))])), 1)
        # September and October are charged: a return dated back into them would leave their charges wrong.
        back = self.consent(self.transfer([{'product_id': self.tube.id, 'quantity': 10}], source=self.site_b, transport_mode='supplier'))
        back.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 20), 8)})
        with self.assertRaisesRegex(UserError, ('محمَّلة حتى 2026-10-31' if self.env.lang == 'ar_001' else 'charged up to 2026-10-31')), self.cr.savepoint():
            back.with_user(self.plant).action_dispatch()
        back.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 11, 1), 8)})
        back.with_user(self.plant).action_dispatch()
        self.assertEqual(Quant._get_available_quantity(self.tube, location), 30)

    def test_returnable_items_on_site_show_the_projects_each_person_may_read(self):
        self.lend(drills=0)
        location = self.site_b.jakh_returnable_location_id
        Quant = self.env['stock.quant']

        def seen(user):
            # As the menu does it: a person who may only read stock must be able to run the action too.
            action = self.env.ref('jakh_resources.action_returnables_on_site_open').with_user(user).run()
            domain = action['domain'] if isinstance(action['domain'], list) else ast.literal_eval(action['domain'])
            return Quant.with_user(user).search(domain).filtered(lambda quant: quant.location_id == location)

        scoped = self.person('project_manager', 'qa.transfer.scoped.pm', projects=self.site_a)
        self.assertFalse(seen(scoped))
        self.assertEqual(seen(self.pm_b).quantity, 40)
        for keeper in (self.plant, self.director, self.finance):
            self.assertEqual(seen(keeper).quantity, 40)
        # Duplicating a transfer or a write-off gives a new draft.
        loan = self.env['jakh.equipment.transfer'].search([('to_project_id', '=', self.site_b.id)], limit=1)
        copy = loan.with_user(self.plant).copy()
        self.assertEqual((copy.state, copy.dispatched_at, len(copy.line_ids)), ('draft', False, 1))
        lost = self.env['jakh.returnable.writeoff'].with_user(self.plant).create({
            'project_id': self.site_b.id, 'wbs_id': self.wbs_b.id, 'product_id': self.tube.id, 'quantity': 1, 'kind': 'lost',
            'reason': 'QA one tube missing'})
        lost.with_user(self.plant).action_submit()
        self.assertEqual(lost.with_user(self.plant).copy().state, 'draft')

    def test_lost_and_damaged_items_are_charged_to_the_project_that_held_them(self):
        self.lend(drills=0)
        location = self.site_b.jakh_returnable_location_id
        WriteOff = self.env['jakh.returnable.writeoff']
        lost = WriteOff.with_user(self.plant).create({'project_id': self.site_b.id, 'wbs_id': self.wbs_b.id, 'product_id': self.tube.id,
                                                      'quantity': 2, 'kind': 'lost', 'reason': 'QA two tubes missing at the count'})
        lost.with_user(self.plant).action_submit()
        with self.assertRaises(UserError), self.cr.savepoint():
            lost.with_user(self.plant).action_confirm()
        with self.assertRaises(AccessError), self.cr.savepoint():
            lost.with_user(self.pm_b).action_confirm()
        lost.with_user(self.plant_two).action_confirm()
        with self.assertRaises(AccessError), self.cr.savepoint():
            lost.with_user(self.plant_two).action_approve()
        lost.with_user(self.finance).action_approve()
        fact = self.Entry.search([('source_model', '=', lost._name), ('source_id', '=', lost.id)])
        self.assertEqual((lost.state, fact.entry_type, fact.amount, fact.cost_source, fact.cost_type, fact.project_id, fact.wbs_id),
                         ('done', 'actual_cost', 100, 'loss', 'equipment', self.site_b, self.wbs_b))
        self.assertEqual(fact.account_move_line_id.account_id, self.loss_account)
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.tube, location), 38)
        # Damaged beyond fair wear: the project pays the assessed repair cost, credited to the recovery account.
        damaged = WriteOff.with_user(self.pm_b).create({'project_id': self.site_b.id, 'wbs_id': self.wbs_b.id, 'product_id': self.tube.id,
                                                        'quantity': 1, 'kind': 'damaged', 'reason': 'QA tube crushed by a loader',
                                                        'assessed_cost': 30})
        self.assertFalse({'assessed_cost', 'amount'} & set(WriteOff.with_user(self.plant).fields_get()))
        damaged.with_user(self.pm_b).action_submit()
        damaged.with_user(self.plant).action_confirm()
        damaged.with_user(self.controller).action_approve()
        feed = damaged.sudo().feed_id
        fact = self.Entry.search([('source_model', '=', feed._name), ('source_id', '=', feed.id)])
        self.assertEqual((damaged.state, feed.state, fact.amount, fact.cost_source, fact.project_id), ('done', 'accepted', 30, 'loss', self.site_b))
        credit = feed.account_move_id.line_ids.filtered(lambda line: line.credit)
        self.assertEqual((credit.account_id, credit.analytic_distribution), (self.recovery, {str(self.centre.id): 100}))
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.tube, location), 38)

    def test_a_late_supplier_price_reaches_the_lost_items(self):
        category = self.env['product.category'].create({'name': 'QA new scaffold', 'jakh_tracking_class': 'returnable',
                                                        'jakh_cost_type': 'equipment', **self.valuation, 'property_cost_method': 'average'})
        self.tube = self.env['product.product'].create({'name': 'QA new tube', 'type': 'consu', 'is_storable': True, 'categ_id': category.id})
        order = receive_unbilled(self.env, self.tube, 100, 50)
        self.lend(drills=0)
        lost = self.env['jakh.returnable.writeoff'].with_user(self.plant).create({
            'project_id': self.site_b.id, 'wbs_id': self.wbs_b.id, 'product_id': self.tube.id, 'quantity': 2, 'kind': 'lost',
            'reason': 'QA two tubes missing'})
        lost.with_user(self.plant).action_submit()
        lost.with_user(self.plant_two).action_confirm()
        lost.with_user(self.finance).action_approve()
        an_hour_passes(self.env, self.tube)
        bill_late(self.env, order, 60, self.finance)
        facts = self.Entry.search([('source_model', '=', lost._name), ('source_id', '=', lost.id)], order='id')
        self.assertEqual((facts.mapped('amount'), facts.mapped('quantity'), lost.sudo().amount), ([100, 20], [2, 0], 120))
        self.assertEqual((facts.project_id, facts.wbs_id, facts.mapped('cost_source'), facts.mapped('cost_type')),
                         (self.site_b, self.wbs_b, ['loss', 'loss'], ['equipment', 'equipment']))
        self.assertEqual(facts.account_move_line_id.account_id, self.loss_account)
        self.assertEqual(facts[1].account_move_line_id.analytic_distribution, facts[0].account_move_line_id.analytic_distribution)

    def test_returnable_stock_is_written_down_with_a_valued_adjustment(self):
        self.scaffolding.with_user(self.finance).jakh_useful_life_months = 10
        Writedown = self.env['jakh.returnable.writedown']
        with self.assertRaises(AccessError), self.cr.savepoint():
            Writedown.with_user(self.plant).search([])
        action = call_kw(Writedown.with_user(self.finance), 'action_jakh_prepare', [[]], {})
        writedown = Writedown.browse(action['res_id'])
        line = writedown.line_ids.filtered(lambda row: row.product_id == self.tube)
        self.assertEqual((line.quantity, line.unit_cost_before, line.unit_cost_after, line.amount, line.months_before), (100, 50, 45, 500, 0))
        self.assertFalse(writedown.line_ids.filtered(lambda row: row.product_id == self.discs))
        with self.assertRaises(AccessError), self.cr.savepoint():
            writedown.with_user(self.pm_a).action_post()
        writedown.with_user(self.controller).action_post()
        move = writedown.account_move_id
        debit = move.line_ids.filtered(lambda row: row.debit and row.product_id == self.tube)
        credit = move.line_ids.filtered(lambda row: row.credit and row.product_id == self.tube)
        self.assertEqual((writedown.state, move.state, debit.account_id, debit.debit, debit.analytic_distribution, credit.account_id, credit.credit),
                         ('posted', 'posted', self.writedown_account, 500, {str(self.centre.id): 100}, self.inventory, 500))
        self.assertEqual(self.tube.standard_price, 45)
        self.assertEqual((line.product_value_id.product_id, line.product_value_id.account_move_id), (self.tube, move))
        self.assertEqual(self.tube.with_company(self.company).total_value, 4500)
        # Straight line: the next month takes the cost divided by the nine months left.
        following = Writedown.sudo()._jakh_prepare(self.company, date(2026, 11, 1))
        line = following.line_ids.filtered(lambda row: row.product_id == self.tube)
        self.assertEqual((line.months_before, line.months_left, line.unit_cost_after, line.amount), (1, 9, 40, 500))
        # One month at a time: December waits for November, which waits for Finance.
        with self.assertRaisesRegex(UserError, ('بانتظار المالية' if self.env.lang == 'ar_001' else 'waits for Finance')), self.cr.savepoint():
            Writedown.sudo()._jakh_prepare(self.company, date(2026, 12, 1))
        # The cost changed after November was prepared: posting it would write down a cost the items no longer
        # have, so it is refused and prepared again from today's cost.
        self.tube.sudo().standard_price = 44
        with self.assertRaisesRegex(UserError, ('أعِدّه مجددًا' if self.env.lang == 'ar_001' else 'prepare it again')), self.cr.savepoint():
            following.with_user(self.controller).action_post()
        self.assertEqual((following.state, self.tube.standard_price), ('draft', 44))
        action = following.with_user(self.finance).action_prepare_again()
        again = Writedown.browse(action['res_id'])
        line = again.line_ids.filtered(lambda row: row.product_id == self.tube)
        self.assertEqual((following.state, again.period_start, line.unit_cost_before, line.months_left), ('cancelled', date(2026, 11, 1), 44, 9))
        self.assertAlmostEqual(line.unit_cost_after, 39.11, places=2)
        again.with_user(self.controller).action_post()
        self.assertAlmostEqual(self.tube.standard_price, 39.11, places=2)
        self.assertAlmostEqual(self.tube.with_company(self.company).total_value, 3911, places=2)
        # Each posting links only the valuation record it made.
        first = writedown.line_ids.filtered(lambda row: row.product_id == self.tube)
        self.assertEqual((first.product_value_id.account_move_id, line.product_value_id.account_move_id), (move, again.account_move_id))
        self.assertNotEqual(first.product_value_id, line.product_value_id)
        # A month before one posted is not written down any more.
        with self.assertRaisesRegex(UserError, ('شهر لاحق' if self.env.lang == 'ar_001' else 'later month')), self.cr.savepoint():
            Writedown.sudo()._jakh_prepare(self.company, date(2026, 9, 1))

    def test_restocked_returnables_are_written_down_over_a_new_life(self):
        props = self.env['product.category'].create({'name': 'QA steel props', 'jakh_tracking_class': 'returnable', **self.valuation})
        props.with_user(self.finance).jakh_useful_life_months = 2
        prop = self.env['product.product'].create({'name': 'QA steel prop', 'type': 'consu', 'is_storable': True, 'standard_price': 50,
                                                   'categ_id': props.id})
        Quant = self.env['stock.quant']
        Quant._update_available_quantity(prop, self.warehouse.lot_stock_id, 10)
        Writedown = self.env['jakh.returnable.writedown'].sudo()
        for month in (date(2026, 7, 1), date(2026, 8, 1)):
            Writedown._jakh_prepare(self.company, month).with_user(self.controller).action_post()
        self.assertEqual(prop.standard_price, 0)
        # Restocked at full cost after its life ran out: the new value gets a whole life of its own.
        prop.standard_price = 60
        Quant._update_available_quantity(prop, self.warehouse.lot_stock_id, 10)
        line = Writedown._jakh_prepare(self.company, date(2026, 9, 1)).line_ids.filtered(lambda row: row.product_id == prop)
        self.assertEqual((line.months_before, line.months_left, line.quantity, line.unit_cost_before, line.unit_cost_after, line.amount),
                         (2, 2, 20, 60, 30, 600))

    def test_a_machine_moves_on_one_transfer_at_a_time_and_never_sticks_in_transit(self):
        self.card(category_id=self.cranes.id)
        self.book(self.crane, self.site_a, self.wbs_a, dubai(date(2026, 8, 1)), dubai(date(2027, 1, 1)), self.pm_a)
        first = self.consent(self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 1, 1))}],
                                           self.site_a, self.site_b, self.wbs_b, planned=dubai(date(2026, 10, 20))))
        # The machine is on an approved transfer: no second transfer takes it.
        second = self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 1, 1))}], target=self.site_a,
                               wbs=self.wbs_a, transport_mode='supplier')
        with self.assertRaisesRegex(UserError, first.name), self.cr.savepoint():
            second.with_user(self.plant).action_submit()
        # A machine its releasing project does not hold is not dispatched from it.
        stray = self.consent(self.transfer([{'equipment_id': self.crane_two.id, 'booked_until': dubai(date(2027, 1, 1))}],
                                           self.site_a, self.site_b, self.wbs_b, transport_mode='supplier'))
        with self.assertRaisesRegex(UserError, ('لا يوجد حجز مخصَّص' if self.env.lang == 'ar_001' else 'No allocated booking')), self.cr.savepoint():
            stray.with_user(self.plant).action_dispatch()
        stray.with_user(self.plant).action_cancel()
        first.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 15))})
        first.with_user(self.plant).action_dispatch()
        # In transit, the transfer holds the machine for site B: site A cannot book it again meanwhile.
        rebook = self.env['jakh.resource.assignment'].with_user(self.pm_a).create({
            'name': 'QA rebook', 'resource_id': self.crane.jakh_resource_ids.id, 'project_id': self.site_a.id, 'wbs_id': self.wbs_a.id,
            'start_at': dubai(date(2026, 10, 25)), 'end_at': dubai(date(2026, 11, 30)), 'site_reference': 'QA plot'})
        with self.assertRaisesRegex(UserError, ('طاقته المتاحة' if self.env.lang == 'ar_001' else 'capacity')), self.cr.savepoint():
            rebook.action_approve()
        # Moved by a haulier with no haulage order line: a data-quality exception until Finance links one.
        Issues = self.env['jakh.data.quality.issue'].with_user(self.finance)
        unlinked = [('kind', '=', 'transfer_no_haulage'), ('res_id', '=', first.id)]
        self.assertEqual(Issues.search(unlinked).project_id, self.site_b)
        order = self.env['purchase.order'].create({'partner_id': self.haulier.id, 'company_id': self.company.id, 'order_line': [
            Command.create({'product_id': self.haulage.id, 'product_qty': 1, 'price_unit': 900, 'jakh_wbs_id': self.wbs_b.id,
                            'tax_ids': [Command.clear()]})]})
        first.with_user(self.finance).write({'transport_purchase_line_id': order.order_line.id})
        self.assertFalse(Issues.search(unlinked))
        # It broke down on the way: its arrival cannot book. A project manager cannot strand it; the plant team
        # cancels the transfer in transit and the machine waits in the yard, booked to no project.
        self.env['maintenance.request'].create({'name': 'QA hydraulic leak in transit', 'equipment_id': self.crane.id,
                                                'maintenance_type': 'corrective'})
        with self.assertRaisesRegex(UserError, 'طلب عطل مفتوح' if self.env.lang == 'ar_001' else 'breakdown'), self.cr.savepoint():
            first.with_user(self.plant).action_receive()
        with self.assertRaises(AccessError), self.cr.savepoint():
            first.with_user(self.pm_b).action_cancel()
        first.with_user(self.plant).action_cancel()
        self.env.invalidate_all()
        self.assertEqual((first.state, first.line_ids.assignment_in_id, self.crane.location_id),
                         ('cancelled', self.env['jakh.resource.assignment'], self.warehouse.lot_stock_id))
        self.assertNotEqual(self.where(self.crane).status, 'in_transit')
        self.assertFalse(self.where(self.crane).project_id)

    def test_approved_transfers_hold_the_budget_until_they_arrive(self):
        self.card(category_id=self.cranes.id)
        lifting = self.env['jakh.wbs'].with_user(self.director).create({'name': 'QA site B lifting', 'code': 'QA-TRF-BL',
                                                                         'project_id': self.site_b.id, 'budget_amount': 21000})
        lifting.action_release()

        def to_b(machine, planned):
            return self.transfer([{'equipment_id': machine.id, 'booked_until': dubai(date(2026, 11, 1))}], target=self.site_b,
                                 wbs=lifting, transport_mode='supplier', planned=planned)
        # 14 working days at 1,000 a day, checked when approved.
        first = self.consent(to_b(self.crane, dubai(date(2026, 10, 16))))
        self.assertEqual((first.state, first.line_ids.sudo().checked_cost), ('approved', 14000))
        # Another 14 days on the same line would pass alone, but not with the first transfer still to arrive.
        second = to_b(self.crane_two, dubai(date(2026, 10, 16)))
        second.with_user(self.plant).action_submit()
        second.with_user(self.pm_b).action_accept()
        with self.assertRaises(UserError) as refusal, self.cr.savepoint():
            second.with_user(self.plant_two).action_plant_approve()
        self.assertIn(lifting.display_name, str(refusal.exception))
        self.assertNotIn(('ميزانيته المتبقية البالغة' if self.env.lang == 'ar_001' else 'remaining budget of'), str(refusal.exception))
        # A Director standing in for the plant team, who reads the line, is told the amounts.
        with self.assertRaisesRegex(UserError, ('ميزانيته المتبقية البالغة' if self.env.lang == 'ar_001' else 'remaining budget of')), self.cr.savepoint():
            second.with_user(self.director).action_plant_approve()
        second.with_user(self.plant).action_cancel()
        # Six days fit beside the first transfer.
        third = self.consent(to_b(self.crane_two, dubai(date(2026, 10, 26))))
        self.assertEqual(third.line_ids.sudo().checked_cost, 6000)
        # Arriving on 12 October books 18 days: the 12,000 more than approval checked does not fit beside the first.
        third.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 10))})
        third.with_user(self.plant).action_dispatch()
        third.with_user(self.plant).write({'received_at': dubai(date(2026, 10, 12))})
        with self.assertRaises(UserError) as refusal, self.cr.savepoint():
            third.with_user(self.plant).action_receive()
        self.assertIn(lifting.display_name, str(refusal.exception))
        third.with_user(self.plant).write({'received_at': dubai(date(2026, 10, 26))})
        third.with_user(self.plant).action_receive()
        booking = third.line_ids.assignment_in_id
        self.assertEqual((booking.state, booking.start_at, self.committed(booking)), ('approved', dubai(date(2026, 10, 26)), 6000))
        # A releasing project's manager who cannot read the receiving project is not told its budget either.
        site_c = self.env['project.project'].with_user(self.director).create({
            'name': 'QA transfer site C', 'company_id': self.company.id, 'privacy_visibility': 'employees', 'user_id': self.pm_a.id})
        scoped = self.person('project_manager', 'qa.transfer.scoped.release', projects=site_c)
        site_c.with_user(self.director).user_id = scoped
        third_crane = self.machine('QA third transferred crane')
        tight = self.transfer([{'equipment_id': third_crane.id, 'booked_until': dubai(date(2027, 3, 1))}], site_c, self.site_b, self.tight_b)
        tight.with_user(self.plant).action_submit()
        tight.with_user(self.pm_b).action_accept()
        tight.with_user(self.plant_two).action_plant_approve()
        with self.assertRaises(UserError) as refusal, self.cr.savepoint():
            tight.with_user(scoped).action_release()
        self.assertIn(self.tight_b.display_name, str(refusal.exception))
        self.assertNotIn(('ميزانيته المتبقية البالغة' if self.env.lang == 'ar_001' else 'remaining budget of'), str(refusal.exception))

    def test_hours_entered_up_to_dispatch_are_charged_and_metered(self):
        self.card(category_id=self.cranes.id, basis='hour', unit_rate=100)
        booking_a = self.book(self.crane, self.site_a, self.wbs_a, dubai(date(2026, 8, 1)), dubai(date(2027, 1, 1)), self.pm_a)
        self.diary(self.site_a, date(2026, 9, 7), 8, self.pm_a)
        self.assertEqual(self.crane.jakh_meter_hours, 8)
        transfer = self.consent(self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 1, 1))}],
                                              self.site_a, self.site_b, self.wbs_b))
        transfer.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 15))})
        # No approved diary names it in August or October: its hours are asked for, and entered on the approved transfer.
        with self.assertRaisesRegex(UserError, ('أدخل في النقل الساعات' if self.env.lang == 'ar_001' else 'Enter the hours')), self.cr.savepoint():
            transfer.with_user(self.plant).action_dispatch()
        line = transfer.line_ids
        with self.assertRaises(UserError), self.cr.savepoint():
            transfer.with_user(self.plant).write({'line_ids': [Command.update(line.id, {'booked_until': dubai(date(2027, 2, 1))})]})
        transfer.with_user(self.plant).write({'line_ids': [Command.update(line.id, {'actual_hours_out': 60})]})
        transfer.with_user(self.plant).action_dispatch()
        self.env.invalidate_all()
        # The 60 hours no diary records are charged on top of the 8 the diary did, and added to the meter once.
        self.assertEqual((booking_a.state, booking_a.actual_hours), ('completed', 68))
        self.assertEqual(self.net(booking_a), {date(2026, 9, 1): 800, date(2026, 10, 1): 6000})
        self.assertEqual(self.crane.jakh_meter_hours, 68)

    def test_items_tracked_by_serial_number_move_and_are_lost_by_number(self):
        location = self.store()
        instruments = self.env['product.category'].create({'name': 'QA survey instruments', 'jakh_tracking_class': 'serialised',
                                                           'jakh_cost_type': 'equipment', **self.valuation})
        station = self.env['product.product'].create({'name': 'QA total station', 'type': 'consu', 'is_storable': True,
                                                      'tracking': 'serial', 'standard_price': 2000, 'categ_id': instruments.id})
        yard = self.warehouse.lot_stock_id
        numbers = self.env['stock.lot'].create([{'name': 'QA-TS-%03d' % index, 'product_id': station.id, 'company_id': self.company.id}
                                                for index in (1, 2, 3)])
        for number in numbers:
            self.env['stock.quant']._update_available_quantity(station, yard, 1, lot_id=number)
        with self.assertRaisesRegex(ValidationError, (
            'الرقم التسلسلي أو رقم الدفعة'
            if self.env.lang == 'ar_001' else
            'serial or lot number')), self.cr.savepoint():
            self.transfer([{'product_id': station.id, 'quantity': 1}], target=self.site_b, transport_mode='supplier')
        with self.assertRaisesRegex(ValidationError, ('لمادة واحدة' if self.env.lang == 'ar_001' else 'one item')), self.cr.savepoint():
            self.transfer([{'product_id': station.id, 'quantity': 2, 'lot_id': numbers[1].id}], target=self.site_b, transport_mode='supplier')
        loan = self.consent(self.transfer([{'product_id': station.id, 'quantity': 1, 'lot_id': numbers[1].id}], target=self.site_b,
                                          transport_mode='supplier'))
        loan.with_user(self.plant).action_dispatch()
        loan.with_user(self.plant).action_receive()
        Quant = self.env['stock.quant']
        held = Quant.search([('product_id', '=', station.id), ('location_id', '=', location.id), ('quantity', '>', 0)])
        self.assertEqual(held.lot_id, numbers[1])
        self.assertEqual(Quant.search([('product_id', '=', station.id), ('location_id', '=', yard.id), ('quantity', '>', 0)]).lot_id,
                         numbers[0] | numbers[2])
        # The station lost on site is the one written off.
        lost = self.env['jakh.returnable.writeoff'].with_user(self.plant).create({
            'project_id': self.site_b.id, 'wbs_id': self.wbs_b.id, 'product_id': station.id, 'lot_id': numbers[1].id, 'quantity': 1,
            'kind': 'lost', 'reason': 'QA station missing from the site office'})
        lost.with_user(self.plant).action_submit()
        lost.with_user(self.plant_two).action_confirm()
        lost.with_user(self.finance).action_approve()
        self.assertEqual(lost.sudo().move_id.move_line_ids.lot_id, numbers[1])
        self.assertFalse(Quant.search([('product_id', '=', station.id), ('location_id', '=', location.id), ('quantity', '>', 0)]))

    def test_transfers_reach_the_plant_team_project_managers_and_finance(self):
        def menus(code):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
            wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
                'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
                'project_scope': 'company', 'name': 'qa.transfer.menus.' + code, 'login': 'qa.transfer.menus.' + code, 'designation': code,
                'lang': 'en_US', 'reason': 'Synthetic transfer acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            loaded = self.env['ir.ui.menu'].with_user(wizard.target_user_id).load_menus(False)
            return {menu['xmlid'] for key, menu in loaded.items() if isinstance(key, int)}
        transfers, on_site = 'jakh_resources.menu_equipment_transfers', 'jakh_resources.menu_returnables_on_site'
        writeoffs, writedowns = 'jakh_resources.menu_returnable_writeoffs', 'jakh_resources.menu_returnable_writedowns'
        self.assertEqual(self.env.ref(transfers).parent_id.parent_id, self.env.ref('jakh_operations.menu_area_plant'))
        for code, expected in (('plant_manager', {transfers, on_site, writeoffs}), ('project_manager', {transfers, on_site, writeoffs}),
                               ('project_accountant', {writeoffs, writedowns}), ('storekeeper', {on_site}), ('inventory_manager', {on_site}),
                               ('director', {transfers, on_site, writeoffs, writedowns}), ('auditor', {transfers, on_site, writeoffs, writedowns})):
            with self.subTest(designation=code):
                seen = menus(code)
                self.assertLessEqual(expected, seen)
                if code == 'plant_manager':
                    # The write-down is Finance's (decision 2: the plant team sees quantities only).
                    self.assertNotIn(writedowns, seen)
        self.assertFalse({transfers, writeoffs, writedowns} & menus('site_engineer'))
        # The report catalogue lists the transfers (Q08) for the plant team and project managers.
        for login in ('qa.transfer.menus.plant_manager', 'qa.transfer.menus.project_manager'):
            user = self.env['res.users'].search([('login', '=', login)])
            sections = self.env['jakh.report.catalogue'].with_user(user).get_catalogue()
            self.assertIn('Q08', {entry['code'] for section in sections for entry in section['entries']})

    def test_reimbursable_items_bill_the_card_they_were_charged_with(self):
        """A reimbursable contract item bills items on loan at the client rate of the card each month was charged with
        (plan M2): retiring that card, the way Finance changes a rate, or approving another from the same day re-prices
        nothing already charged."""
        card = self.card(product_category_id=self.scaffolding.id, basis='day', unit_rate=2, client_rate=3)
        self.lend(drills=0)
        location = self.site_b.jakh_returnable_location_id
        self.Charges.with_user(self.plant).action_jakh_prepare_charges()
        september = self.Charges.search([('product_id', '=', self.tube.id), ('stock_location_id', '=', location.id),
                                         ('period_start', '=', date(2026, 9, 1))])
        self.assertEqual((september.quantity, september.amount, september.rate_id), (720, 1440, card))
        self.assertNotIn('rate_id', self.Charges.with_user(self.plant).fields_get())
        september.feed_id.with_user(self.finance).action_accept()
        income = self.env['account.account'].create({'name': 'QA site B revenue', 'code': 'QTR906', 'account_type': 'income',
                                                     'company_ids': [Command.set(self.company.ids)]})
        sales = self.env['account.journal'].create({'name': 'QA site B sales', 'code': 'QTRS', 'type': 'sale', 'company_id': self.company.id,
                                                    'default_account_id': income.id})
        contract = self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA site B reimbursable', 'project_id': self.site_b.id, 'partner_id': self.haulier.id, 'journal_id': sales.id,
            'income_account_id': income.id,
            'line_ids': [Command.create({'code': 'QA-B-RB', 'name': 'Reimbursable access scaffold', 'wbs_id': self.prelims_b.id, 'quantity': 1,
                                         'unit_price': 100000, 'uom_id': self.tube.uom_id.id, 'measurement_method': 'reimbursable',
                                         'reimbursable_markup_percent': 10})]})
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(self.director).create({
            'name': 'QA site B certificate', 'contract_id': contract.id, 'date': date(2026, 9, 30)})
        certificate.action_prepare_lines()
        row = certificate.line_ids
        # 720 item days at the client's 3 a day, without markup.
        self.assertEqual((row.sudo().proposed_value, row.cumulative_quantity), (2160, 0.0216))
        card.with_user(self.finance).action_retire()
        self.card(product_category_id=self.scaffolding.id, basis='month', unit_rate=40, client_rate=90, date_from=date(2026, 8, 1))
        certificate.action_propose_quantities()
        self.assertEqual((row.sudo().proposed_value, row.cumulative_quantity), (2160, 0.0216))
        self.assertNotIn('no client rate', row.proposal_basis)

    def test_the_receiving_booking_keeps_a_certified_operator(self):
        """Lifting equipment moves with its operator (plan E7, decision 14): checked when the transfer is approved and
        again on arrival; a line names another operator, or takes the one of the booking it releases."""
        certificates = self.env['hr.skill.type'].create({
            'name': 'QA transfer lifting certificates', 'is_certification': True,
            'skill_ids': [Command.create({'name': 'QA transfer crane licence'})],
            'skill_level_ids': [Command.create({'name': 'QA certified', 'level_progress': 100, 'default_level': True})]})
        self.cranes.jakh_skill_ids = certificates.skill_ids

        def operator(name, valid_to):
            employee = self.env['hr.employee'].create({'name': name, 'company_id': self.company.id})
            self.env['hr.employee.skill'].create({'employee_id': employee.id, 'skill_type_id': certificates.id,
                                                  'skill_id': certificates.skill_ids.id, 'skill_level_id': certificates.skill_level_ids.id,
                                                  'valid_from': date(2026, 1, 1), 'valid_to': valid_to})
            return employee
        certified, lapsing = operator('QA transfer crane operator', date(2027, 12, 31)), operator('QA transfer operator lapsing', date(2026, 11, 30))
        self.card(category_id=self.cranes.id)
        booking_a = self.env['jakh.resource.assignment'].with_user(self.pm_a).create({
            'name': 'QA hire with operator', 'resource_id': self.crane.jakh_resource_ids.id, 'project_id': self.site_a.id,
            'wbs_id': self.wbs_a.id, 'start_at': dubai(date(2026, 8, 1)), 'end_at': dubai(date(2027, 1, 1)), 'site_reference': 'QA plot',
            'operator_mode': 'own', 'operator_employee_id': certified.id})
        booking_a.action_approve()
        transfer = self.transfer([{'equipment_id': self.crane.id, 'booked_until': dubai(date(2027, 1, 1)), 'operator_mode': 'own',
                                   'operator_employee_id': lapsing.id}], self.site_a, self.site_b, self.wbs_b)
        transfer.with_user(self.plant).action_submit()
        transfer.with_user(self.pm_a).action_release()
        transfer.with_user(self.pm_b).action_accept()
        with self.assertRaisesRegex(UserError, ('صالحة حتى' if self.env.lang == 'ar_001' else 'valid until')), self.cr.savepoint():
            transfer.with_user(self.plant_two).action_plant_approve()
        # Waiting for consent, the operator changes on the transfer's own form (review fix); empty on the line, the
        # operator of the booking it releases. Nothing else on its lines changes then.
        with Form(transfer.with_user(self.plant)) as form:
            self.assertFalse(form._get_modifier('line_ids', 'readonly'))
            with form.line_ids.edit(0) as row:
                row.operator_employee_id = self.env['hr.employee']
                row.operator_mode = False
        self.assertEqual((transfer.state, transfer.line_ids.operator_mode), ('submitted', False))
        with self.assertRaisesRegex(UserError, ('لا يتغير إلا النقل المسودة' if self.env.lang == 'ar_001' else 'Only a draft transfer')), self.cr.savepoint():
            transfer.with_user(self.plant).write({'line_ids': [Command.update(transfer.line_ids.id, {'booked_until': dubai(date(2027, 2, 1))})]})
        transfer.with_user(self.plant_two).action_plant_approve()
        transfer.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 15))})
        transfer.with_user(self.plant).action_dispatch()
        # In transit, the operator still changes on the form, and arrival checks it again: a lapsing licence is refused.
        with Form(transfer.with_user(self.plant)) as form:
            with form.line_ids.edit(0) as row:
                row.operator_mode = 'own'
                row.operator_employee_id = lapsing
        with self.assertRaisesRegex(UserError, ('صالحة حتى' if self.env.lang == 'ar_001' else 'valid until')), self.cr.savepoint():
            transfer.with_user(self.plant).write({'received_at': dubai(date(2026, 10, 17))})
            transfer.with_user(self.plant).action_receive()
        self.assertEqual(transfer.state, 'in_transit')
        with Form(transfer.with_user(self.plant)) as form:
            with form.line_ids.edit(0) as row:
                row.operator_employee_id = certified
        transfer.with_user(self.plant).write({'received_at': dubai(date(2026, 10, 17))})
        transfer.with_user(self.plant).action_receive()
        booking_b = transfer.line_ids.assignment_in_id
        self.assertEqual((booking_b.state, booking_b.operator_mode, booking_b.operator_employee_id), ('approved', 'own', certified))

    def test_custody_is_due_back_by_the_loans_still_on_site(self):
        """Review fix: a loan without "Due back by" (every transfer before 1 November 2026) that came back, or that is
        still on site beside a dated loan, no longer hides when the items are due; the log dates moves on the
        company's local days."""
        self.store()
        Custody = self.env['jakh.plant.custody'].with_user(self.plant)

        def move(lines, day, hour=8, source=None, target=None):
            transfer = self.transfer(lines, source=source, target=target, transport_mode='supplier', planned=dubai(day, hour))
            self.consent(transfer)
            transfer.with_user(self.plant).write({'dispatched_at': dubai(day, hour)})
            transfer.with_user(self.plant).action_dispatch()
            transfer.with_user(self.plant).write({'received_at': dubai(day, hour + 4)})
            transfer.with_user(self.plant).action_receive()
            self.env.invalidate_all()
            return transfer

        def row():
            return Custody.search([('project_id', '=', self.site_b.id), ('product_id', '=', self.tube.id)])
        move([{'product_id': self.tube.id, 'quantity': 20}], date(2026, 9, 1), target=self.site_b)
        # Sent back at 02:00 in Dubai, 22:00 the day before in UTC: the log shows the local day.
        back = move([{'product_id': self.tube.id, 'quantity': 20}], date(2026, 9, 20), hour=2, source=self.site_b)
        log = self.env['jakh.plant.recharge.log'].with_user(self.plant).search([('transfer_id', '=', back.id)])
        self.assertEqual(log.mapped('date'), [date(2026, 9, 20)])
        move([{'product_id': self.tube.id, 'quantity': 15, 'return_due': date(2026, 10, 31)}], date(2026, 10, 5), target=self.site_b)
        self.assertEqual((row().on_site, row().received, row().returned, row().due_back, row().overdue),
                         (15, 35, 20, date(2026, 10, 31), True))
        # An undated loan arriving beside it leaves the dated items due.
        move([{'product_id': self.tube.id, 'quantity': 5}], date(2026, 10, 10), target=self.site_b)
        self.assertEqual((row().on_site, row().due_back, row().overdue), (20, date(2026, 10, 31), True))
        # Fifteen come back: what stays is taken to be the latest loan, which is not dated.
        move([{'product_id': self.tube.id, 'quantity': 15}], date(2026, 10, 20), source=self.site_b)
        self.assertEqual((row().on_site, row().due_back, row().overdue), (5, False, False))

    def test_custody_and_the_recharge_log_follow_the_transfers(self):
        """Tool and returnable custody (Q09) and the internal recharge and transfer log (C07), plan E7: quantities for
        the plant team, amounts for people with financial data."""
        self.store()
        loan = self.transfer([{'product_id': self.tube.id, 'quantity': 40, 'return_due': date(2026, 10, 31)}], target=self.site_b,
                             transport_mode='supplier', planned=dubai(date(2026, 9, 10), 8))
        self.consent(loan)
        loan.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 9, 10), 8)})
        loan.with_user(self.plant).action_dispatch()
        loan.with_user(self.plant).write({'received_at': dubai(date(2026, 9, 10), 14)})
        loan.with_user(self.plant).action_receive()
        back = self.transfer([{'product_id': self.tube.id, 'quantity': 10}], source=self.site_b, transport_mode='supplier',
                             planned=dubai(date(2026, 10, 1), 8))
        self.consent(back)
        back.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 10, 1), 8)})
        back.with_user(self.plant).action_dispatch()
        back.with_user(self.plant).write({'received_at': dubai(date(2026, 10, 1), 12)})
        back.with_user(self.plant).action_receive()
        Custody = self.env['jakh.plant.custody']
        for user in (self.plant, self.pm_b):
            row = Custody.with_user(user).search([('project_id', '=', self.site_b.id), ('product_id', '=', self.tube.id)])
            with self.subTest(user=user.login):
                self.assertEqual((row.on_site, row.received, row.returned, row.due_back, row.overdue),
                                 (30, 40, 10, date(2026, 10, 31), True))
        # Due back later, the items on site are not overdue.
        loan.line_ids.sudo().return_due = date(2026, 12, 31)
        self.env.invalidate_all()
        self.assertFalse(Custody.with_user(self.plant).search([('project_id', '=', self.site_b.id), ('product_id', '=', self.tube.id)]).overdue)
        Log = self.env['jakh.plant.recharge.log']
        rows = Log.with_user(self.plant).search([('project_id', '=', self.site_b.id), ('product_id', '=', self.tube.id)])
        self.assertEqual(sorted((row.kind, row.quantity, row.date) for row in rows),
                         [('transfer_in', 40, date(2026, 9, 10)), ('transfer_out', 10, date(2026, 10, 1))])
        self.assertNotIn('amount', Log.with_user(self.plant).fields_get())
        self.assertIn('amount', Log.with_user(self.finance).fields_get())
        self.assertFalse(Log.with_user(self.engineer).has_access('read'))
