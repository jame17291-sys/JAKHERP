"""Demobilisation (1 November 2026, plan M4; design 2.3 closeout row and 2.4 "Start demobilisation"; owner decisions 8
and 9).

When the works end, the project's manager or a Director starts demobilisation on the mobilisation plan. It lists what
is still on the site, from the project's own records (jakh_operations and jakh_resources: site_closeout.py), as
demobilisation lines:
- bookings to end: a machine goes back to the yard, or on to another project, on a transfer whose dispatch ends and
  completes its booking; a labour crew's booking is completed or cancelled by the project manager;
- hire-ins to off-hire: the plant team requests the off-hire and records the collection, and the hire-in is closed
  once its bills are in;
- items lent to the project to return to the yard on a transfer;
- what is left in the site store: stores move it to the yard or another store, or return it to its supplier, with the
  native stock operations; what was used up or wasted is issued to its WBS line on a material request ("Charge to the
  project" on its line), so the project carries its cost. Nothing is scrapped from a site store (jakh_operations
  refuses it): stock bought for a project is charged to it only when issued. A reusable charged to the project in full
  comes back through a material return, credited at its issue cost or, where the company's policy allows it, at its
  assessed value once Finance approves it (the salvage credit of decision 9, jakh_operations).
Each line shows how far it has got from those records, never from a box ticked by hand: To do, Under way (on a
transfer, off-hire requested) or Done. "Prepare the return transfer" raises one draft transfer back to the yard for the
machines and items no transfer holds yet, which the plant team or the project manager then sends for consent; its
haulage is charged to this project (decision 8). "Check the site again" lists what turned up since.

The plan's removal items (design 2.4: removal charges) are raised when demobilisation starts: machines and items lent
to projects on one equipment and tool request from that day, whose need the plan's approvers approved, and what is
bought on draft requisitions, which procurement prices. A removal item that names no product (transport back to the
yard, say) is arranged by procurement or on the return transfer's haulage order, and the plan's history says so.

Demobilisation tasks (connections disconnected, the site handed back) are marked as any task of the plan. The plan is
demobilised once nothing is left on the site: the check final closure makes, so a project closes only once its site
is cleared and its demobilisation tasks are done.

Rights (decision 3): nobody gains rights. Lines are written by the server; the return transfer is raised with the
caller's own rights (the plant team, project managers and Directors prepare transfers). A line names a booking or a
hire-in only to those who read them: the plant team reads no labour crew's line (it reads plant bookings only), and
commercial staff and Quality / HSE, who read neither bookings nor hire-ins, read the lines of items and store stock
only (access rows on the lines, whose names are computed as superuser). Listing and preparing the return transfer lock
the plan, so two people checking the site at once never list a thing twice.
"""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import clean_context

from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, require_role
from odoo.addons.jakh_operations.models.site_closeout import quantity_words, site_summary
from odoo.addons.jakh_operations.models.stores import REQUESTERS as MATERIAL_REQUESTERS
from odoo.addons.jakh_resources.models.diary_plant import refuse_read_only
from odoo.addons.jakh_resources.models.plant import BOOKING_READERS
from odoo.addons.jakh_resources.models.site_closeout import OPEN_TRANSFERS
from odoo.addons.jakh_resources.models.transfers import TRANSFER_ROLES

from .mobilisation import APPROVED, EDITORS, MobilisationPlan as BasePlan

DEMOB_KINDS = [('booking', 'Booking to end'), ('hire', 'Hire-in to off-hire'), ('returnable', 'Items to return'),
               ('stock', 'Store stock to clear')]
LINE_STATUS = [('open', 'To do'), ('under_way', 'Under way'), ('done', 'Done')]


class MobilisationPlan(models.Model):
    _inherit = 'jakh.mobilisation.plan'

    demob_line_ids = fields.One2many('jakh.demobilisation.line', 'plan_id', string='Demobilisation', readonly=True)
    demob_open_count = fields.Integer(string='Still on site', compute='_compute_demob_open_count',
                                      help='Demobilisation lines not done yet.')
    demobilisation_started_by = fields.Many2one('res.users', string='Demobilisation started by', readonly=True, copy=False)
    demobilisation_started_at = fields.Datetime(string='Demobilisation started on', readonly=True, copy=False)
    demobilised_by = fields.Many2one('res.users', string='Demobilised by', readonly=True, copy=False)
    demobilised_at = fields.Datetime(string='Demobilised on', readonly=True, copy=False)

    _server_fields = BasePlan._server_fields | {'demobilisation_started_by', 'demobilisation_started_at', 'demobilised_by',
                                                'demobilised_at', 'demob_line_ids'}

    def _compute_demob_open_count(self):
        for plan in self:
            plan.demob_open_count = len(plan.sudo().demob_line_ids.filtered(lambda line: line.status != 'done'))

    def _jakh_list_demobilisation(self):
        """Add a line for what is on the site and not listed yet. A line already listed follows its record or its
        product's quantity, so it is never listed twice."""
        Line = self.env['jakh.demobilisation.line'].sudo()
        added = Line
        for plan in self:
            listed = {line._jakh_key() for line in plan.sudo().demob_line_ids}
            for item in plan.project_id._jakh_open_on_site():
                kind = item['kind']
                if kind not in dict(DEMOB_KINDS):
                    continue
                values = {'plan_id': plan.id, 'kind': kind, 'quantity': item['quantity']}
                if kind == 'booking':
                    booking = item['record']
                    values.update(assignment_id=booking.id, equipment_id=booking.resource_id.equipment_id.id,
                                  labour=booking.resource_id.kind != 'plant')
                    key = (kind, booking.id)
                elif kind == 'hire':
                    values.update(hire_order_id=item['record'].id)
                    key = (kind, item['record'].id)
                else:
                    values.update(product_id=item['product'].id)
                    key = (kind, item['product'].id)
                if key in listed:
                    continue
                added |= Line.create(values)
                listed.add(key)
        return added

    def action_start_demobilisation(self):
        """List what is on the site, raise the removal items and start demobilising."""
        refuse_read_only(self.env)
        _ = self.env._
        user = self.env.user
        for plan in self.with_context(clean_context(self.env.context)):
            lock_records(plan, budget=True)
            plan._jakh_check_project_manager()
            if plan.state not in ('mobilising', 'mobilised'):
                raise UserError(_('Start demobilisation on a plan that is mobilising or mobilised.'))
            plan.project_id._jakh_assert_open()
            lines = plan._jakh_list_demobilisation()
            documents = plan._jakh_raise_removal()
            plan._jakh_transition(state='demobilising', demobilisation_started_by=user, demobilisation_started_at=fields.Datetime.now())
            self.env['jakh.audit.event']._append(plan.company_id, 'mobilisation_plan.demobilisation', plan, {
                'lines': lines.ids, 'documents': ['%s,%s' % (document._name, document.id) for document in documents]})
            plan.message_post(body=_('Demobilisation started by %(user)s: %(count)s things on the site to clear.',
                                     user=user.name, count=len(lines)))
        return True

    def _jakh_raise_removal(self):
        """Raise the plan's removal items: machines and items lent on one equipment and tool request, needed from today
        for their months (a month when none), and what is bought on draft requisitions needed today."""
        self.ensure_one()
        _ = self.env._
        items = self.item_ids.filtered(lambda item: item.charge_type == 'removal' and not item.request_line_id
                                       and not item.purchase_line_id)
        lent = items.filtered(lambda item: item.kind in ('machine', 'item'))
        bought = items.filtered(lambda item: item.kind == 'purchase' and item.product_id)
        today = fields.Date.context_today(self)
        documents = []
        if lent:
            dates = {item: (today, today + relativedelta(months=item.months or 1) - timedelta(days=1)) for item in lent}
            documents.append(self._jakh_raise_request(lent, dates))
        if bought:
            documents += self._jakh_raise_requisitions(bought, required=today)
        unnamed = items - lent - bought
        if unnamed:
            self.message_post(body=_('No product is named for %s: procurement raises it, or it goes on the return transfer\'s haulage '
                                     'order.', ', '.join(unnamed.mapped('name'))))
        return documents

    def action_refresh_demobilisation(self):
        """List what turned up on the site since demobilisation started."""
        require_role(self.env, EDITORS)
        refuse_read_only(self.env)
        for plan in self:
            # Locked, so two checks at once never list a thing twice.
            lock_records(plan, budget=True)
            if plan.state != 'demobilising':
                raise UserError(self.env._('Check the site of a plan that is demobilising.'))
            added = plan._jakh_list_demobilisation()
            if added:
                plan.message_post(body=self.env._('%s more things found on the site.', len(added)))
        return True

    def action_prepare_return_transfer(self):
        """One draft transfer back to the yard for the machines and items on the site that no transfer holds yet, raised
        with the caller's own rights: the plant team, the project's manager or a Director."""
        require_role(self.env, TRANSFER_ROLES)
        refuse_read_only(self.env)
        self.ensure_one()
        _ = self.env._
        plan = self.with_context(clean_context(self.env.context))
        if not (self.env.user.has_group('jakh_core.group_plant') or plan._jakh_is_project_manager()):
            raise AccessError(_('The plant team, the project\'s manager or a Director sends the site back to the yard.'))
        lock_records(plan, budget=True)
        if plan.state != 'demobilising':
            raise UserError(_('Prepare the return transfer of a plan that is demobilising.'))
        plan.project_id._jakh_assert_open()
        plan._jakh_list_demobilisation()
        # Each machine, and each item by serial or lot number, once: a machine booked twice to the project is one row.
        rows, listed = [], set()
        for line in plan.sudo().demob_line_ids:
            for row in line._jakh_transfer_rows():
                key = (row.get('equipment_id'), row.get('product_id'), row.get('lot_id'))
                if key not in listed:
                    listed.add(key)
                    rows.append(row)
        if not rows:
            raise UserError(_('No machine or item on the site waits for a transfer: they are on transfers already, or back.'))
        # The plan's company, whichever company the caller works in, and no defaults from the caller's screen.
        transfer = plan.env['jakh.equipment.transfer'].create({
            'company_id': plan.company_id.id, 'from_project_id': plan.project_id.id, 'planned_at': fields.Datetime.now(),
            'condition_out': _('Demobilisation of mobilisation plan %s.', plan.name),
            'line_ids': [Command.create(row) for row in rows]})
        plan.message_post(body=_('Return transfer %(transfer)s prepared by %(user)s for %(count)s machines and items.',
                                 transfer=transfer.name, user=self.env.user.name, count=len(rows)))
        return form_action(transfer)

    def action_mark_demobilised(self):
        """The site is cleared: nothing left in its store or returnable items, no booking, hire-in or transfer open, and
        every demobilisation task done or not applicable."""
        refuse_read_only(self.env)
        _ = self.env._
        for plan in self:
            lock_records(plan, budget=True)
            plan._jakh_check_project_manager()
            if plan.state != 'demobilising':
                raise UserError(_('Mark a demobilising plan demobilised.'))
            plan._jakh_list_demobilisation()
            left = plan.project_id._jakh_open_on_site()
            if left:
                raise UserError(_('The site is not cleared yet: %s.', site_summary(self.env, left)))
            waiting = plan.item_ids.filtered(lambda item: item.charge_type == 'removal' and item.status == 'requested')
            if waiting:
                raise UserError(_('Removal items not fulfilled yet: %s.', ', '.join(waiting.mapped('name'))))
            plan._jakh_transition(state='demobilised', demobilised_by=self.env.user, demobilised_at=fields.Datetime.now())
            plan.message_post(body=_('Demobilised: the site is cleared.'))
        return True


class DemobilisationLine(models.Model):
    _name = 'jakh.demobilisation.line'
    _description = 'Demobilisation line'
    _order = 'plan_id, kind, id'
    _check_company_auto = True

    plan_id = fields.Many2one('jakh.mobilisation.plan', string='Mobilisation plan', required=True, readonly=True, ondelete='cascade',
                              index=True)
    project_id = fields.Many2one(related='plan_id.project_id', store=True, string='Project')
    company_id = fields.Many2one(related='plan_id.company_id', store=True, string='Company')
    kind = fields.Selection(DEMOB_KINDS, string='What to do', required=True, readonly=True)
    # Lines of labour crews' bookings are read only by those who read labour bookings (access rows).
    labour = fields.Boolean(string='Labour crew', readonly=True, help='The booking of a labour crew, not of a machine.')
    name = fields.Char(string='What', compute='_compute_name', compute_sudo=True)
    # A booking deleted in draft, or a hire-in never made, leaves its line done (the link is cleared).
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', readonly=True, ondelete='set null',
                                    index='btree_not_null', groups=BOOKING_READERS)
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True, ondelete='set null')
    hire_order_id = fields.Many2one('jakh.hire.order', string='Hire-in', readonly=True, ondelete='set null', index='btree_not_null')
    product_id = fields.Many2one('product.product', string='Item or product', readonly=True, ondelete='set null')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    quantity = fields.Float(string='Listed quantity', readonly=True, digits='Product Unit',
                            help='What was on the site when the line was listed.')
    remaining_quantity = fields.Float(string='Still on site', compute='_compute_status', compute_sudo=True, digits='Product Unit')
    transfer_id = fields.Many2one('jakh.equipment.transfer', string='Transfer', compute='_compute_status', compute_sudo=True,
                                  help='The transfer taking it away from the site.')
    status = fields.Selection(LINE_STATUS, string='Progress', compute='_compute_status', compute_sudo=True)
    status_detail = fields.Char(string='Where it stands', compute='_compute_status', compute_sudo=True)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            raise AccessError(self.env._('Demobilisation lines are listed from the site by their plan.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            raise AccessError(self.env._('Demobilisation lines follow the records they list.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su:
            raise AccessError(self.env._('Demobilisation lines stay with their plan.'))
        return super().unlink()

    def _jakh_key(self):
        """What the line is about, so a refresh lists nothing twice."""
        self.ensure_one()
        line = self.sudo()
        return line.kind, (line.assignment_id.id if line.kind == 'booking' else line.hire_order_id.id if line.kind == 'hire'
                           else line.product_id.id)

    @api.depends('kind', 'assignment_id', 'hire_order_id', 'product_id', 'equipment_id')
    def _compute_name(self):
        for line in self:
            if line.kind == 'booking':
                booking = line.assignment_id
                line.name = booking.resource_id.display_name or booking.display_name or self.env._('Booking removed')
            elif line.kind == 'hire':
                hire = line.hire_order_id
                line.name = '%s · %s' % (hire.name, hire.product_id.display_name) if hire else self.env._('Hire-in removed')
            else:
                line.name = line.product_id.display_name

    def _jakh_open_transfer_lines(self):
        """The transfer lines from the line's project, not received or cancelled yet, that take its machine or item away."""
        self.ensure_one()
        domain = [('transfer_id.from_project_id', '=', self.project_id.id), ('transfer_id.state', 'in', OPEN_TRANSFERS)]
        if self.kind == 'booking' and self.equipment_id:
            return self.env['jakh.equipment.transfer.line'].sudo().search(domain + [('equipment_id', '=', self.equipment_id.id)])
        if self.kind == 'returnable' and self.product_id:
            return self.env['jakh.equipment.transfer.line'].sudo().search(domain + [('product_id', '=', self.product_id.id)])
        return self.env['jakh.equipment.transfer.line']

    def _jakh_held(self):
        """The quantity of the line's product still in the project's store (stock lines) or returnable items (returnable
        lines), and the quants holding it."""
        self.ensure_one()
        store, returnable = self.project_id._jakh_site_locations()
        locations = returnable if self.kind == 'returnable' else store
        if not locations or not self.product_id:
            return 0.0, self.env['stock.quant']
        quants = self.env['stock.quant'].sudo().search([('location_id', 'in', locations.ids), ('product_id', '=', self.product_id.id),
                                                        ('quantity', '>', 0)])
        return sum(quants.mapped('quantity')), quants

    @api.depends('kind', 'assignment_id.state', 'hire_order_id.state', 'product_id')
    def _compute_status(self):
        _ = self.env._
        for line in self:
            line.remaining_quantity = 0.0
            line.transfer_id = False
            moving = line._jakh_open_transfer_lines().transfer_id[:1]
            if line.kind == 'booking':
                booking = line.assignment_id
                states = dict(booking._fields['state']._description_selection(self.env))
                if not booking or booking.state in ('completed', 'cancelled'):
                    line.status, line.status_detail = 'done', states.get(booking.state) or _('Booking removed')
                elif moving and booking.state == 'approved':
                    line.status, line.transfer_id = 'under_way', moving
                    line.status_detail = _('On transfer %(transfer)s: %(state)s', transfer=moving.name,
                                           state=dict(moving._fields['state']._description_selection(self.env))[moving.state])
                else:
                    line.status, line.status_detail = 'open', states[booking.state]
            elif line.kind == 'hire':
                hire = line.hire_order_id
                state = dict(hire._fields['state']._description_selection(self.env)).get(hire.state) if hire else _('Hire-in removed')
                line.status = 'done' if not hire or hire.state in ('closed', 'cancelled') else (
                    'under_way' if hire.state in ('off_hire_requested', 'collected') else 'open')
                line.status_detail = state
            else:
                held, _quants = line._jakh_held()
                unit = line.uom_id.name or ''
                line.remaining_quantity = held
                if not line.product_id or line.uom_id.is_zero(held):
                    line.status, line.status_detail = 'done', _('Nothing left on the site')
                elif line.kind == 'returnable' and moving:
                    line.status, line.transfer_id = 'under_way', moving
                    line.status_detail = _('%(quantity)s %(unit)s on site, on transfer %(transfer)s', quantity=quantity_words(held),
                                           unit=unit, transfer=moving.name)
                else:
                    line.status = 'open'
                    line.status_detail = (_('%(quantity)s %(unit)s on site', quantity=quantity_words(held), unit=unit)
                                          if line.kind == 'returnable'
                                          else _('%(quantity)s %(unit)s in the site store', quantity=quantity_words(held), unit=unit))

    def _jakh_transfer_rows(self):
        """Transfer line values for what this line still has on the site that no open transfer takes: its machine while
        its booking is allocated, or its items by serial or lot number (or by quantity when they have none)."""
        self.ensure_one()
        if self.kind == 'booking':
            booking = self.assignment_id
            # A hired unit goes back to its supplier at its off-hire, not to the yard.
            if (booking.state != 'approved' or not self.equipment_id or booking.resource_id.kind != 'plant'
                    or booking.resource_id.jakh_hire_order_id or self._jakh_open_transfer_lines()):
                return []
            return [{'equipment_id': self.equipment_id.id}]
        if self.kind != 'returnable':
            return []
        held, quants = self._jakh_held()
        moving = self._jakh_open_transfer_lines().filtered(lambda row: row.transfer_id.state != 'in_transit')
        if self.product_id.tracking in ('serial', 'lot'):
            rows = []
            for lot, group in quants.grouped('lot_id').items():
                left = sum(group.mapped('quantity')) - sum(moving.filtered(lambda row: row.lot_id == lot).mapped('quantity'))
                if lot and not self.uom_id.is_zero(left) and left > 0:
                    rows.append({'product_id': self.product_id.id, 'lot_id': lot.id, 'quantity': left})
            return rows
        left = held - sum(moving.mapped('quantity'))
        return [{'product_id': self.product_id.id, 'quantity': left}] if left > 0 and not self.uom_id.is_zero(left) else []

    def action_charge_to_project(self):
        """What is left in the site store and was used up or wasted is issued to its WBS line on a material request, so the
        project carries its cost (nothing is scrapped from a site store): a new request for the product, the quantity
        left and the store holding it. Whoever raises site material requests chooses the WBS line, BOQ item and building,
        and where it was consumed; it is then approved and issued as any material request."""
        self.ensure_one()
        self.check_access('read')
        require_role(self.env, MATERIAL_REQUESTERS)
        refuse_read_only(self.env)
        line = self.sudo()
        if line.kind != 'stock':
            raise UserError(self.env._('Charge store stock to the project: machines and items lent go back on a transfer.'))
        held, quants = line._jakh_held()
        if not line.product_id or line.uom_id.is_zero(held):
            raise UserError(self.env._('Nothing of %s is left in the site store.', line.name or '-'))
        source = quants.location_id if len(quants.location_id) == 1 else line.project_id.jakh_warehouse_id.lot_stock_id
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.material.request', 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'current', 'name': self.env._('Charge to the project'),
                'context': {'default_project_id': line.project_id.id, 'default_product_id': line.product_id.id,
                            'default_quantity': held, 'default_source_location_id': source.id,
                            'default_name': self.env._('%(product)s left at demobilisation', product=line.name),
                            'default_reason': self.env._('Used up or wasted, left in the site store at demobilisation of %s.',
                                                         line.plan_id.name)}}

    def action_open(self):
        """What the line is about: the transfer taking it away, its booking or hire-in, or the stock it holds."""
        self.ensure_one()
        self.check_access('read')
        line = self.sudo()
        target = line.transfer_id or {'booking': line.assignment_id, 'hire': line.hire_order_id}.get(line.kind)
        if target:
            return form_action(target.with_env(self.env))
        store, returnable = line.project_id._jakh_site_locations()
        locations = returnable if line.kind == 'returnable' else store
        return {'type': 'ir.actions.act_window', 'res_model': 'stock.quant', 'view_mode': 'list', 'views': [(False, 'list')],
                'name': line.name, 'domain': [('location_id', 'in', locations.ids), ('product_id', '=', line.product_id.id)]}


class Project(models.Model):
    _inherit = 'project.project'

    def _jakh_open_on_site(self):
        """The demobilisation tasks of the project's mobilisation plan still to do, once the plan is approved."""
        items = super()._jakh_open_on_site()
        plan = self._jakh_mobilisation_plan()
        if plan.state in APPROVED:
            for task in plan.task_ids.filtered(lambda task: task.stage == 'demobilisation' and task.effective_state == 'todo'):
                items.append({'kind': 'task', 'record': task, 'product': False, 'quantity': 0.0, 'location': False,
                              'label': self.env._('Demobilisation task of %(plan)s: %(task)s', plan=plan.name, task=task.name)})
        return items

