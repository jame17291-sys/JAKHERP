"""Synthetic people, meetings and a simulated SFU for the meeting recording tests.

Fresh synthetic database only. Nothing leaves the test process: the SFU is played
by JWTs signed with get_derived_sfu_key, as in upstream mail's test_05. The SFU
key is synthetic and built from parts, because scripts/verify_publish_tree.py
rejects secret-shaped literals.
"""
from datetime import UTC, timedelta
import os
from unittest.mock import patch
from urllib.parse import urlsplit

from odoo import Command, fields
from odoo.tests import HttpCase
from odoo.tests.common import new_test_user
from odoo.tools import BinaryBytes

from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
from odoo.addons.mail.tools import discuss, jwt

from ..models import policy
from ..models.policy import server

SFU_KEY = 'qa-' + 'synthetic-' + 'k' * 40
SFU_URL = 'https://sfu.qa.example.test'
UPLOAD_BASE = 'http://recording-gateway.qa.example.test:8082'
CONTEXT = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
RECORDER = 'base.group_user,jakh_meeting.group_meeting_recorder'
ADMIN = 'base.group_user,jakh_meeting.group_meeting_recording_admin'


class RecordingCase(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        environment = patch.dict(os.environ, {'ODOO_SFU_KEY': SFU_KEY, 'ODOO_SFU_URL': SFU_URL})
        environment.start()
        cls.addClassCleanup(environment.stop)
        cls.parameters = cls.env['ir.config_parameter'].sudo()
        cls.parameters.set_str('mail.sfu_server_key', '')
        cls.parameters.set_bool('mail.use_call_server', False)
        cls.parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        cls.parameters.set_str(policy.UPLOAD_BASE_URL, UPLOAD_BASE)
        cls.parameters.set_bool(policy.ENABLED, True)
        cls.parameters.set_bool(policy.REQUIRE_EVENT_FLAG, False)
        cls.parameters.set_int(policy.RETENTION_DAYS, 90)
        cls.env['res.lang']._activate_lang('ar_001')
        cls.company = cls.env.company
        cls.other_company = cls.env['res.company'].create({'name': 'QA Recording Other Company'})
        cls.project = cls.env['project.project'].create({'name': 'QA Recording Tower', 'company_id': cls.company.id})
        cls.other_project = cls.env['project.project'].create(
            {'name': 'QA Recording Bridge', 'company_id': cls.company.id})

        def person(login, groups, company=cls.company, lang='en_US'):
            return new_test_user(cls.env, login=login, groups=groups, context=CONTEXT, lang=lang,
                                 email=f'{login}@example.test', company_id=company.id,
                                 company_ids=[Command.set(company.ids)])

        cls.organiser = person('qa.rec.organiser', RECORDER, lang='ar_001')
        cls.participant = person('qa.rec.participant', 'base.group_user')
        cls.latecomer = person('qa.rec.latecomer', 'base.group_user')
        cls.absent = person('qa.rec.absent', 'base.group_user')
        cls.recorder = person('qa.rec.recorder', RECORDER)
        cls.admin = person('qa.rec.admin', ADMIN)
        cls.second_admin = person('qa.rec.admin.two', ADMIN)
        cls.foreign_admin = person('qa.rec.foreign.admin', ADMIN, company=cls.other_company)
        cls.portal = new_test_user(cls.env, login='qa.rec.portal', groups='base.group_portal', context=CONTEXT,
                                   email='qa.rec.portal@example.test')
        cls.guest = cls.env['mail.guest'].create({'name': 'QA Recording Guest'})
        notice = cls.env.ref('jakh_meeting.recording_notice')
        if notice.state != 'approved':
            cls.approve(notice, cls.admin)
        # Scheduled from the project (the native meeting activity needs project rights).
        cls.event = cls.env['calendar.event'].create({
            'name': 'QA site progress meeting', 'user_id': cls.organiser.id,
            'start': fields.Datetime.now() + timedelta(hours=1),
            'stop': fields.Datetime.now() + timedelta(hours=2),
            'partner_ids': [Command.set((cls.organiser | cls.participant | cls.latecomer | cls.absent
                                         | cls.recorder).partner_id.ids)],
            'videocall_location': cls.env['calendar.event'].get_discuss_videocall_location(),
            'res_model_id': cls.env['ir.model']._get_id('project.project'), 'res_id': cls.project.id,
        })
        if not cls.event.videocall_channel_id:
            cls.event._create_videocall_channel()
        cls.channel = cls.event.videocall_channel_id
        cls.channel._add_members(guests=cls.guest)

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def approve(notice, user):
        """Approve the notice as the form does: for the version on screen."""
        return notice.with_user(user).with_context(jakh_reviewed_version=notice.version).action_approve()

    def events(self, call, operation):
        return self.env['jakh.audit.event'].sudo().search([
            ('resource_model', '=', call._name), ('resource_id', '=', call.id),
            ('operation', '=', 'meeting_recording.' + operation)])

    def member(self, person):
        members = self.channel.sudo().channel_member_ids
        if person._name == 'mail.guest':
            return members.filtered(lambda member: member.guest_id == person)
        return members.filtered(lambda member: member.partner_id == person.partner_id)

    def join(self, *people):
        """Start the call (the first join opens the call history) and add sessions."""
        for person in people:
            member = self.member(person)
            if not member.rtc_session_ids:
                user = person if person._name == 'res.users' else self.env.ref('base.public_user')
                self.env['discuss.channel.rtc.session'].with_user(user).sudo().create({'channel_member_id': member.id})
        return self.open_call()

    def open_call(self):
        return self.env['discuss.call.history'].sudo().search(
            [('channel_id', '=', self.channel.id), ('end_dt', '=', False)], limit=1)

    def call_ms(self, call, offset_ms=0):
        return int(call.start_dt.replace(tzinfo=UTC).timestamp() * 1000) + offset_ms

    def sfu_token(self, claims=None, channel=None):
        channel = channel or self.channel
        now = int(fields.Datetime.now().replace(tzinfo=UTC).timestamp())
        return jwt.sign({'iat': now, **(claims or {})}, discuss.get_derived_sfu_key(self.env, channel.id),
                        ttl=60, algorithm=jwt.Algorithm.HS256)

    def http(self, path, **kwargs):
        self.env.flush_all()
        response = self.url_open(path, **kwargs)
        self.env.invalidate_all()
        return response

    def sfu(self, call, endpoint='routing', *, starter=None, token=None, start=1_000, end=3_000, method='POST',
            **params):
        if token is None:
            token = self.sfu_token({'user_id': (starter or self.organiser).id})
        return self.http(f'/mail/rtc/recording/{call.id}/{endpoint}', method=method,
                         headers={'Authorization': f'Bearer {token}'},
                         params={'start_ms': self.call_ms(call, start), 'end_ms': self.call_ms(call, end), **params})

    def upload(self, contract, body=b'synthetic recording bytes', *, token=None, content_type=None):
        path = urlsplit(contract['destination']).path
        headers = dict(contract['headers'])
        if token is not None:
            headers['X-JAKH-Upload-Token'] = token
        if content_type is not None:
            headers['Content-Type'] = content_type
        return self.http(path, data=body, method='PUT', headers=headers)

    def managed_user(self, login, *, preset='technical_engineer', **values):
        """A user given access through Users & Access, as the owner would."""
        administrator = self.env['res.users'].search([('login', '=', 'qa.rec.sysadmin')], limit=1) or new_test_user(
            self.env, login='qa.rec.sysadmin', groups='base.group_system', context=CONTEXT)
        setup = self.env['jakh.access.setup'].with_user(administrator).create({
            'name': login, 'login': login, 'email': False, 'designation': 'QA site engineer', 'lang': 'en_US',
            'preset_id': self.env['jakh.access.preset'].search([('code', '=', preset)], limit=1).id,
            'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
            'project_scope': 'company', 'reason': 'Synthetic meeting recording test', **values})
        setup.action_preview()
        setup.action_apply()
        return self.env['res.users'].search([('login', '=', login)])

    def recording(self, call, *, starter=None, start=1_000, end=3_000, body=b'synthetic recording'):
        """A published recording, as the upload and completion routes leave it."""
        starter = starter or self.organiser
        channel = call.channel_id
        artifact = server(self.env['mail.call.artifact'].sudo()).create({
            'discuss_call_history_id': call.id, 'recording_started_by_id': starter.id,
            'recording_upload_pending': True, 'start_ms': start, 'end_ms': end,
            'jakh_company_id': (channel.jakh_company_id or starter.company_id).id,
            'jakh_project_id': channel.jakh_project_id.id or False, 'jakh_mimetype': 'video/mp4',
            'jakh_upload_received': True})
        self.env['ir.attachment'].sudo().create({
            'name': f'call_history_{call.id}_recording_{artifact.id}.mp4', 'res_model': artifact._name,
            'res_id': artifact.id, 'mimetype': 'video/mp4', 'raw': BinaryBytes(body)})
        artifact.invalidate_recordset(['media_id'])
        artifact._jakh_publish()
        # Without the server marker, as any later caller holds it.
        return self.env['mail.call.artifact'].browse(artifact.id)

    def rpc_as(self, person, route, params):
        """A JSON-RPC call from this person's browser: a signed-in user or a guest."""
        self.env.flush_all()
        if person._name == 'mail.guest':
            self.authenticate(None, None)
            self.opener.cookies[person._cookie_name] = person._format_auth_cookie()
        else:
            self.authenticate(person.login, person.login)
        result = self.make_jsonrpc_request(route, params)
        self.env.invalidate_all()
        return result

    def consent(self, person, call, decision, *, at=None):
        """A consent row as the consent route records it, optionally at a given time."""
        version = self.env.ref('jakh_meeting.recording_notice').approved_version_id
        user = person if person._name == 'res.users' else None
        consent = self.env['jakh.meeting.recording.consent']._jakh_record(
            call, self.member(person), decision, version, user)
        if at:
            self.env.flush_all()
            self.env.cr.execute('UPDATE jakh_meeting_recording_consent SET decided_at = %s WHERE id = %s',
                                [at, consent.id])
            consent.invalidate_recordset()
        return consent
