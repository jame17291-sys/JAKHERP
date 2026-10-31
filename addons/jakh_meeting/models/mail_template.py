"""One sentence in the calendar invitations of meetings that may be recorded.

Like jakh_branding's LOCAL_CALL_CONDITIONS, this changes the trusted template
source just before rendering, never the stored templates. The sentence goes after
the video-call link of the four native invitation templates and shows only when
the meeting's "Recording may be requested" flag is set. A test checks that the
anchor still exists.
"""
import re

from markupsafe import Markup, escape

from odoo import api, models

INVITATION_TEMPLATES = {
    'calendar.calendar_template_meeting_invitation',
    'calendar.calendar_template_meeting_changedate',
    'calendar.calendar_template_meeting_reminder',
    'calendar.calendar_template_meeting_update',
}
# The video-call link: object.event_id for attendee templates, object for the event template.
VIDEO_LINK = re.compile(r'<a t-att-href="(object(?:\.event_id)?)\.videocall_location"[^>]*>.*?</a>', re.DOTALL)


def recording_sentence_source(source, sentence):
    """The template source with the sentence after the video-call link, or the source unchanged."""
    if not isinstance(source, str) or 'jakh_recording_allowed' in source:
        return source

    def insert(match):
        event = match.group(1)
        return match.group(0) + (
            f'<div t-if="{event}.jakh_recording_allowed" style="margin-top: 6px; color: #676F7B;">'
            f'{escape(sentence)}</div>')

    result = VIDEO_LINK.sub(insert, source, count=1)
    if result == source:
        return source
    return Markup(result) if isinstance(source, Markup) else result


class MailTemplate(models.Model):
    _inherit = 'mail.template'

    @api.model
    def _render_template(self, template_src, model, res_ids, engine='inline_template', add_context=None, options=None):
        if len(self) == 1 and engine == 'qweb' and set(self._get_external_ids().get(self.id, [])) & INVITATION_TEMPLATES:
            template_src = recording_sentence_source(template_src, self.env._(
                'The organiser may record this meeting. You will be asked for consent before you are recorded.'))
        return super()._render_template(template_src, model, res_ids, engine=engine, add_context=add_context,
                                        options=options)
