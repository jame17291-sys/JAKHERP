"""Hire-ins (1 November 2026, plan E6; owner decisions 2, 3, 6, 12 and 13; critique 22, 23, 25, 41 and 45). Fresh
synthetic database only.

A requisition line that hires, leases for up to 12 months or borrows for a fee carries its hire terms, and its
quantity is the units times the hire period in the supplier's rate basis; its confirmed order line becomes a
hire-in. Put on hire, a machine joins the plant and maintenance registers at a zero internal rate, booked to the
project, so site diaries name it and nothing is charged by internal hire on top of the supplier's bill. Month-end
runs record its days on hire as received cost exposure, appending only the change and never reversing it for a
bill; bills are checked against the days on hire and those after the off-hire reference flagged. A hire runs
longer only on a new requisition; a lease over 12 months is refused, a shorter one reported as leased. The
project manager and the plant team are reminded to off-hire and to have units collected. The clock is frozen on
1 December 2026, 09:00 in Dubai: November's month-end run is due."""
import importlib.util
import json
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-12-01 05:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestHireOrders(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.hire.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.buyer = user('buyer', 'jakh_core.group_procurement')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        # A six-day site week of eight hours in the UAE, as the company's working calendar (decision 6).
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA hire site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False, 'jakh_hire_reminder_days': 3, 'jakh_capex_threshold': 0,
                           'jakh_equipment_fast_limit': 0})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA hire tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        cls.project.message_subscribe(partner_ids=cls.engineer.partner_id.ids)
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.director).create({'name': 'QA hire frame', 'code': 'QA-HIR-F',
                                                                     'project_id': cls.project.id, 'budget_amount': 900000})
        cls.wbs.action_release()
        category = cls.env['product.category'].create({'name': 'QA plant hire', 'jakh_tracking_class': 'service', 'jakh_cost_type': 'equipment'})
        cls.crane_hire = cls.env['product.product'].create({'name': 'QA crane hire', 'type': 'service', 'categ_id': category.id})
        cls.supplier = cls.env['res.partner'].create({'name': 'QA crane hirers'})
        accounts = [Command.set(cls.company.ids)]
        Account = cls.env['account.account']
        cls.expense = Account.create({'name': 'QA hired plant', 'code': 'QHI901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.supplier.property_account_payable_id = Account.create({'name': 'QA hire payables', 'code': 'QHI902', 'account_type': 'liability_payable',
                                                                   'reconcile': True, 'company_ids': accounts})
        cls.purchases = cls.env['account.journal'].create({'name': 'QA hire bills', 'code': 'QHIB', 'type': 'purchase', 'company_id': cls.company.id})
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.Entry = cls.env['jakh.project.control.entry']
        cls.Hire = cls.env['jakh.hire.order']

    # Helpers.

    def requisition(self, first, last, basis='day', acquisition='hire', units=1, minimum=0.0, **terms):
        return self.env['jakh.purchase.request'].with_user(self.pm).create({
            'name': 'QA crane hire', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'required_date': first,
            'material_plan_reference': 'QA lifting plan', 'supplier_id': self.supplier.id,
            'line_ids': [Command.create({'name': 'QA 50 t crane', 'product_id': self.crane_hire.id, 'uom_id': self.crane_hire.uom_id.id,
                                         'jakh_acquisition': acquisition, 'hire_units': units, 'hire_from': first, 'hire_to': last,
                                         'hire_rate_basis': basis, 'minimum_hire_quantity': minimum, **terms})]})

    def order(self, requisition, price):
        """Procurement prices and submits it, a Director approves it, procurement orders and confirms it."""
        for line in requisition.line_ids:
            self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': price})
        requisition.with_user(self.buyer).action_submit()
        requisition.with_user(self.director).action_approve()
        requisition.with_user(self.buyer).action_release()
        order = requisition.sudo().purchase_order_id
        order.with_user(self.buyer).button_confirm()
        return order

    def hire(self, first=date(2026, 11, 3), last=date(2026, 11, 30), price=1000, **values):
        order = self.order(self.requisition(first, last, **values), price)
        return order.order_line.jakh_hire_order_id

    def on_hire(self, hire, day=date(2026, 11, 3), machine=True):
        values = {'on_hire_at': dubai(day)}
        if machine:
            values['equipment_category_id'] = self.cranes.id
        hire.with_user(self.plant).write(values)
        hire.with_user(self.plant).action_on_hire()
        return hire.sudo().with_context(active_test=False).resource_ids

    def off_hire(self, hire, day, reference, user=None):
        hire.with_user(user or self.plant).write({'off_hire_at': dubai(day), 'off_hire_reference': reference})
        hire.with_user(user or self.plant).action_request_off_hire()

    def bill(self, hire, quantity, refund=False, post=True, line=None, reverses=None, price=None):
        line = line or hire.sudo().purchase_line_id
        move = self.env['account.move'].create({
            'move_type': 'in_refund' if refund else 'in_invoice', 'partner_id': self.supplier.id, 'invoice_date': date(2026, 12, 1),
            'journal_id': self.purchases.id, 'reversed_entry_id': reverses.id if reverses else False,
            'invoice_line_ids': [Command.create({'name': line.name, 'purchase_line_id': line.id, 'product_id': line.product_id.id,
                                                 'account_id': self.expense.id, 'quantity': quantity,
                                                 'price_unit': line.price_unit if price is None else price,
                                                 'tax_ids': [Command.clear()]})]})
        if post:
            move.action_post()
        return move

    def receipts(self, hire):
        return self.Entry.search([('source_model', '=', 'jakh.hire.order'), ('source_id', '=', hire.id), ('entry_type', '=', 'receipt')],
                                 order='id')

    def todos(self, hire, summary):
        return hire.sudo().activity_ids.filtered(lambda activity: activity.summary == summary).user_id

    def person(self, code, login):
        preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
            'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic hire-in acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    # Tests.

    def test_month_end_exposure_is_unbilled_days_at_the_rate_and_appends_only_the_change(self):
        requisition = self.requisition(date(2026, 11, 3), date(2026, 11, 30))
        # 24 working days from 3 to 30 November on the six-day week: the quantity follows the hire terms.
        self.assertEqual(requisition.line_ids.quantity, 24)
        with self.assertRaises(UserError), self.cr.savepoint():
            requisition.line_ids.with_user(self.pm).write({'quantity': 30})
        order = self.order(requisition, 1000)
        commitment = self.Entry.search([('source_model', '=', 'jakh.purchase.request.cost'), ('source_id', 'in', requisition.cost_ids.ids)])
        self.assertEqual((commitment.amount, commitment.cost_type, commitment.cost_source), (24000, 'equipment', 'hire_in'))
        hire = order.order_line.jakh_hire_order_id
        self.assertEqual((hire.state, hire.units, hire.rate_basis, hire.hire_from, hire.hire_to, hire.unit_rate, hire.is_lease),
                         ('draft', 1, 'day', date(2026, 11, 3), date(2026, 11, 30), 1000, False))
        self.assertTrue(hire.name.startswith('HIR-'))
        # The plant team sees quantities and dates, never the rate or amounts (decision 2).
        for field in ('unit_rate', 'received_amount', 'billed_amount'):
            with self.subTest(field=field), self.assertRaises(AccessError), self.cr.savepoint():
                hire.with_user(self.plant).read([field])
        resource = self.on_hire(hire)
        machine = resource.equipment_id
        self.assertEqual((hire.state, hire.on_hire_by, resource.ownership, resource.owner_partner_id, resource.sudo().hourly_rate),
                         ('on_hire', self.plant, 'hired_in', self.supplier, 0))
        self.assertEqual((machine.category_id, machine.partner_id), (self.cranes, self.supplier))
        booking = resource.assignment_ids
        self.assertEqual((booking.state, booking.start_at, booking.end_at, booking.sudo().unit_rate),
                         ('approved', dubai(date(2026, 11, 3)), dubai(date(2026, 12, 1)), 0))
        self.assertFalse(self.Entry.search([('source_model', '=', booking._name), ('source_id', '=', booking.id)]), 'A zero rate commits nothing')

        # November's run: every day on hire is unbilled, at the supplier's rate (critique 23).
        self.Hire._cron_jakh_hire_exposure()
        fact = self.receipts(hire)
        self.assertEqual((fact.amount, fact.quantity, fact.date, fact.cost_type, fact.cost_source, fact.equipment_id, fact.partner_id),
                         (24000, 24, date(2026, 11, 30), 'equipment', 'hire_in', machine, self.supplier))
        self.assertEqual((hire.exposure_date, hire.with_user(self.pm).unbilled_amount), (date(2026, 11, 30), 24000))
        # Run again, nothing changed: nothing is appended.
        self.Hire._cron_jakh_hire_exposure()
        self.assertEqual(self.receipts(hire), fact)
        # The supplier bills November: actual cost beside the exposure, which is never reversed.
        bill = self.bill(hire, 24)
        actual = self.Entry.search([('entry_type', '=', 'actual_cost'), ('account_move_line_id', 'in', bill.invoice_line_ids.ids)])
        self.assertEqual((actual.amount, actual.cost_source, actual.equipment_id), (24000, 'hire_in', machine))
        self.assertEqual(self.receipts(hire), fact)
        hire.invalidate_recordset()
        self.assertEqual((hire.bill_check, hire.billed_quantity, hire.with_user(self.pm).unbilled_amount), ('ok', 24, 0))
        self.wbs.invalidate_recordset()
        self.assertEqual((self.wbs.control_received, self.wbs.control_actual, self.wbs.control_committed), (24000, 24000, 24000))

        # Still on site after its last day, then off hire from 10 December: December's run appends those days only.
        with freeze_time('2026-12-10 06:00:00'):
            self.off_hire(hire, date(2026, 12, 10), 'QA OFF-1001')
        self.assertEqual((hire.state, booking.state), ('off_hire_requested', 'completed'))
        with freeze_time('2027-01-01 05:00:00'):
            self.Hire._cron_jakh_hire_exposure()
        facts = self.receipts(hire)
        self.assertEqual([(row.amount, row.quantity, row.date) for row in facts],
                         [(24000, 24, date(2026, 11, 30)), (8000, 8, date(2026, 12, 31))])
        hire.invalidate_recordset()
        # 8 unbilled days on hire (1 to 9 December) at the rate.
        self.assertEqual(hire.with_user(self.pm).unbilled_amount, 8 * 1000)

    def test_a_bill_with_days_past_the_off_hire_reference_is_flagged(self):
        hire = self.hire()
        machine = self.on_hire(hire).equipment_id
        booking = hire._jakh_bookings()
        self.off_hire(hire, date(2026, 11, 20), 'QA OFF-778', user=self.pm)
        # The booking ends at the off-hire and is completed: the unit waits to be collected, hired in and not booked.
        self.assertEqual((booking.end_at, booking.state, booking.completion_reference), (dubai(date(2026, 11, 20)), 'completed', 'QA OFF-778'))
        machine.invalidate_recordset()
        self.assertEqual(machine.jakh_status, 'hired_in')
        # 15 days on hire from 3 to 19 November. A draft bill for 18 warns before it is posted (critique 45).
        draft = self.bill(hire, 18, post=False)
        self.assertIn((
            'فوترة 3 أيام بعد مرجع إنهاء الاستئجار QA OFF-778'
            if self.env.lang == 'ar_001' else
            '3 days billed after the off-hire reference QA OFF-778'), draft.jakh_hire_bill_note)
        self.assertEqual(hire.bill_check, 'ok')
        draft.action_post()
        hire.invalidate_recordset()
        self.assertEqual((hire.bill_check, hire.bill_excess, hire.billed_quantity), ('after_off_hire', 3, 18))
        self.assertIn(self.pm, self.todos(hire, ('فاتورة مورد للمراجعة' if self.env.lang == 'ar_001' else 'Supplier bill to check')))
        issues = self.env['jakh.data.quality.issue'].with_user(self.finance).search([('kind', '=', 'hire_bill_to_check'), ('res_id', '=', hire.id)])
        self.assertEqual(len(issues), 1)
        self.assertIn(hire, self.Hire.with_user(self.plant).search([('bill_check', '!=', 'ok')]))
        # The supplier credits the 3 days: the bills match the days on hire again.
        self.bill(hire, 3, refund=True, reverses=draft)
        hire.invalidate_recordset()
        self.assertEqual((hire.bill_check, hire.billed_quantity), ('ok', 15))
        # Collected, the unit leaves the registers; closed, its days on hire are recorded to the off-hire.
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 21))})
        hire.with_user(self.plant).action_collect()
        resource = hire.sudo().with_context(active_test=False).resource_ids
        self.assertEqual((hire.state, hire.collected_by, resource.active, machine.active), ('collected', self.plant, False, False))
        with self.assertRaises(AccessError), self.cr.savepoint():
            hire.with_user(self.plant).action_close()
        self.assertEqual(hire.sudo().purchase_line_id.qty_received, 15, 'The days on hire are what the order line received')
        hire.with_user(self.finance).action_close()
        self.assertEqual((hire.state, sum(self.receipts(hire).mapped('amount'))), ('closed', 15000))
        # What the 24 days ordered committed beyond the 15 used is released against the commitment.
        release = self.Entry.search([('source_model', '=', hire._name), ('source_id', '=', hire.id), ('entry_type', '=', 'commitment')])
        self.assertEqual((release.amount, release.cost_source, release.cost_type), (-9000, 'hire_in', 'equipment'))
        self.wbs.invalidate_recordset()
        self.assertEqual((self.wbs.control_committed, self.wbs.control_actual, self.wbs.control_received), (15000, 15000, 15000))
        events = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', hire._name), ('resource_id', '=', hire.id)])
        self.assertEqual(events.filtered(lambda event: event.operation == 'hire_order.collected').actor_id, self.plant)
        self.assertEqual(events.filtered(lambda event: event.operation == 'hire_order.closed').actor_id, self.finance)

    def test_a_hired_unit_on_a_diary_creates_no_internal_charge(self):
        hire = self.hire(last=date(2026, 12, 15))
        machine = self.on_hire(hire).equipment_id
        booking = hire._jakh_bookings()
        self.assertEqual((booking.rate_basis, booking.sudo().unit_rate, booking.with_user(self.pm).committed_cost), ('hour', 0, 0))
        machine.invalidate_recordset()
        self.assertEqual((machine.jakh_status, machine.jakh_ownership, machine.jakh_registered), ('on_project', 'hired_in', True))
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': self.project.id, 'date': date(2026, 11, 10), 'work_done': 'QA lifting steel',
            'manpower_line_ids': [Command.create({'trade': 'Riggers', 'count': 2})],
            'equipment_line_ids': [Command.create({'equipment_id': machine.id, 'hours': 8})]})
        diary.with_user(self.engineer).action_submit()
        diary.with_user(self.pm).action_approve()
        self.assertEqual(diary.sudo().equipment_line_ids.assignment_id, booking)
        # Neither the plant team's run nor the monthly run charges it: the supplier's bill is its cost.
        self.env['jakh.resource.charge'].with_user(self.plant).action_jakh_prepare_charges()
        self.env['jakh.resource.charge']._cron_jakh_prepare_charges()
        self.assertFalse(self.env['jakh.resource.charge'].sudo().search([('assignment_id', '=', booking.id)]))
        self.assertFalse(self.Entry.search([('project_id', '=', self.project.id), ('cost_source', '=', 'internal_hire')]))
        # Nobody types its actual cost either (critique 25).
        with self.assertRaises(UserError), self.cr.savepoint():
            booking.with_user(self.finance)._jakh_override_actual_cost(500, 'QA typed hire cost')
        # Off hire, its booking completes without hours to enter: at a zero rate nothing is charged.
        self.off_hire(hire, date(2026, 11, 20), 'QA OFF-3')
        self.assertEqual((booking.state, booking.sudo().actual_cost, booking.charge_ids), ('completed', 0, self.env['jakh.resource.charge']))

    def test_an_extension_needs_a_new_requisition(self):
        hire = self.hire()
        resource = self.on_hire(hire)
        # The hire's last day, its order and its approved requisition do not change.
        with self.assertRaises(UserError), self.cr.savepoint():
            hire.with_user(self.pm).write({'hire_to': date(2026, 12, 15)})
        with self.assertRaises(UserError), self.cr.savepoint():
            hire.sudo().purchase_line_id.with_user(self.buyer).write({'product_qty': 37})
        with self.assertRaises(UserError), self.cr.savepoint():
            hire.sudo().request_id.line_ids.with_user(self.pm).write({'hire_to': date(2026, 12, 15)})
        with self.assertRaises(UserError), self.cr.savepoint():
            hire.with_user(self.pm).action_jakh_extend()  # no new last day given
        # Nobody links a requisition to a hire-in by hand.
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.purchase.request'].with_user(self.pm).create({
                'name': 'QA forged extension', 'project_id': self.project.id, 'wbs_id': self.wbs.id, 'material_plan_reference': 'QA',
                'jakh_hire_order_id': hire.id})
        self.Hire._cron_jakh_hire_exposure()
        hire.with_user(self.pm).write({'extend_to': date(2026, 12, 15)})
        hire.with_user(self.pm).action_jakh_extend()
        extension = hire.sudo().extension_ids
        line = extension.line_ids
        # 13 working days from 1 to 15 December, on a new requisition the project's normal approval decides.
        self.assertEqual((extension.state, extension.jakh_hire_order_id, extension.jakh_need_approved), ('draft', hire, False))
        self.assertEqual((line.jakh_acquisition, line.hire_from, line.hire_to, line.hire_units, line.hire_rate_basis, line.quantity),
                         ('hire', date(2026, 12, 1), date(2026, 12, 15), 1, 'day', 13))
        self.assertEqual((hire.hire_to, hire.extend_to), (date(2026, 11, 30), False))
        hire.with_user(self.pm).write({'extend_to': date(2026, 12, 20)})
        with self.assertRaisesRegex(UserError, ('يجري تمديد' if self.env.lang == 'ar_001' else 'being extended')), self.cr.savepoint():
            hire.with_user(self.pm).action_jakh_extend()
        # An extension starts the day after the hire's last day.
        line.with_user(self.pm).write({'hire_from': date(2026, 12, 3)})
        self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': 1200})
        with self.assertRaisesRegex(UserError, (
            'من اليوم التالي لآخر يوم'
            if self.env.lang == 'ar_001' else
            'from the day after its last day')), self.cr.savepoint():
            extension.with_user(self.buyer).action_submit()
        line.with_user(self.pm).write({'hire_from': date(2026, 12, 1)})
        extension.with_user(self.buyer).action_submit()
        extension.with_user(self.director).action_approve()
        extension.with_user(self.buyer).action_release()
        extension.sudo().purchase_order_id.with_user(self.buyer).button_confirm()
        # Confirmed, the hire runs to 15 December and the unit is booked for the extra days.
        hire.invalidate_recordset()
        self.assertEqual((hire.hire_to, len(hire.sudo().term_ids)), (date(2026, 12, 15), 2))
        bookings = hire._jakh_bookings()
        self.assertEqual(bookings.resource_id, resource)
        self.assertEqual([(row.start_at, row.end_at, row.state) for row in bookings],
                         [(dubai(date(2026, 11, 3)), dubai(date(2026, 12, 1)), 'approved'),
                          (dubai(date(2026, 12, 1)), dubai(date(2026, 12, 16)), 'approved')])
        # Off hire from 14 December: the extension's days are priced at its own rate.
        with freeze_time('2026-12-14 06:00:00'):
            self.off_hire(hire, date(2026, 12, 14), 'QA OFF-2')
        self.assertEqual([(row.end_at, row.state) for row in bookings], [(dubai(date(2026, 12, 1)), 'completed'),
                                                                           (dubai(date(2026, 12, 14)), 'completed')])
        with freeze_time('2027-01-01 05:00:00'):
            self.Hire._cron_jakh_hire_exposure()
        self.assertEqual(self.receipts(hire).mapped('amount'), [24000, 11 * 1200])

    def test_leases_and_off_hire_reminders(self):
        # A lease over 12 months is charged like owned plant (decision 12, critique 41): never on a project requisition.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.requisition(date(2026, 12, 1), date(2027, 12, 31), basis='month', acquisition='lease')
        lease = self.hire(date(2026, 12, 1), date(2027, 11, 30), price=30000, basis='month', acquisition='lease')
        commitment = self.Entry.search([('source_model', '=', 'jakh.purchase.request.cost'),
                                        ('source_id', 'in', lease.sudo().request_id.cost_ids.ids)])
        self.assertEqual((commitment.amount, commitment.quantity, commitment.cost_source), (360000, 12, 'lease'))
        self.assertEqual((lease.acquisition, lease.is_lease), ('lease', True))
        lease.with_user(self.pm).write({'extend_to': date(2027, 12, 31)})
        with self.assertRaisesRegex(UserError, ('سيتجاوز الإيجار 12 شهرًا' if self.env.lang == 'ar_001' else 'over 12 months')), self.cr.savepoint():
            lease.with_user(self.pm).action_jakh_extend()
        lease.with_user(self.pm).write({'extend_to': False})
        resource = self.on_hire(lease, date(2026, 12, 1))
        self.assertEqual(resource.ownership, 'hired_in')
        with freeze_time('2027-01-01 05:00:00'):
            self.Hire._cron_jakh_hire_exposure()
        fact = self.receipts(lease)
        self.assertEqual((fact.amount, fact.quantity, fact.cost_source), (30000, 1, 'lease'))

        # Reminders: a hire ending within the company's three days, to its project's manager and the plant team.
        due = self.hire(date(2026, 11, 3), date(2026, 12, 3))
        self.on_hire(due)
        self.Hire._cron_jakh_hire_reminders()
        self.assertLessEqual(self.pm | self.plant, self.todos(due, ('موعد إنهاء الاستئجار' if self.env.lang == 'ar_001' else 'Off-hire due')))
        count = len(due.sudo().activity_ids)
        self.Hire._cron_jakh_hire_reminders()
        self.assertEqual(len(due.sudo().activity_ids), count, 'One reminder at a time')
        # Off hire on 25 November and not collected three days later.
        self.off_hire(due, date(2026, 11, 25), 'QA OFF-9')
        self.Hire._cron_jakh_hire_reminders()
        self.assertLessEqual(self.pm | self.plant, self.todos(due, ('استرجاع الوحدة المستأجرة' if self.env.lang == 'ar_001' else 'Collect the hired unit')))
        # A hire past its last day and still on hire is overdue.
        late = self.hire(date(2026, 11, 3), date(2026, 11, 27))
        self.on_hire(late, machine=False)
        self.assertFalse(late.sudo().resource_ids, 'Items hired without a machine type are followed on the hire-in only')
        self.Hire._cron_jakh_hire_reminders()
        self.assertLessEqual(self.pm | self.plant, self.todos(late, ('تأخر إنهاء الاستئجار' if self.env.lang == 'ar_001' else 'Off-hire overdue')))

    def test_fulfil_hires_with_the_terms_the_request_approved(self):
        self.env['jakh.approval.rule'].with_user(self.director).action_load_recommended()
        request = self.env['jakh.equipment.request'].with_user(self.engineer).create({
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'required_date': date(2026, 12, 7), 'reason': 'QA lifting the roof',
            'line_ids': [Command.create({'equipment_category_id': self.cranes.id, 'wbs_id': self.wbs.id, 'date_from': date(2026, 12, 7),
                                         'date_to': date(2026, 12, 20), 'operator_mode': 'supplier', 'fuel_by': 'supplier'})]})
        need = request.line_ids
        request.with_user(self.engineer).action_submit()
        request.with_user(self.pm).action_approve()
        need.with_user(self.plant).write({'source': 'hire', 'supplier_id': self.supplier.id, 'purchase_product_id': self.crane_hire.id,
                                          'rejected_internal_reason': 'QA no company crane free in December.'})
        request.with_user(self.plant).action_approve()
        self.assertEqual(request.state, 'approved')
        request.with_user(self.plant).action_fulfil()
        requisition = need.sudo().purchase_request_id
        line = requisition.line_ids
        # The request's units, dates, operator and fuel; a rate per day that procurement may change with the price.
        self.assertEqual((line.jakh_acquisition, line.hire_units, line.hire_from, line.hire_to, line.hire_rate_basis, line.quantity,
                          line.operator_included, line.fuel_by, line.jakh_equipment_request_line_id),
                         ('hire', 1, date(2026, 12, 7), date(2026, 12, 20), 'day', 12, True, 'supplier', need))
        with self.assertRaises(UserError), self.cr.savepoint():
            line.with_user(self.buyer).write({'hire_to': date(2026, 12, 31)})  # the approved need stays
        cost = self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': 6000,
                                                                                    'hire_rate_basis': 'week'})
        self.assertEqual((line.hire_rate_basis, line.quantity, cost.hire_quantity), ('week', 2, 2))
        requisition.with_user(self.buyer).action_submit()
        requisition.with_user(self.finance).action_approve()
        self.assertEqual(requisition.state, 'approved')
        requisition.with_user(self.buyer).action_release()
        requisition.sudo().purchase_order_id.with_user(self.buyer).button_confirm()
        hire = requisition.sudo().purchase_order_id.order_line.jakh_hire_order_id
        self.assertEqual((hire.equipment_category_id, hire.equipment_request_line_id, hire.operator_included, hire.fuel_by, hire.rate_basis,
                          hire.unit_rate), (self.cranes, need, True, 'supplier', 'week', 6000))

    def test_hire_ins_reach_their_designations_and_data_quality(self):
        menu = 'jakh_resources.menu_hire_orders'
        for code in ('plant_manager', 'project_manager', 'procurement', 'purchase_manager', 'project_accountant', 'planner', 'director'):
            with self.subTest(designation=code):
                user = self.person(code, 'qa.hire.menus.' + code)
                loaded = self.env['ir.ui.menu'].with_user(user).load_menus(False)
                self.assertIn(menu, {item['xmlid'] for key, item in loaded.items() if isinstance(key, int)})
        storekeeper = self.person('storekeeper', 'qa.hire.menus.storekeeper')
        loaded = self.env['ir.ui.menu'].with_user(storekeeper).load_menus(False)
        self.assertNotIn(menu, {item['xmlid'] for key, item in loaded.items() if isinstance(key, int)})
        for login in ('qa.hire.menus.plant_manager', 'qa.hire.menus.project_manager'):
            user = self.env['res.users'].search([('login', '=', login)])
            sections = self.env['jakh.report.catalogue'].with_user(user).get_catalogue()
            self.assertIn('Q04', {entry['code'] for section in sections for entry in section['entries']})
        # Plant hired on a purchase order charged straight to a WBS line, outside the hire-in control, is listed.
        order = self.env['purchase.order'].with_user(self.buyer).create({
            'partner_id': self.supplier.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': self.crane_hire.id, 'product_qty': 10, 'price_unit': 900, 'jakh_wbs_id': self.wbs.id,
                                           'tax_ids': [Command.clear()]})]})
        order.with_user(self.buyer).button_confirm()
        self.assertFalse(order.order_line.jakh_hire_order_id)
        issues = self.env['jakh.data.quality.issue'].with_user(self.finance).search([('kind', '=', 'hire_without_order')])
        self.assertEqual(issues.filtered(lambda issue: issue.res_id == order.id).res_model, 'purchase.order')
        # Haulage that moves plant is transport, as the ledger reports it, not plant hire; plant hired onto a preliminaries
        # line is plant hire, judged by its product's own cost type (critique 29).
        prelims = self.env['jakh.wbs'].with_user(self.director).create({'name': 'QA hire site set-up', 'code': 'QA-HIR-P',
                                                                       'project_id': self.project.id, 'budget_amount': 100000,
                                                                       'jakh_is_prelims': True})
        prelims.action_release()
        haulage = self.env['product.product'].create({'name': 'QA low-bed haulage', 'type': 'service',
                                                      'categ_id': self.env.ref('jakh_operations.product_category_haulage').id})
        moves = self.env['purchase.order'].with_user(self.buyer).create({
            'partner_id': self.supplier.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': haulage.id, 'product_qty': 1, 'price_unit': 2500, 'jakh_wbs_id': self.wbs.id,
                                           'tax_ids': [Command.clear()]}),
                           Command.create({'product_id': self.crane_hire.id, 'product_qty': 5, 'price_unit': 900, 'jakh_wbs_id': prelims.id,
                                           'tax_ids': [Command.clear()]})]})
        moves.with_user(self.buyer).button_confirm()
        self.assertEqual(moves.order_line.mapped('jakh_cost_type'), ['equipment', 'preliminaries'])
        issues = self.env['jakh.data.quality.issue'].with_user(self.finance).search([('kind', '=', 'hire_without_order'),
                                                                                     ('res_id', '=', moves.id)])
        self.assertEqual((len(issues), issues.wbs_id), (1, prelims))

    def test_part_week_quantities_are_ordered_and_billed_to_the_order_lines_decimals(self):
        # 13 working days from 3 to 17 November at a weekly rate: 13/6 weeks, counted to the two decimals order and bill
        # lines keep, so the order is confirmed with exactly the quantity approved.
        requisition = self.requisition(date(2026, 11, 3), date(2026, 11, 17), basis='week')
        self.assertEqual(requisition.line_ids.quantity, 2.17)
        order = self.order(requisition, 6000)
        self.assertEqual((order.state, order.order_line.product_qty), ('purchase', 2.17))
        commitment = self.Entry.search([('source_model', '=', 'jakh.purchase.request.cost'), ('source_id', 'in', requisition.cost_ids.ids)])
        self.assertEqual(commitment.amount, 13020)
        hire = order.order_line.jakh_hire_order_id
        self.on_hire(hire)
        self.off_hire(hire, date(2026, 11, 18), 'QA OFF-W')
        self.assertEqual(hire.sudo().purchase_line_id.qty_received, 2.17)
        # The supplier bills the 2.17 weeks: they match the days on hire.
        bill = self.bill(hire, 2.17)
        hire.invalidate_recordset()
        self.assertEqual((hire.bill_check, hire.billed_quantity), ('ok', 2.17))
        # Bills keep the order's rate and taxes, and credits correct a posted bill, never more than it billed (as
        # subcontract bills do; days beyond the days on hire are flagged on the hire-in).
        with self.assertRaisesRegex(UserError, ('بسعر الأمر وضرائبه' if self.env.lang == 'ar_001' else 'rate and taxes')), self.cr.savepoint():
            self.bill(hire, 1, price=9000)
        with self.assertRaisesRegex(UserError, ('بإشعار دائن مرتبط' if self.env.lang == 'ar_001' else 'credit linked')), self.cr.savepoint():
            self.bill(hire, 1, refund=True)
        with self.assertRaisesRegex(UserError, (
            'لا يجوز أن يتجاوز الإشعار الدائن'
            if self.env.lang == 'ar_001' else
            'cannot credit more')), self.cr.savepoint():
            self.bill(hire, 3, refund=True, reverses=bill)

    def test_an_off_hire_stops_the_hire_once_requested(self):
        hire = self.hire()
        self.on_hire(hire)
        # A time typed on the form, not requested: the unit is still on hire and booked, and every day counts.
        hire.with_user(self.plant).write({'off_hire_at': dubai(date(2026, 11, 20)), 'off_hire_reference': 'QA OFF-TYPED'})
        # Finance records the days on hire to today, 1 December; November's run then comes and never goes back on them.
        hire.with_user(self.finance).action_jakh_record_exposure()
        self.Hire._cron_jakh_hire_exposure()
        self.assertEqual([(row.quantity, row.amount, row.date) for row in self.receipts(hire)], [(25, 25000, date(2026, 12, 1))])
        self.bill(hire, 24)
        hire.invalidate_recordset()
        self.assertEqual(hire.bill_check, 'ok')
        # The off-hire is requested when the hire stops, not before, and the unit is collected at or after it.
        hire.with_user(self.plant).write({'off_hire_at': dubai(date(2026, 12, 4))})
        with self.assertRaisesRegex(UserError, ('لا قبل ذلك' if self.env.lang == 'ar_001' else 'not before')), self.cr.savepoint():
            hire.with_user(self.plant).action_request_off_hire()
        hire.with_user(self.plant).write({'off_hire_at': dubai(date(2026, 11, 28))})
        hire.with_user(self.plant).action_request_off_hire()
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 27))})
        with self.assertRaisesRegex(UserError, 'إنهاء استئجار الوحدة' if self.env.lang == 'ar_001' else 'off-hire'), self.cr.savepoint():
            hire.with_user(self.plant).action_collect()
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 28), 15)})
        hire.with_user(self.plant).action_collect()
        self.assertEqual(hire.state, 'collected')

    def test_a_hire_in_closes_once_its_bills_cover_its_days_on_hire(self):
        hire = self.hire()
        self.on_hire(hire)
        self.off_hire(hire, date(2026, 11, 20), 'QA OFF-C')
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 21))})
        hire.with_user(self.plant).action_collect()
        # Nothing billed yet: nobody closes it, Finance included, so final closure never counts an unbilled hire complete.
        for user in (self.pm, self.finance):
            with self.subTest(user=user.login), self.assertRaisesRegex(UserError, ('لا تغطي' if self.env.lang == 'ar_001' else 'do not cover')), self.cr.savepoint():
                hire.with_user(user).action_close()
        self.bill(hire, 12)
        with self.assertRaisesRegex(UserError, ('12/15 أيام' if self.env.lang == 'ar_001' else '12/15 days')), self.cr.savepoint():
            hire.with_user(self.pm).action_close()
        # The supplier waived three days: Finance alone gives the reason and closes it.
        with self.assertRaises(AccessError), self.cr.savepoint():
            hire.with_user(self.pm).write({'close_reason': 'QA supplier waived three days'})
        hire.with_user(self.finance).write({'close_reason': 'QA supplier waived three days'})
        with self.assertRaisesRegex(UserError, ('لا تغطي' if self.env.lang == 'ar_001' else 'do not cover')), self.cr.savepoint():
            hire.with_user(self.pm).action_close()
        hire.with_user(self.finance).action_close()
        self.assertEqual(hire.state, 'closed')
        event = self.env['jakh.audit.event'].sudo().search([('resource_model', '=', hire._name), ('resource_id', '=', hire.id),
                                                             ('operation', '=', 'hire_order.closed')])
        self.assertEqual((event.actor_id, json.loads(event.details)['reason']), (self.finance, 'QA supplier waived three days'))
        self.assertTrue(hire.sudo().purchase_line_id._jakh_hire_closed())

    def test_lifting_hire_ins_carry_their_operator(self):
        """Review fix (plan E7, decision 14): a dry-hired crane goes on hire only with our certified operator, and its
        booking never switches to "the supplier's operator", whose certificates nobody checks; a wet hire is worked by
        the supplier's. The plant role centre counts machines on hire, not items hired."""
        certificates = self.env['hr.skill.type'].create({
            'name': 'QA hire lifting certificates', 'is_certification': True,
            'skill_ids': [Command.create({'name': 'QA hire crane licence'})],
            'skill_level_ids': [Command.create({'name': 'QA certified', 'level_progress': 100, 'default_level': True})]})
        self.cranes.jakh_skill_ids = certificates.skill_ids
        operator = self.env['hr.employee'].create({'name': 'QA hired crane operator', 'company_id': self.company.id})
        self.env['hr.employee.skill'].create({'employee_id': operator.id, 'skill_type_id': certificates.id,
                                              'skill_id': certificates.skill_ids.id, 'skill_level_id': certificates.skill_level_ids.id,
                                              'valid_from': date(2026, 1, 1), 'valid_to': date(2027, 12, 31)})
        dry = self.hire()
        self.assertFalse(dry.operator_included)
        with self.assertRaisesRegex(UserError, ('معدات رفع' if self.env.lang == 'ar_001' else 'Lifting equipment')), self.cr.savepoint():
            self.on_hire(dry)
        dry.with_user(self.plant).write({'operator_employee_id': operator.id})
        booking = self.on_hire(dry).assignment_ids
        self.assertEqual((booking.state, booking.operator_mode, booking.operator_employee_id), ('approved', 'own', operator))
        with self.assertRaisesRegex(UserError, ('استئجار بلا مشغّل' if self.env.lang == 'ar_001' else 'dry hire')), self.cr.savepoint():
            booking.with_user(self.pm).write({'operator_mode': 'supplier', 'operator_employee_id': False})
        self.assertEqual(booking.operator_mode, 'own')
        wet = self.hire(operator_included=True)
        wet_booking = self.on_hire(wet).assignment_ids
        self.assertEqual((wet_booking.state, wet_booking.operator_mode, wet_booking.operator_employee_id.id), ('approved', 'supplier', False))
        # 400 props hired without a machine type are items on the hire-in, not units on hire.
        self.on_hire(self.hire(units=400, price=1), machine=False)
        plant_manager = self.person('plant_manager', 'qa.hire.centre.plant')
        kpis = {kpi['key']: kpi['value'] for kpi in self.env['jakh.dashboard'].with_user(plant_manager)._jakh_plant_hire_kpis('month')}
        self.assertEqual(kpis['units_on_hire'], 2)

    def test_a_lease_never_runs_over_twelve_months(self):
        # Twelve calendar months over 29 February are not more than 12 months (decision 12); a day more is.
        leap = self.requisition(date(2027, 3, 1), date(2028, 2, 29), basis='month', acquisition='lease')
        self.assertEqual(leap.line_ids.quantity, 12)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.requisition(date(2027, 3, 1), date(2028, 3, 1), basis='month', acquisition='lease')
        # A six-month lease extended by a month: the extension's last day, entered on its requisition, cannot take the
        # lease past 12 months, at submission or at approval.
        lease = self.hire(date(2026, 12, 1), date(2027, 5, 31), price=30000, basis='month', acquisition='lease')
        lease.with_user(self.pm).write({'extend_to': date(2027, 6, 30)})
        lease.with_user(self.pm).action_jakh_extend()
        extension = lease.sudo().extension_ids
        line = extension.line_ids
        line.with_user(self.pm).write({'hire_to': date(2028, 5, 31)})
        self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': 30000})
        with self.assertRaisesRegex(UserError, ('سيتجاوز الإيجار 12 شهرًا' if self.env.lang == 'ar_001' else 'over 12 months')), self.cr.savepoint():
            extension.with_user(self.buyer).action_submit()
        line.with_user(self.pm).write({'hire_to': date(2027, 6, 30)})
        extension.with_user(self.buyer).action_submit()
        line.with_user(self.pm).write({'hire_to': date(2027, 12, 31)})
        with self.assertRaisesRegex(UserError, ('سيتجاوز الإيجار 12 شهرًا' if self.env.lang == 'ar_001' else 'over 12 months')), self.cr.savepoint():
            extension.with_user(self.director).action_approve()
        self.assertEqual(extension.state, 'submitted')

    def test_a_cancelled_extension_frees_its_days_and_a_closed_hire_keeps_its_orders(self):
        # Extended while it waits for its unit; the unit arrives and is booked once through the extension's days.
        hire = self.hire(date(2026, 11, 3), date(2026, 12, 5))
        extend = lambda last, price: self.order_extension(hire, last, price)
        first = extend(date(2026, 12, 15), 1200)
        resource = self.on_hire(hire)
        booking = resource.assignment_ids
        self.assertEqual(booking.end_at, dubai(date(2026, 12, 16)))
        # Its order cancelled before its days start: the booking ends where the hire now ends.
        first.with_user(self.director).button_cancel()
        hire.invalidate_recordset()
        self.assertEqual((hire.hire_to, booking.state, booking.end_at), (date(2026, 12, 5), 'approved', dubai(date(2026, 12, 6))))
        # Extended again, then off hire on 25 November and collected; billed for its 19 days on hire and closed.
        second = extend(date(2026, 12, 15), 1200)
        self.off_hire(hire, date(2026, 11, 25), 'QA OFF-X')
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 26))})
        hire.with_user(self.plant).action_collect()
        self.bill(hire, 19)
        hire.with_user(self.finance).action_close()
        self.wbs.invalidate_recordset()
        self.assertEqual(self.wbs.control_committed, 19000, 'What the hire and its extension did not use is released')
        requests = hire.sudo()._jakh_terms().jakh_request_line_id.request_id
        self.assertEqual(sum(requests.mapped('reserved_amount')), 19000, 'and other requisitions may use it')
        # Its orders are not cancelled any more, by the order or by its requisition: that would release them twice.
        with self.assertRaisesRegex(UserError, ('مغلق' if self.env.lang == 'ar_001' else 'is closed')), self.cr.savepoint():
            second.with_user(self.director).button_cancel()
        with self.assertRaisesRegex(UserError, ('مغلق' if self.env.lang == 'ar_001' else 'is closed')), self.cr.savepoint():
            second.sudo().jakh_request_id.with_user(self.pm).action_cancel()
        self.wbs.invalidate_recordset()
        self.assertEqual(self.wbs.control_committed, 19000)

    def test_the_day_count_is_frozen_with_the_order(self):
        # A month rate over 3 to 30 November: 28 of its 30 days.
        hire = self.hire(date(2026, 11, 3), date(2026, 11, 30), price=26000, basis='month')
        self.assertEqual(hire.sudo().rate_month_count, 'calendar')
        self.on_hire(hire)
        self.Hire._cron_jakh_hire_exposure()
        self.assertEqual([(row.quantity, row.amount) for row in self.receipts(hire)], [(0.93, 24180)])
        # The company counts 26-day months from now on: the hire keeps the count its order was confirmed with.
        self.company.jakh_plant_month_26_days = True
        self.Hire._cron_jakh_hire_exposure()
        self.assertEqual(len(self.receipts(hire)), 1)

    def order_extension(self, hire, last, price):
        """The hire-in's extension to ``last``, priced, approved and its order confirmed."""
        hire.with_user(self.pm).write({'extend_to': last})
        hire.with_user(self.pm).action_jakh_extend()
        extension = hire.sudo().extension_ids.filtered(lambda requisition: requisition.state == 'draft')
        self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': extension.line_ids.id, 'unit_price': price})
        extension.with_user(self.buyer).action_submit()
        extension.with_user(self.director).action_approve()
        extension.with_user(self.buyer).action_release()
        order = extension.sudo().purchase_order_id
        order.with_user(self.buyer).button_confirm()
        return order

    def test_upgrade_renews_the_arabic_of_the_hire_in_report(self):
        self.env['res.lang']._activate_lang('ar_001')
        entry = self.env.ref('jakh_resources.report_q04')
        for field in ('name', 'purpose', 'audience'):
            entry.update_field_translations(field, {'ar_001': 'QA old ' + field})
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.12.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_post_migrate_20_0_1_12_0', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.1.11.0')
        self.env.invalidate_all()
        self.assertEqual(entry.with_context(lang='ar_001').name, entry.with_context(lang='en_US').name)
        self.env.ref('base.module_jakh_resources')._update_translations(['ar_001'])
        self.env.invalidate_all()
        menu = self.env.ref('jakh_resources.menu_hire_orders')
        self.assertEqual(entry.with_context(lang='ar_001').name, menu.with_context(lang='ar_001').name)
        self.assertNotIn('QA old', entry.with_context(lang='ar_001').purpose + entry.with_context(lang='ar_001').audience)
        self.assertEqual((entry.status, entry.home_menu_id), ('standard', menu))
