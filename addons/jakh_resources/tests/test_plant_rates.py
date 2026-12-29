"""Internal rate cards and booking commitments (31 October 2026, plan E2; owner decisions 2, 4 and 6;
critique 15, 17 and 24). Fresh synthetic database only: Finance approves rate cards and project managers
read them; a booking freezes the most specific card in force on its first day and commits planned
quantity x rate after the budget check; cancelling, ending early and completing for less append the
negative change; only Finance changes a rate or an actual cost, with a reason; the plant team sees
quantities, never amounts; and the upgrade gives each booking already allocated one opening commitment."""
import importlib.util
from datetime import date, datetime, time, timedelta

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import SQL

MONDAY = date(2026, 11, 9)


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@tagged('post_install', '-at_install', 'jakh')
class TestPlantRates(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.administrator = new_test_user(cls.env, login='qa.rates.administrator', groups='base.group_system', context=context, **companies)
        cls.director = new_test_user(cls.env, login='qa.rates.director', groups='jakh_core.group_manager', context=context, **companies)
        cls.finance = new_test_user(cls.env, login='qa.rates.finance', groups='jakh_core.group_finance', context=context, **companies)
        cls.controller = new_test_user(cls.env, login='qa.rates.controller', groups='jakh_core.group_finance', context=context, **companies)
        cls.pm = new_test_user(cls.env, login='qa.rates.pm', groups='jakh_core.group_project_manager', context=context, **companies)
        cls.plant = new_test_user(cls.env, login='qa.rates.plant', groups='jakh_core.group_plant', context=context, **companies)
        # A six-day site week of eight hours in the UAE, as the company's working calendar.
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA rates tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees'})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        cls.wbs = Wbs.create({'name': 'QA rates frame', 'code': 'QA-RATE-F', 'project_id': cls.project.id, 'budget_amount': 100000})
        cls.tight = Wbs.create({'name': 'QA rates fit-out', 'code': 'QA-RATE-T', 'project_id': cls.project.id, 'budget_amount': 1000})
        (cls.wbs | cls.tight).action_release()
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.lifting = cls.cranes.jakh_parent_id
        cls.supplier = cls.env['res.partner'].create({'name': 'QA crane hire supplier'})
        cls.crane, cls.crane_two, cls.hired = (cls.machine(name) for name in ('QA crane 60 t', 'QA crane 80 t', 'QA hired crane'))
        cls.hired.jakh_resource_ids.write({'ownership': 'hired_in', 'owner_partner_id': cls.supplier.id})
        cls.Entry = cls.env['jakh.project.control.entry']
        # Plant cost recovered on an expense account is credited to the plant cost centre (plan E3, critique 27).
        plan = cls.env['account.analytic.plan'].create({'name': 'QA rates departments'})
        cls.company.jakh_plant_analytic_account_id = cls.env['account.analytic.account'].create(
            {'name': 'QA rates plant department', 'plan_id': plan.id, 'company_id': cls.company.id})

    @classmethod
    def machine(cls, name, category=None):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': (category or cls.cranes).id,
                                                             'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({'name': name, 'kind': 'plant', 'equipment_id': equipment.id,
                                              'source_reference': 'QA-RATE-' + name.upper().replace(' ', '-')})
        return equipment

    def card(self, approve=True, **values):
        """A rate card Finance drafts and submits and another Finance user approves."""
        rate = self.env['jakh.equipment.rate'].with_user(self.finance).create({
            'basis': 'day', 'unit_rate': 1500, 'date_from': date(2026, 11, 1), **values})
        rate.action_submit()
        if approve:
            rate.with_user(self.controller).action_approve()
        return rate

    def book(self, equipment, start, end, wbs=None, capacity=100, approve=True):
        booking = self.env['jakh.resource.assignment'].with_user(self.pm).create({
            'name': 'QA lift ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': self.project.id,
            'wbs_id': (wbs or self.wbs).id, 'start_at': start, 'end_at': end, 'site_reference': 'QA plot', 'capacity_percent': capacity})
        if approve:
            booking.action_approve()
        return booking

    def committed(self, booking):
        booking.invalidate_recordset(['committed_cost'])
        return booking.committed_cost

    def commitments(self, booking):
        return self.Entry.search([('source_model', '=', booking._name), ('source_id', '=', booking.id),
                                  ('entry_type', '=', 'commitment')], order='id')

    def row_version(self, record):
        """The physical version of a row: any UPDATE gives it a new one; a lock alone does not."""
        self.env.cr.execute(SQL('SELECT ctid::text FROM %s WHERE id = %s', SQL.identifier(record._table), record.id))
        return self.env.cr.fetchone()[0]

    def test_finance_approves_rate_cards_and_project_managers_only_read_them(self):
        Rates = self.env['jakh.equipment.rate']
        for user in (self.pm, self.plant):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                Rates.with_user(user).create({'category_id': self.cranes.id, 'basis': 'day', 'unit_rate': 1, 'date_from': MONDAY})
        with self.assertRaises(AccessError), self.cr.savepoint():
            Rates.with_user(self.finance).create({'category_id': self.cranes.id, 'basis': 'day', 'unit_rate': 1, 'state': 'approved'})
        # Whoever submitted a card never approves it.
        rate = self.card(approve=False, category_id=self.cranes.id)
        with self.assertRaises(AccessError), self.cr.savepoint():
            rate.with_user(self.finance).action_approve()
        rate.with_user(self.controller).action_approve()
        self.assertEqual((rate.state, rate.approved_by, rate.submitted_by), ('approved', self.controller, self.finance))
        # Project managers read cards and their amounts; the plant team does not see them at all (decision 2).
        self.assertEqual(rate.with_user(self.pm).unit_rate, 1500)
        with self.assertRaises(AccessError), self.cr.savepoint():
            rate.with_user(self.pm).write({'note': 'QA'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            Rates.with_user(self.plant).search([])
        # An approved card does not change: Finance retires it and adds another.
        with self.assertRaises(UserError), self.cr.savepoint():
            rate.with_user(self.finance).write({'unit_rate': 1700})
        # A card prices one thing, never at a negative rate, and ends on or after it starts.
        for values in ({'category_id': self.cranes.id, 'resource_id': self.crane.jakh_resource_ids.id}, {},
                       {'category_id': self.cranes.id, 'unit_rate': -5}, {'category_id': self.cranes.id, 'date_to': date(2026, 10, 1)}):
            with self.subTest(values=values), self.assertRaises(ValidationError), self.cr.savepoint():
                Rates.with_user(self.finance).create({'basis': 'day', 'unit_rate': 10, 'date_from': date(2026, 11, 1), **values})
        # One approved card per key on a day. A later open-ended card replaces the earlier one from its first day.
        later = self.card(category_id=self.cranes.id, unit_rate=1800, date_from=date(2026, 12, 1))
        self.assertEqual(rate.date_to, date(2026, 11, 30))
        inside = self.card(approve=False, category_id=self.cranes.id, date_from=date(2026, 12, 10), date_to=date(2026, 12, 20))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            inside.with_user(self.controller).action_approve()
        later.with_user(self.controller).action_retire()
        self.assertEqual(later.state, 'retired')
        # Approving touches the key's row as well as locking it: under REPEATABLE READ a concurrent
        # approval that waited on the lock then fails to serialise and retries with a fresh snapshot,
        # instead of approving an overlapping card from its old one.
        before = self.row_version(self.cranes)
        inside.with_user(self.controller).action_approve()
        self.assertNotEqual(self.row_version(self.cranes), before)
        # Finance duplicates a card to change a rate: the copy is a new draft card, with no approval.
        duplicate = later.with_user(self.finance).copy({'unit_rate': 1900, 'date_from': date(2027, 1, 1)})
        self.assertEqual((duplicate.state, duplicate.submitted_by, duplicate.approved_by, duplicate.approved_at, duplicate.unit_rate),
                         ('draft', self.env['res.users'], self.env['res.users'], False, 1900))
        draft_copy = duplicate.with_user(self.finance).copy()
        self.assertEqual((draft_copy.state, draft_copy.category_id), ('draft', self.cranes))
        # Approval rules apply through the engine (binding 47); Finance's own approval stays the last step.
        self.assertIn('jakh.equipment.rate', self.env['jakh.approval.rule']._jakh_recommended_rules())
        rule = self.env['jakh.approval.rule'].with_user(self.director).create({
            'name': 'QA rate cards', 'document_model': 'jakh.equipment.rate', 'company_id': self.company.id,
            'step_ids': [Command.create({'name': 'QA finance review', 'approver_kind': 'group',
                                         'group_id': self.env.ref('jakh_core.group_finance').id})]})
        routed = self.card(approve=False, resource_id=self.crane_two.jakh_resource_ids.id)
        request = routed._jakh_pending_request()
        self.assertEqual(request.rule_id, rule)
        with self.assertRaises(AccessError), self.cr.savepoint():
            routed.with_user(self.finance).action_approve()
        routed.with_user(self.controller).action_approve()
        self.assertEqual((routed.state, request.state), ('approved', 'approved'))

    def test_allocation_freezes_the_most_specific_card_and_commits_after_the_budget_check(self):
        category = self.card(category_id=self.lifting.id, unit_rate=1000)
        kind = self.card(category_id=self.cranes.id, unit_rate=1500, standby_rate=500, minimum_quantity=2)
        unit = self.card(resource_id=self.crane_two.jakh_resource_ids.id, unit_rate=2000)
        Rates = self.env['jakh.equipment.rate']
        tower_cranes = self.env.ref('jakh_resources.equipment_type_tower_cranes')
        self.assertEqual(tower_cranes.jakh_parent_id, self.lifting)
        tower = self.machine('QA tower crane', tower_cranes)
        day = date(2026, 11, 9)
        self.assertEqual([Rates._jakh_rate_for(machine.jakh_resource_ids, day) for machine in (self.crane, self.crane_two, tower, self.hired)],
                         [kind, unit, category, Rates])
        self.assertFalse(Rates._jakh_rate_for(self.crane.jakh_resource_ids, date(2026, 10, 31)), 'Not in force before its first day')
        # Six working days at the type's day rate; the machine, cost type and source go with the fact.
        booking = self.book(self.crane, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        self.assertEqual((booking.rate_id, booking.rate_basis, booking.unit_rate, booking.standby_rate, booking.minimum_quantity,
                          booking.planned_quantity), (kind, 'day', 1500, 500, 2, 6))
        fact = self.commitments(booking)
        self.assertEqual((fact.amount, fact.quantity, fact.wbs_id, fact.cost_type, fact.cost_source, fact.equipment_id),
                         (9000, 6, self.wbs, 'equipment', 'internal_hire', self.crane))
        self.assertEqual(self.committed(booking), 9000)
        self.assertEqual(self.wbs.control_committed, 9000)
        # Half the machine: half the quantity.
        shared = self.book(self.crane_two, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)), capacity=50)
        self.assertEqual((shared.planned_quantity, self.committed(shared)), (3, 6000))
        # The plant team sees quantities, never rates or amounts (decision 2).
        described = self.env['jakh.resource.assignment'].with_user(self.plant).fields_get()
        self.assertLessEqual({'rate_basis', 'planned_quantity', 'minimum_quantity'}, set(described))
        self.assertFalse({'unit_rate', 'standby_rate', 'committed_cost', 'rate_id', 'actual_cost'} & set(described))
        # Cancelling appends the negative change, in the same cost type, source and machine.
        booking.with_user(self.pm).action_cancel()
        release = self.commitments(booking)[1:]
        self.assertEqual((release.amount, release.quantity, release.cost_type, release.cost_source, release.equipment_id),
                         (-9000, -6, 'equipment', 'internal_hire', self.crane))
        self.assertEqual(self.committed(booking), 0)
        # A hired-in unit takes no type or category card: its supplier's bill is its cost.
        hired = self.book(self.hired, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        self.assertEqual((hired.rate_id, hired.rate_basis, hired.unit_rate), (Rates, 'hour', 0))
        self.assertFalse(self.commitments(hired))
        # Over budget: refused in block mode, noted in warn mode, ignored when off.
        over = self.book(self.crane, dubai(MONDAY + timedelta(days=7)), dubai(MONDAY + timedelta(days=9)), wbs=self.tight, approve=False)
        with self.assertRaisesRegex(UserError, ('ميزانيته المتبقية' if self.env.lang == 'ar_001' else 'remaining budget')), self.cr.savepoint():
            over.action_approve()
        over.invalidate_recordset()
        self.assertEqual(over.state, 'draft')
        self.assertFalse(self.commitments(over))
        self.company.jakh_budget_check = 'warn'
        over.action_approve()
        self.assertEqual((over.state, self.committed(over)), ('approved', 3000))
        notes = [body for body in over.message_ids.mapped('body') if ('ميزانيته المتبقية' if self.env.lang == 'ar_001' else 'remaining budget') in body]
        self.assertTrue(notes)
        self.assertFalse([body for body in notes if '3,000' in body or '1,000' in body], 'The plant team reads bookings, never amounts')

    def test_a_later_rate_leaves_allocated_bookings_unchanged(self):
        old = self.card(category_id=self.cranes.id, unit_rate=1500)
        booking = self.book(self.crane, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        new = self.card(category_id=self.cranes.id, unit_rate=1800, date_from=date(2026, 11, 12))
        self.assertEqual(old.date_to, date(2026, 11, 11))
        booking.invalidate_recordset()
        self.assertEqual((booking.rate_id, booking.unit_rate, self.committed(booking), len(self.commitments(booking))), (old, 1500, 9000, 1))
        later = self.book(self.crane_two, dubai(MONDAY + timedelta(days=7)), dubai(MONDAY + timedelta(days=14)))
        self.assertEqual((later.rate_id, later.unit_rate, self.committed(later)), (new, 1800, 10800))
        # Retiring the card changes neither: they froze it.
        new.with_user(self.controller).action_retire()
        later.invalidate_recordset()
        self.assertEqual((later.rate_id, later.unit_rate), (new, 1800))

    def test_project_managers_cannot_change_a_rate_or_an_actual_cost(self):
        entry = self.crane.jakh_resource_ids
        Register = self.env['jakh.site.resource']
        with self.assertRaises(AccessError), self.cr.savepoint():
            entry.with_user(self.pm).write({'hourly_rate': 99})
        with self.assertRaises(AccessError), self.cr.savepoint():
            Register.with_user(self.pm).create({'name': 'QA PM crane', 'source_reference': 'QA-PM-CRANE', 'hourly_rate': 50})
        self.assertNotIn('hourly_rate', Register.with_user(self.plant).fields_get())
        self.assertFalse(entry.with_user(self.pm).jakh_rate_editable)
        entry.with_user(self.finance).write({'hourly_rate': 120})
        self.assertTrue(entry.with_user(self.finance).jakh_rate_editable)
        self.assertEqual(entry.with_user(self.pm).hourly_rate, 120, 'Project managers read the rate')
        # Without a card the hourly rate is frozen: eight hours a day, six days.
        booking = self.book(self.crane, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        self.assertEqual((booking.rate_basis, booking.unit_rate, booking.planned_quantity, self.committed(booking)), ('hour', 120, 48, 5760))
        for values in ({'actual_cost': 5}, {'actual_cost': 5, 'actual_cost_reason': 'QA cheaper'}, {'actual_cost_reason': 'QA'}):
            with self.subTest(values=values), self.assertRaises(AccessError), self.cr.savepoint():
                booking.with_user(self.pm).write(values)
        with self.assertRaises(AccessError), self.cr.savepoint():
            booking.with_user(self.pm).action_jakh_change_actual_cost()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.resource.assignment'].with_user(self.pm).create({
                'name': 'QA forged cost', 'resource_id': entry.id, 'project_id': self.project.id, 'wbs_id': self.wbs.id,
                'start_at': dubai(MONDAY + timedelta(days=14)), 'end_at': dubai(MONDAY + timedelta(days=15)),
                'site_reference': 'QA plot', 'actual_cost': 1})
        # Finance, who reads bookings but does not edit them, sets the actual cost through its dialog, with a reason.
        action = booking.with_user(self.finance).action_jakh_change_actual_cost()
        Dialog = self.env['jakh.resource.cost.override'].with_user(self.finance).with_context(action['context'], lang=self.env.lang)
        with self.assertRaises(UserError), self.cr.savepoint():
            Dialog.create({'actual_cost': 700, 'reason': '   '}).action_apply()
        with self.assertRaisesRegex(ValidationError, ('لا يمكن أن تكون التكلفة الفعلية للحجز' if self.env.lang == 'ar_001' else 'cannot be negative')), self.cr.savepoint():
            Dialog.create({'actual_cost': -500, 'reason': 'QA credit from the supplier'}).action_apply()
        Dialog.create({'actual_cost': 700, 'reason': 'QA agreed with the supplier'}).action_apply()
        booking.invalidate_recordset()
        self.assertEqual((booking.actual_cost, booking.actual_cost_override, booking.actual_cost_reason),
                         (700, True, 'QA agreed with the supplier'))
        events = self.env['jakh.audit.event'].search([('resource_model', '=', booking._name), ('resource_id', '=', booking.id),
                                                      ('operation', '=', 'resource_allocation.actual_cost_set')])
        self.assertEqual(events.actor_id, self.finance)
        # A Director (Finance too) gives the amount and the reason together: a reason alone would make
        # whatever amount the booking holds Finance's.
        for values in ({'actual_cost': 650}, {'actual_cost_reason': 'QA corrected after the supplier visit'}):
            with self.subTest(values=values), self.assertRaises(UserError), self.cr.savepoint():
                booking.with_user(self.director).write(values)
        booking.with_user(self.director).write({'actual_cost': 650, 'actual_cost_reason': 'QA corrected after the supplier visit'})
        # On the booking's form the actual cost is read-only: Finance and Directors change it in the dialog.
        form = self.env.ref('jakh_operations.resource_assignment_form')
        arch = etree.fromstring(self.env['jakh.resource.assignment'].with_user(self.director).get_view(form.id)['arch'])
        self.assertIn(arch.xpath("//field[@name='actual_cost']")[0].get('readonly'), ('1', 'True'))
        self.assertTrue(arch.xpath("//button[@name='action_jakh_change_actual_cost']"))
        # The actuals carry Finance's amount; what the booking did not use is no longer committed.
        booking.with_user(self.pm).write({'actual_hours': 40, 'completion_reference': 'QA crane log'})
        booking.with_user(self.pm).action_prepare_actual()
        self.assertEqual((booking.state, booking.actual_feed_id.amount, self.committed(booking)), ('completed', 650, 650))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.env['jakh.resource.cost.override'].with_user(self.finance).with_context(jakh_assignment_id=booking.id).create(
                {'actual_cost': 1, 'reason': 'QA too late'}).action_apply()

    def test_completion_and_ending_early_release_what_the_booking_does_not_use(self):
        self.card(resource_id=self.crane.jakh_resource_ids.id, basis='hour', unit_rate=200, minimum_quantity=10)
        hourly = self.book(self.crane, dubai(MONDAY), dubai(MONDAY + timedelta(days=2)))
        self.assertEqual((hourly.planned_quantity, self.committed(hourly)), (16, 3200))
        hourly.write({'actual_hours': 12, 'completion_reference': 'QA crane log'})
        hourly.action_prepare_actual()
        self.assertEqual((hourly.actual_cost, hourly.actual_feed_id.amount, self.committed(hourly)), (2400, 2400, 2400))
        self.assertEqual(self.commitments(hourly)[-1:].amount, -800)
        # Fewer hours than the card's minimum: the minimum is charged.
        short = self.book(self.crane, dubai(MONDAY + timedelta(days=2)), dubai(MONDAY + timedelta(days=3)))
        short.write({'actual_hours': 4, 'completion_reference': 'QA short lift'})
        short.action_prepare_actual()
        self.assertEqual((short.actual_cost, self.committed(short)), (2000, 2000))
        # Ending early (server flows: transfers, off-hire, breakdowns) keeps the days used and releases the rest.
        self.card(category_id=self.cranes.id, unit_rate=1500)
        week = self.book(self.crane_two, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        for moment, reason in ((dubai(MONDAY + timedelta(days=9)), 'QA'), (dubai(MONDAY + timedelta(days=3)), ' ')):
            with self.subTest(moment=moment), self.assertRaises(UserError), self.cr.savepoint():
                week._jakh_close_at(moment, reason)
        week.with_user(self.pm)._jakh_close_at(dubai(MONDAY + timedelta(days=3)), 'QA transferred to the villa site')
        self.assertEqual((week.end_at, week.planned_quantity, self.committed(week)),
                         (dubai(MONDAY + timedelta(days=3)), 3, 4500))
        self.assertEqual(self.commitments(week)[-1:].amount, -4500)
        self.assertTrue(self.env['jakh.audit.event'].search_count([('resource_model', '=', week._name), ('resource_id', '=', week.id),
                                                                   ('operation', '=', 'resource_allocation.closed_early')]))
        week.with_user(self.pm).action_cancel()
        self.assertEqual(self.committed(week), 0)
        with self.assertRaises(UserError), self.cr.savepoint():
            week._jakh_close_at(dubai(MONDAY + timedelta(days=1)), 'QA cancelled already')
        # Ending early below the card's minimum keeps the minimum, in quantity as in amount.
        pump = self.machine('QA pump with a minimum')
        self.card(resource_id=pump.jakh_resource_ids.id, unit_rate=1000, minimum_quantity=10)
        fortnight = self.book(pump, dubai(MONDAY), dubai(MONDAY + timedelta(days=14)))
        self.assertEqual((fortnight.planned_quantity, self.committed(fortnight)), (12, 12000))
        fortnight._jakh_close_at(dubai(MONDAY + timedelta(days=3)), 'QA pump off-hired')
        held = self.commitments(fortnight)
        self.assertEqual((fortnight.planned_quantity, sum(held.mapped('amount')), sum(held.mapped('quantity'))), (3, 10000, 10))

    def test_a_hired_in_unit_commits_and_incurs_in_one_cost_source(self):
        Account = self.env['account.account']
        companies = [Command.set(self.company.ids)]
        cost = Account.create({'name': 'QA hire cost', 'code': 'QPR901', 'account_type': 'expense_direct_cost', 'company_ids': companies})
        clearing = Account.create({'name': 'QA hire clearing', 'code': 'QPR902', 'account_type': 'expense', 'company_ids': companies})
        journal = self.env['account.journal'].create({'name': 'QA plant rates', 'code': 'QPRJ', 'type': 'general', 'company_id': self.company.id})
        for machine in (self.hired, self.crane):
            machine.jakh_resource_ids.write({'cost_journal_id': journal.id, 'expense_account_id': cost.id, 'clearing_account_id': clearing.id})
        # Finance agrees a rate for the hired unit itself; the type's card prices the company's own crane.
        self.card(resource_id=self.hired.jakh_resource_ids.id, unit_rate=800)
        self.card(category_id=self.cranes.id, unit_rate=1500)
        hired = self.book(self.hired, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        owned = self.book(self.crane, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)))
        hired._jakh_close_at(dubai(MONDAY + timedelta(days=3)), 'QA off-hired early')
        for booking in (hired, owned):
            booking.with_user(self.pm).write({'actual_hours': 20, 'completion_reference': 'QA log ' + booking.name})
            booking.with_user(self.pm).action_prepare_actual()
            booking.actual_feed_id.with_user(self.director).action_accept()
        # Commitment, release and actual cost of one booking share its source, so committed and incurred
        # net by source in the cost analysis: hired in for the hired unit, internal hire for the company's.
        for booking, source, amounts in ((hired, 'hire_in', [4800, -2400]), (owned, 'internal_hire', [9000])):
            with self.subTest(source=source):
                commitments = self.commitments(booking)
                actual = self.Entry.search([('source_model', '=', 'jakh.project.actual.feed'), ('source_id', '=', booking.actual_feed_id.id)])
                self.assertEqual(commitments.mapped('amount'), amounts)
                self.assertEqual((actual.amount, actual.entry_type), (sum(amounts), 'actual_cost'))
                self.assertEqual(set((commitments | actual).mapped('cost_source')), {source})
                self.assertEqual((commitments | actual).equipment_id, booking.resource_id.equipment_id)

    def test_day_count_follows_the_company_calendar_and_uae_holidays(self):
        booking = self.book(self.crane, dubai(MONDAY), dubai(MONDAY + timedelta(days=7)), approve=False)
        week = lambda basis: booking._jakh_period_quantity(dubai(MONDAY), dubai(MONDAY + timedelta(days=7)), basis)
        self.assertEqual([week(basis) for basis in ('hour', 'day', 'week')], [48, 6, 1])
        # A public holiday on the company calendar (the MoHRE dates the company loads) is not worked.
        self.env['resource.calendar.leaves'].create({'name': 'QA public holiday', 'calendar_id': self.calendar.id,
                                                     'date_from': dubai(MONDAY + timedelta(days=2)),
                                                     'date_to': dubai(MONDAY + timedelta(days=3)) - timedelta(seconds=1)})
        self.assertEqual([week(basis) for basis in ('hour', 'day')], [40, 5])
        self.assertAlmostEqual(week('week'), 5 / 6, places=4)
        # A month rate covers the calendar month; or, where the company counts so, 26 working days.
        month = lambda start, end: booking._jakh_period_quantity(dubai(start), dubai(end), 'month')
        self.assertEqual(month(date(2026, 11, 1), date(2026, 12, 1)), 1)
        self.assertEqual(month(date(2026, 11, 16), date(2026, 12, 1)), 0.5)
        self.assertAlmostEqual(month(date(2026, 11, 16), date(2026, 12, 16)), 0.5 + 15 / 31, places=4)
        # Every day of the month on site is the whole month, whatever the hours of the first and last day;
        # each day touched counts whole (decision 7: charged every day on site).
        self.assertEqual(booking._jakh_period_quantity(dubai(date(2026, 11, 1), 7), dubai(date(2026, 11, 30), 18), 'month'), 1)
        self.assertAlmostEqual(booking._jakh_period_quantity(dubai(date(2026, 11, 3), 7), dubai(date(2026, 11, 3), 18), 'month'), 1 / 30,
                               places=4)
        self.assertAlmostEqual(booking._jakh_period_quantity(dubai(date(2026, 11, 30), 7), dubai(date(2026, 12, 1), 18), 'month'),
                               1 / 30 + 1 / 31, places=4)
        self.company.jakh_plant_month_26_days = True
        self.assertAlmostEqual(week('month'), 5 / 26, places=4)

    def test_rate_cards_reach_finance_and_project_managers_and_never_the_plant_team(self):
        def menus(code):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
            wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
                'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
                'project_scope': 'company', 'name': 'qa.rates.menus.' + code, 'login': 'qa.rates.menus.' + code, 'designation': code,
                'lang': 'en_US', 'reason': 'Synthetic rate card acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            loaded = self.env['ir.ui.menu'].with_user(wizard.target_user_id).load_menus(False)
            return {menu['xmlid'] for key, menu in loaded.items() if isinstance(key, int)}
        cards = 'jakh_resources.menu_equipment_rates'
        self.assertEqual(self.env.ref(cards).parent_id.parent_id, self.env.ref('jakh_operations.menu_area_plant'))
        for code in ('director', 'project_manager', 'project_accountant', 'auditor'):
            with self.subTest(designation=code):
                self.assertIn(cards, menus(code))
        self.assertNotIn(cards, menus('plant_manager'))

    def test_upgrade_appends_one_opening_commitment_per_allocated_booking(self):
        entry = self.crane.jakh_resource_ids
        entry.hourly_rate = 100
        bookings = self.env['jakh.resource.assignment']
        for offset, state in ((0, 'approved'), (7, 'approved'), (14, 'completed'), (21, 'draft')):
            bookings |= self.book(self.crane, dubai(MONDAY + timedelta(days=offset)), dubai(MONDAY + timedelta(days=offset + 7)), approve=False)
            # As before 31 October 2026: allocated without a frozen rate or a commitment.
            self.env.cr.execute('UPDATE jakh_resource_assignment SET state = %s WHERE id = %s', [state, bookings[-1:].id])
        # A project manager typed the second booking's actual cost, which preparing its actuals then posted.
        self.env.cr.execute('UPDATE jakh_resource_assignment SET actual_hours = 10, actual_cost = 5000 WHERE id = %s', [bookings[1].id])
        bookings.invalidate_recordset()
        path = get_module_path('jakh_resources') + '/migrations/20.0.1.8.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('jakh_resources_post_migrate_20_0_1_8_0', path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        before = self.Entry.search_count([])
        for _run in range(2):
            script.migrate(self.env.cr, '20.0.1.7.0')
        self.env.invalidate_all()
        self.assertEqual(self.Entry.search_count([]), before + 2, 'One opening fact per allocated booking, however often it runs')
        for booking in bookings[:2]:
            fact = self.commitments(booking)
            self.assertEqual((len(fact), fact.amount, fact.quantity, fact.equipment_id, fact.cost_source, fact.date),
                             (1, 4800, 48, self.crane, 'internal_hire', fields.Date.context_today(fact)))
            self.assertIn('Opening commitment', fact.notes)
            self.assertNotIn('2026', fact.notes, 'The note names no date: the fact is dated the upgrade day')
            self.assertEqual((booking.rate_basis, booking.unit_rate, booking.planned_quantity), ('hour', 100, 48))
        self.assertFalse(self.commitments(bookings[2]) | self.commitments(bookings[3]))
        # The typed amount is kept as the one Finance set, with its reason, audited once however often it runs.
        typed, untyped = bookings[1], bookings[0]
        self.assertEqual((typed.actual_cost, typed.actual_cost_override, untyped.actual_cost_override), (5000, True, False))
        self.assertIn('before rates were frozen', typed.actual_cost_reason)
        self.assertEqual(self.env['jakh.audit.event'].search_count([
            ('resource_model', '=', typed._name), ('resource_id', 'in', bookings.ids), ('operation', '=', 'resource_allocation.actual_cost_set')]), 1)
        # Preparing its actuals posts the typed amount, not ten hours at the frozen rate; it cost more
        # than its commitment, which it keeps.
        typed.with_user(self.pm).write({'completion_reference': 'QA crane log typed before'})
        typed.with_user(self.pm).action_prepare_actual()
        self.assertEqual((typed.state, typed.actual_cost, typed.actual_feed_id.amount, self.committed(typed)), ('completed', 5000, 5000, 4800))
        # Cancelling one now releases what it holds, against its opening fact.
        bookings[0].with_user(self.pm).action_cancel()
        self.assertEqual(self.commitments(bookings[0]).mapped('amount'), [4800, -4800])
