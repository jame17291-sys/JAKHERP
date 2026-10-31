"""Who may record: readiness, the policy matrix and the permissions in the SFU call token."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
from odoo.addons.jakh_core.models import access_setup
from odoo.addons.mail.tools import discuss, jwt

from ..models import policy
from .common import CONTEXT, RECORDER, SFU_KEY, UPLOAD_BASE, RecordingCase


@tagged('post_install', '-at_install', 'jakh')
class TestRecordingPolicy(RecordingCase):

    def refusal(self, user):
        return self.channel._jakh_recording_refusal(user)

    def test_meeting_scope_comes_from_the_calendar_event(self):
        self.assertEqual(self.event.jakh_project_id, self.project, 'Defaulted from the project it was scheduled from')
        self.assertEqual(self.channel.jakh_project_id, self.project)
        self.assertEqual(self.channel.jakh_company_id, self.company)
        self.assertEqual(self.channel.jakh_organizer_id, self.organiser)
        self.assertFalse(self.channel.jakh_recording_flag)
        self.event.write({'jakh_recording_allowed': True})
        self.assertTrue(self.channel.jakh_recording_flag)

    def test_attendees_cannot_take_over_the_meeting_scope(self):
        """An attendee may edit the meeting and link meetings to its conversation, natively;
        that never makes them the organiser or changes the recording scope."""
        start = fields.Datetime.now() + timedelta(days=2)
        event = self.env['calendar.event'].with_user(self.organiser).create({
            'name': 'QA coordination meeting', 'start': start, 'stop': start + timedelta(hours=1),
            'partner_ids': [Command.set((self.organiser | self.recorder | self.participant).partner_id.ids)],
            'videocall_location': self.env['calendar.event'].get_discuss_videocall_location(),
            'jakh_project_id': self.project.id})
        if not event.videocall_channel_id:
            event._create_videocall_channel()
        channel = event.videocall_channel_id.sudo()
        self.assertEqual(channel.jakh_organizer_id, self.organiser)
        self.assertEqual(channel._jakh_recording_refusal(self.recorder), 'not_organiser')
        event.with_user(self.recorder).write(
            {'user_id': self.recorder.id, 'jakh_recording_allowed': True, 'jakh_project_id': False})
        self.env['calendar.event'].with_user(self.recorder).create({
            'name': 'QA back-dated meeting', 'user_id': self.recorder.id, 'videocall_channel_id': channel.id,
            'start': '2020-01-06 08:00:00', 'stop': '2020-01-06 09:00:00', 'jakh_recording_allowed': True,
            'partner_ids': [Command.set(self.recorder.partner_id.ids)]})
        channel.invalidate_recordset()
        self.assertEqual(channel.calendar_event_ids.sorted('start')[:1].user_id, self.recorder)
        scope = (channel.jakh_organizer_id, channel.jakh_project_id, channel.jakh_company_id, channel.jakh_recording_flag)
        self.assertEqual(scope, (self.organiser, self.project, self.company, False))
        self.assertEqual(channel._jakh_recording_refusal(self.recorder), 'not_organiser')
        self.parameters.set_bool(policy.REQUIRE_EVENT_FLAG, True)
        self.assertEqual(channel._jakh_recording_refusal(self.organiser), 'event_flag',
                         'The flag set by an attendee does not count')
        # The organiser still changes the meeting, and may hand it over.
        event.with_user(self.organiser).write({'jakh_recording_allowed': True})
        self.assertTrue(channel.jakh_recording_flag)
        self.assertIsNone(channel._jakh_recording_refusal(self.organiser))
        event.with_user(self.organiser).write({'user_id': self.recorder.id})
        self.assertEqual(channel.jakh_organizer_id, self.recorder)
        self.assertIsNone(channel._jakh_recording_refusal(self.recorder))
        # So does an owner or admin of the conversation.
        channel.channel_member_ids.filtered(lambda member: member.partner_id == self.participant.partner_id).channel_role = 'admin'
        event.with_user(self.participant).write({'jakh_project_id': self.other_project.id})
        self.assertEqual(channel.jakh_project_id, self.other_project)

    def test_largest_recording_fits_the_attachment_size_column(self):
        # ir.attachment.file_size is a 32-bit integer: 2 GiB or more could never be stored.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['res.config.settings'].create({'jakh_meeting_max_upload_mb': 2048})
        self.env['res.config.settings'].create({'jakh_meeting_max_upload_mb': 2047})
        self.parameters.set_int(policy.MAX_UPLOAD_MB, 10240)
        self.assertLess(policy.max_upload_bytes(self.env), 2 ** 31)

    def test_readiness_lines_never_show_values(self):
        lines = policy.readiness(self.env)
        self.assertEqual({line['key'] for line in lines},
                         {'sfu_url', 'sfu_key', 'sfu_key_database', 'notice', 'upload_base', 'filestore',
                          'not_demonstration'})
        self.assertTrue(all(line['ok'] for line in lines), [line['key'] for line in lines if not line['ok']])
        html = str(self.env['res.config.settings'].create({}).jakh_meeting_readiness)
        for secret in (SFU_KEY, UPLOAD_BASE, 'sfu.qa.example.test'):
            self.assertNotIn(secret, html)
        # A key stored in the database would win over the environment and land in backups (critique A4).
        self.parameters.set_str('mail.sfu_server_key', 'qa-' + 'database-' + 'k' * 20)
        self.assertFalse(policy.recording_ready(self.env))
        self.assertEqual(self.refusal(self.organiser), 'not_ready')
        self.parameters.set_str('mail.sfu_server_key', '')
        for key, value in ((policy.UPLOAD_BASE_URL, 'ftp://gateway'), (policy.UPLOAD_BASE_URL, 'http://gw/?x=1'),
                           (policy.UPLOAD_BASE_URL, '')):
            with self.subTest(value=value):
                self.parameters.set_str(key, value)
                self.assertEqual(self.refusal(self.organiser), 'not_ready')
        self.parameters.set_str(policy.UPLOAD_BASE_URL, UPLOAD_BASE)
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        self.assertEqual(self.refusal(self.organiser), 'not_ready', 'Demo stays off')
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        self.assertIsNone(self.refusal(self.organiser))

    def test_switching_on_requires_readiness(self):
        self.parameters.set_bool(policy.ENABLED, False)
        self.assertEqual(self.refusal(self.organiser), 'disabled')
        notice = self.env.ref('jakh_meeting.recording_notice')
        notice.with_user(self.admin).write({'text_en': notice.text_en + '\n\nQA edit.'})
        self.assertEqual(notice.state, 'review')
        settings = self.env['res.config.settings'].create({'jakh_meeting_recording_enabled': True})
        with self.assertRaises(Exception), self.cr.savepoint():
            settings.execute()
        self.approve(notice, self.second_admin)
        self.env['res.config.settings'].create({'jakh_meeting_recording_enabled': True}).execute()
        self.assertTrue(self.parameters.get_bool(policy.ENABLED))
        self.assertIsNone(self.refusal(self.organiser))

    def test_policy_matrix(self):
        self.assertIsNone(self.refusal(self.organiser), 'The organiser in "Record meetings" may record')
        self.assertIsNone(self.refusal(self.admin), 'A recording administrator may record without being a member')
        self.assertEqual(self.refusal(self.participant), 'no_group')
        self.assertEqual(self.refusal(self.recorder), 'not_organiser')
        member = self.member(self.recorder)
        member.sudo().channel_role = 'admin'
        self.assertIsNone(self.refusal(self.recorder), 'A channel admin in the group may record')
        member.sudo().channel_role = False
        self.assertEqual(self.refusal(self.portal), 'not_internal')
        self.assertEqual(self.refusal(self.env['res.users']), 'not_internal', 'Guests have no user')
        self.assertEqual(self.refusal(self.foreign_admin), 'company')
        # The event flag is optional; a setting can require it (critique C28).
        self.parameters.set_bool(policy.REQUIRE_EVENT_FLAG, True)
        self.assertEqual(self.refusal(self.organiser), 'event_flag')
        self.event.write({'jakh_recording_allowed': True})
        self.assertIsNone(self.refusal(self.organiser))
        self.parameters.set_bool(policy.REQUIRE_EVENT_FLAG, False)
        demo = new_test_user(self.env, login='qa.rec.demo', groups=RECORDER, context=CONTEXT)
        demo.sudo().jakh_view_as_demo = True
        self.assertEqual(self.refusal(demo), 'demonstration_user')

    def test_managed_scope_and_read_only_users(self):
        recorder_group = self.env.ref('jakh_meeting.group_meeting_recorder')
        apply = self.managed_user
        outside = apply('qa.rec.outside', project_scope='assigned',
                        project_ids=[Command.set(self.other_project.ids)],
                        extra_group_ids=[Command.set(recorder_group.ids)])
        self.assertIn(recorder_group, outside.group_ids, 'Granted as an additional capability')
        self.channel._add_members(users=outside)
        self.member(outside).sudo().channel_role = 'admin'
        self.assertEqual(self.refusal(outside), 'project')
        inside = apply('qa.rec.inside', project_scope='assigned', project_ids=[Command.set(self.project.ids)],
                       extra_group_ids=[Command.set(recorder_group.ids)])
        self.channel._add_members(users=inside)
        self.member(inside).sudo().channel_role = 'admin'
        self.assertIsNone(self.refusal(inside))
        reader = apply('qa.rec.reader', preset='auditor')
        self.assertTrue(reader.jakh_access_readonly)
        self.assertEqual(self.refusal(reader), 'read_only')

    def test_groups_are_reviewed_additions_without_system_rights(self):
        groups = self.env['jakh.access.preset']._jakh_meeting_groups()
        self.assertEqual(len(groups), 2)
        self.assertTrue(groups <= access_setup._allowed_groups(self.env))
        self.assertFalse(groups & access_setup._core_business_groups(self.env))
        access_setup._validate_groups(self.env, groups)
        for xmlid in ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner'):
            self.assertNotIn(self.env.ref(xmlid), groups.all_implied_ids)
        self.assertFalse(self.env['jakh.access.preset'].search([('group_ids', 'in', groups.ids)]),
                         'No designation preset includes recording')
        with self.assertRaises(ValidationError):
            access_setup._validate_groups(self.env, groups | self.env.ref('base.group_system'))

    def test_permissions_in_the_call_token_are_narrowed(self):
        call = self.join(self.organiser, self.participant, self.guest)
        self.assertTrue(call)
        allowed = {'audioRecording': True, 'transcription': False, 'videoRecording': True}
        refused = dict.fromkeys(allowed, False)
        member = self.member(self.organiser).sudo()
        self.assertEqual(member._get_recording_permissions(self.organiser), allowed)
        self.assertEqual(member._get_recording_permissions(self.organiser, False), refused, 'No SFU, no recording')
        self.assertEqual(member._get_recording_permissions(self.participant), refused)
        self.assertEqual(member._get_recording_permissions(self.env['res.users']), refused)
        self.channel.sudo().write({'sfu_channel_uuid': 'qa-sfu-channel', 'sfu_server_url': 'https://sfu.qa.example.test'})
        key = discuss.get_derived_sfu_key(self.env, self.channel.id)
        for person, expected in ((self.organiser, allowed), (self.participant, refused), (self.guest, refused)):
            with self.subTest(person=person.name):
                session = self.member(person).rtc_session_ids
                info = member._get_rtc_server_info(session)
                claims = jwt.verify(info['jsonWebToken'], key, algorithm=jwt.Algorithm.HS256)
                self.assertEqual(claims['permissions'], expected)

    def test_recording_address_uses_the_internal_listener(self):
        call = self.join(self.organiser)
        self.assertEqual(self.channel._get_recording_address(), f'{UPLOAD_BASE}/mail/rtc/recording/{call.id}')
        self.parameters.set_bool(policy.ENABLED, False)
        self.assertIsNone(self.channel._get_recording_address(), 'Without recording the SFU gets no address')
