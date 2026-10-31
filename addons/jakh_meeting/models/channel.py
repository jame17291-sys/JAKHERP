"""Who may record a call, and where the SFU sends its recording callbacks.

A meeting channel takes its project, company, organiser and "recording may be
requested" flag from the calendar meetings it backs (calendar_event_ids), so the
channel reused by a recurring series and the one created from the public join
link are covered alike (critique A8).

Attendees may edit a meeting, and anyone may link a new meeting to a channel, so
these values decide who may record only as they were set when the channel got its
meeting, and as the organiser, a conversation owner or admin later changed them.
Changes by anyone else are ignored here (calendar_event.py).
"""
import logging

from markupsafe import Markup, escape

from odoo import fields, models

from .policy import (ADMIN_GROUP, RECORDER_GROUP, REQUIRE_EVENT_FLAG, parameters, personal_refusal,
                     recording_ready, recording_switched_on, upload_base_url)

_logger = logging.getLogger(__name__)
# The calendar.event fields each channel value comes from.
SCOPE_SOURCES = {
    'jakh_organizer_id': {'user_id'},
    'jakh_project_id': {'jakh_project_id', 'res_model', 'res_model_id', 'res_id'},
    'jakh_recording_flag': {'jakh_recording_allowed'},
}


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'

    jakh_project_id = fields.Many2one('project.project', string='Project', readonly=True, index='btree_not_null')
    jakh_company_id = fields.Many2one('res.company', string='Meeting company', readonly=True)
    jakh_organizer_id = fields.Many2one('res.users', string='Meeting organiser', readonly=True)
    jakh_recording_flag = fields.Boolean(string='Recording may be requested', readonly=True)

    def _jakh_meeting_events(self):
        """The channel's current meetings, earliest first."""
        self.ensure_one()
        # sudo: calendar.event - the meetings a channel backs decide its recording scope.
        return self.sudo().with_context(active_test=True).calendar_event_ids.sorted('start')

    def _jakh_scope_values(self, events, fields_to_set):
        """The scope values that the given meetings give to this channel."""
        first = events[:1]
        values = {}
        if 'jakh_organizer_id' in fields_to_set:
            values['jakh_organizer_id'] = first.user_id.id
        if 'jakh_project_id' in fields_to_set:
            values['jakh_project_id'] = first.jakh_project_id.id
        if 'jakh_recording_flag' in fields_to_set:
            values['jakh_recording_flag'] = any(events.mapped('jakh_recording_allowed'))
        organiser = self.env['res.users'].browse(values.get('jakh_organizer_id', self.jakh_organizer_id.id))
        project = self.env['project.project'].browse(values.get('jakh_project_id', self.jakh_project_id.id))
        values['jakh_company_id'] = (project.sudo().company_id or organiser.sudo().company_id).id
        return values

    def _jakh_init_meeting_scope(self):
        """Take the whole scope from the earliest meeting (installation and a channel's first meeting)."""
        for channel in self.sudo():
            channel.write(channel._jakh_scope_values(channel._jakh_meeting_events(), set(SCOPE_SOURCES)))

    def _jakh_scope_editor(self, env):
        """Whether the user of env may change this channel's recording scope."""
        self.ensure_one()
        if env.su:
            return True
        user, channel = env.user, self.sudo()
        if channel.jakh_organizer_id:
            if user == channel.jakh_organizer_id:
                return True
        elif channel.create_uid == user:
            # The person who scheduled the meeting created its channel, also for someone else.
            return True
        roles = channel.channel_member_ids.filtered(lambda member: member.partner_id == user.partner_id).mapped('channel_role')
        return bool({'owner', 'admin'} & set(roles))

    def _jakh_sync_meeting_scope(self, env, events, changed=None):
        """Apply meeting changes made by the user of env to the recording scope.

        events: the meetings just linked to (changed=None) or changed on these channels.
        changed: the calendar.event fields that changed."""
        for channel in self.sudo():
            linked = events.sudo().filtered(lambda event: event.videocall_channel_id == channel)
            if changed is None:
                if channel._jakh_meeting_events() - linked:
                    continue  # the channel already had its meeting: linking another changes nothing
                fields_to_set = set(SCOPE_SOURCES)
            else:
                fields_to_set = {name for name, sources in SCOPE_SOURCES.items() if sources & changed}
            if not fields_to_set or not linked:
                continue
            if not channel._jakh_scope_editor(env):
                _logger.info('Meeting recording scope of channel %s kept: change by user %s ignored',
                             channel.id, env.uid)
                continue
            # Editing a whole series archives the edited meeting; the meeting written in its
            # place is synchronised by its own write.
            active = linked.filtered('active')
            if not active:
                continue
            values = channel._jakh_scope_values(active.sorted('start'), fields_to_set)
            current = {name: channel[name].id if isinstance(channel[name], models.BaseModel) else channel[name]
                       for name in values}
            if current != values:
                channel.write(values)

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
