"""Call History: project, expiry and legal hold for recordings, and safe deletion.

PostgreSQL deletes a call's recordings by cascade when its conversation (or the
conversation it is a thread of) or call is deleted, which would skip the legal
hold and leave the media file behind. The hooks below refuse while a recording is
on hold or consent records remain, and otherwise delete the recordings first
through the ORM (critique A9). Deleting a calendar meeting keeps such a
conversation instead, as Discuss keeps one with messages.
"""
import os
import time
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .policy import ADMIN_GROUP, retention_days, server


class DiscussCallHistory(models.Model):
    _inherit = 'discuss.call.history'

    jakh_project_id = fields.Many2one(related='channel_id.jakh_project_id', store=True, string='Project',
                                      index='btree_not_null')
    jakh_recording_expires_on = fields.Date(string='Recordings deleted after', compute='_compute_jakh_recordings',
                                            store=True)
    jakh_legal_hold = fields.Boolean(string='On legal hold', compute='_compute_jakh_recordings', store=True,
                                     groups=ADMIN_GROUP)
    jakh_consent_ids = fields.One2many('jakh.meeting.recording.consent', 'call_history_id',
                                       string='Recording consents', groups=ADMIN_GROUP)

    @api.depends('artifact_ids.jakh_expires_on', 'artifact_ids.jakh_legal_hold')
    def _compute_jakh_recordings(self):
        for call in self:
            artifacts = call.sudo().artifact_ids
            dates = [date for date in artifacts.mapped('jakh_expires_on') if date]
            call.jakh_recording_expires_on = min(dates) if dates else False
            call.jakh_legal_hold = any(artifacts.mapped('jakh_legal_hold'))

    @api.ondelete(at_uninstall=False)
    def _jakh_unlink_recordings_first(self):
        self._jakh_delete_recordings('deleted')

    def _jakh_delete_recordings(self, reason):
        calls = self.sudo()
        artifacts = calls.artifact_ids
        if any(artifacts.mapped('jakh_legal_hold')):
            raise UserError(self.env._('This call has a recording on legal hold. Release the hold before deleting it.'))
        consents = self.env['jakh.meeting.recording.consent'].sudo().search_count(
            [('call_history_id', 'in', calls.ids)])
        if consents:
            raise UserError(self.env._(
                'This call has recording consent records. They are kept while the call has recordings and for the '
                'retention period after each answer, so the call cannot be deleted yet.'))
        server(artifacts).with_context(jakh_meeting_delete_reason=reason).unlink()

    def action_jakh_legal_hold(self):
        self.ensure_one()
        self.env['mail.call.artifact']._jakh_check_admin()
        return {
            'type': 'ir.actions.act_window', 'res_model': 'jakh.meeting.recording.hold', 'view_mode': 'form', 'views': [(False, 'form')],
            'target': 'new', 'name': self.env._('Place recordings on legal hold'),
            'context': {'default_call_history_id': self.id},
        }

    def action_jakh_release_legal_hold(self):
        self.ensure_one()
        return self.artifact_ids._jakh_clear_legal_hold()

    @api.model
    def _jakh_purge_consents(self):
        """Delete consents of ended calls without recordings, once the retention period has passed.

        A call still running may be recording: its recording gets its viewers only when it stops."""
        cutoff = fields.Datetime.now() - timedelta(days=retention_days(self.env))
        consents = self.env['jakh.meeting.recording.consent'].sudo().search(
            [('decided_at', '<', cutoff), ('call_history_id.end_dt', '!=', False)])
        calls = consents.call_history_id.filtered(lambda call: not call.sudo().artifact_ids)
        stale = consents.filtered(lambda consent: consent.call_history_id in calls)
        server(stale).unlink()
        return len(stale)


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'

    @api.ondelete(at_uninstall=False)
    def _jakh_unlink_recordings_first(self):
        # Threads go with their conversation by cascade, so their calls are checked too.
        channels = self | self.sudo().with_context(active_test=False).sub_channel_ids
        calls = self.env['discuss.call.history'].sudo().search([('channel_id', 'in', channels.ids)])
        calls._jakh_delete_recordings('conversation_deleted')

    def _jakh_has_recording_records(self):
        """Whether this conversation or its threads keep recordings or recording consents."""
        channels = self.sudo().with_context(active_test=False)
        channels |= channels.sub_channel_ids
        calls = self.env['discuss.call.history'].sudo().search([('channel_id', 'in', channels.ids)])
        return bool(calls.artifact_ids) or bool(self.env['jakh.meeting.recording.consent'].sudo().search_count(
            [('call_history_id', 'in', calls.ids)], limit=1))

    def _unlink_orphan_meeting_channels(self):
        """Deleting a calendar meeting keeps (unpins) its conversation while it has recordings or
        consent records, which cannot be deleted yet, instead of failing the deletion."""
        # sudo: discuss.channel - as the native method, for a meeting the user was allowed to delete.
        channels = self.sudo().with_context(active_test=False)
        kept = channels.filtered(lambda channel: not channel.calendar_event_ids and channel._jakh_has_recording_records())
        kept.channel_member_ids.unpin_dt = fields.Datetime.now()
        return super(DiscussChannel, self - kept)._unlink_orphan_meeting_channels()


class RecordingHold(models.TransientModel):
    _name = 'jakh.meeting.recording.hold'
    _description = 'Place meeting recordings on legal hold'

    call_history_id = fields.Many2one('discuss.call.history', string='Call', required=True, readonly=True)
    reason = fields.Char(string='Reason', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.call_history_id.artifact_ids._jakh_set_legal_hold(self.reason)
        return {'type': 'ir.actions.act_window_close'}


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    @api.model
    def _jakh_clean_stale_uploads(self, max_age_hours=24):
        """Remove upload parts an interrupted recording upload left on the data volume."""
        if self._storage() != 'file':
            return 0
        folder = self._full_path('upload')
        removed = 0
        try:
            names = os.listdir(folder)
        except FileNotFoundError:
            return 0
        limit = time.time() - max_age_hours * 3600
        for name in names:
            if not (name.startswith('mail.call.artifact-') and name.endswith('.part')):
                continue
            path = os.path.join(folder, name)
            try:
                if os.path.getmtime(path) < limit:
                    os.unlink(path)
                    removed += 1
            except OSError:
                continue
        return removed
