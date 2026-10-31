"""Who may record a call, and where the SFU sends its recording callbacks.

A meeting channel takes its project, company, organiser and "recording may be
requested" flag from the calendar meetings it backs (calendar_event_ids), so the
channel reused by a recurring series and the one created from the public join
link are covered alike (critique A8).
"""
from markupsafe import Markup, escape

from odoo import api, fields, models

from .policy import (ADMIN_GROUP, RECORDER_GROUP, REQUIRE_EVENT_FLAG, parameters, personal_refusal,
                     recording_ready, recording_switched_on, upload_base_url)


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'

    jakh_project_id = fields.Many2one('project.project', string='Project', compute='_compute_jakh_meeting_scope',
                                      store=True, index='btree_not_null')
    jakh_company_id = fields.Many2one('res.company', string='Meeting company', compute='_compute_jakh_meeting_scope',
                                      store=True)
    jakh_organizer_id = fields.Many2one('res.users', string='Meeting organiser', compute='_compute_jakh_meeting_scope',
                                        store=True)
    jakh_recording_flag = fields.Boolean(string='Recording may be requested', compute='_compute_jakh_meeting_scope',
                                         store=True)

    @api.depends('calendar_event_ids.jakh_project_id', 'calendar_event_ids.jakh_recording_allowed',
                 'calendar_event_ids.user_id', 'calendar_event_ids.start')
    def _compute_jakh_meeting_scope(self):
        for channel in self:
            # A series keeps one project and one flag (calendar_event.py); the
            # earliest meeting stands for it.
            events = channel.sudo().calendar_event_ids.sorted('start')
            first = events[:1]
            channel.jakh_project_id = first.jakh_project_id
            channel.jakh_organizer_id = first.user_id
            channel.jakh_company_id = first.jakh_project_id.company_id or first.user_id.company_id
            channel.jakh_recording_flag = any(events.mapped('jakh_recording_allowed'))

    def _jakh_recording_refusal(self, user):
        """Why this user may not record a call here, or None when allowed (critique C28).

        Recording is open in any call to a person in "Record meetings" who is the
        meeting organiser, a channel owner or admin, or a recording administrator,
        within their companies and selected projects. A setting can also require
        the meeting's "Recording may be requested" flag."""
        self.ensure_one()
        if not recording_switched_on(self.env):
            return 'disabled'
        if not recording_ready(self.env):
            return 'not_ready'
        if refusal := personal_refusal(user):
            return refusal
        if not user._has_group(RECORDER_GROUP):
            return 'no_group'
        channel = self.sudo()
        if parameters(self.env).get_bool(REQUIRE_EVENT_FLAG) and not channel.jakh_recording_flag:
            return 'event_flag'
        if not user._has_group(ADMIN_GROUP) and user != channel.jakh_organizer_id:
            roles = channel.channel_member_ids.filtered(lambda member: member.partner_id == user.partner_id).mapped('channel_role')
            if not {'owner', 'admin'} & set(roles):
                return 'not_organiser'
        if channel.jakh_company_id and channel.jakh_company_id not in user.company_ids:
            return 'company'
        if (user.jakh_access_managed and user.jakh_project_scope == 'assigned' and channel.jakh_project_id
                and channel.jakh_project_id not in user.jakh_allowed_project_ids):
            return 'project'
        return None

    def _jakh_recording_allowed_for(self, user):
        return not self._jakh_recording_refusal(user)

    def _get_recording_address(self):
        """The SFU calls /routing and /complete on the internal listener, never through
        the public host (critique C27). Without a usable configuration the SFU gets no
        address, so it does not offer recording at all."""
        address = super()._get_recording_address()
        base = upload_base_url(self.env)
        if not address or not base or not recording_switched_on(self.env) or not recording_ready(self.env):
            return None
        return f"{base}{address[len(self.get_base_url()):]}"

    def _jakh_post_recording_notice(self, english, arabic):
        """One channel message in both languages, posted by the system."""
        self.ensure_one()
        body = Markup('<p>%s</p><p dir="rtl" lang="ar">%s</p>') % (escape(english), escape(arabic))
        # sudo: discuss.channel - the recording server and policy post factual notices in the conversation.
        return self.sudo().message_post(
            body=body, message_type='notification', subtype_xmlid='mail.mt_comment',
            author_id=self.env.ref('base.partner_root').id)


class DiscussChannelMember(models.Model):
    _inherit = 'discuss.channel.member'

    def _get_recording_permissions(self, user, sfu_url=True):
        """Narrow the SFU permissions carried in the call token to JAKH's policy.

        Transcription stays off. The policy is checked again when the SFU asks for
        an upload slot, because a call token lives for hours (critique B15)."""
        permissions = super()._get_recording_permissions(user, sfu_url)
        allowed = bool(permissions['audioRecording'] and permissions['videoRecording'] and self.channel_id
                       and self.channel_id._jakh_recording_allowed_for(user))
        return {'audioRecording': allowed, 'transcription': False, 'videoRecording': allowed}
