"""Goods at a subcontractor, for galvanising, glazing or machining. They stay the company's own stock and value.

Units and components move to a location of that subcontractor and back, with a delivery note each way. What was
sent equals what came back, what was scrapped and what is still there. A loss is a scrap record, so a second
person and Finance decide it. The work itself is bought and paid through the ERP's own purchase orders.
"""
import math
from odoo import _, Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import authorise

SENDERS = ['group_storekeeper', 'group_manager', 'group_production']


class _CustodyPass:
    """In-process permission for lots without a decision to travel to a subcontractor and back."""
    __slots__ = ('lots',)

    def __init__(self, lots):
        self.lots = frozenset(lots.ids)


def _pass(env):
    token = env.context.get('_fabrication_custody')
    return token if isinstance(token, _CustodyPass) else None


class Custody(models.Model):
    _name = 'jakh.fabrication.custody'
    _inherit = ['mail.thread']
    _description = 'Work at a subcontractor'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.demand_id.project_id', store=True, string='Project')
    partner_id = fields.Many2one('res.partner', required=True, ondelete='restrict', string='Subcontractor')
    work = fields.Char(required=True, string='Work to do')
    kind = fields.Selection([('units', 'Finished units'), ('component', 'Components')], required=True, default='units', string='What is sent')
    product_id = fields.Many2one('product.product', required=True, check_company=True, ondelete='restrict', string='Product')
    lot_id = fields.Many2one('stock.lot', check_company=True, ondelete='restrict', string='Lot')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, string='Quantity')
    due_on = fields.Date(required=True, string='Due back')
    reference = fields.Char(string='Delivery note out')
    order_id = fields.Many2one('purchase.order', check_company=True, ondelete='restrict', string='Service order')
    state = fields.Selection([('draft', 'Draft'), ('out', 'At the subcontractor'), ('back', 'Completed'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, readonly=True, tracking=True, string='Stage')
    location_id = fields.Many2one('stock.location', readonly=True, check_company=True, ondelete='restrict', string='Held at')
    sent_by = fields.Many2one('res.users', readonly=True, string='Sent by')
    sent_on = fields.Datetime(readonly=True, string='Sent on')
    picking_id = fields.Many2one('stock.picking', readonly=True, copy=False, check_company=True, ondelete='restrict',
                                 groups='stock.group_stock_user', string='Transfer out')
    receipt_ids = fields.One2many('jakh.fabrication.custody.receipt', 'custody_id', readonly=True, string='Returned')
    scrap_ids = fields.One2many('jakh.fabrication.scrap', 'custody_id', readonly=True, string='Lost or damaged')
    returned = fields.Float(compute='_balance', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Returned quantity')
    lost = fields.Float(compute='_balance', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Scrapped quantity')
    away = fields.Float(compute='_balance', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Still there')
    overdue = fields.Boolean(compute='_balance', compute_sudo=True, search='_search_overdue', string='Overdue')
    back_quantity = fields.Float(digits=(16, 6), min_display_digits=2, string='Quantity coming back')
    back_reference = fields.Char(string='Delivery note back')
    choice_products = fields.Many2many('product.product', compute='_choices', compute_sudo=True, string='Products to choose from')
    choice_lots = fields.Many2many('stock.lot', compute='_choices', compute_sudo=True, string='Lots to choose from')

    _positive = models.Constraint('CHECK(quantity > 0)', 'Enter a quantity above zero.')

    @api.depends('partner_id', 'lot_id', 'product_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('%(goods)s at %(partner)s', goods=row.lot_id.name or row.product_id.display_name or '',
                                 partner=row.partner_id.display_name or '')

    @api.depends('quantity', 'state', 'due_on', 'receipt_ids.quantity', 'scrap_ids.state', 'scrap_ids.quantity')
    def _balance(self):
        for row in self:
            today = fields.Date.context_today(row.with_context(tz=row.company_id.tz or 'UTC'))
            row.returned = sum(row.receipt_ids.mapped('quantity'))
            row.lost = sum(row.scrap_ids.filtered(lambda item: item.state == 'posted').mapped('quantity'))
            row.away = row.quantity - row.returned - row.lost if row.state in ('out', 'back') else 0
            row.overdue = bool(row.state == 'out' and row.due_on and row.due_on < today)

    def _search_overdue(self, operator, value):
        if operator not in ('=', 'in') or not all(value if operator == 'in' else [value]):
            return NotImplemented
        return [('state', '=', 'out'), ('due_on', '<', fields.Date.context_today(self))]

    @api.depends('release_id', 'kind', 'product_id')
    def _choices(self):
        """Units of the batch, or the components reserved for it."""
        for row in self:
            batch = row.release_id
            if row.kind == 'component':
                lines = batch._reserved_components()
                row.choice_products = lines.product_id
                row.choice_lots = lines.filtered(lambda line, row=row: not row.product_id or line.product_id == row.product_id).lot_id
            else:
                row.choice_products = batch.bom_id.product_id
                row.choice_lots = (batch.output_lots | batch._received().lot_id) - batch.inspections.filtered(
                    lambda item: item.result == 'reject').lot_id

    @api.onchange('kind', 'lot_id', 'product_id')
    def _fill(self):
        for row in self:
            batch = row.release_id.sudo()
            if row.kind == 'units':
                row.product_id = batch.bom_id.product_id
            elif row.lot_id:
                row.product_id = row.lot_id.product_id
            elif row.product_id not in row.choice_products:
                row.product_id = False
            row.quantity = max(0, row.sudo()._free()) if row.product_id and (row.lot_id or row.product_id.tracking == 'none') else 0

    def _free(self):
        """What may be sent now: units in the workshop, or components reserved for this batch."""
        batch, product, lot = self.release_id._origin, self.product_id._origin, self.lot_id._origin
        if self.kind == 'units':
            place = batch._workshop_place()
            return self.env['jakh.fabrication.scrap']._free(batch, product, lot, place) if lot and place else 0
        return sum(batch._reserved_components().filtered(lambda line: line.product_id == product and line.lot_id == lot).mapped('quantity_product_uom'))

    @staticmethod
    def _inputs():
        return {'partner_id', 'work', 'kind', 'product_id', 'lot_id', 'quantity', 'due_on', 'reference', 'order_id'}

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        rows = self.browse()
        allowed = self._inputs() | {'release_id'}
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Goods at a subcontractor are controlled by workflow.'))
            batch = authorise(self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), SENDERS, 'read')
            quantity = vals.get('quantity', 0)
            if not isinstance(quantity, (int, float)) or not math.isfinite(quantity) or quantity <= 0:
                raise UserError(_('Enter a quantity above zero.'))
            rows |= self.browse(super().create(dict(vals, release_id=batch.id)).ids)
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            authorise(row.release_id, SENDERS, 'read')
            allowed = self._inputs() if row.state == 'draft' else {'back_quantity', 'back_reference', 'due_on'} if row.state == 'out' else set()
            if set(vals) - allowed:
                raise AccessError(_('Goods at a subcontractor are controlled by workflow.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Goods at a subcontractor are controlled by workflow.'))

    def _set(self, vals):
        return super().write(vals)

    def _place(self):
        """One stock location for each subcontractor, outside the workshop, so no order can reserve from it."""
        partner, warehouse = self.partner_id.commercial_partner_id, self.release_id.production_id.picking_type_id.warehouse_id
        places = self.env['stock.location'].with_context(active_test=False)
        found = places.search([('fabrication_partner_id', '=', partner.id), ('company_id', '=', self.company_id.id)], limit=1)
        if found:
            return found
        parent = warehouse.view_location_id or self.release_id._workshop_place().location_id
        return places.create(dict(name=_('At %s', partner.name), usage='internal', location_id=parent.id, company_id=self.company_id.id,
                                  fabrication_partner_id=partner.id))

    def _travel(self, quantity, source, target, note):
        """One native internal transfer. It moves no value and posts no journal."""
        product, lot, unit, company = self.product_id, self.lot_id, self.uom_id, self.company_id
        kind = self.release_id.production_id.picking_type_id.warehouse_id.int_type_id
        stock = self.env['stock.quant'].search([
            ('product_id', '=', product.id), ('lot_id', '=', lot.id), ('company_id', '=', company.id), ('owner_id', '=', False),
            ('location_id', 'child_of', source.id), ('quantity', '>', 0)], order='id')
        left, lines = quantity, []
        for quant in stock:
            part = unit.round(min(left, quant.quantity))
            if unit.compare(part, 0) > 0:
                lines.append(Command.create(dict(
                    product_id=product.id, uom_id=unit.id, lot_id=lot.id, package_id=quant.package_id.id, quantity=part, picked=True,
                    company_id=company.id, location_id=quant.location_id.id, location_dest_id=target.id)))
                left -= part
        if unit.compare(left, 0) > 0:
            raise UserError(_('The stock changed. Check the quantity.'))
        env = self.with_company(company).with_context(_fabrication_custody=_CustodyPass(lot)).env
        picking = env['stock.picking'].create(dict(
            picking_type_id=kind.id, location_id=source.id, location_dest_id=target.id, partner_id=self.partner_id.id, origin=note,
            company_id=company.id, move_ids=[Command.create(dict(
                product_id=product.id, uom_id=unit.id, product_uom_qty=quantity, company_id=company.id, location_id=source.id,
                location_dest_id=target.id, move_line_ids=lines))]))
        picking.move_ids.picked = True
        picking._action_done()
        done = picking.move_ids.move_line_ids
        if picking.state != 'done' or done.lot_id != lot or unit.compare(sum(done.mapped('quantity_product_uom')), quantity) or \
                any(line.location_dest_id != target for line in done):
            raise UserError(_('The transfer did not match this record. Nothing was posted.'))
        return self.env['stock.picking'].browse(picking.id)

    def action_send(self):
        self = authorise(self, SENDERS)  # noqa: PLW0642
        batch, unit, lot = self.release_id, self.uom_id, self.lot_id
        batch._check_stage(batch._open_stage())
        lock_records(self, touch=True)
        if self.state == 'out':
            return True
        if self.state != 'draft':
            raise UserError(_('Goods at a subcontractor are controlled by workflow.'))
        batch.project_id._jakh_assert_open()
        if not (self.reference or '').strip() or not (self.work or '').strip():
            raise UserError(_('Record the work and the delivery note.'))
        if self.due_on < fields.Date.context_today(self):
            raise UserError(_('Choose a due date that has not passed.'))
        if self.order_id and (self.order_id.partner_id.commercial_partner_id != self.partner_id.commercial_partner_id
                              or self.order_id.state not in ('purchase', 'done')):
            raise UserError(_('Choose a confirmed order of this subcontractor.'))
        if self.kind == 'units':
            rejected = batch.inspections.filtered(lambda item: item.result == 'reject').lot_id
            if not lot or lot not in (batch.output_lots | batch._received().lot_id) - rejected or lot.product_id != self.product_id:
                raise UserError(_('Choose a product and lot that belong to this batch.'))
        elif self.product_id not in batch._reserved_components().product_id or lot and lot.product_id != self.product_id \
                or self.product_id.tracking != 'none' and not lot:
            raise UserError(_('Reserve the components for this batch before you send them.'))
        self.env['jakh.fabrication.notice']._refuse_held(lot)
        if unit.compare(unit.round(self.quantity), self.quantity) or unit.compare(self.quantity, self._free()) > 0:
            raise UserError(_('Only %(free)s %(unit)s can be sent.', free=unit.round(max(0, self._free())), unit=unit.name))
        orders = batch._free_reserved(self.product_id) if self.kind == 'component' else self.env['mrp.production']
        place = self._place()
        source = batch.production_id.location_src_id if self.kind == 'component' else batch._workshop_place()
        picking = self._travel(self.quantity, source, place, self.reference)
        self._set(dict(state='out', location_id=place.id, picking_id=picking.id, sent_by=self.env.uid, sent_on=fields.Datetime.now(),
                       back_quantity=self.quantity))
        if orders:
            orders.action_assign()
            batch._repeat_component_check(self.product_id)
        return True

    def action_receive(self):
        """Goods come home whatever happened meanwhile, also during a recall. The hold then applies in the workshop."""
        self = authorise(self, SENDERS)  # noqa: PLW0642
        batch, unit = self.release_id, self.uom_id
        lock_records(batch, touch=True)
        lock_records(self, touch=True)
        if self.state != 'out':
            raise UserError(_('Nothing of this record is at the subcontractor.'))
        waiting = sum(self.scrap_ids.filtered(lambda item: item.state == 'requested').mapped('quantity'))
        if unit.compare(self.back_quantity, 0) <= 0 or unit.compare(unit.round(self.back_quantity), self.back_quantity) \
                or unit.compare(self.back_quantity, self.away - waiting) > 0:
            raise UserError(_('Only %(free)s %(unit)s can come back.', free=unit.round(max(0, self.away - waiting)), unit=unit.name))
        reference = (self.back_reference or '').strip()
        if not reference or reference in self.receipt_ids.mapped('reference'):
            raise UserError(_('Record a new delivery note for this return.'))
        target = batch.production_id.location_src_id if self.kind == 'component' else batch._workshop_place()
        picking = self._travel(self.back_quantity, self.location_id, target, reference)
        self.env['jakh.fabrication.custody.receipt'].with_context(_fabrication_custody=_CustodyPass(self.lot_id)).create(dict(
            custody_id=self.id, quantity=self.back_quantity, reference=reference, picking_id=picking.id))
        self._finish()
        if self.kind == 'component' and batch.state == batch._open_stage():
            batch.orders.filtered(lambda order: order.state not in ('done', 'cancel')).action_assign()
            batch._repeat_component_check(self.product_id)
        return True

    def _finish(self):
        for row in self:
            done = row.uom_id.compare(row.away, 0) <= 0
            row._set(dict(state='back' if done else 'out', back_quantity=max(0, row.away), back_reference=False))

    def action_cancel(self):
        self = authorise(self, SENDERS)  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state != 'draft':
            raise UserError(_('These goods were sent. Record their return or loss.'))
        return self._set(dict(state='cancelled'))

    def action_loss(self):
        """Lost or damaged there. The scrap record then needs its second person, and Finance when it has a value."""
        row = authorise(self, [*SENDERS, 'group_quality'], 'read')
        if row.state != 'out':
            raise UserError(_('Nothing of this record is at the subcontractor.'))
        rejection = row.release_id.inspections.filtered(lambda item: item.lot_id == row.lot_id and item.result == 'reject')[:1]
        if row.kind == 'units' and not rejection and not row.release_id._passed(row.lot_id):
            raise UserError(_('These units have no decision yet. Bring back the good ones, give them a new lot number, then reject this lot.'))
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.scrap', name=_('Record scrap'), views=[(False, 'form')], target='new',
                    context=dict(default_release_id=row.release_id.id, default_custody_id=row.id, default_cause='subcontract',
                                 default_kind='component' if row.kind == 'component' else 'reject' if rejection else 'finished',
                                 default_inspection_id=rejection.id, default_product_id=row.product_id.id, default_lot_id=row.lot_id.id,
                                 default_quantity=row.away))

    def action_order(self):
        self.ensure_one()
        return form_action(self.order_id)


class CustodyReceipt(models.Model):
    _name = 'jakh.fabrication.custody.receipt'
    _description = 'Return from a subcontractor'
    _rec_name = 'reference'
    _order = 'id'
    _check_company_auto = True

    custody_id = fields.Many2one('jakh.fabrication.custody', required=True, readonly=True, ondelete='restrict', index=True, string='Work at a subcontractor')
    company_id = fields.Many2one(related='custody_id.company_id', store=True)
    quantity = fields.Float(required=True, readonly=True, digits=(16, 6), min_display_digits=2, string='Quantity')
    reference = fields.Char(required=True, readonly=True, string='Delivery note back')
    picking_id = fields.Many2one('stock.picking', readonly=True, check_company=True, ondelete='restrict', groups='stock.group_stock_user',
                                 string='Transfer back')

    @api.model_create_multi
    def create(self, vals_list):
        if not _pass(self.env):
            raise AccessError(_('Goods at a subcontractor are controlled by workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(_('Goods at a subcontractor are controlled by workflow.'))

    def unlink(self):
        raise AccessError(_('Goods at a subcontractor are controlled by workflow.'))


class CustodyLocation(models.Model):
    _inherit = 'stock.location'

    fabrication_partner_id = fields.Many2one('res.partner', readonly=True, copy=False, index='btree_not_null', ondelete='restrict',
                                             string='Fabrication goods held by')


class CustodyLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _held_fabrication_lots(self, lots):
        held, token = super()._held_fabrication_lots(lots), _pass(self.env)
        return held - token.lots if token else held

    def _action_done(self):
        """Counts and ordinary transfers cannot change what a subcontractor holds. Its record can."""
        if not _pass(self.env) and not self.env.context.get('_fabrication_scrap'):
            if self.sudo().filtered(lambda line: line.quantity > 0 and (
                    line.location_id.fabrication_partner_id or line.location_dest_id.fabrication_partner_id)):
                raise UserError(_('Record goods at a subcontractor from their fabrication batch.'))
        return super()._action_done()


class CustodyScrap(models.Model):
    _inherit = 'jakh.fabrication.scrap'

    custody_id = fields.Many2one('jakh.fabrication.custody', check_company=True, ondelete='restrict', index='btree_not_null', string='Lost at')

    def _scrap_place(self, batch, vals):
        custody = self.env['jakh.fabrication.custody'].browse(vals.get('custody_id') or []).exists()
        if not custody:
            return super()._scrap_place(batch, vals)
        custody.check_access('read')
        custody = custody.sudo()
        lock_records(custody, touch=True)
        if custody.release_id != batch or custody.state != 'out' or vals.get('lot_id', custody.lot_id.id) != custody.lot_id.id \
                or vals.get('product_id', custody.product_id.id) != custody.product_id.id or (vals['kind'] == 'component') != (custody.kind == 'component'):
            raise UserError(_('Choose a product and lot that belong to this batch.'))
        return custody.location_id

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        for row in rows.sudo().custody_id:
            planned = sum(row.scrap_ids.filtered(lambda item: item.state == 'requested').mapped('quantity'))
            if row.uom_id.compare(planned, row.away) > 0:
                raise UserError(_('Only %(free)s %(unit)s can be scrapped from this lot.', free=row.uom_id.round(row.away), unit=row.uom_id.name))
        return rows

    def action_post(self):
        result = super().action_post()
        self.sudo().custody_id.filtered(lambda row: row.state == 'out')._finish()
        return result


class CustodyInspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('result') == 'pass' and self.env['jakh.fabrication.custody'].sudo().search(
                    [('state', '=', 'out'), ('kind', '=', 'units'), ('lot_id', '=', vals.get('lot_id'))], limit=1):
                raise UserError(_('Some of these units are at a subcontractor. Inspect them when they are back.'))
        return super().create(vals_list)


class CustodyRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    custodies = fields.One2many('jakh.fabrication.custody', 'release_id', readonly=True, string='Work at subcontractors')
    outside = fields.Integer(compute='_outside', compute_sudo=True, string='Lots at subcontractors')

    @api.depends('custodies.state')
    def _outside(self):
        for row in self:
            row.outside = len(row.custodies.filtered(lambda item: item.state == 'out'))

    def _reserved_components(self):
        return self.orders.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')).move_line_ids.filtered(
            lambda line: line.quantity > 0 and line.product_id != line.move_id.raw_material_production_id.product_id)

    def _free_reserved(self, product):
        """Let go of this component so it can travel. Returns the orders that will reserve again."""
        moves = self.orders.move_raw_ids.filtered(lambda move: move.product_id == product and move.state not in ('done', 'cancel'))
        orders = moves.raw_material_production_id
        if any(moves.mapped('picked')) or any(orders.mapped('qty_producing')):
            raise UserError(_('%s already entered this material as used.', self.display_name))
        moves._do_unreserve()
        return orders

    def _component_right(self, product):
        """Components at a subcontractor cannot be reserved, so other batches are not asked to leave them free stock."""
        away = self.custodies.filtered(lambda row: row.state == 'out' and row.kind == 'component' and row.product_id == product)
        return super()._component_right(product) - sum(away.mapped('away'))

    def _refuse_outside(self):
        if self.custodies.filtered(lambda row: row.state == 'out'):
            raise UserError(_('Goods of this batch are still at a subcontractor. Record their return or loss first.'))

    def action_release(self):
        authorise(self, ['group_quality'])._refuse_outside()
        return super().action_release()

    def action_accept(self):
        batch = authorise(self, ['group_project_manager'])
        if not batch.accepted_by:
            batch._refuse_outside()
        return super().action_accept()

    def action_custody(self):
        batch = authorise(self, SENDERS, 'read')
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.custody', name=_('Send to a subcontractor'),
                    views=[(False, 'form')], target='current', context=dict(
                        default_release_id=self.id, default_kind='units' if batch.output_lots else 'component'))
