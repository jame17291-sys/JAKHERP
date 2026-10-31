"""Each participant's answer to the recording notice, kept unchanged.

Rows are created only by the consent and announce routes, never changed, and
deleted only by the retention job once the call has ended and has no recording
left. The link to the call history is restrictive, so deleting a call cannot
erase them.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError

from .policy import is_server, server


class RecordingConsent(models.Model):
    _name = 'jakh.meeting.recording.consent'
    _description = 'Meeting recording consent'
    _order = 'decided_at desc, id desc'
    _rec_name = 'participant_name'

    call_history_id = fields.Many2one('discuss.call.history', string='Call', required=True, readonly=True,
                                      index=True, ondelete='restrict')
    channel_id = fields.Many2one('discuss.channel', string='Conversation', required=True, readonly=True,
                                 index=True, ondelete='restrict')
    partner_id = fields.Many2one('res.partner', string='Participant', readonly=True, index='btree_not_null',
                                 ondelete='restrict')
    guest_id = fields.Many2one('mail.guest', string='Guest', readonly=True, index='btree_not_null', ondelete='restrict')
    participant_name = fields.Char(string='Name', readonly=True)
    user_id = fields.Many2one('res.users', string='User', readonly=True, index='btree_not_null', ondelete='restrict')
    decision = fields.Selection([('agreed', 'Agreed to be recorded'), ('declined', 'Declined')],
                                required=True, readonly=True)
    decided_at = fields.Datetime(string='Answered at', required=True, readonly=True, index=True)
    notice_version_id = fields.Many2one('jakh.meeting.recording.notice.version', string='Notice shown',
                                        required=True, readonly=True, ondelete='restrict')
    lang = fields.Char(string='Language', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True, index='btree_not_null',
                                 ondelete='restrict')
    project_id = fields.Many2one('project.project', string='Project', readonly=True, index='btree_not_null',
                                 ondelete='restrict')

    _one_participant = models.Constraint('CHECK(num_nonnulls(partner_id, guest_id) = 1)',
                                         'A consent belongs to exactly one participant.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_server(self):
            raise AccessError(self.env._('Recording consents are recorded only from the meeting.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Recording consents cannot be changed.'))

    def unlink(self):
        if not is_server(self):
            raise AccessError(self.env._('Recording consents cannot be deleted.'))
        return super().unlink()

    @api.model
    def _jakh_member_domain(self, call_history, member):
        return [('call_history_id', '=', call_history.id),
                ('partner_id', '=', member.partner_id.id) if member.partner_id else ('guest_id', '=', member.guest_id.id)]

    @api.model
    def _jakh_latest(self, call_history, member, version=None):
        """The member's latest answer in this call, for this notice version when given."""
        domain = self._jakh_member_domain(call_history, member)
        if version is not None:
            domain.append(('notice_version_id', '=', version.id))
        return self.sudo().search(domain, order='decided_at desc, id desc', limit=1)

    @api.model
    def _jakh_answer_count(self, call_history, member):
        return self.sudo().search_count(self._jakh_member_domain(call_history, member))

    @api.model
    def _jakh_record(self, call_history, member, decision, version, user=None):
        """Append an answer unless it repeats the member's latest one for this notice."""
        latest = self._jakh_latest(call_history, member, version)
        if latest.decision == decision:
            return latest
        channel = call_history.channel_id
        company = channel.jakh_company_id or (user.company_id if user else self.env['res.company'])
        return server(self.sudo()).create({
            'call_history_id': call_history.id, 'channel_id': channel.id,
            'partner_id': member.partner_id.id or False, 'guest_id': member.guest_id.id or False,
            'participant_name': member.partner_id.name or member.guest_id.name,
            'user_id': user.id if user else False, 'decision': decision,
            'decided_at': fields.Datetime.now(), 'notice_version_id': version.id,
            'lang': (member.partner_id.lang or member.guest_id.lang or self.env.lang or 'en_US'),
            'company_id': company.id or False, 'project_id': channel.jakh_project_id.id or False})
