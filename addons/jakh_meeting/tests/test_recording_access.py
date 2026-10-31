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

    @mute_logger('odoo.http', 'odoo.addons.base.models.ir_attachment', 'odoo.models')
    def test_audience(self):
        outsider = self.managed_user('qa.rec.outside.project', project_scope='assigned',
                                     project_ids=[Command.set(self.other_project.ids)])
        self.channel._add_members(users=outsider)
        self.assertEqual(self.artifact.jakh_viewer_partner_ids, (self.organiser | self.participant).partner_id)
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
        call = self.env['discuss.call.history'].with_user(self.admin).search([('id', '=', self.call.id)])
        self.assertEqual(call, self.call, 'Administrators reach calls with recordings in Call History')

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
        self.artifact.with_user(self.admin).unlink()
        self.assertFalse(self.media.exists(), 'The media goes with the recording')
        deleted = self.env['jakh.audit.event'].sudo().search([('operation', '=', 'meeting_recording.deleted')])
        self.assertEqual(deleted.actor_id, self.admin)
