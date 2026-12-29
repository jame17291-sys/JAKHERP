"""Posted fabrication is evidence. Corrections add records. They never edit or erase them.

Native screens let a stock, production or accounting manager reopen a finished order, edit its
posted movements, or delete its journals. These guards refuse that for controlled fabrication
only. Every other order, movement and journal keeps its native behaviour.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL
from .access import _CANCEL, _POST, _posting


_MOVE_FACTS = {
    'product_id', 'uom_id', 'product_uom_qty', 'quantity', 'location_id', 'location_dest_id', 'company_id', 'state',
    'date', 'price_unit', 'production_id', 'raw_material_production_id', 'production_group_id', 'bom_line_id',
    'byproduct_id', 'cost_share', 'move_line_ids', 'lot_ids', 'is_scrap', 'unbuild_id', 'consume_unbuild_id'}
_LINE_FACTS = {
    'product_id', 'uom_id', 'quantity', 'lot_id', 'lot_name', 'location_id', 'location_dest_id', 'owner_id',
    'package_id', 'result_package_id', 'move_id', 'state', 'date', 'quant_id'}
_ORDER_FACTS = {
    'product_id', 'bom_id', 'product_qty', 'uom_id', 'project_id', 'qty_producing', 'lot_producing_ids', 'state',
    'date_start', 'date_finished', 'location_src_id', 'location_dest_id', 'extra_cost', 'company_id',
    'move_raw_ids', 'move_finished_ids', 'move_byproduct_ids', 'workorder_ids'}
_TIME_FACTS = {'workorder_id', 'workcenter_id', 'date_start', 'date_end', 'duration', 'user_id', 'company_id'}


def _refuse(env):
    raise UserError(env._('Posted fabrication cannot be edited or reopened. Record a rejection and an authorised disposition.'))


def _changes(records, vals, names):
    """True when a listed value would really change. Native code often rewrites the same value."""
    for name in names & set(vals):
        field = records._fields.get(name)
        if not field or field.type in ('one2many', 'many2many') or any(
                field.convert_to_write(record[name], record) != vals[name] for record in records):
            return True
    return False


class PostedOrder(models.Model):
    _inherit = 'mrp.production'

    def _controlled(self):
        """Orders that belong to a fabrication batch. A denial check, so it ignores project visibility."""
        groups = self._controlled_groups(self.production_group_id.ids) if self else ()
        return self.filtered(lambda order: order.production_group_id.id in groups)

    def _refuse_controlled(self):
        if self.sudo()._controlled():
            _refuse(self.env)

    def write(self, vals):
        if not _posting(self) and self.env.context.get('_fabrication_cancel') is not _CANCEL:
            done = self.filtered(lambda order: order.state == 'done')
            if done and _changes(done, vals, _ORDER_FACTS):
                done._refuse_controlled()
            # Finishing is a posting, not a status edit.
            if vals.get('state') in ('done', 'cancel'):
                self._refuse_controlled()
        return super().write(vals)

    def button_mark_done(self):
        result = super(PostedOrder, self.with_context(_fabrication_posting=_POST)).button_mark_done()
        if isinstance(result, dict) and isinstance(result.get('context'), dict):
            result['context'] = {key: value for key, value in result['context'].items() if value is not _POST}
        return result

    def _post_inventory(self, cancel_backorder=False):
        return super(PostedOrder, self.with_context(_fabrication_posting=_POST))._post_inventory(
            cancel_backorder=cancel_backorder)

    def action_reset_to_progress(self):
        self._refuse_controlled()
        return super().action_reset_to_progress()

    def action_reset_to_draft(self):
        self._refuse_controlled()
        return super().action_reset_to_draft()


class PostedMove(models.Model):
    _inherit = 'stock.move'

    def _fabrication_orders(self):
        moves = self.sudo().filtered(lambda move: not move.is_scrap)
        return (moves.production_id | moves.raw_material_production_id
                | moves.unbuild_id.mo_id | moves.consume_unbuild_id.mo_id)

    @api.model_create_multi
    def create(self, vals_list):
        if not _posting(self):
            defaults = {name: self.env.context.get('default_' + name) for name in (
                'production_id', 'raw_material_production_id', 'is_scrap')}
            orders = {vals.get(name, defaults[name]) for vals in vals_list
                      if not vals.get('is_scrap', defaults['is_scrap'])
                      for name in ('production_id', 'raw_material_production_id')}
            orders = self.env['mrp.production'].sudo().browse(filter(None, orders)).exists()
            orders.filtered(lambda order: order.state == 'done')._refuse_controlled()
        return super().create(vals_list)

    def write(self, vals):
        if set(vals) & _MOVE_FACTS and not _posting(self):
            posted = self.filtered(lambda move: move.state == 'done' and (
                move.production_id or move.raw_material_production_id or move.unbuild_id or move.consume_unbuild_id))
            if posted and _changes(posted, vals, _MOVE_FACTS):
                posted._fabrication_orders()._refuse_controlled()
        return super().write(vals)


class PostedLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model_create_multi
    def create(self, vals_list):
        if not _posting(self):
            default = self.env.context.get('default_move_id')
            moves = self.env['stock.move'].browse(filter(None, {vals.get('move_id', default) for vals in vals_list}))
            moves.sudo().exists().filtered(lambda move: move.state == 'done')._fabrication_orders()._refuse_controlled()
        return super().create(vals_list)

    def write(self, vals):
        if set(vals) & _LINE_FACTS and not _posting(self):
            posted = self.filtered(lambda line: line.move_id.state == 'done')
            if posted and _changes(posted, vals, _LINE_FACTS):
                posted.move_id._fabrication_orders()._refuse_controlled()
        return super().write(vals)

    def _action_done(self):
        if not _posting(self):
            # Output and consumption post only when their order is completed and checked.
            self.move_id._fabrication_orders()._refuse_controlled()
        arriving = self.filtered(lambda line: line.lot_id and line.quantity > 0 and not line.move_id.production_id
                                 and line.location_id.usage not in ('internal', 'transit')
                                 and line.location_dest_id.usage in ('internal', 'transit'))
        if arriving:
            arriving._check_fabricated_arrivals()
        return super()._action_done()

    def _check_fabricated_arrivals(self):
        """A count, receipt or return brings back units that left. It never makes a fabricated unit."""
        fabricated = self.lot_id._fabricated()
        if not fabricated:
            return
        self.env.cr.execute('SELECT id FROM stock_lot WHERE id=ANY(%s) ORDER BY id FOR UPDATE', [fabricated.ids])
        self.env['stock.move.line'].flush_model(['lot_id', 'state', 'quantity_product_uom', 'location_id', 'location_dest_id'])
        self.env['stock.move'].flush_model(['production_id', 'is_scrap', 'unbuild_id', 'consume_unbuild_id'])
        self.env.cr.execute(SQL("""
            SELECT line.lot_id, SUM(CASE WHEN source.usage IN ('internal','transit') THEN line.quantity_product_uom
                                         ELSE -line.quantity_product_uom END)
              FROM stock_move_line line
              JOIN stock_move move ON move.id=line.move_id
              JOIN stock_location source ON source.id=line.location_id
              JOIN stock_location target ON target.id=line.location_dest_id
             WHERE line.lot_id=ANY(%s) AND line.state='done' AND move.production_id IS NULL
               AND move.raw_material_production_id IS NULL AND move.is_scrap IS NOT TRUE AND move.unbuild_id IS NULL AND move.consume_unbuild_id IS NULL
               AND (source.usage IN ('internal','transit')) != (target.usage IN ('internal','transit'))
             GROUP BY line.lot_id
        """, fabricated.ids))
        away = dict(self.env.cr.fetchall())
        for lot in fabricated:
            back = sum(self.filtered(lambda line: line.lot_id == lot).mapped('quantity_product_uom'))
            if lot.product_id.uom_id.compare(back, away.get(lot.id, 0)) > 0:
                raise UserError(_('Lot %s cannot hold more units than were made.', lot.name))


class FabricatedLot(models.Model):
    _inherit = 'stock.lot'

    def _fabricated(self):
        """Finished lots with posted output from a controlled batch."""
        if not self:
            return self
        self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'state'])
        self.env['stock.move'].flush_model(['production_id', 'is_scrap'])
        self.env['mrp.production'].flush_model(['production_group_id'])
        self.env['jakh.fabrication.release'].flush_model(['production_id'])
        self.env.cr.execute(SQL("""
            SELECT DISTINCT line.lot_id FROM stock_move_line line
              JOIN stock_move move ON move.id=line.move_id
              JOIN mrp_production made ON made.id=move.production_id
              JOIN mrp_production root ON root.production_group_id=made.production_group_id
              JOIN jakh_fabrication_release batch ON batch.production_id=root.id
             WHERE line.lot_id=ANY(%s) AND line.state='done' AND move.is_scrap IS NOT TRUE
        """, self.ids))
        return self.browse([row[0] for row in self.env.cr.fetchall()])

    def write(self, vals):
        if _changes(self, vals, {'name', 'product_id', 'company_id'}) and self._fabricated():
            _refuse(self.env)
        return super().write(vals)


class FabricationUnbuild(models.Model):
    _inherit = 'mrp.unbuild'

    def action_unbuild(self):
        if not _posting(self):
            self.mo_id._refuse_controlled()
            if self.lot_ids._fabricated():
                _refuse(self.env)
        return super().action_unbuild()


class PostedTime(models.Model):
    _inherit = 'mrp.workcenter.productivity'

    def _refuse_posted(self):
        self.workorder_id.production_id.filtered(lambda order: order.state == 'done')._refuse_controlled()

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        if not _posting(self):
            rows._refuse_posted()
            rows.workorder_id.sudo()._check_engineering_hold()
        return rows

    def write(self, vals):
        if not _posting(self) and _changes(self, vals, _TIME_FACTS):
            self._refuse_posted()
        return super().write(vals)

    def unlink(self):
        self._refuse_posted()
        return super().unlink()


class PostedJournal(models.Model):
    _inherit = 'account.move'

    def _refuse_fabrication_journal(self):
        """Stock, WIP and labour journals of controlled orders follow their movements."""
        posted = self.filtered(lambda entry: entry.state == 'posted')
        if not posted:
            return
        moves = self.env['stock.move'].sudo().search([('account_move_id', 'in', posted.ids)])
        moves |= posted.sudo().line_ids.stock_move_id  # A cost correction names the movements it corrects.
        if self.env['jakh.fabrication.scrap'].sudo().search_count([('move_id', 'in', moves.ids)], limit=1):
            _refuse(self.env)
        times = self.env['mrp.workcenter.productivity'].sudo().search(
            [('account_move_line_id.move_id', 'in', posted.ids)])
        orders = moves._fabrication_orders() | times.workorder_id.production_id
        orders |= self.env['jakh.fabrication.loss'].sudo().search([('journal_id', 'in', posted.ids)]).production_id
        orders._refuse_controlled()

    def button_draft(self):
        self._refuse_fabrication_journal()
        return super().button_draft()

    def button_cancel(self):
        self._refuse_fabrication_journal()
        return super().button_cancel()

    def unlink(self):
        self._refuse_fabrication_journal()
        return super().unlink()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        self._refuse_fabrication_journal()
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)


class DecidedFile(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        # The ERP's own lock. A decided record keeps the files it was decided on.
        return {**super()._jakh_controlled_attachment_states(),
                'jakh.fabrication.release': ('draft', 'review', 'work', 'change'),
                'jakh.fabrication.replacement': ('requested', 'approved'),
                'jakh.fabrication.rework': ('requested', 'approved'),
                'jakh.fabrication.scrap': ('requested',),
                'jakh.fabrication.waste': ('draft', 'dispatched')}
