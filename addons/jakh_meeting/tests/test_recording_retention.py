"""Retention, legal hold and deletion cascades; meeting series and the invitation sentence."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from ..models.mail_template import INVITATION_TEMPLATES, VIDEO_LINK
from .common import CONTEXT, RecordingCase

SENTENCE_EN = 'The organiser may record this meeting.'


@tagged('post_install', '-at_install', 'jakh')
class TestRecordingRetention(RecordingCase):

    def setUp(self):
        super().setUp()
        self.call = self.join(self.organiser, self.participant)
        # R44: only the ERP administrator deletes (a recording administrator who also holds Settings).
        self.erp_admin = new_test_user(self.env, login='qa.rec.erp.admin', context=CONTEXT,
                                       groups='jakh_meeting.group_meeting_recording_admin,base.group_system',
                                       company_id=self.company.id, company_ids=[Command.set(self.company.ids)])

    def age(self, artifact, *, expires=None, created=None):
        self.env.flush_all()
        if expires:
            self.env.cr.execute('UPDATE mail_call_artifact SET jakh_expires_on = %s WHERE id = %s', [expires, artifact.id])
        if created:
            self.env.cr.execute('UPDATE mail_call_artifact SET create_date = %s WHERE id = %s', [created, artifact.id])
        artifact.invalidate_recordset()

    def hold(self, artifact, user=None):
        wizard = self.env['jakh.meeting.recording.hold'].with_user(user or self.admin).create(
            {'call_history_id': artifact.discuss_call_history_id.id, 'reason': 'QA contract dispute'})
        wizard.action_confirm()

    def operations(self):
        return self.env['jakh.audit.event'].sudo().search([('operation', '=like', 'meeting_recording.%')]).mapped('operation')

    def test_expiry_discard_and_legal_hold(self):
        yesterday = fields.Date.today() - timedelta(days=1)
        expired = self.recording(self.call, start=1_000, end=2_000)
        held = self.recording(self.call, start=3_000, end=4_000)
        kept = self.recording(self.call, start=5_000, end=6_000)
        abandoned = self.env['mail.call.artifact'].sudo().browse(self.recording(self.call, start=7_000, end=8_000).id)
        self.env.flush_all()
        self.env.cr.execute('UPDATE mail_call_artifact SET recording_upload_pending = TRUE WHERE id = %s', [abandoned.id])
        for artifact in (expired, held):
            self.age(artifact, expires=yesterday)
        self.age(abandoned, created=fields.Datetime.now() - timedelta(hours=49))
        with self.assertRaises(AccessError):
            self.hold(held, user=self.participant)
        # The Call History button holds every recording of a call; one recording here.
        held.with_user(self.admin)._jakh_set_legal_hold('QA contract dispute')
        self.assertTrue(held.jakh_legal_hold)
        self.assertEqual(held.jakh_legal_hold_reason, 'QA contract dispute')
        media = expired.media_id
        self.env['mail.call.artifact']._cron_jakh_expire_recordings()
        self.assertFalse(expired.exists())
        self.assertFalse(media.exists(), 'Expired media is deleted with its recording')
        self.assertFalse(abandoned.exists(), 'Uploads still pending after 48 hours are discarded')
        self.assertTrue(held.exists(), 'Legal hold blocks expiry')
        self.assertTrue(kept.exists())
        with self.assertRaises(UserError):
            held.with_user(self.erp_admin).unlink()
        self.call.invalidate_recordset()
        self.assertTrue(self.call.jakh_legal_hold)
        self.call.with_user(self.admin).action_jakh_release_legal_hold()
        self.assertFalse(held.jakh_legal_hold)
        self.env['mail.call.artifact']._cron_jakh_expire_recordings()
        self.assertFalse(held.exists())
        operations = self.operations()
        for operation in ('expired', 'discarded', 'hold_set', 'hold_cleared'):
            self.assertIn('meeting_recording.' + operation, operations)

    def test_deleting_a_conversation_respects_hold_and_consents(self):
        artifact = self.recording(self.call)
        media = artifact.media_id
        self.hold(artifact)
        # PostgreSQL would cascade past the hold; the ORM hook refuses first (critique A9).
        with self.assertRaises(UserError):
            self.channel.sudo().unlink()
        with self.assertRaises(UserError):
            self.call.sudo().unlink()
        self.call.with_user(self.admin).action_jakh_release_legal_hold()
        self.consent(self.participant, self.call, 'agreed')
        with self.assertRaises(UserError):
            self.channel.sudo().unlink()
        self.assertTrue(artifact.exists())
        consents = self.env['jakh.meeting.recording.consent'].sudo().search([('call_history_id', '=', self.call.id)])
        self.env.flush_all()
        self.env.cr.execute('UPDATE jakh_meeting_recording_consent SET decided_at = %s WHERE id IN %s',
                            [fields.Datetime.now() - timedelta(days=91), tuple(consents.ids)])
        self.env['mail.call.artifact']._cron_jakh_expire_recordings()
        self.assertTrue(consents.exists(), 'Kept while a recording of the call remains')
        self.assertTrue(self.channel.exists())
        with self.assertRaises(AccessError):
            artifact.with_user(self.admin).unlink()  # R44: a recording administrator is no ERP administrator
        artifact.with_user(self.erp_admin).unlink()
        self.assertFalse(media.exists())
        self.call.sudo().end_dt = fields.Datetime.now()
        self.env['mail.call.artifact']._cron_jakh_expire_recordings()
        self.assertFalse(consents.exists(), 'Purged after retention once the call ended and no recording remains')
        call = self.call
        self.channel.sudo().unlink()
        self.assertFalse(call.exists())

    def test_consents_of_a_running_call_are_kept(self):
        # A long call may be recording: its recording gets its viewers only when it stops.
        consent = self.consent(self.participant, self.call, 'agreed', at=fields.Datetime.now() - timedelta(days=91))
        self.env['mail.call.artifact']._cron_jakh_expire_recordings()
        self.assertTrue(consent.exists())
        self.call.sudo().end_dt = fields.Datetime.now()
        self.env['mail.call.artifact']._cron_jakh_expire_recordings()
        self.assertFalse(consent.exists(), 'Purged once the call ended without recordings')

    def test_deleting_the_meeting_keeps_a_conversation_with_consents(self):
        # Deleting the last meeting removes its conversation natively; consents cannot go yet.
        self.consent(self.participant, self.call, 'agreed')
        channel = self.channel
        self.event.unlink()
        self.assertTrue(channel.exists(), 'Kept (unpinned) instead of failing the deletion')
        self.assertTrue(channel.channel_member_ids.mapped('unpin_dt'))

    def test_deleting_a_conversation_checks_its_threads(self):
        thread = self.channel.with_user(self.organiser)._create_sub_channel(name='QA site thread')
        call = self.env['discuss.call.history'].sudo().create(
            {'channel_id': thread.id, 'start_dt': fields.Datetime.now() - timedelta(hours=1),
             'end_dt': fields.Datetime.now()})
        artifact = self.recording(call)
        media = artifact.media_id
        self.hold(artifact)
        # PostgreSQL deletes threads with their conversation, past the hook on the thread.
        with self.assertRaises(UserError):
            self.channel.sudo().unlink()
        call.with_user(self.admin).action_jakh_release_legal_hold()
        self.channel.sudo().unlink()
        self.assertFalse(thread.exists())
        self.assertFalse(media.exists(), 'The media goes through the ORM, not left behind')
        self.assertIn('meeting_recording.conversation_deleted', self.operations())

    def test_meeting_series_share_project_and_flag(self):
        start = fields.Datetime.now() + timedelta(days=1)
        event = self.env['calendar.event'].with_user(self.organiser).create({
            'name': 'QA weekly coordination', 'start': start, 'stop': start + timedelta(hours=1),
            'recurrency': True, 'rrule_type': 'daily', 'interval': 1, 'count': 3, 'end_type': 'count',
            'partner_ids': [Command.set((self.organiser | self.participant).partner_id.ids)],
            'videocall_location': self.env['calendar.event'].get_discuss_videocall_location()})
        series = event.recurrence_id.calendar_event_ids
        self.assertEqual(len(series), 3)
        if not series.videocall_channel_id:
            series[:1]._create_videocall_channel()
        series.invalidate_recordset()
        channel = series.videocall_channel_id
        self.assertEqual(len(channel), 1, 'A series shares one channel')
        series[-1].with_user(self.organiser).write({'jakh_recording_allowed': True, 'jakh_project_id': self.project.id})
        series.invalidate_recordset()
        self.assertEqual(set(series.mapped('jakh_recording_allowed')), {True})
        self.assertEqual(series.jakh_project_id, self.project)
        self.assertTrue(channel.jakh_recording_flag)
        self.assertEqual(channel.jakh_project_id, self.project)
        self.assertEqual(channel.jakh_company_id, self.company)

    def test_invitation_sentence_only_when_flagged(self):
        for xmlid in sorted(INVITATION_TEMPLATES):
            with self.subTest(template=xmlid):
                body = self.env.ref(xmlid).with_context(lang='en_US').body_html
                self.assertTrue(VIDEO_LINK.search(str(body)), 'The anchor after the video-call link still exists')
        template = self.env.ref('calendar.calendar_template_meeting_invitation')
        attendee = self.event.attendee_ids[:1]
        self.event.write({'jakh_recording_allowed': False})
        plain = template._render_field('body_html', attendee.ids, set_lang='en_US')[attendee.id]
        self.assertNotIn(SENTENCE_EN, plain)
        self.event.write({'jakh_recording_allowed': True})
        english = template._render_field('body_html', attendee.ids, set_lang='en_US')[attendee.id]
        self.assertIn(SENTENCE_EN, english)
        arabic = template._render_field('body_html', attendee.ids, set_lang='ar_001')[attendee.id]
        self.assertNotIn(SENTENCE_EN, arabic)
        self.assertIn('موافقتك', arabic)
