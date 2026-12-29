"""The demonstration database's open dates stay current (demo walkthrough, 17 November 2026, finding 4)."""
import datetime
import json
from unittest.mock import patch

from odoo import fields
from odoo.tests import TransactionCase, tagged

from ..models.demo_calendar import PARAMETER, RECORDS, whole_weeks
from ..models.view_as import DEMONSTRATION_PARAMETER

ANCHOR = datetime.date(2026, 11, 10)


@tagged('post_install', '-at_install', 'jakh')
class TestDemoCalendar(TransactionCase):
    def setUp(self):
        super().setUp()
        self.parameters = self.env['ir.config_parameter'].sudo()
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        self.parameters.set_str(PARAMETER, '')
        self.parameters.set_str(RECORDS, '')
        self.Calendar = self.env['jakh.demo.calendar']
        Task = self.env['project.task'].with_context(mail_create_nolog=True)
        self.project = self.env['project.project'].with_context(mail_create_nolog=True).create({'name': 'Calendar project'})
        self.deadline = fields.Datetime.to_datetime('2026-11-12 10:00:00')
        self.open_task = Task.create({'name': 'Open task', 'project_id': self.project.id, 'date_deadline': self.deadline})
        self.done_task = Task.create({'name': 'Done task', 'project_id': self.project.id, 'date_deadline': self.deadline})
        self.done_task.state = '1_done'
        self.activity = self.env['mail.activity'].create({
            'res_model_id': self.env['ir.model']._get_id('project.project'), 'res_id': self.project.id,
            'activity_type_id': self.env.ref('mail.mail_activity_data_todo').id, 'summary': 'Calendar check',
            'date_deadline': datetime.date(2026, 11, 13), 'user_id': self.env.user.id})

    def moved(self, record, field_name, original, days):
        record.invalidate_recordset()
        self.assertEqual(record[field_name], original + datetime.timedelta(days=days))

    def test_whole_weeks_only(self):
        self.assertEqual([whole_weeks(ANCHOR, ANCHOR + datetime.timedelta(days=days)) for days in (-3, 0, 6, 7, 8, 13, 14, 30)],
                         [0, 0, 0, 7, 7, 7, 14, 28])

    def test_open_items_move_by_whole_weeks_and_keep_their_weekday(self):
        messages = self.env['mail.message'].search_count([('model', '=', 'project.task'), ('res_id', '=', self.open_task.id)])
        written = self.open_task.write_date
        result = self.Calendar._start(ANCHOR, today=ANCHOR + datetime.timedelta(days=10))
        self.assertEqual((result['rolled'], result['days'], result['anchor']), (True, 7, '2026-11-17'))
        self.moved(self.open_task, 'date_deadline', self.deadline, 7)
        self.assertEqual(self.open_task.date_deadline.weekday(), self.deadline.weekday())
        self.moved(self.done_task, 'date_deadline', self.deadline, 0)
        self.moved(self.activity, 'date_deadline', datetime.date(2026, 11, 13), 7)
        self.assertEqual(self.open_task.write_date, written, 'no write date: nobody changed the task')
        self.assertEqual(self.env['mail.message'].search_count([('model', '=', 'project.task'), ('res_id', '=', self.open_task.id)]),
                         messages, 'no tracking message')
        # Three days later: nothing yet; a week after the new anchor: one more week.
        self.assertEqual(self.Calendar._keep_current(today=datetime.date(2026, 11, 20))['rolled'], False)
        again = self.Calendar._keep_current(today=datetime.date(2026, 11, 24))
        self.assertEqual((again['days'], again['anchor']), (7, '2026-11-24'))
        self.moved(self.open_task, 'date_deadline', self.deadline, 14)
        state = json.loads(self.parameters.get_str(PARAMETER))
        self.assertEqual((state['rolled_days'], state['anchor']), (14, '2026-11-24'))
        with self.assertRaises(ValueError):
            self.Calendar._start(ANCHOR)

    def test_only_on_demonstration_databases(self):
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        self.parameters.set_str(PARAMETER, json.dumps({'anchor': str(ANCHOR)}))
        self.assertEqual(self.Calendar._keep_current(today=ANCHOR + datetime.timedelta(days=21))['rolled'], False)
        self.moved(self.open_task, 'date_deadline', self.deadline, 0)

    def test_the_nightly_reset_brings_the_golden_copy_up_to_date(self):
        self.parameters.set_str(PARAMETER, json.dumps({'anchor': str(self.Calendar._today() - datetime.timedelta(days=15))}))
        state = json.loads(json.dumps(self.env['jakh.demo.reset']._export_state()))
        result = self.env['jakh.demo.reset']._apply_state(state)
        self.assertEqual(result['unmatched'], [])
        self.assertEqual((result['calendar']['rolled'], result['calendar']['days']), (True, 14))
        self.moved(self.open_task, 'date_deadline', self.deadline, 14)

    def test_a_failure_never_stops_the_reset(self):
        self.parameters.set_str(PARAMETER, json.dumps({'anchor': str(ANCHOR)}))
        with patch.object(type(self.Calendar), '_move', side_effect=RuntimeError('broken')):
            result = self.Calendar._after_restore()
        self.assertEqual(result, {'rolled': False, 'error': 'RuntimeError'})
        self.moved(self.open_task, 'date_deadline', self.deadline, 0)
        self.assertEqual(json.loads(self.parameters.get_str(PARAMETER))['anchor'], str(ANCHOR), 'the anchor did not move either')

    def test_registered_records_move_and_others_of_their_model_stay(self):
        """R44: the demonstration delegation is registered by ID; its two dates move together, an administrator's
        own delegation never moves."""
        Delegation = self.env['jakh.approval.delegation'].with_context(mail_create_nolog=True)
        stand_in = self.env['res.users'].create({'name': 'Calendar stand-in', 'login': 'calendar.stand.in'})
        first, last = datetime.date(2026, 11, 8), datetime.date(2026, 11, 22)
        demo = Delegation.create({'user_id': self.env.user.id, 'delegate_id': stand_in.id, 'date_from': first, 'date_to': last})
        own = Delegation.create({'user_id': self.env.user.id, 'delegate_id': stand_in.id, 'date_from': first, 'date_to': last})
        registered = self.Calendar._register_records(demo, ['date_from', 'date_to'])
        self.assertEqual(registered, {'jakh.approval.delegation': {'fields': ['date_from', 'date_to'], 'ids': [demo.id]}})
        self.assertEqual(self.Calendar._register_records(demo, ['date_to']), registered, 'registering again changes nothing')
        result = self.Calendar._start(ANCHOR, today=ANCHOR + datetime.timedelta(days=10))
        self.assertEqual(result['records']['jakh.approval.delegation.date_from'], 1)
        self.moved(demo, 'date_from', first, 7)
        self.moved(demo, 'date_to', last, 7)
        self.moved(own, 'date_from', first, 0)
        self.moved(own, 'date_to', last, 0)
        demo.unlink()
        self.assertFalse(self.Calendar._keep_current(today=datetime.date(2026, 11, 24))['records'].get('jakh.approval.delegation.date_from'),
                         'a registered record that no longer exists is skipped')

    def test_quality_dates_move_and_both_rules_of_one_date_count(self):
        """A date may have more than one rule (a strength test of a closed unit still looks ahead)."""
        if 'jakh.quality.gauge' not in self.env:
            self.skipTest('Operations is not installed')
        gauge = self.env['jakh.quality.gauge'].create({'name': 'Tape', 'serial': 'CAL-1', 'calibrated_on': '2026-10-01', 'valid_until': '2026-11-20'})
        rules = (('project.task', 'date_deadline', [('id', '=', self.open_task.id)]), ('project.task', 'date_deadline', [('id', '=', self.done_task.id)]),
                 ('jakh.quality.gauge', 'valid_until', []))
        with patch('odoo.addons.jakh_branding.models.demo_calendar.OPEN_DATES', rules):
            self.assertEqual(self.Calendar._open_items()[('project.task', 'date_deadline')], self.open_task | self.done_task)
            self.Calendar._start(ANCHOR, today=ANCHOR + datetime.timedelta(days=10))
        self.moved(gauge, 'valid_until', datetime.date(2026, 11, 20), 7)
