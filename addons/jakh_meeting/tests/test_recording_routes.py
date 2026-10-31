"""The SFU's side: upload slot, upload and completion, with a simulated SFU."""
from datetime import timedelta
import hashlib
import json

import requests
from werkzeug.exceptions import NotFound

from odoo import fields
from odoo.tests import tagged
from odoo.tools.misc import mute_logger

from ..controllers.recording import JakhRecordingRtcController
from ..models import policy
from .common import UPLOAD_BASE, RecordingCase

VIDEO = b'\x00\x00\x00\x18ftypmp42' + b'synthetic-video-frame' * 64


@tagged('post_install', '-at_install', 'jakh')
class TestRecordingRoutes(RecordingCase):

    def setUp(self):
        super().setUp()
        self.call = self.join(self.organiser, self.participant, self.latecomer, self.guest)

    def artifacts(self):
        return self.env['mail.call.artifact'].sudo().search([('discuss_call_history_id', '=', self.call.id)])

    @mute_logger('odoo.addons.jakh_meeting.controllers.recording', 'odoo.http')
    def test_routing_refusals_allocate_nothing(self):
        session_token = self.sfu_token({'session_id': 1})
        cases = [
            ('no token', {'token': ''}, 404),
            ('browser session token', {'token': session_token}, 404),
            ('not media', {'mimetype': 'text/plain'}, 400),
            ('media type with parameters', {'mimetype': 'video/mp4; codecs=av1'}, 400),
            ('starter without the group', {'mimetype': 'video/mp4', 'starter': self.participant}, 404),
        ]
        for label, kwargs, status in cases:
            with self.subTest(label):
                self.assertEqual(self.sfu(self.call, **kwargs).status_code, status)
        self.parameters.set_bool(policy.ENABLED, False)
        self.assertEqual(self.sfu(self.call, mimetype='video/mp4').status_code, 404, 'Switched off')
        self.parameters.set_bool(policy.ENABLED, True)
        self.assertEqual(self.sfu(self.call, method='GET', mimetype='video/mp4').status_code, 405)
        self.assertFalse(self.artifacts())

    @mute_logger('odoo.addons.jakh_meeting.controllers.recording')
    def test_policy_is_checked_again_when_the_sfu_asks(self):
        # The call token was issued while allowed; the group is then removed (critique B15).
        self.organiser.write({'group_ids': [(3, self.env.ref('jakh_meeting.group_meeting_recorder').id)]})
        self.assertEqual(self.sfu(self.call, mimetype='video/mp4').status_code, 404)
        self.assertFalse(self.artifacts())

    def test_unannounced_recording_is_flagged_and_posted(self):
        response = self.sfu(self.call, mimetype='video/mp4')
        self.assertEqual(response.status_code, 200)
        artifact = self.artifacts()
        self.assertTrue(artifact.jakh_unannounced, 'No announcement from the SFU-signed starter')
        message = self.channel.message_ids[:1]
        self.assertIn('not announced', message.body)
        self.assertIn('dir="rtl"', message.body, 'Notices carry both languages')

    @mute_logger('odoo.addons.jakh_meeting.controllers.recording')
    def test_refusals_are_logged(self):
        # Through HTTP the refusal's own transaction is undone with the test request, so the
        # SFU callback is called directly. (assertRaises clears the traceback frames, which
        # also undoes the test cursor of that transaction, hence the plain try.)
        try:
            JakhRecordingRtcController()._get_recording_destination(
                self.call, self.call_ms(self.call, 1_000), self.call_ms(self.call, 3_000), 'video/mp4',
                user_id=self.participant.id)
        except NotFound:
            pass
        else:
            self.fail('A starter without the group gets no upload slot')
        refused = self.events(self.call, 'upload_refused')
        self.assertEqual(len(refused), 1)
        self.assertEqual(json.loads(refused.details), {'reason': 'no_group', 'user_id': self.participant.id})
        self.assertFalse(self.artifacts())

    def test_only_the_starters_own_recent_announcement_counts(self):
        start = {'channel_id': self.channel.id, 'action': 'start'}
        # Another person allowed to record announced; the organiser's recording was not announced.
        self.member(self.recorder).sudo().channel_role = 'admin'
        self.join(self.recorder)
        self.assertTrue(self.rpc_as(self.recorder, '/jakh/meeting/recording/announce', start)['ok'])
        self.assertEqual(self.sfu(self.call, mimetype='video/mp4').status_code, 200)
        self.assertTrue(self.artifacts().jakh_unannounced)
        # The organiser announced half an hour before a later recording: that does not cover it.
        self.assertTrue(self.rpc_as(self.organiser, '/jakh/meeting/recording/announce', start)['ok'])
        self.env.flush_all()
        self.env.cr.execute("UPDATE jakh_audit_event SET create_date = create_date - interval '30 minutes' "
                            "WHERE operation = 'meeting_recording.start_announced' AND resource_id = %s", [self.call.id])
        self.env.invalidate_all()
        self.assertEqual(self.sfu(self.call, mimetype='video/mp4', start=5_000, end=7_000).status_code, 200)
        later = self.artifacts().filtered(lambda artifact: artifact.start_ms == 5_000)
        self.assertTrue(later.jakh_unannounced)
        self.assertIn('not announced', self.channel.message_ids[:1].body)

    def test_full_recording_flow(self):
        # The starter announces; the participant agrees during the recording, the
        # latecomer only after it ended, the guest declines.
        announce = self.rpc_as(self.organiser, '/jakh/meeting/recording/announce',
                               {'channel_id': self.channel.id, 'action': 'start'})
        self.assertTrue(announce['ok'])
        self.consent(self.participant, self.call, 'agreed', at=self.call.start_dt + timedelta(milliseconds=2_000))
        self.consent(self.latecomer, self.call, 'agreed', at=self.call.start_dt + timedelta(minutes=5))
        self.consent(self.guest, self.call, 'declined')
        response = self.sfu(self.call, mimetype='video/mp4')
        self.assertEqual(response.status_code, 200)
        contract = response.json()
        artifact = self.artifacts()
        self.assertEqual(len(artifact), 1)
        self.assertEqual(contract['destination'], f'{UPLOAD_BASE}/jakh/meeting/recording/upload/{artifact.id}')
        self.assertEqual((contract['method'], contract['response_status'], contract['requires_completion']),
                         ('PUT', 204, True))
        self.assertEqual(contract['headers']['Content-Type'], 'video/mp4')
        token = contract['headers']['X-JAKH-Upload-Token']
        self.assertGreaterEqual(len(token), 32)
        self.assertNotEqual(artifact.jakh_upload_token_hash, token, 'Only the hash is stored')
        self.assertEqual(artifact.recording_started_by_id, self.organiser)
        self.assertTrue(artifact.recording_upload_pending)
        self.assertEqual((artifact.start_ms, artifact.end_ms), (1_000, 3_000))
        self.assertEqual((artifact.jakh_company_id, artifact.jakh_project_id), (self.company, self.project))
        self.assertFalse(artifact.jakh_unannounced)
        self.assertEqual(self.sfu(self.call, 'complete').status_code, 404, 'Nothing uploaded yet')

        # Upload: wrong token, wrong type and too large are refused; nothing is stored.
        self.assertEqual(self.upload(contract, VIDEO, token='x' * 43).status_code, 404)
        self.assertEqual(self.upload(contract, VIDEO, content_type='video/webm').status_code, 415)
        self.parameters.set_int(policy.MAX_UPLOAD_MB, 1)
        try:
            too_large = self.upload(contract, b'0' * (1024 * 1024 + 10)).status_code
        except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError):
            # The 413 is answered before the body is read, so the server may close the
            # connection while the client is still sending or reading the answer.
            too_large = 413
        # The server closed that connection; drop it so the next upload cannot reuse a dead socket.
        self.opener.close()
        self.assertEqual(too_large, 413)
        self.parameters.set_int(policy.MAX_UPLOAD_MB, 1024)
        self.assertFalse(artifact.media_id)
        self.assertEqual(self.upload(contract, VIDEO).status_code, 204)
        artifact.invalidate_recordset()
        self.assertTrue(artifact.jakh_upload_received)
        self.assertFalse(artifact.jakh_upload_token_hash)
        self.assertEqual(artifact.jakh_size_bytes, len(VIDEO))
        self.assertEqual(artifact.jakh_sha256, hashlib.sha256(VIDEO).hexdigest())
        media = artifact.media_id
        self.assertEqual((media.mimetype, media.raw.content, media.public), ('video/mp4', VIDEO, False))
        self.assertTrue(media.store_fname, 'Stored in the filestore')
        self.assertEqual(self.upload(contract, VIDEO).status_code, 404, 'A token works once')

        # Completion publishes once, to the starter and those who agreed before the end.
        self.assertEqual(self.sfu(self.call, 'complete').status_code, 204)
        artifact.invalidate_recordset()
        self.assertFalse(artifact.recording_upload_pending)
        self.assertEqual(artifact.jakh_expires_on, fields.Date.context_today(artifact) + timedelta(days=90))
        self.assertEqual(artifact.jakh_viewer_partner_ids, (self.organiser | self.participant).partner_id)
        self.call.invalidate_recordset()
        self.assertTrue(self.call.has_video)
        mail = self.env['mail.mail'].sudo().search([('model', '=', 'mail.call.artifact'), ('res_id', '=', artifact.id)])
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.recipient_ids, self.organiser.partner_id)
        self.assertIn('تسجيل', mail.subject, 'The Arabic-speaking starter gets an Arabic subject')
        self.assertIn(f'/odoo/discuss.call.history/{self.call.id}', mail.body_html)
        self.assertEqual(self.sfu(self.call, 'complete').status_code, 204, 'Repeated completion')
        self.assertEqual(self.env['mail.mail'].sudo().search_count(
            [('model', '=', 'mail.call.artifact'), ('res_id', '=', artifact.id)]), 1)
        operations = set(self.env['jakh.audit.event'].sudo().search([
            ('operation', '=like', 'meeting_recording.%')]).mapped('operation'))
        self.assertTrue({'meeting_recording.start_announced', 'meeting_recording.upload_allocated',
                         'meeting_recording.upload_received', 'meeting_recording.completed'} <= operations)

    def test_expired_upload_slot(self):
        contract = self.sfu(self.call, mimetype='audio/ogg').json()
        artifact = self.artifacts()
        self.env.flush_all()
        self.env.cr.execute('UPDATE mail_call_artifact SET jakh_upload_expires_at = %s WHERE id = %s',
                            [fields.Datetime.now() - timedelta(minutes=1), artifact.id])
        self.assertEqual(self.upload(contract, b'audio', content_type='audio/ogg').status_code, 404)
        self.parameters.set_bool(policy.ENABLED, False)
        self.env.cr.execute('UPDATE mail_call_artifact SET jakh_upload_expires_at = %s WHERE id = %s',
                            [fields.Datetime.now() + timedelta(minutes=10), artifact.id])
        self.assertEqual(self.upload(contract, b'audio', content_type='audio/ogg').status_code, 404,
                         'Switching recording off closes open upload slots')
