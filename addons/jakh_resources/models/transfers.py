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
the capacity check, counting what the other approved transfers onto the same WBS line will commit when they
arrive. People without financial data (the plant team, decision 2), and anyone who cannot read the receiving
WBS line, are told which line lacks budget, never the amounts. From approval until arrival the transfer holds
its machines for the receiving project: no other booking or transfer takes them, and a machine moves on one
open transfer at a time. Arrival books from the actual arrival; an arrival earlier than planned, or a rate
that rose since approval, checks only the cost above what approval checked. A transfer whose arrival cannot
book (a breakdown in transit, a booking that would end before it arrives) is cancelled in transit by the
plant team or a Director: its machines and items go to the plant yard, booked to no project.

Hours (critique 25): for a machine charged by the hour, "Hours worked before leaving" are the hours no
approved site diary records, entered up to dispatch. The releasing booking's actual hours are those plus the
diary hours, so its final charge and the hour meter both take exactly the hours entered.

Items move by quantity, or by serial or lot number for items tracked that way, so custody follows the very
item. A move dated back into a month already charged for items on site is refused: charged months stay as
charged.

Transport (decision 8; critique 39): a haulier on a purchase order, or the supplier delivers. Inbound
transport is charged to the receiving project, the return to the yard to the releasing project; a project
manager may charge a move between projects to the releasing project instead. The haulier's order line is
raised through purchasing on the paying project's WBS line, for a product of a haulage and transport
category, and linked here by a project manager, a Director or Finance: its commitment, receipt and bill are
then reported as transport. A transfer moved by a haulier and dispatched with no order line linked is a
data-quality exception (Z09) until one is. Moves in the company's own vehicles are not in this version:
vehicles are not bookable plant yet.

Rights (decision 3): the plant team, project managers and Directors prepare transfers; nobody gains rights
on bookings or stock. Dispatch and arrival check the caller's role and then end, book and move as
superuser, recording the real user on the transfer, the bookings and the audit trail.

Borrowing from a sister company is not a transfer (decision 17): it is another legal entity, which needs
intercompany invoices with 5% UAE VAT unless both are in one VAT group. It is not in this version;
transfers stay within one legal entity.

Transfers for an approved equipment and tool request (1 November 2026, plan E4). When the receiving project's
manager or a Director approved the request, its approvers consented for the receiving project and the plant
team, so only the releasing project's consent is asked on the transfer (critique 10); one from the yard is
approved when it is raised, after the same checks. A low-value request stores alone approved consents only to
loans from the yard: its transfers from other projects ask every consent. The consent of the request holds
for the transfer as raised: sent back to draft, it asks every consent again. The plant team or stores raise it
through the request's Fulfil, which checks their role (decision 3); a transfer raised for a request is
cancelled, not deleted, so the request knows.

Operators and items due back (1 November 2026, plan E7). The receiving booking of a machine takes the operator
its line names, else the releasing booking's; the operator may change until arrival. Lifting equipment is checked
at the last consent and again on arrival (operators.py). Item lines say when the items are due back (from the
request line's last day when a request raised them): Tool and returnable custody lists items still on site after
it as overdue.
"""
from collections import defaultdict
from datetime import datetime

from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL

from odoo.addons.jakh_core.workflow import has_server_defaults, local_moment
from odoo.addons.jakh_operations.models.cost_control import TRACKING_CLASSES
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, lock_records, require_role
from odoo.addons.jakh_operations.models.resource_workflow import SERVER_BOOKING

from .diary_plant import refuse_read_only
from .plant import HOLDING_STATES, OPERATOR_MODES

# Fulfilling an approved equipment and tool request raises transfers for the plant team or stores, after its
# own role check (plan E4): this object in the context under '_jakh_server_transfer' skips only the role check
# of creating one. A Python object, so no client request can carry it.
SERVER_TRANSFER = object()

# Who prepares, dispatches and receives transfers.
TRANSFER_ROLES = ['group_plant', 'group_manager', 'group_project_manager']
# Who links the haulier's order line (decision 8): people with financial data who handle the order.
TRANSPORT_LINKERS = ['group_manager', 'group_project_manager', 'group_finance']
# Who cancels a transfer in transit, sending its machines and items to the yard.
TRANSIT_CANCELLERS = ['group_plant', 'group_manager']
# A transfer in these states holds its machines: none moves on two open transfers at once.
OPEN_STATES = ('submitted', 'approved', 'in_transit')
# Who sees every project's returnable items on site; project managers and planners see their projects'.
RETURNABLE_KEEPERS = ('group_plant', 'group_storekeeper', 'group_manager', 'group_finance', 'group_auditor')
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
    dispatched_at = fields.Datetime(string='Dispatched on', tracking=True, copy=False,
                                    help='When they left. Empty when dispatching: now. The releasing bookings end then.')
    received_at = fields.Datetime(string='Received on', tracking=True, copy=False,
                                  help='When they arrived. Empty when receiving: now. The receiving bookings start then.')
    transport_mode = fields.Selection([('haulier', 'Haulier on a purchase order'), ('supplier', 'The supplier delivers'),
                                       ('own', 'Our own truck')],
                                      string='Transport', required=True, default='haulier', tracking=True,
                                      help='Haulier: a purchase order line for the haulage, charged to the paying project. The supplier '
                                           'delivers: its price includes the move. Our own truck: no order is '
                                           'needed, and the truck\'s own hours and fuel are charged as usual.')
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
    state = fields.Selection(STATES, string='Status', required=True, default='draft', readonly=True, tracking=True, index=True, copy=False)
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
    needs_plant_approval = fields.Boolean(compute='_compute_needs', string='Needs the plant team\'s consent')
    request_id = fields.Many2one('jakh.equipment.request', string='Equipment and tool request', readonly=True, copy=False,
                                 index='btree_not_null', help='The approved request this transfer fulfils.')
    created_from_request_by = fields.Many2one('res.users', string='Raised from the request by', readonly=True, copy=False)
    request_consented = fields.Boolean(string='Consented on its request', readonly=True, copy=False,
                                       help='The request\'s approvers consented for the receiving project and the plant team, so only the '
                                            'releasing project consents here. Cleared when the transfer goes back to draft.')

    _server_fields = {'state', 'submitted_by', 'released_by', 'released_at', 'accepted_by', 'accepted_at', 'plant_approved_by',
                      'plant_approved_at', 'dispatched_by', 'received_by', 'name'}
    # Set only by Fulfil of an approved equipment and tool request (plan E4).
    _request_fields = {'request_id', 'created_from_request_by', 'request_consented'}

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

    @api.depends('from_project_id', 'to_project_id', 'request_consented')
    def _compute_needs(self):
        for transfer in self:
            transfer.needs_release = bool(transfer.from_project_id)
            # An approved request consented for the receiving project and the plant team (plan E4).
            transfer.needs_acceptance = bool(transfer.to_project_id) and not transfer.request_consented
            transfer.needs_plant_approval = not transfer.request_consented

    def _jakh_needs(self, kind):
        self.ensure_one()
        return {'release': self.needs_release, 'accept': self.needs_acceptance, 'plant': self.needs_plant_approval}[kind]

    @api.model_create_multi
    def create(self, values_list):
        if self.env.context.get('_jakh_server_transfer') is not SERVER_TRANSFER:
            require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        # Defaults from the caller's context count as values: they would be applied after these checks.
        if (any(set(values) & (self._server_fields - {'name'}) for values in values_list)
                or has_server_defaults(self.env, self._server_fields - {'name'})):
            raise AccessError(self.env._('The status and consents of a transfer are set by its actions.'))
        if has_server_defaults(self.env, self._request_fields) or (
                not self.env.su and any(set(values) & self._request_fields for values in values_list)):
            raise AccessError(self.env._('Transfers for a request are raised by its Fulfil.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.equipment.transfer') or self.env._('New')
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & (self._server_fields | self._request_fields):
                raise AccessError(self.env._('The status and consents of a transfer are set by its actions.'))
            if 'transport_purchase_line_id' in values and set(values) <= {'transport_purchase_line_id', 'message_main_attachment_id'}:
                return self._jakh_link_transport(values)
            require_role(self.env, TRANSFER_ROLES)
            # Approved: the dispatch time, the condition and the hours worked before leaving (on the lines) are
            # entered up to dispatch. Until arrival the lines' operator changes too (plan E7): the lines' own write
            # says which of their fields change in each state, and lines are added or removed in draft only.
            editable = {'draft': None, 'submitted': {'line_ids'},
                        'approved': {'dispatched_at', 'condition_out', 'line_ids', 'transport_purchase_line_id'},
                        'in_transit': {'received_at', 'condition_in', 'line_ids', 'transport_purchase_line_id'},
                        'received': {'transport_purchase_line_id'}}
            for transfer in self:
                allowed = editable.get(transfer.state, set())
                if allowed is not None and set(values) - allowed - {'message_main_attachment_id'}:
                    raise UserError(self.env._('%(transfer)s is %(state)s: only a draft transfer changes.', transfer=transfer.name,
                                               state=dict(STATES)[transfer.state]))
        return super().write(values)

    def _jakh_link_transport(self, values):
        """Link the haulier's order line (decision 8). Project managers, Directors and Finance, who handle the
        order and its bill, link it at any time before the transfer is cancelled; Finance reads transfers only,
        so the link is written as superuser once the caller's role and access are checked."""
        require_role(self.env, TRANSPORT_LINKERS)
        if not self.env.user.has_group(FINANCIAL):
            raise AccessError(self.env._('Your JAKH role cannot perform this action.'))
        self.check_access('read')
        if self.filtered(lambda transfer: transfer.state == 'cancelled'):
            raise UserError(self.env._('A cancelled transfer has no haulage.'))
        # The order line's project, company and category are checked by _check_transport.
        return super(EquipmentTransfer, self.sudo()).write(values)

    def unlink(self):
        if self.filtered(lambda transfer: transfer.state != 'draft'):
            raise UserError(self.env._('Only a draft transfer can be deleted; cancel the others.'))
        if not self.env.su and self.filtered('request_id'):
            raise UserError(self.env._('A transfer raised for an equipment and tool request is cancelled, not deleted, so its request '
                                       'knows the line is open again.'))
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
        self._jakh_check_machines_free()

    def _jakh_check_machines_free(self):
        """A machine moves on one open transfer at a time: from submission until it is received or the transfer
        is cancelled, no other transfer lists it. The machines' register entries are locked so two transfers
        submitted at once cannot both pass."""
        self.ensure_one()
        units = self.line_ids.filtered('equipment_id').sudo()
        if not units:
            return
        lock_records(units.resource_id, budget=True)
        other = self.env['jakh.equipment.transfer.line'].sudo().search([
            ('equipment_id', 'in', units.equipment_id.ids), ('transfer_id', '!=', self.id), ('transfer_id.state', 'in', OPEN_STATES)], limit=1)
        if other:
            raise UserError(self.env._('%(machine)s is already on transfer %(transfer)s: receive or cancel that one first.',
                                       machine=other.equipment_id.display_name, transfer=other.transfer_id.name))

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
            if not transfer._jakh_needs(kind):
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
            if transfer._jakh_consented():
                transfer._jakh_approve()
        return True

    def _jakh_consented(self):
        """Whether every consent this transfer needs is given."""
        self.ensure_one()
        return all(not self._jakh_needs(kind) or self[signer] for kind, (signer, _moment, _project) in CONSENTS.items())

    def _jakh_submit_from_request(self):
        """Submit transfers that Fulfil raised for an approved equipment and tool request (plan E4). Fulfil
        checked its caller's role (decision 3). Where the request's approvers consented for the receiving project
        and the plant team, a transfer from another project waits for that project's consent, and one from the
        yard is approved now, after the checks approval runs (capacity and budget, critique 40); otherwise it
        waits for every consent a transfer needs."""
        _ = self.env._
        for transfer in self:
            lock_records(transfer.sudo())
            if transfer.state != 'draft' or not transfer.request_id:
                raise UserError(_('Only a draft transfer raised for a request is submitted this way.'))
            transfer._jakh_check_ready()
            transfer._jakh_transition(state='submitted', submitted_by=self.env.user, released_by=False, released_at=False,
                                      accepted_by=False, accepted_at=False, plant_approved_by=False, plant_approved_at=False)
            if transfer.request_consented:
                body = _('Raised for %(request)s by %(user)s. Its approvers consented for the receiving project and the plant team.',
                         request=transfer.request_id.name, user=self.env.user.name)
            else:
                body = _('Raised for %(request)s by %(user)s. The receiving project\'s manager did not review that request, so this '
                         'transfer asks every consent.', request=transfer.request_id.name, user=self.env.user.name)
            transfer.message_post(body=body)
            if transfer._jakh_consented():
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
            # The request's consent was for the transfer as raised: changed, it asks every consent again.
            transfer._jakh_transition(state='draft', released_by=False, released_at=False, accepted_by=False, accepted_at=False,
                                      plant_approved_by=False, plant_approved_at=False, request_consented=False)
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
            'capacity_percent': line.capacity_percent, 'site_reference': self.name, **self._jakh_operator_values(line, start)})

    def _jakh_operator_values(self, line, moment):
        """Who operates ``line``'s machine on the receiving project (plan E7): the line's operator, else the operator of
        the releasing booking that held it at ``moment`` (or ended at dispatch)."""
        self.ensure_one()
        line = line.sudo()
        if line.operator_mode:
            mode, employee = line.operator_mode, line.operator_employee_id
        else:
            held = line.assignment_out_id or self._jakh_outgoing(line, min(moment, self.dispatched_at or moment))[:1]
            mode, employee = held.operator_mode or 'none', held.operator_employee_id
        return {'operator_mode': mode, 'operator_employee_id': employee.id if mode == 'own' else False}

    def _jakh_pending_on(self, wbs):
        """What the other approved transfers onto ``wbs`` will commit when they arrive: the cost their approval
        checked, for the machines not received yet."""
        self.ensure_one()
        lines = self.env['jakh.equipment.transfer.line'].sudo().search([
            ('transfer_id.to_wbs_id', '=', wbs.id), ('transfer_id.state', 'in', ('approved', 'in_transit')), ('transfer_id', '!=', self.id),
            ('equipment_id', '!=', False), ('assignment_in_id', '=', False)])
        return self.company_id.currency_id.round(sum(lines.mapped('checked_cost')))

    def _jakh_check_transfer_budget(self, wbs, amount, remedy):
        """Run ``wbs``'s budget check for ``amount`` more, on top of what the other approved transfers onto it
        will commit. The refusal names amounts only to people with financial data who may read the line;
        the plant team, and a releasing project's manager who cannot read the receiving project, are told
        which line lacks budget (decision 2)."""
        self.ensure_one()
        _ = self.env._
        lock_records(wbs.sudo(), budget=True)
        pending = self._jakh_pending_on(wbs)
        label = _('%s, with the transfers approved before it', self.name) if pending else self.name
        disclose = self.env.user.has_group(FINANCIAL) and self.env['jakh.wbs'].browse(wbs.id).has_access('read')
        try:
            with self.env.cr.savepoint():
                wbs.sudo()._jakh_check_budget(amount + pending, label, self.sudo(), remedy, note_amounts=False)
        except UserError:
            if disclose:
                raise
            raise UserError(_('%(wbs)s has not enough budget left for the machines this transfer books. Ask the project manager to '
                              'revise the budget, or shorten the bookings.', wbs=wbs.display_name)) from None

    def _jakh_booking_cost(self, booking):
        """The commitment allocating ``booking`` (saved or not) will record: its planned quantity, at least
        the minimum, at the rate in force on its first day."""
        if not booking._jakh_commits():
            return 0.0
        terms = booking._jakh_allocation_terms()
        quantity = max(terms['planned_quantity'], terms['minimum_quantity'])
        return self.company_id.currency_id.round(quantity * terms['unit_rate'])

    def _jakh_approve(self):
        """All consents are in: the receiving bookings pass the capacity and budget checks now (critique
        40), counting the other approved transfers onto the same WBS line; from now on the transfer holds
        its machines, so they book on arrival."""
        self.ensure_one()
        _ = self.env._
        self._jakh_check_machines_free()
        planned = defaultdict(float)
        checked = {}
        if self.to_project_id:
            for line in self.line_ids.filtered('equipment_id'):
                booking = self._jakh_planned_booking(line, self.planned_at)
                obstacle = booking.resource_id._jakh_booking_obstacle() or booking._jakh_operator_issue()[0]
                if obstacle:
                    raise UserError(obstacle)
                if booking.with_context(jakh_transfer_id=self.id)._jakh_over_capacity(exclude=self._jakh_outgoing(line, self.planned_at)):
                    raise UserError(_('%(machine)s is already booked beyond its capacity from %(start)s; change the dates or the share.',
                                      machine=line.equipment_id.display_name, start=self.planned_at))
                checked[line] = self._jakh_booking_cost(booking)
                planned[booking.wbs_id] += checked[line]
        for wbs, amount in planned.items():
            self._jakh_check_transfer_budget(wbs, amount, _('Revise the budget, shorten the bookings or book a smaller share.'))
        for line, cost in checked.items():
            line.sudo().checked_cost = cost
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
            source = transfer.line_ids.filtered('product_id') and transfer._jakh_item_place(transfer.from_project_id)
            for line in transfer.line_ids.filtered('product_id'):
                transfer._jakh_refuse_charged_month(line, source, moment)
                line.sudo().move_out_id = transfer._jakh_move(line, source, transit, moment)
            transfer._jakh_transition(state='in_transit', dispatched_at=moment, dispatched_by=self.env.user)
            transfer.message_post(body=_('Dispatched on %s.', local_moment(transfer.company_id, moment)))
        return True

    def _jakh_refuse_charged_month(self, line, location, moment):
        """Items held on a project are charged month by month from the dated moves: a move dated back into a
        month already charged there would leave that charge wrong, so it is refused."""
        self.ensure_one()
        if not location.sudo().jakh_returnable_project_id:
            return
        zone = ZoneInfo(self.company_id.tz or 'Asia/Dubai')
        day = moment.replace(tzinfo=ZoneInfo('UTC')).astimezone(zone).date()
        charged = self.env['jakh.resource.charge'].sudo().search([
            ('stock_location_id', '=', location.id), ('product_id', '=', line.product_id.id), ('kind', '=', 'returnable'),
            ('correction_of_id', '=', False), ('period_end', '>=', day)], order='period_end desc', limit=1)
        if charged:
            raise UserError(self.env._('%(item)s at %(place)s is charged up to %(day)s already: record the move after that day.',
                                       item=line.product_id.display_name, place=location.display_name,
                                       day=fields.Date.to_string(charged.period_end)))

    def _jakh_release_unit(self, line, moment):
        """End the releasing project's booking of ``line``'s machine at ``moment`` and prepare its final
        charge; the commitment it no longer needs is released and the hours worked are added to the meter.
        Its earlier charges and facts stay. A machine leaves the project that holds it, or the yard."""
        self.ensure_one()
        _ = self.env._
        outgoing = self._jakh_outgoing(line, moment)
        resource = line.sudo().resource_id
        if self.from_project_id and not outgoing:
            raise UserError(_('No allocated booking of %(project)s holds %(machine)s on %(moment)s: transfer it from where it is.',
                              project=self.from_project_id.display_name, machine=line.equipment_id.display_name,
                              moment=local_moment(self.company_id, moment)))
        if not self.from_project_id and self.env['jakh.resource.assignment'].sudo().search_count([
                ('resource_id', '=', resource.id), ('state', 'in', HOLDING_STATES), ('start_at', '<=', moment), ('end_at', '>', moment)]):
            raise UserError(_('%(machine)s is booked on a project on %(moment)s, not in the yard: transfer it from that project.',
                              machine=line.equipment_id.display_name, moment=local_moment(self.company_id, moment)))
        for booking in outgoing.with_context(_jakh_server_booking=SERVER_BOOKING):
            if not booking.start_at < moment:
                raise UserError(_('%(booking)s starts at the dispatch: cancel it on %(project)s instead of transferring it.',
                                  booking=booking.display_name, project=booking.project_id.display_name))
            reason = _('Transferred on %s.', self.name)
            if moment < booking.end_at:
                booking._jakh_close_at(moment, reason)
            values = {}
            if not booking.completion_reference:
                values['completion_reference'] = reason
            if line.actual_hours_out > 0 and booking.actual_hours <= 0:
                # The hours entered are those no approved diary records; the booking's actual hours are its
                # total, which completion and the meter reduce by the diary hours (plan E3).
                values['actual_hours'] = booking._jakh_diary_hours() + line.actual_hours_out
            if values:
                booking.write(values)
            if booking._jakh_charged_by_period():
                if (booking.rate_basis == 'hour' and not booking.actual_cost_override and booking.actual_hours <= 0
                        and booking._jakh_uncovered_periods()):
                    raise UserError(_('Enter the hours %(machine)s worked on %(project)s on the transfer: no approved site diary names it '
                                      'for part of its booking.', machine=line.equipment_id.display_name,
                                      project=booking.project_id.display_name))
                booking._jakh_complete_by_charges()
                booking._jakh_record_meter()
            else:
                booking.message_post(body=_('Ended by transfer %s; complete it with its actual hours and evidence.', self.name))
            line.sudo().assignment_out_id = booking

    def action_receive(self):
        """The machines and items arrive: the receiving bookings start, items are held on site or in the yard."""
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        for transfer in self:
            lock_records(transfer)
            if transfer.state != 'in_transit':
                raise UserError(_('Receive a transfer in transit.'))
            moment = transfer.received_at or now
            if moment > now or moment < transfer.dispatched_at:
                raise UserError(_('Record an arrival that has happened, after the dispatch.'))
            store = (transfer.to_project_id.sudo().jakh_warehouse_id.lot_stock_id if transfer.to_project_id
                     else transfer.company_id.sudo().jakh_plant_yard_location_id)
            # The transfer's own hold on its machines does not stand in the way of its arrival.
            Booking = self.env['jakh.resource.assignment'].sudo().with_context(_jakh_server_booking=SERVER_BOOKING,
                                                                                jakh_transfer_id=transfer.id)
            extra = defaultdict(float)
            bookings = []
            for line in transfer.line_ids.filtered('equipment_id'):
                if transfer.to_project_id:
                    if line.booked_until <= moment:
                        raise UserError(_('The booking of %s on the receiving project ends before its arrival: cancel the transfer, which '
                                          'sends it to the yard, and transfer it again.', line.equipment_id.display_name))
                    booking = Booking.create({
                        'name': '%s · %s' % (transfer.name, line.equipment_id.name), 'resource_id': line.sudo().resource_id.id,
                        'project_id': transfer.to_project_id.id, 'wbs_id': transfer.to_wbs_id.id, 'start_at': moment,
                        'end_at': line.booked_until, 'capacity_percent': line.capacity_percent, 'site_reference': transfer.name,
                        **transfer._jakh_operator_values(line, moment)})
                    # The budget check ran when the transfer was approved (critique 40); only what costs more than it
                    # checked, from an earlier arrival or a higher rate, is checked again now.
                    more = transfer.company_id.currency_id.round(transfer._jakh_booking_cost(booking) - line.sudo().checked_cost)
                    if more > 0:
                        extra[booking.wbs_id] += more
                    bookings.append((line, booking))
            for wbs, amount in extra.items():
                transfer._jakh_check_transfer_budget(wbs, amount, _('Revise the budget before receiving the machines.'))
            for line, booking in bookings:
                booking._jakh_allocate(check_budget=False)
                booking.message_post(body=_('Booked on arrival of transfer %(transfer)s, received by %(user)s.', transfer=transfer.name,
                                            user=self.env.user.name))
                line.sudo().assignment_in_id = booking
            for line in transfer.line_ids.filtered('equipment_id'):
                if store:
                    # Server flows move registered machines (critique 32): only the stock location they show.
                    line.equipment_id.sudo().location_id = store
            transit = transfer.company_id._jakh_returnable_transit()
            destination = transfer.line_ids.filtered('product_id') and transfer._jakh_item_place(transfer.to_project_id)
            for line in transfer.line_ids.filtered('product_id'):
                transfer._jakh_refuse_charged_month(line, destination, moment)
                line.sudo().move_in_id = transfer._jakh_move(line, transit, destination, moment)
                if transfer.to_project_id and line.tracking_class == 'quantity_tool':
                    self.env['jakh.resource.charge'].sudo()._jakh_charge_tool_assignment(line, moment)
            transfer._jakh_transition(state='received', received_at=moment, received_by=self.env.user)
            transfer.message_post(body=_('Received on %s.', local_moment(transfer.company_id, moment)))
        return True

    def action_cancel(self):
        """Cancel a transfer before dispatch; in transit, the plant team or a Director cancels it and its
        machines and items go to the plant yard, booked to no project (an arrival that cannot book)."""
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        for transfer in self:
            lock_records(transfer)
            if transfer.state == 'in_transit':
                transfer._jakh_cancel_in_transit()
                continue
            if transfer.state not in ('draft', 'submitted', 'approved'):
                raise UserError(self.env._('A received transfer is not cancelled: transfer the machines and items again.'))
            transfer._jakh_transition(state='cancelled')
        return True

    def _jakh_cancel_in_transit(self):
        self.ensure_one()
        _ = self.env._
        require_role(self.env, TRANSIT_CANCELLERS)
        moment = fields.Datetime.now()
        items = self.line_ids.filtered('product_id')
        yard = self._jakh_yard() if items else self.company_id.sudo().jakh_plant_yard_location_id
        for line in self.line_ids.filtered('equipment_id'):
            if yard:
                line.equipment_id.sudo().location_id = yard
        transit = self.company_id._jakh_returnable_transit()
        for line in items:
            line.sudo().move_in_id = self._jakh_move(line, transit, yard, moment)
        self._jakh_transition(state='cancelled')
        self.message_post(body=_('Cancelled in transit by %s: the machines and items are at the plant yard, booked to no project.',
                                 self.env.user.name))

    def _jakh_move(self, line, source, destination, moment):
        """Move ``line``'s items from ``source`` to ``destination`` at ``moment``, as a completed stock move
        dated then (charges count quantity and days from these moves). Company stock throughout, so no value
        moves. An item tracked by serial or lot number moves by that number, never one the reservation picks."""
        self.ensure_one()
        product = line.product_id
        move = self.env['stock.move'].sudo().with_company(self.company_id).create({
            'product_id': product.id, 'product_uom_qty': line.quantity, 'uom_id': product.uom_id.id, 'location_id': source.id,
            'location_dest_id': destination.id, 'company_id': self.company_id.id, 'origin': self.name, 'reference': self.name,
            'jakh_transfer_line_id': line.id})
        move._action_confirm()
        reserve_items(move, line.quantity, source, line.lot_id)
        move.picked = True
        move._action_done()
        move.write({'date': moment})
        return move


def check_tracked_item(product, lot, quantity):
    """An item tracked by serial or lot number names the one it is; a serial number is one item."""
    _ = product.env._
    if not product:
        return
    if not product.tracking:
        # Odoo 20: a storable product tracked by quantity only has no tracking method.
        if lot:
            raise ValidationError(_('%s is not tracked by serial or lot number.', product.display_name))
        return
    if not lot:
        raise ValidationError(_('Choose the serial or lot number of %s.', product.display_name))
    if lot.product_id != product:
        raise ValidationError(_('%(number)s is not a number of %(item)s.', number=lot.name, item=product.display_name))
    if product.tracking == 'serial' and product.uom_id.compare(quantity, 1):
        raise ValidationError(_('A serial number is one item: list each serial number of %s on its own line.', product.display_name))


def reserve_items(move, quantity, source, lot):
    """Reserve ``quantity`` of ``move``'s product at ``source``: of the serial or lot number ``lot`` when the
    item is tracked, else whatever the removal strategy picks. Refuses when not that much is there."""
    product = move.product_id
    if lot:
        move._update_reserved_quantity(quantity, source, lot_id=lot, strict=False)
        if any(reserved.lot_id != lot for reserved in move.move_line_ids):
            raise UserError(move.env._('%(number)s of %(item)s is not at %(place)s.', number=lot.name, item=product.display_name,
                                       place=source.display_name))
    else:
        move._action_assign()
    if product.uom_id.compare(move.quantity, quantity) < 0:
        raise UserError(move.env._('Only %(available)s %(unit)s of %(item)s is at %(place)s.', available=move.quantity,
                                   unit=product.uom_id.name, item=product.display_name, place=source.display_name))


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
    lot_id = fields.Many2one('stock.lot', string='Serial or lot number', index='btree_not_null',
                             domain="[('product_id', '=', product_id)]",
                             help='For an item tracked by serial or lot number: the one that moves. A serial number is one item.')
    quantity = fields.Float(string='Quantity', default=1, digits='Product Unit')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    tracking_class = fields.Selection(TRACKING_CLASSES, string='Site tracking', compute='_compute_tracking_class')
    booked_until = fields.Datetime(string='Booked until',
                                   help='When the receiving project\'s booking of the machine ends.')
    capacity_percent = fields.Float(string='Share of the machine (%)', default=100)
    # Who works the machine on the receiving project (plan E7): empty, the releasing booking's operator.
    operator_mode = fields.Selection(OPERATOR_MODES, string='Operator',
                                     help='Who works the machine on the receiving project. Empty: the operator of the booking that '
                                          'releases it. Lifting equipment is booked only with an operator holding valid licences.')
    operator_employee_id = fields.Many2one('hr.employee', string='Operator named', check_company=True,
                                           help='Our operator on the receiving project.')
    # For items lent to a project (plan E7): Tool and returnable custody lists them overdue after this day.
    return_due = fields.Date(string='Due back by',
                             help='For items lent to a project: the day they are due back. Tool and returnable custody lists items '
                                  'still on site after it as overdue.')
    actual_hours_out = fields.Float(string='Hours worked before leaving', digits=(16, 2),
                                    help='For a machine charged by the hour: the hours it worked on the releasing project that no '
                                         'approved site diary records. Entered up to dispatch.')
    currency_id = fields.Many2one(related='company_id.currency_id')
    checked_cost = fields.Monetary(string='Cost checked at approval', readonly=True, copy=False, groups=FINANCIAL,
                                   help='The receiving booking\'s cost the budget check passed when the transfer was approved. Arrival '
                                        'checks only what costs more.')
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

    @api.constrains('equipment_id', 'product_id', 'quantity', 'capacity_percent', 'lot_id', 'operator_mode', 'operator_employee_id')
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
            check_tracked_item(line.product_id, line.lot_id, line.quantity)
            if line.equipment_id and not 0 < line.capacity_percent <= 100:
                raise ValidationError(_('Book a share of the machine between zero and 100%.'))
            if line.operator_employee_id and line.operator_mode != 'own':
                raise ValidationError(_('Name an operator only when our operator works the machine.'))
            if line.product_id and line.operator_mode:
                raise ValidationError(_('Items have no operator.'))

    @api.model_create_multi
    def create(self, values_list):
        transfers = self.env['jakh.equipment.transfer'].browse([values.get('transfer_id') for values in values_list if values.get('transfer_id')])
        if not self.env.su and transfers.filtered(lambda transfer: transfer.state != 'draft'):
            raise UserError(self.env._('Only a draft transfer changes.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            operator = {'operator_mode', 'operator_employee_id'}
            for transfer in self.transfer_id:
                # Approved, only the hours worked before leaving are entered, up to dispatch; the operator on the receiving
                # project may still change until arrival, which checks it again (plan E7).
                allowed = {'submitted': operator, 'approved': {'actual_hours_out'} | operator, 'in_transit': operator}.get(transfer.state, set())
                if transfer.state != 'draft' and not set(values) <= allowed:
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

    @api.model
    def action_jakh_returnables_on_site(self):
        """Returnable items on site: the plant team, stores, Directors, Finance and auditors see every
        project's; anyone else (project managers, planners) only those of the projects they may read, as on
        the where-is, so other projects' names and holdings stay with the people who keep the items."""
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_resources.action_returnables_on_site')
        if any(self.env.user.has_group('jakh_core.' + name) for name in RETURNABLE_KEEPERS):
            action['domain'] = [('jakh_returnable_project_id', '!=', False), ('quantity', '!=', 0)]
        return action


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    def _jakh_capacity_holdings(self, exclude=None):
        """An approved transfer holds its machines for the receiving project from its planned arrival (from
        its dispatch once in transit) until its booking there ends, so nothing else books them in between
        (critique 40). The transfer arriving does not count its own hold (``jakh_transfer_id``)."""
        holdings = super()._jakh_capacity_holdings(exclude)
        lines = self.env['jakh.equipment.transfer.line'].sudo().search([
            ('resource_id', '=', self.resource_id.id), ('transfer_id.state', 'in', ('approved', 'in_transit')),
            ('transfer_id.to_project_id', '!=', False), ('transfer_id', '!=', self.env.context.get('jakh_transfer_id') or False),
            ('assignment_in_id', '=', False), ('booked_until', '>', self.start_at)])
        for line in lines:
            transfer = line.transfer_id
            start = min(transfer.planned_at, transfer.dispatched_at or transfer.planned_at)
            if start < self.end_at:
                holdings.append((start, line.booked_until, line.capacity_percent))
        return holdings

    def _jakh_diary_hours(self):
        """The hours approved site diaries record for this booking's machine within its period: what its
        charges by the hour and the hour meter take from the diaries already."""
        self.ensure_one()
        periods = self._jakh_charge_periods()
        lines = self.env['jakh.site.diary.equipment'].sudo().search([
            ('assignment_id', '=', self.id), ('diary_id.state', '=', 'approved'), ('diary_id.date', '>=', periods[0][0]),
            ('diary_id.date', '<=', periods[-1][1])])
        return sum(lines.mapped('hours'))


class DataQualityIssue(models.Model):
    _inherit = 'jakh.data.quality.issue'
    _depends = {
        'jakh.equipment.transfer': ['company_id', 'to_project_id', 'to_wbs_id', 'transport_project_id', 'transport_mode',
                                    'transport_purchase_line_id', 'state', 'dispatched_at', 'name'],
    }

    kind = fields.Selection(selection_add=[('transfer_no_haulage', 'Transfer by a haulier with no haulage order line')])

    @api.model
    def _jakh_quality_queries(self):
        # Decision 8 is checked on the order line a transfer links; one dispatched without it would leave its
        # haulage on whichever project the order was raised on, unseen (Finance links it).
        return super()._jakh_quality_queries() + [
            SQL("""SELECT transfer.id::bigint * 100 + 5, 'transfer_no_haulage', transfer.company_id, transfer.transport_project_id,
                          NULL::integer, transfer.dispatched_at::date, transfer.name::varchar, 'jakh.equipment.transfer'::varchar,
                          transfer.id, NULL::numeric
                     FROM jakh_equipment_transfer transfer
                    WHERE transfer.transport_mode = 'haulier' AND transfer.transport_purchase_line_id IS NULL
                      AND transfer.state IN ('in_transit', 'received')"""),
        ]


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
