"""Internal rate cards for plant (31 October 2026, plan E2; owner decisions 2 and 4; critique 15, 17 and 26).

Finance keeps the internal rates projects are charged for company plant: a basis (hour, day, week or
month), a rate, a standby rate, a minimum quantity and the dates the rate is in force, with an
information-only breakdown of what the rate recovers. A card is for one machine (its plant register
entry), an equipment type or category, or a product category (returnables and tools lent to projects,
priced by a later slice). Finance drafts, submits and approves cards, through approval rules where the
company has them (the engine's binding, sequence 47) and otherwise with Finance's own approval; whoever
submitted a card never approves it. Only one approved card per key is in force on a day: approving an
open-ended card closes the earlier open-ended one the day before. Approved cards do not change; Finance
retires them. Project managers read cards and cannot change them; the plant team does not see them,
since it sees quantities only.

A booking takes, on allocation, the most specific approved card in force on its first day: its
machine's, then its type's, then its category's. Type and category cards are for company-owned and
leased plant only: a hired-in, borrowed, client's or subcontractor's unit is charged only at a rate
Finance agrees for that unit, so its supplier's bill is not counted twice. Without a card, the plant
register entry's hourly rate applies. The terms are frozen on the booking, so a card changed later
leaves existing bookings as they are. Accounts are not on cards: the plant register entry's own
accounts win, then its machine's type and category (critique 26, plant_categories.py).
"""
import math
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import lock_records, require_role
from odoo.addons.jakh_operations.models.resource_workflow import RATE_BASES, ResourceAssignment as BaseAssignment

FINANCIAL = 'jakh_core.group_financial'
KEYS = ('resource_id', 'category_id', 'product_category_id')
MONEY = ('unit_rate', 'standby_rate', 'client_rate', 'client_standby_rate', 'cost_ownership', 'cost_depreciation', 'cost_repairs',
         'cost_insurance', 'cost_fuel')
# Who owns a unit decides whether type and category cards apply to it (decision 12: leases are charged like owned plant).
CARD_OWNERSHIP = ('owned', 'leased')
# The reason kept with an actual cost typed on a booking before the upgrade (stored data, in English like the ledger's notes).
KEPT_ACTUAL_COST = 'Typed on the booking before rates were frozen on bookings; kept at the upgrade as its actual cost.'


class EquipmentRate(models.Model):
    _name = 'jakh.equipment.rate'
    _description = 'Internal rate card'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_from desc, id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True, tracking=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    resource_id = fields.Many2one('jakh.site.resource', string='Machine', check_company=True, index=True, ondelete='restrict',
                                  domain="[('kind', '=', 'plant')]", tracking=True,
                                  help='A rate for one machine (its plant register entry), the most specific.')
    category_id = fields.Many2one('maintenance.equipment.category', string='Equipment type or category', check_company=True, index=True,
                                  ondelete='restrict', tracking=True,
                                  help='A rate for every company-owned or leased machine of this type, or of every type of this category.')
    product_category_id = fields.Many2one('product.category', string='Product category', index=True, ondelete='restrict', tracking=True,
                                          help='A rate for returnables and tools of this category lent to projects.')
    basis = fields.Selection(RATE_BASES, string='Rate basis', required=True, default='day', tracking=True,
                             help='Hour: working hours. Day and week: working days on the company calendar, without public holidays. '
                                  'Month: the calendar month, or 26 working days where the company counts so.')
    unit_rate = fields.Monetary(string='Rate', required=True, groups=FINANCIAL, tracking=True, help='Charged per unit of the rate basis.')
    standby_rate = fields.Monetary(string='Standby rate', groups=FINANCIAL, tracking=True,
                                   help='Charged per unit of the rate basis for standby the client or the job causes.')
    # What a client is billed for this plant on reimbursable contract items (1 November 2026, plan M2; critique 49): internal
    # cost rates are never billed, so plant without a client rate is not billed there.
    client_rate = fields.Monetary(string='Client rate', groups=FINANCIAL, tracking=True,
                                  help='What the client is billed per unit of the rate basis where a contract item is reimbursable, as '
                                       'the contract agrees it. Empty: the plant is not billed on reimbursable items; the internal rate '
                                       'never is.')
    client_standby_rate = fields.Monetary(string='Client standby rate', groups=FINANCIAL, tracking=True,
                                          help='What the client is billed per unit of the rate basis for standby charged on reimbursable '
                                               'items.')
    minimum_quantity = fields.Float(string='Minimum quantity', digits=(16, 2), tracking=True,
                                    help='A booking is charged at least this quantity of the rate basis.')
    includes_fuel = fields.Boolean(string='Fuel included', tracking=True, help='The rate covers fuel, which the plant cost centre then pays.')
    date_from = fields.Date(string='In force from', required=True, default=fields.Date.context_today, tracking=True)
    date_to = fields.Date(string='In force until', tracking=True, help='Empty: until a later card replaces it.')
    cost_ownership = fields.Monetary(string='Ownership cost', groups=FINANCIAL, help='Information only: what the rate recovers.')
    cost_depreciation = fields.Monetary(string='Depreciation', groups=FINANCIAL, help='Information only: what the rate recovers.')
    cost_repairs = fields.Monetary(string='Repairs', groups=FINANCIAL, help='Information only: what the rate recovers.')
    cost_insurance = fields.Monetary(string='Insurance', groups=FINANCIAL, help='Information only: what the rate recovers.')
    cost_fuel = fields.Monetary(string='Fuel', groups=FINANCIAL, help='Information only: what the rate recovers.')
    note = fields.Text(string='Notes')
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved'), ('rejected', 'Rejected'),
                              ('retired', 'Retired')], string='Status', default='draft', required=True, readonly=True, tracking=True, index=True,
                             copy=False)
    submitted_by = fields.Many2one('res.users', string='Submitted by', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', string='Approved by', readonly=True, copy=False)
    approved_at = fields.Datetime(string='Approved on', readonly=True, copy=False)
    _server_fields = {'state', 'submitted_by', 'approved_by', 'approved_at'}

    @api.depends('resource_id', 'category_id', 'product_category_id', 'basis', 'date_from')
    def _compute_display_name(self):
        bases = dict(self._fields['basis']._description_selection(self.env))
        for rate in self:
            key = rate._jakh_key()[1]
            rate.display_name = '%s · %s · %s' % (key.display_name or '', bases.get(rate.basis, ''),
                                                  fields.Date.to_string(rate.date_from) if rate.date_from else '')

    def _jakh_key(self):
        """(field, record) this card prices."""
        self.ensure_one()
        for name in KEYS:
            if self[name]:
                return name, self[name]
        return KEYS[0], self.env['jakh.site.resource']

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and (any(set(values) & self._server_fields for values in values_list)
                                or any('default_' + name in self.env.context for name in self._server_fields)):
            raise AccessError(self.env._('Internal rate cards are submitted and approved by their own actions.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            if set(values) & self._server_fields:
                raise AccessError(self.env._('Internal rate cards are submitted and approved by their own actions.'))
            if self.filtered(lambda rate: rate.state not in ('draft', 'rejected')) and set(values) - {'note'}:
                raise UserError(self.env._('A submitted or approved rate card does not change. Retire it and add a new card from the day '
                                           'the new rate applies.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda rate: rate.state not in ('draft', 'rejected')):
            raise UserError(self.env._('Only draft or rejected rate cards can be deleted.'))
        return super().unlink()

    @api.constrains(*KEYS, *MONEY, 'minimum_quantity', 'date_from', 'date_to')
    def _check_card(self):
        for rate in self.sudo():
            if sum(bool(rate[name]) for name in KEYS) != 1:
                raise ValidationError(self.env._('A rate card is for one machine, one equipment type or category, or one product category.'))
            if rate.resource_id and rate.resource_id.kind != 'plant':
                raise ValidationError(self.env._('A rate card is for plant; labour crews keep their hourly rate.'))
            values = [rate[name] for name in MONEY] + [rate.minimum_quantity]
            if not all(math.isfinite(value) and value >= 0 for value in values):
                raise ValidationError(self.env._('Rates, costs and the minimum quantity cannot be negative.'))
            if rate.date_to and rate.date_to < rate.date_from:
                raise ValidationError(self.env._('A rate card ends on or after the day it comes into force.'))

    @api.constrains('state', 'date_from', 'date_to', *KEYS)
    def _check_one_in_force(self):
        for rate in self.filtered(lambda row: row.state == 'approved'):
            name, key = rate._jakh_key()
            domain = [('id', '!=', rate.id), ('company_id', '=', rate.company_id.id), ('state', '=', 'approved'), (name, '=', key.id),
                      '|', ('date_to', '=', False), ('date_to', '>=', rate.date_from)]
            if rate.date_to:
                domain.append(('date_from', '<=', rate.date_to))
            clash = self.sudo().search(domain, limit=1)
            if clash:
                raise ValidationError(self.env._('%(rate)s overlaps the approved rate card %(other)s. One approved card per machine, type or '
                                                 'category is in force on a day: retire it or choose other dates.',
                                                 rate=rate.display_name, other=clash.display_name))

    def _jakh_lock_key(self):
        """Serialise approvals of cards for the same machine, type or category: lock its row and touch
        it, so a concurrent approval that waited on the lock fails to serialise and retries with a fresh
        snapshot, in which it sees this approval (REPEATABLE READ; a lock alone would let it continue
        with its old snapshot and approve an overlapping card)."""
        for rate in self:
            _name, key = rate._jakh_key()
            lock_records(key.sudo(), budget=True)

    def _transition(self, **values):
        result = super(EquipmentRate, self.sudo()).write(values)
        for rate in self:
            self.env['jakh.audit.event']._append(rate.company_id, 'equipment_rate.' + rate.state, rate, {
                'basis': rate.basis, 'date_from': fields.Date.to_string(rate.date_from)})
        return result

    def action_submit(self):
        require_role(self.env, ['group_finance'])
        self.check_access('write')
        if self.filtered(lambda rate: rate.state not in ('draft', 'rejected')):
            raise UserError(self.env._('Submit a draft rate card.'))
        return self._transition(state='submitted', submitted_by=self.env.user.id)

    def action_approve(self):
        """Finance's own approval, and the last step of an approval rule. Whoever submitted a card never
        approves it. An open-ended card replaces the earlier open-ended card from its first day."""
        require_role(self.env, ['group_finance'])
        self.check_access('write')
        for rate in self:
            rate._jakh_lock_key()
            if rate.state != 'submitted':
                raise UserError(self.env._('Approve a submitted rate card.'))
            if rate.submitted_by == self.env.user:
                raise AccessError(self.env._('You submitted %s, so someone else in Finance must approve it.', rate.display_name))
            name, key = rate._jakh_key()
            if not rate.date_to:
                earlier = self.sudo().search([('company_id', '=', rate.company_id.id), ('state', '=', 'approved'), (name, '=', key.id),
                                              ('date_from', '<', rate.date_from), ('date_to', '=', False)])
                for old in earlier:
                    super(EquipmentRate, old).write({'date_to': rate.date_from - timedelta(days=1)})
                    old.message_post(body=self.env._('Replaced from %(day)s by %(rate)s.', day=fields.Date.to_string(rate.date_from),
                                                     rate=rate.display_name))
            rate._transition(state='approved', approved_by=self.env.user.id, approved_at=fields.Datetime.now())
        return True

    def action_reject(self):
        require_role(self.env, ['group_finance'])
        self.check_access('write')
        if self.filtered(lambda rate: rate.state != 'submitted'):
            raise UserError(self.env._('Reject a submitted rate card.'))
        return self._transition(state='rejected')

    def action_return_to_draft(self):
        require_role(self.env, ['group_finance'])
        self.check_access('write')
        if self.filtered(lambda rate: rate.state not in ('submitted', 'rejected')):
            raise UserError(self.env._('Only a submitted or rejected rate card goes back to draft.'))
        return self._transition(state='draft', submitted_by=False)

    def action_retire(self):
        """An approved card stops applying to new bookings; bookings that froze it keep it."""
        require_role(self.env, ['group_finance'])
        self.check_access('write')
        if self.filtered(lambda rate: rate.state != 'approved'):
            raise UserError(self.env._('Retire an approved rate card.'))
        return self._transition(state='retired')

    @api.model
    def _jakh_rate_for(self, resource, day):
        """The most specific approved card in force on ``day`` for a plant register entry: its own, then
        its machine's type, then its category; type and category cards for owned and leased plant only."""
        resource = resource.sudo()
        keys = [('resource_id', resource)]
        if resource.ownership in CARD_OWNERSHIP:
            category = resource.equipment_id.category_id
            keys += [('category_id', category), ('category_id', category.jakh_parent_id)]
        Rate = self.sudo()
        for name, key in keys:
            if not key:
                continue
            rate = Rate.search([('company_id', '=', resource.company_id.id), ('state', '=', 'approved'), (name, '=', key.id),
                                ('date_from', '<=', day), '|', ('date_to', '=', False), ('date_to', '>=', day)], limit=1)
            if rate:
                return rate
        return Rate.browse()


class EquipmentRateApproval(models.Model):
    """Rate cards follow JAKH approval rules (sequence 47); without a rule Finance approves them."""
    _name = 'jakh.equipment.rate'
    _inherit = ['jakh.approval.mixin', 'jakh.equipment.rate']
    _jakh_approval = {'groups': ('jakh_core.group_finance',), 'waiting': ('submitted',), 'amount': None, 'project': None,
                      'reject': True, 'return': 'action_return_to_draft', 'sequence': 47}


class ApprovalRule(models.Model):
    _inherit = 'jakh.approval.rule'

    @api.model
    def _jakh_recommended_rules(self):
        rules = super()._jakh_recommended_rules()
        finance = self.env.ref('jakh_core.group_finance').id
        rules['jakh.equipment.rate'] = [{'name': self.env._('Internal rate cards'), 'step_ids': [
            (0, 0, {'name': self.env._('Finance approval'), 'approver_kind': 'group', 'group_id': finance, 'due_days': 2})]}]
        return rules


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    rate_id = fields.Many2one('jakh.equipment.rate', string='Internal rate card', readonly=True, copy=False, ondelete='restrict',
                              groups=FINANCIAL, help='The approved card whose terms were frozen when the booking was allocated.')
    _server_fields = BaseAssignment._server_fields | {'rate_id'}

    def _jakh_rate_terms(self, day):
        rate = self.env['jakh.equipment.rate']._jakh_rate_for(self.resource_id, day)
        if not rate:
            return {**super()._jakh_rate_terms(day), 'rate_id': False}
        return {'rate_id': rate.id, 'rate_basis': rate.basis, 'unit_rate': rate.unit_rate, 'standby_rate': rate.standby_rate,
                'minimum_quantity': rate.minimum_quantity}

    @api.model
    def _jakh_open_commitments(self):
        """Opening commitments for bookings allocated before rates were frozen on bookings (critique 24),
        so that cancelling or closing one releases what it holds. Each freezes the terms in force on its
        first day (with no rate cards approved yet, its plant register entry's hourly rate) and appends
        one fact dated the upgrade day, without a budget check: the booking was allocated already.
        Bookings with a commitment are left alone, so running it again adds nothing. The ledger is never
        edited, and the fact's note names no date, since the upgrade day is the fact's own date."""
        Entry = self.env['jakh.project.control.entry'].sudo()
        opened = self.browse()
        for booking in self.sudo().search([('state', '=', 'approved')], order='id'):
            if Entry.search_count([('source_model', '=', booking._name), ('source_id', '=', booking.id), ('entry_type', '=', 'commitment')]):
                continue
            booking = booking.with_context(allowed_company_ids=booking.company_id.ids)
            if not booking.rate_basis:
                terms = booking._jakh_allocation_terms()
                super(BaseAssignment, booking).write(terms)
            booking._jakh_commit(booking._jakh_rated_cost(booking.planned_quantity),
                                 max(booking.planned_quantity, booking.minimum_quantity),
                                 notes='Opening commitment of a booking allocated before rates were frozen on bookings (upgrade)')
            opened |= booking
        return opened

    @api.model
    def _jakh_keep_entered_actual_costs(self):
        """Before rates were frozen on bookings, project managers typed a booking's actual cost, and
        preparing its actuals posted the typed amount. A booking still allocated with an amount typed
        keeps it: the amount becomes the one Finance set, with a reason saying so, and the change is
        audited, so preparing its actuals posts that amount rather than the frozen rate. Bookings whose
        amount Finance set already are left alone, so running it again changes nothing."""
        kept = self.sudo().search([('state', '=', 'approved'), ('actual_cost', '!=', 0), ('actual_cost_override', '=', False)], order='id')
        for booking in kept:
            super(BaseAssignment, booking).write({'actual_cost_override': True, 'actual_cost_reason': KEPT_ACTUAL_COST})
        kept._jakh_audit_cost_change()
        return kept
