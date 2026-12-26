"""Internal hire charges and site diaries that name their machines (31 October 2026, plan E3; owner
decisions 3, 6 and 7; critique 25, 27, 34, 35 and 36). Fresh synthetic database only: a booking is
charged month by month, the final month on completion; hourly machines charge approved diary hours and
confirmed standby, never idle time for lack of work; client-caused standby is linked to its claim or
gives the project manager a to-do; facts name the machine and come from internal hire; the recovery
reduces plant cost on the plant cost centre; meters move with approved diaries; a charge in a locked
period posts in the next open one; later changes are corrections; and the plant team prepares charges
and confirms causes without new rights, seeing quantities only.

Review fixes: Finance's cost set after a rejected charge is charged; each month of an hourly booking takes
its own evidence; Finance's reason stays with Finance; a booking completed before its diaries were
approved is charged when they are; diary lines follow the booking that holds their machine; read-only
users change nothing; Finance's corrections of a charge lower the booking's cost and commitment; a unit
returned early is not charged after its return; internal hire credits a recovery account; a machine is
on diaries at most 24 hours a day; what Finance rejects stays rejected; the day count is frozen."""
import io
from datetime import date, datetime, time, timedelta
from zipfile import ZipFile

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.service.model import call_kw
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN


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

    def diary(self, day, worked, idle=0.0, cause=False, approve=True, equipment=None, project=None):
        diary = self.env['jakh.site.diary'].with_user(self.engineer).create({
            'project_id': (project or self.project).id, 'date': day, 'work_done': 'QA lifting steel',
            'manpower_line_ids': [Command.create({'trade': 'Riggers', 'count': 2})],
            'equipment_line_ids': [Command.create({'equipment_id': (equipment or self.crane).id, 'hours': worked, 'idle_hours': idle,
                                                   'idle_cause': cause})]})
        diary.with_user(self.engineer).action_submit()
        if approve:
            diary.with_user(self.pm).action_approve()
        return diary

    def committed(self, booking):
        booking.invalidate_recordset(['committed_cost'])
        return booking.committed_cost

    def commitment_quantity(self, booking):
        return sum(self.Entry.search([('source_model', '=', booking._name), ('source_id', '=', booking.id),
                                      ('entry_type', '=', 'commitment')]).mapped('quantity'))

    def net(self, booking):
        """What each month of a booking is charged now: its charges and corrections Finance did not reject."""
        totals = {}
        booking.invalidate_recordset(['charge_ids'])
        for charge in booking.charge_ids.filtered(lambda row: row.state != 'rejected'):
            totals[charge.period_start] = round(totals.get(charge.period_start, 0.0) + charge.amount, 2)
        return {start: amount for start, amount in totals.items() if amount}

    def feeds(self, charge):
        reference = 'charge:%s' % charge.id
        return self.env['jakh.project.actual.feed'].search_count(['|', ('external_id', '=', reference),
                                                                  ('external_id', '=like', reference + ':%')])

    def credit(self, feed, amount, reference):
        """Finance corrects an accepted feed by hand, as it is told to for a charged booking."""
        original = feed.sudo()
        correction = self.env['jakh.project.actual.feed'].with_user(self.finance).create({
            'name': 'QA credit ' + original.name, 'source_system': 'plant', 'actual_type': 'plant', 'cost_type': original.cost_type,
            'external_id': reference, 'source_reference': reference, 'project_id': original.project_id.id, 'wbs_id': original.wbs_id.id,
            'work_date': original.work_date, 'resource_reference': original.resource_reference, 'quantity': 1, 'amount': amount,
            'journal_id': original.journal_id.id, 'expense_account_id': original.expense_account_id.id,
            'offset_account_id': original.offset_account_id.id, 'effect': 'credit', 'correction_of_id': original.id,
            'correction_reason': 'QA hours charged twice'})
        correction.with_user(self.finance).action_submit()
        correction.with_user(self.finance).action_accept()
        return correction

    def read_only(self, login, groups):
        """A user set up through Users & Access with read-only business records."""
        user = new_test_user(self.env, login='qa.charges.' + login, groups=groups, company_id=self.company.id,
                             company_ids=[Command.set(self.company.ids)],
                             context={'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True})
        user.with_context(_jakh_access_apply=_APPLY_TOKEN).write({'jakh_access_managed': True, 'jakh_access_readonly': True})
        return user

    def test_a_45_day_booking_at_a_monthly_rate_gives_two_charges(self):
        self.card(category_id=self.cranes.id, basis='month', unit_rate=31000)
        booking = self.book(self.crane, dubai(date(2026, 9, 16)), dubai(date(2026, 10, 31)))
        self.assertEqual((booking.rate_basis, booking.planned_quantity), ('month', 1.4677))
        # The monthly run (and the plant team's button) charges the months that have ended, except the final one.
        call_kw(self.Charges.with_user(self.plant), 'action_jakh_prepare_charges', [[]], {})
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

    def test_the_month_end_pack_lists_the_months_plant_charges(self):
        """Plan R3: the month-end project pack has a sheet of the month's internal hire charges, with amounts for the
        pack's roles only; the plant team gains no right to prepare or read it."""
        self.card(category_id=self.cranes.id, basis='month', unit_rate=31000)
        self.book(self.crane, dubai(date(2026, 9, 16)), dubai(date(2026, 10, 31)))
        self.prepare()
        snapshot = self.env['jakh.cost.snapshot'].with_user(self.finance)._take(self.project, date(2026, 9, 30))
        snapshot.action_approve()
        sections = snapshot.with_user(self.pm)._jakh_pack_payload()['sections']
        plant = next(section for section in sections if section['title'] == ('رسوم التأجير الداخلي' if self.env.lang == 'ar_001' else 'Internal hire charges'))
        self.assertEqual([(row['equipment_id'], row['period_start'], row['quantity'], row['amount'], row['state']) for row in plant['rows']],
                         [(self.crane.name, date(2026, 9, 16), 0.5, 15500, ('بانتظار المالية' if self.env.lang == 'ar_001' else 'Waiting for Finance'))])
        # The total is what Finance accepted, the part in the project's actual cost: a charge still waiting is listed only.
        self.assertEqual((plant['total']['equipment_id'], plant['total']['amount']), (('مقبول من المالية' if self.env.lang == 'ar_001' else 'Accepted by Finance'), 0))
        self.Charges.search([('project_id', '=', self.project.id)]).feed_id.with_user(self.finance).action_accept()
        self.env.invalidate_all()
        plant = next(section for section in snapshot.with_user(self.pm)._jakh_pack_payload()['sections']
                     if section['title'] == ('رسوم التأجير الداخلي' if self.env.lang == 'ar_001' else 'Internal hire charges'))
        self.assertEqual(([row['state'] for row in plant['rows']], plant['total']['amount']), ([('مقبول' if self.env.lang == 'ar_001' else 'Accepted')], 15500))
        for user in (self.plant, self.engineer):
            with self.subTest(user=user.login), self.assertRaises(AccessError), self.cr.savepoint():
                snapshot.with_user(user).action_prepare_pack()
        snapshot.with_user(self.pm).action_prepare_pack()
        with ZipFile(io.BytesIO(bytes(snapshot.pack_xlsx_id.raw))) as archive:
            self.assertIn((
            'name="رسوم التأجير الداخلي"'
            if self.env.lang == 'ar_001' else
            'name="Internal hire charges"'), archive.read('xl/workbook.xml').decode())
            self.assertIn('QA charged crane', archive.read('xl/sharedStrings.xml').decode())

    def test_hourly_machines_charge_approved_diary_hours_and_confirmed_standby(self):
        self.card(resource_id=self.crane.jakh_resource_ids.id, basis='hour', unit_rate=200, standby_rate=50)
        booking = self.book(self.crane, dubai(date(2026, 9, 7)), dubai(date(2026, 10, 10)))
        self.env['jakh.equipment.meter.reading'].create({'equipment_id': self.crane.id, 'hours': 1000, 'date': date(2026, 9, 1)})
        claim = self.env['jakh.claim'].with_user(self.pm).create({'title': 'QA access withheld by the client', 'project_id': self.project.id})
        no_work = self.diary(date(2026, 9, 7), 6, 2, 'no_work')
        standby = self.diary(date(2026, 9, 8), 4, 3, 'client')
        unclaimed = self.diary(date(2026, 9, 9), 5, 2, 'client')
        waiting = self.diary(date(2026, 9, 10), 8, approve=False)
        line = no_work.equipment_line_ids
        self.assertEqual((line.with_user(self.pm).assignment_id, line.name, line.standby_hours), (booking, self.crane.name, 0))
        self.assertEqual(standby.equipment_line_ids.standby_hours, 3)
        # Approved diaries move the hour meter (critique 25); the submitted one does not yet.
        self.assertEqual(self.crane.jakh_meter_hours, 1015)
        # Engineers read neither bookings nor claims; a line naming a machine is for that one unit and says why it stood idle.
        engineer_fields = self.env['jakh.site.diary.equipment'].with_user(self.engineer).fields_get()
        self.assertFalse({'assignment_id', 'claim_id'} & set(engineer_fields))
        with self.assertRaises(AccessError), self.cr.savepoint():
            standby.equipment_line_ids.with_user(self.engineer).read(['claim_id'])
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.diary(date(2026, 9, 11), 4, 2)
        # The plant team confirms causes from the plant hours (decision 3: it does not read site diaries).
        rows = self.Hours.with_user(self.plant).search([('assignment_id', '=', booking.id), ('cause_status', '=', 'to_confirm')])
        self.assertEqual(len(rows), 3)
        with self.assertRaises(AccessError), self.cr.savepoint():
            no_work.with_user(self.plant).read(['date'])
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.Hours.with_user(self.engineer).browse(line.id).action_confirm_cause()
        # The project manager links the client's standby to its claim; the plant team confirms the causes.
        self.env['jakh.diary.cause.change'].with_user(self.pm).with_context(jakh_diary_line_ids=standby.equipment_line_ids.ids).create(
            {'idle_cause': 'client', 'claim_id': claim.id}).action_apply()
        self.Hours.with_user(self.plant).browse((no_work | standby).equipment_line_ids.ids).action_confirm_cause()
        # Another cause than the site's needs its reason; client-caused standby without a claim gives the PM a to-do.
        Decide = self.env['jakh.diary.cause.change'].with_user(self.pm).with_context(jakh_diary_line_ids=unclaimed.equipment_line_ids.ids)
        with self.assertRaises(UserError), self.cr.savepoint():
            Decide.create({'idle_cause': 'waiting'}).action_apply()
        Decide.create({'idle_cause': 'client'}).action_apply()
        todo = unclaimed.activity_ids.filtered(lambda activity: activity.summary == (
            'انتظار بسبب العميل للمطالبة به'
            if self.env.lang == 'ar_001' else
            'Client-caused standby to claim'))
        self.assertEqual(todo.user_id, self.pm)
        self.assertFalse(standby.activity_ids.filtered(lambda activity: activity.summary == (
            'انتظار بسبب العميل للمطالبة به'
            if self.env.lang == 'ar_001' else
            'Client-caused standby to claim')))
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
        # A cause decided again is corrected at the next run, by a credit against the accepted charge (critique 34),
        # reported where the charge was even when the machine's category now says otherwise.
        charge.feed_id.with_user(self.finance).action_accept()
        self.cranes.write({'jakh_cost_type': 'preliminaries'})
        self.env['jakh.diary.cause.change'].with_user(self.plant).with_context(jakh_diary_line_ids=unclaimed.equipment_line_ids.ids).create(
            {'idle_cause': 'no_work', 'note': 'QA the client showed the area was open'}).action_apply()
        self.prepare()
        credit = charge.correction_ids
        self.assertEqual((len(credit), credit.amount, credit.standby_quantity, credit.feed_id.effect, credit.feed_id.correction_of_id),
                         (1, -100, -2, 'credit', charge.feed_id))
        self.assertEqual((credit.cost_type, credit.feed_id.cost_type, credit.cost_source), ('equipment', 'equipment', 'internal_hire'))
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

    def test_another_company_holiday_never_reprices_a_booking(self):
        self.card(resource_id=self.crane_two.jakh_resource_ids.id)
        start, end = dubai(date(2026, 9, 15)), dubai(date(2026, 9, 16))
        booking = self.book(self.crane_two, start, end)
        self.assertEqual(booking._jakh_period_quantity(start, end, 'day'), 1)
        other = self.env['res.company'].create({'name': 'QA independent calendar'})
        leave = {'name': 'QA holiday', 'calendar_id': False, 'resource_id': False,
                 'date_from': start, 'date_to': end - timedelta(seconds=1)}
        leaves = self.env['resource.calendar.leaves']
        leaves.with_company(other).create(dict(leave, company_id=other.id))
        self.assertEqual(booking._jakh_period_quantity(start, end, 'day'), 1)
        leaves.with_company(self.company).create(dict(leave, company_id=self.company.id))
        self.assertEqual(booking._jakh_period_quantity(start, end, 'day'), 0)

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
        # A diary of those days still waiting for approval: the approved ones alone do not decide.
        later = self.diary(today - timedelta(days=1), 6, equipment=self.crane_two, approve=False)
        self.env.invalidate_all()
        self.assertEqual(status(), 'on_project')
        # Hours worked on it once approved: on the project, and the meter has moved.
        later.with_user(self.pm).action_approve()
        self.env.invalidate_all()
        self.assertEqual((status(), self.crane_two.jakh_meter_hours), ('on_project', 6))
        self.assertEqual(idle.equipment_line_ids.with_user(self.pm).assignment_id.resource_id.equipment_id, self.crane_two)

    # Review fixes.

    def test_finance_cost_set_after_a_rejected_charge_is_charged_at_completion(self):
        self.card(category_id=self.cranes.id, basis='month', unit_rate=31000)
        booking = self.book(self.crane, dubai(date(2026, 9, 16)), dubai(date(2026, 10, 31)))
        self.prepare()
        september = booking.charge_ids
        september.feed_id.with_user(self.finance).action_reject()
        # With its only charge rejected, Finance sets the booking's cost with its reason; runs leave it to completion.
        self.env['jakh.resource.cost.override'].with_user(self.finance).with_context(jakh_assignment_id=booking.id).create(
            {'actual_cost': 40000, 'reason': 'QA agreed lump sum AED 40,000 with the lessor'}).action_apply()
        self.prepare()
        self.assertEqual(booking.charge_ids, september)
        booking.with_user(self.pm).write({'completion_reference': 'QA crane returned to the yard'})
        booking.with_user(self.pm).action_prepare_actual()
        # The rejected charge carries Finance's amount for the whole booking, and the booking keeps that cost.
        charge = booking.charge_ids
        self.assertEqual(charge, september)
        self.assertEqual((charge.state, charge.amount, charge.amount_by_finance, charge.period_start, charge.period_end, self.feeds(charge)),
                         ('prepared', 40000, True, date(2026, 9, 16), date(2026, 10, 30), 2))
        self.assertEqual((booking.state, booking.actual_cost, booking.actual_feed_id, self.committed(booking)),
                         ('completed', 40000, charge.feed_id, 40000))
        # Finance's reason stays with Finance: the plant team reads the charge, never the reason (decision 2).
        self.assertEqual(charge.with_user(self.plant).read(['reason'])[0]['reason'], (
            'تكلفة فعلية حددتها المالية'
            if self.env.lang == 'ar_001' else
            'Actual cost set by Finance'))
        charge.feed_id.with_user(self.finance).action_accept()
        fact = self.Entry.search([('source_model', '=', 'jakh.project.actual.feed'), ('source_id', '=', charge.feed_id.id)])
        self.assertEqual((fact.amount, fact.equipment_id), (40000, self.crane))

    def test_hourly_months_take_their_own_evidence_across_the_diary_cut_over(self):
        self.card(resource_id=self.crane.jakh_resource_ids.id, basis='hour', unit_rate=200)
        self.env['jakh.equipment.meter.reading'].create({'equipment_id': self.crane.id, 'hours': 1000, 'date': date(2026, 7, 1)})
        booking = self.book(self.crane, dubai(date(2026, 8, 3)), dubai(date(2026, 10, 10)))
        # The site names the machine only from October: August and September have no diary hours.
        self.diary(date(2026, 10, 1), 8)
        self.diary(date(2026, 10, 2), 6)
        self.assertEqual(self.crane.jakh_meter_hours, 1014)
        self.prepare()
        self.assertFalse(booking.charge_ids)
        booking.with_user(self.pm).write({'completion_reference': 'QA crane log August to October'})
        with self.assertRaisesRegex(UserError, ('الساعات الفعلية' if self.env.lang == 'ar_001' else 'actual hours')), self.cr.savepoint():
            booking.with_user(self.pm).action_prepare_actual()
        # The actual hours entered are the booking's: less the diary hours, on the last month no diary covers.
        booking.with_user(self.pm).write({'actual_hours': 300})
        booking.with_user(self.pm).action_prepare_actual()
        self.assertEqual([(row.period_start, row.quantity_source, row.quantity, row.amount) for row in booking.charge_ids.sorted('period_start')],
                         [(date(2026, 9, 1), 'booking', 286, 57200), (date(2026, 10, 1), 'diary', 14, 2800)])
        self.assertEqual((booking.actual_cost, self.committed(booking), self.commitment_quantity(booking)), (60000, 60000, 300))
        # The meter adds the hours the diaries did not.
        self.assertEqual(self.crane.jakh_meter_hours, 1300)
        booking.charge_ids.feed_id.with_user(self.finance).action_accept()
        # A diary approved late for the month the actual hours were charged on changes nothing: they counted it.
        # (The run is called directly: the monthly run looks at completed bookings for three months after they end.)
        self.diary(date(2026, 9, 15), 10)
        booking._jakh_prepare_charges(final=True)
        self.assertEqual(len(booking.charge_ids), 2)
        # One for a month nothing was charged on is charged, and taken off the actual hours' month.
        self.diary(date(2026, 8, 20), 9)
        booking._jakh_prepare_charges(final=True)
        self.assertEqual(self.net(booking), {date(2026, 8, 3): 1800, date(2026, 9, 1): 55400, date(2026, 10, 1): 2800})
        self.assertEqual((booking.actual_cost, self.crane.jakh_meter_hours), (60000, 1300))
        # Finance corrects a charge through its feed: the booking's cost and commitment follow, in the hours charged.
        october = booking.charge_ids.filtered(lambda row: row.period_start == date(2026, 10, 1) and not row.correction_of_id)
        self.credit(october.feed_id, 1000, 'QA-CHG-CREDIT-OCT')
        self.assertEqual((booking.actual_cost, self.committed(booking), self.commitment_quantity(booking)), (59000, 59000, 300))

    def test_a_booking_completed_before_its_diaries_were_approved_is_charged_when_they_are(self):
        self.card(resource_id=self.crane_two.jakh_resource_ids.id, basis='hour', unit_rate=200)
        first = fields.Date.today().replace(day=1) - relativedelta(months=1)
        booking = self.book(self.crane_two, dubai(first), dubai(first + timedelta(days=10)))
        self.diary(first, 0, 8, 'no_work', equipment=self.crane_two)
        waiting = self.diary(first + timedelta(days=1), 10, equipment=self.crane_two, approve=False)
        booking.with_user(self.pm).write({'completion_reference': 'QA crane back early in the month'})
        booking.with_user(self.pm).action_prepare_actual()
        self.assertEqual((booking.state, booking.charge_ids, booking.actual_cost), ('completed', self.Charges, 0))
        waiting.with_user(self.pm).action_approve()
        self.prepare()
        self.assertEqual((booking.charge_ids.worked_hours, booking.charge_ids.amount, booking.actual_cost), (10, 2000, 2000))
        # A booking that ended more than three months ago is left to Finance.
        old = self.book(self.crane_two, dubai(date(2026, 6, 1)), dubai(date(2026, 6, 10)))
        self.diary(date(2026, 6, 2), 0, 8, 'no_work', equipment=self.crane_two)
        late = self.diary(date(2026, 6, 3), 6, equipment=self.crane_two, approve=False)
        old.with_user(self.pm).write({'completion_reference': 'QA June crane log'})
        old.with_user(self.pm).action_prepare_actual()
        late.with_user(self.pm).action_approve()
        self.prepare()
        self.assertFalse(old.charge_ids)

    def test_diary_lines_follow_the_booking_that_holds_their_machine(self):
        self.card(resource_id=self.crane.jakh_resource_ids.id, basis='hour', unit_rate=200)
        first = self.book(self.crane, dubai(date(2026, 9, 1)), dubai(date(2026, 10, 5)))
        diary = self.diary(date(2026, 9, 2), 8, approve=False)
        line = diary.equipment_line_ids.sudo()
        self.assertEqual(line.assignment_id, first)
        # Cancelled and replaced (approved bookings cannot change): the line follows the replacement.
        first.with_user(self.pm).action_cancel()
        self.assertFalse(line.assignment_id)
        second = self.book(self.crane, dubai(date(2026, 9, 1)), dubai(date(2026, 10, 5)))
        self.assertEqual(line.assignment_id, second)
        diary.with_user(self.pm).action_approve()
        self.prepare()
        self.assertEqual((line.assignment_id, second.charge_ids.worked_hours, first.charge_ids), (second, 8, self.Charges))
        # A machine named on an approved diary before any booking held it is a data-quality exception until one does.
        today = fields.Date.today()
        lone = self.diary(today, 5, equipment=self.crane_two)
        Issues = self.env['jakh.data.quality.issue'].with_user(self.finance)
        unbooked = [('kind', '=', 'diary_plant_unbooked'), ('res_id', '=', lone.id)]
        self.assertTrue(Issues.search(unbooked))
        later = self.book(self.crane_two, dubai(today - timedelta(days=5)), dubai(today + timedelta(days=5)))
        self.assertEqual(lone.equipment_line_ids.sudo().assignment_id, later)
        self.assertFalse(Issues.search(unbooked))
        # Ending a booking early lets go of the lines after its end, which data quality lists again.
        later.with_user(self.pm)._jakh_return_early(dubai(today - timedelta(days=1)), 'QA crane moved to the villa site')
        self.assertFalse(lone.equipment_line_ids.sudo().assignment_id)
        self.assertTrue(Issues.search(unbooked))

    def test_read_only_users_neither_prepare_charges_nor_decide_causes(self):
        self.card(resource_id=self.crane.jakh_resource_ids.id, basis='hour', unit_rate=200, standby_rate=50)
        booking = self.book(self.crane, dubai(date(2026, 9, 7)), dubai(date(2026, 10, 10)))
        diary = self.diary(date(2026, 9, 8), 4, 3, 'client')
        plant, pm = self.read_only('readonly.plant', 'jakh_core.group_plant'), self.read_only('readonly.pm', 'jakh_core.group_project_manager')
        rows = self.Hours.browse(diary.equipment_line_ids.ids)
        for user in (plant, pm):
            with self.subTest(user=user.login):
                self.assertEqual(rows.with_user(user).read(['cause_status'])[0]['cause_status'], 'to_confirm')
                for action in (lambda: self.prepare(user), lambda: rows.with_user(user).action_confirm_cause(),
                               lambda: rows.with_user(user).action_change_cause(),
                               lambda: self.env['jakh.diary.cause.change'].with_user(user).with_context(
                                   jakh_diary_line_ids=rows.ids).create({'idle_cause': 'no_work', 'note': 'QA'}).action_apply()):
                    with self.assertRaises(AccessError), self.cr.savepoint():
                        action()
        with self.assertRaises(AccessError), self.cr.savepoint():
            booking.with_user(pm)._jakh_return_early(dubai(date(2026, 9, 20)), 'QA')
        self.assertFalse(booking.charge_ids or diary.equipment_line_ids.cause_confirmed_by)

    def test_a_unit_returned_early_is_not_charged_after_its_return(self):
        self.card(category_id=self.cranes.id, basis='month', unit_rate=3100)
        end = dubai(fields.Date.today() + timedelta(days=60))
        booking = self.book(self.crane, dubai(date(2026, 8, 1)), end)
        self.prepare()
        self.assertTrue(booking.charge_ids)
        booking.charge_ids.feed_id.with_user(self.finance).action_accept()
        # A charged booking is not cancelled, and approved bookings do not change their timing: the PM records the return.
        with self.assertRaises(UserError), self.cr.savepoint():
            booking.with_user(self.pm).action_cancel()
        action = booking.with_user(self.pm).action_jakh_return_early()
        Return = self.env['jakh.resource.early.return'].with_user(self.pm).with_context(action['context'])
        with self.assertRaises(UserError), self.cr.savepoint():
            Return.create({'returned_at': fields.Datetime.now() + timedelta(days=1), 'reason': 'QA not back yet'}).action_apply()
        Return.create({'returned_at': dubai(date(2026, 10, 16)), 'reason': 'QA crane back at the yard'}).action_apply()
        self.assertEqual(booking.end_at, dubai(date(2026, 10, 16)))
        self.assertTrue(self.env['jakh.audit.event'].search_count([('resource_model', '=', booking._name), ('resource_id', '=', booking.id),
                                                                   ('operation', '=', 'resource_allocation.closed_early')]))
        booking.with_user(self.pm).write({'completion_reference': 'QA crane returned on 16 October'})
        booking.with_user(self.pm).action_prepare_actual()
        # August and September whole, October to the 15th; nothing after the return, also for months charged before it was recorded.
        self.assertEqual(self.net(booking), {date(2026, 8, 1): 3100, date(2026, 9, 1): 3100, date(2026, 10, 1): 1500.09})
        self.assertEqual((booking.state, booking.actual_cost, self.committed(booking)), ('completed', 7700.09, 7700.09))

    def test_internal_hire_credits_a_recovery_account(self):
        Account = self.env['account.account']
        companies = [Command.set(self.company.ids)]
        accrual = Account.create({'name': 'QA plant accrual', 'code': 'QCH903', 'account_type': 'liability_current', 'company_ids': companies})
        recovered = Account.create({'name': 'QA crane hire recovered', 'code': 'QCH904', 'account_type': 'expense', 'company_ids': companies})
        excavator = self.env['maintenance.equipment'].create({'name': 'QA charged excavator', 'company_id': self.company.id,
                                                              'category_id': self.env.ref('jakh_resources.equipment_type_excavators').id})
        self.env['jakh.site.resource'].create({'name': excavator.name, 'kind': 'plant', 'equipment_id': excavator.id,
                                               'source_reference': 'QA-CHG-EXCAVATOR', 'cost_journal_id': self.journal.id,
                                               'expense_account_id': self.cost.id, 'clearing_account_id': accrual.id})
        self.crane.jakh_resource_ids.write({'clearing_account_id': accrual.id})
        self.cranes.with_user(self.finance).write({'jakh_recovery_account_id': recovered.id})
        self.card(resource_id=self.crane.jakh_resource_ids.id)
        self.card(resource_id=excavator.jakh_resource_ids.id)
        crane = self.book(self.crane, dubai(date(2026, 8, 24)), dubai(date(2026, 10, 10)))
        digger = self.book(excavator, dubai(date(2026, 8, 24)), dubai(date(2026, 10, 10)))
        # The register entry's clearing account is a balance-sheet accrual: the crane type's recovery account is credited.
        Issues = self.env['jakh.data.quality.issue'].with_user(self.finance)
        self.assertFalse(Issues.search([('kind', '=', 'plant_hire_no_recovery'), ('project_id', '=', self.project.id),
                                        ('res_id', '=', self.crane.jakh_resource_ids.id)]))
        self.prepare()
        feed = crane.charge_ids.sorted('period_start')[:1].feed_id
        self.assertEqual(feed.offset_account_id, recovered)
        feed.with_user(self.finance).action_accept()
        self.env.invalidate_all()
        credit = feed.sudo().account_move_id.line_ids.filtered('credit')
        self.assertEqual((credit.account_id, credit.analytic_distribution), (recovered, {str(self.centre.id): 100}))
        # Without any recovery account the charge credits the accrual, and Finance sees the booking in data quality.
        self.assertEqual(set(digger.charge_ids.feed_id.mapped('offset_account_id')), {accrual})
        issue = Issues.search([('kind', '=', 'plant_hire_no_recovery'), ('res_id', '=', excavator.jakh_resource_ids.id)])
        self.assertEqual((issue.project_id, issue.res_model, issue.reference), (self.project, 'jakh.site.resource', excavator.name))

    def test_a_machine_works_and_stands_idle_at_most_24_hours_a_day(self):
        Diary = self.env['jakh.site.diary'].with_user(self.engineer)
        line = lambda hours: Command.create({'equipment_id': self.crane.id, 'hours': hours})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Diary.create({'project_id': self.project.id, 'date': date(2026, 9, 14), 'work_done': 'QA',
                          'manpower_line_ids': [Command.create({'trade': 'Riggers'})], 'equipment_line_ids': [line(10), line(10), line(5)]})
        # Over every site diary of the day, on any project.
        villa = self.env['project.project'].with_user(self.director).create({
            'name': 'QA charges villa', 'company_id': self.company.id, 'privacy_visibility': 'employees', 'user_id': self.pm.id})
        self.diary(date(2026, 9, 14), 16, approve=False)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.diary(date(2026, 9, 14), 6, 4, 'weather', approve=False, project=villa)
        self.diary(date(2026, 9, 14), 6, 2, 'weather', approve=False, project=villa)

    def test_what_finance_rejects_stays_rejected_until_the_month_changes(self):
        self.card(resource_id=self.crane_two.jakh_resource_ids.id)
        booking = self.book(self.crane_two, dubai(date(2026, 8, 24)), dubai(date(2026, 10, 10)))
        self.prepare()
        august, september = booking.charge_ids.sorted('period_start')
        august.feed_id.with_user(self.finance).action_reject()
        self.prepare()
        self.assertEqual((august.state, self.feeds(august)), ('rejected', 1))
        # Finance or a Director prepares it again on purpose; the plant team does not.
        with self.assertRaises(AccessError), self.cr.savepoint():
            august.with_user(self.plant).action_jakh_prepare_again()
        august.with_user(self.finance).action_jakh_prepare_again()
        self.assertEqual((august.state, self.feeds(august)), ('prepared', 2))
        # A correction Finance rejects is not proposed again either, until the month changes again.
        september.feed_id.with_user(self.finance).action_accept()
        self.env['resource.calendar.leaves'].create({'name': 'QA public holiday', 'calendar_id': self.calendar.id, 'resource_id': False,
                                                     'date_from': dubai(date(2026, 9, 15)), 'date_to': dubai(date(2026, 9, 16)) - timedelta(seconds=1)})
        self.prepare()
        credit = september.correction_ids
        self.assertEqual((credit.amount, credit.quantity), (-1000, -1))
        credit.feed_id.with_user(self.finance).action_reject()
        self.prepare()
        self.assertEqual(september.correction_ids, credit)
        credit.with_user(self.finance).action_jakh_prepare_again()
        self.assertEqual((len(september.correction_ids), sum(september.correction_ids.filtered(lambda row: row.state != 'rejected').mapped('amount'))),
                         (2, -1000))

    def test_the_day_count_is_frozen_with_the_rate(self):
        self.card(category_id=self.cranes.id, basis='month', unit_rate=31000)
        self.card(resource_id=self.crane_two.jakh_resource_ids.id)
        monthly = self.book(self.crane, dubai(date(2026, 9, 1)), dubai(date(2026, 11, 1)))
        daily = self.book(self.crane_two, dubai(date(2026, 9, 1)), dubai(date(2026, 11, 1)))
        self.assertEqual((monthly.rate_month_count, monthly.rate_calendar_id, monthly.rate_tz), ('calendar', self.calendar, 'Asia/Dubai'))
        self.prepare()
        (monthly | daily).charge_ids.feed_id.with_user(self.finance).action_accept()
        self.assertEqual((monthly.charge_ids.quantity, daily.charge_ids.quantity), (1, 26))
        # The company counts 26-day months and moves to a five-day week: allocated bookings are not re-priced.
        week = self.env['resource.calendar'].create({
            'name': 'QA charges office week', 'company_id': self.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(5)]})
        self.company.write({'resource_calendar_id': week.id, 'jakh_plant_month_26_days': True})
        self.prepare()
        self.assertEqual((len(monthly.charge_ids), len(daily.charge_ids)), (1, 1))
        # A booking allocated now takes the new convention.
        later = self.book(self.crane_two, dubai(date(2026, 11, 2)), dubai(date(2026, 11, 9)))
        self.assertEqual((later.rate_month_count, later.rate_calendar_id), ('26_days', week))
