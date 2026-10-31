"""Meeting project and the optional "Recording may be requested" flag.

The project defaults from the project or task the meeting was scheduled from.
Both values belong to the whole recurring series: setting them on one occurrence
sets them on every occurrence, because the series shares one video-call channel.

The video-call channel's recording scope follows these meetings only as far as
the person changing them may change it (channel.py): attendees can edit a meeting
and link new meetings to its channel, but that never makes them its organiser.
"""
from odoo import api, fields, models

from .channel import SCOPE_SOURCES

SCOPE_FIELDS = frozenset().union(*SCOPE_SOURCES.values())


class CalendarEvent(models.Model):
    _inherit = 'calendar.event'

    jakh_project_id = fields.Many2one('project.project', string='Project', compute='_compute_jakh_project_id',
                                      store=True, readonly=False, index='btree_not_null',
                                      help='Recordings of this meeting are visible only to people who may see this project.')
    jakh_recording_allowed = fields.Boolean(
        string='Recording may be requested',
        help='Adds a sentence to the invitation: the organiser may record this meeting, and everyone is asked for '
             'consent before being recorded.')

    @api.depends('res_model', 'res_id')
    def _compute_jakh_project_id(self):
        for event in self:
            project = event._jakh_document_project()
            if project:
                event.jakh_project_id = project
            elif not event.jakh_project_id:
                event.jakh_project_id = False

    def _jakh_document_project(self):
        self.ensure_one()
        if not self.res_id:
            return self.env['project.project']
        if self.res_model == 'project.project':
            return self.env['project.project'].sudo().browse(self.res_id).exists()
        if self.res_model == 'project.task':
            return self.env['project.task'].sudo().browse(self.res_id).exists().project_id
        return self.env['project.project']

    @api.model_create_multi
    def create(self, vals_list):
        events = super().create(vals_list)
        # sudo: discuss.channel - the scope of the channels these new meetings were linked to.
        if channels := events.sudo().videocall_channel_id:
            channels._jakh_sync_meeting_scope(self.env, events)
        return events

    def write(self, vals):
        series_values = {name: vals[name] for name in ('jakh_project_id', 'jakh_recording_allowed') if name in vals}
        result = super().write(vals)
        if self.env.context.get('jakh_meeting_series_sync'):
            return result
        if series_values:
            # sudo: calendar.event - the occurrences of a series share one channel, so they keep one value.
            others = self.sudo().recurrence_id.calendar_event_ids - self
            others = others.filtered(lambda event: any(event[name] != self[:1][name] for name in series_values))
            if others:
                others.with_context(jakh_meeting_series_sync=True).write(series_values)
        # sudo: discuss.channel - decided for the person writing, not for the sudo writes above.
        if channels := self.sudo().videocall_channel_id:
            if 'videocall_channel_id' in vals:
                channels._jakh_sync_meeting_scope(self.env, self)
            if changed := SCOPE_FIELDS & vals.keys():
                channels._jakh_sync_meeting_scope(self.env, self, changed)
        return result
