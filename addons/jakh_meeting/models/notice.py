"""The recording notice every participant reads before agreeing to be recorded.

Editing the English or Arabic text starts a new version and switches recording
off until another recording administrator approves it: the editor cannot approve
their own edit. Each approved version is kept unchanged, with both texts and a
SHA-256 hash, so a consent proves exactly what the person was shown.
"""
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .policy import ADMIN_GROUP, audit, is_server, server

TEXT_FIELDS = frozenset({'text_en', 'text_ar'})
SYSTEM_FIELDS = frozenset({'version', 'state', 'approved_version_id', 'edited_by_id', 'edited_on'})


class RecordingNotice(models.Model):
    _name = 'jakh.meeting.recording.notice'
    _description = 'Meeting recording notice'
    _order = 'id'

    name = fields.Char(required=True, default=lambda self: self.env._('Meeting recording notice'))
    text_en = fields.Text(string='Notice in English', required=True)
    text_ar = fields.Text(string='Notice in Arabic', required=True)
    version = fields.Integer(default=1, readonly=True, copy=False)
    state = fields.Selection([('review', 'Waiting for approval'), ('approved', 'Approved')],
                             default='review', required=True, readonly=True, copy=False, string='Status')
    edited_by_id = fields.Many2one('res.users', string='Last edited by', readonly=True, copy=False, ondelete='restrict')
    edited_on = fields.Datetime(string='Last edited on', readonly=True, copy=False)
    approved_version_id = fields.Many2one('jakh.meeting.recording.notice.version', string='Approved version',
                                          readonly=True, copy=False, ondelete='restrict')
    approved_by_id = fields.Many2one(related='approved_version_id.approved_by_id', string='Approved by')
    approved_on = fields.Datetime(related='approved_version_id.approved_on', string='Approved on')
    version_ids = fields.One2many('jakh.meeting.recording.notice.version', 'notice_id', string='Approved versions')

    @api.model
    def _jakh_current(self):
        return self.search([], limit=1)

    @api.model_create_multi
    def create(self, vals_list):
        if any(SYSTEM_FIELDS & vals.keys() for vals in vals_list) and not is_server(self):
            raise AccessError(self.env._('The notice version and approval are maintained by the system.'))
        notices = super().create(vals_list)
        if self.sudo().search_count([]) > 1:
            raise ValidationError(self.env._('Only one recording notice exists. Edit it instead.'))
        return notices

    def write(self, vals):
        if SYSTEM_FIELDS & vals.keys() and not is_server(self):
            raise AccessError(self.env._('The notice version and approval are maintained by the system.'))
        if TEXT_FIELDS & vals.keys() and not is_server(self):
            for notice in self:
                changed = any((vals[name] or '') != (notice[name] or '') for name in TEXT_FIELDS & vals.keys())
                if not changed:
                    continue
                server(notice).write({
                    'version': notice.version + 1, 'state': 'review', 'approved_version_id': False,
                    'edited_by_id': self.env.uid, 'edited_on': fields.Datetime.now()})
                audit(self.env, self.env.company, 'notice_edited', notice, {'version': notice.version})
        return super().write(vals)

    def unlink(self):
        raise AccessError(self.env._('The recording notice cannot be deleted. Edit its text instead.'))

    def action_approve(self):
        """Approve the text the approver reviewed. Only another recording administrator may do so.

        The form sends the version on screen (context jakh_reviewed_version), so an edit
        made while the approver was reading is never approved unseen."""
        self.ensure_one()
        if not self.env.user.has_group(ADMIN_GROUP):
            raise AccessError(self.env._('Only a meeting recording administrator can approve the notice.'))
        reviewed = self.env.context.get('jakh_reviewed_version')
        self.env.cr.execute('SELECT id FROM jakh_meeting_recording_notice WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset()
        if self.state == 'approved':
            return True
        if self.edited_by_id and self.edited_by_id == self.env.user:
            raise UserError(self.env._('Another meeting recording administrator must approve your edit.'))
        if reviewed != self.version:
            raise UserError(self.env._(
                'The notice was edited while you were reviewing it. Reload it and review the current text before '
                'approving it.'))
        if not (self.text_en or '').strip() or not (self.text_ar or '').strip():
            raise ValidationError(self.env._('Write the notice in both English and Arabic before approving it.'))
        version = self.env['jakh.meeting.recording.notice.version']._jakh_snapshot(self)
        server(self.sudo()).write({'state': 'approved', 'approved_version_id': version.id})
        audit(self.env, self.env.company, 'notice_approved', self, {'version': self.version, 'sha256': version.sha256})
        return True

    def _jakh_text(self, lang):
        version = self.approved_version_id
        return version.text_ar if (lang or '').startswith('ar') else version.text_en


class RecordingNoticeVersion(models.Model):
    _name = 'jakh.meeting.recording.notice.version'
    _description = 'Approved meeting recording notice version'
    _order = 'version desc, id desc'
    _rec_name = 'version'

    notice_id = fields.Many2one('jakh.meeting.recording.notice', required=True, readonly=True, index=True,
                                ondelete='restrict')
    version = fields.Integer(required=True, readonly=True)
    text_en = fields.Text(string='Notice in English', required=True, readonly=True)
    text_ar = fields.Text(string='Notice in Arabic', required=True, readonly=True)
    sha256 = fields.Char(string='SHA-256 of both texts', required=True, readonly=True)
    edited_by_id = fields.Many2one('res.users', string='Edited by', readonly=True, ondelete='restrict')
    approved_by_id = fields.Many2one('res.users', string='Approved by', required=True, readonly=True,
                                     ondelete='restrict')
    approved_on = fields.Datetime(string='Approved on', required=True, readonly=True)

    _version_unique = models.Constraint('UNIQUE(notice_id, version)', 'Each notice version is approved once.')

    @staticmethod
    def _jakh_digest(version, text_en, text_ar):
        payload = json.dumps({'version': version, 'en': text_en, 'ar': text_ar}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode()).hexdigest()

    @api.model
    def _jakh_snapshot(self, notice):
        return server(self.sudo()).create({
            'notice_id': notice.id, 'version': notice.version,
            'text_en': notice.text_en, 'text_ar': notice.text_ar,
            'sha256': self._jakh_digest(notice.version, notice.text_en, notice.text_ar),
            'edited_by_id': notice.edited_by_id.id, 'approved_by_id': self.env.uid,
            'approved_on': fields.Datetime.now()})

    @api.model_create_multi
    def create(self, vals_list):
        if not is_server(self):
            raise AccessError(self.env._('Notice versions are created only by approving the notice.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('An approved notice version cannot be changed.'))

    def unlink(self):
        raise AccessError(self.env._('An approved notice version cannot be deleted.'))
