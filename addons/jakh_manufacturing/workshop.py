"""Physical reconciliation only. Engineering acceptance remains with the inspector."""
import math
from odoo import _, api, fields, models
from odoo.exceptions import UserError


METALS = {'aluminium', 'steel'}
WORKSHOP = {
    'cut_ref', 'stock_mm', 'parts_mm', 'remnant_mm', 'loss_mm', 'finish_ref',
    'mix_batch', 'mould', 'cast_at', 'cure_at', 'strength_ref', 'lift_ref',
    'sheet_m2', 'usable_m2', 'grain', 'hardware_ref', 'room', 'system_test',
}


class CheckedRecord(models.AbstractModel):
    """A production quantity whose components an inspector accepts by lot."""
    _name = 'jakh.fabrication.checked'
    _description = 'Component check'

    check_log = fields.Json(readonly=True, copy=False, string='Earlier component checks')

    def _logged_check(self):
        """Earlier component checks plus the current one, so its reference is never used again."""
        return [*(self.check_log or []), *([dict(
            reference=self.check_reference, user=self.checked_by.id, lines=self.checked_lines,
            until=fields.Datetime.to_string(fields.Datetime.now()))] if self.checked_by else [])]


class WorkshopRecord(models.AbstractModel):
    """Evidence for one production quantity: a whole batch or one replacement."""
    _name = 'jakh.fabrication.workshop'
    _inherit = ['jakh.fabrication.checked']
    _description = 'Workshop evidence'

    process_ref = fields.Char(string='Workshop record')
    cut_ref = fields.Char(string='Cut list')
    stock_mm = fields.Float(string='Total stock length (mm)', digits=(16, 3))
    parts_mm = fields.Float(string='Cut parts (mm)', digits=(16, 3))
    remnant_mm = fields.Float(string='Reusable length (mm)', digits=(16, 3))
    loss_mm = fields.Float(string='Kerf and waste (mm)', digits=(16, 3))
    finish_ref = fields.Char(string='Finish inspection')
    mix_batch = fields.Char(string='Mix batch')
    mould = fields.Char(string='Mould reference')
    cast_at = fields.Datetime(string='Cast at')
    cure_at = fields.Datetime(string='Curing completed')
    strength_ref = fields.Char(string='Strength test record')
    lift_ref = fields.Char(string='Lifting release')
    sheet_m2 = fields.Float(string='Sheet input (m²)', digits=(16, 4))
    usable_m2 = fields.Float(string='Finished pieces (m²)', digits=(16, 4))
    grain = fields.Char(string='Grain direction')
    hardware_ref = fields.Char(string='Hardware inspection')
    room = fields.Char(string='Room tags')
    system_test = fields.Char(string='System test record')
    material_yield = fields.Float(string='Cutting yield (%)', compute='_cut_yield', compute_sudo=True)

    @api.depends('trade', 'sheet_m2', 'usable_m2', 'stock_mm', 'parts_mm')
    def _cut_yield(self):
        for r in self:
            source, used = (r.sheet_m2, r.usable_m2) if r.trade == 'joinery' else (r.stock_mm, r.parts_mm)
            r.material_yield = 100 * used / source if source > 0 else 0

    def _workshop_orders(self):
        """Orders this evidence covers. Lots from another quantity never count towards it."""
        raise NotImplementedError

    def _require_workshop(self):
        self.ensure_one()
        if self.trade != 'aluminium' and not (self.process_ref or '').strip():
            raise UserError(_('Supply the workshop record before release.'))
        orders = self._workshop_orders()
        def missing(*keys):
            return any(not (self[key] or '').strip() for key in keys)
        if self.trade in METALS:
            values = (self.stock_mm, self.parts_mm, self.remnant_mm, self.loss_mm)
            heats = orders.move_raw_ids.filtered(lambda move: move.state == 'done').move_line_ids.filtered(
                lambda line: line.quantity > 0).lot_id
            if (missing('cut_ref', 'finish_ref') or not heats
                    or not all(math.isfinite(x) and x >= 0 for x in values) or self.parts_mm <= 0
                    or round(self.stock_mm * 1000) != sum(round(x * 1000) for x in values[1:])):
                raise UserError(_('Check heat lots, cut list, finish inspection and the full length balance.'))
            offcuts = orders.move_byproduct_ids.filtered(lambda move: move.state == 'done')
            if self.bom_id.byproduct_ids and (
                    not offcuts.move_line_ids.filtered(lambda line: line.quantity > 0).lot_id
                    or round(self.remnant_mm * 1000) != round(math.fsum(offcuts.mapped('quantity')) * 1000)):
                raise UserError(_('Match the cut record to the recovered stock before release.'))
        elif self.trade == 'precast':
            if (missing('mix_batch', 'mould', 'strength_ref', 'lift_ref') or not self.cast_at or not self.cure_at
                    or not self.cast_at <= self.cure_at <= fields.Datetime.now()):
                raise UserError(_('Check casting and curing times, batch, mould, strength and lifting records.'))
        elif self.trade == 'joinery':
            if (missing('grain', 'hardware_ref', 'room') or not math.isfinite(self.sheet_m2)
                    or not 0 < self.usable_m2 <= self.sheet_m2):
                raise UserError(_('Check sheet areas, grain, hardware and room tags.'))
        elif self.trade == 'mep' and missing('system_test'):
            raise UserError(_('Attach a system test reference before release.'))


class Workshop(models.Model):
    _name = 'jakh.fabrication.release'
    _inherit = ['jakh.fabrication.release', 'jakh.fabrication.workshop']

    remnant_lots = fields.Many2many('stock.lot', compute='_remnant_stock', compute_sudo=True, string='Remnant lots')
    recovered_mm = fields.Float(compute='_remnant_stock', compute_sudo=True, string='Recovered stock (mm)', digits=(16, 3))

    @api.depends('production_id.production_group_id.production_ids.move_finished_ids.state',
                 'production_id.production_group_id.production_ids.move_finished_ids.quantity',
                 'production_id.production_group_id.production_ids.move_finished_ids.move_line_ids.lot_id')
    def _remnant_stock(self):
        for row in self:
            moves = row.orders._standing().move_byproduct_ids.filtered(lambda move: move.state == 'done')
            row.remnant_lots = moves.move_line_ids.filtered(lambda line: line.quantity > 0).lot_id
            row.recovered_mm = math.fsum(moves.mapped('quantity'))

    def _remnant_revision(self):
        self.ensure_one()
        lines = self.bom_id.byproduct_ids
        if not lines:
            return []
        mm = self.env.ref('uom.product_uom_millimeter')
        if (self.trade not in METALS or len(lines) != 1 or lines.uom_id != mm
                or lines.product_id.uom_id != mm or not lines.product_id.is_storable
                or lines.product_id.tracking != 'lot' or lines.cost_share != 0
                or lines.product_id in self.bom_id.bom_line_ids.product_id
                or lines.bom_product_template_attribute_value_ids
                or not math.isfinite(lines.product_qty) or lines.product_qty <= 0):
            raise UserError(_('Use one lot-tracked metal remnant in millimetres with zero cost share.'))
        return [[lines.id, lines.product_id.id, lines.product_qty, mm.id, lines.operation_id.id, lines.cost_share]]

    def _check_remnant_moves(self, order):
        lines = order.bom_id.byproduct_ids
        moves = order.move_byproduct_ids.filtered(lambda move: move.state != 'cancel')
        if not lines and not moves:
            return
        if (not lines or len(moves) != 1 or moves.byproduct_id != lines
                or moves.product_id != lines.product_id or moves.uom_id != lines.uom_id
                or moves.cost_share or moves.product_id.standard_price
                or not moves.move_line_ids.lot_id
                or moves.uom_id.compare(moves.quantity, lines.product_qty * order.qty_producing / order.bom_id.product_qty)):
            raise UserError(_('Verify the approved remnant quantity, lot and zero valuation before posting.'))
