"""Recordings: scope, audience, retention and legal hold on the native call artifact.

Only the recording routes and the legal-hold actions change a recording. People
can watch it when they started it, or agreed to be recorded before it ended, or
administer recordings, always within company and project scope (ir.access.csv).
"""
from datetime import timedelta

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

from .policy import ADMIN_GROUP, audit, is_server, retention_days, server

DELETE_REASONS = frozenset({'deleted', 'expired', 'discarded', 'conversation_deleted'})


class MailCallArtifact(models.Model):
    _inherit = 'mail.call.artifact'

    jakh_company_id = fields.Many2one('res.company', string='Company', readonly=True, index='btree_not_null',
                                      ondelete='restrict')
    jakh_project_id = fields.Many2one('project.project', string='Project', readonly=True, index='btree_not_null',
                                      ondelete='restrict')
    jakh_viewer_partner_ids = fields.Many2many('res.partner', 'jakh_meeting_artifact_viewer_rel', 'artifact_id',
                                               'partner_id', string='Can watch', readonly=True)
    jakh_expires_on = fields.Date(string='Delete after', readonly=True, index='btree_not_null')
    jakh_legal_hold = fields.Boolean(string='Legal hold', readonly=True, groups=ADMIN_GROUP)
    jakh_legal_hold_reason = fields.Char(string='Legal hold reason', readonly=True, groups=ADMIN_GROUP)
    jakh_unannounced = fields.Boolean(string='Not announced in the meeting', readonly=True)
    jakh_mimetype = fields.Char(string='Recording media type', readonly=True, groups='base.group_system')
    jakh_upload_token_hash = fields.Char(string='Upload token hash', readonly=True, copy=False,
                                         groups='base.group_system')
    jakh_upload_expires_at = fields.Datetime(string='Upload link expires', readonly=True, copy=False,
                                             groups='base.group_system')
    jakh_upload_received = fields.Boolean(string='Upload received', readonly=True, copy=False)
    jakh_size_bytes = fields.Integer(string='Size (bytes)', readonly=True)
    jakh_sha256 = fields.Char(string='SHA-256', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_server(self):
            raise AccessError(self.env._('Recordings are created only by the recording server.'))
        return super().create(vals_list)

    def write(self, vals):
        # Viewers, scope, expiry, starter and timing are never edited by hand,
        # not even by administrators (critique B17).
        if not is_server(self):
            raise AccessError(self.env._('Recordings change only through the recording server and the legal hold actions.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _jakh_unlink_except_legal_hold(self):
        if any(self.sudo().mapped('jakh_legal_hold')):
            raise UserError(self.env._('A recording on legal hold cannot be deleted. Release the hold first.'))

    def unlink(self):
        reason = self.env.context.get('jakh_meeting_delete_reason') if is_server(self) else None
        reason = reason if reason in DELETE_REASONS else 'deleted'
        for artifact in self.sudo():
            audit(self.env, artifact.jakh_company_id, reason, artifact,
                  {'call_history_id': artifact.discuss_call_history_id.id, 'sha256': artifact.jakh_sha256 or False})
        return super().unlink()

    # ------------------------------------------------------------------
    # Audience

    def _jakh_end_datetime(self):
        self.ensure_one()
        return self.discuss_call_history_id.start_dt + timedelta(milliseconds=self.end_ms)

    def _jakh_viewer_partners(self):
        """The starter, plus every participant whose latest answer at the recording's
        end was to agree. A later agreement never opens an earlier recording
        (critique B12)."""
        self.ensure_one()
        end = self._jakh_end_datetime()
        consents = self.env['jakh.meeting.recording.consent'].sudo().search([
            ('call_history_id', '=', self.discuss_call_history_id.id), ('partner_id', '!=', False),
            ('decided_at', '<=', end)], order='decided_at desc, id desc')
        agreed = self.env['res.partner']
        for partner, answers in consents.grouped('partner_id').items():
            if answers[0].decision == 'agreed':
                agreed |= partner
        return self.recording_started_by_id.partner_id | agreed

    def _jakh_refresh_viewers(self):
        for artifact in self.sudo():
            server(artifact).write({'jakh_viewer_partner_ids': [Command.set(artifact._jakh_viewer_partners().ids)]})

    def _jakh_publish(self):
        """Publish an uploaded recording: viewers, expiry, availability and the starter's email."""
        for artifact in self.sudo():
            server(artifact).write({
                'recording_upload_pending': False,
                'jakh_expires_on': fields.Date.context_today(artifact) + timedelta(days=retention_days(self.env)),
                'jakh_upload_token_hash': False,
            })
            artifact._jakh_refresh_viewers()
            artifact.discuss_call_history_id._broadcast_recording_availability()
            artifact._send_recording_available_email()
            audit(self.env, artifact.jakh_company_id, 'completed', artifact,
                  {'call_history_id': artifact.discuss_call_history_id.id, 'expires_on': str(artifact.jakh_expires_on),
                   'viewers': len(artifact.jakh_viewer_partner_ids)})

    # ------------------------------------------------------------------
    # Email to the starter, in JAKH's own words (EN/AR)

    def _send_recording_available_email(self):
        mail_values = []
        for artifact in self:
            starter = artifact.recording_started_by_id
            partner = starter.partner_id
            if not partner or not artifact._is_recording_available():
                continue
            artifact = artifact.with_context(lang=partner.lang)
            call = artifact.discuss_call_history_id
            subject = artifact.env._('Meeting recording from “%(channel)s”', channel=call.channel_id.display_name)
            body = Markup('<h2>%s</h2><p>%s</p><p><a href="%s">%s</a></p>') % (
                subject,
                artifact.env._('Your meeting recording is available in JAKH ERP.'),
                f'{artifact.get_base_url()}/odoo/discuss.call.history/{call.id}',
                artifact.env._('View recording'),
            )
            body = artifact.env['mail.render.mixin']._render_encapsulate(
                'mail.mail_notification_light', body,
                add_context={'company': starter.company_id, 'record_name': subject}, context_record=artifact)
            mail_values.append({
                'auto_delete': True, 'body_html': body,
                'email_from': starter.company_id.email_formatted or starter.email_formatted,
                'model': artifact._name, 'res_id': artifact.id,
                'recipient_ids': [Command.link(partner.id)], 'subject': subject,
            })
        # sudo: mail.mail - recording callbacks queue mail for the authenticated starters.
        self.env['mail.mail'].sudo().create(mail_values)

    # ------------------------------------------------------------------
    # Legal hold, through logged methods only

    def _jakh_check_admin(self):
        if not self.env.user.has_group(ADMIN_GROUP):
            raise AccessError(self.env._('Only a meeting recording administrator can change a legal hold.'))

    def _jakh_set_legal_hold(self, reason):
        self._jakh_check_admin()
        reason = (reason or '').strip()
        if not reason:
            raise UserError(self.env._('Give the reason for the legal hold.'))
        self.check_access('read')
        for artifact in self.sudo():
            server(artifact).write({'jakh_legal_hold': True, 'jakh_legal_hold_reason': reason})
            audit(self.env, artifact.jakh_company_id, 'hold_set', artifact, {'reason': reason})
        return True

    def _jakh_clear_legal_hold(self):
        self._jakh_check_admin()
        self.check_access('read')
        for artifact in self.sudo().filtered('jakh_legal_hold'):
            server(artifact).write({'jakh_legal_hold': False, 'jakh_legal_hold_reason': False})
            audit(self.env, artifact.jakh_company_id, 'hold_cleared', artifact, {})
        return True

    # ------------------------------------------------------------------
    # Retention

    @api.model
    def _cron_jakh_expire_recordings(self):
        """Delete expired recordings and abandoned uploads, then consents no longer needed."""
        artifacts = self.sudo()
        today = fields.Date.context_today(self)
        expired = artifacts.search([('jakh_expires_on', '<', today), ('jakh_legal_hold', '=', False),
                                    ('recording_upload_pending', '=', False)])
        server(expired).with_context(jakh_meeting_delete_reason='expired').unlink()
        abandoned = artifacts.search([('recording_upload_pending', '=', True), ('jakh_legal_hold', '=', False),
                                      ('create_date', '<', fields.Datetime.now() - timedelta(hours=48))])
        server(abandoned).with_context(jakh_meeting_delete_reason='discarded').unlink()
        self.env['discuss.call.history']._jakh_purge_consents()
        self.env['ir.attachment']._jakh_clean_stale_uploads()
        return True
