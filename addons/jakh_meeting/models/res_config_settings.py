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
        lines = readiness(self.env)
        ready, missing = self.env._('Ready'), self.env._('Missing')
        html = Markup('<ul class="list-unstyled mb-0">%s</ul>') % Markup('').join(
            Markup('<li><span class="%s">%s</span> %s</li>') % (
                'text-success' if line['ok'] else 'text-danger', ready if line['ok'] else missing, escape(line['label']))
            for line in lines)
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
