"""Internal hire charges and site diaries that name their machines (31 October 2026, plan E3; owner
decisions 3, 6 and 7; critique 25, 27, 34, 35 and 36). Fresh synthetic database only: a booking is
charged month by month, the final month on completion; hourly machines charge approved diary hours and
confirmed standby, never idle time for lack of work; client-caused standby is linked to its claim or
gives the project manager a to-do; facts name the machine and come from internal hire; the recovery
reduces plant cost on the plant cost centre; meters move with approved diaries; a charge in a locked
period posts in the next open one; later changes are corrections; and the plant team prepares charges
and confirms causes without new rights, seeing quantities only."""
from datetime import date, datetime, time, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@tagged('post_install', '-at_install', 'jakh')
class TestResourceCharges(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.charges.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA charges site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA charges tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.director).create({'name': 'QA charges frame', 'code': 'QA-CHG-F',
                                                                     'project_id': cls.project.id, 'budget_amount': 500000})
        cls.wbs.action_release()
        Account = cls.env['account.account']
        accounts = [Command.set(cls.company.ids)]
        cls.cost = Account.create({'name': 'QA project plant cost', 'code': 'QCH901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.recovery = Account.create({'name': 'QA plant recovered', 'code': 'QCH902', 'account_type': 'expense', 'company_ids': accounts})
        cls.journal = cls.env['account.journal'].create({'name': 'QA plant charges', 'code': 'QCHJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        plan = cls.env['account.analytic.plan'].create({'name': 'QA departments'})
        cls.centre = cls.env['account.analytic.account'].create({'name': 'QA plant department', 'plan_id': plan.id,
                                                                 'company_id': cls.company.id})
        cls.company.jakh_plant_analytic_account_id = cls.centre
        cls.cranes = cls.env.ref('jakh_resources.equipment_type_mobile_cranes')
        cls.supplier = cls.env['res.partner'].create({'name': 'QA charges crane hire'})
        cls.crane, cls.crane_two, cls.hired = (cls.machine(name) for name in ('QA charged crane', 'QA charged crane two', 'QA charged hire'))
        cls.hired.jakh_resource_ids.write({'ownership': 'hired_in', 'owner_partner_id': cls.supplier.id})
        cls.Charges = cls.env['jakh.resource.charge']
        cls.Hours = cls.env['jakh.equipment.diary.hours']
        cls.Entry = cls.env['jakh.project.control.entry']

    @classmethod
    def machine(cls, name):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': cls.cranes.id, 'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({
            'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-CHG-' + name.upper().replace(' ', '-'),
            'cost_journal_id': cls.journal.id, 'expense_account_id': cls.cost.id, 'clearing_account_id': cls.recovery.id})
        return equipment

    def card(self, **values):
        rate = self.env['jakh.equipment.rate'].with_user(self.finance).create({'basis': 'day', 'unit_rate': 1000, 'date_from': date(2026, 8, 1),
                                                                                **values})
        rate.action_submit()
        rate.with_user(self.controller).action_approve()
        return rate

    def book(self, equipment, start, end):
        booking = self.env['jakh.resource.assignment'].with_user(self.pm).create({
            'name': 'QA hire ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': self.project.id,
            'wbs_id': self.wbs.id, 'start_at': start, 'end_at': end, 'site_reference': 'QA plot'})
        booking.action_approve()
        return booking

    def prepare(self, user=None):
        return self.Charges.with_user(user or self.plant).action_jakh_prepare_charges()

    def diary(self, day, worked, idle=0.0, cause=False, claim=None, approve=True, equipment=None):
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': self.project.id, 'date': day, 'work_done': 'QA lifting steel',
            'manpower_line_ids': [Command.create({'trade': 'Riggers', 'count': 2})],
            'equipment_line_ids': [Command.create({'equipment_id': (equipment or self.crane).id, 'hours': worked, 'idle_hours': idle,
                                                   'idle_cause': cause, 'claim_id': claim.id if claim else False})]})
        diary.with_user(self.engineer).action_submit()
        if approve:
            diary.with_user(self.pm).action_approve()
        return diary

    def test_a_45_day_booking_at_a_monthly_rate_gives_two_charges(self):
        self.card(category_id=self.cranes.id, basis='month', unit_rate=31000)
        booking = self.book(self.crane, dubai(date(2026, 9, 16)), dubai(date(2026, 10, 31)))
        self.assertEqual((booking.rate_basis, booking.planned_quantity), ('month', 1.4677))
        # The monthly run (and the plant team's button) charges the months that have ended, except the final one.
        self.prepare()
        charge = booking.charge_ids
        self.assertEqual((len(charge), charge.period_start, charge.period_end, charge.quantity, charge.amount),
                         (1, date(2026, 9, 16), date(2026, 9, 30), 0.5, 15500))
        self.assertEqual((charge.state, charge.prepared_by, charge.cost_type, charge.cost_source, charge.equipment_id, charge.quantity_source),
                         ('prepared', self.plant, 'equipment', 'internal_hire', self.crane, 'period'))
        feed = charge.feed_id
        self.assertEqual((feed.external_id, feed.state, feed.work_date, feed.amount, feed.offset_account_id),
                         ('charge:%s' % charge.id, 'submitted', date(2026, 9, 30), 15500, self.recovery))
        events = self.env['jakh.audit.event'].search([('resource_model', '=', charge._name), ('resource_id', '=', charge.id),
                                                      ('operation', '=', 'resource_charge.prepared')])
        self.assertEqual(events.actor_id, self.plant)
        # The plant team sees quantities, never amounts (decision 2), and prepares without new rights (decision 3).
        visible = self.Charges.with_user(self.plant).fields_get()
        self.assertIn('quantity', visible)
        self.assertFalse({'amount', 'unit_rate', 'standby_rate', 'feed_id'} & set(visible))
        self.assertEqual(charge.with_user(self.plant).quantity, 0.5)
        for user in (self.plant, self.pm, self.director):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                charge.with_user(user).write({'quantity': 1})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.prepare(self.engineer)
        # Running it again adds nothing.
        self.prepare(self.pm)
        self.assertEqual(booking.charge_ids, charge)
        # Completing the booking charges its final month; its actual cost is the sum of its charges.
        booking.with_user(self.pm).write({'completion_reference': 'QA crane returned to the yard'})
        booking.with_user(self.pm).action_prepare_actual()
        charges = booking.charge_ids.sorted('period_start')
        self.assertEqual([(row.period_start, row.period_end, row.quantity, row.amount) for row in charges],
                         [(date(2026, 9, 16), date(2026, 9, 30), 0.5, 15500), (date(2026, 10, 1), date(2026, 10, 30), 0.9677, 29998.7)])
        self.assertEqual((booking.state, booking.actual_cost, booking.actual_feed_id), ('completed', 45498.7, charges[1].feed_id))
        # Finance accepts each charge: the facts name the machine and come from internal hire; the recovery
        # reduces plant cost on the plant cost centre (critique 27).
        charges.feed_id.with_user(self.finance).action_accept()
        self.env.invalidate_all()
        self.assertEqual(set(charges.mapped('state')), {'accepted'})
        facts = self.Entry.search([('source_model', '=', 'jakh.project.actual.feed'), ('source_id', 'in', charges.feed_id.ids)])
        self.assertEqual((len(facts), sum(facts.mapped('amount')), set(facts.mapped('entry_type'))), (2, 45498.7, {'actual_cost'}))
        self.assertEqual((facts.equipment_id, set(facts.mapped('cost_source')), set(facts.mapped('cost_type'))),
                         (self.crane, {'internal_hire'}, {'equipment'}))
        move = charges[0].sudo().feed_id.account_move_id
        credit = move.line_ids.filtered(lambda line: line.credit)
        debit = move.line_ids.filtered(lambda line: line.debit)
        self.assertEqual((credit.account_id, credit.account_id.account_type, credit.analytic_distribution, credit.credit),
                         (self.recovery, 'expense', {str(self.centre.id): 100}, 15500))
        self.assertEqual((debit.account_id, move.date), (self.cost, date(2026, 9, 30)))
        # Completed, it stays completed: preparing again opens its charges.
        booking.with_user(self.pm).action_prepare_actual()
        self.prepare()
        self.assertEqual(len(booking.charge_ids), 2)

    def test_hourly_machines_charge_approved_diary_hours_and_confirmed_standby(self):
        self.card(resource_id=self.crane.jakh_resource_ids.id, basis='hour', unit_rate=200, standby_rate=50)
        booking = self.book(self.crane, dubai(date(2026, 9, 7)), dubai(date(2026, 10, 10)))
        self.env['jakh.equipment.meter.reading'].create({'equipment_id': self.crane.id, 'hours': 1000, 'date': date(2026, 9, 1)})
        claim = self.env['jakh.claim'].with_user(self.pm).create({'title': 'QA access withheld by the client', 'project_id': self.project.id})
        no_work = self.diary(date(2026, 9, 7), 6, 2, 'no_work')
        standby = self.diary(date(2026, 9, 8), 4, 3, 'client', claim)
        unclaimed = self.diary(date(2026, 9, 9), 5, 2, 'client')
        waiting = self.diary(date(2026, 9, 10), 8, approve=False)
        line = no_work.equipment_line_ids
        self.assertEqual((line.with_user(self.pm).assignment_id, line.name, line.standby_hours), (booking, self.crane.name, 0))
        self.assertEqual(standby.equipment_line_ids.standby_hours, 3)
        # Approved diaries move the hour meter (critique 25); the submitted one does not yet.
        self.assertEqual(self.crane.jakh_meter_hours, 1015)
        # Engineers do not read bookings; a line naming a machine is for that one unit and says why it stood idle.
        self.assertNotIn('assignment_id', self.env['jakh.site.diary.equipment'].with_user(self.engineer).fields_get())
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.diary(date(2026, 9, 11), 4, 2)
        # The plant team confirms causes from the plant hours (decision 3: it does not read site diaries).
        rows = self.Hours.with_user(self.plant).search([('assignment_id', '=', booking.id), ('cause_status', '=', 'to_confirm')])
        self.assertEqual(len(rows), 3)
        with self.assertRaises(AccessError), self.cr.savepoint():
            no_work.with_user(self.plant).read(['date'])
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.Hours.with_user(self.engineer).browse(line.id).action_confirm_cause()
        self.Hours.with_user(self.plant).browse((no_work | standby).equipment_line_ids.ids).action_confirm_cause()
        # Another cause than the site's needs its reason; client-caused standby without a claim gives the PM a to-do.
        Decide = self.env['jakh.diary.cause.change'].with_user(self.pm).with_context(jakh_diary_line_ids=unclaimed.equipment_line_ids.ids)
        with self.assertRaises(UserError), self.cr.savepoint():
            Decide.create({'idle_cause': 'waiting'}).action_apply()
        Decide.create({'idle_cause': 'client'}).action_apply()
        todo = unclaimed.activity_ids.filtered(lambda activity: activity.summary == 'Client-caused standby to claim')
        self.assertEqual(todo.user_id, self.pm)
        self.assertFalse(standby.activity_ids.filtered(lambda activity: activity.summary == 'Client-caused standby to claim'))
        self.assertEqual(standby.equipment_line_ids.cause_confirmed_by, self.plant)
        # One month charged: approved worked hours at the rate, confirmed standby at the standby rate, and
        # idle time for lack of work not at all (decision 7).
        self.prepare()
        charge = booking.charge_ids
        self.assertEqual((charge.quantity_source, charge.worked_hours, charge.quantity, charge.standby_quantity, charge.idle_hours, charge.amount),
                         ('diary', 15, 15, 5, 2, 3250))
        self.assertEqual(charge.with_user(self.pm).claim_ids, claim)
        self.env.invalidate_all()
        self.assertEqual(set(charge.with_user(self.plant).diary_hour_ids.mapped('charged')), {True})
        # Charged hours are frozen: the diary is the record of the day.
        with self.assertRaises(UserError), self.cr.savepoint():
            line.with_context(_jakh_diary_transition=True).write({'hours': 9})
        # A cause decided again is corrected at the next run, by a credit against the accepted charge (critique 34).
        charge.feed_id.with_user(self.finance).action_accept()
        self.env['jakh.diary.cause.change'].with_user(self.plant).with_context(jakh_diary_line_ids=unclaimed.equipment_line_ids.ids).create(
            {'idle_cause': 'no_work', 'note': 'QA the client showed the area was open'}).action_apply()
        self.prepare()
        credit = charge.correction_ids
        self.assertEqual((len(credit), credit.amount, credit.standby_quantity, credit.feed_id.effect, credit.feed_id.correction_of_id),
                         (1, -100, -2, 'credit', charge.feed_id))
        credit.feed_id.with_user(self.finance).action_accept()
        fact = self.Entry.search([('source_model', '=', 'jakh.project.actual.feed'), ('source_id', '=', credit.feed_id.id)])
        self.assertEqual((fact.amount, fact.equipment_id, fact.cost_source), (-100, self.crane, 'internal_hire'))
        # A diary approved late adds a further charge for its hours, and its hours to the meter.
        waiting.with_user(self.pm).action_approve()
        self.assertEqual(self.crane.jakh_meter_hours, 1023)
        self.prepare()
        supplement = charge.correction_ids - credit
        self.assertEqual((supplement.amount, supplement.worked_hours, supplement.feed_id.effect), (1600, 8, 'debit'))
        # Nothing changed since: nothing more is prepared, also once Finance accepted the supplement.
        supplement.feed_id.with_user(self.finance).action_accept()
        self.prepare()
        self.assertEqual(len(booking.charge_ids), 3)

    def test_a_charge_in_a_locked_period_posts_in_the_next_open_one(self):
        self.card(resource_id=self.crane_two.jakh_resource_ids.id)
        booking = self.book(self.crane_two, dubai(date(2026, 8, 24)), dubai(date(2026, 10, 10)))
        self.company.write({'fiscalyear_lock_date': date(2026, 8, 31)})
        self.prepare()
        august, september = booking.charge_ids.sorted('period_start')
        # Seven working days of August on the six-day site week, posted on the first open day.
        self.assertEqual((august.quantity, august.amount, august.posting_date, august.feed_id.work_date),
                         (7, 7000, date(2026, 9, 1), date(2026, 9, 1)))
        self.assertEqual((september.period_end, september.posting_date), (date(2026, 9, 30), date(2026, 9, 30)))
        august.feed_id.with_user(self.finance).action_accept()
        fact = self.Entry.search([('source_model', '=', 'jakh.project.actual.feed'), ('source_id', '=', august.feed_id.id)])
        self.assertEqual((august.feed_id.account_move_id.date, fact.date), (date(2026, 9, 1), date(2026, 9, 1)))
        # Locked after the charge was prepared: it moves to the next open day when Finance accepts it.
        self.company.write({'fiscalyear_lock_date': date(2026, 9, 30)})
        september.feed_id.with_user(self.finance).action_accept()
        self.assertEqual((september.posting_date, september.feed_id.work_date, september.feed_id.account_move_id.date),
                         (date(2026, 10, 1), date(2026, 10, 1), date(2026, 10, 1)))
        self.assertTrue(self.env['jakh.audit.event'].search_count([
            ('resource_model', '=', 'jakh.project.actual.feed'), ('resource_id', '=', september.feed_id.id),
            ('operation', '=', 'actual_feed.moved_to_open_period')]))

    def test_charged_bookings_complete_and_hired_units_take_no_typed_cost(self):
        self.card(resource_id=self.crane_two.jakh_resource_ids.id)
        booking = self.book(self.crane_two, dubai(date(2026, 8, 24)), dubai(date(2026, 10, 10)))
        hired = self.book(self.hired, dubai(date(2026, 8, 24)), dubai(date(2026, 10, 10)))
        # A hired-in unit is costed through its supplier's bill: nobody types its actual cost (critique 25).
        with self.assertRaises(UserError), self.cr.savepoint():
            hired.with_user(self.director).write({'actual_cost': 500, 'actual_cost_reason': 'QA agreed with the supplier'})
        with self.assertRaises(UserError), self.cr.savepoint():
            self.env['jakh.resource.cost.override'].with_user(self.finance).with_context(jakh_assignment_id=hired.id).create(
                {'actual_cost': 500, 'reason': 'QA agreed with the supplier'}).action_apply()
        self.prepare()
        # At a zero rate it is not charged; the company's crane is.
        self.assertFalse(hired.charge_ids)
        self.assertEqual(len(booking.charge_ids), 2)
        # A charged booking is completed, not cancelled, and Finance corrects its charges, not its typed cost.
        with self.assertRaises(UserError), self.cr.savepoint():
            booking.with_user(self.pm).action_cancel()
        with self.assertRaises(UserError), self.cr.savepoint():
            booking.with_user(self.director).write({'actual_cost': 1, 'actual_cost_reason': 'QA'})
        # Plant on an approved diary that names no booked machine is a data-quality exception (Z09).
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': self.project.id, 'date': fields.Date.today(), 'work_done': 'QA',
            'manpower_line_ids': [Command.create({'trade': 'Riggers'})],
            'equipment_line_ids': [Command.create({'name': 'QA unregistered compactor'})]})
        diary.action_submit()
        diary.with_user(self.pm).action_approve()
        issue = self.env['jakh.data.quality.issue'].with_user(self.finance).search([('kind', '=', 'diary_plant_unbooked'),
                                                                                   ('res_id', '=', diary.id)])
        self.assertEqual((issue.project_id, issue.res_model), (self.project, 'jakh.site.diary'))

    def test_charges_reach_the_plant_team_project_managers_and_finance(self):
        def menus(code):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
            wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
                'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
                'project_scope': 'company', 'name': 'qa.charges.menus.' + code, 'login': 'qa.charges.menus.' + code, 'designation': code,
                'lang': 'en_US', 'reason': 'Synthetic internal hire charge acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            loaded = self.env['ir.ui.menu'].with_user(wizard.target_user_id).load_menus(False)
            return {menu['xmlid'] for key, menu in loaded.items() if isinstance(key, int)}
        charges, hours = 'jakh_resources.menu_resource_charges', 'jakh_resources.menu_diary_plant_hours'
        self.assertEqual(self.env.ref(charges).parent_id.parent_id, self.env.ref('jakh_operations.menu_area_plant'))
        for code, expected in (('plant_manager', {charges, hours}), ('project_manager', {charges, hours}),
                               ('project_accountant', {charges}), ('planner', {hours}), ('director', {charges, hours}),
                               ('auditor', {charges, hours})):
            with self.subTest(designation=code):
                self.assertLessEqual(expected, menus(code))
        self.assertFalse({charges, hours} & menus('site_engineer'))

    def test_where_is_reads_idle_from_approved_diaries(self):
        now = fields.Datetime.now().replace(microsecond=0)
        self.book(self.crane_two, now - timedelta(days=20), now + timedelta(days=20))
        Where = self.env['jakh.equipment.whereabouts']
        status = lambda: Where.search([('equipment_id', '=', self.crane_two.id), ('headline', '=', True),
                                       ('project_withheld', '=', False)]).status
        self.assertEqual(status(), 'on_project')
        # Booked for more than 7 days and named on an approved diary of the last 7 days without hours worked.
        today = fields.Date.today()
        idle = self.diary(today - timedelta(days=2), 0, 8, 'no_work', equipment=self.crane_two)
        self.env.invalidate_all()
        self.assertEqual(status(), 'idle')
        # Hours worked on a later approved diary: on the project again, and the meter has moved.
        self.diary(today - timedelta(days=1), 6, equipment=self.crane_two)
        self.env.invalidate_all()
        self.assertEqual((status(), self.crane_two.jakh_meter_hours), ('on_project', 6))
        self.assertEqual(idle.equipment_line_ids.with_user(self.pm).assignment_id.resource_id.equipment_id, self.crane_two)
