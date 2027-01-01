"""Tender register (30 October 2026): the CRM opportunity is the tender. It records the
submission deadline, estimator, the bid/no-bid decision with its reasons, the bid bond against
the bid validity, clarifications, and where the tender stands from invitation to award.
"""
from datetime import timedelta
import re

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import html2plaintext

from .estimate import EDITORS, _has_role

TENDER_STATUS = [('invitation', 'Invitation received'), ('estimating', 'Estimating'), ('submitted', 'Submitted'),
                 ('won', 'Won'), ('lost', 'Lost'), ('no_bid', 'Not bidding')]


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    jakh_is_tender = fields.Boolean(string='Tender', help='Listed in the tender register.')
    jakh_tender_reference = fields.Char(string='Tender number', help="The client's tender or RFP number.", tracking=True)
    jakh_submission_deadline = fields.Datetime(string='Submission deadline', tracking=True)
    jakh_estimator_id = fields.Many2one('res.users', string='Estimator', domain=[('share', '=', False)], tracking=True)
    jakh_tender_status = fields.Selection(TENDER_STATUS, string='Tender status', default='invitation', tracking=True)
    jakh_bid_decision = fields.Selection([('undecided', 'Undecided'), ('bid', 'Will bid'), ('no_bid', 'Will not bid')],
                                         string='Bid decision', default='undecided', tracking=True, readonly=True)
    jakh_bid_reason = fields.Text(string='Decision reasons', help='Why we bid or not: fit, capacity, risk, client, margin.')
    jakh_bid_decided_by = fields.Many2one('res.users', string='Decided by', readonly=True)
    jakh_bid_decided_at = fields.Datetime(string='Decided on', readonly=True)
    jakh_bid_validity_days = fields.Integer(string='Bid validity (days)', default=90, help='How long the price must stay open after submission.')
    jakh_bond_required = fields.Boolean(string='Bid bond required')
    jakh_bond_amount = fields.Monetary(string='Bid bond amount', currency_field='company_currency')
    jakh_bond_issuer = fields.Char(string='Bond issuer')
    jakh_bond_expiry = fields.Date(string='Bond expiry')
    jakh_bond_status = fields.Selection([('na', 'Not required'), ('missing', 'Missing'), ('short', 'Expires before bid validity ends'), ('ok', 'Covers bid validity')],
                                        string='Bond check', compute='_compute_bond_status')
    jakh_clarification_ids = fields.One2many('jakh.tender.clarification', 'lead_id', string='Clarifications')
    jakh_open_clarifications = fields.Integer(string='Open clarifications', compute='_compute_open_clarifications')
    jakh_journey = fields.Json(string='Tender journey', compute='_compute_jakh_journey')

    @api.depends('jakh_bond_required', 'jakh_bond_expiry', 'jakh_submission_deadline', 'jakh_bid_validity_days')
    def _compute_bond_status(self):
        for lead in self:
            if not lead.jakh_bond_required:
                lead.jakh_bond_status = 'na'
            elif not lead.jakh_bond_expiry or not lead.jakh_bond_amount:
                lead.jakh_bond_status = 'missing'
            else:
                needed = lead.jakh_submission_deadline and (lead.jakh_submission_deadline.date() + timedelta(days=lead.jakh_bid_validity_days or 0))
                lead.jakh_bond_status = 'short' if needed and lead.jakh_bond_expiry < needed else 'ok'

    @api.depends('jakh_clarification_ids.state')
    def _compute_open_clarifications(self):
        for lead in self:
            lead.jakh_open_clarifications = len(lead.jakh_clarification_ids.filtered(lambda row: row.state == 'open'))

    def _jakh_decide(self, decision):
        if not _has_role(self.env, EDITORS):
            raise AccessError(_('Only construction estimators and managers record the bid decision.'))
        for lead in self:
            if not (lead.jakh_bid_reason or '').strip():
                raise UserError(_('Write down the reasons for the bid decision on %s first.', lead.display_name))
            lead.write({'jakh_bid_decision': decision, 'jakh_bid_decided_by': self.env.user.id, 'jakh_bid_decided_at': fields.Datetime.now(),
                        'jakh_tender_status': 'estimating' if decision == 'bid' else 'no_bid', 'jakh_is_tender': True})
        return True

    def action_jakh_bid(self):
        return self._jakh_decide('bid')

    def action_jakh_no_bid(self):
        return self._jakh_decide('no_bid')

    def action_jakh_tender_submitted(self):
        for lead in self:
            if lead.jakh_bond_status in ('missing', 'short'):
                raise UserError(_('The bid bond of %s does not cover the bid validity. Extend or provide it before submission.', lead.display_name))
        return self.write({'jakh_tender_status': 'submitted'})

    def action_jakh_tender_won(self):
        return self.action_set_won_rainbowman() if len(self) == 1 else self.action_set_won()

    def action_jakh_tender_lost(self):
        """The same window as for any opportunity, which asks for the reason."""
        return self.env['ir.actions.act_window']._for_xml_id('crm.crm_lead_lost_action') | {
            'context': {'active_model': self._name, 'active_ids': self.ids, 'active_id': self[:1].id, 'default_lead_ids': self.ids}}

    # One result for a tender. Until January 2027 "Won" and "Tender won" stood side by side and each changed only its own half:
    # the tender register could say submitted for a job that the pipeline had won.
    def action_set_won(self):
        result = super().action_set_won()
        self.filtered(lambda lead: lead.jakh_is_tender and lead.jakh_tender_status != 'won').write({'jakh_tender_status': 'won'})
        return result

    def action_restore(self):
        result = super().action_restore()
        self.filtered(lambda lead: lead.jakh_is_tender and lead.jakh_tender_status == 'lost').write({'jakh_tender_status': 'submitted'})
        return result

    def action_set_lost(self, **additional_values):
        result = super().action_set_lost(**additional_values)
        self.filtered(lambda lead: lead.jakh_is_tender and lead.jakh_tender_status not in ('lost', 'no_bid')).write({'jakh_tender_status': 'lost'})
        return result

    @api.depends('jakh_bid_decision', 'jakh_tender_status', 'jakh_estimate_ids.state', 'jakh_estimate_ids.line_ids')
    def _compute_jakh_journey(self):
        for lead in self:
            estimates = lead.sudo().jakh_estimate_ids
            approved = estimates.filtered(lambda e: e.state in ('approved', 'handed_over'))
            handed = estimates.filtered(lambda e: e.state == 'handed_over')
            decided = lead.jakh_bid_decision != 'undecided'
            steps = [
                ('opportunity', _('Opportunity'), True, lead.partner_id.display_name or ''),
                ('decision', _('Bid decision'), decided, dict(lead._fields['jakh_bid_decision']._description_selection(self.env))[lead.jakh_bid_decision]),
                ('boq', _('BOQ loaded'), bool(estimates.line_ids), _('%s lines', len(estimates.line_ids)) if estimates else ''),
                ('estimate', _('Estimate approved'), bool(approved), approved[:1].name or ''),
                ('submitted', _('Tender submitted'), lead.jakh_tender_status in ('submitted', 'won', 'lost'),
                 dict(lead._fields['jakh_tender_status']._description_selection(self.env)).get(lead.jakh_tender_status, '')),
                ('award', _('Won and handed over'), bool(handed), handed[:1].project_id.display_name or ''),
            ]
            lead.jakh_journey = _journey(steps)

    def action_jakh_journey(self, key):
        self.ensure_one()
        if key in ('boq', 'estimate', 'award') and self.jakh_estimate_ids:
            return self.action_jakh_estimates()
        if key == 'boq':
            return self.action_jakh_new_estimate()
        return {'type': 'ir.actions.act_window', 'res_model': 'crm.lead', 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}


def _journey(steps):
    """[(key, label, done, detail)] → journey items; the first open step is the current one."""
    items, current = [], False
    for key, label, done, detail in steps:
        state = 'done' if done else ('todo' if current else 'current')
        current = current or not done
        items.append({'key': key, 'label': label, 'state': state, 'detail': detail})
    return items


class TenderClarification(models.Model):
    _name = 'jakh.tender.clarification'
    _description = 'Tender clarification'
    _order = 'lead_id, date, id'

    lead_id = fields.Many2one('crm.lead', string='Tender', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='lead_id.company_id', store=True)
    number = fields.Char(required=True, default=lambda self: _('Q-%s', fields.Date.context_today(self).strftime('%y%m%d')))
    date = fields.Date(required=True, default=fields.Date.context_today)
    direction = fields.Selection([('ours', 'Our question'), ('client', 'Client notice')], required=True, default='ours')
    spec_reference = fields.Char(string='Document reference', help='Drawing, specification clause or BOQ item the question is about.')
    question = fields.Text(required=True)
    response = fields.Text()
    response_date = fields.Date()
    addendum = fields.Char(string='Addendum', help='The addendum number when the answer changed the tender documents.')
    state = fields.Selection([('open', 'Waiting for answer'), ('answered', 'Answered')], compute='_compute_state', store=True, string='Status')

    @api.depends('response')
    def _compute_state(self):
        for row in self:
            row.state = 'answered' if (row.response or '').strip() else 'open'

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([plain_clarification(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(plain_clarification(vals))


# Question and answer are plain text: the clarification list shows them as typed. Text pasted or
# imported with markup (an email body, "<p>Confirm …</p>") is kept as its readable text instead of
# showing its tags (demo walkthrough, 17 November 2026).
CLARIFICATION_TEXT = ('question', 'response')
_MARKUP = re.compile(r'<\s*/?\s*(p|br|div|span|ul|ol|li|b|i|u|strong|em|table|tr|td|th|h[1-6])\b[^>]*>', re.IGNORECASE)


def plain_text(value):
    """``value`` without HTML markup, or unchanged when it has none."""
    if not isinstance(value, str) or not _MARKUP.search(value):
        return value
    return html2plaintext(value).strip()


def plain_clarification(vals):
    return {key: plain_text(value) if key in CLARIFICATION_TEXT else value for key, value in vals.items()}
