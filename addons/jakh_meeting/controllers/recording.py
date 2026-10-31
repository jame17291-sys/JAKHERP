# The recording destination and completion follow the contract of Odoo S.A.'s
# cloud_storage addon (cloud_storage/controllers/rtc.py, LGPL-3, copyright Odoo
# S.A.), adapted to the JAKH filestore. See Odoo's LICENSE file for full copyright
# and licensing details.
"""Recording routes: the SFU's upload slot, upload and completion, and the
meeting's consent, announcement and observation calls.

The SFU reaches /mail/rtc/recording/<id>/routing and /complete, and the upload
route, only through the internal listener (channel._get_recording_address).
Every wrong upload case answers 404, so the route reveals nothing.
"""
import hashlib
import hmac
import json
import logging
import re
import secrets
from datetime import timedelta

import psycopg2.errors
from werkzeug.exceptions import BadRequest, NotFound, RequestEntityTooLarge

from odoo import fields
from odoo.http import Response, request, route

from odoo.addons.mail.controllers.discuss.rtc import RtcController, _check_jwt
from odoo.addons.mail.tools.discuss import mail_route

from ..models.policy import (AUDIT_PREFIX, audit, max_upload_bytes, recording_ready, recording_switched_on,
                             retention_days, server, upload_base_url, view_as_session)

_logger = logging.getLogger(__name__)

MEDIA_TYPE = re.compile(r'(audio|video)/[a-z0-9][a-z0-9.+-]{0,63}')
EXTENSIONS = {'video/mp4': 'mp4', 'video/webm': 'webm', 'audio/ogg': 'ogg', 'audio/webm': 'weba',
              'audio/mp4': 'm4a', 'audio/mpeg': 'mp3'}
UPLOAD_TOKEN_HEADER = 'X-JAKH-Upload-Token'
UPLOAD_WINDOW = timedelta(hours=2)
# The SFU starts recording just after the starter's announcement; allow for clock
# differences between the SFU and this server.
ANNOUNCE_TOLERANCE = timedelta(seconds=30)
ANNOUNCE_REPEAT_WINDOW = timedelta(seconds=30)
STOP_CODES = {'recording_timeout', 'disk_space_exhausted', 'recording_failed'}
CHUNK = 1024 * 1024


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _not_found():
    return Response(status=404)


class _HashingReader:
    """Read the request body in chunks: count, hash and stop at the size limit."""

    def __init__(self, stream, limit):
        self.stream, self.limit = stream, limit
        self.size, self.sha256 = 0, hashlib.sha256()

    def read(self, size=-1):
        chunk = self.stream.read(CHUNK if size is None or size < 0 else min(size, CHUNK))
        self.size += len(chunk)
        if self.size > self.limit:
            raise RequestEntityTooLarge()
        self.sha256.update(chunk)
        return chunk


def _audit_refusal(env, company, operation, resource, details):
    """Refusals raise 404 and roll back the request, so they are logged in their own transaction."""
    _logger.info('Meeting recording refused: %s %s', operation, details.get('reason'))
    try:
        with env.registry.cursor() as cr:
            audit(env(cr=cr, su=True), company, operation, resource, details)
    except Exception:  # noqa: BLE001 - logging a refusal must never mask it
        _logger.warning('Could not log a meeting recording refusal', exc_info=True)


def _open_call(channel):
    # sudo: discuss.call.history - the current call of a channel the caller belongs to.
    return channel.env['discuss.call.history'].sudo().search(
        [('channel_id', '=', channel.id), ('end_dt', '=', False)], order='start_dt desc, id desc', limit=1)


def _self_member(channel_id):
    try:
        channel_id = int(channel_id)
    except (TypeError, ValueError):
        raise NotFound() from None
    member = request.env['discuss.channel.member'].search([('channel_id', '=', channel_id), ('is_self', '=', True)])
    if not member:
        raise NotFound()
    return member


def _current_notice(env):
    notice = env['jakh.meeting.recording.notice'].sudo()._jakh_current()
    return notice if notice.state == 'approved' and notice.approved_version_id else notice.browse()


def _member_key(member):
    return {'partner_id': member.partner_id.id} if member.partner_id else {'guest_id': member.guest_id.id}


def _caller_refusal(member):
    """Demonstration users and View-as sessions never consent or record (critique B20)."""
    if member.partner_id:
        user = request.env.user
        if user.jakh_view_as_demo or view_as_session(user):
            return 'demonstration_user'
    return None


def _body_stream():
    # Odoo's request facade exposes the body only as a whole (data, get_data()),
    # which would load a 0.3-1 GB recording into one worker. Read the wrapped
    # werkzeug request's stream instead; it still enforces max_content_length.
    return request.httprequest._HTTPRequest__wrapped.stream


def _max_upload(controller):
    return max_upload_bytes(request.env)


class JakhRecordingRtcController(RtcController):

    # ------------------------------------------------------------------
    # SFU callbacks

    def _get_recording_destination(self, call_history, start_ms, end_ms, mimetype='application/octet-stream',
                                   user_id=None):
        """Allocate one upload for an SFU recording, after checking the policy again."""
        env = call_history.env
        channel = call_history.channel_id
        if not recording_switched_on(env) or not recording_ready(env):
            _audit_refusal(env, channel.jakh_company_id, 'upload_refused', call_history, {'reason': 'not_ready'})
            raise NotFound()
        if not MEDIA_TYPE.fullmatch(mimetype or ''):
            raise BadRequest()
        start_ms, end_ms = self._get_recording_offsets(call_history, start_ms, end_ms)
        starter = env['res.users'].browse(user_id).exists() if user_id else env['res.users']
        # A call token lives for hours: the policy may have changed since the starter joined (critique B15).
        refusal = channel._jakh_recording_refusal(starter) if starter else 'no_starter'
        if refusal:
            _audit_refusal(env, channel.jakh_company_id, 'upload_refused', call_history,
                           {'reason': refusal, 'user_id': user_id or False})
            raise NotFound()
        started_at = call_history.start_dt + timedelta(milliseconds=start_ms)
        announced = env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', AUDIT_PREFIX + 'start_announced'), ('resource_model', '=', call_history._name),
            ('resource_id', '=', call_history.id), ('actor_id', '=', starter.id),
            ('create_date', '<=', started_at + ANNOUNCE_TOLERANCE)], limit=1)
        token = secrets.token_urlsafe(32)
        company = channel.jakh_company_id or starter.company_id
        artifact = server(env['mail.call.artifact'].sudo()).create({
            'discuss_call_history_id': call_history.id, 'recording_started_by_id': starter.id,
            'recording_upload_pending': True, 'start_ms': start_ms, 'end_ms': end_ms,
            'jakh_company_id': company.id, 'jakh_project_id': channel.jakh_project_id.id or False,
            'jakh_unannounced': not announced, 'jakh_mimetype': mimetype,
            'jakh_upload_token_hash': _token_hash(token),
            'jakh_upload_expires_at': fields.Datetime.now() + UPLOAD_WINDOW,
        })
        artifact._jakh_refresh_viewers()
        audit(env, company, 'upload_allocated', artifact,
              {'call_history_id': call_history.id, 'mimetype': mimetype, 'unannounced': not announced})
        self._post_stop_notice(channel, starter.name, not announced)
        return {
            'destination': f'{upload_base_url(env)}/jakh/meeting/recording/upload/{artifact.id}',
            'method': 'PUT',
            'headers': {UPLOAD_TOKEN_HEADER: token, 'Content-Type': mimetype},
            'response_status': 204,
            'requires_completion': True,
        }

    def _post_stop_notice(self, channel, name, unannounced):
        texts = {}
        for lang in ('en_US', 'ar_001'):
            env = channel.with_context(lang=lang).env
            text = env._('Recording by %(name)s stopped. It will be listed in Call History once it is processed.',
                         name=name)
            if unannounced:
                text += ' ' + env._('This recording was not announced in the meeting before it started.')
            texts[lang] = text
        channel._jakh_post_recording_notice(texts['en_US'], texts['ar_001'])

    @route('/mail/rtc/recording/<int:call_history_id>/complete', type='http', auth='public', methods=['POST'],
           cors='*', csrf=False)
    def complete_recording(self, call_history_id, start_ms, end_ms):
        """Publish an uploaded recording or answer 404 for an unknown or not yet uploaded one."""
        # sudo: discuss.call.history - the channel JWT authenticates the SFU callback below.
        call_history = self.env['discuss.call.history'].sudo().search([('id', '=', call_history_id)])
        _check_jwt(request, call_history.channel_id)
        start_ms, end_ms = self._get_recording_offsets(call_history, start_ms, end_ms)
        artifact = call_history.env['mail.call.artifact'].sudo().search([
            ('discuss_call_history_id', '=', call_history.id), ('start_ms', '=', start_ms), ('end_ms', '=', end_ms),
        ]).filtered(lambda candidate: candidate.jakh_upload_received)
        if not artifact:
            raise NotFound()
        if artifact.recording_upload_pending:
            artifact._jakh_publish()
        return Response(status=204)

    # ------------------------------------------------------------------
    # Upload, internal listener only

    @route('/jakh/meeting/recording/upload/<int:artifact_id>', type='http', auth='public', methods=['PUT'],
           csrf=False, save_session=False, max_content_length=_max_upload)
    def upload_recording(self, artifact_id, **_kwargs):
        env = request.env(su=True)
        token = request.httprequest.headers.get(UPLOAD_TOKEN_HEADER) or ''
        if not token or not recording_switched_on(env) or not recording_ready(env):
            return _not_found()
        try:
            # Two uploads with the same token never both succeed (critique B24).
            with env.cr.savepoint():
                env.cr.execute('SELECT id FROM mail_call_artifact WHERE id = %s FOR UPDATE NOWAIT', [artifact_id])
        except psycopg2.errors.LockNotAvailable:
            return _not_found()
        artifact = env['mail.call.artifact'].browse(artifact_id).exists()
        if (not artifact or not artifact.recording_upload_pending or artifact.jakh_upload_received
                or not artifact.jakh_upload_token_hash or not artifact.jakh_upload_expires_at
                or artifact.jakh_upload_expires_at < fields.Datetime.now()
                or not hmac.compare_digest(artifact.jakh_upload_token_hash, _token_hash(token))):
            return _not_found()
        if request.httprequest.mimetype != artifact.jakh_mimetype:
            return Response(status=415)
        limit = max_upload_bytes(env)
        if (request.httprequest.content_length or 0) > limit:
            return Response(status=413)
        call = artifact.discuss_call_history_id
        extension = EXTENSIONS.get(artifact.jakh_mimetype, 'bin')
        try:
            # Streamed to the filestore's own upload folder on the data volume, never
            # the system temporary directory, and hashed on the way (critique A10).
            reader = _HashingReader(_body_stream(), limit)
            env['ir.attachment']._upload_file(reader, {
                'name': f'call_history_{call.id}_recording_{artifact.id}.{extension}',
                'res_model': 'mail.call.artifact', 'res_id': artifact.id,
                'mimetype': artifact.jakh_mimetype, 'public': False,
            })
        except RequestEntityTooLarge:
            return Response(status=413)
        server(artifact).write({'jakh_upload_received': True, 'jakh_upload_token_hash': False,
                                'jakh_size_bytes': reader.size, 'jakh_sha256': reader.sha256.hexdigest()})
        # media_id is computed from attachments rather than an inverse relation.
        artifact.invalidate_recordset(['media_id'])
        artifact.modified(['media_id'])
        audit(env, artifact.jakh_company_id, 'upload_received', artifact,
              {'size': reader.size, 'sha256': artifact.jakh_sha256})
        return Response(status=204)

    # ------------------------------------------------------------------
    # Meeting participants

    @mail_route('/jakh/meeting/recording/state', methods=['POST'], type='jsonrpc', auth='public')
    def recording_state(self, channel_id):
        """What this participant needs before and during a recording."""
        member = _self_member(channel_id)
        channel = member.channel_id
        env = request.env
        call = _open_call(channel)
        notice = _current_notice(env)
        version = notice.approved_version_id
        decision = False
        if call and version:
            decision = env['jakh.meeting.recording.consent']._jakh_latest(call, member, version).decision or False
        lang = (member.partner_id.lang or member.guest_id.lang or env.lang or 'en_US')
        announcer, active_hint = self._recording_hints(call)
        return {
            'call_history_id': call.id or False,
            'enabled': bool(recording_switched_on(env) and recording_ready(env)),
            'decision': decision,
            'may_consent': not _caller_refusal(member),
            'notice': {
                'version_id': version.id, 'version': version.version, 'text': notice._jakh_text(lang),
                'text_en': version.text_en, 'text_ar': version.text_ar,
            } if version else False,
            'retention_days': retention_days(env),
            'announced_by': announcer,
            'recording_hint': active_hint,
        }

    def _recording_hints(self, call):
        """Who announced the latest recording, and whether participants last reported one running.

        Both come from participants' browsers, so they only make a client more cautious."""
        if not call:
            return False, False
        events = request.env['jakh.audit.event'].sudo().search([
            ('resource_model', '=', call._name), ('resource_id', '=', call.id),
            ('operation', 'in', [AUDIT_PREFIX + name for name in ('start_announced', 'observed_start', 'observed_stop')]),
        ], order='id desc', limit=20)
        announced = events.filtered(lambda event: event.operation == AUDIT_PREFIX + 'start_announced')[:1]
        latest = events[:1]
        return (announced.actor_id.name or False,
                bool(latest and latest.operation in (AUDIT_PREFIX + 'start_announced', AUDIT_PREFIX + 'observed_start')))

    @mail_route('/jakh/meeting/recording/consent', methods=['POST'], type='jsonrpc', auth='public')
    def recording_consent(self, channel_id, decision, notice_version_id):
        member = _self_member(channel_id)
        if decision not in ('agreed', 'declined'):
            raise BadRequest()
        if _caller_refusal(member):
            raise NotFound()
        # sudo: discuss.channel.member - the caller's own sessions in this call.
        if not member.sudo().rtc_session_ids:
            raise NotFound()
        call = _open_call(member.channel_id)
        version = _current_notice(request.env).approved_version_id
        if not call or not version or version.id != notice_version_id:
            raise NotFound()
        user = request.env.user if member.partner_id else None
        consent = request.env['jakh.meeting.recording.consent']._jakh_record(call, member, decision, version, user)
        # Existing recordings are never opened to a later agreement (critique B12).
        return {'decision': consent.decision, 'call_history_id': call.id}

    @route('/jakh/meeting/recording/announce', methods=['POST'], type='jsonrpc', auth='user')
    def recording_announce(self, channel_id, action):
        member = _self_member(channel_id)
        channel = member.channel_id
        env = request.env
        call = _open_call(channel)
        if action not in ('start', 'start_failed') or not call:
            raise NotFound()
        company = channel.sudo().jakh_company_id or env.user.company_id
        if action == 'start_failed':
            audit(env, company, 'start_failed', call, {})
            return {'ok': True}
        # sudo: discuss.channel.member - the caller's own sessions in this call.
        refusal = channel._jakh_recording_refusal(env.user) or (None if member.sudo().rtc_session_ids else 'not_in_call')
        version = _current_notice(env).approved_version_id
        if refusal or not version:
            audit(env, company, 'start_refused', call, {'reason': refusal or 'not_ready'})
            return {'ok': False, 'reason': refusal or 'not_ready'}
        request.env['jakh.meeting.recording.consent']._jakh_record(call, member, 'agreed', version, env.user)
        recent = env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', AUDIT_PREFIX + 'start_announced'), ('resource_model', '=', call._name),
            ('resource_id', '=', call.id), ('actor_id', '=', env.uid),
            ('create_date', '>=', fields.Datetime.now() - ANNOUNCE_REPEAT_WINDOW)], limit=1)
        if not recent:
            audit(env, company, 'start_announced', call, {'channel_id': channel.id})
            texts = {lang: channel.with_context(lang=lang).env._(
                'Recording started by %(name)s. Everyone in the call is asked for consent before being recorded.',
                name=env.user.name) for lang in ('en_US', 'ar_001')}
            channel._jakh_post_recording_notice(texts['en_US'], texts['ar_001'])
            # Participants who have not agreed stop sending before the SFU starts recording.
            channel.sudo()._bus_send('jakh_meeting/recording_announced',
                                     {'channel_id': channel.id, 'call_history_id': call.id, 'by': env.user.name})
        return {'ok': True, 'decision': 'agreed', 'notice_version_id': version.id}

    @mail_route('/jakh/meeting/recording/observed', methods=['POST'], type='jsonrpc', auth='public')
    def recording_observed(self, channel_id, state, stop_code=None):
        """A participant's browser reports the SFU's recording state. Logged only (critique B14)."""
        member = _self_member(channel_id)
        # sudo: discuss.channel.member - the caller's own sessions in this call.
        if not member.sudo().rtc_session_ids:
            raise NotFound()
        call = _open_call(member.channel_id)
        if not call:
            raise NotFound()
        operation = AUDIT_PREFIX + ('observed_start' if state else 'observed_stop')
        reporter = _member_key(member)
        previous = request.env['jakh.audit.event'].sudo().search([
            ('resource_model', '=', call._name), ('resource_id', '=', call.id),
            ('operation', 'in', [AUDIT_PREFIX + 'observed_start', AUDIT_PREFIX + 'observed_stop'])],
            order='id desc', limit=100)
        for event in previous:
            details = json.loads(event.details or '{}')
            if all(details.get(key) == value for key, value in reporter.items()):
                if event.operation == operation:
                    return {'logged': False}
                break
        details = dict(reporter, stop_code=stop_code if stop_code in STOP_CODES else False)
        company = member.channel_id.sudo().jakh_company_id or request.env.company
        audit(request.env, company, operation.removeprefix(AUDIT_PREFIX), call, details)
        return {'logged': True}
