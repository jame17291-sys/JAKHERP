"""Replace a rejected or scrapped quantity once, against the same approved demand.

The batch keeps its quantity, its history and its rejected stock. A replacement adds one
separately authorised order to the batch's production group, with its own component check
and workshop evidence. It never scraps, credits, certifies or invoices anything.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.procurement import (
    form_action, lock_records, refuse_read_only, require_role,
)
from .access import _LINK, authorise
from .workshop import WORKSHOP


class Replacement(models.Model):
    _name = 'jakh.fabrication.replacement'
    _inherit = ['mail.thread', 'jakh.fabrication.workshop']
    _description = 'Replacement units'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    trade = fields.Selection(related='release_id.trade')
    bom_id = fields.Many2one('mrp.bom', compute='_order_bom', compute_sudo=True, string='Bill of materials')
    inspection_id = fields.Many2one('jakh.fabrication.inspection', check_company=True,
                                    ondelete='restrict', string='Rejection')
    scrap_id = fields.Many2one('jakh.fabrication.scrap', check_company=True, ondelete='restrict',
                               string='Scrapped good units')
    lot_id = fields.Many2one('stock.lot', compute='_source_lot', compute_sudo=True, string='Lost lot')
    quantity = fields.Float(readonly=True, required=True, digits=(16, 6), min_display_digits=2, string='Units to replace')
    cause = fields.Selection([('material', 'Material'), ('workmanship', 'Workmanship'),
                              ('drawing', 'Drawing or specification'), ('handling', 'Handling or storage'),
                              ('other', 'Other')], required=True, string='Cause')
    reason = fields.Char(required=True, string='Reason for replacement')
    state = fields.Selection([('requested', 'Awaiting approval'), ('approved', 'Approved'), ('refused', 'Refused')],
                             default='requested', readonly=True, required=True, tracking=True, string='Stage')
    decision_note = fields.Char(string='Decision note', tracking=True)
    decided_by = fields.Many2one('res.users', readonly=True, string='Decided by', tracking=True)
    production_id = fields.Many2one('mrp.production', readonly=True, check_company=True, copy=False,
                                    ondelete='restrict', string='Production order')
    shortage_id = fields.Many2one('jakh.purchase.request', readonly=True, check_company=True, copy=False,
                                  ondelete='restrict', string='Component requisition')
    check_reference = fields.Char(string='Component inspection')
    checked_by = fields.Many2one('res.users', readonly=True, string='Components checked by')
    checked_lines = fields.Json(readonly=True)
    output_lots = fields.Many2many('stock.lot', compute='_output', compute_sudo=True, string='Finished lots')
    cleared = fields.Float(compute='_output', compute_sudo=True, string='Released units')

    _one_active = models.UniqueIndex("(inspection_id) WHERE state != 'refused'",
                                     'This rejection already has a replacement.')
    _one_scrap = models.UniqueIndex("(scrap_id) WHERE state != 'refused' AND scrap_id IS NOT NULL",
                                    'These units already have a replacement.')
    _one_source = models.Constraint('CHECK(num_nonnulls(inspection_id, scrap_id, transfer_id) = 1)',
                                    'Choose one rejection, scrap record or shared lot.')

    @api.depends('production_id.bom_id', 'release_id.bom_id')
    def _order_bom(self):
        """A finished replacement keeps the revision it was made on."""
        for row in self:
            row.bom_id = row.production_id.bom_id or row.release_id.bom_id

    @api.depends('inspection_id', 'scrap_id', 'transfer_id')
    def _source_lot(self):
        for row in self:
            row.lot_id = row.inspection_id.lot_id or row.scrap_id.lot_id or row.transfer_id.lot_id

    @api.depends('lot_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('Replacement for %s', row.lot_id.name or '')

    @api.depends('production_id.production_group_id.production_ids.move_finished_ids.state',
                 'production_id.production_group_id.production_ids.move_finished_ids.move_line_ids.lot_id',
                 'release_id.inspections.result')
    def _output(self):
        for row in self:
            row.output_lots = self.env['stock.lot'].union(row._workshop_orders()._fabrication_lots())
            row.cleared = sum(row._decisions().filtered(lambda item: item.result == 'pass').mapped('quantity'))

    def _workshop_orders(self):
        self.ensure_one()
        return self.production_id.production_group_id.production_ids._standing().filtered(
            lambda order: order.fabrication_replacement_id == self)

    def _decisions(self):
        self.ensure_one()
        return self.release_id.inspections.filtered(lambda item: item.lot_id in self.output_lots)

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality', 'group_manager'])
        allowed = {'release_id', 'inspection_id', 'scrap_id', 'transfer_id', 'cause', 'reason'}
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + key in self.env.context for key in set(self._fields) - allowed):
                raise AccessError(_('Replacement decisions are controlled by workflow.'))
            rejection = self.env['jakh.fabrication.inspection'].browse(vals.get('inspection_id') or []).exists()
            scrap = self.env['jakh.fabrication.scrap'].browse(vals.get('scrap_id') or []).exists()
            given = self.env['jakh.fabrication.transfer'].browse(vals.get('transfer_id') or []).exists()
            source = rejection or scrap or given
            source.check_access('read')
            batch = given.source_id if given else source.release_id
            if (len(rejection) + len(scrap) + len(given) != 1 or not vals.get('cause') or not (vals.get('reason') or '').strip()
                    or vals.get('release_id', batch.id) != batch.id):
                raise UserError(_('Choose a rejected or scrapped lot and record the cause and reason.'))
            release = authorise(batch, ['group_quality', 'group_manager'])
            # Locks the batch, so two requests for one lot cannot both pass this point.
            release._check_stage(release._open_stage())
            if (rejection and rejection.result != 'reject'
                    or scrap and (scrap.state != 'posted' or scrap.kind != 'finished')
                    or given and (given.state != 'approved' or given.kind != 'units')):
                raise UserError(_('Choose a rejected or scrapped lot and record the cause and reason.'))
            if self.search_count([('inspection_id', '=', rejection.id), ('scrap_id', '=', scrap.id), ('transfer_id', '=', given.id),
                                  ('state', '!=', 'refused')], limit=1):
                raise UserError(_('These units already have a replacement.'))
            rows |= super().create(dict(vals, release_id=release.id, reason=vals['reason'].strip(),
                                        quantity=source.quantity))
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            allowed = set()
            if row.state == 'requested':
                require_role(self.env, ['group_manager'])
                allowed = {'decision_note'}
            elif row.state == 'approved' and row.release_id.state == row.release_id._open_stage():
                row._check_inspector()
                if not row.checked_by:
                    allowed = {'check_reference'}
                elif not row.cleared:
                    allowed = WORKSHOP | {'process_ref'}
            if set(vals) - allowed:
                raise AccessError(_('Replacement decisions are controlled by workflow.'))
        return super().write(vals)

    def _set_change(self, vals):
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Replacement decisions are controlled by workflow.'))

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
            raise UserError(_('This replacement has already been decided.'))
        if self.env.user in (self.create_uid, self.inspection_id.create_uid, self.scrap_id.create_uid):
            raise AccessError(_('A different manager must decide the replacement.'))

    def action_approve(self):
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        if self.production_id:
            return form_action(self.production_id)
        self._decide()
        release = self.release_id
        order = release._controlled_order(release.bom_id, self.quantity, fabrication_replacement_id=self.id)
        super().write(dict(state='approved', decided_by=self.env.uid, production_id=order.id))
        return form_action(order)

    def action_refuse(self):
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        self._decide()
        if not (self.decision_note or '').strip():
            raise UserError(_('Record why the replacement is refused.'))
        return super().write(dict(state='refused', decided_by=self.env.uid))

    def _check_open(self):
        self.ensure_one()
        self.release_id._check_stage(self.release_id._open_stage())
        lock_records(self, touch=True)
        if self.state != 'approved':
            raise UserError(_('Approve the replacement first.'))

    def action_shortage(self):
        batch = authorise(self, ['group_manager'])
        self._check_open()
        if not self.shortage_id or batch.shortage_id._jakh_may_buy_again():
            earlier = batch.shortage_id
            parts = batch.release_id._make_parts()
            orders = self.env['mrp.production'].union(part._workshop_orders() for part in parts) | batch._workshop_orders()
            request = self.release_id._requisition(orders, batch.production_id.name, required=not parts)
            if not request:
                return self.release_id.action_parts()
            super().write(dict(shortage_id=request.id))
            for part in parts:
                part._set_change(dict(shortage_id=request.id))
            batch.release_id._keep_requisition(earlier)
        return form_action(self.shortage_id)

    def action_check(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_open()
        self._check_inspector()
        if self.checked_by:
            return True
        lines = self.release_id._component_check(self, self._workshop_orders(), self.shortage_id)
        return super().write(dict(checked_by=self.env.uid, checked_lines=lines))


class ReplacedInspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    replacements = fields.One2many('jakh.fabrication.replacement', 'inspection_id', readonly=True,
                                   string='Replacements')


class ReplacedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    replacements = fields.One2many('jakh.fabrication.replacement', 'release_id', readonly=True, string='Replacements')
    to_replace = fields.Float(compute='_quantities', compute_sudo=True, string='Awaiting replacement')

    @api.depends('replacements.state', 'replacements.quantity')
    def _quantities(self):
        super()._quantities()
        for row in self:
            active = row.replacements.filtered(lambda item: item.state != 'refused')
            row.pending += sum(active.filtered(lambda item: item.state == 'approved').mapped('quantity'))
            row.to_replace = row.rejected - sum(active.mapped('quantity'))

    def _batch_decisions(self):
        return super()._batch_decisions().filtered(lambda item: item.lot_id not in self.replacements.output_lots)

    def _workshop_orders(self):
        self.ensure_one()
        return self.production_id.production_group_id.production_ids._standing().filtered(
            lambda order: not any(order[name] for name in order._fabrication_links())) - self.revisions.order_ids

    def _buckets(self):
        """Every approved quantity of the batch: finished units, then the orders that serve them."""
        return self._unit_buckets()

    def _unit_buckets(self):
        """The current revision, units built on earlier ones, then each approved replacement:
        (evidence holder, its orders, authorised quantity)."""
        self.ensure_one()
        rows = [(self, self._workshop_orders(), self.remaining)]
        rows += [(item, item._workshop_orders(), item.quantity) for item in self.revisions.sorted('id')]
        rows += [(item, item._workshop_orders(), item.quantity)
                 for item in self.replacements.filtered(lambda item: item.state == 'approved').sorted('id')]
        group = self.production_id.production_group_id.production_ids._standing().filtered(
            lambda order: not any(order[name] for name in order._fabrication_links() - {'fabrication_replacement_id'})
        ) - self.revisions.order_ids
        if group - self.env['mrp.production'].union(order for _holder, orders, _quantity in rows for order in orders):
            raise UserError(_('An order in this batch has no approved quantity.'))
        return rows

    def _to_replace(self):
        """The next loss without a live replacement, as defaults for the request."""
        waiting = self.inspections.filtered(lambda item: item.result == 'reject'
                                            and not item.replacements.filtered(lambda row: row.state != 'refused'))
        return waiting and dict(default_inspection_id=waiting[-1:].id)

    def action_replacement(self):
        self = authorise(self, ['group_quality', 'group_manager'])  # noqa: PLW0642
        self._check_stage(self._open_stage())
        waiting = self._to_replace()
        if waiting:
            return dict(type='ir.actions.act_window', res_model='jakh.fabrication.replacement', name=_('Replace units'),
                        views=[(False, 'form')], target='new', context=dict(waiting, default_release_id=self.id))
        active = self.replacements.filtered(lambda row: row.state != 'refused')
        if not active:
            raise UserError(_('No rejected or scrapped lot needs a replacement.'))
        return form_action(active[:1])


class ReplacementOrder(models.Model):
    _inherit = 'mrp.production'

    fabrication_replacement_id = fields.Many2one(
        'jakh.fabrication.replacement', readonly=True, copy=False, index=True, check_company=True,
        ondelete='restrict', string='Replacement')

    def _fabrication_links(self):
        """Fields that tie an order to its own approved quantity in a batch. Only this addon sets them."""
        return {'fabrication_replacement_id'}

    def _fabrication_output(self):
        """Posted finished lines of the ordered product, without by-products."""
        return self.move_finished_ids.filtered(
            lambda move: move.state == 'done' and move.product_id == move.production_id.product_id
        ).move_line_ids.filtered(lambda line: line.quantity > 0)

    def _controlled_groups(self, group_ids):
        # Denial only. A production user may not see the batch that controls the group.
        group_ids = [key for key in group_ids if key]
        if not group_ids:
            return set()
        self.env['jakh.fabrication.release'].flush_model(['production_id'])
        self.env['mrp.production'].flush_model(['production_group_id'])
        self.env.cr.execute(SQL("""
            SELECT DISTINCT root.production_group_id
              FROM jakh_fabrication_release r JOIN mrp_production root ON root.id=r.production_id
             WHERE root.production_group_id=ANY(%s)
        """, group_ids))
        return {row[0] for row in self.env.cr.fetchall()}

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_link') is not _LINK:
            links = self._fabrication_links()
            if any('default_' + name in self.env.context or any(vals.get(name) for vals in vals_list) for name in links):
                raise AccessError(_('Replacement decisions are controlled by workflow.'))
            default = self.env.context.get('default_production_group_id')
            if self._controlled_groups([vals.get('production_group_id', default) for vals in vals_list]):
                raise UserError(_('An order in this batch has no approved quantity.'))
        return super().create(vals_list)

    def write(self, vals):
        if self._fabrication_links() & set(vals):
            raise AccessError(_('Replacement decisions are controlled by workflow.'))
        if 'production_group_id' in vals:
            moving = self.filtered(lambda order: order.production_group_id.id != vals['production_group_id'])
            if moving and self._controlled_groups([*moving.production_group_id.ids, vals['production_group_id']]):
                raise UserError(_('Keep this order in its fabrication batch.'))
        return super().write(vals)

    def _get_backorder_mo_vals(self):
        return dict(super()._get_backorder_mo_vals(), **{name: self[name].id for name in self._fabrication_links()})

    def _split_productions(self, amounts=False, cancel_remaining_qty=False, set_consumed_qty=False):
        # Only the native split may add an order to a controlled group. It divides an approved quantity.
        linked = self.with_context(_fabrication_link=_LINK)
        orders = super(ReplacementOrder, linked)._split_productions(
            amounts=amounts, cancel_remaining_qty=cancel_remaining_qty, set_consumed_qty=set_consumed_qty)
        return self.browse(orders.ids)

    def _check_replacement_lot(self):
        """A replacement never adds to a lot that already has history. It could inherit a decision."""
        for order in self.filtered('fabrication_replacement_id'):
            lots = (order.lot_producing_ids | order.move_finished_ids.filtered(
                lambda move: move.product_id == order.product_id).move_line_ids.lot_id)
            self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'state'])
            self.env['stock.move'].flush_model(['production_id'])
            self.flush_model(['fabrication_replacement_id'])
            self.env.cr.execute(SQL("""
                SELECT 1 FROM stock_move_line line
                  JOIN stock_move move ON move.id=line.move_id
                  LEFT JOIN mrp_production source ON source.id=move.production_id
                 WHERE line.lot_id=ANY(%s) AND line.state='done'
                   AND source.fabrication_replacement_id IS DISTINCT FROM %s LIMIT 1
            """, lots.ids, order.fabrication_replacement_id.id))
            if not lots or self.env.cr.fetchone():
                raise UserError(_('Use a new output lot for replacement units.'))
