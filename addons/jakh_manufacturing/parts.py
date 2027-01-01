"""Sub-assemblies made inside the batch, and approved alternates for its components.

Both belong to the approved recipe. A sub-assembly gets its own order in the batch's production
group, with its own component check, so the same guards, trace and cost cover it. An alternate
replaces a component at the approved ratio, and the material balance is still exact.
"""
import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only, require_role
from .access import _LINK, authorise, require_fabrication


_SWAP = object()  # An RPC context cannot supply the in-process capability.


class Alternate(models.Model):
    _name = 'jakh.fabrication.alternate'
    _description = 'Approved alternate'
    _rec_name = 'product_id'
    _order = 'id'

    bom_id = fields.Many2one('mrp.bom', required=True, ondelete='cascade', index=True, string='Bill of materials')
    company_id = fields.Many2one(related='bom_id.company_id', store=True)
    bom_line_id = fields.Many2one('mrp.bom.line', required=True, ondelete='cascade', string='Component')
    product_id = fields.Many2one('product.product', required=True, ondelete='restrict', string='Alternate')
    ratio = fields.Float(required=True, default=1, digits=(16, 6), min_display_digits=2, string='Alternate per component unit')
    note = fields.Char(required=True, string='Approval reference')
    _once = models.Constraint('UNIQUE(bom_line_id,product_id)', 'This alternate is already listed for the component.')

    @api.constrains('bom_id', 'bom_line_id', 'product_id', 'ratio')
    def _check_alternate(self):
        for row in self:
            if (row.bom_line_id.bom_id != row.bom_id or not math.isfinite(row.ratio) or row.ratio <= 0
                    or row.product_id in (row.bom_line_id.product_id, row.bom_id.product_id)
                    or row.product_id.type != 'consu' or not (row.note or '').strip()):
                raise ValidationError(_('Choose another stock product for a component of this recipe, with a ratio above zero.'))

    @api.depends('product_id', 'ratio')
    def _compute_display_name(self):
        for row in self:
            row.display_name = '%s → %s × %g' % (row.bom_line_id.product_id.display_name, row.product_id.display_name, row.ratio)

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        rows.bom_id._check_fabrication_edit()
        return rows

    def write(self, vals):
        self.bom_id._check_fabrication_edit()
        if vals.get('bom_id'):
            self.env['mrp.bom'].browse(vals['bom_id'])._check_fabrication_edit()
        return super().write(vals)

    def unlink(self):
        self.bom_id._check_fabrication_edit()
        return super().unlink()


class PartRecipe(models.Model):
    _inherit = 'mrp.bom'

    fabrication_alternate_ids = fields.One2many('jakh.fabrication.alternate', 'bom_id', copy=False, string='Approved alternates')

    def copy(self, default=None):
        fresh = super().copy(default)
        for old, new in zip(self, fresh):
            lines = dict(zip(old.bom_line_ids, new.bom_line_ids))
            self.env['jakh.fabrication.alternate'].create([dict(
                bom_id=new.id, bom_line_id=lines[row.bom_line_id].id, product_id=row.product_id.id, ratio=row.ratio, note=row.note)
                for row in old.fabrication_alternate_ids if row.bom_line_id in lines])
        return fresh

    def _fabrication_levels(self, above=()):
        """Every recipe made in the batch below this one, nearest first. Loops are refused."""
        self.ensure_one()
        path, levels = [*above, self], self.browse()
        for child in self.bom_line_ids.fabrication_bom_id:
            if child in path or child.product_id in self.browse([bom.id for bom in path]).product_id:
                raise UserError(_('A sub-assembly cannot contain itself.'))
            levels |= child | child._fabrication_levels(path)
        return levels

    def _fabrication_recipe(self):
        """The parts of this recipe that the first version of the signature did not cover. Empty when unused."""
        self.ensure_one()
        extra = [[row.bom_line_id.id, row.id, row.product_id.id, row.ratio, row.note, str(row.write_date)]
                 for row in self.fabrication_alternate_ids.sorted('id')]
        made = [[line.id, child.id, child.code, child.active, child.type, str(child.write_date), child.product_id.id,
                 child.product_qty, child.uom_id.id, child.extra_cost,
                 [[row.id, row.product_id.id, row.product_qty, row.uom_id.id, str(row.write_date)] for row in child.bom_line_ids],
                 [[op.id, op.workcenter_id.id, op.name, op.sequence, op.time_mode, op.time_cycle_manual, op.cost_mode,
                   str(op.write_date)] for op in child.operation_ids], child._fabrication_recipe()]
                for line in self.bom_line_ids.sorted('id') for child in line.fabrication_bom_id]
        return [extra, made] if extra or made else []


class PartLine(models.Model):
    _inherit = 'mrp.bom.line'

    fabrication_bom_id = fields.Many2one(
        'mrp.bom', ondelete='restrict', index='btree_not_null', string='Made in the batch from',
        help='Leave empty to take the component from stock or buy it.')

    @api.constrains('fabrication_bom_id', 'product_id')
    def _check_fabrication_bom(self):
        for line in self.filtered('fabrication_bom_id'):
            child = line.fabrication_bom_id
            if child.product_id != line.product_id or child.type != 'normal' or child.company_id not in (
                    line.company_id, self.env['res.company']):
                raise ValidationError(_('Choose a manufacturing recipe of the same product variant.'))


class Part(models.Model):
    _name = 'jakh.fabrication.part'
    _inherit = ['mail.thread', 'jakh.fabrication.checked']
    _description = 'Sub-assembly'
    _order = 'id'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    bom_id = fields.Many2one('mrp.bom', required=True, readonly=True, check_company=True, ondelete='restrict',
                             string='Bill of materials')
    product_id = fields.Many2one(related='bom_id.product_id', string='Sub-assembly')
    quantity = fields.Float(required=True, readonly=True, digits=(16, 6), min_display_digits=2, string='Units to make')
    done = fields.Float(compute='_progress', compute_sudo=True, string='Units made')
    open = fields.Boolean(compute='_progress', compute_sudo=True, string='Still to make')
    production_id = fields.Many2one('mrp.production', readonly=True, check_company=True, ondelete='restrict',
                                    string='Production order')
    shortage_id = fields.Many2one('jakh.purchase.request', readonly=True, check_company=True, ondelete='restrict',
                                  string='Component requisition')
    check_reference = fields.Char(string='Component inspection')
    checked_by = fields.Many2one('res.users', readonly=True, string='Components checked by')
    checked_lines = fields.Json(readonly=True)

    @api.depends('product_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.product_id.display_name, row.production_id.name)))

    @api.depends('production_id.production_group_id.production_ids.state')
    def _progress(self):
        for row in self:
            orders = row._workshop_orders()
            row.done = sum(orders.filtered(lambda order: order.state == 'done').mapped('qty_produced'))
            row.open = any(order.state not in ('done', 'cancel') for order in orders)

    def _workshop_orders(self):
        self.ensure_one()
        return self.production_id.production_group_id.production_ids._standing().filtered(
            lambda order: order.fabrication_part_id == self)

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Sub-assemblies follow the approved recipe.'))

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            row._check_inspector()
            if set(vals) - {'check_reference'} or row.checked_by:
                raise AccessError(_('Sub-assemblies follow the approved recipe.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Sub-assemblies follow the approved recipe.'))

    def _set_change(self, vals):
        return super().write(vals)

    def _start(self, release, bom, quantity):
        """One native order for a sub-assembly quantity that the open orders lack."""
        row = super().create(dict(release_id=release.id, bom_id=bom.id, quantity=quantity))
        order = release._controlled_order(bom, quantity, fabrication_part_id=row.id)
        row._set_change(dict(production_id=order.id))
        return row

    def _check_inspector(self):
        self.ensure_one()
        require_role(self.env, ['group_quality'])
        if self.env.user in self.release_id._engineers():
            raise AccessError(_('An independent inspector is required.'))

    def _check_open(self):
        self.ensure_one()
        self.release_id._check_stage(self.release_id._open_stage())
        lock_records(self, touch=True)
        if not self.sudo().open:
            raise UserError(_('This sub-assembly order is closed.'))

    def action_check(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_inspector()
        self._check_open()
        if self.checked_by:
            return True
        lines = self.release_id._component_check(self, self._workshop_orders(), self.shortage_id)
        return self._set_change(dict(checked_by=self.env.uid, checked_lines=lines))

    def action_shortage(self):
        row = authorise(self, ['group_manager'])
        self._check_open()
        if not row.shortage_id or row.shortage_id._jakh_may_buy_again():
            earlier = row.shortage_id
            request = self.release_id._requisition(row._workshop_orders(), row.production_id.name)
            self._set_change(dict(shortage_id=request.id))
            row.release_id._keep_requisition(earlier)
        return form_action(self.shortage_id)


class PartRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    parts = fields.One2many('jakh.fabrication.part', 'release_id', readonly=True, string='Sub-assemblies')
    level_ids = fields.Many2many('mrp.bom', 'jakh_fab_release_level_rel', 'release_id', 'bom_id', readonly=True, copy=False,
                                 string='Sub-assembly recipes')
    substitutions = fields.One2many('jakh.fabrication.substitution', 'release_id', readonly=True, string='Alternates used')
    has_alternates = fields.Boolean(compute='_recipe_options', compute_sudo=True, string='Recipe has alternates')
    has_levels = fields.Boolean(compute='_recipe_options', compute_sudo=True, string='Recipe has sub-assemblies')

    @api.depends('bom_id.fabrication_alternate_ids', 'level_ids.fabrication_alternate_ids')
    def _recipe_options(self):
        for row in self:
            row.has_alternates = bool((row.bom_id | row.level_ids).fabrication_alternate_ids)
            row.has_levels = bool(row.level_ids)

    def _snapshot(self):
        return super()._snapshot() + self.sudo().bom_id.with_context(lang='en_US')._fabrication_recipe()

    def _check_levels(self):
        """Sub-assemblies meet the same rules as the product they go into."""
        levels = self.sudo().bom_id._fabrication_levels()
        for bom in levels:
            if (not bom.active or bom.type != 'normal' or not bom.product_id.is_storable or bom.product_id.tracking != 'lot'
                    or not bom.bom_line_ids or not bom.operation_ids or not bom.code or bom.uom_id != bom.product_id.uom_id
                    or bom.byproduct_ids):
                raise UserError(_('%s needs a versioned recipe with components and operations, lot tracking, matching units '
                                  'and no by-products.', bom.product_id.display_name))
        return levels

    def action_submit(self):
        levels = self._check_levels()
        result = super().action_submit()
        self._set_change(dict(level_ids=[fields.Command.set(levels.ids)]))
        return result

    def _buckets(self):
        return super()._buckets() + [(part, part._workshop_orders(), part.quantity) for part in self.parts.filtered('open')]

    def _open_orders(self):
        return self.orders.filtered(lambda order: order.state not in ('done', 'cancel'))

    def _part_needs(self):
        """Units each sub-assembly recipe still lacks: needed, less reserved stock, less what is already being made."""
        needs, orders = {}, self._open_orders()
        orders.action_assign()
        for move in orders.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')):
            bom = move.bom_line_id.fabrication_bom_id
            if bom:
                missing = move.uom_id._compute_quantity(move.product_uom_qty - move.quantity, bom.uom_id, round=False)
                needs[bom] = needs.get(bom, 0) + missing
        for order in orders.filtered('fabrication_part_id'):
            if order.bom_id in needs:
                needs[order.bom_id] -= order.product_qty
        return {bom: bom.uom_id.round(left) for bom, left in needs.items() if bom.uom_id.compare(left, 0) > 0}

    def _make_parts(self):
        """Start what is missing, level by level. Asking again starts nothing twice."""
        made = self.env['jakh.fabrication.part']
        needs = self._part_needs()
        while needs:
            for bom, quantity in needs.items():
                made |= made._start(self, bom, quantity)
            self.invalidate_recordset(['orders'])
            needs = self._part_needs()
        return made

    def action_parts(self):
        batch = authorise(self, ['group_manager', 'group_production'])
        batch._check_stage(batch._open_stage())
        batch._make_parts()
        if not batch.parts:
            raise UserError(_('The approved recipe has no sub-assembly to make.'))
        return dict(type='ir.actions.act_window', name=_('Sub-assemblies'), res_model='jakh.fabrication.part',
                    view_mode='list,form', domain=[('release_id', '=', self.id)])


    def action_alternate(self):
        batch = authorise(self, ['group_manager', 'group_production'])
        batch._check_stage(batch._open_stage())
        choices = self.env['jakh.fabrication.substitution'].new(dict(release_id=self.id)).choice_orders
        if not choices:
            raise UserError(_('Alternates can change only before the components are inspected.'))
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.substitution', name=_('Use an alternate'),
                    views=[(False, 'form')], target='new', context=dict(
                        default_release_id=self.id, default_production_id=choices.ids[0] if len(choices) == 1 else False))


class Substitution(models.Model):
    """Who used an approved alternate, for how much and why. The swap itself is a planned component move."""
    _name = 'jakh.fabrication.substitution'
    _description = 'Alternate used'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict',
                                 index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    production_id = fields.Many2one('mrp.production', required=True, check_company=True, ondelete='restrict',
                                    string='Production order')
    alternate_id = fields.Many2one('jakh.fabrication.alternate', required=True, ondelete='restrict', string='Approved alternate')
    quantity = fields.Float(required=True, digits='Product Unit', string='Component quantity replaced')
    reason = fields.Char(required=True, string='Reason')
    move_id = fields.Many2one('stock.move', readonly=True, ondelete='set null', string='Component move')
    undone_by = fields.Many2one('res.users', readonly=True, string='Undone by')
    choice_orders = fields.Many2many('mrp.production', compute='_choices', compute_sudo=True, string='Orders to choose from')
    choice_alternates = fields.Many2many('jakh.fabrication.alternate', compute='_choices', compute_sudo=True,
                                         string='Alternates to choose from')

    @api.depends('release_id', 'production_id')
    def _choices(self):
        for row in self:
            batch = row.release_id
            unchecked = self.env['mrp.production']
            for holder, orders, _quantity in batch._buckets() if batch.production_id else []:
                if not holder.checked_by:
                    unchecked |= orders.filtered(lambda order: order.state not in ('done', 'cancel')
                                                 and order.bom_id.fabrication_alternate_ids)
            row.choice_orders = unchecked
            row.choice_alternates = row.production_id.bom_id.fabrication_alternate_ids

    def _open_batch(self):
        """The batch, with its material still open. An inspector's check fixes the components."""
        self.ensure_one()
        batch = authorise(self.release_id, ['group_manager', 'group_production'])
        batch._check_stage(batch._open_stage())
        row = self.sudo()
        if row.production_id not in row.choice_orders:
            raise UserError(_('Alternates can change only before the components are inspected.'))
        return batch

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_manager', 'group_production'])
        allowed = {'release_id', 'production_id', 'alternate_id', 'quantity', 'reason'}
        if any(set(vals) - allowed for vals in vals_list) or any(
                'default_' + name in self.env.context for name in set(self._fields) - allowed):
            raise AccessError(_('Alternates are recorded by workflow.'))
        rows = super().create(vals_list)
        for row in rows:
            batch = row._open_batch()
            line = row.alternate_id.sudo().bom_line_id
            order = row.sudo().production_id
            unit = line.product_id.uom_id
            if (row.alternate_id not in row.sudo().choice_alternates or not (row.reason or '').strip()
                    or not math.isfinite(row.quantity) or unit.compare(row.quantity, 0) <= 0):
                raise UserError(_('Choose an approved alternate, a quantity above zero and a reason.'))
            row.sudo()._change_component(order, line, -row.quantity)
            values = order._get_move_raw_values(
                row.alternate_id.product_id, row.quantity * row.alternate_id.ratio, row.alternate_id.product_id.uom_id,
                operation_id=line.operation_id.id)
            move = self.env['stock.move'].sudo().with_context(_fabrication_swap=_SWAP).create(
                dict(values, fabrication_alternate_id=row.alternate_id.id))
            move._action_confirm(merge=False)
            super(Substitution, row.sudo()).write(dict(move_id=move.id))
            batch._check_orders()
        return rows

    def write(self, vals):
        raise AccessError(_('Alternates are recorded by workflow.'))

    def unlink(self):
        raise AccessError(_('Alternates are recorded by workflow.'))

    def _change_component(self, order, line, change):
        """Add to or take from the planned quantity of one approved component."""
        move = order.move_raw_ids.filtered(lambda row: row.bom_line_id == line and row.state not in ('done', 'cancel'))[:1]
        moves = self.env['stock.move'].with_context(no_procurement=True)
        unit = line.product_id.uom_id
        planned = move.uom_id._compute_quantity(move.product_uom_qty, unit, round=False) if move else 0
        left = planned + change
        if unit.compare(left, 0) < 0:
            raise UserError(_('Only %(left)s %(unit)s of this component can still be replaced.', left=planned, unit=unit.name))
        if move and unit.is_zero(left):
            self._drop(move)
        elif move:
            move._do_unreserve()
            moves.browse(move.id).product_uom_qty = unit._compute_quantity(left, move.uom_id, round=False)
        elif left:
            move = moves.create(order._get_move_raw_values(
                line.product_id, unit._compute_quantity(left, line.uom_id, round=False), line.uom_id,
                operation_id=line.operation_id.id, bom_line=line))
            move._action_confirm(merge=False)

    def _drop(self, move):
        """Remove a planned move. Left cancelled, Odoo would revive it in the next split of the order."""
        move._do_unreserve()
        move._action_cancel()
        move.unlink()

    def action_undo(self):
        batch = self._open_batch()
        row = self.sudo()
        lock_records(row, touch=True)
        if row.undone_by or not row.move_id or row.move_id.state in ('done', 'cancel'):
            raise UserError(_('This alternate was already undone.'))
        row._drop(row.move_id)
        row._change_component(row.production_id, row.alternate_id.bom_line_id, row.quantity)
        super(Substitution, row).write(dict(undone_by=self.env.uid))
        batch._check_orders()
        return True


class PartMove(models.Model):
    _inherit = 'stock.move'

    fabrication_alternate_id = fields.Many2one('jakh.fabrication.alternate', readonly=True, ondelete='restrict',
                                               index='btree_not_null', string='Approved alternate')

    @api.model_create_multi
    def create(self, vals_list):
        if (any(vals.get('fabrication_alternate_id') for vals in vals_list)
                or self.env.context.get('default_fabrication_alternate_id')) and not (
                    self.env.context.get('_fabrication_swap') is _SWAP or self.env.context.get('_fabrication_link') is _LINK):
            raise AccessError(_('Alternates are recorded by workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'fabrication_alternate_id' in vals:
            raise AccessError(_('Alternates are recorded by workflow.'))
        return super().write(vals)

    def _adjust_procure_method(self, picking_type_code=False):
        """A batch buys and makes its own components. Odoo's make-to-order routes would start loose orders beside it."""
        super()._adjust_procure_method(picking_type_code=picking_type_code)
        linked = self.env.context.get('_fabrication_link') is _LINK
        moves = self.filtered('raw_material_production_id')
        controlled = moves if linked else moves.filtered(lambda move: move.raw_material_production_id.sudo()._controlled())
        controlled.procure_method = 'make_to_stock'

    def _update_reserved_quantity_vals(self, need, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        recipe = self.sudo().raw_material_production_id and self.sudo().bom_line_id.fabrication_bom_id
        if recipe:
            self = self.with_context(_fabrication_recipe=recipe.id)  # noqa: PLW0642
        return super()._update_reserved_quantity_vals(need, location_id, lot_id, package_id, owner_id, strict)


class PartStock(models.Model):
    _inherit = 'stock.quant'

    def _gather(self, product_id, location_id, lot_id=None, package_id=None, owner_id=None, strict=False, qty=0):
        quants = super()._gather(product_id, location_id, lot_id, package_id, owner_id, strict, qty)
        recipe = self.env.context.get('_fabrication_recipe')
        if recipe and quants:
            made = quants.lot_id._made_to(self.env['mrp.bom'].browse(recipe))
            quants = quants.filtered(lambda quant: quant.lot_id in made)
        return quants


class PartLot(models.Model):
    _inherit = 'stock.lot'

    def _made_to(self, bom):
        """The lots produced only to this exact recipe."""
        if not self:
            return self
        self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'state'])
        self.env['stock.move'].flush_model(['production_id'])
        self.env['mrp.production'].flush_model(['bom_id'])
        self.env.cr.execute(SQL("""
            SELECT line.lot_id FROM stock_move_line line
              JOIN stock_move move ON move.id=line.move_id
              JOIN mrp_production made ON made.id=move.production_id
             WHERE line.lot_id=ANY(%s) AND line.state='done'
             GROUP BY line.lot_id HAVING bool_and(made.bom_id IS NOT DISTINCT FROM %s)
        """, self.ids, bom.id))
        return self.browse([row[0] for row in self.env.cr.fetchall()])


class PartOrder(models.Model):
    _inherit = 'mrp.production'

    fabrication_part_id = fields.Many2one('jakh.fabrication.part', readonly=True, copy=False, index='btree_not_null',
                                          check_company=True, ondelete='restrict', string='Sub-assembly')

    def _fabrication_links(self):
        return super()._fabrication_links() | {'fabrication_part_id'}

    def _get_consumption_issues(self):
        # The batch already compares every component, lot and approved alternate exactly.
        swapped = self.filtered(lambda order: order.move_raw_ids.fabrication_alternate_id)
        return super(PartOrder, self - swapped)._get_consumption_issues()
