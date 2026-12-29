"""Take back a completed production order: the units leave stock and their components return.

For units that were recorded by mistake, or that the workshop really took apart. One person asks and Finance
decides, because the labour and overhead are lost. Odoo's own disassembly posts it. The order stays on record, and
a new one makes the approved quantity again from inspected components.
"""
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import _LINK, _POST, authorise, require_fabrication
from .loss import CHARGES, usual_charge
from .scrap import CAUSES

REQUESTERS = ['group_manager', 'group_production']
REASONS = [('mistake', 'Recorded by mistake'), ('dismantled', 'Taken apart in the workshop')]


class _ReversalPass:
    """In-process permission to take back the lots of one order. A remote caller can only send plain values."""
    __slots__ = ('lots',)

    def __init__(self, lots):
        self.lots = frozenset(lots.ids)


def _pass(env):
    token = env.context.get('_fabrication_reversal')
    return token if isinstance(token, _ReversalPass) else None


class Reversal(models.Model):
    _name = 'jakh.fabrication.reversal'
    _inherit = ['mail.thread']
    _description = 'Reversed production'
    _order = 'id desc'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='restrict', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    production_id = fields.Many2one('mrp.production', required=True, check_company=True, ondelete='restrict',
                                    string='Completed order')
    product_id = fields.Many2one(related='production_id.product_id', string='Product')
    lot_ids = fields.Many2many('stock.lot', readonly=True, string='Lots taken back')
    quantity = fields.Float(readonly=True, digits=(16, 6), min_display_digits=2, string='Units')
    reason = fields.Selection(REASONS, required=True, string='Reason')
    cause = fields.Selection(CAUSES, string='Cause')
    note = fields.Char(required=True, string='What happened')
    state = fields.Selection([('requested', 'Awaiting decision'), ('posted', 'Reversed'), ('refused', 'Refused')],
                             default='requested', readonly=True, required=True, tracking=True, string='Stage')
    charge = fields.Selection(CHARGES, tracking=True, string='Lost labour and overhead borne by')
    usual = fields.Selection(CHARGES, compute='_usual', string='Usually borne by')
    decision_note = fields.Char(tracking=True, string='Decision note')
    decided_by = fields.Many2one('res.users', readonly=True, tracking=True, string='Decided by')
    posted_on = fields.Datetime(readonly=True, string='Reversed on')
    unbuild_id = fields.Many2one('mrp.unbuild', readonly=True, copy=False, ondelete='restrict', string='Disassembly order')
    new_order_id = fields.Many2one('mrp.production', readonly=True, copy=False, check_company=True, ondelete='restrict',
                                   string='New order')
    choice_orders = fields.Many2many('mrp.production', compute='_choices', compute_sudo=True, string='Orders to choose from')
    _one_active = models.UniqueIndex("(production_id) WHERE state != 'refused'", 'This order already has a reversal.')

    @api.depends('production_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = _('Reversal of %s', row.production_id.name or '')

    @api.depends('cause', 'reason')
    def _usual(self):
        for row in self:
            row.usual = usual_charge(row.cause) or 'company'

    @api.depends('release_id')
    def _choices(self):
        for row in self:
            batch = row.release_id
            row.choice_orders = batch._reversible_orders() if batch else False

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, REQUESTERS)
        allowed = {'release_id', 'production_id', 'reason', 'cause', 'note'}
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Reversals are controlled by workflow.'))
            batch = authorise(self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), REQUESTERS, 'read')
            refuse_read_only(self.env)
            batch._check_stage(batch._open_stage())
            order = self.env['mrp.production'].sudo().browse(vals.get('production_id') or []).exists()
            if not (vals.get('note') or '').strip():
                raise UserError(_('Record what happened.'))
            lots = batch._check_reversible(order)
            rows |= self.browse(super().create(dict(
                vals, release_id=batch.id, note=vals['note'].strip(), lot_ids=[Command.set(lots.ids)],
                quantity=order.uom_id._compute_quantity(order.qty_produced, order.product_id.uom_id))).ids)
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_finance'])
        lock_records(self, touch=True)
        if set(vals) - {'charge', 'decision_note'} or any(row.state != 'requested' for row in self):
            raise AccessError(_('Reversals are controlled by workflow.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Reversals are controlled by workflow.'))

    def _set(self, vals):
        return super().write(vals)

    def _decide(self):
        """Lock the batch first, then this record. Every path uses the same order."""
        batch = self.release_id
        batch._check_stage(batch._open_stage())
        lock_records(self, touch=True)
        if self.state != 'requested':
            raise UserError(_('This reversal has already been decided.'))
        if self.env.user == self.create_uid:
            raise AccessError(_('A different person must decide this reversal.'))
        return batch

    def action_refuse(self):
        self = authorise(self, ['group_finance'])  # noqa: PLW0642
        self._decide()
        if not (self.decision_note or '').strip():
            raise UserError(_('Record why the reversal is refused.'))
        return self._set(dict(state='refused', decided_by=self.env.uid))

    def action_post(self):
        self = authorise(self, ['group_finance'])  # noqa: PLW0642
        if self.state == 'posted':
            return True
        batch = self._decide()
        if not self.charge:
            raise UserError(_('Choose who bears the cost.'))
        self.project_id._jakh_assert_open()
        order = self.production_id
        lots = batch._check_reversible(order, but=self)
        if lots != self.lot_ids or order.product_id.uom_id.compare(
                order.uom_id._compute_quantity(order.qty_produced, order.product_id.uom_id), self.quantity):
            raise UserError(_('The stock changed. Refuse this request and ask again.'))
        holder = batch._order_holder(order)
        batch._free_units(order, lots)
        unbuild = self._take_apart(order, lots)
        self._set(dict(state='posted', decided_by=self.env.uid, posted_on=fields.Datetime.now(), unbuild_id=unbuild.id))
        order._set_reversed(self)
        self.env.invalidate_all()
        again = batch._make_again(holder, order)
        self._set(dict(new_order_id=again.id))
        moves = unbuild.produce_line_ids.filtered(lambda move: move.product_id == order.product_id)
        loss = self.env['jakh.fabrication.loss']._open(dict(
            release_id=batch.id, reversal_id=self.id, production_id=order.id, unbuild_id=unbuild.id, move_id=moves[:1].id,
            charge=self.charge, note=(self.decision_note or '').strip() or self.note))
        if loss:
            loss.action_post()
        self.env.invalidate_all()
        return True

    def _take_apart(self, order, lots):
        """Odoo's own disassembly, checked line by line against the order."""
        native = self.env['mrp.unbuild'].with_company(self.company_id).with_context(
            _fabrication_posting=_POST, _fabrication_reversal=_ReversalPass(
                order.move_finished_ids.filtered(lambda move: move.state == 'done').move_line_ids.lot_id
                | order.move_raw_ids.filtered(lambda move: move.state == 'done').move_line_ids.lot_id))
        unbuild = native.create(dict(
            mo_id=order.id, product_id=order.product_id.id, lot_ids=[Command.set(lots.ids)], product_qty=order.qty_produced,
            uom_id=order.uom_id.id, company_id=self.company_id.id, location_id=order.location_dest_id.id,
            location_dest_id=order.location_src_id.id))
        unbuild.action_unbuild()
        unbuild = self.env['mrp.unbuild'].browse(unbuild.id)

        def balance(moves):
            found = {}
            for line in moves.filtered(lambda move: move.state == 'done').move_line_ids.filtered(lambda line: line.quantity > 0):
                key = line.product_id, line.lot_id
                found[key] = found.get(key, 0) + line.quantity_product_uom
            return found
        # Odoo links both sides of a disassembly by the same field. The original movement tells them apart.
        taken = unbuild.produce_line_ids.filtered(lambda move: move.origin_returned_move_id.production_id == order)
        for before, after in ((order.move_finished_ids, taken), (order.move_raw_ids, unbuild.produce_line_ids - taken)):
            before, after = balance(before), balance(after)
            if unbuild.state != 'done' or set(before) != set(after) or any(
                    product.uom_id.compare(quantity, after[product, lot]) for (product, lot), quantity in before.items()):
                raise UserError(_('The disassembly did not match this order. Nothing was posted.'))
        return unbuild

    def action_open_batch(self):
        self.ensure_one()
        return form_action(self.release_id)


class ReversedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    reversals = fields.One2many('jakh.fabrication.reversal', 'release_id', readonly=True, string='Reversed production')

    def _order_holder(self, order):
        """The approved quantity that this order belongs to."""
        self.ensure_one()
        if order in self._workshop_orders():
            return self
        return (self.replacements.filtered(lambda row: order in row._workshop_orders())
                or self.parts.filtered(lambda row: order in row._workshop_orders()))

    def _reversible_orders(self, but=False):
        """Completed orders of the current revision whose units have no final decision or other request."""
        done = self.orders.filtered(lambda order: order.state == 'done' and not order._returns_units()
                                    and not order.fabrication_reversal_id)
        judged = self.inspections.filtered(lambda item: item.result in ('pass', 'reject')).lot_id
        waiting = self.reversals.filtered(lambda row: row.state == 'requested' and row != but).production_id
        return done.filtered(lambda order: order not in waiting and self._order_holder(order)
                             and not order._fabrication_output().lot_id & judged)

    def _check_reversible(self, order, but=False):
        """Everything the order made is still here, untouched, and nobody has judged it."""
        self.ensure_one()
        if not order or order not in self._reversible_orders(but):
            raise UserError(_('Choose a completed order of the current revision whose units have no final decision.'))
        lots = order._fabrication_output().lot_id
        if len(lots) != 1:
            raise UserError(_('This order made several lots. Reject them one by one instead.'))
        if self.reworks.filtered(lambda row: row.lot_id in lots and row.state in ('requested', 'approved')):
            raise UserError(_('This lot was reworked or waits for rework. It can no longer be reversed.'))
        scraps = self.env['jakh.fabrication.scrap']
        made = {}
        for line in order.move_finished_ids.filtered(lambda move: move.state == 'done').move_line_ids:
            made[line.product_id, line.lot_id] = made.get((line.product_id, line.lot_id), 0) + line.quantity_product_uom
        for (product, lot), quantity in made.items():
            if product.uom_id.compare(scraps._free(self, product, lot, order.location_dest_id), quantity):
                raise UserError(_('Every unit and offcut of this order must still be in the workshop. Check %s.', lot.name))
        return lots

    def _free_units(self, order, lots):
        """Sub-assemblies may already be set aside for the units of this batch. Release them and check again."""
        lines = self.orders.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')).move_line_ids.filtered(
            lambda line: line.lot_id in lots)
        if lines:
            lines.move_id.picked = False
            lines.move_id._do_unreserve()
            self._repeat_component_check(order.product_id)

    def _make_again(self, holder, order):
        """A new order for the same approved quantity. Its components are inspected again."""
        links = {name: order[name].id for name in order._fabrication_links() if order[name]}
        again = self._controlled_order(order.bom_id, order.product_qty, **links)
        values = dict(checked_by=False, checked_lines=False, check_reference=False)
        if 'check_log' in holder._fields:
            values['check_log'] = holder._logged_check()
        if holder.production_id == order:
            values['production_id'] = again.id
        holder._set_change(values)
        return again

    def action_reverse(self):
        batch = authorise(self, REQUESTERS, 'read')
        batch._check_stage(batch._open_stage())
        orders = batch._reversible_orders()
        if not orders:
            raise UserError(_('No completed order can be reversed. Units with a final decision are rejected or scrapped instead.'))
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.reversal', name=_('Reverse production'),
                    views=[(False, 'form')], target='new', context=dict(
                        default_release_id=self.id, default_production_id=orders.id if len(orders) == 1 else False))


class ReversedOrder(models.Model):
    _inherit = 'mrp.production'

    fabrication_reversal_id = fields.Many2one('jakh.fabrication.reversal', readonly=True, copy=False, index='btree_not_null',
                                              check_company=True, ondelete='restrict', string='Reversal')

    @api.model_create_multi
    def create(self, vals_list):
        if 'default_fabrication_reversal_id' in self.env.context or any(
                vals.get('fabrication_reversal_id') or vals.get('fabrication_loss') and self.env.context.get('_fabrication_link') is not _LINK
                for vals in vals_list):
            raise AccessError(_('Reversals are controlled by workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if {'fabrication_reversal_id', 'fabrication_loss'} & set(vals):
            raise AccessError(_('Reversals are controlled by workflow.'))
        return super().write(vals)

    def _set_reversed(self, reversal):
        return super().write(dict(fabrication_reversal_id=reversal.id))

    def _standing(self):
        """Orders whose output still counts."""
        return self.filtered(lambda order: not order.fabrication_reversal_id)

    def _check_fabrication_post(self, release, holder, orders, quantity):
        gone = release.reversals.filtered(lambda row: row.state == 'posted').lot_ids
        if any((order.lot_producing_ids | order.move_finished_ids.move_line_ids.lot_id) & gone for order in self & orders):
            raise UserError(_('Use a new output lot. The number of a reversed unit stays with its history.'))
        return super()._check_fabrication_post(release, holder, orders, quantity)


class ReversalLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _held_fabrication_lots(self, lots):
        held, token = super()._held_fabrication_lots(lots), _pass(self.env)
        return held - token.lots if token else held

    def _check_fabricated_arrivals(self):
        """Sub-assemblies return in exactly the quantity this order used."""
        token = _pass(self.env)
        loose = self.filtered(lambda line: line.lot_id.id not in token.lots) if token else self
        return super(ReversalLine, loose)._check_fabricated_arrivals()
