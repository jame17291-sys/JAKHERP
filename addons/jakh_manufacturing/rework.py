"""Rework as its own order, tied to the non-conformance report.

The order takes the held lot and the approved repair materials, and returns the same lot. The lot stays
on hold until an inspector decides it again. Nothing here changes the approved batch quantity.
"""
import math
from markupsafe import Markup
from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only, require_role
from .access import _CANCEL, _LINK, authorise, require_fabrication
from .scrap import CAUSES

ACTIVE = ('requested', 'approved')
REQUESTERS = ['group_quality', 'group_manager', 'group_production']
MONEY = 'jakh_core.group_finance,jakh_core.group_auditor'


class _ReworkPass:
    """In-process permission to reserve one held lot for its own rework. A remote caller can only send plain values."""
    __slots__ = ('lot',)

    def __init__(self, lot):
        self.lot = lot.id


def _pass(env):
    token = env.context.get('_fabrication_rework')
    return token if isinstance(token, _ReworkPass) else None


class Rework(models.Model):
    _name = 'jakh.fabrication.rework'
    _inherit = ['mail.thread', 'jakh.fabrication.checked']
    _description = 'Rework of a held lot'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    inspection_id = fields.Many2one('jakh.fabrication.inspection', required=True, check_company=True, ondelete='restrict',
                                    string='Rework decision')
    lot_id = fields.Many2one(related='inspection_id.lot_id', string='Lot to rework')
    quantity = fields.Float(readonly=True, required=True, digits=(16, 6), min_display_digits=2, string='Units to rework')
    defect = fields.Char(required=True, string='Defect found')
    cause = fields.Selection(CAUSES, string='Cause')
    method = fields.Char(required=True, string='Approved repair method')
    instructions = fields.Text(string='Work instructions')
    case_id = fields.Many2one('jakh.assurance.case', check_company=True, ondelete='restrict', string='Non-conformance report',
                              help='Choose an open report of this project, or leave empty to raise one.')
    due_date = fields.Date(string='Correct by')
    severity = fields.Selection([('low', 'Low'), ('medium', 'Medium'), ('high', 'High'), ('critical', 'Critical')],
                                string='Severity')
    material_ids = fields.One2many('jakh.fabrication.rework.material', 'rework_id', string='Repair materials')
    step_ids = fields.One2many('jakh.fabrication.rework.step', 'rework_id', string='Repair operations')
    state = fields.Selection([('requested', 'Awaiting approval'), ('approved', 'Approved'), ('refused', 'Refused'),
                              ('cancelled', 'Cancelled')],
                             default='requested', readonly=True, required=True, tracking=True, string='Stage')
    decision_note = fields.Char(string='Decision note', tracking=True)
    decided_by = fields.Many2one('res.users', readonly=True, string='Decided by', tracking=True)
    production_id = fields.Many2one('mrp.production', readonly=True, check_company=True, copy=False, ondelete='restrict',
                                    string='Rework order')
    done = fields.Boolean(compute='_progress', compute_sudo=True, string='Rework finished')
    shortage_id = fields.Many2one('jakh.purchase.request', readonly=True, check_company=True, copy=False,
                                  ondelete='restrict', string='Component requisition')
    check_reference = fields.Char(string='Component inspection')
    checked_by = fields.Many2one('res.users', readonly=True, string='Components checked by')
    checked_lines = fields.Json(readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    cost = fields.Monetary(compute='_cost', compute_sudo=True, groups=MONEY, string='Cost added by rework')
    _one_active = models.UniqueIndex("(inspection_id) WHERE state IN ('requested', 'approved')",
                                     'This decision already has a rework order.')

    @api.depends('lot_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('Rework of %s', row.lot_id.name or '')

    @api.depends('production_id.state')
    def _progress(self):
        for row in self:
            row.done = row.state == 'approved' and row.production_id.state == 'done'

    @api.depends('production_id.move_finished_ids.value', 'production_id.move_raw_ids.value', 'production_id.state')
    def _cost(self):
        for row in self:
            row.cost = row.production_id._rework_values()[1]

    def _workshop_orders(self):
        self.ensure_one()
        return self.production_id

    def _is_open(self):
        return self.state == 'requested' or self.state == 'approved' and not self.done

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, REQUESTERS)
        allowed = {'release_id', 'inspection_id', 'defect', 'cause', 'method', 'instructions', 'case_id', 'due_date', 'severity',
                   'material_ids', 'step_ids'}
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + key in self.env.context for key in set(self._fields) - allowed):
                raise AccessError(_('Rework decisions are controlled by workflow.'))
            decision = self.env['jakh.fabrication.inspection'].browse(vals.get('inspection_id') or []).exists()
            decision.check_access('read')
            release = decision.release_id
            if not decision or vals.get('release_id', release.id) != release.id:
                raise UserError(_('Choose a lot that an inspector sent to rework.'))
            release = authorise(release, REQUESTERS, 'read')
            # Locks the batch, so two requests for one lot cannot both pass this point.
            release._check_stage(release._open_stage())
            lot = decision.sudo().lot_id
            latest = release.inspections.filtered(lambda item: item.lot_id == lot).sorted('id')[-1:]
            if latest != decision or decision.result != 'rework':
                raise UserError(_('Choose a lot that an inspector sent to rework.'))
            if self.sudo().search_count([('inspection_id', '=', decision.id), ('state', 'in', ACTIVE)], limit=1):
                raise UserError(_('This decision already has a rework order.'))
            quantity = release._units_on_hand(lot)
            if lot.product_id.uom_id.compare(quantity, 0) <= 0:
                raise UserError(_('No unit of this lot is left in the workshop.'))
            made = super(Rework, self.with_context(_fabrication_link=_LINK)).create(dict(
                vals, release_id=release.id, quantity=quantity))
            row = self.browse(made.ids)
            row._check_plan()
            row._link_case()
            rows |= row
        return rows

    def _check_plan(self):
        for text in (self.defect, self.method):
            if not (text or '').strip():
                raise UserError(_('Record the defect and the approved repair method.'))
        row = self.sudo()
        if not row.step_ids or any(not math.isfinite(step.minutes) or step.minutes <= 0 for step in row.step_ids):
            raise UserError(_('Plan at least one repair operation with its minutes.'))
        parts = row.material_ids.product_id
        if (len(parts) != len(row.material_ids) or row.lot_id.product_id in parts or any(
                line.product_id.type != 'consu' or not math.isfinite(line.quantity)
                or line.product_id.uom_id.compare(line.quantity, 0) <= 0 for line in row.material_ids)):
            raise UserError(_('List each repair material once, with a quantity above zero.'))

    def _link_case(self):
        """Every rework belongs to one open report. A second rework of the lot continues the first report."""
        row = self.sudo()
        same = row.release_id.inspections.filtered(lambda item: item.lot_id == row.lot_id)
        active = same.case_ids.filtered(lambda case: case.state not in ('closed', 'cancelled'))
        case = row.case_id or active[:1]
        cases = self.env['jakh.assurance.case'].sudo()
        if case:
            self.case_id.check_access('read')
            lock_records(case, touch=True)
            if (case.kind != 'ncr' or case.project_id != row.project_id or case.state in ('resolved', 'closed', 'cancelled')
                    or active and case not in active
                    or case.fabrication_inspection_id and case.fabrication_inspection_id not in same):
                raise UserError(_('Choose an open non-conformance report of this lot and project.'))
        else:
            if not row.due_date or not row.severity:
                raise UserError(_('Give the severity and the date to correct the non-conformance.'))
            case = cases.create(dict(
                name=_('Rework of %s', row.lot_id.name), kind='ncr', project_id=row.project_id.id,
                wbs_id=row.release_id.demand_id.wbs_id.id, responsible_id=self.env.uid, due_date=row.due_date,
                severity=row.severity, description=Markup('<p>%s</p><p>%s</p>') % (row.defect, row.method)))
        if not case.fabrication_inspection_id:
            case._set_fabrication(row.inspection_id)
        if case.state == 'draft':
            case.action_submit()
        super(Rework, row).write(dict(case_id=case.id))

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            allowed = set()
            if row.state == 'requested' or row.state == 'approved' and not row.done and 'decision_note' in vals:
                require_role(self.env, ['group_manager'])
                allowed = {'decision_note'}
            elif row.state == 'approved' and not row.checked_by:
                row._check_inspector()
                allowed = {'check_reference'}
            if set(vals) - allowed:
                raise AccessError(_('Rework decisions are controlled by workflow.'))
        return super().write(vals)

    def _set_change(self, vals):
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Rework decisions are controlled by workflow.'))

    def _check_inspector(self):
        self.ensure_one()
        require_role(self.env, ['group_quality'])
        if self.env.user in self.release_id._engineers() | self.decided_by:
            raise AccessError(_('An independent inspector is required.'))

    def _decide(self):
        """Lock the batch first, then this request. Every path uses the same order."""
        self.ensure_one()
        self.release_id._check_stage(self.release_id._open_stage())
        lock_records(self, touch=True)
        if self.state != 'requested':
            raise UserError(_('This rework has already been decided.'))
        if self.env.user in (self.create_uid, self.inspection_id.create_uid):
            raise AccessError(_('A different manager must decide the rework.'))

    def action_approve(self):
        request = self
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        if self.production_id:
            return form_action(self.production_id)
        self._decide()
        self._check_plan()
        if self.lot_id.product_id.uom_id.compare(self.release_id._units_on_hand(self.lot_id), self.quantity):
            raise UserError(_('The units of this lot changed since the request. Refuse it and ask again.'))
        order = self.release_id._rework_order(self)
        super().write(dict(state='approved', decided_by=self.env.uid, production_id=order.id))
        if self.case_id.state == 'submitted':
            request.case_id.action_start()
        return form_action(order)

    def action_refuse(self):
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        self._decide()
        if not (self.decision_note or '').strip():
            raise UserError(_('Record why the rework is refused.'))
        return super().write(dict(state='refused', decided_by=self.env.uid))

    def action_cancel(self):
        """Stop an approved rework that has no recorded work. The lot returns to its inspector."""
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        self._check_open()
        if not (self.decision_note or '').strip():
            raise UserError(_('Record why the rework is cancelled.'))
        order = self.production_id
        lock_records(order | self.env['mrp.production'], touch=True)
        if order.workorder_ids.time_ids or any(order.workorder_ids.mapped('duration')):
            raise UserError(_('Work is already recorded on this rework. Finish it, then inspect the lot again.'))
        order.with_context(_fabrication_cancel=_CANCEL).action_cancel()
        self.release_id._keep_requisition(self.shortage_id)
        return super().write(dict(state='cancelled'))

    def _check_open(self):
        self.ensure_one()
        self.release_id._check_stage(self.release_id._open_stage())
        lock_records(self, touch=True)
        if self.state != 'approved' or self.done:
            raise UserError(_('This needs an approved rework that is not finished.'))

    def action_shortage(self):
        row = authorise(self, ['group_manager'])
        self._check_open()
        if not row.shortage_id or row.shortage_id._jakh_may_buy_again():
            earlier = row.shortage_id
            request = self.release_id._requisition(row.production_id, row.production_id.name)
            super().write(dict(shortage_id=request.id))
            row.release_id._keep_requisition(earlier)
        return form_action(self.shortage_id)

    def action_check(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_open()
        self._check_inspector()
        if self.checked_by:
            return True
        lines = self.release_id._component_check(self, self.production_id, self.shortage_id)
        return super().write(dict(checked_by=self.env.uid, checked_lines=lines))


class ReworkMaterial(models.Model):
    _name = 'jakh.fabrication.rework.material'
    _description = 'Repair material'
    _order = 'id'
    _check_company_auto = True

    rework_id = fields.Many2one('jakh.fabrication.rework', required=True, ondelete='cascade', index=True, string='Rework')
    company_id = fields.Many2one(related='rework_id.company_id', store=True)
    product_id = fields.Many2one('product.product', required=True, check_company=True, ondelete='restrict', string='Material')
    quantity = fields.Float(required=True, digits='Product Unit', string='Quantity for the lot')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')

    @api.model_create_multi
    def create(self, vals_list):
        _planned_with_request(self.env)
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(_('Rework decisions are controlled by workflow.'))

    def unlink(self):
        raise AccessError(_('Rework decisions are controlled by workflow.'))


class ReworkStep(models.Model):
    _name = 'jakh.fabrication.rework.step'
    _description = 'Repair operation'
    _order = 'sequence, id'
    _check_company_auto = True

    rework_id = fields.Many2one('jakh.fabrication.rework', required=True, ondelete='cascade', index=True, string='Rework')
    company_id = fields.Many2one(related='rework_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True, string='Operation')
    workcenter_id = fields.Many2one('mrp.workcenter', required=True, check_company=True, ondelete='restrict',
                                    string='Work centre')
    minutes = fields.Float(required=True, string='Planned minutes')

    @api.model_create_multi
    def create(self, vals_list):
        _planned_with_request(self.env)
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(_('Rework decisions are controlled by workflow.'))

    def unlink(self):
        raise AccessError(_('Rework decisions are controlled by workflow.'))


def _planned_with_request(env):
    if env.context.get('_fabrication_link') is not _LINK:
        raise AccessError(env._('Rework decisions are controlled by workflow.'))


class ReworkedInspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    reworks = fields.One2many('jakh.fabrication.rework', 'inspection_id', readonly=True, string='Rework orders')
    case_ids = fields.One2many('jakh.assurance.case', 'fabrication_inspection_id', readonly=True,
                               string='Non-conformance reports')

    def _check_rework(self, user):
        """Called on the previous decision. True when its rework order is finished."""
        work = self.reworks.filtered(lambda row: row.state in ACTIVE)
        if any(row._is_open() for row in work):
            raise UserError(_('Finish or refuse the open rework of this lot first.'))
        if work and user in work.decided_by:
            raise AccessError(_('An independent inspector is required.'))
        return bool(work)


class ReworkedCase(models.Model):
    _inherit = 'jakh.assurance.case'

    fabrication_inspection_id = fields.Many2one('jakh.fabrication.inspection', readonly=True, copy=False,
                                                index='btree_not_null', ondelete='restrict', string='Fabrication decision')
    fabrication_release_id = fields.Many2one(related='fabrication_inspection_id.release_id', string='Fabrication release')
    fabrication_lot_id = fields.Many2one(related='fabrication_inspection_id.lot_id', string='Fabricated lot')

    @api.model_create_multi
    def create(self, vals_list):
        if 'default_fabrication_inspection_id' in self.env.context or any('fabrication_inspection_id' in vals for vals in vals_list):
            raise AccessError(_('Rework decisions are controlled by workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'fabrication_inspection_id' in vals:
            raise AccessError(_('Rework decisions are controlled by workflow.'))
        if {'project_id', 'kind'} & set(vals) and self.sudo().fabrication_inspection_id:
            raise UserError(_('This report belongs to a fabricated lot. Keep its project and type.'))
        return super().write(vals)

    def _set_fabrication(self, inspection):
        return super().write(dict(fabrication_inspection_id=inspection.id))

    def _transition(self, expected, state, values=None):
        """A report about a fabricated lot ends after the lot does."""
        decision = self.sudo().fabrication_inspection_id
        if decision and state in ('resolved', 'closed', 'cancelled'):
            release = decision.release_id
            lock_records(release, touch=True)
            history = release.inspections.filtered(lambda item: item.lot_id == decision.lot_id).sorted('id')
            if any(row._is_open() for row in history.reworks) or state != 'cancelled' and history[-1:].result not in ('pass', 'reject'):
                raise UserError(_('Finish the rework and give the lot a final decision before this report is resolved.'))
            if state == 'cancelled' and history.reworks.filtered('done'):
                raise UserError(_('The lot was reworked under this report. Resolve and close it instead.'))
        return super()._transition(expected, state, values)


class ReworkedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    reworks = fields.One2many('jakh.fabrication.rework', 'release_id', readonly=True, string='Rework orders')
    to_rework = fields.Integer(compute='_waiting_rework', compute_sudo=True, string='Lots to rework')
    open_cases = fields.Integer(compute='_waiting_rework', compute_sudo=True, string='Open non-conformance reports')
    rework_cost = fields.Monetary(compute='_rework_cost', compute_sudo=True, groups=MONEY, string='Rework cost')

    @api.depends('inspections.result', 'reworks.state', 'inspections.case_ids.state')
    def _waiting_rework(self):
        for row in self:
            row.to_rework = len(row._to_rework())
            row.open_cases = len(row.inspections.case_ids.filtered(lambda case: case.state not in ('closed', 'cancelled')))

    @api.depends('reworks.cost')
    def _rework_cost(self):
        for row in self:
            row.rework_cost = sum(row.reworks.mapped('cost'))

    def _to_rework(self):
        """Decisions that wait for a rework order: the latest of each lot, without a live request."""
        latest = {item.lot_id: item for item in self.inspections.sorted('id')}
        return self.inspections.filtered(lambda item: latest[item.lot_id] == item and item.result == 'rework'
                                         and not item.reworks.filtered(lambda row: row.state in ACTIVE))

    def _units_on_hand(self, lot):
        quants = self.env['stock.quant'].sudo().search([
            ('lot_id', '=', lot.id), ('location_id', 'child_of', self.sudo().production_id.location_dest_id.id)])
        return sum(quants.mapped('quantity'))

    def action_rework(self):
        batch = authorise(self, REQUESTERS, 'read')
        self._check_stage(self._open_stage())
        waiting = batch._to_rework()
        if waiting:
            lot = waiting[-1:].lot_id
            report = batch.inspections.filtered(lambda item: item.lot_id == lot).case_ids.filtered(
                lambda case: case.state not in ('resolved', 'closed', 'cancelled'))[:1]
            return dict(type='ir.actions.act_window', res_model='jakh.fabrication.rework', name=_('Rework units'),
                        views=[(False, 'form')], target='new', context=dict(
                            default_release_id=self.id, default_inspection_id=waiting[-1:].id, default_case_id=report.id))
        if not batch.reworks:
            raise UserError(_('No lot is waiting for rework.'))
        return form_action(batch.reworks[:1])

    def _rework_order(self, rework):
        lot = rework.lot_id

        def add_components(order):
            wanted = [(lot.product_id, rework.quantity), *((line.product_id, line.quantity) for line in rework.material_ids)]
            moves = self.env['stock.move'].sudo()
            # Average cost follows (date, id), and both sides of this order can post in one second. The units
            # taken in need the lower id, or their own repaired value would be averaged into them.
            order.move_finished_ids.unlink()
            moves.create([order._get_move_raw_values(product, quantity, product.uom_id) for product, quantity in wanted])
            moves.create(order._get_moves_finished_values())
        return self._controlled_order(
            self.env['mrp.bom'], rework.quantity, prepare=add_components, product_id=lot.product_id.id, origin=rework.method,
            fabrication_rework_id=rework.id,
            fabrication_loss=self.company_id.fabrication_rework_cost == 'expense', lot_producing_ids=[Command.set(lot.ids)],
            workorder_ids=[Command.create(dict(name=step.name, workcenter_id=step.workcenter_id.id, sequence=index,
                                               duration_expected=step.minutes)) for index, step in enumerate(rework.step_ids, 1)])

    def _buckets(self):
        return super()._buckets() + [(row, row._workshop_orders(), row.quantity)
                                     for row in self.reworks.filtered(lambda row: row.state == 'approved').sorted('id')]

    def _check_planned(self, holder, orders, quantity):
        if holder._name != 'jakh.fabrication.rework':
            return super()._check_planned(holder, orders, quantity)
        unit = holder.lot_id.product_id.uom_id
        if (len(orders) != 1 or orders.bom_id or orders.product_id != holder.lot_id.product_id or orders.uom_id != unit
                or orders.project_id != self.project_id or orders.lot_producing_ids != holder.lot_id
                or unit.compare(orders.product_qty, quantity)):
            raise UserError(_('Rework returns the same lot in the approved quantity.'))

    def _approved_alternates(self, holder):
        if holder._name == 'jakh.fabrication.rework':
            return self.env['jakh.fabrication.alternate']
        return super()._approved_alternates(holder)

    def _planned_components(self, holder, quantity):
        if holder._name != 'jakh.fabrication.rework':
            return super()._planned_components(holder, quantity)
        return {holder.lot_id.product_id: holder.quantity, **{line.product_id: line.quantity for line in holder.material_ids}}

    def _before_change(self, stages):
        if any(row._is_open() for row in self.reworks):
            raise UserError(_('Finish or refuse the open rework before changing the revision.'))
        return super()._before_change(stages)

    def _requisitions(self):
        return super()._requisitions() | self.reworks.shortage_id


class ReworkOrder(models.Model):
    _inherit = 'mrp.production'

    fabrication_rework_id = fields.Many2one('jakh.fabrication.rework', readonly=True, copy=False, index='btree_not_null',
                                            check_company=True, ondelete='restrict', string='Rework')

    def _fabrication_links(self):
        return super()._fabrication_links() | {'fabrication_rework_id'}

    def _check_fabrication_post(self, release, holder, orders, quantity):
        if holder._name == 'jakh.fabrication.rework' and any(
                order.lot_producing_ids != holder.lot_id or order.uom_id.compare(order.qty_producing, order.product_qty)
                for order in self & orders):
            raise UserError(_('Rework returns the same lot in the approved quantity.'))
        return super()._check_fabrication_post(release, holder, orders, quantity)

    def _rework_values(self):
        """(value of the held units taken in, value added by the repair)."""
        taken = added = 0
        for order in self.filtered(lambda row: row._returns_units() and row.state == 'done'):
            units = order.move_raw_ids.filtered(lambda move: move.state == 'done' and move.product_id == order.product_id)
            before = sum(abs(value) for value in units.mapped('value'))
            taken += before
            added += sum(abs(move.value) for move in order.move_raw_ids - units if move.state == 'done') + order.workorder_ids._cal_cost()
        return taken, added


class ReworkMove(models.Model):
    _inherit = 'stock.move'

    def _update_reserved_quantity_vals(self, need, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        order = self.sudo().raw_material_production_id
        rework = order.fabrication_rework_id
        if rework and self.product_id == order.product_id:
            self = self.with_context(_fabrication_rework=_ReworkPass(rework.lot_id))  # noqa: PLW0642
        return super()._update_reserved_quantity_vals(need, location_id, lot_id, package_id, owner_id, strict)


class ReworkStock(models.Model):
    _inherit = 'stock.quant'

    def _gather(self, product_id, location_id, lot_id=None, package_id=None, owner_id=None, strict=False, qty=0):
        quants, token = super()._gather(product_id, location_id, lot_id, package_id, owner_id, strict, qty), _pass(self.env)
        return quants.filtered(lambda quant: quant.lot_id.id == token.lot) if token else quants


class ReworkLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _held_fabrication_lots(self, lots):
        """A held lot may enter its own approved rework order, and nothing else."""
        held, token = super()._held_fabrication_lots(lots), _pass(self.env)
        if token:
            held = held - {token.lot}
        for lot in list(held):
            lines = self.sudo().filtered(lambda line: line.lot_id.id == lot)
            reworks = lines.move_id.raw_material_production_id.fabrication_rework_id
            if lines and all(line.move_id.raw_material_production_id.fabrication_rework_id for line in lines) and all(
                    row.lot_id.id == lot and row.state == 'approved' and row.checked_by for row in reworks):
                held = held - {lot}
        return held
