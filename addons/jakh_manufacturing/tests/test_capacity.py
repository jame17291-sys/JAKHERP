"""Shifts, stoppages, moved work and the weekly load."""
from datetime import UTC, datetime, timedelta
from freezegun import freeze_time
from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from .test_parts import PartCase


@tagged('post_install', '-at_install', 'jakh')
class TestCapacity(PartCase):

    def setUp(self):
        super().setUp()
        self.casting, self.crane = self.order.workorder_ids.workcenter_id.sorted('id')
        self.reason = self.env.ref('mrp.block_reason1')

    def shifts(self, centre, *hours):
        """Seven working days with the given shifts."""
        calendar = self.env['resource.calendar'].create(dict(name='Shifts', attendance_ids=[
            Command.clear(), *(Command.create(dict(dayofweek=str(day), hour_from=start, hour_to=end))
                               for day in range(7) for start, end in hours)]))
        centre.resource_calendar_id = calendar
        centre.resource_id.tz = 'Asia/Dubai'
        return calendar

    def stop(self, centre, days=2, user=None):
        return self.env['jakh.fabrication.stoppage'].with_user(user or self.operator).create(dict(
            workcenter_id=centre.id, loss_id=self.reason.id, note='Hydraulic hose burst',
            expected_end=fields.Datetime.now() + timedelta(days=days)))

    def work_hours(self, op):
        every, free = op.workcenter_id._working_intervals(
            *(fields.Datetime.context_timestamp(self.env.user, day) for day in (op.date_start, op.date_finished)))
        return sum((end - start).total_seconds() / 3600 for start, end, _record in free)

    def load(self, centre, user=None):
        action = self.env['jakh.fabrication.load'].with_user(user or self.manager).action_open()
        return self.env['jakh.fabrication.load'].with_user(user or self.manager).search(action['domain']).filtered(
            lambda row: row.workcenter_id == centre)

    def test_two_shifts_hold_twice_the_work(self):
        """Twenty hours of casting fill two shifts and continue on the next day. The night stays empty."""
        self.shifts(self.casting, (6, 14), (14, 22))
        cast = self.order.workorder_ids.filtered(lambda op: op.workcenter_id == self.casting)
        cast.duration_expected = 20 * 60
        self.assertAlmostEqual(self.load(self.casting)[0].waiting, 20, 1)
        self.release.action_schedule()
        self.assertAlmostEqual(self.work_hours(cast), 20, 1)
        self.assertGreaterEqual(cast.date_finished - cast.date_start, timedelta(hours=28))
        for moment in (cast.date_start, cast.date_finished):
            self.assertIn((moment + timedelta(hours=4)).hour, range(6, 23))
        rows = self.load(self.casting)
        self.assertEqual(len(rows), 8)
        self.assertAlmostEqual(rows[1].available, 112, 1)
        self.assertAlmostEqual(sum(rows.mapped('planned')), 20, 1)
        self.assertFalse(sum(rows.mapped('waiting')))
        self.assertFalse(any(rows.mapped('overbooked')))
        self.shifts(self.casting, (6, 14))
        self.assertAlmostEqual(self.load(self.casting)[1].available, 56, 1)

    def test_a_weekend_inside_an_operation_holds_no_hours(self):
        """Ten hours from Friday to Monday: the closed days between show nothing, overtime on a closed day shows in full."""
        calendar = self.shifts(self.casting, (8, 16))
        calendar.attendance_ids.filtered(lambda line: line.dayofweek in ('5', '6')).unlink()
        cast = self.order.workorder_ids.filtered(lambda op: op.workcenter_id == self.casting)
        friday = datetime(2030, 1, 4, 10, tzinfo=UTC)     # 14:00 in Dubai

        def planned(start, end, day):
            cast.with_context(bypass_duration_calculation=True).write({'date_start': start, 'date_finished': end})
            self.assertEqual((cast.date_start, cast.date_finished), (start, end))
            begin = datetime(2030, 1, day, tzinfo=UTC) - timedelta(hours=4)
            return tuple(round(hours, 1) for hours in self.casting._open_and_planned(cast, begin, begin + timedelta(days=1)))
        across = (friday.replace(tzinfo=None), datetime(2030, 1, 7, 12))
        self.assertEqual([planned(*across, day) for day in (4, 5, 6, 7)], [(8, 2), (0, 0), (0, 0), (8, 8)])
        self.assertEqual(planned(datetime(2030, 1, 5, 4), datetime(2030, 1, 5, 9), 5), (0, 5))

    def test_breakdown_moves_what_is_left(self):
        """A stopped centre ends its timers and starts nothing. The rest of the work moves, recorded hours do not."""
        for centre in (self.casting, self.crane):
            self.shifts(centre, (0, 24))
        self.supply(20, 10)
        cast, lift = self.order.workorder_ids.sorted('sequence')
        cast.duration_expected = 240
        self.release.action_schedule()
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        cast = cast.with_user(self.operator)
        cast.button_start()
        cast.time_ids.sudo().date_start = fields.Datetime.now() - timedelta(minutes=60)
        self.refuse(lambda: self.stop(self.casting, days=-1))
        self.refuse(lambda: self.stop(self.casting, user=self.receiver), AccessError) if not self.receiver.has_group(
            'mrp.group_mrp_user') else None
        stoppage = self.stop(self.casting)
        self.assertEqual(self.casting.working_state, 'blocked')
        self.assertFalse(cast.time_ids.filtered(lambda time: not time.date_end))
        self.assertAlmostEqual(cast.duration, 60, 0)
        self.refuse(lambda: self.stop(self.casting))
        self.refuse(cast.button_start)
        self.assertTrue(self.load(self.casting)[0].stopped)
        self.assertEqual(self.release.interrupted, 1)
        self.assertEqual(stoppage.with_user(self.manager).affected, self.release)
        for user in (self.operator, self.inspector):
            self.refuse(lambda user=user: stoppage.with_user(user).action_end(), AccessError)
        self.refuse(lambda: stoppage.with_user(self.operator).action_move(), AccessError)
        stoppage.with_user(self.manager).action_move()
        self.assertGreaterEqual(cast.date_start, stoppage.expected_end - timedelta(seconds=1))
        self.assertAlmostEqual(self.work_hours(cast), 3, 1)
        self.assertGreaterEqual(lift.date_start, cast.date_finished)
        self.assertAlmostEqual(cast.duration, 60, 0)
        self.assertEqual((self.release.interrupted, self.release.conflicts, self.release.blocked_starts), (0, 0, 0))
        self.refuse(stoppage.with_user(self.manager).action_move)
        # Repaired early. Odoo's own button and the record agree, and work can start again.
        self.casting.with_user(self.manager).unblock()
        self.assertTrue(stoppage.ended_on)
        self.assertEqual(self.casting.working_state, 'normal')
        self.refuse(stoppage.with_user(self.manager).action_end)
        self.refuse(lambda: stoppage.with_user(self.manager).write(dict(note='Edited')))
        self.refuse(stoppage.with_user(self.manager).unlink, AccessError)
        cast.button_start()
        self.assertEqual(cast.state, 'progress')

    def test_downtime_counts_its_own_hours(self):
        """A stoppage blocks the calendar of its centre. Its own hours still count as downtime, a night does not."""
        self.shifts(self.casting, (6, 14))
        with freeze_time('2026-12-16 06:00:00'):  # ten in the morning in Dubai
            stoppage = self.stop(self.casting)
        with freeze_time('2026-12-16 09:00:00'):
            stoppage.with_user(self.manager).action_end()
        self.assertAlmostEqual(stoppage.sudo().timer_id.duration, 180, 0)
        with freeze_time('2026-12-16 09:30:00'):
            longer = self.stop(self.casting)
        with freeze_time('2026-12-17 03:00:00'):  # half an hour left on the first day, one hour on the second
            longer.with_user(self.manager).action_end()
        self.assertAlmostEqual(longer.sudo().timer_id.duration, 90, 0)
        self.assertEqual(longer.sudo().leave_id.date_to, longer.ended_on)

    def test_longer_stoppage_moves_work_again(self):
        for centre in (self.casting, self.crane):
            self.shifts(centre, (0, 24))
        self.release.action_schedule()
        stoppage = self.stop(self.casting, days=1).with_user(self.manager)
        stoppage.action_move()
        first = self.order.workorder_ids.sorted('sequence')[0].date_start
        self.refuse(lambda: stoppage.write(dict(expected_end=fields.Datetime.now() - timedelta(days=1))))
        self.refuse(lambda: stoppage.with_user(self.operator).write(
            dict(expected_end=fields.Datetime.now() + timedelta(days=3))), AccessError)
        stoppage.expected_end = fields.Datetime.now() + timedelta(days=3)
        self.assertTrue(self.release.interrupted)
        self.release.action_reschedule()
        self.assertGreater(self.order.workorder_ids.sorted('sequence')[0].date_start, first + timedelta(days=1))

    def test_panels_follow_their_cages(self):
        """Sub-assemblies are planned first. When their bench stops, the panels behind them move too."""
        self.use(self.panel_with_cage(self.cage_bom()))
        for centre in (self.casting, self.crane, self.bench):
            self.shifts(centre, (0, 24))
        self.release.action_parts()
        self.release.action_schedule()
        tie = self.release.parts.production_id.workorder_ids
        cast = self.order.workorder_ids.sorted('sequence')[0]
        self.assertGreaterEqual(cast.date_start, tie.date_finished)
        self.stop(self.bench)
        self.release.action_reschedule()
        self.assertGreater(tie.date_start, fields.Datetime.now() + timedelta(days=1))
        self.assertGreaterEqual(cast.date_start, tie.date_finished)
        self.assertFalse(self.release.interrupted)

    def test_overbooked_week_is_visible(self):
        """Work booked by hand over other work shows as more hours than the week has."""
        self.shifts(self.casting, (8, 9))
        cast = self.order.workorder_ids.filtered(lambda op: op.workcenter_id == self.casting)
        cast.duration_expected = 5 * 60
        self.release.action_schedule()
        week = self.load(self.casting).filtered('planned')[-1]
        start = fields.Datetime.to_datetime(week.week) + timedelta(days=0, hours=4)
        self.env['mrp.production'].create(dict(product_id=self.panel.id, bom_id=self.next_bom('PC-X').id, product_qty=10))
        other = self.env['mrp.production'].search([], order='id desc', limit=1)
        other.action_confirm()
        extra = other.workorder_ids.filtered(lambda op: op.workcenter_id == self.casting)
        extra.write(dict(date_start=start, date_finished=start + timedelta(days=7), duration_expected=7 * 60))
        row = self.load(self.casting).filtered(lambda line: line.week == week.week)
        self.assertTrue(row.overbooked)
        self.assertGreater(row.load, 100)
        self.assertEqual(row.free, 0)

    def test_capacity_report_is_private(self):
        rows = self.load(self.casting)
        self.assertFalse(self.env[rows._name].with_user(self.approver).search([('id', 'in', rows.ids)]))
        for user in (self.operator, self.receiver):
            self.refuse(lambda user=user: self.load(self.casting, user), AccessError)
        self.refuse(lambda: self.env[rows._name].with_user(self.manager).create({}), AccessError)


@tagged('post_install', '-at_install', 'jakh')
class TestCapacityArabic(TestCapacity):
    language = 'ar_001'
    allow_inherited_tests_method = True
