"""Who can watch a recording, through the ORM and /web/content, and who can change it."""
from datetime import timedelta

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.tools.misc import mute_logger

from .common import CONTEXT, RecordingCase


@tagged('post_install', '-at_install', 'jakh')
class TestRecordingAccess(RecordingCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.decliner = new_test_user(cls.env, login='qa.rec.decliner', groups='base.group_user', context=CONTEXT,
                                     company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.channel._add_members(users=cls.decliner)

    def setUp(self):
        super().setUp()
        self.call = self.join(self.organiser, self.participant, self.latecomer, self.decliner, self.guest)
        start = self.call.start_dt
        self.consent(self.participant, self.call, 'agreed', at=start + timedelta(seconds=2))
        self.consent(self.decliner, self.call, 'declined', at=start + timedelta(seconds=2))
        # Agreeing after the recording ended never opens it (critique B12).
        self.consent(self.latecomer, self.call, 'agreed', at=start + timedelta(minutes=10))
        self.artifact = self.recording(self.call)
        self.media = self.artifact.media_id

    def can_read(self, user):
        try:
            self.artifact.with_user(user).check_access('read')
            self.media.with_user(user).check_access('read')
        except AccessError:
            return False
        return True

    def content_status(self, person):
        if person._name == 'mail.guest':
            self.authenticate(None, None)
            self.opener.cookies[person._cookie_name] = person._format_auth_cookie()
        else:
            self.authenticate(person.login, person.login)
        return self.http(f'/web/content/{self.media.id}').status_code

    def finds_call(self, user):
        return bool(self.env['discuss.call.history'].with_user(user).search([('id', '=', self.call.id)]))

    @mute_logger('odoo.http', 'odoo.addons.base.models.ir_attachment', 'odoo.models')
    def test_audience(self):
        outsider = self.managed_user('qa.rec.outside.project', project_scope='assigned',
                                     project_ids=[Command.set(self.other_project.ids)])
        self.channel._add_members(users=outsider)
        self.assertEqual(self.artifact.jakh_viewer_partner_ids, (self.organiser | self.participant).partner_id)
        # Someone without the project who was in the call and agreed: only project scope refuses them.
        self.join(outsider)
        self.consent(outsider, self.call, 'agreed', at=self.call.start_dt + timedelta(seconds=2))
        self.artifact._jakh_refresh_viewers()
        self.assertIn(outsider.partner_id, self.artifact.jakh_viewer_partner_ids)
        for person in (self.organiser, self.participant, self.admin):
            with self.subTest(allowed=person.login):
                self.assertTrue(self.can_read(person))
                self.assertEqual(self.content_status(person), 200)
        for person in (self.latecomer, self.decliner, self.absent, self.foreign_admin, outsider, self.portal):
            with self.subTest(refused=person.login):
                self.assertFalse(self.can_read(person))
                self.assertNotEqual(self.content_status(person), 200)
        self.assertNotEqual(self.content_status(self.guest), 200)
        listed = self.env['mail.call.artifact'].with_user(self.latecomer).search(
            [('discuss_call_history_id', '=', self.call.id)])
        self.assertFalse(listed, 'Not listed in Call History either')
        self.assertTrue(self.finds_call(self.admin), 'Administrators reach calls with recordings in Call History')
        self.assertFalse(self.finds_call(self.foreign_admin), 'but not the calls of other companies')

    @mute_logger('odoo.http', 'odoo.addons.base.models.ir_attachment', 'odoo.models')
    def test_recording_administrators_stay_in_their_projects(self):
        admin_group = self.env.ref('jakh_meeting.group_meeting_recording_admin')
        inside, outside = (
            self.managed_user(login, project_scope='assigned', project_ids=[Command.set(project.ids)],
                              extra_group_ids=[Command.set(admin_group.ids)])
            for login, project in (('qa.rec.admin.inside', self.project), ('qa.rec.admin.outside', self.other_project)))
        consents = self.env['jakh.meeting.recording.consent'].sudo().search([('call_history_id', '=', self.call.id)])
        self.assertTrue(consents)
        self.assertTrue(self.can_read(inside))
        self.assertTrue(self.finds_call(inside))
        self.assertEqual(consents.with_user(inside).search([('id', 'in', consents.ids)]), consents)
        self.assertFalse(self.can_read(outside))
        self.assertNotEqual(self.content_status(outside), 200)
        self.assertFalse(self.finds_call(outside), 'Call History hides calls of other projects')
        self.assertFalse(consents.with_user(outside).search([('id', 'in', consents.ids)]))

    def test_latest_answer_before_the_end_decides(self):
        start = self.call.start_dt
        self.consent(self.participant, self.call, 'declined', at=start + timedelta(milliseconds=2_500))
        self.consent(self.decliner, self.call, 'agreed', at=start + timedelta(milliseconds=2_500))
        self.artifact._jakh_refresh_viewers()
        self.assertEqual(self.artifact.jakh_viewer_partner_ids, (self.organiser | self.decliner).partner_id)

    def test_recording_events_stay_with_recording_administrators(self):
        # A hold reason and who attended which call are not for every business auditor.
        self.artifact.with_user(self.admin)._jakh_set_legal_hold('QA dispute with a subcontractor')
        director = new_test_user(self.env, login='qa.rec.director', groups='base.group_user,jakh_core.group_manager',
                                 context=CONTEXT, company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        other = self.env['jakh.audit.event']._append(self.company, 'qa.recording_test', self.call, {})
        Events = self.env['jakh.audit.event']
        domain = [('operation', '=like', 'meeting_recording.%')]
        self.assertTrue(Events.with_user(self.admin).search(domain + [('operation', '=', 'meeting_recording.hold_set')]))
        self.assertFalse(Events.with_user(director).search(domain))
        self.assertEqual(Events.with_user(director).search([('id', '=', other.id)]), other,
                         'Other business events stay readable')

    def test_nobody_changes_or_shares_the_media_directly(self):
        # An ERP manager who may watch the recording still cannot delete, replace or publish
        # its file through the attachment, which would skip legal hold and the audit.
        holder = new_test_user(self.env, login='qa.rec.erp.manager.admin',
                               groups='base.group_erp_manager,jakh_meeting.group_meeting_recording_admin',
                               context=CONTEXT, company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.artifact.with_user(self.admin)._jakh_set_legal_hold('QA dispute')
        media = self.media.with_user(holder)
        media.check_access('read')
        attempts = {
            'delete': media.unlink, 'publish': lambda: media.write({'public': True}),
            'share': media.generate_access_token, 'replace': lambda: media.write({'raw': b'replaced'}),
            'add': lambda: self.env['ir.attachment'].with_user(holder).create({
                'name': 'qa.mp4', 'res_model': self.artifact._name, 'res_id': self.artifact.id, 'raw': b'x'}),
        }
        for label, attempt in attempts.items():
            with self.subTest(label), self.assertRaises(AccessError):
                attempt()
        self.assertTrue(self.media.exists())
        self.assertFalse(self.media.public or self.media.access_token)

    def test_nobody_rewrites_or_reshares_a_recording(self):
        manager = new_test_user(self.env, login='qa.rec.erp.manager', groups='base.group_erp_manager', context=CONTEXT)
        changes = {'jakh_viewer_partner_ids': [Command.link(self.absent.partner_id.id)],
                   'jakh_expires_on': self.artifact.jakh_expires_on + timedelta(days=3650),
                   'jakh_company_id': self.other_company.id, 'recording_started_by_id': self.absent.id}
        for user in (self.admin, self.organiser, manager):
            for field, value in changes.items():
                with self.subTest(user=user.login, field=field), self.assertRaises(AccessError):
                    self.artifact.with_user(user).write({field: value})
        with self.assertRaises(AccessError):
            self.artifact.sudo().write({'jakh_legal_hold': True})
        with self.assertRaises(AccessError):
            self.env['mail.call.artifact'].sudo().create({
                'discuss_call_history_id': self.call.id, 'start_ms': 5_000, 'end_ms': 6_000})
        with self.assertRaises(AccessError):
            self.artifact.with_user(self.organiser).unlink()
        with self.assertRaises(AccessError):
            self.artifact.with_user(self.participant)._jakh_set_legal_hold('QA dispute')
        # R44: only the ERP administrator deletes; a recording administrator is refused like everyone else.
        with self.assertRaises(AccessError):
            self.artifact.with_user(self.admin).unlink()
        erp_admin = new_test_user(self.env, login='qa.rec.erp.admin', context=CONTEXT,
                                  groups='jakh_meeting.group_meeting_recording_admin,base.group_system',
                                  company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.artifact.with_user(erp_admin).unlink()
        self.assertFalse(self.media.exists(), 'The media goes with the recording')
        deleted = self.env['jakh.audit.event'].sudo().search([('operation', '=', 'meeting_recording.deleted')])
        self.assertEqual(deleted.actor_id, erp_admin)
