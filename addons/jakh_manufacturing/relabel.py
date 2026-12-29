"""Give units new lot numbers before they are judged: take some out of a lot, number each one, or join lots.

One bad panel in a lot of ten must not decide the other nine. Splitting comes before the inspection decision, so
no unit ever changes its number to escape one. The change is a controlled order of the batch that takes units in
and gives the same units back: stock, value and trace stay complete in Odoo, and no cost is added.
"""
import math
from odoo import _, Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only, require_role
from .access import _LINK, _POST, authorise

MOST = 500  # New numbers in one record. More belongs in several records.


class _RelabelPass:
    """In-process permission for held lots to enter their own relabelling order."""
    __slots__ = ('lots',)

    def __init__(self, lots):
        self.lots = frozenset(lots.ids)


def _pass(env):
    token = env.context.get('_fabrication_relabel')
    return token if isinstance(token, _RelabelPass) else None


class Relabel(models.Model):
    _name = 'jakh.fabrication.relabel'
    _inherit = ['mail.thread']
    _description = 'New lot numbers'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    kind = fields.Selection([('split', 'Split a lot'), ('merge', 'Join lots')], required=True, default='split', string='What changes')
    lot_id = fields.Many2one('stock.lot', check_company=True, ondelete='restrict', string='Lot to split')
    lot_ids = fields.Many2many('stock.lot', 'jakh_fab_relabel_lot_rel', 'relabel_id', 'lot_id', check_company=True, string='Lots to join')
    product_id = fields.Many2one(related='release_id.bom_id.product_id', string='Product')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    free = fields.Float(compute='_free_units', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Units in these lots')
    line_ids = fields.One2many('jakh.fabrication.relabel.line', 'relabel_id', string='New lots')
    new_name = fields.Char(string='New lot number')
    reason = fields.Char(required=True, string='Reason')
    reference = fields.Char(string='Label record', help='Where the new labels are recorded, for example a tag sheet or photo number.')
    state = fields.Selection([('draft', 'Draft'), ('done', 'Relabelled'), ('cancelled', 'Cancelled')], default='draft', required=True,
                             readonly=True, tracking=True, string='Stage')
    replacement_id = fields.Many2one('jakh.fabrication.replacement', readonly=True, check_company=True, ondelete='restrict',
                                     index='btree_not_null', string='Replacement')
    production_id = fields.Many2one('mrp.production', readonly=True, check_company=True, copy=False, ondelete='restrict',
                                    string='Relabelling order')
    done_by = fields.Many2one('res.users', readonly=True, string='Relabelled by')
    done_on = fields.Datetime(readonly=True, string='Relabelled on')
    choice_lots = fields.Many2many('stock.lot', compute='_choices', compute_sudo=True, string='Lots to choose from')

    @api.depends('kind', 'lot_id', 'lot_ids', 'new_name')
    def _compute_display_name(self):
        for row in self:
            row.display_name = (_('Join into %s', row.new_name or '') if row.kind == 'merge' else _('Split of %s', row.lot_id.name or ''))

    def _sources(self):
        return self.lot_id if self.kind == 'split' else self.lot_ids

    @api.depends('release_id')
    def _choices(self):
        for row in self:
            row.choice_lots = row.release_id._undecided_lots() if row.release_id else False

    @api.depends('kind', 'lot_id', 'lot_ids', 'release_id', 'state')
    def _free_units(self):
        for row in self:
            place = row.release_id._workshop_place()
            row.free = sum(self.env['jakh.fabrication.scrap']._free(row.release_id, lot.product_id, lot._origin, place)
                           for lot in row._sources()) if row.state == 'draft' and place else 0

    @api.onchange('kind')
    def _clear_other(self):
        for row in self:
            if row.kind == 'merge':
                row.lot_id, row.line_ids = False, [Command.clear()]
            else:
                row.lot_ids, row.new_name = [Command.clear()], False

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - self._inputs() - {'release_id'} or any(
                    'default_' + name in self.env.context for name in set(self._fields) - self._inputs() - {'release_id'}):
                raise AccessError(_('Lot numbers are controlled by workflow.'))
            batch = authorise(self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), ['group_quality'])
            batch._refuse_author()
            rows |= self.browse(super().create(dict(vals, release_id=batch.id)).ids)
        return rows

    @staticmethod
    def _inputs():
        return {'kind', 'lot_id', 'lot_ids', 'line_ids', 'new_name', 'reason', 'reference'}

    def write(self, vals):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        lock_records(self, touch=True)
        if set(vals) - self._inputs() or any(row.state != 'draft' for row in self):
            raise AccessError(_('Lot numbers are controlled by workflow.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Lot numbers are controlled by workflow.'))

    def _set(self, vals):
        return super().write(vals)

    def action_number_units(self):
        """One new number for every unit of the lot, after the lot's own number."""
        self.check_access('write')
        units = int(round(self.free))
        if self.kind != 'split' or not self.lot_id or abs(self.free - units) > 1e-6 or not 1 < units <= MOST:
            raise UserError(_('Choose a lot of 2 to %s whole units to number each one.', MOST))
        width = max(2, len(str(units)))
        self.write(dict(line_ids=[Command.clear(), *(Command.create(dict(
            name='%s-%s' % (self.lot_id.name, str(number).zfill(width)), quantity=1)) for number in range(1, units + 1))]))
        return dict(type='ir.actions.act_window', res_model=self._name, res_id=self.id, views=[(False, 'form')], target='current')

    def action_cancel(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state != 'draft':
            raise UserError(_('These lots already have their new numbers.'))
        return self._set(dict(state='cancelled'))

    def action_post(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        batch, lots = self.release_id, self._sources()
        batch._check_stage(batch._open_stage())
        lock_records(self, touch=True)
        if self.state == 'done':
            return True
        batch._refuse_author()
        if self.state != 'draft':
            raise UserError(_('Lot numbers are controlled by workflow.'))
        batch.project_id._jakh_assert_open()
        if not (self.reason or '').strip() or not (self.reference or '').strip():
            raise UserError(_('Record the reason and where the new labels are recorded.'))
        unit, allowed = self.uom_id, batch._undecided_lots()
        if not lots or lots - allowed:
            raise UserError(_('Choose lots of this batch that no inspector has judged yet.'))
        busy = batch.reversals.filtered(lambda row: row.state == 'requested').lot_ids | batch.reworks.filtered(lambda row: row._is_open()).lot_id
        if lots & busy:
            raise UserError(_('Decide the open request for this lot first.'))
        place, scraps = batch._workshop_place(), self.env['jakh.fabrication.scrap']
        free = {lot: scraps._free(batch, lot.product_id, lot, place) for lot in lots}
        holder = batch._lot_holder(lots[:1])
        if self.kind == 'merge':
            if len(lots) < 2 or any(batch._lot_holder(lot) != holder for lot in lots):
                raise UserError(_('Join at least two lots of the same order quantity and revision.'))
            if batch.lot_records.filtered(lambda row: row.lot_id in lots):
                raise UserError(_('A lot with its own evidence record keeps its number.'))
            wanted, taken = [((self.new_name or '').strip(), sum(free.values()))], free
        else:
            wanted = [((line.name or '').strip(), line.quantity) for line in self.line_ids]
            total = sum(quantity for _name, quantity in wanted)
            if any(not math.isfinite(quantity) or unit.compare(quantity, 0) <= 0 or unit.compare(unit.round(quantity), quantity)
                   for _name, quantity in wanted) or unit.compare(total, free[lots]) > 0:
                raise UserError(_('Give every new lot a quantity. Together they cannot exceed the %s units of this lot.', unit.round(max(0, free[lots]))))
            taken = {lots: total}
        names = [name for name, _quantity in wanted]
        if not names or not all(names) or len(set(names)) != len(names) or len(names) > MOST:
            raise UserError(_('Give every new lot its own number.'))
        if any(unit.compare(quantity, 0) <= 0 for quantity in taken.values()):
            raise UserError(_('Every lot must still be in the workshop.'))
        used = self.env['stock.lot'].search([('product_id', '=', self.product_id.id), ('name', 'in', names)], limit=1)
        if used:
            raise UserError(_('Lot number %s is already used. Choose a new one.', used.name))
        made = self.env['stock.lot'].create([dict(
            name=name, product_id=self.product_id.id, company_id=self.company_id.id) for name in names])
        self._set(dict(replacement_id=holder.id if holder._name == 'jakh.fabrication.replacement' else False))
        order = batch._relabel_order(self, taken, {lot: quantity for lot, (_name, quantity) in zip(made, wanted, strict=True)})
        self._set(dict(state='done', production_id=order.id, done_by=self.env.uid, done_on=fields.Datetime.now()))
        for line, lot in zip(self.line_ids, made, strict=False):
            line._set(dict(lot_id=lot.id))
        if self.kind == 'merge':
            self.env['jakh.fabrication.relabel.line'].with_context(_fabrication_link=_LINK).create(dict(
                relabel_id=self.id, name=made.name, quantity=wanted[0][1], lot_id=made.id))
        # New lots keep the evidence recorded for the lot they came from.
        source = batch._lot_record(lots[:1]) if self.kind == 'split' else batch.lot_records.browse()
        if source:
            batch.lot_records._copy_from(batch, made, record=source)
        self.env.invalidate_all()
        return True

    def action_open_order(self):
        self.ensure_one()
        return form_action(self.production_id)


class RelabelLine(models.Model):
    _name = 'jakh.fabrication.relabel.line'
    _description = 'New lot'
    _order = 'id'
    _check_company_auto = True

    relabel_id = fields.Many2one('jakh.fabrication.relabel', required=True, ondelete='cascade', index=True, string='Relabelling')
    company_id = fields.Many2one(related='relabel_id.company_id', store=True)
    name = fields.Char(required=True, string='New lot number')
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, default=1, string='Quantity')
    lot_id = fields.Many2one('stock.lot', readonly=True, check_company=True, ondelete='restrict', string='Lot')

    def _check_draft(self, vals=()):
        if any(row.relabel_id.state != 'draft' for row in self) or 'lot_id' in vals:
            raise AccessError(_('Lot numbers are controlled by workflow.'))

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_link') is _LINK:
            return super().create(vals_list)
        rows = super().create(vals_list)
        rows._check_draft({name for vals in vals_list for name in vals})
        return rows

    def write(self, vals):
        self._check_draft(vals)
        result = super().write(vals)
        self._check_draft()
        return result

    def unlink(self):
        self._check_draft()
        return super().unlink()

    def _set(self, vals):
        return super().write(vals)


class RelabelledRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    relabels = fields.One2many('jakh.fabrication.relabel', 'release_id', readonly=True, string='New lot numbers')

    def _made_orders(self):
        """Orders that made finished units of this batch, on any approved quantity."""
        self.ensure_one()
        product = self.bom_id.product_id
        return self.orders._standing().filtered(lambda order: order.product_id == product and not order.fabrication_part_id) - \
            self.orders._returns_units()

    def _origins(self, lots):
        """The numbers these lots had when they were made."""
        done = self.relabels.filtered(lambda row: row.state == 'done').sorted('id', reverse=True)
        for row in done:
            if row.line_ids.lot_id & lots:
                lots = (lots - row.line_ids.lot_id) | row._sources()
        return lots

    def _lot_holder(self, lot):
        """The approved quantity that this lot was made for."""
        origins = self._origins(lot)
        for holder, orders, _quantity in self._unit_buckets():
            if origins <= orders._fabrication_output().lot_id:
                return holder
        return self.browse()

    def _undecided_lots(self):
        """Lots still to be judged for the first time. A batch released as a whole has none, except its replacements."""
        self.ensure_one()
        lots = (self if self.state == 'work' else self.replacements)._current_lots() if self.state in ('work', 'released') else {}
        return self.env['stock.lot'].union(lots) - self.inspections.lot_id

    def _current_lots(self):
        found = {}
        for row in self:
            found.update(row._made_orders()._fabrication_lots())
        return found

    def action_relabel(self):
        batch = authorise(self, ['group_quality'])
        batch._check_stage(batch._open_stage())
        lots = batch._undecided_lots()
        if not lots:
            raise UserError(_('Every lot already has a decision. Split a lot before it is judged.'))
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.relabel', name=_('Split or join lots'),
                    views=[(False, 'form')], target='current', context=dict(
                        default_release_id=self.id, default_lot_id=lots.id if len(lots) == 1 else False))

    def _relabel_order(self, relabel, taken, made):
        """Take the units in under their old numbers and give them back under the new ones, in one posting."""
        product, unit, place = relabel.product_id, relabel.uom_id, self._workshop_place()
        total = sum(made.values())

        def prepare(order):
            moves = self.env['stock.move'].sudo()
            # The units taken in need the lower record number. Average cost follows date, then number.
            order.move_finished_ids.unlink()
            moves.create(order._get_move_raw_values(product, total, unit))
            moves.create(order._get_moves_finished_values())
        order = self._controlled_order(
            self.env['mrp.bom'], total, prepare=prepare, product_id=product.id, origin=relabel.reference,
            location_src_id=place.id, location_dest_id=place.id, fabrication_relabel_id=relabel.id,
            lot_producing_ids=[Command.set(next(iter(made)).ids)])
        order = order.with_context(_fabrication_posting=_POST, _fabrication_relabel=_RelabelPass(
            self.env['stock.lot'].union([*taken, *made])))
        raw, finished = order.move_raw_ids, order.move_finished_ids
        raw._do_unreserve()
        lines, scraps = [], self.env['jakh.fabrication.scrap']
        for lot, quantity in taken.items():
            for quant in scraps._stock(product, lot, place, self.company_id).filtered(lambda row: row.quantity > 0).sorted('id'):
                part = unit.round(min(quantity, quant.quantity))
                if unit.compare(part, 0) > 0:
                    lines.append(dict(move_id=raw.id, product_id=product.id, uom_id=unit.id, lot_id=lot.id, quantity=part, picked=True,
                                      package_id=quant.package_id.id, company_id=self.company_id.id,
                                      location_id=quant.location_id.id, location_dest_id=raw.location_dest_id.id))
                    quantity -= part
        finished.move_line_ids.unlink()
        # Odoo counts a picked line as already produced. It picks these itself when it posts the order.
        lines += [dict(move_id=finished.id, product_id=product.id, uom_id=unit.id, lot_id=lot.id, quantity=quantity,
                       company_id=self.company_id.id, location_id=finished.location_id.id, location_dest_id=place.id)
                  for lot, quantity in made.items()]
        order.env['stock.move.line'].create(lines)
        order.qty_producing = total
        order.button_mark_done()

        def balance(moves):
            found = {}
            for line in moves.filtered(lambda move: move.state == 'done').move_line_ids.filtered(lambda line: line.quantity > 0):
                found[line.lot_id] = found.get(line.lot_id, 0) + line.quantity_product_uom
            return found
        for wanted, moves in ((taken, order.move_raw_ids), (made, order.move_finished_ids)):
            found = balance(moves)
            if order.state != 'done' or set(found) != set(wanted) or any(unit.compare(found[lot], quantity) for lot, quantity in wanted.items()):
                raise UserError(_('The new lots did not match the old ones. Nothing was posted.'))
        return self.env['mrp.production'].browse(order.ids)


class RelabelledReplacement(models.Model):
    _inherit = 'jakh.fabrication.replacement'

    def _current_lots(self):
        found = {}
        for row in self.filtered(lambda row: row.state == 'approved'):
            found.update(row._workshop_orders()._fabrication_lots())
        return found


class RelabelOrder(models.Model):
    _inherit = 'mrp.production'

    fabrication_relabel_id = fields.Many2one('jakh.fabrication.relabel', readonly=True, copy=False, index='btree_not_null',
                                             check_company=True, ondelete='restrict', string='New lot numbers')

    def _fabrication_links(self):
        return super()._fabrication_links() | {'fabrication_relabel_id'}

    def _only_renumbers(self):
        return bool(self) and _pass(self.env) is not None and all(order.fabrication_relabel_id for order in self)

    def _returns_units(self):
        """Orders that take finished units in and give the same units back: repairs and new numbers."""
        return self.filtered(lambda order: order.fabrication_rework_id or order.fabrication_relabel_id)

    def _fabrication_lots(self):
        """{lot: units} that these orders made, under the numbers the units carry now. Pass every order of a quantity."""
        found = {}
        for line in self._fabrication_output():
            found[line.lot_id] = found.get(line.lot_id, 0) + line.quantity_product_uom
        for change in self.production_group_id.production_ids.filtered(
                lambda order: order.fabrication_relabel_id and order.state == 'done').sorted('id'):
            taken = change.move_raw_ids.filtered(lambda move: move.state == 'done').move_line_ids
            if not taken.lot_id <= self.env['stock.lot'].union(found):
                continue  # Another quantity of the batch.
            for line in taken:
                found[line.lot_id] -= line.quantity_product_uom
            for line in change._fabrication_output():
                found[line.lot_id] = found.get(line.lot_id, 0) + line.quantity_product_uom
        return {lot: quantity for lot, quantity in found.items() if lot.product_id.uom_id.compare(quantity, 0) > 0}


class RelabelLineStock(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _held_fabrication_lots(self, lots):
        held, token = super()._held_fabrication_lots(lots), _pass(self.env)
        return held - token.lots if token else held
