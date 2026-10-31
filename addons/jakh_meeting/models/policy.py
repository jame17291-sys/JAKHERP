"""Meeting recording policy: settings, readiness and the shared server helpers.

Recording itself happens in the Odoo SFU media server. JAKH decides who may
record, gives the SFU an upload destination and keeps consent, scope, retention
and legal hold. Recording is off until an administrator switches it on, and it
works only while every readiness check below passes. Readiness never reveals
configured values.
"""
import os
from urllib.parse import urlsplit

from odoo.http import request

from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER
from odoo.addons.mail.tools import discuss

ENABLED = 'jakh_meeting.recording_enabled'
RETENTION_DAYS = 'jakh_meeting.retention_days'
REQUIRE_EVENT_FLAG = 'jakh_meeting.require_event_flag'
UPLOAD_BASE_URL = 'jakh_meeting.upload_base_url'
MAX_UPLOAD_MB = 'jakh_meeting.max_upload_mb'
DEFAULT_RETENTION_DAYS = 90
DEFAULT_MAX_UPLOAD_MB = 1024
# Attachment sizes are 32-bit integer columns (ir.attachment.file_size): stay below 2 GiB.
LARGEST_UPLOAD_MB = 2047
RECORDER_GROUP = 'jakh_meeting.group_meeting_recorder'
ADMIN_GROUP = 'jakh_meeting.group_meeting_recording_admin'
# jakh_branding's View-as session key (controllers/view_as.py).
VIEW_AS_SESSION_KEY = 'jakh_view_as'
# Module-private marker for server-side writes. An object cannot travel through
# RPC, so a client cannot forge it in a context.
SERVER = object()
AUDIT_PREFIX = 'meeting_recording.'


def server(records):
    """The records with the server-write marker in their context."""
    return records.with_context(jakh_meeting_server=SERVER)


def is_server(records):
    return records.env.context.get('jakh_meeting_server') is SERVER


def audit(env, company, operation, resource, details=None):
    """Append an immutable JAKH business event (jakh.audit.event)."""
    company = company or env.company
    return env['jakh.audit.event']._append(company, AUDIT_PREFIX + operation, resource, details)


def parameters(env):
    return env['ir.config_parameter'].sudo()


def retention_days(env):
    days = parameters(env).get_int(RETENTION_DAYS) or DEFAULT_RETENTION_DAYS
    return min(max(days, 1), 3650)


def max_upload_bytes(env):
    megabytes = parameters(env).get_int(MAX_UPLOAD_MB) or DEFAULT_MAX_UPLOAD_MB
    return min(max(megabytes, 1), LARGEST_UPLOAD_MB) * 1024 * 1024


def upload_base_url(env):
    """The internal base URL the SFU calls back and uploads to, or '' when unusable."""
    value = (parameters(env).get_str(UPLOAD_BASE_URL) or '').strip().rstrip('/')
    try:
        parts = urlsplit(value)
    except ValueError:
        return ''
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.query or parts.fragment \
            or parts.username or parts.password:
        return ''
    return value


def readiness(env):
    """Each check with a label and whether it passes. Values are never included."""
    params = parameters(env)
    notice = env['jakh.meeting.recording.notice'].sudo()._jakh_current()
    return [
        {'key': 'sfu_url', 'ok': bool(discuss.get_sfu_url(env)),
         'label': env._('The recording server (SFU) address is configured.')},
        {'key': 'sfu_key', 'ok': bool(os.getenv('ODOO_SFU_KEY')),
         'label': env._('The recording server key is provided by the server environment.')},
        {'key': 'sfu_key_database', 'ok': not params.get_str('mail.sfu_server_key'),
         'label': env._('No recording server key is stored in the database.')},
        {'key': 'notice', 'ok': bool(notice.approved_version_id and notice.state == 'approved'),
         'label': env._('The recording notice is approved.')},
        {'key': 'upload_base', 'ok': bool(upload_base_url(env)),
         'label': env._('The internal upload address is set.')},
        {'key': 'filestore', 'ok': env['ir.attachment']._storage() == 'file',
         'label': env._('Attachments are kept in the file store.')},
        {'key': 'not_demonstration', 'ok': not params.get_bool(DEMONSTRATION_PARAMETER),
         'label': env._('This is not a demonstration database.')},
    ]


def recording_ready(env):
    return all(check['ok'] for check in readiness(env))


def recording_switched_on(env):
    return parameters(env).get_bool(ENABLED)


def view_as_session(user):
    """Whether the current browser session is a View-as session of this user."""
    try:
        session = request.session if request else None
    except RuntimeError:
        session = None
    return bool(session and session.get(VIEW_AS_SESSION_KEY) and session.uid == user.id)


def personal_refusal(user):
    """Why this user may never record or consent here, or None.

    Read-only managed users, demonstration users and View-as sessions are refused
    everywhere (critique B16, B20)."""
    if not user or not user.active or not user._is_internal():
        return 'not_internal'
    if user.jakh_view_as_demo or view_as_session(user):
        return 'demonstration_user'
    if user.jakh_access_managed and user.jakh_access_readonly:
        return 'read_only'
    return None
