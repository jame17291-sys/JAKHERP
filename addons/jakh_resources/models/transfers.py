"""Transfers between sites, and items lent to projects (31 October 2026, plan E5; owner decisions 3, 5, 8
and 17; critique 10, 15, 32, 33, 39 and 40).

A transfer moves machines from the plant register, and returnable items and tools, from one project to
another, from the yard to a project, or back to the yard. Cost follows location from the transfer on;
past charges never move:
- At dispatch, the releasing project's booking of each machine ends then (the audited early close), its
  final charge is prepared (the booking is completed by its charges) and the commitment it no longer needs
  is released. Its earlier facts stay as they are.
- At arrival, the receiving project's booking is allocated from that moment, at the rate in force then,
  with its commitment. The days in transit are charged to neither project (decision 8).
- Items leave the releasing project's "Returnable items on site" (or the yard) for a transit location at
  dispatch and arrive in the receiving project's at arrival, as dated stock moves. They stay company stock
  throughout: items on a project are charged by quantity and days from those moves (jakh.resource.charge),
  and tools counted by quantity once when they arrive (decision 5).

Consent (critique 10, 66). A transfer is approved on its own document, not in the approval engine: by
the releasing project's manager, the receiving project's manager and the plant team (the Plant & Equipment
Manager). A Director stands in for a project manager, or for the plant team, so a step never stays empty
(critique 7); whoever submitted the transfer consents to none of it, and the plant team's consent and the
projects' consents are given by different people. Only consent the transfer needs is asked: a transfer
from the yard has no releasing project, one back to the yard no receiving project.

The budget check of the receiving bookings runs when the transfer is approved (critique 40), together with
the capacity check, so a machine physically on site always books on arrival. People without financial data
(the plant team, decision 2) are told which WBS line lacks budget, never the amounts.

Transport (decision 8; critique 39): a haulier on a purchase order, or the supplier delivers. Inbound
transport is charged to the receiving project, the return to the yard to the releasing project; a project
manager may charge a move between projects to the releasing project instead. The haulier's order line is
raised through purchasing on the paying project's WBS line, for a product of a haulage and transport
category, and linked here: its commitment, receipt and bill are then reported as transport. Moves in the
company's own vehicles are not in this version: vehicles are not bookable plant yet.

Rights (decision 3): the plant team, project managers and Directors prepare transfers; nobody gains rights
on bookings or stock. Dispatch and arrival check the caller's role and then end, book and move as
superuser, recording the real user on the transfer, the bookings and the audit trail.

Borrowing from a sister company is not a transfer (decision 17): it is another legal entity, which needs
intercompany invoices with 5% UAE VAT unless both are in one VAT group. It is not in this version;
transfers stay within one legal entity.
"""
from collections import defaultdict
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.jakh_operations.models.cost_control import TRACKING_CLASSES
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, lock_records, require_role
from odoo.addons.jakh_operations.models.resource_workflow import SERVER_BOOKING

from .diary_plant import refuse_read_only

# Who prepares, dispatches and receives transfers.
TRANSFER_ROLES = ['group_plant', 'group_manager', 'group_project_manager']
# Products that move on transfers: lent to projects, never issued. Returnable and serialised items are
# charged by quantity and days; tools counted by quantity once, when they arrive (decision 5).
ITEM_CLASSES = ('returnable', 'serialised', 'quantity_tool')
STATES = [('draft', 'Draft'), ('submitted', 'Waiting for consent'), ('approved', 'Approved'), ('in_transit', 'In transit'),
          ('received', 'Received'), ('cancelled', 'Cancelled')]
CONSENTS = {
    'release': ('released_by', 'released_at', 'from_project_id'),
    'accept': ('accepted_by', 'accepted_at', 'to_project_id'),
    'plant': ('plant_approved_by', 'plant_approved_at', None),
}


class EquipmentTransfer(models.Model):
    _name = 'jakh.equipment.transfer'
    _description = 'Transfer between sites'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'planned_at desc, id desc'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company, index=True)
    from_project_id = fields.Many2one('project.project', string='From project', index='btree_not_null', tracking=True,
                                      help='The project releasing the machines and items. Empty: they leave the plant yard.')
    to_project_id = fields.Many2one('project.project', string='To project', index='btree_not_null', tracking=True,
                                    help='The project receiving them. Empty: they go back to the plant yard.')
    to_wbs_id = fields.Many2one('jakh.wbs', string='WBS line charged', check_company=True, tracking=True,
                                domain="[('project_id', '=', to_project_id), ('state', '=', 'released')]",
                                help='The receiving project\'s WBS line its bookings of the machines are charged to.')
    planned_at = fields.Datetime(string='Planned arrival', required=True, default=fields.Datetime.now, tracking=True,
                                 help='When the machines are expected on the receiving site: the budget and capacity checks book them '
                                      'from then.')
    dispatched_at = fields.Datetime(string='Dispatched on', tracking=True,
                                    help='When they left. Empty when dispatching: now. The releasing bookings end then.')
    received_at = fields.Datetime(string='Received on', tracking=True,
                                  help='When they arrived. Empty when receiving: now. The receiving bookings start then.')
    transport_mode = fields.Selection([('haulier', 'Haulier on a purchase order'), ('supplier', 'The supplier delivers')],
                                      string='Transport', required=True, default='haulier', tracking=True,
                                      help='Haulier: a purchase order line for the haulage, charged to the paying project. The supplier '
                                           'delivers: its price includes the move.')
    transport_charge_to = fields.Selection([('receiving', 'The receiving project'), ('releasing', 'The releasing project')],
                                           string='Transport charged to', compute='_compute_transport_charge_to', store=True,
                                           readonly=False, precompute=True, tracking=True,
                                           help='Inbound transport is charged to the receiving project, the return to the yard to the '
                                                'releasing project (decision 8).')
    transport_project_id = fields.Many2one('project.project', string='Transport paid by', compute='_compute_transport_project', store=True)
    transport_purchase_line_id = fields.Many2one('purchase.order.line', string='Haulage order line', check_company=True, groups=FINANCIAL,
                                                 tracking=True, copy=False,
                                                 help='The purchase order line of the haulier, on a WBS line of the project that pays for '
                                                      'the move. Its cost is reported as transport.')
    condition_out = fields.Text(string='Condition when dispatched')
    condition_in = fields.Text(string='Condition on arrival')
    line_ids = fields.One2many('jakh.equipment.transfer.line', 'transfer_id', string='Machines and items', copy=True)
    state = fields.Selection(STATES, string='Status', required=True, default='draft', readonly=True, tracking=True, index=True)
    submitted_by = fields.Many2one('res.users', string='Submitted by', readonly=True, copy=False)
    released_by = fields.Many2one('res.users', string='Released by', readonly=True, copy=False,
                                  help='The releasing project\'s manager, or a Director in their place.')
    released_at = fields.Datetime(string='Released on', readonly=True, copy=False)
    accepted_by = fields.Many2one('res.users', string='Accepted by', readonly=True, copy=False,
                                  help='The receiving project\'s manager, or a Director in their place.')
    accepted_at = fields.Datetime(string='Accepted on', readonly=True, copy=False)
    plant_approved_by = fields.Many2one('res.users', string='Approved by the plant team', readonly=True, copy=False,
                                        help='The Plant & Equipment Manager, or a Director in their place.')
    plant_approved_at = fields.Datetime(string='Approved by the plant team on', readonly=True, copy=False)
    dispatched_by = fields.Many2one('res.users', string='Dispatched by', readonly=True, copy=False)
    received_by = fields.Many2one('res.users', string='Received by', readonly=True, copy=False)
    needs_release = fields.Boolean(compute='_compute_needs', string='Needs the releasing project\'s consent')
    needs_acceptance = fields.Boolean(compute='_compute_needs', string='Needs the receiving project\'s consent')

    _server_fields = {'state', 'submitted_by', 'released_by', 'released_at', 'accepted_by', 'accepted_at', 'plant_approved_by',
                      'plant_approved_at', 'dispatched_by', 'received_by', 'name'}

    @api.depends('from_project_id', 'to_project_id')
    def _compute_transport_charge_to(self):
        for transfer in self:
            if not transfer.to_project_id:
                transfer.transport_charge_to = 'releasing'
            elif not transfer.from_project_id or not transfer.transport_charge_to:
                transfer.transport_charge_to = 'receiving'

    @api.depends('transport_charge_to', 'from_project_id', 'to_project_id', 'transport_mode')
    def _compute_transport_project(self):
        for transfer in self:
            side = transfer.from_project_id if transfer.transport_charge_to == 'releasing' else transfer.to_project_id
            transfer.transport_project_id = side if transfer.transport_mode == 'haulier' else False

    @api.depends('from_project_id', 'to_project_id')
    def _compute_needs(self):
        for transfer in self:
            transfer.needs_release = bool(transfer.from_project_id)
            transfer.needs_acceptance = bool(transfer.to_project_id)

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        if any(set(values) & (self._server_fields - {'name'}) for values in values_list):
            raise AccessError(self.env._('The status and consents of a transfer are set by its actions.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.equipment.transfer') or self.env._('New')
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            require_role(self.env, TRANSFER_ROLES)
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The status and consents of a transfer are set by its actions.'))
            editable = {'draft': None, 'approved': {'dispatched_at', 'condition_out', 'transport_purchase_line_id'},
                        'in_transit': {'received_at', 'condition_in', 'transport_purchase_line_id'},
                        'received': {'transport_purchase_line_id'}}
            for transfer in self:
                allowed = editable.get(transfer.state, set())
                if allowed is not None and set(values) - allowed - {'message_main_attachment_id'}:
                    raise UserError(self.env._('%(transfer)s is %(state)s: only a draft transfer changes.', transfer=transfer.name,
                                               state=dict(STATES)[transfer.state]))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda transfer: transfer.state != 'draft'):
            raise UserError(self.env._('Only a draft transfer can be deleted; cancel the others.'))
        return super().unlink()

    @api.constrains('from_project_id', 'to_project_id', 'company_id', 'to_wbs_id')
    def _check_sites(self):
        for transfer in self:
            if not transfer.from_project_id and not transfer.to_project_id:
                raise ValidationError(self.env._('A transfer moves from or to a project; the yard on both sides is a stock move.'))
            if transfer.from_project_id == transfer.to_project_id:
                raise ValidationError(self.env._('A transfer moves between two different sites.'))
            for project in (transfer.from_project_id | transfer.to_project_id).sudo():
                if project.company_id != transfer.company_id:
                    # Borrowing from a sister company is another legal entity (decision 17): not in this version.
                    raise ValidationError(self.env._('Transfers stay within one legal entity. Borrowing from a sister company needs '
                                                     'intercompany invoices and is not in this version.'))
            if transfer.to_wbs_id and transfer.to_wbs_id.project_id != transfer.to_project_id:
                raise ValidationError(self.env._('The WBS line charged belongs to the receiving project.'))

    @api.constrains('transport_purchase_line_id', 'transport_charge_to', 'transport_mode', 'from_project_id', 'to_project_id')
    def _check_transport(self):
        for transfer in self.sudo():
            if transfer.transport_charge_to == 'releasing' and not transfer.from_project_id:
                raise ValidationError(self.env._('A transfer from the yard charges its transport to the receiving project.'))
            if transfer.transport_charge_to == 'receiving' and not transfer.to_project_id:
                raise ValidationError(self.env._('A transfer back to the yard charges its transport to the releasing project.'))
            line = transfer.transport_purchase_line_id
            if not line:
                continue
            if transfer.transport_mode != 'haulier':
                raise ValidationError(self.env._('Link a haulage order line only when a haulier moves the transfer.'))
            target = line._jakh_cost_target()
            if not target or target[0] != transfer.transport_project_id:
                raise ValidationError(self.env._('The haulage order line must be charged to %(project)s, which pays for this move '
                                                 '(decision 8).', project=transfer.transport_project_id.display_name))
            if not line.product_id.categ_id._jakh_is_transport():
                raise ValidationError(self.env._('The haulage order line must be for a product of a haulage and transport category, '
                                                 'so its cost is reported as transport.'))

    # Workflow.

    def _jakh_transition(self, **values):
        """Write workflow values as superuser after the caller's checks, and audit them for the real user."""
        details = {}
        for key, value in values.items():
            if isinstance(value, models.BaseModel):
                value = value.id
            elif isinstance(value, datetime):
                value = fields.Datetime.to_string(value)
            details[key] = value
        for transfer in self:
            super(EquipmentTransfer, transfer.sudo()).write(values)
            self.env['jakh.audit.event']._append(transfer.company_id, 'equipment_transfer.' + transfer.state, transfer, details)
        return True

    def _jakh_yard(self):
        """The plant yard location: where machines and items wait between projects."""
        self.ensure_one()
        yard = self.company_id.sudo().jakh_plant_yard_location_id
        if not yard:
            raise UserError(self.env._('Choose the plant yard of %s (Purchase settings, Internal plant hire) for transfers from or to '
                                       'the yard.', self.company_id.name))
        return yard

    def _jakh_item_place(self, project):
        """Where items are held at ``project`` (its returnable items on site), or the yard."""
        self.ensure_one()
        return project._jakh_returnable_location() if project else self._jakh_yard()

    def _jakh_check_ready(self):
        """What a transfer needs before it asks for consent."""
        self.ensure_one()
        _ = self.env._
        if not self.line_ids:
            raise UserError(_('Add the machines and items %s moves.', self.name))
        (self.from_project_id | self.to_project_id)._jakh_assert_open()
        units = self.line_ids.filtered('equipment_id')
        items = self.line_ids - units
        if len(units.equipment_id) != len(units):
            raise UserError(_('List each machine once on a transfer.'))
        if units and self.to_project_id:
            if not self.to_wbs_id or self.to_wbs_id.state != 'released':
                raise UserError(_('Choose the released WBS line of %s that its bookings of the machines are charged to.',
                                  self.to_project_id.display_name))
            late = units.filtered(lambda line: not line.booked_until or line.booked_until <= self.planned_at)
            if late:
                raise UserError(_('Give each machine the date its booking on %(project)s ends, after the planned arrival: %(machine)s.',
                                  project=self.to_project_id.display_name, machine=late[0].equipment_id.display_name))
        for line in units:
            resource = line.sudo().resource_id
            if not resource or resource.kind != 'plant' or not resource.active:
                raise UserError(_('%s is not in the plant register: only registered machines are transferred.', line.equipment_id.display_name))
        if items:
            self._jakh_item_place(self.from_project_id)
            self._jakh_item_place(self.to_project_id)
            if self.to_project_id and not self.to_project_id.sudo().jakh_returnable_wbs_id:
                raise UserError(_('Choose the WBS line of %s that pays for returnable items on site (on the project form).',
                                  self.to_project_id.display_name))
        if self.transport_mode == 'haulier' and not self.transport_project_id:
            raise UserError(_('Say which project pays for the haulage.'))

    def action_submit(self):
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        for transfer in self:
            lock_records(transfer)
            if transfer.state != 'draft':
                raise UserError(self.env._('Submit a draft transfer.'))
            transfer._jakh_check_ready()
            transfer._jakh_transition(state='submitted', submitted_by=self.env.user, released_by=False, released_at=False,
                                      accepted_by=False, accepted_at=False, plant_approved_by=False, plant_approved_at=False)
            transfer.message_post(body=self.env._('Submitted for consent.'))
        return True

    def _jakh_may_consent(self, kind):
        """Whether the current user may give the ``kind`` consent of this transfer."""
        self.ensure_one()
        user = self.env.user
        if kind == 'plant':
            return user.has_group('jakh_core.group_plant') or user.has_group('jakh_core.group_manager')
        project = self[CONSENTS[kind][2]]
        # A Director stands in, so a project without a manager never leaves the step empty (critique 7).
        return bool(project) and (user == project.sudo().user_id or user.has_group('jakh_core.group_manager'))

    def _jakh_consent(self, kind):
        refuse_read_only(self.env)
        _ = self.env._
        user = self.env.user
        signer, moment, project_field = CONSENTS[kind]
        for transfer in self:
            lock_records(transfer, budget=True)
            if transfer.state != 'submitted':
                raise UserError(_('Only a transfer waiting for consent is consented to.'))
            if project_field and not transfer[project_field]:
                raise UserError(_('This transfer does not need that consent.'))
            if transfer[signer]:
                raise UserError(_('This consent is already given.'))
            if user == transfer.submitted_by:
                raise UserError(_('Whoever submitted a transfer does not consent to it.'))
            if not transfer._jakh_may_consent(kind):
                raise AccessError(_('Your role cannot give this consent to %s.', transfer.name))
            projects = transfer.released_by | transfer.accepted_by
            if (kind == 'plant' and user in projects) or (kind != 'plant' and user == transfer.plant_approved_by):
                raise UserError(_('The plant team\'s consent and the projects\' consents are given by different people.'))
            transfer._jakh_transition(**{signer: user, moment: fields.Datetime.now()})
            transfer.message_post(body={'release': _('Released by the releasing project.'), 'accept': _('Accepted by the receiving project.'),
                                        'plant': _('Approved by the plant team.')}[kind])
            if ((not transfer.from_project_id or transfer.released_by) and (not transfer.to_project_id or transfer.accepted_by)
                    and transfer.plant_approved_by):
                transfer._jakh_approve()
        return True

    def action_release(self):
        return self._jakh_consent('release')

    def action_accept(self):
        return self._jakh_consent('accept')

    def action_plant_approve(self):
        return self._jakh_consent('plant')

    def action_return_to_draft(self):
        """Refuse consent: the transfer goes back to its preparer, its consents cleared."""
        refuse_read_only(self.env)
        for transfer in self:
            lock_records(transfer, budget=True)
            if transfer.state != 'submitted':
                raise UserError(self.env._('Only a transfer waiting for consent goes back to draft.'))
            if not any(transfer._jakh_may_consent(kind) for kind in CONSENTS) and self.env.user != transfer.submitted_by:
                raise AccessError(self.env._('Your role cannot refuse consent to %s.', transfer.name))
            transfer._jakh_transition(state='draft', released_by=False, released_at=False, accepted_by=False, accepted_at=False,
                                      plant_approved_by=False, plant_approved_at=False)
            transfer.message_post(body=self.env._('Sent back to draft; its consents are cleared.'))
        return True

    def _jakh_outgoing(self, line, moment):
        """The releasing project's allocated bookings that hold ``line``'s machine at ``moment``."""
        self.ensure_one()
        if not self.from_project_id:
            return self.env['jakh.resource.assignment'].sudo()
        return self.env['jakh.resource.assignment'].sudo().search([
            ('resource_id', '=', line.sudo().resource_id.id), ('project_id', '=', self.from_project_id.id), ('state', '=', 'approved'),
            ('start_at', '<=', moment), ('end_at', '>', moment)])

    def _jakh_planned_booking(self, line, start):
        """The receiving booking of ``line``'s machine, unsaved: what arrival will allocate."""
        self.ensure_one()
        return self.env['jakh.resource.assignment'].sudo().new({
            'name': '%s · %s' % (self.name, line.equipment_id.name), 'resource_id': line.sudo().resource_id.id,
            'project_id': self.to_project_id.id, 'wbs_id': self.to_wbs_id.id, 'start_at': start, 'end_at': line.booked_until,
            'capacity_percent': line.capacity_percent, 'site_reference': self.name})

    def _jakh_approve(self):
        """All consents are in: the receiving bookings pass the capacity and budget checks now (critique
        40), so the machines book on arrival whatever the budget mode says then."""
        self.ensure_one()
        _ = self.env._
        planned = defaultdict(float)
        if self.to_project_id:
            for line in self.line_ids.filtered('equipment_id'):
                booking = self._jakh_planned_booking(line, self.planned_at)
                obstacle = booking.resource_id._jakh_booking_obstacle()
                if obstacle:
                    raise UserError(obstacle)
                if booking._jakh_over_capacity(exclude=self._jakh_outgoing(line, self.planned_at)):
                    raise UserError(_('%(machine)s is already booked beyond its capacity from %(start)s; change the dates or the share.',
                                      machine=line.equipment_id.display_name, start=self.planned_at))
                if booking._jakh_commits():
                    terms = booking._jakh_allocation_terms()
                    quantity = max(terms['planned_quantity'], terms['minimum_quantity'])
                    planned[booking.wbs_id] += self.company_id.currency_id.round(quantity * terms['unit_rate'])
        financial = self.env.user.has_group(FINANCIAL)
        for wbs, amount in planned.items():
            lock_records(wbs.sudo(), budget=True)
            try:
                with self.env.cr.savepoint():
                    wbs.sudo()._jakh_check_budget(amount, self.name, self.sudo(), _('Revise the budget, shorten the bookings or book a smaller share.'),
                                                  note_amounts=False)
            except UserError:
                if financial:
                    raise
                # The plant team does not see amounts (decision 2).
                raise UserError(_('%(wbs)s has not enough budget left for the machines this transfer books. Ask the project manager to '
                                  'revise the budget, or shorten the bookings.', wbs=wbs.display_name)) from None
        self._jakh_transition(state='approved')
        self.message_post(body=_('Approved: every consent is given.'))

    def action_dispatch(self):
        """The machines and items leave: the releasing bookings end and are charged, items go in transit."""
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        for transfer in self:
            lock_records(transfer)
            if transfer.state != 'approved':
                raise UserError(_('Dispatch an approved transfer.'))
            moment = transfer.dispatched_at or now
            if moment > now:
                raise UserError(_('Record a dispatch that has happened.'))
            for line in transfer.line_ids.filtered('equipment_id'):
                transfer._jakh_release_unit(line, moment)
            transit = transfer.company_id._jakh_returnable_transit()
            for line in transfer.line_ids.filtered('product_id'):
                line.sudo().move_out_id = transfer._jakh_move(line, transfer._jakh_item_place(transfer.from_project_id), transit, moment)
            transfer._jakh_transition(state='in_transit', dispatched_at=moment, dispatched_by=self.env.user)
            transfer.message_post(body=_('Dispatched on %s.', fields.Datetime.to_string(moment)))
        return True

    def _jakh_release_unit(self, line, moment):
        """End the releasing project's booking of ``line``'s machine at ``moment`` and prepare its final
        charge; the commitment it no longer needs is released. Its earlier charges and facts stay."""
        self.ensure_one()
        _ = self.env._
        for booking in self._jakh_outgoing(line, moment).with_context(_jakh_server_booking=SERVER_BOOKING):
            if not booking.start_at < moment:
                raise UserError(_('%(booking)s starts at the dispatch: cancel it on %(project)s instead of transferring it.',
                                  booking=booking.display_name, project=booking.project_id.display_name))
            reason = _('Transferred on %s.', self.name)
            if moment < booking.end_at:
                booking._jakh_close_at(moment, reason)
            values = {}
            if not booking.completion_reference:
                values['completion_reference'] = reason
            if line.actual_hours_out and booking.actual_hours <= 0:
                values['actual_hours'] = line.actual_hours_out
            if values:
                booking.write(values)
            if booking._jakh_charged_by_period():
                if (booking.rate_basis == 'hour' and not booking.actual_cost_override and booking.actual_hours <= 0
                        and booking._jakh_uncovered_periods()):
                    raise UserError(_('Enter the hours %(machine)s worked on %(project)s on the transfer: no approved site diary names it '
                                      'for part of its booking.', machine=line.equipment_id.display_name,
                                      project=booking.project_id.display_name))
                booking._jakh_complete_by_charges()
            else:
                booking.message_post(body=_('Ended by transfer %s; complete it with its actual hours and evidence.', self.name))
            line.sudo().assignment_out_id = booking

    def action_receive(self):
        """The machines and items arrive: the receiving bookings start, items are held on site or in the yard."""
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        Booking = self.env['jakh.resource.assignment'].sudo().with_context(_jakh_server_booking=SERVER_BOOKING)
        for transfer in self:
            lock_records(transfer)
            if transfer.state != 'in_transit':
                raise UserError(_('Receive a transfer in transit.'))
            moment = transfer.received_at or now
            if moment > now or moment < transfer.dispatched_at:
                raise UserError(_('Record an arrival that has happened, after the dispatch.'))
            store = (transfer.to_project_id.sudo().jakh_warehouse_id.lot_stock_id if transfer.to_project_id
                     else transfer.company_id.sudo().jakh_plant_yard_location_id)
            for line in transfer.line_ids.filtered('equipment_id'):
                if transfer.to_project_id:
                    if line.booked_until <= moment:
                        raise UserError(_('The booking of %s on the receiving project ends before its arrival; ask for a new transfer date.',
                                          line.equipment_id.display_name))
                    booking = Booking.create({
                        'name': '%s · %s' % (transfer.name, line.equipment_id.name), 'resource_id': line.sudo().resource_id.id,
                        'project_id': transfer.to_project_id.id, 'wbs_id': transfer.to_wbs_id.id, 'start_at': moment,
                        'end_at': line.booked_until, 'capacity_percent': line.capacity_percent, 'site_reference': transfer.name})
                    # The budget check ran when the transfer was approved (critique 40).
                    booking._jakh_allocate(check_budget=False)
                    booking.message_post(body=_('Booked on arrival of transfer %(transfer)s, received by %(user)s.', transfer=transfer.name,
                                                user=self.env.user.name))
                    line.sudo().assignment_in_id = booking
                if store:
                    # Server flows move registered machines (critique 32): only the stock location they show.
                    line.equipment_id.sudo().location_id = store
            transit = transfer.company_id._jakh_returnable_transit()
            for line in transfer.line_ids.filtered('product_id'):
                line.sudo().move_in_id = transfer._jakh_move(line, transit, transfer._jakh_item_place(transfer.to_project_id), moment)
                if transfer.to_project_id and line.tracking_class == 'quantity_tool':
                    self.env['jakh.resource.charge'].sudo()._jakh_charge_tool_assignment(line, moment)
            transfer._jakh_transition(state='received', received_at=moment, received_by=self.env.user)
            transfer.message_post(body=_('Received on %s.', fields.Datetime.to_string(moment)))
        return True

    def action_cancel(self):
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        for transfer in self:
            lock_records(transfer)
            if transfer.state not in ('draft', 'submitted', 'approved'):
                raise UserError(self.env._('A dispatched transfer is received, not cancelled.'))
            transfer._jakh_transition(state='cancelled')
        return True

    def _jakh_move(self, line, source, destination, moment):
        """Move ``line``'s items from ``source`` to ``destination`` at ``moment``, as a completed stock move
        dated then (charges count quantity and days from these moves). Company stock throughout, so no value moves."""
        self.ensure_one()
        product = line.product_id
        move = self.env['stock.move'].sudo().with_company(self.company_id).create({
            'product_id': product.id, 'product_uom_qty': line.quantity, 'uom_id': product.uom_id.id, 'location_id': source.id,
            'location_dest_id': destination.id, 'company_id': self.company_id.id, 'origin': self.name, 'reference': self.name,
            'jakh_transfer_line_id': line.id})
        move._action_confirm()
        move._action_assign()
        if product.uom_id.compare(move.quantity, line.quantity) < 0:
            raise UserError(self.env._('Only %(available)s %(unit)s of %(item)s is at %(place)s.', available=move.quantity,
                                       unit=product.uom_id.name, item=product.display_name, place=source.display_name))
        move.picked = True
        move._action_done()
        move.write({'date': moment})
        return move


class EquipmentTransferLine(models.Model):
    _name = 'jakh.equipment.transfer.line'
    _description = 'Machine or item on a transfer'
    _order = 'transfer_id, sequence, id'

    transfer_id = fields.Many2one('jakh.equipment.transfer', string='Transfer', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='transfer_id.company_id', store=True, string='Company')
    sequence = fields.Integer(default=10)
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', index='btree_not_null',
                                   help='A machine of the plant register.')
    resource_id = fields.Many2one('jakh.site.resource', string='Plant register entry', compute='_compute_resource', store=True,
                                  compute_sudo=True)
    product_id = fields.Many2one('product.product', string='Item', domain=[('is_storable', '=', True)],
                                 help='A returnable item or tool counted by quantity, lent from stock.')
    quantity = fields.Float(string='Quantity', default=1, digits='Product Unit')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    tracking_class = fields.Selection(TRACKING_CLASSES, string='Site tracking', compute='_compute_tracking_class')
    booked_until = fields.Datetime(string='Booked until',
                                   help='When the receiving project\'s booking of the machine ends.')
    capacity_percent = fields.Float(string='Share of the machine (%)', default=100)
    actual_hours_out = fields.Float(string='Hours worked before leaving', digits=(16, 2),
                                    help='For a machine charged by the hour: the hours it worked on the releasing project that no '
                                         'approved site diary records.')
    assignment_out_id = fields.Many2one('jakh.resource.assignment', string='Booking ended', readonly=True, copy=False)
    assignment_in_id = fields.Many2one('jakh.resource.assignment', string='Booking started', readonly=True, copy=False)
    move_out_id = fields.Many2one('stock.move', string='Stock move out', readonly=True, copy=False, groups='stock.group_stock_user')
    move_in_id = fields.Many2one('stock.move', string='Stock move in', readonly=True, copy=False, groups='stock.group_stock_user')

    @api.depends('product_id')
    def _compute_tracking_class(self):
        for line in self:
            line.tracking_class = line.product_id.sudo().categ_id._jakh_tracking_class() if line.product_id else False

    @api.depends('equipment_id')
    def _compute_resource(self):
        for line in self:
            line.resource_id = line.equipment_id.jakh_resource_ids.filtered('active')[:1]

    @api.constrains('equipment_id', 'product_id', 'quantity', 'capacity_percent')
    def _check_line(self):
        _ = self.env._
        for line in self:
            if bool(line.equipment_id) == bool(line.product_id):
                raise ValidationError(_('A transfer line moves one machine, or a quantity of one item.'))
            if line.product_id:
                if line.product_id.sudo().categ_id._jakh_tracking_class() not in ITEM_CLASSES:
                    raise ValidationError(_('%s is not lent to projects: issue it through a material request.', line.product_id.display_name))
                if line.quantity <= 0:
                    raise ValidationError(_('Move a positive quantity of %s.', line.product_id.display_name))
            if line.equipment_id and not 0 < line.capacity_percent <= 100:
                raise ValidationError(_('Book a share of the machine between zero and 100%.'))

    @api.model_create_multi
    def create(self, values_list):
        transfers = self.env['jakh.equipment.transfer'].browse([values.get('transfer_id') for values in values_list if values.get('transfer_id')])
        if not self.env.su and transfers.filtered(lambda transfer: transfer.state != 'draft'):
            raise UserError(self.env._('Only a draft transfer changes.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and self.transfer_id.filtered(lambda transfer: transfer.state != 'draft'):
            raise UserError(self.env._('Only a draft transfer changes.'))
        return super().write(values)

    def unlink(self):
        if self.transfer_id.filtered(lambda transfer: transfer.state != 'draft'):
            raise UserError(self.env._('Only a draft transfer changes.'))
        return super().unlink()


class StockMove(models.Model):
    _inherit = 'stock.move'

    jakh_transfer_line_id = fields.Many2one('jakh.equipment.transfer.line', string='Transfer line', readonly=True, index='btree_not_null',
                                            copy=False)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and any(values.get('jakh_transfer_line_id') for values in values_list):
            raise AccessError(self.env._('Transfers between sites move their items themselves.'))
        return super().create(values_list)


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    jakh_returnable_project_id = fields.Many2one(related='location_id.jakh_returnable_project_id', store=True, index='btree_not_null',
                                                 string='Lent to project')


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_plant_yard_location_id = fields.Many2one('stock.location', string='Plant yard', domain="[('usage', '=', 'internal')]",
                                                  help='The stock location of the plant yard: machines and items transferred back to the '
                                                       'yard are held there, and loans leave from it.')
    jakh_returnable_transit_location_id = fields.Many2one('stock.location', string='Returnable items in transit', readonly=True)

    def _jakh_returnable_transit(self):
        """The location holding items between dispatch and arrival, created on first use. A transit location:
        company stock, in no store and on no project, so nobody is charged for the days in transit."""
        self.ensure_one()
        company = self.sudo()
        if not company.jakh_returnable_transit_location_id:
            company.jakh_returnable_transit_location_id = self.env['stock.location'].sudo().create({
                'name': self.env._('Returnable items in transit'), 'usage': 'transit', 'company_id': company.id})
        return company.jakh_returnable_transit_location_id


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_plant_yard_location_id = fields.Many2one(related='company_id.jakh_plant_yard_location_id', readonly=False)
