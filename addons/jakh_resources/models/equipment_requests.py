"""Equipment and tool requests (1 November 2026, plan E4; owner decisions 1 and 3; critique 7 to 9, 12 to 16,
19, 21, 37, 44 and 66).

Site and technical engineers, project managers and Directors ask for what the work needs, not for a named
machine: a category or type of plant, with the capabilities it must have (at least 50 t, critique 37), or a
tool or item lent to projects, for dates, with an operator and fuel arrangement and the WBS line it is
charged to. Consumables are not asked for here: a site material request issues them.

Sourcing, internal first. The plant team sources machines and stores source tools and items, while the
request waits for approval. Each line gets a source, in this order of preference: a company unit that is
free, stock in the plant yard, a transfer from another project, borrowing, hire, lease, purchase. Hire,
lease and purchase need the reason internal options were rejected. The availability panel shows the units
and stock of the whole company, computed as superuser and limited to the request's company; names of other
projects are shown only to the plant team, stores and Directors (critique 19), and the requester sees how
many internal candidates there are. When the sourcing step is approved, the panel is frozen on the line as
a snapshot only those people read.

Approval runs through the engine (sequence 42) with step conditions checked when each step is reached
(critique 13): the project manager reviews the need unless the request is a low-value request for tools and
items only (below the company's limit: stores alone approve it), then plant sourcing when it asks for
machines, stores sourcing when it asks for tools or items, and the Construction Director when it buys or
leases plant or equipment (decision 1: every such purchase or lease while the company's capital threshold
is empty, otherwise when the request's purchases and leases together are above it or any is of unknown
value, so splitting a purchase into lines does not avoid the Director). Rules for requests take no amount
band: their value is known only once they are sourced. The recommended rule is loaded for the company with
its first request when it has none (critique 14); where rules exist and none applies, only a Construction
Director, never the requester, approves a request. The requester never decides a step of their own request,
whoever submitted it. Consent of a releasing project is given on the transfer, not on the request (critique
10).

Fulfil (decision 3). The plant team fulfils machines and stores fulfil tools and items, or a Director
either; they gain no rights on what is created. The server checks their role, writes as superuser and
records them on each document and in the audit trail:
- a company unit: a booking, allocated now with its commitment after the budget check;
- the plant yard or another project: a transfer, which waits for the releasing project's consent;
- hire, a lease of up to 12 months or a borrowing fee: draft requisitions, one per WBS line and supplier
  (critique 44), which procurement prices and submits, so their approval rule follows their value. Where the
  project's manager or a Director approved the request, they are approved needs: what they ask for cannot
  change, and approval rules skip the project manager while Finance approves the price (critique 12). A
  low-value request stores alone approved raises ordinary requisitions, which the project manager reviews,
  and its transfers from other projects ask every consent. Their lines carry the hire terms the request
  approved (units, dates, operator, fuel), and their confirmed orders become hire-ins (plan E6);
- a purchase, or a lease over 12 months (decision 12): a company purchase order to the plant yard, charged
  to no project, so no project commitment is left behind (critique 21). It buys the request's lines at the
  expected price; its products and quantities cannot change, and a Construction Director confirms it when it
  is a capital purchase no Director approved at that price.

Fulfil runs for the whole request or line by line; a refusal names the line. Lines of an approved request
that cannot be fulfilled are cancelled by the requester, the project's manager or a Director, and the request
is done once every line is fulfilled or cancelled. When a document Fulfil raised is cancelled (a transfer, a
requisition, a company purchase or a booking), its lines are open again, to fulfil again or cancel.

Operators (1 November 2026, plan E7; decision 14). The plant team names our operator when it sources a machine
(and may still name or change them until the line is fulfilled); bookings and transfers Fulfil raises carry the
operator, and the hire-in of a dry hire does. Lifting equipment is sourced only with an operator holding valid
licences and while its inspection is valid (operators.py).
"""
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime

from markupsafe import Markup, escape

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import clean_context

from odoo.addons.jakh_core.workflow import has_server_defaults, local_moment
from odoo.addons.jakh_operations.models.cost_control import TRACKING_CLASSES, BudgetExceeded
from odoo.addons.jakh_operations.models.hire_terms import over_twelve_months
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, lock_records, require_role
from odoo.addons.jakh_operations.models.resource_workflow import SERVER_BOOKING

from .diary_plant import local_day, refuse_read_only
from .operators import operator_check
from .plant import BOOKING_READERS, HOLDING_STATES, OPERATOR_MODES
from .transfers import ITEM_CLASSES, SERVER_TRANSFER

MANAGER, PLANT, STORES = 'jakh_core.group_manager', 'jakh_core.group_plant', 'jakh_core.group_storekeeper'
# Who reads other projects' names in availability and in its frozen snapshot (critique 19).
NAME_READERS = (PLANT, STORES, MANAGER)
# Who raises requests, and who approves and fulfils them.
REQUESTERS = ['group_technical', 'group_project_manager', 'group_manager']
SOURCING = ['group_plant', 'group_storekeeper', 'group_manager']
DECIDERS = ['group_manager', 'group_project_manager', 'group_plant', 'group_storekeeper']
TRANSFER_READERS = ('jakh_core.group_plant,jakh_core.group_manager,jakh_core.group_project_manager,jakh_core.group_finance,'
                    'jakh_core.group_auditor')
REQUISITION_READERS = 'jakh_core.group_financial,jakh_core.group_technical'
SOURCES = [('own_fleet', 'A company unit'), ('yard_store', 'Plant yard stock'), ('transfer', 'Transfer from another project'),
           ('borrow', 'Borrow'), ('hire', 'Hire'), ('lease', 'Lease'), ('purchase', 'Purchase')]
SOURCES_BY_KIND = {'machine': ('own_fleet', 'transfer', 'borrow', 'hire', 'lease', 'purchase'),
                   'item': ('yard_store', 'transfer', 'borrow', 'hire', 'lease', 'purchase')}
# Sources that need the reason internal options were rejected, and those bought as a service on a requisition.
EXTERNAL = ('hire', 'lease', 'purchase')
FEES = ('borrow', 'hire', 'lease')
STATES = [('draft', 'Draft'), ('submitted', 'Waiting for approval'), ('approved', 'Approved'), ('done', 'Fulfilled'),
          ('rejected', 'Rejected'), ('cancelled', 'Cancelled')]
FUEL = [('company', 'The company'), ('supplier', 'The supplier'), ('na', 'Not applicable')]


def reveal_names(env):
    """Whether the current user reads other projects' names in availability (critique 19)."""
    return any(env.user.has_group(xmlid) for xmlid in NAME_READERS)


@contextmanager
def naming(lines):
    """Name ``lines`` in a refusal raised while fulfilling them, so the others are fulfilled on their own or the
    line is cancelled. Access refusals pass unchanged."""
    try:
        yield
    except AccessError:
        raise
    except UserError as error:
        raise UserError(lines.env._('%(lines)s: %(error)s Fulfil the other lines on their own, or cancel this one.',
                                    lines=', '.join(lines.mapped('display_name')), error=error.args[0])) from error


class EquipmentRequest(models.Model):
    _name = 'jakh.equipment.request'
    _description = 'Equipment and tool request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'
    # The plant team, stores and Finance read requests without changing them, and discuss sourcing on them.
    _mail_post_access = 'read'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    project_id = fields.Many2one('project.project', string='Project', required=True, index=True, tracking=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True, string='Company')
    currency_id = fields.Many2one(related='company_id.currency_id')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', check_company=True,
                             domain="[('project_id', '=', project_id), ('state', '=', 'released')]",
                             help='The WBS line new lines are charged to; each line may name another.')
    requested_by = fields.Many2one('res.users', string='Requested by', readonly=True, copy=False, default=lambda self: self.env.user)
    required_date = fields.Date(string='Needed on site', required=True, default=fields.Date.context_today, tracking=True)
    delivery_location_id = fields.Many2one('jakh.project.location', string='Deliver to', check_company=True,
                                           domain="[('project_id', '=', project_id)]", help='The building or zone it is needed at.')
    diary_id = fields.Many2one('jakh.site.diary', string='Site diary', copy=False, index='btree_not_null',
                               help='The site diary this request was raised from.')
    reason = fields.Text(string='What it is for', required=True)
    urgency = fields.Selection([('normal', 'Normal'), ('urgent', 'Urgent')], string='Urgency', required=True, default='normal', tracking=True)
    line_ids = fields.One2many('jakh.equipment.request.line', 'request_id', string='Machines and items', copy=True)
    state = fields.Selection(STATES, string='Status', required=True, default='draft', readonly=True, tracking=True, index=True, copy=False)
    submitted_by = fields.Many2one('res.users', string='Submitted by', readonly=True, copy=False)
    submitted_at = fields.Datetime(string='Submitted on', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', string='Approved by', readonly=True, copy=False)
    approved_at = fields.Datetime(string='Approved on', readonly=True, copy=False)
    fulfilled_at = fields.Datetime(string='Fulfilled on', readonly=True, copy=False)
    estimated_internal_cost = fields.Monetary(string='Estimated internal hire', compute='_compute_estimates', groups=FINANCIAL,
                                              help='Company units and items at their internal rates, for the dates asked.')
    estimated_external_cost = fields.Monetary(string='Estimated external cost', compute='_compute_estimates', groups=FINANCIAL,
                                              help='Hire, leases, borrowing fees and purchases at the expected price.')
    purchase_request_ids = fields.One2many('jakh.purchase.request', 'jakh_equipment_request_id', string='Requisitions',
                                           groups=REQUISITION_READERS)
    purchase_order_ids = fields.One2many('purchase.order', 'jakh_equipment_request_id', string='Company purchases', groups=FINANCIAL)
    # The plant team raises requisitions but reads none of them (prices): they follow theirs by name and status.
    purchase_progress = fields.Char(string='Requisitions and purchases', compute='_compute_purchase_progress', compute_sudo=True)
    transfer_ids = fields.One2many('jakh.equipment.transfer', 'request_id', string='Transfers', groups=TRANSFER_READERS)

    _server_fields = {'name', 'state', 'requested_by', 'submitted_by', 'submitted_at', 'approved_by', 'approved_at', 'fulfilled_at'}

    @api.depends('purchase_request_ids.state', 'purchase_order_ids.state')
    def _compute_purchase_progress(self):
        for request in self:
            request.purchase_progress = ', '.join(
                '%s (%s)' % (row.display_name, dict(row._fields['state']._description_selection(row.env)).get(row.state, row.state))
                for rows in (request.purchase_request_ids, request.purchase_order_ids) for row in rows) or False

    @api.depends('line_ids.estimated_cost', 'line_ids.source')
    def _compute_estimates(self):
        for request in self:
            lines = request.line_ids
            request.estimated_internal_cost = sum(lines.filtered(lambda line: line.source not in EXTERNAL + FEES).mapped('estimated_cost'))
            request.estimated_external_cost = sum(lines.filtered(lambda line: line.source in EXTERNAL + FEES).mapped('estimated_cost'))

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, REQUESTERS)
        refuse_read_only(self.env)
        # Defaults from the caller's context count as values: they would be applied after this check.
        if (any(set(values) & (self._server_fields - {'name'}) for values in values_list)
                or has_server_defaults(self.env, self._server_fields - {'name', 'requested_by'})):
            raise AccessError(self.env._('The status of a request is set by its actions.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.equipment.request') or self.env._('New')
            values['requested_by'] = self.env.user.id
        requests = super().create(values_list)
        requests.project_id._jakh_assert_open()
        return requests

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The status of a request is set by its actions.'))
            require_role(self.env, REQUESTERS)
            if self.filtered(lambda request: request.state != 'draft') and set(values) - {'message_main_attachment_id'}:
                raise UserError(self.env._('Only a draft request changes; its sources change on its lines.'))
            self.project_id._jakh_assert_open()
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda request: request.state != 'draft'):
            raise UserError(self.env._('Only a draft request can be deleted; cancel the others.'))
        return super().unlink()

    @api.constrains('project_id', 'wbs_id', 'delivery_location_id', 'diary_id')
    def _check_project(self):
        for request in self:
            if request.wbs_id and request.wbs_id.project_id != request.project_id:
                raise ValidationError(self.env._('The WBS line belongs to the request\'s project.'))
            if request.delivery_location_id and request.delivery_location_id.project_id != request.project_id:
                raise ValidationError(self.env._('Deliver to a building or zone of the request\'s project.'))
            if request.diary_id and request.diary_id.sudo().project_id != request.project_id:
                raise ValidationError(self.env._('A request raised from a site diary is for the diary\'s project.'))

    @api.onchange('project_id')
    def _onchange_project(self):
        if self.wbs_id.project_id != self.project_id:
            self.wbs_id = False
        if self.delivery_location_id.project_id != self.project_id:
            self.delivery_location_id = False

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
        for request in self:
            super(EquipmentRequest, request.sudo()).write(values)
            self.env['jakh.audit.event']._append(request.company_id, 'equipment_request.' + request.state, request, details)
        return True

    def _jakh_check_need(self):
        """What a request needs before it is submitted: the need, not yet its sources."""
        self.ensure_one()
        _ = self.env._
        self.project_id._jakh_assert_open()
        if not self.line_ids:
            raise UserError(_('Add the machines, tools or items %s asks for.', self.name))
        for line in self.line_ids:
            if line.wbs_id.state != 'released':
                raise UserError(_('Charge %s to a released WBS line.', line.display_name))

    def action_submit(self):
        require_role(self.env, REQUESTERS)
        refuse_read_only(self.env)
        for request in self:
            lock_records(request)
            if request.state != 'draft':
                raise UserError(self.env._('Submit a draft request.'))
            request._jakh_check_need()
            request._jakh_transition(state='submitted', submitted_by=self.env.user, submitted_at=fields.Datetime.now(),
                                     approved_by=False, approved_at=False)
            request.message_post(body=self.env._('Submitted for approval.'))
        return True

    def _jakh_engine_decided(self, state):
        """Whether the approval rules' route of the current submission ended in ``state``."""
        self.ensure_one()
        return bool(self.env['jakh.approval.request'].sudo().search_count([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('state', '=', state),
            ('submitted_at', '>=', self.submitted_at)]))

    def _jakh_lines_for(self, step):
        """The lines whose sources the decider of ``step`` confirms: machines at plant sourcing, tools and items
        at stores sourcing; for a step without a condition, those of the decider's team."""
        self.ensure_one()
        code = step.condition_code
        user = self.env.user
        if code == 'equipment_machines' or (not code and user.has_group(PLANT)):
            return self.line_ids.filtered(lambda line: line.kind == 'machine')
        if code == 'equipment_items' or (not code and user.has_group(STORES)):
            return self.line_ids.filtered(lambda line: line.kind == 'item')
        return self.line_ids.browse()

    def action_approve(self):
        """The final approval: by the route's last decider, or, where no approval rule applies, by a Construction
        Director who did not raise the request (critique 14). Every line must be sourced."""
        require_role(self.env, SOURCING)
        refuse_read_only(self.env)
        _ = self.env._
        user = self.env.user
        for request in self:
            lock_records(request, budget=True)
            if request.state != 'submitted':
                raise UserError(_('Approve a request waiting for approval.'))
            if not request._jakh_engine_decided('approved'):
                if not user.has_group(MANAGER) or user in (request.requested_by | request.submitted_by):
                    raise AccessError(_('No approval rule applies to %s, so a Construction Director who did not raise it approves it.',
                                        request.name))
            request.project_id._jakh_assert_open()
            request.line_ids._jakh_check_sourcing()
            request.line_ids.filtered(lambda line: not line.sourced_by)._jakh_freeze_sourcing()
            request._jakh_transition(state='approved', approved_by=user, approved_at=fields.Datetime.now())
            request.message_post(body=_('Approved. The plant team and stores fulfil it.'))
        return True

    def _jakh_check_decider(self):
        """Who rejects or sends back a request outside an approval route: a Director or the project's manager. A
        request in an approval route is decided there."""
        user = self.env.user
        for request in self:
            if request._jakh_pending_request():
                raise UserError(self.env._('%s waits in its approval route: return or reject it there.', request.name))
            if not (user.has_group(MANAGER) or user == request.project_id.sudo().user_id):
                raise AccessError(self.env._('A Director or the project\'s manager decides %s.', request.name))

    def action_reject(self):
        require_role(self.env, DECIDERS)
        refuse_read_only(self.env)
        for request in self:
            lock_records(request, budget=True)
            if request.state != 'submitted':
                raise UserError(self.env._('Reject a request waiting for approval.'))
            if not request._jakh_engine_decided('rejected'):
                request._jakh_check_decider()
            request._jakh_transition(state='rejected')
            request.message_post(body=self.env._('Rejected.'))
        return True

    def action_return_to_draft(self):
        """Send the request back to its requester; its sources stay, to be confirmed again."""
        require_role(self.env, DECIDERS)
        refuse_read_only(self.env)
        for request in self:
            lock_records(request, budget=True)
            if request.state != 'submitted':
                raise UserError(self.env._('Only a request waiting for approval goes back to draft.'))
            if not request._jakh_engine_decided('returned'):
                request._jakh_check_decider()
            request._jakh_transition(state='draft', submitted_by=False, submitted_at=False)
            super(EquipmentRequestLine, request.line_ids.sudo()).write({'sourced_by': False, 'sourced_at': False})
            request.message_post(body=self.env._('Sent back to draft for changes.'))
        return True

    def _jakh_check_canceller(self):
        """Who cancels a request, or the lines of an approved one: its requester or submitter, the project's
        manager or a Director."""
        user = self.env.user
        for request in self:
            if not (user in (request.requested_by | request.submitted_by) or user.has_group(MANAGER)
                    or user == request.project_id.sudo().user_id):
                raise AccessError(self.env._('The requester, the project\'s manager or a Director cancels %s.', request.name))

    def action_cancel(self):
        """Cancel a draft request or one waiting for approval. On an approved request, cancel the lines not
        fulfilled yet: the request is then done, or cancelled when none was fulfilled. Fulfilled lines are
        cancelled on their own documents."""
        refuse_read_only(self.env)
        user = self.env.user
        for request in self:
            lock_records(request, budget=True)
            if request.state not in ('draft', 'submitted', 'approved'):
                raise UserError(self.env._('%s is decided or fulfilled: its fulfilled lines are cancelled on their own documents.',
                                           request.name))
            request._jakh_check_canceller()
            if request.state == 'approved':
                request.line_ids.filtered(lambda line: not line.fulfilled and not line.cancelled)._jakh_mark_cancelled()
                continue
            pending = self.env['jakh.approval.request'].sudo().search([('res_model', '=', request._name), ('res_id', '=', request.id),
                                                                       ('state', '=', 'pending')])
            pending.write({'state': 'cancelled', 'step_id': False})
            pending._notify()
            request._jakh_transition(state='cancelled')
            request.message_post(body=self.env._('Cancelled by %s.', user.name))
        return True

    # Fulfil (decision 3).

    def action_fulfil(self):
        """Create what the approved sources need, for the lines the caller's team fulfils: the plant team
        machines, stores tools and items, a Director either. As superuser, after the role check; each document
        names the request and the person, and the audit trail records them."""
        return self._jakh_fulfil()

    def _jakh_fulfil(self, chosen=None):
        """Fulfil the requests' open lines the caller's team fulfils, or only the ``chosen`` ones. A refusal names
        the line, so the others are fulfilled on their own or the line is cancelled."""
        require_role(self.env, SOURCING)
        refuse_read_only(self.env)
        _ = self.env._
        user = self.env.user
        # What Fulfil creates takes no defaults from the caller's screen (a project form's default project, say).
        for request in self.with_context(clean_context(self.env.context)):
            lock_records(request, budget=True)
            if request.state != 'approved':
                raise UserError(_('Fulfil an approved request.'))
            request.project_id._jakh_assert_open()
            lines = request.line_ids if chosen is None else request.line_ids.filtered(lambda line: line.id in chosen.ids)
            lines = lines.filtered(lambda line: not line.fulfilled and not line.cancelled and line._jakh_may_fulfil())
            if not lines:
                raise UserError(_('Nothing on %s is left for you to fulfil: the plant team fulfils machines, stores fulfil tools and items.',
                                  request.name))
            request = request.with_company(request.company_id)
            routes = defaultdict(lambda: self.env['jakh.equipment.request.line'])
            for line in lines:
                routes[line._jakh_route()] |= line
            documents = []
            documents += request._jakh_fulfil_bookings(routes['booking'])
            documents += request._jakh_fulfil_transfers(routes['transfer'])
            documents += request._jakh_fulfil_requisitions(routes['requisition'])
            documents += request._jakh_fulfil_company(routes['company'])
            now = fields.Datetime.now()
            super(EquipmentRequestLine, lines.sudo()).write({'fulfilled': True, 'fulfilled_by': user.id, 'fulfilled_at': now})
            names = ', '.join(document.display_name for document in documents)
            self.env['jakh.audit.event']._append(request.company_id, 'equipment_request.fulfilled', request, {
                'lines': lines.ids, 'documents': ['%s,%s' % (document._name, document.id) for document in documents]})
            request.message_post(body=_('Fulfilled by %(user)s: %(documents)s.', user=user.name, documents=names))
            request._jakh_complete()
        return True

    def _jakh_complete(self):
        """An approved request is done once every line is fulfilled or cancelled; cancelled when none was fulfilled."""
        for request in self:
            lines = request.line_ids
            if request.state != 'approved' or lines.filtered(lambda line: not line.fulfilled and not line.cancelled):
                continue
            if lines.filtered('fulfilled'):
                request._jakh_transition(state='done', fulfilled_at=fields.Datetime.now())
            else:
                request._jakh_transition(state='cancelled')

    def _jakh_need_reviewed(self):
        """Whether the project's manager or a Construction Director approved the request: then the documents Fulfil
        raises do not ask them again (critique 12). A low-value request stores alone approved was not reviewed, so
        its requisitions go to the project manager and its transfers from other projects ask every consent."""
        self.ensure_one()
        request = self.sudo()
        route = self.env['jakh.approval.request'].sudo().search([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('state', '=', 'approved'),
            ('submitted_at', '>=', request.submitted_at)], order='id desc', limit=1)
        if not route:
            # Where no approval rule applies, only a Director approves a request.
            return bool(request.approved_by) and request.approved_by.has_group(MANAGER)
        decisions = route.decision_ids.filtered(lambda decision: decision.decision == 'approved')
        manager = request.project_id.user_id
        return any(user == manager or user.has_group(MANAGER) for user in decisions.user_id | decisions.acting_for_id)

    def _jakh_director_approved(self):
        """Whether a Construction Director approved the request, in its approval route or as its final approval."""
        self.ensure_one()
        request = self.sudo()
        route = self.env['jakh.approval.request'].sudo().search([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('state', '=', 'approved'),
            ('submitted_at', '>=', request.submitted_at)], order='id desc', limit=1)
        deciders = route.decision_ids.filtered(lambda decision: decision.decision == 'approved').user_id | request.approved_by
        return any(user.has_group(MANAGER) for user in deciders)

    def _jakh_fulfil_bookings(self, lines):
        """Company units: one booking each, allocated now with its commitment after the budget check."""
        _ = self.env._
        Booking = self.env['jakh.resource.assignment'].sudo().with_context(_jakh_server_booking=SERVER_BOOKING)
        made = []
        for line in lines:
            start, end = line._jakh_window()
            with naming(line):
                for unit in line.sudo().source_resource_ids:
                    booking = Booking.create({
                        'name': '%s · %s' % (self.name, unit.name), 'resource_id': unit.id, 'project_id': self.project_id.id,
                        'wbs_id': line.wbs_id.id, 'start_at': start, 'end_at': end, 'capacity_percent': 100,
                        'site_reference': self.name, 'request_line_id': line.id, 'created_from_request_by': self.env.user.id,
                        **line._jakh_operator_values()})
                    line._jakh_allocate(booking)
                    booking.message_post(body=_('Booked for %(request)s by %(user)s.', request=self.name, user=self.env.user.name))
                    made.append(booking)
        return made

    def _jakh_fulfil_transfers(self, lines):
        """The plant yard or another project: one transfer per releasing site and WBS line. Where the project's
        manager or a Director approved the request, it waits for the releasing project's consent only, and one
        from the yard is approved at once; a low-value request stores alone approved consents only to loans from
        the yard, and its transfers from other projects ask every consent."""
        groups = defaultdict(lambda: self.env['jakh.equipment.request.line'])
        for line in lines:
            groups[(line.sudo().source_project_id, line.wbs_id)] |= line
        Transfer = self.env['jakh.equipment.transfer'].sudo().with_context(_jakh_server_transfer=SERVER_TRANSFER)
        reviewed = self._jakh_need_reviewed()
        made = []
        for (source, wbs), group in groups.items():
            starts = [line._jakh_window()[0] for line in group]
            with naming(group):
                transfer = Transfer.create({
                    'from_project_id': source.id, 'to_project_id': self.project_id.id, 'to_wbs_id': wbs.id,
                    'planned_at': max(min(starts), fields.Datetime.now()), 'request_id': self.id,
                    'created_from_request_by': self.env.user.id, 'request_consented': reviewed or not source,
                    'line_ids': [Command.create(values) for line in group for values in line._jakh_transfer_lines()]})
                transfer._jakh_submit_from_request()
            made.append(transfer)
        return made

    def _jakh_fulfil_requisitions(self, lines):
        """Hire, short leases and borrowing fees: one draft requisition per WBS line and supplier (critique 44),
        which procurement prices and submits, so its approval rule follows its value. Where the project's manager
        or a Director approved the request it is an approved need: what it asks for cannot change, and its rule
        skips the project manager (critique 12)."""
        groups = defaultdict(lambda: self.env['jakh.equipment.request.line'])
        for line in lines:
            groups[(line.wbs_id, line.sudo().supplier_id)] |= line
        Requisition = self.env['jakh.purchase.request'].sudo()
        reviewed = self._jakh_need_reviewed()
        made = []
        for (wbs, supplier), group in groups.items():
            values = {
                'name': '%s · %s' % (self.name, wbs.code or wbs.name), 'project_id': self.project_id.id, 'wbs_id': wbs.id,
                'required_date': min(group.mapped('date_from')), 'material_plan_reference': self.name, 'jakh_need_approved': reviewed,
                'jakh_equipment_request_id': self.id, 'created_from_request_by': self.env.user.id,
                'line_ids': [Command.create(line._jakh_requisition_line(self.delivery_location_id)) for line in group]}
            if supplier:
                values['supplier_id'] = supplier.id
            with naming(group):
                requisition = Requisition.create(values)
            requisition.message_post(body=self.env._(
                'Raised for %(request)s by %(user)s. Procurement prices it and submits it for approval.', request=self.name,
                user=self.env.user.name))
            super(EquipmentRequestLine, group.sudo()).write({'purchase_request_id': requisition.id})
            made.append(requisition)
        return made

    def _jakh_fulfil_company(self, lines):
        """Purchases and leases over 12 months: company purchase orders to the plant yard, one per supplier,
        charged to no project (critique 21). Procurement confirms them through purchasing."""
        groups = defaultdict(lambda: self.env['jakh.equipment.request.line'])
        for line in lines:
            groups[line.sudo().supplier_id] |= line
        yard = self.company_id.sudo().jakh_plant_yard_location_id
        receipt = yard.warehouse_id.in_type_id if yard and yard.warehouse_id else False
        Order = self.env['purchase.order'].sudo().with_company(self.company_id)
        currency = self.company_id.currency_id
        made = []
        for supplier, group in groups.items():
            values = {'partner_id': supplier.id, 'company_id': self.company_id.id, 'origin': self.name, 'jakh_company_purchase': True,
                      'jakh_equipment_request_id': self.id, 'created_from_request_by': self.env.user.id}
            if receipt:
                values['picking_type_id'] = receipt.id
            with naming(group):
                order = Order.create(values)
                for line in group.sudo():
                    product = line.purchase_product_id
                    row = {'order_id': order.id, 'product_id': product.id, 'name': line._jakh_purchase_description(),
                           'product_qty': line.quantity, 'uom_id': product.uom_id.id, 'date_planned': line._jakh_window()[0]}
                    if line.estimated_unit_price:
                        # The expected price approved on the request; procurement may lower it.
                        row['price_unit'] = currency._convert(line.estimated_unit_price, order.currency_id, self.company_id,
                                                              fields.Date.context_today(self))
                    order_line = self.env['purchase.order.line'].sudo().create(row)
                    super(EquipmentRequestLine, line).write({'purchase_line_id': order_line.id})
            order.message_post(body=self.env._('Company purchase for %(request)s, raised by %(user)s: charged to no project.',
                                               request=self.name, user=self.env.user.name))
            made.append(order)
        return made

    # Approval routing (the engine's step conditions).

    def _jakh_fast_route(self):
        """A low-value request for tools and items only: below the company's limit, stores alone approve it."""
        self.ensure_one()
        request = self.sudo()
        limit = request.company_id.jakh_equipment_fast_limit
        lines = request.line_ids
        return bool(limit and lines and all(line.kind == 'item' for line in lines)
                    and sum(line._jakh_item_value() for line in lines) < limit)

    def _jakh_capex_lines(self):
        """Lines that buy or lease plant or equipment and go to the Construction Director (decision 1): all of
        them while the company has no capital threshold; otherwise all of them when they are worth more than it
        together, or any is of unknown value. The request's purchases and leases count together, so splitting one
        into lines does not avoid the Director."""
        self.ensure_one()
        request = self.sudo()
        lines = request.line_ids.filtered(lambda line: line.source in ('purchase', 'lease'))
        threshold = request.company_id.jakh_capex_threshold
        if not threshold or not lines:
            return lines
        values = [line._jakh_estimate() for line in lines]
        if not all(values) or request.company_id.currency_id.compare_amounts(sum(values), threshold) > 0:
            return lines
        return lines.browse()


class EquipmentRequestApproval(models.Model):
    """Equipment and tool requests follow JAKH approval rules (sequence 42). The final decision may be the
    plant team's, stores' or a Director's; a project manager's need review is never the last."""
    _name = 'jakh.equipment.request'
    _inherit = ['jakh.approval.mixin', 'jakh.equipment.request']
    _jakh_approval = {'groups': (MANAGER, PLANT, STORES), 'waiting': ('submitted',), 'amount': True, 'project': 'project_id',
                      'reject': True, 'return': 'action_return_to_draft', 'sequence': 42}

    def _jakh_approval_amount(self):
        """The estimated cost of the request (internal hire and external cost)."""
        self.ensure_one()
        request = self.sudo()
        return request.estimated_internal_cost + request.estimated_external_cost

    def _jakh_approval_originators(self):
        # The requester decides no step of their request, whoever submitted it.
        return self.sudo().requested_by

    def _jakh_approval_conditions(self):
        _ = self.env._
        need = _('Not a low-value request for tools and items only')
        machines = _('It asks for machines')
        items = _('It asks for tools or items')
        capex = _('It buys or leases plant or equipment')
        return [('equipment_need', need), ('equipment_machines', machines), ('equipment_items', items), ('equipment_capex', capex)]

    def _jakh_approval_step_applies(self, code):
        request = self.sudo()
        if code == 'equipment_need':
            return not request._jakh_fast_route()
        if code == 'equipment_machines':
            return bool(request.line_ids.filtered(lambda line: line.kind == 'machine'))
        if code == 'equipment_items':
            return bool(request.line_ids.filtered(lambda line: line.kind == 'item'))
        if code == 'equipment_capex':
            return bool(request._jakh_capex_lines())
        return super()._jakh_approval_step_applies(code)

    def _jakh_start_approval(self):
        # A company with no rule for these requests gets the recommended one with its first request, so they are
        # never approved by one click (critique 14). A rule a manager archived or changed is left as it is.
        Rule = self.env['jakh.approval.rule'].sudo().with_context(active_test=False)
        for company in self.mapped('company_id'):
            if not Rule.search_count([('document_model', '=', self._name), ('company_id', '=', company.id)]):
                for values in Rule._jakh_recommended_rules().get(self._name, []):
                    rule = Rule.with_company(company).create({**values, 'document_model': self._name, 'company_id': company.id})
                    rule.message_post(body=self.env._('Loaded with the first equipment and tool request, as %s had no rule for them. '
                                                      'Change or archive it to route requests otherwise.', company.name))
        return super()._jakh_start_approval()

    def action_submit(self):
        result = super().action_submit()
        # Where rules exist and none applies, a Director who did not raise the request approves it: refused now when
        # there is none, rather than left waiting for nobody.
        for request in self.filtered(lambda request: request.state == 'submitted' and not request._jakh_pending_request()):
            company = request.company_id
            directors = self.env.ref(MANAGER).sudo().all_user_ids.filtered(
                lambda user: user.active and not user.share and company in user.company_ids)
            if not directors - request.requested_by - request.submitted_by:
                raise UserError(self.env._('No approval rule applies to %s, and no Construction Director other than the people who raised '
                                           'and submitted it can approve it. Change the approval rules, or have someone else submit it.',
                                           request.name))
        return result

    def action_approve(self):
        # The sourcing team's decision confirms the sources of its lines and freezes what was available.
        for request in self:
            pending = request._jakh_pending_request()
            if pending and self.env.user in pending._current_approvers():
                lines = request._jakh_lines_for(pending.step_id)
                if lines:
                    lines._jakh_check_sourcing()
                    lines._jakh_freeze_sourcing()
        return super().action_approve()


class EquipmentRequestLine(models.Model):
    _name = 'jakh.equipment.request.line'
    _description = 'Machine or item on an equipment and tool request'
    _order = 'request_id, sequence, id'
    _check_company_auto = True

    request_id = fields.Many2one('jakh.equipment.request', string='Request', required=True, ondelete='cascade', index=True)
    request_state = fields.Selection(related='request_id.state', string='Status')
    company_id = fields.Many2one(related='request_id.company_id', store=True, string='Company')
    project_id = fields.Many2one(related='request_id.project_id', store=True, string='Project')
    currency_id = fields.Many2one(related='company_id.currency_id')
    sequence = fields.Integer(default=10)
    kind = fields.Selection([('machine', 'Machine'), ('item', 'Tool or item')], string='Kind', compute='_compute_kind', store=True)
    equipment_category_id = fields.Many2one('maintenance.equipment.category', string='Equipment category or type',
                                            help='A category, such as Lifting and material handling, or a type, such as Mobile cranes.')
    product_id = fields.Many2one('product.product', string='Tool or item', domain=[('is_storable', '=', True)],
                                 help='A returnable item, or a tool lent to projects. Consumables are issued through a site material request.')
    tracking_class = fields.Selection(TRACKING_CLASSES, string='Site tracking', compute='_compute_kind', store=True)
    specification = fields.Text(string='Specification')
    capability_ids = fields.One2many('jakh.equipment.request.capability', 'line_id', string='Capabilities needed', copy=True)
    quantity = fields.Float(string='Quantity', default=1, digits='Product Unit')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    date_from = fields.Date(string='From', required=True, default=fields.Date.context_today)
    date_to = fields.Date(string='Until', required=True, default=fields.Date.context_today)
    operator_mode = fields.Selection(OPERATOR_MODES, string='Operator', required=True, default='none',
                                     help='Our operator is labour, booked and costed through timesheets; under wet hire, the supplier\'s.')
    # Named by the plant team when it sources the machine (plan E7), or later until the line is fulfilled: lifting
    # equipment is booked only with an operator holding valid licences (decision 14).
    operator_employee_id = fields.Many2one('hr.employee', string='Operator named', check_company=True, copy=False,
                                           help='Our operator, named by the plant team when it sources the machine. Lifting equipment is '
                                                'booked only with an operator holding the licences its type needs, valid for the dates.')
    fuel_by = fields.Selection(FUEL, string='Fuel by', required=True, default='company')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', required=True, check_company=True,
                             domain="[('project_id', '=', project_id), ('state', '=', 'released')]",
                             help='Machines, hire, leases and purchases are charged to this line. Tools and items lent from the plant yard '
                                  'or another project are charged to the project\'s WBS line for returnable items, which a new item line '
                                  'takes.')
    # Sources are chosen again on a copy: a duplicated request is sourced afresh.
    source = fields.Selection(SOURCES, string='Source', copy=False,
                              help='Internal first: a company unit, the plant yard, a transfer from another project; then borrowing, hire, '
                                   'lease and purchase.')
    source_resource_ids = fields.Many2many('jakh.site.resource', 'jakh_equipment_request_line_resource_rel', 'line_id', 'resource_id',
                                           string='Units', copy=False, domain="[('kind', '=', 'plant'), ('company_id', '=', company_id)]",
                                           groups=BOOKING_READERS,
                                           help='The machines from the plant register: free company units, or those on the project they '
                                                'are transferred from.')
    source_project_id = fields.Many2one('project.project', string='Transfer from', groups=','.join(NAME_READERS), copy=False,
                                        help='The project releasing the machines or items. Only the plant team, stores and Directors see it '
                                             '(critique 19); the releasing project consents on the transfer.')
    lot_ids = fields.Many2many('stock.lot', 'jakh_equipment_request_line_lot_rel', 'line_id', 'lot_id', string='Serial or lot numbers', copy=False,
                               domain="[('product_id', '=', product_id)]", groups='stock.group_stock_user',
                               help='For an item tracked by serial or lot number: the ones that move.')
    supplier_id = fields.Many2one('res.partner', string='Proposed supplier', check_company=True,
                                  help='Procurement may choose another for a requisition. Needed for a company purchase.')
    purchase_product_id = fields.Many2one('product.product', string='Product to buy or hire', check_company=True,
                                          help='The service hired, leased or borrowed for a fee, or the product bought.')
    rejected_internal_reason = fields.Text(string='Why not internal', copy=False,
                                           help='Why no company unit, yard stock or transfer meets the need: required to hire, lease or buy.')
    estimated_unit_price = fields.Monetary(string='Expected price', groups=FINANCIAL, copy=False,
                                           help='Per unit, for the dates asked. Empty: the product\'s cost.')
    estimated_cost = fields.Monetary(string='Estimated cost', compute='_compute_estimated_cost', groups=FINANCIAL)
    availability_summary = fields.Char(string='Internal candidates', compute='_compute_availability')
    availability_html = fields.Html(string='Availability', compute='_compute_availability', sanitize=False)
    availability_snapshot = fields.Html(string='Availability when sourced', readonly=True, copy=False, sanitize=False,
                                        groups=','.join(NAME_READERS))
    sourced_by = fields.Many2one('res.users', string='Sourced by', readonly=True, copy=False)
    sourced_at = fields.Datetime(string='Sourced on', readonly=True, copy=False)
    fulfilled = fields.Boolean(string='Fulfilled', readonly=True, copy=False,
                               help='Its documents are raised. Open again when they are all cancelled.')
    cancelled = fields.Boolean(string='Cancelled', readonly=True, copy=False,
                               help='Cancelled on the approved request, not fulfilled: a unit no longer free, a need that went away.')
    fulfilled_by = fields.Many2one('res.users', string='Fulfilled by', readonly=True, copy=False)
    fulfilled_at = fields.Datetime(string='Fulfilled on', readonly=True, copy=False)
    assignment_ids = fields.One2many('jakh.resource.assignment', 'request_line_id', string='Bookings', groups=BOOKING_READERS)
    transfer_line_ids = fields.One2many('jakh.equipment.transfer.line', 'request_line_id', string='Transfer lines', groups=TRANSFER_READERS)
    purchase_request_id = fields.Many2one('jakh.purchase.request', string='Requisition', readonly=True, copy=False,
                                          groups=REQUISITION_READERS)
    purchase_line_id = fields.Many2one('purchase.order.line', string='Company purchase line', readonly=True, copy=False, groups=FINANCIAL)
    line_state = fields.Selection([('to_source', 'To source'), ('sourced', 'Sourced'), ('fulfilled', 'Fulfilled'), ('cancelled', 'Cancelled')],
                                  string='Progress', compute='_compute_line_state')

    _server_fields = {'sourced_by', 'sourced_at', 'fulfilled', 'fulfilled_by', 'fulfilled_at', 'purchase_request_id', 'purchase_line_id',
                      'availability_snapshot', 'cancelled'}
    _source_fields = {'source', 'source_resource_ids', 'source_project_id', 'lot_ids', 'supplier_id', 'purchase_product_id',
                      'rejected_internal_reason', 'operator_employee_id'}

    @api.depends('equipment_category_id', 'product_id')
    def _compute_kind(self):
        for line in self:
            line.kind = 'machine' if line.equipment_category_id else 'item' if line.product_id else False
            line.tracking_class = line.product_id.sudo().categ_id._jakh_tracking_class() if line.product_id else False

    @api.depends('fulfilled', 'sourced_by', 'cancelled')
    def _compute_line_state(self):
        for line in self:
            line.line_state = ('cancelled' if line.cancelled else 'fulfilled' if line.fulfilled else 'sourced' if line.sourced_by
                               else 'to_source')

    @api.depends('source', 'source_resource_ids', 'quantity', 'date_from', 'date_to', 'estimated_unit_price', 'purchase_product_id',
                 'product_id', 'wbs_id')
    def _compute_estimated_cost(self):
        for line in self:
            line.estimated_cost = line._jakh_estimate()

    @api.depends_context('uid')
    @api.depends('equipment_category_id', 'product_id', 'capability_ids.minimum', 'capability_ids.capability_id', 'date_from', 'date_to',
                 'quantity')
    def _compute_availability(self):
        for line in self:
            if not (line.equipment_category_id or line.product_id) or not line.date_from or not line.date_to or not line.company_id:
                line.availability_summary = line.availability_html = False
                continue
            summary, table = line._jakh_availability(reveal_names(self.env))
            line.availability_summary = summary
            # The requester sees how many internal candidates there are; approvers and the teams that source see the
            # units and stock, with other projects' names for the plant team, stores and Directors only (critique 19).
            readers = NAME_READERS + ('jakh_core.group_project_manager',)
            show = any(self.env.user.has_group(xmlid) for xmlid in readers)
            line.availability_html = Markup('<p>%s</p>') % summary + (table if show else Markup(''))

    @api.model_create_multi
    def create(self, values_list):
        # Defaults from the caller's context count as values: they would be applied after this check.
        if has_server_defaults(self.env, self._server_fields):
            raise AccessError(self.env._('The sourcing and fulfilment of a request line are set by its actions.'))
        if not self.env.su:
            refuse_read_only(self.env)
            if any(set(values) & self._server_fields for values in values_list):
                raise AccessError(self.env._('The sourcing and fulfilment of a request line are set by its actions.'))
            requests = self.env['jakh.equipment.request'].browse([values.get('request_id') for values in values_list if values.get('request_id')])
            if requests.filtered(lambda request: request.state != 'draft'):
                raise UserError(self.env._('Lines are added to a draft request.'))
            require_role(self.env, REQUESTERS)
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The sourcing and fulfilment of a request line are set by its actions.'))
            self._jakh_check_line_write(values)
        return super().write(values)

    def _jakh_check_line_write(self, values):
        """Requesters change the need of a draft request; the plant team (machines), stores (tools and items) and
        Directors choose sources while it is a draft or waits for approval; people with financial data give the
        expected price."""
        _ = self.env._
        user = self.env.user
        changed = set(values) - {'message_main_attachment_id', 'sequence'}
        sourcing = changed & self._source_fields
        price = changed & {'estimated_unit_price'}
        need = changed - sourcing - price
        for line in self:
            state = line.request_id.state
            # The operator may still be named or changed until the line is fulfilled: a certificate lapsing before then
            # would otherwise leave the line unfulfillable (plan E7).
            operator_only = changed and changed <= {'operator_employee_id'} and not line.fulfilled and not line.cancelled
            if state not in ('draft', 'submitted') and not (state == 'approved' and operator_only):
                raise UserError(_('%s is decided: its lines no longer change.', line.request_id.name))
            if need and (state != 'draft' or not any(user.has_group('jakh_core.' + name) for name in REQUESTERS)):
                raise UserError(_('Only the need of a draft request changes; its sources are chosen by the plant team and stores.'))
            if sourcing and not line._jakh_may_source():
                raise AccessError(_('The plant team sources machines and stores source tools and items: your role cannot source %s.',
                                    line.display_name))
            if price and not user.has_group(FINANCIAL):
                raise AccessError(_('Only people with financial data give the expected price.'))
        if sourcing or need:
            self.request_id.project_id._jakh_assert_open()

    def unlink(self):
        if not self.env.su and self.request_id.filtered(lambda request: request.state != 'draft'):
            raise UserError(self.env._('Lines are removed from a draft request.'))
        return super().unlink()

    @api.constrains('equipment_category_id', 'product_id', 'quantity', 'date_from', 'date_to', 'wbs_id', 'source', 'source_project_id',
                    'lot_ids', 'request_id')
    def _check_line(self):
        _ = self.env._
        for line in self.sudo():
            if bool(line.equipment_category_id) == bool(line.product_id):
                raise ValidationError(_('A request line asks for one equipment category or type, or for one tool or item.'))
            if line.product_id and line.tracking_class not in ITEM_CLASSES:
                raise ValidationError(_('%s is not lent to projects: issue it through a site material request.', line.product_id.display_name))
            if line.quantity <= 0 or (line.kind == 'machine' and line.quantity != int(line.quantity)):
                raise ValidationError(_('Ask for a positive quantity, and for whole machines.'))
            if line.date_to < line.date_from:
                raise ValidationError(_('A request line ends on or after its first day.'))
            if line.wbs_id.project_id != line.request_id.project_id:
                raise ValidationError(_('Charge request lines to a WBS line of the request\'s project.'))
            if line.source and line.source not in SOURCES_BY_KIND[line.kind]:
                raise ValidationError(_('%(source)s is not a source for %(line)s.', source=dict(line._fields['source']._description_selection(self.env))[line.source],
                                        line=line.display_name))
            if line.source_project_id and line.source_project_id == line.request_id.project_id:
                raise ValidationError(_('Transfer from another project.'))
            if line.lot_ids.filtered(lambda lot: lot.product_id != line.product_id):
                raise ValidationError(_('Choose serial or lot numbers of %s.', line.product_id.display_name))

    @api.onchange('product_id')
    def _onchange_product_wbs(self):
        # Lent items are charged to the project's WBS line for returnable items (returnables.py).
        wbs = self.request_id.project_id.sudo().jakh_returnable_wbs_id
        if self.product_id and wbs:
            self.wbs_id = wbs

    # Fulfilling, cancelling and opening lines of an approved request again.

    def action_jakh_fulfil(self):
        """Fulfil these lines only, the others later or never."""
        return self.request_id._jakh_fulfil(self)

    def action_jakh_cancel(self):
        """Cancel lines of an approved request that are not fulfilled: a unit no longer free, a need that went away.
        The requester, the person who submitted it, the project's manager or a Director cancels them."""
        refuse_read_only(self.env)
        _ = self.env._
        for request in self.request_id:
            lock_records(request, budget=True)
            request._jakh_check_canceller()
            if request.state != 'approved':
                raise UserError(_('Cancel the lines of an approved request; change a draft request, or cancel the whole request.'))
        if self.filtered(lambda line: line.fulfilled or line.cancelled):
            raise UserError(_('A fulfilled line is cancelled on its own documents.'))
        self._jakh_mark_cancelled()
        return True

    def _jakh_mark_cancelled(self):
        """Cancel these open lines as superuser after the caller's checks; the audit trail records who."""
        if not self:
            return
        super(EquipmentRequestLine, self.sudo()).write({'cancelled': True})
        for request in self.request_id:
            lines = self.filtered(lambda line: line.request_id == request)
            self.env['jakh.audit.event']._append(request.company_id, 'equipment_request.line_cancelled', request, {'lines': lines.ids})
            request.message_post(body=self.env._('Cancelled by %(user)s, not fulfilled: %(lines)s.', user=self.env.user.name,
                                                 lines=', '.join(lines.mapped('display_name'))))
            request._jakh_complete()

    def _jakh_documents_alive(self):
        """Whether a document Fulfil raised for the line is not cancelled."""
        self.ensure_one()
        line = self.sudo()
        return bool(line.assignment_ids.filtered(lambda booking: booking.state != 'cancelled')
                    or line.transfer_line_ids.transfer_id.filtered(lambda transfer: transfer.state != 'cancelled')
                    or line.purchase_request_id.filtered(lambda requisition: requisition.state != 'cancelled')
                    or line.purchase_line_id.order_id.filtered(lambda order: order.state != 'cancel'))

    def _jakh_reopen(self, document):
        """``document``, raised by Fulfil, was cancelled: lines it fulfilled with nothing else left are open again,
        to fulfil again or cancel, and their request waits to be fulfilled."""
        lines = self.sudo().filtered(lambda line: line.fulfilled and not line._jakh_documents_alive())
        if not lines:
            return
        super(EquipmentRequestLine, lines).write({'fulfilled': False, 'fulfilled_by': False, 'fulfilled_at': False})
        for request in lines.request_id:
            mine = lines.filtered(lambda line: line.request_id == request)
            if request.state == 'done':
                super(EquipmentRequest, request).write({'state': 'approved', 'fulfilled_at': False})
            self.env['jakh.audit.event']._append(request.company_id, 'equipment_request.reopened', request, {
                'lines': mine.ids, 'document': '%s,%s' % (document._name, document.id)})
            request.message_post(body=self.env._('%(document)s was cancelled, so %(lines)s are open again: fulfil them again or cancel them.',
                                                 document=document.display_name, lines=', '.join(mine.mapped('display_name'))))

    @api.depends('equipment_category_id', 'product_id', 'quantity')
    def _compute_display_name(self):
        for line in self:
            need = line.equipment_category_id.display_name or line.product_id.display_name or ''
            line.display_name = '%s × %g' % (need, line.quantity) if need else line.request_id.name or ''

    # Dates, value and estimates.

    def _jakh_window(self):
        """(start, end) of the line's days as naive UTC moments, in the company's time zone."""
        self.ensure_one()
        company = self.company_id or self.env.company
        return local_day(company, self.date_from)[0], local_day(company, self.date_to)[1]

    def _jakh_item_value(self):
        """What the items asked for are worth at cost: for the low-value fast route."""
        self.ensure_one()
        return self.sudo().product_id.standard_price * self.quantity if self.kind == 'item' else 0.0

    def _jakh_probe(self, resource=None):
        """An unsaved booking over the line's dates: prices and checks a unit without booking it."""
        self.ensure_one()
        start, end = self._jakh_window()
        return self.env['jakh.resource.assignment'].sudo().new({
            'name': self.request_id.name or '', 'resource_id': resource.id if resource else False, 'project_id': self.project_id.id,
            'wbs_id': self.wbs_id.id, 'start_at': start, 'end_at': end, 'capacity_percent': 100, 'site_reference': self.request_id.name or ''})

    def _jakh_estimate(self):
        """The line's estimated cost, read as superuser: company units at their frozen-to-be rates, items lent at
        their category's rate card, and the expected price (or the product's cost) for what is bought or hired."""
        self.ensure_one()
        line = self.sudo()
        currency = line.company_id.currency_id or self.env.company.currency_id
        if not line.source or not line.date_from or not line.date_to or not line.wbs_id:
            return 0.0
        if line.source in EXTERNAL + FEES:
            price = line.estimated_unit_price or line.purchase_product_id.standard_price or (
                line.product_id.standard_price if line.source == 'purchase' else 0.0)
            return currency.round(price * line.quantity)
        if line.kind == 'machine':
            total = 0.0
            for unit in line.source_resource_ids:
                terms = line._jakh_probe(unit)._jakh_allocation_terms()
                total += max(terms['planned_quantity'], terms['minimum_quantity']) * terms['unit_rate']
            return currency.round(total)
        rate = self.env['jakh.equipment.rate']._jakh_product_rate_for(line.product_id, line.company_id, line.date_from)
        if not rate:
            return 0.0
        start, end = line._jakh_window()
        return currency.round(rate.unit_rate * line.quantity * line._jakh_probe()._jakh_period_quantity(start, end, rate.basis))

    # Availability (computed as superuser, limited to the request's company).

    def _jakh_candidates(self):
        """Machines of the line's category (and its types, for a category) with every capability asked for."""
        self.ensure_one()
        category = self.sudo().equipment_category_id
        units = self.env['jakh.site.resource'].sudo().search([
            ('company_id', '=', self.company_id.id), ('kind', '=', 'plant'), ('active', '=', True),
            ('equipment_id.category_id', 'in', (category | category.jakh_type_ids).ids)])
        for need in self.sudo().capability_ids:
            units = units.filtered(lambda unit: any(value.capability_id == need.capability_id and value.value >= need.minimum
                                                    for value in unit.equipment_id.jakh_capability_value_ids))
        return units

    def _jakh_unit_status(self, unit):
        """(project holding the unit now, booked until, free from, obstacle) for the line's dates."""
        self.ensure_one()
        now = fields.Datetime.now()
        start, end = self._jakh_window()
        current = self.env['jakh.resource.assignment'].sudo().search([
            ('resource_id', '=', unit.id), ('state', 'in', HOLDING_STATES), ('start_at', '<=', now), ('end_at', '>', now)],
            order='capacity_percent desc', limit=1)
        holdings = sorted(self._jakh_probe(unit)._jakh_capacity_holdings())
        free_from = start
        for hold_start, hold_end, _share in holdings:
            if hold_start <= free_from < hold_end:
                free_from = hold_end
        return current.project_id, current.end_at, free_from if free_from < end else False, unit._jakh_booking_obstacle()

    def _jakh_availability(self, reveal):
        """(summary, table) of what the company has for this line. ``reveal``: name other projects."""
        self.ensure_one()
        _ = self.env._

        def place(project):
            if not project:
                return _('Not booked')
            return project.display_name if reveal or project == self.project_id else _('Another project')

        cell = lambda value: Markup('<td>%s</td>') % (value or '')
        if self.kind == 'machine':
            units = self._jakh_candidates()
            start = self._jakh_window()[0]
            rows, free = [], 0
            ownership = dict(self.env['jakh.site.resource']._fields['ownership']._description_selection(self.env))
            for unit in units:
                project, until, free_from, obstacle = self._jakh_unit_status(unit)
                if free_from == start and not obstacle:
                    free += 1
                rows.append(Markup('<tr>%s</tr>') % Markup('').join([
                    cell(unit.name), cell(unit.equipment_id.category_id.display_name), cell(ownership.get(unit.ownership)),
                    cell(place(project)), cell(fields.Datetime.to_string(until)[:10] if until else ''),
                    cell(obstacle or (_('Free for these dates') if free_from == start else
                                      _('Free from %s', fields.Datetime.to_string(free_from)[:10]) if free_from else _('Not free in these dates')))]))
            summary = _('%(count)s units of this kind in the company, %(free)s free for these dates.', count=len(units), free=free)
            head = [_('Unit'), _('Type'), _('Ownership'), _('Where now'), _('Booked until'), _('For these dates')]
        else:
            product = self.sudo().product_id
            Quant = self.env['stock.quant'].sudo()
            rows, places = [], []
            yard = self.company_id.sudo().jakh_plant_yard_location_id
            in_yard = Quant._get_available_quantity(product, yard) if yard else 0.0
            if yard:
                places.append((_('Plant yard'), in_yard))
            on_loan = defaultdict(float)
            for quant in Quant.search([('product_id', '=', product.id), ('company_id', '=', self.company_id.id),
                                       ('location_id.jakh_returnable_project_id', '!=', False)]):
                on_loan[quant.location_id.jakh_returnable_project_id] += quant.quantity
            for project, quantity in on_loan.items():
                if quantity:
                    places.append((_('On loan at %s', place(project)), quantity))
            for warehouse in self.env['stock.warehouse'].sudo().search([('company_id', '=', self.company_id.id),
                                                                        ('jakh_project_ids', '!=', False)]):
                quantity = Quant._get_available_quantity(product, warehouse.lot_stock_id)
                if quantity:
                    places.append((_('Site store of %s', ', '.join(place(project) for project in warehouse.jakh_project_ids)), quantity))
            for label, quantity in places:
                rows.append(Markup('<tr>%s%s</tr>') % (cell(label), cell('%g' % quantity)))
            summary = _('%(yard)g in the plant yard, %(loan)g on loan at %(count)s projects.', yard=in_yard, loan=sum(on_loan.values()),
                        count=len([1 for quantity in on_loan.values() if quantity]))
            head = [_('Where'), _('Quantity')]
        table = Markup('<table class="table table-sm o_jakh_availability"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>') % (
            Markup('').join(Markup('<th>%s</th>') % escape(title) for title in head), Markup('').join(rows))
        return summary, table

    # Sourcing.

    def _jakh_may_source(self):
        """The plant team sources machines, stores source tools and items; Directors source either."""
        self.ensure_one()
        user = self.env.user
        return user.has_group(MANAGER) or user.has_group(PLANT if self.kind == 'machine' else STORES)

    _jakh_may_fulfil = _jakh_may_source

    def _jakh_long_lease(self):
        """A lease over 12 calendar months is charged like owned plant (decision 12): bought through the company route."""
        self.ensure_one()
        return over_twelve_months(self.date_from, self.date_to)

    def _jakh_route(self):
        """What fulfilling the line creates: a booking, a transfer, a requisition or a company purchase."""
        self.ensure_one()
        source = self.source
        if source == 'own_fleet':
            return 'booking'
        if source in ('transfer', 'yard_store'):
            return 'transfer'
        if source == 'purchase' or (source == 'lease' and self._jakh_long_lease()):
            return 'company'
        return 'requisition'

    def _jakh_check_sourcing(self):
        """Every line has a source it can be fulfilled from. Hire, lease and purchase name the reason internal
        options were rejected; units, releasing projects, stock and products are checked now."""
        _ = self.env._
        for line in self:
            source = line.sudo().source
            name = line.display_name
            if not source:
                raise UserError(_('Choose where %s comes from.', name))
            line = line.sudo()
            if source in EXTERNAL and not (line.rejected_internal_reason or '').strip():
                raise UserError(_('Say why no company unit, yard stock or transfer meets %s before it is hired, leased or bought.', name))
            if line.kind == 'machine' and source in ('own_fleet', 'transfer'):
                line._jakh_check_units()
            if line.kind == 'machine':
                line._jakh_check_operator()
            if source == 'transfer' and not line.source_project_id:
                raise UserError(_('Name the project %s is transferred from.', name))
            if line.kind == 'item' and source in ('yard_store', 'transfer'):
                line._jakh_check_items()
            if source in FEES and line._jakh_route() == 'requisition':
                if not line.purchase_product_id or line.purchase_product_id.type != 'service':
                    raise UserError(_('Choose the service product that %s is hired, leased or borrowed as.', name))
            if source == 'purchase' or line._jakh_route() == 'company':
                if not line.purchase_product_id and line.kind == 'item':
                    super(EquipmentRequestLine, line).write({'purchase_product_id': line.product_id.id})
                if not line.purchase_product_id:
                    raise UserError(_('Choose the product %s is bought or leased as.', name))
                if not line.supplier_id:
                    raise UserError(_('Name the supplier of %s: a company purchase goes to them.', name))

    def action_jakh_open(self):
        """The line in its own dialog, saved on its own (plan E7): the plant team and stores read the request but write
        its lines, so they source a line there while the request waits for approval, and name the operator of an
        approved machine line until it is fulfilled. What else may change is checked on the line."""
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': self.display_name, 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'views': [(self.env.ref('jakh_resources.equipment_request_line_form').id, 'form')],
                'target': 'new', 'context': {'form_view_initial_mode': 'edit'}}

    def _jakh_check_operator(self):
        """Lifting equipment is booked only with an operator holding valid licences, and while its inspection is
        valid (plan E7, decision 14): checked when the line is sourced, for each unit chosen, or for the type asked
        for when the machines are hired, leased or borrowed."""
        self.ensure_one()
        line = self.sudo()
        if line.source == 'purchase' or line._jakh_route() == 'company':
            return
        internal = line.source in ('own_fleet', 'transfer')
        units = line.source_resource_ids if internal else self.env['jakh.site.resource']
        targets = [(unit.equipment_id.display_name or unit.display_name, line.equipment_category_id | unit.equipment_id.category_id,
                    unit.ownership, unit.equipment_id.jakh_inspection_valid_until,
                    bool(unit.jakh_hire_order_id) and not unit.jakh_hire_order_id.operator_included) for unit in units]
        if not internal:
            # Hired, leased or borrowed: the supplier's unit, whose inspection the hire contract covers; "the supplier's
            # operator" asks for wet hire.
            targets = [(line.display_name, line.equipment_category_id, 'hired_in', False, False)]
        for machine, categories, ownership, inspected, dry_hire in targets:
            refusal, _warning = operator_check(self.env, machine, categories, line.operator_mode, line.operator_employee_id,
                                               line.date_from, line.date_to, ownership, inspected, dry_hire=dry_hire)
            if refusal:
                raise UserError(refusal)

    def _jakh_check_units(self):
        self.ensure_one()
        _ = self.env._
        units = self.source_resource_ids
        if len(units) != int(self.quantity):
            raise UserError(_('Choose %(count)s units for %(line)s.', count=int(self.quantity), line=self.display_name))
        category = self.equipment_category_id
        for unit in units:
            if unit.company_id != self.company_id or unit.kind != 'plant' or not unit.active:
                raise UserError(_('%s is not a machine of this company\'s plant register.', unit.display_name))
            if unit.equipment_id.category_id not in category | category.jakh_type_ids:
                raise UserError(_('%(unit)s is not of %(category)s.', unit=unit.display_name, category=category.display_name))
            obstacle = unit._jakh_booking_obstacle()
            if obstacle:
                raise UserError(obstacle)
            if self.source == 'own_fleet':
                if unit.ownership not in ('owned', 'leased'):
                    raise UserError(_('%s is not a company unit: hire, borrow or transfer it instead.', unit.display_name))
                if self._jakh_probe(unit)._jakh_over_capacity():
                    raise UserError(_('%s is not free for these dates: choose another unit or a transfer.', unit.display_name))
            else:
                if not self.env['jakh.resource.assignment'].sudo().search_count([
                        ('resource_id', '=', unit.id), ('project_id', '=', self.source_project_id.id), ('state', '=', 'approved'),
                        ('end_at', '>', fields.Datetime.now())]):
                    raise UserError(_('%(unit)s is not booked on %(project)s, so it is not transferred from there.', unit=unit.display_name,
                                      project=self.source_project_id.display_name))
                if not unit.equipment_id:
                    raise UserError(_('%s has no machine in the maintenance register: only registered machines are transferred.',
                                      unit.display_name))

    def _jakh_check_items(self):
        self.ensure_one()
        _ = self.env._
        product = self.product_id
        if self.source == 'transfer':
            location = self.source_project_id._jakh_returnable_location()
        else:
            location = self.company_id.jakh_plant_yard_location_id
            if not location:
                raise UserError(_('Choose the plant yard of %s (Purchase settings, Internal plant hire).', self.company_id.name))
        available = self.env['stock.quant'].sudo()._get_available_quantity(product, location)
        if product.uom_id.compare(available, self.quantity) < 0:
            raise UserError(_('Only %(available)g %(unit)s of %(item)s is at %(place)s.', available=available, unit=product.uom_id.name,
                              item=product.display_name, place=location.display_name))
        if product.tracking == 'serial' and len(self.lot_ids) != self.quantity:
            raise UserError(_('Choose a serial number for each of the %(count)g %(item)s.', count=self.quantity, item=product.display_name))
        if product.tracking == 'lot' and len(self.lot_ids) != 1:
            raise UserError(_('Choose the lot number of %s.', product.display_name))

    def _jakh_freeze_sourcing(self):
        """Record who confirmed the sources and freeze what was available then, with names (critique 19)."""
        now = fields.Datetime.now()
        for line in self:
            stamp = Markup('<p><em>%s</em></p>') % self.env._('Available on %(moment)s, when %(user)s confirmed the source.',
                                                               moment=local_moment(line.company_id, now), user=self.env.user.name)
            summary, table = line._jakh_availability(True)
            super(EquipmentRequestLine, line.sudo()).write({
                'sourced_by': self.env.user.id, 'sourced_at': now,
                'availability_snapshot': stamp + Markup('<p>%s</p>') % summary + table})

    # Fulfil helpers.

    def _jakh_allocate(self, booking):
        """Allocate ``booking`` for the line. Capacity and breakdowns are checked first, so a refusal names them;
        a budget refusal names amounts only to people with financial data (decision 2)."""
        self.ensure_one()
        _ = self.env._
        obstacle = booking.resource_id._jakh_booking_obstacle()
        if obstacle:
            raise UserError(obstacle)
        if booking._jakh_over_capacity():
            raise UserError(_('%s is no longer free for these dates: source the line again on a new request.', booking.resource_id.display_name))
        try:
            with self.env.cr.savepoint():
                booking._jakh_allocate()
        except BudgetExceeded:
            # Only the budget refusal names amounts; the others pass unchanged.
            if self.env.user.has_group(FINANCIAL):
                raise
            raise UserError(_('%(wbs)s has not enough budget left for %(unit)s. Ask the project manager to revise the budget.',
                              wbs=booking.wbs_id.display_name, unit=booking.resource_id.display_name)) from None

    def _jakh_operator_values(self):
        """The operator a booking or transfer line takes from the line (plan E7)."""
        self.ensure_one()
        line = self.sudo()
        return {'operator_mode': line.operator_mode,
                'operator_employee_id': line.operator_employee_id.id if line.operator_mode == 'own' else False}

    def _jakh_transfer_lines(self):
        """Transfer line values for the line: each unit with its operator, or the items (each serial number on its own
        line), due back on the line's last day."""
        self.ensure_one()
        line = self.sudo()
        if line.kind == 'machine':
            end = line._jakh_window()[1]
            return [{'equipment_id': unit.equipment_id.id, 'booked_until': end, 'capacity_percent': 100, 'request_line_id': line.id,
                     **line._jakh_operator_values()} for unit in line.source_resource_ids]
        product = line.product_id
        if product.tracking == 'serial':
            return [{'product_id': product.id, 'lot_id': lot.id, 'quantity': 1, 'request_line_id': line.id, 'return_due': line.date_to}
                    for lot in line.lot_ids]
        return [{'product_id': product.id, 'lot_id': line.lot_ids[:1].id, 'quantity': line.quantity, 'request_line_id': line.id,
                 'return_due': line.date_to}]

    def _jakh_requisition_line(self, location):
        """Requisition line values for hire, a lease of up to 12 months or a borrowing fee (plan E6): the units and
        dates the request approved, the operator and fuel, and a rate basis per day that procurement may change with
        the price. Its quantity follows from them, and its hire-in names this line."""
        self.ensure_one()
        line = self.sudo()
        product = line.purchase_product_id
        return {'name': line._jakh_purchase_description(), 'product_id': product.id, 'uom_id': product.uom_id.id,
                'location_id': location.id, 'jakh_acquisition': {'hire': 'hire', 'lease': 'lease', 'borrow': 'borrow'}[line.source],
                'hire_units': line.quantity, 'hire_from': line.date_from, 'hire_to': line.date_to, 'hire_rate_basis': 'day',
                'operator_included': line.operator_mode == 'supplier', 'fuel_by': line.fuel_by, 'jakh_equipment_request_line_id': line.id}

    def _jakh_purchase_description(self):
        """What a requisition or purchase order line asks for, in words."""
        self.ensure_one()
        _ = self.env._
        line = self.sudo()
        labels = lambda field: dict(line._fields[field]._description_selection(self.env))
        need = line.equipment_category_id.display_name or line.product_id.display_name
        parts = ['%s: %s × %g' % (labels('source')[line.source], need, line.quantity),
                 _('%(start)s to %(end)s', start=fields.Date.to_string(line.date_from), end=fields.Date.to_string(line.date_to))]
        parts += ['%s %s %g %s' % (need_row.capability_id.name, _('at least'), need_row.minimum, need_row.unit) for need_row in line.capability_ids]
        if line.kind == 'machine':
            parts += [_('Operator: %s', labels('operator_mode')[line.operator_mode]), _('Fuel: %s', labels('fuel_by')[line.fuel_by])]
        if line.specification:
            parts.append(line.specification)
        return ' · '.join(parts)


class EquipmentRequestCapability(models.Model):
    _name = 'jakh.equipment.request.capability'
    _description = 'Capability a requested machine must have'
    _order = 'line_id, id'

    line_id = fields.Many2one('jakh.equipment.request.line', string='Request line', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='line_id.company_id', store=True, string='Company')
    capability_id = fields.Many2one('jakh.equipment.capability', string='Capability', required=True, ondelete='restrict')
    minimum = fields.Float(string='At least', digits=(16, 2), required=True)
    unit = fields.Char(related='capability_id.unit')

    @api.constrains('capability_id', 'minimum', 'line_id')
    def _check_capability(self):
        for row in self:
            category = row.line_id.sudo().equipment_category_id
            options = category._jakh_capabilities() | category.jakh_type_ids.jakh_capability_ids
            if row.capability_id not in options:
                raise ValidationError(self.env._('%(capability)s does not describe %(category)s.', capability=row.capability_id.name,
                                                 category=category.display_name or '-'))
            if row.minimum < 0:
                raise ValidationError(self.env._('A capability asked for is zero or more.'))

    @api.model_create_multi
    def create(self, values_list):
        lines = self.env['jakh.equipment.request.line'].browse([values.get('line_id') for values in values_list if values.get('line_id')])
        if not self.env.su and lines.request_id.filtered(lambda request: request.state != 'draft'):
            raise UserError(self.env._('Lines are added to a draft request.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and self.line_id.request_id.filtered(lambda request: request.state != 'draft'):
            raise UserError(self.env._('Only the need of a draft request changes.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su and self.line_id.request_id.filtered(lambda request: request.state != 'draft'):
            raise UserError(self.env._('Only the need of a draft request changes.'))
        return super().unlink()


class ApprovalRule(models.Model):
    _inherit = 'jakh.approval.rule'

    @api.constrains('document_model', 'amount_min', 'amount_max')
    def _check_equipment_amounts(self):
        # A request's value is known only once it is sourced, after it is submitted, so an amount band would match
        # nothing but an empty request (critique 13). Its steps' conditions route it instead.
        if self.filtered(lambda rule: rule.document_model == 'jakh.equipment.request' and (rule.amount_min or rule.amount_max)):
            raise ValidationError(self.env._('Equipment and tool requests are routed by their steps\' conditions, not by amount: their '
                                             'value is known only once they are sourced. Leave the amount band empty.'))

    @api.model
    def _jakh_recommended_rules(self):
        rules = super()._jakh_recommended_rules()
        _ = self.env._
        group = lambda xmlid: self.env.ref(xmlid).id
        rules['jakh.equipment.request'] = [{'name': _('Equipment and tool requests'), 'step_ids': [
            Command.create({'sequence': 1, 'name': _('Project manager review'), 'approver_kind': 'project_manager',
                            'condition_code': 'equipment_need', 'due_days': 1}),
            Command.create({'sequence': 2, 'name': _('Plant sourcing'), 'approver_kind': 'group', 'group_id': group(PLANT),
                            'condition_code': 'equipment_machines', 'due_days': 2}),
            Command.create({'sequence': 3, 'name': _('Stores sourcing'), 'approver_kind': 'group', 'group_id': group(STORES),
                            'condition_code': 'equipment_items', 'due_days': 2}),
            Command.create({'sequence': 4, 'name': _('Construction Director: purchase or lease'), 'approver_kind': 'group',
                            'group_id': group(MANAGER), 'condition_code': 'equipment_capex', 'due_days': 2}),
        ]}]
        return rules


# Documents Fulfil creates name their request and the person who raised them (decision 3).

class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    request_line_id = fields.Many2one('jakh.equipment.request.line', string='Request line', readonly=True, copy=False,
                                      index='btree_not_null', ondelete='restrict')
    created_from_request_by = fields.Many2one('res.users', string='Booked from the request by', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, values_list):
        # Defaults from the caller's context count as values: they would be applied after this check.
        if has_server_defaults(self.env, {'request_line_id', 'created_from_request_by'}) or (
                not self.env.su and any(values.get('request_line_id') or values.get('created_from_request_by') for values in values_list)):
            raise AccessError(self.env._('Bookings for a request are made by its Fulfil.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and set(values) & {'request_line_id', 'created_from_request_by'}:
            raise AccessError(self.env._('Bookings for a request are made by its Fulfil.'))
        return super().write(values)

    def action_cancel(self):
        result = super().action_cancel()
        for booking in self.sudo().filtered('request_line_id'):
            booking.request_line_id._jakh_reopen(booking)
        return result


class EquipmentTransfer(models.Model):
    _inherit = 'jakh.equipment.transfer'

    def action_cancel(self):
        result = super().action_cancel()
        for transfer in self.sudo().filtered('request_id'):
            transfer.line_ids.request_line_id._jakh_reopen(transfer)
        return result


class EquipmentTransferLine(models.Model):
    _inherit = 'jakh.equipment.transfer.line'

    request_line_id = fields.Many2one('jakh.equipment.request.line', string='Request line', readonly=True, copy=False,
                                      index='btree_not_null', ondelete='set null')

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'request_line_id'}) or (
                not self.env.su and any(values.get('request_line_id') for values in values_list)):
            raise AccessError(self.env._('Transfers for a request are raised by its Fulfil.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and 'request_line_id' in values:
            raise AccessError(self.env._('Transfers for a request are raised by its Fulfil.'))
        return super().write(values)


class PurchaseRequest(models.Model):
    _inherit = 'jakh.purchase.request'

    jakh_equipment_request_id = fields.Many2one('jakh.equipment.request', string='Equipment and tool request', readonly=True, copy=False,
                                                index='btree_not_null')
    created_from_request_by = fields.Many2one('res.users', string='Raised from the request by', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_equipment_request_id', 'created_from_request_by'}) or (
                not self.env.su and any(values.get('jakh_equipment_request_id') or values.get('created_from_request_by')
                                        for values in values_list)):
            raise AccessError(self.env._('Requisitions for a request are raised by its Fulfil.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and set(values) & {'jakh_equipment_request_id', 'created_from_request_by'}:
            raise AccessError(self.env._('Requisitions for a request are raised by its Fulfil.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su and self.filtered('jakh_equipment_request_id'):
            raise UserError(self.env._('A requisition raised for an equipment and tool request is cancelled, not deleted, so its request '
                                       'knows the line is open again.'))
        return super().unlink()

    def _jakh_approval_originators(self):
        # Whoever raised the equipment and tool request decides no step of the requisitions raised for it.
        return super()._jakh_approval_originators() | self.sudo().jakh_equipment_request_id.requested_by

    def action_cancel(self):
        result = super().action_cancel()
        Line = self.env['jakh.equipment.request.line'].sudo()
        for requisition in self.sudo().filtered('jakh_equipment_request_id'):
            Line.search([('purchase_request_id', '=', requisition.id)])._jakh_reopen(requisition)
        return result


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    jakh_equipment_request_id = fields.Many2one('jakh.equipment.request', string='Equipment and tool request', readonly=True, copy=False,
                                                index='btree_not_null')
    created_from_request_by = fields.Many2one('res.users', string='Raised from the request by', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_equipment_request_id', 'created_from_request_by'}) or (
                not self.env.su and any(values.get('jakh_equipment_request_id') or values.get('created_from_request_by')
                                        for values in values_list)):
            raise AccessError(self.env._('Company purchases for a request are raised by its Fulfil.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and set(values) & {'jakh_equipment_request_id', 'created_from_request_by'}:
            raise AccessError(self.env._('Company purchases for a request are raised by its Fulfil.'))
        return super().write(values)

    def button_confirm(self):
        self.filtered(lambda order: order.sudo().jakh_equipment_request_id and order.jakh_company_purchase)._jakh_check_company_purchase()
        return super().button_confirm()

    def button_cancel(self):
        result = super().button_cancel()
        Line = self.env['jakh.equipment.request.line'].sudo()
        for order in self.sudo().filtered('jakh_equipment_request_id'):
            Line.search([('purchase_line_id', 'in', order.order_line.ids)])._jakh_reopen(order)
        return result

    def _jakh_check_company_purchase(self):
        """A company purchase buys what its approved request asked for (critique 21): its lines, products and
        quantities, nothing else. When the request's company purchases together are a capital purchase (above the
        company's threshold, or any while it has none: decision 1), a Construction Director confirms it unless a
        Director approved the request and every line costs no more than the expected price approved on it."""
        _ = self.env._
        Line = self.env['jakh.equipment.request.line'].sudo()
        for order in self.sudo():
            request = order.jakh_equipment_request_id
            company = order.company_id
            currency = company.currency_id
            day = fields.Date.to_date(order.date_order) or fields.Date.context_today(order)
            rows = order.order_line.filtered(lambda row: not row.display_type)
            sources = Line.search([('purchase_line_id', 'in', rows.ids)])
            for row in rows:
                source = sources.filtered(lambda line, row=row: line.purchase_line_id == row)
                if (not source or row.product_id != source.purchase_product_id or row.uom_id != source.purchase_product_id.uom_id
                        or row.uom_id.compare(row.product_qty, source.quantity) != 0):
                    raise UserError(_('%(order)s buys what %(request)s approved: its products and quantities only. Raise another request '
                                      'for anything else.', order=order.name, request=request.name))
            value = lambda row: row.order_id.currency_id._convert(row.price_subtotal, currency, company, day)
            others = Line.search([('request_id', '=', request.id), ('purchase_line_id', '!=', False)]).purchase_line_id.filtered(
                lambda row: row.order_id.state != 'cancel' and not row.display_type)
            threshold = company.jakh_capex_threshold
            if threshold and currency.compare_amounts(sum(value(row) for row in others | rows), threshold) <= 0:
                continue
            if self.env.user.has_group(MANAGER):
                continue
            if not request._jakh_director_approved():
                raise UserError(_('A Construction Director confirms %(order)s, a capital purchase for %(request)s: no Director approved '
                                  'the request.', order=order.name, request=request.name))
            for row in rows:
                source = sources.filtered(lambda line, row=row: line.purchase_line_id == row)
                if not source.estimated_unit_price or currency.compare_amounts(
                        value(row), source.estimated_unit_price * source.quantity) > 0:
                    raise UserError(_('A Construction Director confirms %(order)s, a capital purchase for %(request)s: its price is above '
                                      'the expected price approved on the request, or none was given.', order=order.name,
                                      request=request.name))

    def _jakh_yard(self):
        """The plant yard a company purchase is received into, whatever the receipt type's own destination."""
        self.ensure_one()
        return self.jakh_company_purchase and self.company_id.sudo().jakh_plant_yard_location_id

    def _get_destination_location(self):
        yard = self._jakh_yard()
        return yard.id if yard else super()._get_destination_location()

    def _get_final_location_record(self):
        return self._jakh_yard() or super()._get_final_location_record()


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    # A company purchase raised for a request buys what the request approved (critique 21): procurement may lower
    # prices, while products and quantities change only on a new request.
    _jakh_request_fields = {'product_id', 'product_qty', 'uom_id', 'order_id', 'display_type'}

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            orders = self.env['purchase.order'].browse([
                values.get('order_id', self.env.context.get('default_order_id')) for values in values_list
                if not values.get('display_type') and values.get('order_id', self.env.context.get('default_order_id'))])
            if orders.sudo().filtered('jakh_equipment_request_id'):
                raise AccessError(self.env._('A company purchase buys what its equipment and tool request approved: raise another '
                                             'request for more.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and set(values) & self._jakh_request_fields and self.order_id.sudo().filtered('jakh_equipment_request_id'):
            raise AccessError(self.env._('A company purchase buys what its equipment and tool request approved: raise another request '
                                         'for more.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su and self.filtered(lambda row: not row.display_type and row.order_id.sudo().jakh_equipment_request_id):
            raise UserError(self.env._('Cancel the company purchase rather than remove what its equipment and tool request approved.'))
        return super().unlink()


class Project(models.Model):
    _inherit = 'project.project'

    def action_jakh_equipment_requests(self):
        """The project's equipment and tool requests, new ones for it."""
        self.ensure_one()
        self.check_access('read')
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_resources.action_equipment_requests')
        action.update(domain=[('project_id', '=', self.id)], context={'default_project_id': self.id})
        return action


class SiteDiary(models.Model):
    _inherit = 'jakh.site.diary'

    def action_jakh_request_equipment(self):
        """Raise an equipment and tool request from the diary's project and day."""
        self.ensure_one()
        self.check_access('read')
        require_role(self.env, REQUESTERS)
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.equipment.request', 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'current', 'name': self.env._('Equipment and tool request'),
                'context': {'default_project_id': self.project_id.id, 'default_diary_id': self.id,
                            'default_reason': self.env._('Raised from the site diary of %s.', fields.Date.to_string(self.date))}}


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_capex_threshold = fields.Monetary(
        string='Capital threshold for plant',
        help='Decision 1. Empty: every purchase or lease of plant or equipment requested goes to the Construction Director. Set: only '
             'those above it, or of unknown value.')
    jakh_equipment_fast_limit = fields.Monetary(
        string='Low-value tool requests up to',
        help='A request for tools and items only, worth less than this at cost, is approved by stores alone, without the project '
             'manager\'s review. Empty: every request is reviewed.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_capex_threshold = fields.Monetary(related='company_id.jakh_capex_threshold', readonly=False)
    jakh_equipment_fast_limit = fields.Monetary(related='company_id.jakh_equipment_fast_limit', readonly=False)
