"""Change control (30 October 2026): change events, FIDIC variation basis, time impact, cost
estimates that move the budget on approval, and a FIDIC clause 20 claims register.

A change event is the hub for one instruction, RFI, drawing revision or letter. The owner and
subcontract variations it causes stay the controlled documents they were (certificates and
subcontract amendments still use them); the event shows what the client pays, what it costs,
the margin, the time asked and granted, and the documents behind it.
"""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_core.models.budget_lines import COST_TYPES

from .procurement import FINANCIAL, require_role

BASIS = [
    ('13.1', '13.1 Right to vary'), ('13.2', '13.2 Value engineering'), ('13.3.1', '13.3.1 Variation by instruction'),
    ('13.3.2', '13.3.2 Request for proposal'), ('13.5', '13.5 Provisional sum'), ('13.6', '13.6 Daywork'),
    ('13.7', '13.7 Change in laws'), ('13.8', '13.8 Change in cost'), ('claim', 'Claim (clause 20)'), ('internal', 'Internal change'),
]
ORIGINS = [
    ('site_instruction', 'Site instruction'), ('engineer_instruction', "Engineer's instruction"), ('rfi', 'RFI response'),
    ('drawing', 'Drawing revision'), ('letter', 'Client letter'), ('internal', 'Internal'),
]
SCOPES = [('out', 'Out of scope: the client pays'), ('in', 'In scope: our cost'), ('contingency', 'Contingency draw'), ('tbd', 'To be decided')]
CHANGE_ROLES = ['group_manager', 'group_project_manager', 'group_finance', 'group_commercial']
PENDING = ('draft', 'submitted', 'priced')
APPROVED = ('approved', 'certified')


class ChangeEvent(models.Model):
    _name = 'jakh.change.event'
    _description = 'Change event'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'date desc, id desc'

    name = fields.Char(string='Number', required=True, copy=False, readonly=True, default=lambda self: _('New'), index=True)
    title = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one('project.project', required=True, index=True, tracking=True,
                                 help='The project decides the company.')
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    contract_id = fields.Many2one('jakh.project.contract', check_company=True, domain="[('project_id', '=', project_id)]")
    origin = fields.Selection(ORIGINS, required=True, default='site_instruction', tracking=True)
    reference = fields.Char(help="The instruction, RFI, drawing or letter number, as the sender wrote it.", tracking=True)
    date = fields.Date(string='Received', required=True, default=fields.Date.context_today, tracking=True)
    basis = fields.Selection(BASIS, string='Contract basis', required=True, default='13.3.1', tracking=True,
                             help='The FIDIC 2017 clause the change falls under. Check it against the Particular Conditions.')
    scope = fields.Selection(SCOPES, required=True, default='out', tracking=True)
    description = fields.Text(required=True)
    document_ids = fields.Many2many('jakh.document', string='Documents', check_company=True,
                                    help='Drawings, specifications and correspondence behind this change.')
    rom_cost = fields.Monetary(string='Rough cost', groups=FINANCIAL, help='First estimate of what the change costs us, before pricing.')
    rom_revenue = fields.Monetary(string='Rough value', groups=FINANCIAL, help='First estimate of what the client pays, before pricing.')
    time_requested_days = fields.Integer(string='Time asked (days)', tracking=True)
    time_granted_days = fields.Integer(string='Time granted (days)', tracking=True)
    completion_date = fields.Date(string='Completion date before', help='The contract completion date this change is measured against.')
    revised_completion_date = fields.Date(string='Completion date after', compute='_compute_revised_completion', store=True)
    variation_ids = fields.One2many('jakh.project.variation', 'change_event_id', string='Variations')
    claim_ids = fields.One2many('jakh.claim', 'change_event_id', string='Claims')
    state = fields.Selection([('open', 'Open'), ('priced', 'Priced'), ('submitted', 'Submitted to client'), ('approved', 'Approved'),
                              ('rejected', 'Rejected'), ('closed', 'Closed')], default='open', required=True, tracking=True, string='Status')
    client_value = fields.Monetary(string='Client value', compute='_compute_totals', groups=FINANCIAL,
                                   help='Owner variations, approved and pending; omissions count negative.')
    client_value_approved = fields.Monetary(string='Client value approved', compute='_compute_totals', groups=FINANCIAL)
    cost_estimate = fields.Monetary(string='Cost', compute='_compute_totals', groups=FINANCIAL,
                                    help='Estimated cost of the owner variations plus subcontract variations.')
    margin = fields.Monetary(compute='_compute_totals', groups=FINANCIAL)
    variation_count = fields.Integer(compute='_compute_totals')

    @api.depends('completion_date', 'time_granted_days')
    def _compute_revised_completion(self):
        for row in self:
            row.revised_completion_date = row.completion_date and row.completion_date + timedelta(days=row.time_granted_days or 0)

    @api.depends('variation_ids.state', 'variation_ids.amount', 'variation_ids.estimated_cost', 'variation_ids.effect')
    def _compute_totals(self):
        for row in self:
            # Written once each: the count is for everyone, and reading a value back needs the Financial Data role.
            variations = row.variation_ids.filtered(lambda v: v.state not in ('rejected',)).sudo()
            sign = lambda v: -1 if v.effect == 'omission' else 1
            owner = variations.filtered(lambda v: v.variation_type == 'owner')
            value = row.client_value = sum(sign(v) * v.amount for v in owner)
            row.client_value_approved = sum(sign(v) * v.amount for v in owner if v.state in APPROVED)
            cost = row.cost_estimate = (sum(sign(v) * v.estimated_cost for v in owner)
                                        + sum(sign(v) * v.amount for v in variations if v.variation_type == 'subcontract'))
            row.margin = value - cost
            row.variation_count = len(row.variation_ids)

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, CHANGE_ROLES)
        for values in values_list:
            if values.get('name', _('New')) in (_('New'), 'New', False):
                values['name'] = self.env['ir.sequence'].next_by_code('jakh.change.event') or _('New')
        return super().create(values_list)

    def write(self, values):
        require_role(self.env, CHANGE_ROLES)
        if 'project_id' in values and self.filtered('variation_ids'):
            raise AccessError(_('A change event with variations stays on its project.'))
        return super().write(values)

    def _set_state(self, state, allowed):
        require_role(self.env, CHANGE_ROLES)
        for row in self:
            if row.state not in allowed:
                raise UserError(_('%(event)s cannot move from %(state)s here.', event=row.name, state=dict(row._fields['state']._description_selection(self.env))[row.state]))
        return self.write({'state': state})

    def action_priced(self):
        return self._set_state('priced', ('open',))

    def action_submit_to_client(self):
        return self._set_state('submitted', ('open', 'priced'))

    def action_client_approved(self):
        return self._set_state('approved', ('submitted',))

    def action_client_rejected(self):
        return self._set_state('rejected', ('submitted',))

    def action_close(self):
        return self._set_state('closed', ('approved', 'rejected', 'open', 'priced'))

    def action_reopen(self):
        return self._set_state('open', ('closed', 'rejected'))

    def _variation_action(self, variation_type):
        self.ensure_one()
        context = {'default_change_event_id': self.id, 'default_project_id': self.project_id.id, 'default_variation_type': variation_type,
                   'default_contract_id': self.contract_id.id if variation_type == 'owner' else False,
                   'default_basis': self.basis, 'default_reference': self.reference, 'default_description': self.description,
                   'default_time_requested_days': self.time_requested_days if variation_type == 'owner' else 0,
                   'default_adjust_budget': variation_type == 'owner' and self.scope == 'out'}
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.project.variation', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current',
                'name': _('New variation'), 'context': context}

    def action_new_owner_variation(self):
        return self._variation_action('owner')

    def action_new_subcontract_variation(self):
        return self._variation_action('subcontract')

    def action_open_variations(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.project.variation', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')],
                'name': _('Variations of %s', self.name), 'domain': [('change_event_id', '=', self.id)],
                'context': {'default_change_event_id': self.id, 'default_project_id': self.project_id.id}}


class ProjectVariation(models.Model):
    _inherit = 'jakh.project.variation'

    change_event_id = fields.Many2one('jakh.change.event', check_company=True, index=True, domain="[('project_id', '=', project_id)]")
    basis = fields.Selection(BASIS, string='Contract basis', default='13.3.1')
    reference = fields.Char(help='Instruction or request number.')
    cost_type = fields.Selection(COST_TYPES, compute='_compute_cost_type', store=True, readonly=False,
                                 help='Where the cost of this change sits in the budget.')
    estimated_cost = fields.Monetary(string='Estimated cost', groups=FINANCIAL,
                                     help='Our cost of carrying out an owner variation. With “Adjust the budget”, approval adds it to the WBS budget.')
    margin = fields.Monetary(compute='_compute_margin', groups=FINANCIAL)
    adjust_budget = fields.Boolean(string='Adjust the budget on approval',
                                   help='Approving this owner variation adds its estimated cost (or removes it, for an omission) to the WBS budget.')
    time_requested_days = fields.Integer(string='Time asked (days)')

    @api.depends('variation_type')
    def _compute_cost_type(self):
        for row in self:
            if row.variation_type == 'subcontract':
                row.cost_type = 'subcontract'
            elif not row.cost_type:
                row.cost_type = 'other'

    @api.depends('amount', 'estimated_cost', 'variation_type')
    def _compute_margin(self):
        for row in self:
            row.margin = row.amount - row.estimated_cost if row.variation_type == 'owner' else 0.0

    def action_submit(self):
        # Demo test 18 Dec 2026, item 17: an approved owner variation showed a 100% margin because nobody had
        # estimated its cost. Where the company asks for it, an owner addition goes for approval with its cost
        # estimate (the estimate is entered on the draft, so approvers see the real margin).
        for row in self.filtered(lambda v: v.variation_type == 'owner' and v.effect == 'addition' and v.state == 'draft'):
            if row.company_id.jakh_variation_cost_required and not row.sudo().estimated_cost:
                raise UserError(self.env._('Enter the estimated cost of %s before submitting it, so its margin is known.', row.display_name))
        return super().action_submit()

    def action_approve(self):
        result = super().action_approve()
        Entry = self.env['jakh.project.control.entry']
        for row in self.filtered(lambda v: v.state == 'approved' and v.variation_type == 'owner' and v.adjust_budget and v.estimated_cost):
            amount = -row.estimated_cost if row.effect == 'omission' else row.estimated_cost
            Entry._record(
                name=row.name, company=row.company_id, project=row.project_id, wbs=row.wbs_id, entry_type='budget_revision',
                amount=amount, source_model=row._name, source_id=row.id, source_key='%s:%s:approved_budget' % (row._name, row.id),
                entry_date=row.date, contract=row.contract_id, notes=row.description, cost_type=row.cost_type,
            )
        return result


class ResCompany(models.Model):
    _inherit = 'res.company'

    # Off by default so existing companies keep their behaviour on upgrade; a fresh customer copy and the demo
    # switch it on (scripts/customer_product.py and the demo data fixes).
    jakh_variation_cost_required = fields.Boolean(
        string='Owner variations need a cost estimate before submission',
        help='An owner variation that adds work cannot be approved until its estimated cost is entered, so its margin is real.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_variation_cost_required = fields.Boolean(related='company_id.jakh_variation_cost_required', readonly=False)


class Wbs(models.Model):
    _inherit = 'jakh.wbs'

    control_pending_changes = fields.Monetary(string='Pending changes', compute='_compute_pending_changes', compute_sudo=True,
                                              groups='jakh_core.group_financial',
                                              help='Cost of variations not yet approved: owner variations that adjust the budget, and subcontract variations.')

    def _compute_pending_changes(self):
        Variation = self.env['jakh.project.variation'].sudo()
        for row in self:
            pending = Variation.search([('wbs_id', '=', row.id), ('state', 'in', PENDING)])
            sign = lambda v: -1 if v.effect == 'omission' else 1
            row.control_pending_changes = (sum(sign(v) * v.estimated_cost for v in pending if v.variation_type == 'owner' and v.adjust_budget)
                                           + sum(sign(v) * v.amount for v in pending if v.variation_type == 'subcontract'))


class Claim(models.Model):
    """A contractual claim with FIDIC 2017 clause 20 time bars: notice within 28 days of
    awareness, a fully detailed claim within 84 days, monthly updates while effects continue."""
    _name = 'jakh.claim'
    _description = 'Claim'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'awareness_date desc, id desc'

    name = fields.Char(string='Number', required=True, copy=False, readonly=True, default=lambda self: _('New'), index=True)
    title = fields.Char(required=True, tracking=True)
    project_id = fields.Many2one('project.project', required=True, index=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    contract_id = fields.Many2one('jakh.project.contract', check_company=True, domain="[('project_id', '=', project_id)]")
    change_event_id = fields.Many2one('jakh.change.event', check_company=True, domain="[('project_id', '=', project_id)]")
    party = fields.Selection([('contractor', 'Our claim'), ('employer', "Employer's claim")], required=True, default='contractor')
    user_id = fields.Many2one('res.users', string='Responsible', default=lambda self: self.env.user, domain=[('share', '=', False)])
    awareness_date = fields.Date(string='Aware since', required=True, default=fields.Date.context_today, tracking=True,
                                 help='When we became aware, or should have become aware, of the event (20.2.1).')
    notice_due = fields.Date(string='Notice due', compute='_compute_due', store=True, help='Awareness + 28 days (20.2.1).')
    notice_date = fields.Date(string='Notice given', tracking=True)
    detailed_due = fields.Date(string='Detailed claim due', compute='_compute_due', store=True, help='Awareness + 84 days (20.2.4).')
    detailed_date = fields.Date(string='Detailed claim given', tracking=True)
    continuing = fields.Boolean(string='Continuing effect', help='Monthly interim claims until the effect ends; final claim within 28 days of its end (20.2.6).')
    eot_claimed_days = fields.Integer(string='Time claimed (days)', tracking=True)
    eot_granted_days = fields.Integer(string='Time granted (days)', tracking=True)
    amount_claimed = fields.Monetary(groups=FINANCIAL, tracking=True)
    amount_agreed = fields.Monetary(groups=FINANCIAL, tracking=True)
    determination_date = fields.Date(string='Agreed or determined on', help='Agreement or determination under 3.7.', tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('notified', 'Notice given'), ('submitted', 'Detailed claim given'),
                              ('agreed', 'Agreed'), ('determined', 'Determined'), ('rejected', 'Rejected'), ('withdrawn', 'Withdrawn')],
                             default='draft', required=True, tracking=True, string='Status')
    deadline_status = fields.Selection([('ok', 'On time'), ('soon', 'Due within 7 days'), ('late', 'Time bar passed')],
                                       compute='_compute_deadline_status', string='Time bar')
    note = fields.Text()

    @api.depends('awareness_date')
    def _compute_due(self):
        for row in self:
            row.notice_due = row.awareness_date and row.awareness_date + timedelta(days=28)
            row.detailed_due = row.awareness_date and row.awareness_date + timedelta(days=84)

    def _next_due(self):
        self.ensure_one()
        if self.state in ('agreed', 'determined', 'rejected', 'withdrawn'):
            return False
        if not self.notice_date:
            return self.notice_due
        if not self.detailed_date:
            return self.detailed_due
        return False

    @api.depends('awareness_date', 'notice_date', 'detailed_date', 'state')
    def _compute_deadline_status(self):
        today = fields.Date.context_today(self)
        for row in self:
            due = row._next_due()
            row.deadline_status = 'late' if due and due < today else 'soon' if due and due <= today + timedelta(days=7) else 'ok'

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, CHANGE_ROLES)
        for values in values_list:
            if values.get('name', _('New')) in (_('New'), 'New', False):
                values['name'] = self.env['ir.sequence'].next_by_code('jakh.claim') or _('New')
            # The dates typed before the first save count like those typed after it (write below). The form sends the
            # starting status along, so a draft is not a choice.
            if values.get('state', 'draft') == 'draft':
                if values.get('detailed_date'):
                    values['state'] = 'submitted'
                elif values.get('notice_date'):
                    values['state'] = 'notified'
        return super().create(values_list)

    def write(self, values):
        require_role(self.env, CHANGE_ROLES)
        if values.get('notice_date') and 'state' not in values:
            values = {**values, 'state': 'notified'} if all(row.state == 'draft' for row in self) else values
        if values.get('detailed_date') and 'state' not in values:
            values = {**values, 'state': 'submitted'} if all(row.state in ('draft', 'notified') for row in self) else values
        return super().write(values)

    @api.model
    def _cron_time_bars(self):
        """Remind the responsible person of a notice or detailed claim due within 7 days or late."""
        today = fields.Date.context_today(self)
        for row in self.sudo().search([('state', 'in', ('draft', 'notified'))]):
            due = row._next_due()
            if due and due <= today + timedelta(days=7) and row.user_id:
                summary = _('Claim time bar: %s', due)
                if not row.activity_ids.filtered(lambda a: a.summary == summary):
                    row.activity_schedule('mail.mail_activity_data_todo', date_deadline=min(due, today + timedelta(days=1)),
                                          summary=summary, user_id=row.user_id.id,
                                          note=_('%(claim)s: give the %(what)s by %(date)s or the claim may be time-barred (FIDIC 20.2).',
                                                 claim=row.display_name, what=_('notice') if not row.notice_date else _('fully detailed claim'), date=due))
