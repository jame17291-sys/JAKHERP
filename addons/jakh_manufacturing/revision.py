"""Change a drawing or bill of materials at any point before the site accepts the batch.

Units already built keep the revision they were built on, as a permanent record. Only the balance
is cancelled and made again on the new revision. Hours already recorded, material already on order
and every inspection stay with the batch. Nothing is posted, scrapped or cancelled at a supplier.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records
from .access import _CANCEL, _posting, authorise
from .lots import EVIDENCE


BUILT = [('keep', 'Keep as built'), ('replace', 'Must be replaced')]


class Revision(models.Model):
    _name = 'jakh.fabrication.revision'
    _description = 'Earlier revision'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    bom_id = fields.Many2one('mrp.bom', required=True, readonly=True, check_company=True, ondelete='restrict',
                             index=True, string='Bill of materials')
    revision_id = fields.Many2one('jakh.document.revision', readonly=True, check_company=True, ondelete='restrict',
                                  string='Construction drawing')
    drawing = fields.Char(readonly=True, string='Drawing revision')
    signature = fields.Json(readonly=True, groups='jakh_core.group_manager')
    quantity = fields.Float(readonly=True, digits=(16, 6), min_display_digits=2, string='Units built')
    built_action = fields.Selection(BUILT, readonly=True, string='Units already built')
    submitted_by = fields.Many2one('res.users', readonly=True, string='Submitted by')
    approved_by = fields.Many2one('res.users', readonly=True, string='Approved by')
    approved_on = fields.Datetime(readonly=True, string='In force from')
    ended_on = fields.Datetime(readonly=True, string='In force until')
    requested_by = fields.Many2one('res.users', readonly=True, string='Change requested by')
    decided_by = fields.Many2one('res.users', readonly=True, string='Change approved by')
    reason = fields.Char(readonly=True, string='Reason for change')
    checked_by = fields.Many2one('res.users', readonly=True, string='Components checked by')
    check_reference = fields.Char(readonly=True, string='Component inspection')
    checked_lines = fields.Json(readonly=True)
    order_ids = fields.Many2many('mrp.production', 'jakh_fab_revision_order_rel', 'revision_id', 'production_id',
                                 readonly=True, check_company=True, string='Production orders')
    planned = fields.Float(readonly=True, digits=(16, 6), min_display_digits=2, string='Units planned')
    level_ids = fields.Many2many('mrp.bom', 'jakh_fab_revision_level_rel', 'revision_id', 'bom_id', readonly=True,
                                 string='Sub-assembly recipes')
    shortage_id = fields.Many2one('jakh.purchase.request', readonly=True, check_company=True, ondelete='restrict',
                                  string='Component requisition')

    @api.depends('drawing', 'bom_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.drawing, row.bom_id.code)))

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Revision history is read-only.'))

    def write(self, vals):
        raise AccessError(_('Revision history is read-only.'))

    def unlink(self):
        raise AccessError(_('Revision history is read-only.'))

    def _append(self, vals_list):
        return super().create(vals_list)

    def _workshop_orders(self):
        return self.order_ids.filtered(lambda order: order.state == 'done')

    def _require_workshop(self):
        raise UserError(_('Record the workshop evidence of each lot built on an earlier revision.'))


class ChangeControl(models.Model):
    _inherit = 'jakh.fabrication.release'

    change_reason = fields.Char(string='Reason for change', tracking=True)
    built_action = fields.Selection(BUILT, copy=False, tracking=True, string='Units already built')
    change_from = fields.Char(readonly=True, copy=False, string='Stage before the change request')
    requested_by = fields.Many2one('res.users', readonly=True, string='Change requested by', tracking=True)
    prior_orders = fields.Many2many('mrp.production', 'jakh_fabrication_prior_order_rel',
                                    readonly=True, string='Superseded orders', copy=False)
    change_log = fields.Json(readonly=True, copy=False, groups='jakh_core.group_manager')
    revisions = fields.One2many('jakh.fabrication.revision', 'release_id', readonly=True, string='Earlier revisions')
    earlier_requests = fields.Many2many('jakh.purchase.request', 'jakh_fab_release_request_rel', 'release_id', 'request_id',
                                        readonly=True, copy=False, check_company=True, string='Earlier requisitions')
    remaining = fields.Float(compute='_remaining', compute_sudo=True, digits=(16, 6), min_display_digits=2,
                             string='Units on this revision')
    built = fields.Float(compute='_remaining', compute_sudo=True, digits=(16, 6), min_display_digits=2,
                         string='Units finished on this revision')
    open_earlier = fields.Boolean(compute='_open_earlier', compute_sudo=True, string='Earlier order still open')

    @api.depends('batch_quantity', 'revisions.quantity', 'revisions.order_ids',
                 'production_id.production_group_id.production_ids.state')
    def _remaining(self):
        for row in self:
            row.remaining = row.batch_quantity - sum(row.revisions.mapped('quantity'))
            row.built = sum(row._workshop_orders().filtered(lambda order: order.state == 'done').mapped('qty_produced'))

    @api.depends('earlier_requests.state', 'earlier_requests.purchase_order_id.order_line.qty_received',
                 'earlier_requests.purchase_order_id.order_line.jakh_closed_quantity')
    def _open_earlier(self):
        for row in self:
            row.open_earlier = any(row._outstanding(product, row.earlier_requests)
                                   for product in row.earlier_requests.line_ids.product_id)

    def _keep_requisition(self, request):
        """A cancelled or superseded requisition stays with its batch, so its commitments stay in the figures."""
        if request:
            self._set_change(dict(earlier_requests=[fields.Command.link(row.id) for row in request]))

    def _engineers(self):
        return super()._engineers() | self.revisions.submitted_by | self.revisions.approved_by

    def _has_units(self):
        """Units exist, so the quantity and the trade are settled."""
        return bool(self.revisions.filtered('quantity'))

    def _change_orders(self):
        """Orders an engineering change stops: the current units, and sub-assemblies still being made."""
        return self._workshop_orders() | self._open_orders().filtered('fabrication_part_id')

    def _before_change(self, stages):
        self.ensure_one()
        lock_records(self, touch=True)
        self._check_batch()
        if self.recalled:
            raise UserError(_('This fabrication lot is on quality hold.'))
        if self.state not in stages or not self.production_id or self.accepted_by:
            raise UserError(_('Changes need an approved batch that the site has not accepted yet.'))
        if self.replacements.filtered(lambda row: row.state == 'requested' or row.state == 'approved' and any(
                order.state not in ('done', 'cancel') for order in row._workshop_orders())):
            raise UserError(_('Finish or refuse the open replacement before changing the revision.'))
        orders = self._change_orders()
        lock_records(orders, touch=True)
        lock_records(orders.workorder_ids, touch=True)
        if any(order.state == 'to_close' for order in orders):
            raise UserError(_('Every operation of an order is finished. Post its units before changing the revision.'))
        return orders

    def action_request_change(self):
        self = authorise(self, ['group_manager', 'group_production'])  # noqa: PLW0642
        orders = self._before_change(('work', 'released'))
        if not (self.change_reason or '').strip():
            raise UserError(_('Record the reason for this change.'))
        lots = self.env['stock.lot'].union(orders.filtered(lambda order: not order.fabrication_part_id)._fabrication_lots())
        if lots and not self.built_action:
            raise UserError(_('Say what happens to the units already built.'))
        if self.built_action == 'replace' and (self.state == 'released' or self.inspections.filtered(
                lambda item: item.lot_id in lots and item.result == 'pass')):
            raise UserError(_('Released units cannot be marked for replacement here. Record them as scrap instead.'))
        # Work stops now. A clock left running would charge the review time to the batch.
        orders.workorder_ids.filtered(lambda work: work.state not in ('done', 'cancel')).end_all()
        return self._set_change(dict(state='change', change_from=self.state, requested_by=self.env.uid,
                                     built_action=self.built_action if lots else False))

    def _decide_change(self, approve):
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        orders = self._before_change(('change',))
        if self.requested_by == self.env.user:
            raise AccessError(_('A different manager must decide the change.'))
        entry = dict(order=self.production_id.id, revision=self.signature, requester=self.requested_by.id,
                     start=fields.Date.to_string(self.valid_from), end=fields.Date.to_string(self.valid_until),
                     reason=self.change_reason, decided_by=self.env.uid, approved=approve,
                     when=fields.Datetime.to_string(fields.Datetime.now()))
        updates = dict(state=self.change_from or 'work')
        if approve:
            updates = self._close_revision(orders)
        updates.update(change_reason=False, requested_by=False, change_from=False, built_action=False,
                       change_log=[*(self.change_log or []), entry])
        return self._set_change(updates)

    def _close_revision(self, orders):
        """File the revision with what was built on it, and return the batch to engineering for the balance."""
        parts = orders.fabrication_part_id
        units = orders.filtered(lambda order: not order.fabrication_part_id)
        done = units.filtered(lambda order: order.state == 'done')
        active = (orders - done).filtered(lambda order: order.state != 'cancel')
        lots = self.env['stock.lot'].union(done._fabrication_lots())
        self.lot_records._copy_from(self, lots - self.lot_records.lot_id)
        active.with_context(_fabrication_cancel=_CANCEL).action_cancel()
        if any(order.state != 'cancel' for order in active):
            raise UserError(_('The original order must be cancelled before revision.'))
        self.revisions._append([dict(
            release_id=self.id, bom_id=self.bom_id.id, revision_id=self.revision_id.id, drawing=self.drawing,
            signature=self.signature, quantity=sum(done.mapped('qty_produced')), planned=self.batch_quantity,
            built_action=self.built_action,
            submitted_by=self.submitted_by.id, approved_by=self.approved_by.id, approved_on=self.approved_on,
            ended_on=fields.Datetime.now(), requested_by=self.requested_by.id, decided_by=self.env.uid,
            reason=self.change_reason, checked_by=self.checked_by.id, check_reference=self.check_reference,
            checked_lines=self.checked_lines, order_ids=[fields.Command.set(units.ids)], shortage_id=self.shortage_id.id,
            level_ids=[fields.Command.set(self.level_ids.ids)])])
        self._keep_requisition(self.shortage_id | parts.shortage_id)
        return dict(
            dict.fromkeys(EVIDENCE, False), state='draft', valid_from=False, valid_until=False,
            prior_orders=[fields.Command.link(order.id) for order in active],
            # Built units and sub-assemblies keep the batch's production group, and with it their hold, trace and cost.
            production_id=self.production_id.id if self._has_units() or any(self.parts.mapped('done')) else False,
            approved_by=False, approved_on=False, submitted_by=False, drawing=False, signature=False,
            check_reference=False, checked_by=False, checked_lines=False, check_log=self._logged_check(), shortage_id=False)

    def action_accept_change(self):
        return self._decide_change(True)

    def action_refuse_change(self):
        return self._decide_change(False)

    def _check_new_revision(self):
        """An earlier drawing and recipe cannot return as if nothing had changed. Units already built fix the product.

        Only the revision just closed may continue unchanged, and only for a different planned quantity.
        """
        same = self.revisions.filtered(lambda row: row.bom_id == self.bom_id and row.revision_id == self.revision_id)
        last = self.revisions.sorted('id')[-1:]
        resized = last in same and last.planned and self.demand_id.uom_id.compare(last.planned, self.batch_quantity)
        if self.bom_id in self.prior_orders.bom_id - self.revisions.bom_id or same and not resized:
            raise UserError(_('This drawing and bill of materials were already replaced. Change at least one of them.'))
        if self._has_units() and self.bom_id.product_id != self.production_id.product_id:
            raise UserError(_('Keep the product that the finished units already have.'))

    def _carry_time(self, order):
        """Hours spent on the cancelled balance stay a cost of the batch, at the rate of their own work centre.

        They sit on a cancelled operation of the new order. The native cost and labour entries include
        its hours, while planning, readiness and quantities ignore it.
        """
        for work in self.prior_orders.workorder_ids.filtered('time_ids'):
            times = work.time_ids
            carried = self.env['mrp.workorder'].with_context(skip_confirm=True).create(dict(
                name=work.name if work.fabrication_carried else _('%s (earlier revision)', work.name),
                fabrication_carried=True, production_id=order.id, workcenter_id=work.workcenter_id.id,
                sequence=0, state='cancel', cost_mode='actual', costs_hour=work.costs_hour or work.workcenter_id.costs_hour,
                qty_produced=order.product_qty, duration_expected=work.duration))
            times.write({'workorder_id': carried.id})


class CarriedWork(models.Model):
    _inherit = 'mrp.workorder'

    fabrication_carried = fields.Boolean(readonly=True, copy=False, string='Hours from an earlier revision')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any('fabrication_carried' in vals for vals in vals_list):
            raise AccessError(_('Release decisions are controlled by workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and 'fabrication_carried' in vals:
            raise AccessError(_('Release decisions are controlled by workflow.'))
        kept = self.filtered('fabrication_carried') if 'duration' in vals and _posting(self) else self.browse()
        if kept:
            # Completing an order clears the hours of its cancelled operations. These were really worked.
            super(CarriedWork, kept).write({name: value for name, value in vals.items() if name != 'duration'})
        return super(CarriedWork, self - kept).write(vals)


class RevisedInspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('result') == 'pass':
                batch = self.env['jakh.fabrication.release'].browse(vals.get('release_id')).exists()
                batch.check_access('read')
                wrong = batch.sudo().revisions.filtered(lambda row: row.built_action == 'replace')
                if vals.get('lot_id') in [lot.id for row in wrong for lot in row._workshop_orders()._fabrication_lots()]:
                    raise UserError(_('Engineering decided that these units must be replaced. Reject the lot.'))
        return super().create(vals_list)
