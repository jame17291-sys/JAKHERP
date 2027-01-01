"""Use stock that another batch made or bought, with two people and without a second ledger.

Finished units: a batch still in engineering can take released units of the same recipe and size from another
batch. It then makes fewer. The batch that gives them owes itself a replacement. The cost follows the units: the
project that installs them pays, at the site issue, like for any other unit.

Components: what a batch bought is kept for that batch while it still needs it. Another batch reserves only what
is left over, unless a manager agrees to lend it. The batch that lends can buy the quantity again.
"""
import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import authorise, require_fabrication

REQUESTERS = ['group_manager', 'group_production']
SIZE = ('trade', 'specification', 'depth_mm', 'width_mm', 'height_mm', 'mass_kg')


class Transfer(models.Model):
    _name = 'jakh.fabrication.transfer'
    _inherit = ['mail.thread']
    _description = 'Stock shared between batches'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Batch that needs it')
    source_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict',
                                index=True, string='Batch that gives it')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    source_project_id = fields.Many2one(related='source_id.project_id', string='From project')
    kind = fields.Selection([('units', 'Finished units'), ('component', 'Components')], required=True, default='component',
                            string='What is shared')
    product_id = fields.Many2one('product.product', required=True, check_company=True, ondelete='restrict', string='Product')
    lot_id = fields.Many2one('stock.lot', check_company=True, ondelete='restrict', string='Lot')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, string='Quantity')
    reason = fields.Char(required=True, string='Reason')
    state = fields.Selection([('requested', 'Awaiting approval'), ('approved', 'Shared'), ('returned', 'Given back'),
                              ('refused', 'Refused')], default='requested', required=True, readonly=True, tracking=True, string='Stage')
    decision_note = fields.Char(tracking=True, string='Decision note')
    decided_by = fields.Many2one('res.users', readonly=True, tracking=True, string='Decided by')
    check_reference = fields.Char(string='Receiving inspection', tracking=True)
    checked_by = fields.Many2one('res.users', readonly=True, tracking=True, string='Suitability checked by')
    shortage_id = fields.Many2one('jakh.purchase.request', readonly=True, check_company=True, copy=False,
                                  ondelete='restrict', string='Component requisition')
    replacements = fields.One2many('jakh.fabrication.replacement', 'transfer_id', readonly=True, string='Replacements')
    choice_products = fields.Many2many('product.product', compute='_choices', compute_sudo=True, string='Products to choose from')
    choice_lots = fields.Many2many('stock.lot', compute='_choices', compute_sudo=True, string='Lots to choose from')
    choice_sources = fields.Many2many('jakh.fabrication.release', compute='_choices', compute_sudo=True, string='Batches to choose from')
    _two_batches = models.Constraint('CHECK(release_id != source_id)', 'Choose another batch.')
    _positive = models.Constraint('CHECK(quantity > 0)', 'Enter a quantity above zero.')

    @api.depends('kind', 'product_id', 'quantity')
    def _compute_display_name(self):
        for row in self:
            row.display_name = '%s × %s' % (row.product_id.uom_id.round(row.quantity) if row.product_id else 0, row.product_id.display_name or '')

    @api.depends('release_id', 'kind', 'product_id')
    def _choices(self):
        """Only batches this person can open are offered."""
        releases = self.env['jakh.fabrication.release'].with_user(self.env.user.id).sudo(False)
        for row in self:
            batch, lots, products, sources = row.release_id, self.env['stock.lot'], self.env['product.product'], releases.browse()
            others = releases.search([('id', '!=', batch.id), ('company_id', '=', batch.company_id.id),
                                      ('state', 'in', ('work', 'released'))]) if batch else sources
            if row.kind == 'units':
                products = batch.bom_id.product_id
                for other in others.filtered(lambda other: other.state == 'released' and not other.recalled):
                    source = other.sudo()
                    if source.bom_id.product_id == products:
                        found = source.output_lots.filtered(lambda lot, source=source: products.uom_id.compare(source._lot_free(lot), 0) > 0)
                        lots |= found
                        sources |= other if found else sources
            else:
                products = batch.orders.move_raw_ids.filtered(
                    lambda move: move.state not in ('done', 'cancel') and not move.bom_line_id.fabrication_bom_id).product_id
                sources = others.filtered(lambda other: row.product_id and row.product_id.uom_id.compare(
                    other.sudo()._component_right(row.product_id), 0) > 0)
            row.choice_products, row.choice_lots, row.choice_sources = products, lots, sources

    @api.onchange('kind', 'lot_id')
    def _fill_from_lot(self):
        for row in self:
            if row.kind == 'units' and row.release_id:
                row.product_id = row.release_id.sudo().bom_id.product_id
                source = row.lot_id._made_in()
                row.source_id = source if source in row.choice_sources._origin else False
                if row.lot_id and row.source_id:
                    row.quantity = min(source.sudo()._lot_free(row.lot_id), max(0, row.release_id.sudo().remaining))
            elif row.kind == 'component':
                row.lot_id = False

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, REQUESTERS)
        allowed = {'release_id', 'source_id', 'kind', 'product_id', 'lot_id', 'quantity', 'reason'}
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Shared stock is controlled by workflow.'))
            releases = self.env['jakh.fabrication.release']
            batch = authorise(releases.browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), REQUESTERS, 'read')
            lot = self.env['stock.lot'].sudo().browse(vals.get('lot_id') or []).exists()
            kind = vals.get('kind') or self.env.context.get('default_kind') or 'component'
            # Found with the workflow's rights, then opened with the caller's own.
            source = releases.browse(lot._made_in().ids if kind == 'units' else vals.get('source_id') or []).exists()
            if not source or vals.get('source_id') and vals['source_id'] != source.id:
                raise UserError(_('Choose the batch and the stock to share.'))
            source = authorise(source, REQUESTERS, 'read')
            quantity = vals.get('quantity')
            if source == batch or not (isinstance(quantity, (int, float)) and math.isfinite(quantity) and quantity > 0):
                raise UserError(_('Choose the batch and the stock to share.'))
            if not (vals.get('reason') or '').strip():
                raise UserError(_('Record why this stock is shared.'))
            product = lot.product_id if kind == 'units' else self.env['product.product'].sudo().browse(vals.get('product_id') or []).exists()
            row = self.browse(super().create(dict(
                release_id=batch.id, source_id=source.id, kind=kind, product_id=product.id, lot_id=lot.id,
                quantity=quantity, reason=vals['reason'].strip())).ids)
            row.sudo()._check()
            rows |= row
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            if row.state == 'requested':
                require_fabrication(self.env, ['group_manager'])
                allowed = {'decision_note'}
            elif row.state == 'approved' and row.kind == 'units' and not row.checked_by:
                require_fabrication(self.env, ['group_quality'])
                allowed = {'check_reference'}
            else:
                allowed = set()
            if set(vals) - allowed:
                raise AccessError(_('Shared stock is controlled by workflow.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Shared stock is controlled by workflow.'))

    def _set(self, vals):
        return super().write(vals)

    def _check(self):
        """Lock both batches in one order, then test what each of them has and needs."""
        batch, source, product = self.release_id, self.source_id, self.product_id
        lock_records((batch | source).sorted('id'), touch=True)
        batch._check_stage('draft' if self.kind == 'units' else 'work')
        batch.project_id._jakh_assert_open()
        source.project_id._jakh_assert_open()
        unit = product.uom_id
        if source.company_id != batch.company_id or source.recalled or unit.compare(self.quantity, 0) <= 0:
            raise UserError(_('Choose the batch and the stock to share.'))
        if self.kind == 'units':
            batch._check_received(self)
            if source.state != 'released' or not source._passed(self.lot_id):
                raise UserError(_('Only units that passed inspection in a released batch can be shared.'))
            free = source._lot_free(self.lot_id, but=self)
            if unit.compare(self.quantity, free) > 0:
                raise UserError(_('Only %(free)s %(unit)s of this lot is free.', free=unit.round(max(0, free)), unit=unit.name))
            others = batch.transfers_in.filtered(lambda row: row.state == 'requested' and row.kind == 'units') - self
            if unit.compare(self.quantity + sum(others.mapped('quantity')), batch.remaining) > 0:
                raise UserError(_('This batch does not need that many units.'))
            return
        need, reserved = batch._component_need(product)
        lacking = need - max(reserved, batch._component_right(product))
        if unit.compare(self.quantity, lacking) > 0:
            raise UserError(_('This batch lacks only %(left)s %(unit)s of %(product)s.', left=unit.round(max(0, lacking)),
                              unit=unit.name, product=product.display_name))
        right = min(source._component_right(product), source._component_stock(product)[0])
        if unit.compare(self.quantity, right) > 0:
            raise UserError(_('%(batch)s holds only %(left)s %(unit)s that it bought and has not used.',
                              batch=source.display_name, left=unit.round(max(0, right)), unit=unit.name))

    def _decide(self):
        lock_records((self.release_id | self.source_id).sorted('id'), touch=True)
        lock_records(self, touch=True)
        if self.state != 'requested':
            raise UserError(_('This request has already been decided.'))
        if self.env.user == self.create_uid:
            raise AccessError(_('A different manager must decide.'))

    def action_approve(self):
        self.source_id.check_access('read')
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        if self.state == 'approved':
            return True
        self._decide()
        self._check()
        if self.kind == 'component':
            self.source_id._release_components(self.product_id, self.quantity)
        self._set(dict(state='approved', decided_by=self.env.uid))
        self._refresh()
        return True

    def action_refuse(self):
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        self._decide()
        if not (self.decision_note or '').strip():
            raise UserError(_('Record why the request is refused.'))
        return self._set(dict(state='refused', decided_by=self.env.uid))

    def action_check(self):
        """An independent inspector confirms that the units suit the project that receives them."""
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        lock_records((self.release_id | self.source_id).sorted('id'), touch=True)
        lock_records(self, touch=True)
        if self.checked_by:
            return True
        if self.env.user in self.release_id._engineers() | self.create_uid | self.decided_by:
            raise AccessError(_('An independent inspector is required.'))
        if self.state != 'approved' or self.kind != 'units' or not (self.check_reference or '').strip():
            raise UserError(_('Record the receiving inspection of the shared units.'))
        self._set(dict(checked_by=self.env.uid))
        self._refresh()
        return True

    def action_return(self):
        """Give units back before they leave for site. A batch in production then makes them itself."""
        self = authorise(self, ['group_manager'])  # noqa: PLW0642
        batch, source = self.release_id, self.source_id
        lock_records((batch | source).sorted('id'), touch=True)
        lock_records(self, touch=True)
        if self.state != 'approved' or self.kind != 'units' or batch.state not in ('draft', 'work'):
            raise UserError(_('Only shared units that are not released to site yet can be given back.'))
        if self.replacements.filtered(lambda row: row.state != 'refused'):
            raise UserError(_('The other batch already replaces these units.'))
        self._set(dict(state='returned'))
        self._refresh()
        if batch.state == 'work':
            batch._check_stage('work')
            order = batch._controlled_order(batch.bom_id, self.quantity)
            batch._set_change(dict(production_id=batch.production_id.id or order.id, checked_by=False, checked_lines=False,
                                   check_reference=False, check_log=batch._logged_check()))
        return True

    def action_shortage(self):
        """Buy the lent quantity again for the batch that gave it."""
        row = authorise(self, ['group_manager'], 'read')
        refuse_read_only(self.env)
        source = row.source_id
        lock_records(source, touch=True)
        earlier = row.shortage_id
        if earlier and not earlier._jakh_may_buy_again():
            return form_action(self.env['jakh.purchase.request'].browse(earlier.id))
        if row.state != 'approved' or row.kind != 'component' or source.state != source._open_stage():
            raise UserError(_('Only components that were lent can be bought again.'))
        batch = self.env['jakh.fabrication.release'].browse(source.id)
        request = batch._requisition(source.orders, source.production_id.name, limits={
            row.product_id: (row.quantity, source._outstanding_components(row.product_id))})
        row._set(dict(shortage_id=request.id))
        source._keep_requisition(earlier)
        return form_action(request)

    def _refresh(self):
        self.flush_recordset()
        batches = self.release_id | self.source_id
        batches.invalidate_recordset(['transfers_in', 'transfers_out'])
        batches.modified(['transfers_in', 'transfers_out'])


class SharingRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    transfers_in = fields.One2many('jakh.fabrication.transfer', 'release_id', readonly=True, string='Stock from other batches')
    transfers_out = fields.One2many('jakh.fabrication.transfer', 'source_id', readonly=True, string='Stock given to other batches')
    received_units = fields.Float(compute='_shared', compute_sudo=True, digits=(16, 6), min_display_digits=2,
                                  string='Units from other batches')
    own_cleared = fields.Float(compute='_quantities', compute_sudo=True, string='Released units made here')
    given_units = fields.Float(compute='_shared', compute_sudo=True, digits=(16, 6), min_display_digits=2,
                               string='Units given to other batches')

    @api.depends('transfers_in.state', 'transfers_out.state')
    def _shared(self):
        for row in self:
            row.received_units = sum(row._received().mapped('quantity'))
            row.given_units = sum(row._given().mapped('quantity'))

    def _received(self):
        return self.transfers_in.filtered(lambda row: row.kind == 'units' and row.state == 'approved')

    def _given(self):
        return self.transfers_out.filtered(lambda row: row.kind == 'units' and row.state == 'approved')

    @api.depends('transfers_in.state')
    def _remaining(self):
        super()._remaining()
        for row in self:
            row.remaining -= sum(row._received().mapped('quantity'))

    @api.depends('transfers_in.state', 'transfers_in.checked_by', 'transfers_out.state', 'replacements.transfer_id')
    def _quantities(self):
        super()._quantities()
        for row in self:
            row.own_cleared = row.cleared
            if row.state != 'released' or row._batch_decisions():
                # A batch released as a whole already counts every unit.
                checked = sum(row._received().filtered('checked_by').mapped('quantity'))
                row.cleared += checked
                row.pending -= checked
            given = sum(row._given().mapped('quantity'))
            row.cleared -= given
            row.to_replace += given

    def _to_replace(self):
        waiting = self._given().filtered(lambda item: not item.replacements.filtered(lambda row: row.state != 'refused'))
        return super()._to_replace() or (waiting and dict(
            default_transfer_id=waiting[-1:].id, default_cause='other',
            default_reason=_('Given to %s', waiting[-1:].release_id.display_name)))

    def _requisitions(self):
        return super()._requisitions() | self.transfers_out.shortage_id

    # Finished units.
    def _passed(self, lot):
        self.ensure_one()
        judged = self.inspections.filtered(lambda item: item.lot_id == lot and item.result in ('pass', 'reject'))
        return lot in self.output_lots and not self.recalled and (
            judged.result == 'pass' if judged else self.state == 'released' and lot not in self.replacements.output_lots)

    def _lot_balance(self, lot):
        """Units of one lot that belong to this batch and are not on site or scrapped."""
        self.ensure_one()
        unit = lot.product_id.uom_id
        total = self._made_orders()._fabrication_lots().get(lot, 0)
        total += sum(self._received().filtered(lambda row: row.lot_id == lot).mapped('quantity'))
        total -= sum(self._given().filtered(lambda row: row.lot_id == lot).mapped('quantity'))
        lines = self.env['stock.move.line'].search([
            ('lot_id', '=', lot.id), ('state', '=', 'done'), ('move_id.jakh_material_request_id', 'in', self.issues.ids)])
        total -= sum(-line.quantity_product_uom if line.move_id.jakh_material_return_id else line.quantity_product_uom for line in lines)
        total -= sum(self.scraps.filtered(lambda row: row.state == 'posted' and row.lot_id == lot).mapped('quantity'))
        return unit.round(total)

    def _lot_free(self, lot, but=False):
        """Of those, the units still in the workshop and not promised to anybody."""
        batch = self.sudo()
        if not batch._passed(lot):
            return 0
        waiting = batch.transfers_out.filtered(lambda row: row.state == 'requested' and row.lot_id == lot) - (but or batch.transfers_out.browse())
        stock = batch.env['jakh.fabrication.scrap']._free(batch, lot.product_id, lot, batch._workshop_place())
        return min(stock, batch._lot_balance(lot)) - sum(waiting.mapped('quantity'))

    def _workshop_place(self):
        return (self.production_id or self.transfers_in.source_id.production_id[:1]).location_dest_id

    def _site_lots(self):
        """Every lot this batch may send to site: its own, and checked units of other batches."""
        self.ensure_one()
        own = self.production_id.production_group_id.production_ids.move_finished_ids.move_line_ids.lot_id
        return own | self._received().filtered('checked_by').lot_id

    def _check_received(self, transfers):
        """Units of another batch fit only when recipe and size are the same."""
        for row in transfers:
            origins = row.source_id._origins(row.lot_id)
            order = row.source_id._made_orders().filtered(lambda order, origins=origins: origins & order._fabrication_output().lot_id)[:1]
            if order.bom_id != self.bom_id or any(row.source_id[name] != self[name] for name in SIZE):
                raise UserError(_('%s was made to another bill of materials or size.', row.lot_id.name))

    def _check_batch(self):
        result = super()._check_batch()
        batch = self.sudo()
        batch.invalidate_recordset(['remaining'])
        if batch.transfers_in and batch.demand_id.uom_id.compare(batch.remaining, 0) < 0:
            raise UserError(_('This batch already has more units from other batches than it needs.'))
        return result

    def action_submit(self):
        batch = authorise(self, REQUESTERS)
        batch._check_received(batch._received())
        if batch.transfers_in.filtered(lambda row: row.state == 'requested'):
            raise UserError(_('Decide the open request for shared stock first.'))
        return super().action_submit()

    def action_release(self):
        batch = authorise(self, ['group_quality'])
        if batch._received().filtered(lambda row: not row.checked_by):
            raise UserError(_('Record the receiving inspection of the shared units.'))
        if batch._received() and not (batch.evidence or '').strip():
            raise UserError(_('Complete the approved quantity and record inspection evidence.'))
        return super().action_release()

    def _controlled_order(self, bom, quantity, prepare=None, **links):
        order = super()._controlled_order(bom, quantity, prepare=prepare, **links)
        if not self.production_id:
            # A batch that took all its units from others has no order until it makes one.
            self._set_change(dict(production_id=order.id))
        return order

    # Components.
    def _component_need(self, product):
        """(still needed by open orders, already reserved for them)"""
        moves = self.orders.move_raw_ids.filtered(lambda move: move.product_id == product and move.state not in ('done', 'cancel'))
        need = sum(move.uom_id._compute_quantity(move.product_uom_qty, product.uom_id, round=False) for move in moves)
        return need, sum(moves.move_line_ids.mapped('quantity_product_uom'))

    def _component_right(self, product):
        """Bought, made or borrowed for this batch, and not used yet."""
        self.ensure_one()
        lines = self._requisitions().purchase_order_id.order_line.filtered(
            lambda line: line.product_id == product and line.jakh_request_line_id)
        total = sum(line.uom_id._compute_quantity(line.qty_received, product.uom_id, round=False) for line in lines)
        done = self.orders._standing()
        parts = done.filtered(lambda order: order.fabrication_part_id and order.product_id == product)
        total += sum(parts._fabrication_output().mapped('quantity_product_uom'))
        used = done.move_raw_ids.filtered(lambda move: move.product_id == product and move.state == 'done')
        total -= sum(used.move_line_ids.mapped('quantity_product_uom'))
        total -= sum(self.scraps.filtered(lambda row: row.state == 'posted' and row.kind == 'component'
                                          and row.product_id == product).mapped('quantity'))
        for rows, sign in ((self.transfers_in, 1), (self.transfers_out, -1)):
            total += sign * sum(rows.filtered(lambda row: row.kind == 'component' and row.state == 'approved'
                                              and row.product_id == product).mapped('quantity'))
        return total

    def _component_stock(self, product, location=None):
        """(on hand, not reserved) in the workshop's component location."""
        location = location or self.production_id.location_src_id
        quants = self.env['stock.quant'].search([
            ('product_id', '=', product.id), ('company_id', '=', location.company_id.id), ('owner_id', '=', False),
            ('location_id', 'child_of', location.id)])
        total = sum(quants.mapped('quantity'))
        return total, total - sum(quants.mapped('reserved_quantity'))

    def _kept_for_others(self, product, company=None):
        """What other batches bought, still need and have not reserved. An order outside any batch asks for no batch."""
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT DISTINCT batch.id FROM jakh_fabrication_release batch
              JOIN mrp_production root ON root.id = batch.production_id
              JOIN mrp_production made ON made.production_group_id = root.production_group_id
              JOIN stock_move raw ON raw.raw_material_production_id = made.id
             WHERE batch.id != %s AND batch.company_id = %s AND batch.state IN ('work', 'released', 'change')
               AND raw.product_id = %s AND raw.state NOT IN ('done', 'cancel')""", [self.id or 0, (company or self.company_id).id, product.id])
        kept = 0
        for other in self.sudo().browse([row[0] for row in self.env.cr.fetchall()]):
            need, reserved = other._component_need(product)
            kept += max(0, min(need, other._component_right(product)) - reserved)
        return kept

    def _release_components(self, product, quantity):
        """Free reserved stock of the batch that lends. Its component inspection is then repeated."""
        _hand, free = self._component_stock(product)
        if product.uom_id.compare(free - self._kept_for_others(product), quantity) >= 0:
            return
        moves = self.orders.move_raw_ids.filtered(lambda move: move.product_id == product and move.state not in ('done', 'cancel'))
        if any(moves.mapped('picked')) or any(moves.raw_material_production_id.mapped('qty_producing')):
            raise UserError(_('%s already entered this material as used.', self.display_name))
        moves._do_unreserve()
        self._repeat_component_check(product)

    def _component_check(self, holder, orders, requests):
        """Reservations made by hand must respect what other batches bought too."""
        lines = super()._component_check(holder, orders, requests)
        for product in orders.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')).product_id:
            _need, reserved = self._component_need(product)
            if product.uom_id.compare(reserved, max(0, self._component_right(product))) > 0:
                kept, (_hand, free) = self._kept_for_others(product), self._component_stock(product)
                if product.uom_id.compare(free, kept) < 0:
                    raise UserError(_('Part of %s was bought for another batch. Ask to share it first.', product.display_name))
        return lines

    def action_share(self):
        batch = authorise(self, REQUESTERS, 'read')
        if batch.state not in ('draft', 'work'):
            raise UserError(_('Check the release stage and approved BOM revision.'))
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.transfer', name=_('Use stock of another batch'),
                    views=[(False, 'form')], target='new',
                    context=dict(default_release_id=self.id, default_kind='units' if batch.state == 'draft' else 'component'))


class SharedLot(models.Model):
    _inherit = 'stock.lot'

    def _made_in(self):
        """The batch that made this lot. The caller checks access to it."""
        releases = self.env['jakh.fabrication.release']
        if not self:
            return releases
        orders = self.env['stock.move.line'].sudo().search([
            ('lot_id', 'in', self.ids), ('state', '=', 'done'), ('move_id.production_id', '!=', False)]).move_id.production_id
        return orders._fabrication_releases()[:1]


class SharedScrap(models.Model):
    _inherit = 'jakh.fabrication.scrap'

    @api.model
    def _free(self, batch, product, lot, location, but=False):
        free = super()._free(batch, product, lot, location, but=but)
        if lot and (lot in batch._received().lot_id or lot in batch._given().lot_id):
            waiting = batch.scraps.filtered(lambda row: row.state == 'requested' and row.lot_id == lot and row.id != but)
            free = min(free, batch._lot_balance(lot) - sum(waiting.mapped('quantity')))
        return free


class SharedReplacement(models.Model):
    _inherit = 'jakh.fabrication.replacement'

    transfer_id = fields.Many2one('jakh.fabrication.transfer', check_company=True, ondelete='restrict', string='Units given away')
    _one_transfer = models.UniqueIndex("(transfer_id) WHERE state != 'refused' AND transfer_id IS NOT NULL",
                                       'These units already have a replacement.')


class SharedMove(models.Model):
    _inherit = 'stock.move'

    def _update_reserved_quantity_vals(self, need, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        """Reserve for a batch only what is its own: its units for site, and components nobody else bought."""
        order = self.sudo().raw_material_production_id
        if order and self.product_id != order.product_id:
            # The first order of a batch reserves before the batch is linked to it. It may take only free stock.
            batch = order._fabrication_releases().sudo()[:1]
            kept = batch._kept_for_others(self.product_id, order.company_id)
            if kept:
                need = min(need, max(0, batch._component_stock(self.product_id, order.location_src_id)[1] - kept))
        elif not order and not lot_id and self._fabrication_site() and not self.sudo().jakh_material_return_id:
            batch = self.env['jakh.fabrication.release'].sudo().search([('issues', 'in', self.sudo().jakh_material_request_id.ids)], limit=1)
            values, taken = [], 0
            for lot, left in batch._site_balances(self):
                if self.product_id.uom_id.compare(need, taken) <= 0:
                    break
                more, got = super()._update_reserved_quantity_vals(
                    min(need - taken, left), location_id, lot, package_id, owner_id, strict=False)
                values, taken = values + more, taken + got
            return values, taken
        return super()._update_reserved_quantity_vals(need, location_id, lot_id, package_id, owner_id, strict)


class SiteRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    def _site_balances(self, move):
        """(lot, units of this batch that no other site issue has reserved), oldest lot first."""
        lines = self.issues.picking_ids.move_ids.filtered(
            lambda row: row != move and row.state not in ('done', 'cancel') and not row.jakh_material_return_id).move_line_ids
        for lot in self._site_lots().filtered(lambda lot: lot.product_id == move.product_id).sorted('id'):
            left = self._lot_balance(lot) - sum((lines | move.move_line_ids).filtered(
                lambda line, lot=lot: line.lot_id == lot).mapped('quantity_product_uom'))
            if lot.product_id.uom_id.compare(left, 0) > 0:
                yield lot, left

    def _check_site_quantities(self, moves):
        """No batch sends more of a shared lot to site than belongs to it."""
        lines = moves.move_line_ids.filtered(lambda line: line.quantity > 0)
        shared = (self._received() | self._given()).lot_id
        for lot in lines.lot_id & shared:
            leaving = sum(lines.filtered(lambda line, lot=lot: line.lot_id == lot).mapped('quantity_product_uom'))
            left = self._lot_balance(lot)
            if lot.product_id.uom_id.compare(leaving, left) > 0:
                raise UserError(_('Only %(left)s of lot %(lot)s belongs to this batch. The rest was given to another project.',
                                  left=lot.product_id.uom_id.round(max(0, left)), lot=lot.name))
