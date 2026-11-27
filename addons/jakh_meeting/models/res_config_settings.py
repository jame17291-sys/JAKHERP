from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .policy import (DEFAULT_MAX_UPLOAD_MB, DEFAULT_RETENTION_DAYS, ENABLED, LARGEST_UPLOAD_MB, MAX_UPLOAD_MB,
                     REQUIRE_EVENT_FLAG, RETENTION_DAYS, UPLOAD_BASE_URL, audit, readiness)


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_meeting_recording_enabled = fields.Boolean(
        string='Meeting recording', config_parameter=ENABLED,
        help='Lets people in "Record meetings" record video calls through the recording server. Off by default.')
    jakh_meeting_retention_days = fields.Integer(
        string='Keep recordings for (days)', config_parameter=RETENTION_DAYS, default=DEFAULT_RETENTION_DAYS,
        help='New recordings are deleted this many days after they are published, unless on legal hold.')
    jakh_meeting_require_event_flag = fields.Boolean(
        string='Only meetings marked "Recording may be requested"', config_parameter=REQUIRE_EVENT_FLAG)
    jakh_meeting_upload_base_url = fields.Char(
        string='Internal upload address', config_parameter=UPLOAD_BASE_URL, groups='base.group_system',
        help='Address of the internal listener that only the recording server can reach, for example '
             'http://jakh-recording-gateway:8082. The recording server calls back and uploads there.')
    jakh_meeting_max_upload_mb = fields.Integer(
        string='Largest recording (MB)', config_parameter=MAX_UPLOAD_MB, default=DEFAULT_MAX_UPLOAD_MB)
    jakh_meeting_readiness = fields.Html(string='Recording readiness', compute='_compute_jakh_meeting_readiness',
                                         sanitize=False)

    @api.depends('jakh_meeting_recording_enabled')
    def _compute_jakh_meeting_readiness(self):
        checks = {line['key']: line['ok'] for line in readiness(self.env)}
        # Describe the actual state, never "Missing" followed by a success claim.
        rows = (
            ('sfu_url', self.env._('Recording server'), self.env._('Configured'),
             self.env._('Hosting setup required: configure the recording server address.')),
            ('sfu_key', self.env._('Server authentication'), self.env._('Provided by the hosting environment'),
             self.env._('Hosting setup required: provide the server key through the environment.')),
            ('sfu_key_database', self.env._('Key storage'), self.env._('No server key stored in the database'),
             self.env._('Remove the database-stored server key and use the hosting environment.')),
            ('notice', self.env._('Recording notice'), self.env._('Approved'),
             self.env._('Review and approve the recording notice.')),
            ('upload_base', self.env._('Recording uploads'), self.env._('Internal upload address configured'),
             self.env._('Hosting setup required: configure the internal upload address.')),
            ('filestore', self.env._('Recording storage'), self.env._('File store enabled'),
             self.env._('Hosting setup required: enable file-store attachment storage.')),
        )
        demo = not checks['not_demonstration']
        ready = all(checks.values())
        if demo:
            title = self.env._('Live recording is disabled in this demo')
            summary = self.env._('This public demo does not capture or upload recordings. Use the sample notices, consents and recording events below to explore the workflow.')
        elif ready:
            title = self.env._('Recording setup is ready')
            summary = self.env._('Recording can be enabled. Only authorised meeting organisers and recording administrators can start it, after participant consent.')
        else:
            title = self.env._('Recording setup is incomplete')
            summary = self.env._('Complete the setup tasks below before enabling live recording. Hosting tasks are handled by your system administrator.')
        entries = Markup('').join(
            Markup('<div class="jakh-recording-check"><dt>%s</dt><dd class="%s">%s</dd></div>') % (
                escape(label), 'jakh-recording-check-ready' if checks[key] else 'jakh-recording-check-pending',
                escape(done if checks[key] else pending))
            for key, label, done, pending in rows)
        html = Markup('<section class="jakh-recording-readiness"><p class="fw-bold mb-1">%s</p>'
                      '<p class="mb-3">%s</p><dl class="mb-0">%s</dl></section>') % (
                          escape(title), escape(summary), entries)
        for settings in self:
            settings.jakh_meeting_readiness = html

    @api.constrains('jakh_meeting_retention_days', 'jakh_meeting_max_upload_mb')
    def _check_jakh_meeting_limits(self):
        for settings in self:
            if not 1 <= settings.jakh_meeting_retention_days <= 3650:
                raise ValidationError(self.env._('Keep recordings for 1 to 3650 days.'))
            if not 1 <= settings.jakh_meeting_max_upload_mb <= LARGEST_UPLOAD_MB:
                raise ValidationError(self.env._('The largest recording must be 1 to 2047 MB.'))

    def set_values(self):
        parameters = self.env['ir.config_parameter'].sudo()
        was_enabled = parameters.get_bool(ENABLED)
        super().set_values()
        enabled = parameters.get_bool(ENABLED)
        if enabled and not was_enabled and not all(line['ok'] for line in readiness(self.env)):
            raise UserError(self.env._('Meeting recording cannot be switched on until every readiness check passes.'))
        if enabled != was_enabled:
            audit(self.env, self.env.company, 'switched_on' if enabled else 'switched_off',
                  self.env['jakh.meeting.recording.notice'].sudo()._jakh_current(), {})
