"""Participants' side: state, consent, announcement and observation, and the notice they read."""
import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.tools.misc import mute_logger

from .common import CONTEXT, RecordingCase

CONSENT = '/jakh/meeting/recording/consent'


@tagged('post_install', '-at_install', 'jakh')
class TestRecordingConsent(RecordingCase):

    def setUp(self):
        super().setUp()
        self.call = self.join(self.organiser, self.participant, self.guest)
        self.version = self.env.ref('jakh_meeting.recording_notice').approved_version_id

    def answer(self, person, decision, version=None):
        return self.rpc_as(person, CONSENT, {'channel_id': self.channel.id, 'decision': decision,
                                             'notice_version_id': (version or self.version).id})

    def consents(self):
        return self.env['jakh.meeting.recording.consent'].sudo().search([('call_history_id', '=', self.call.id)])

    def test_state_gives_the_notice_in_the_callers_language(self):
        state = self.rpc_as(self.organiser, '/jakh/meeting/recording/state', {'channel_id': self.channel.id})
        self.assertEqual(state['call_history_id'], self.call.id)
        self.assertTrue(state['enabled'])
        self.assertFalse(state['decision'])
        self.assertEqual(state['notice']['version_id'], self.version.id)
        self.assertEqual(state['notice']['text'], self.version.text_ar, 'Arabic for an Arabic-speaking user')
        self.assertEqual(state['retention_days'], 90)
        guest_state = self.rpc_as(self.guest, '/jakh/meeting/recording/state', {'channel_id': self.channel.id})
        self.assertEqual(guest_state['notice']['text'], self.version.text_en)

    @mute_logger('odoo.http')
    def test_only_participants_in_the_call_answer_the_current_notice(self):
        outsider = new_test_user(self.env, login='qa.rec.outsider', groups='base.group_user', context=CONTEXT)
        for person in (outsider, self.absent):
            with self.subTest(person=person.login), self.assertRaises(Exception):
                self.answer(person, 'agreed')
        notice = self.env.ref('jakh_meeting.recording_notice')
        notice.with_user(self.admin).write({'text_en': notice.text_en + '\n\nQA revision.'})
        notice.with_user(self.second_admin).action_approve()
        with self.assertRaises(Exception):
            self.answer(self.participant, 'agreed', version=self.version)
        self.assertFalse(self.consents())
        self.assertEqual(self.answer(self.participant, 'agreed', version=notice.approved_version_id)['decision'],
                         'agreed')

    def test_answers_are_kept_once_and_cannot_be_changed(self):
        self.assertEqual(self.answer(self.participant, 'agreed')['decision'], 'agreed')
        self.answer(self.participant, 'agreed')
        self.answer(self.guest, 'declined')
        consents = self.consents()
        self.assertEqual(len(consents), 2, 'An unchanged answer is not repeated')
        guest = consents.filtered('guest_id')
        self.assertEqual((guest.guest_id, guest.partner_id.id, guest.decision), (self.guest, False, 'declined'))
        participant = consents - guest
        self.assertEqual((participant.user_id, participant.notice_version_id), (self.participant, self.version))
        self.assertEqual((participant.company_id, participant.project_id), (self.company, self.project))
        self.answer(self.participant, 'declined')
        self.assertEqual(len(self.consents()), 3, 'A changed answer is appended')
        for env in (self.env(user=self.admin), self.env(su=True)):
            rows = self.consents().with_env(env)
            with self.assertRaises(AccessError):
                rows.write({'decision': 'agreed'})
            with self.assertRaises(AccessError):
                rows.unlink()
            with self.assertRaises(AccessError):
                env['jakh.meeting.recording.consent'].create({
                    'call_history_id': self.call.id, 'channel_id': self.channel.id,
                    'partner_id': self.absent.partner_id.id, 'decision': 'agreed',
                    'decided_at': self.call.start_dt, 'notice_version_id': self.version.id})
        own = self.env['jakh.meeting.recording.consent'].with_user(self.participant).search([])
        self.assertEqual(own, self.consents().filtered(lambda row: row.user_id == self.participant))
        self.assertFalse(self.env['jakh.meeting.recording.consent'].with_user(self.latecomer).search([]))

    @mute_logger('odoo.http')
    def test_demonstration_users_neither_record_nor_consent(self):
        demo = new_test_user(self.env, login='qa.rec.demo.user', groups='base.group_user', context=CONTEXT)
        demo.sudo().jakh_view_as_demo = True
        self.channel._add_members(users=demo)
        self.join(demo)
        with self.assertRaises(Exception):
            self.answer(demo, 'agreed')
        self.assertFalse(self.consents())

    def test_announce_and_observed_are_idempotent(self):
        before = self.channel.message_ids
        params = {'channel_id': self.channel.id, 'action': 'start'}
        self.assertTrue(self.rpc_as(self.organiser, '/jakh/meeting/recording/announce', params)['ok'])
        self.assertTrue(self.rpc_as(self.organiser, '/jakh/meeting/recording/announce', params)['ok'])
        posted = self.channel.message_ids - before
        self.assertEqual(len(posted), 1, 'One notice for a repeated announcement')
        self.assertIn('dir="rtl"', posted.body)
        starter = self.consents()
        self.assertEqual((starter.user_id, starter.decision), (self.organiser, 'agreed'))
        refused = self.rpc_as(self.participant, '/jakh/meeting/recording/announce', params)
        self.assertEqual(refused, {'ok': False, 'reason': 'no_group'})
        observed = {'channel_id': self.channel.id, 'state': True}
        self.assertTrue(self.rpc_as(self.guest, '/jakh/meeting/recording/observed', observed)['logged'])
        self.assertFalse(self.rpc_as(self.guest, '/jakh/meeting/recording/observed', observed)['logged'])
        self.assertTrue(self.rpc_as(self.participant, '/jakh/meeting/recording/observed', observed)['logged'])
        state = self.rpc_as(self.participant, '/jakh/meeting/recording/state', {'channel_id': self.channel.id})
        self.assertTrue(state['recording_hint'], 'Browsers last reported a recording running')
        self.assertTrue(state['announced_by'])
        stopped = dict(observed, state=False, stop_code='recording_timeout')
        self.assertTrue(self.rpc_as(self.guest, '/jakh/meeting/recording/observed', stopped)['logged'])
        self.assertEqual(self.channel.message_ids - before, posted, 'Reports from browsers are logged only')
        events = self.env['jakh.audit.event'].sudo().search([
            ('resource_model', '=', 'discuss.call.history'), ('resource_id', '=', self.call.id),
            ('operation', 'in', ['meeting_recording.observed_start', 'meeting_recording.observed_stop'])])
        self.assertEqual(len(events), 3)
        self.assertEqual(json.loads(events[0].details)['stop_code'], 'recording_timeout')
        self.assertEqual(json.loads(events[0].details)['guest_id'], self.guest.id)
        state = self.rpc_as(self.participant, '/jakh/meeting/recording/state', {'channel_id': self.channel.id})
        self.assertFalse(state['recording_hint'], 'The last report was a stop')

    def test_notice_needs_another_administrator_and_keeps_each_version(self):
        notice = self.env.ref('jakh_meeting.recording_notice')
        first = notice.approved_version_id
        self.assertEqual(len(first.sha256), 64)
        with self.assertRaises(AccessError):
            notice.with_user(self.participant).write({'text_en': 'Changed'})
        with self.assertRaises(AccessError):
            notice.with_user(self.admin).write({'state': 'approved'})
        notice.with_user(self.admin).write({'text_ar': notice.text_ar + '\n\nمراجعة.'})
        self.assertEqual((notice.state, notice.version, notice.edited_by_id), ('review', first.version + 1, self.admin))
        self.assertFalse(notice.approved_version_id)
        with self.assertRaises(UserError):
            notice.with_user(self.admin).action_approve()
        with self.assertRaises(AccessError):
            notice.with_user(self.participant).action_approve()
        notice.with_user(self.second_admin).action_approve()
        second = notice.approved_version_id
        self.assertNotEqual(second, first)
        self.assertNotEqual(second.sha256, first.sha256)
        self.assertEqual((second.edited_by_id, second.approved_by_id), (self.admin, self.second_admin))
        self.assertIn('مراجعة', second.text_ar)
        self.assertNotIn('مراجعة', first.text_ar, 'Earlier versions stay as they were shown')
        for env in (self.env(user=self.admin), self.env(su=True)):
            with self.assertRaises(AccessError):
                first.with_env(env).write({'text_en': 'Rewritten'})
            with self.assertRaises(AccessError):
                first.with_env(env).unlink()
        operations = self.env['jakh.audit.event'].sudo().search([
            ('resource_model', '=', notice._name), ('resource_id', '=', notice.id)]).mapped('operation')
        self.assertIn('meeting_recording.notice_edited', operations)
        self.assertIn('meeting_recording.notice_approved', operations)
