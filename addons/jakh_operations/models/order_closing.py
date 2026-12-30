"""Closing the rest of a purchase order (30 December 2026).

A supplier delivers six of ten and the stores answer "No backorder". Stock, the supplier bill and accounting follow what
arrived, but the project budget still held the money for ten, the order never counted as complete, and a material plan
still counted the missing four as ordered.

Purchasing closes what will not come, with a reason. The closed quantity stands beside the ordered one: what was ordered,
its price and its approval never change. The money returns to the WBS line as a new fact of the cost ledger, any delivery
still open for the closed goods is cancelled, and nothing more can be received on them. When the stores decline a backorder,
purchasing gets a to-do on the order.

Goods only. A subcontract is reduced by an approved omission, and a hire ends when its hire-in is closed.
"""
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL, float_round

from odoo.addons.jakh_core.workflow import has_server_defaults
from ..services import commitment
from .hire_terms import TIME_BASED
from .procurement import lock_records, refuse_read_only, require_role

CLOSERS = ['group_procurement', 'group_manager']
OPEN = ('purchase', 'done')
REMINDER = 'jakh_operations.activity_order_rest'


class PurchaseRequest(models.Model):
    _inherit = 'jakh.purchase.request'

    def _jakh_free_reservation(self, amount):
        """Give back part of what this requisition holds of its WBS budget, so that another one can use it."""
        self.ensure_one()
        self._transition(reserved_amount=max(0.0, self.currency_id.round(self.reserved_amount - amount)))

    def _jakh_may_buy_again(self):
        """Nothing more comes from this requisition: it was cancelled, or the rest of its order was closed."""
        self.ensure_one()
        order = self.sudo().purchase_order_id
        return self.sudo().state == 'cancelled' or (
            order.jakh_has_closed and not order.jakh_can_close_rest and not order.order_line._jakh_open_receipts())


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    jakh_closed_quantity = fields.Float(
        string='Closed quantity', readonly=True, copy=False, digits=(16, 6), min_display_digits=2,
        help='Ordered, but closed by purchasing because it will not be delivered.')
    jakh_rejection_ids = fields.One2many('jakh.quality.rejection', 'purchase_line_id', string='Rejected goods', readonly=True)
    jakh_rest_quantity = fields.Float(
        string='Not delivered', compute='_compute_jakh_rest_quantity', compute_sudo=True, digits=(16, 6), min_display_digits=2,
        help='Ordered and neither received nor closed. A replacement on its way for rejected goods is not counted.')

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_closed_quantity'}) or any('jakh_closed_quantity' in values for values in values_list):
            raise AccessError(_('Purchasing closes the rest of an order with its button.'))
        return super().create(values_list)

    def write(self, values):
        if 'jakh_closed_quantity' in values:
            raise AccessError(_('Purchasing closes the rest of an order with its button.'))
        if set(values) & {'product_qty', 'uom_id', 'product_id'} and self.filtered('jakh_closed_quantity'):
            raise UserError(_('Part of this line is closed. Order more on a new purchase order.'))
        return super().write(values)

    def _jakh_expected_quantity(self):
        """What this line still stands for: ordered, less what purchasing closed."""
        self.ensure_one()
        return float_round(self.product_qty - self.jakh_closed_quantity, precision_digits=6)

    def _jakh_goods_lines(self):
        hired = self.filtered(lambda line: line.jakh_request_line_id.jakh_acquisition in TIME_BASED)
        return self.filtered(lambda line: line.product_id.type == 'consu') - self._jakh_service_lines() - hired

    def _jakh_open_receipts(self):
        return self.move_ids.filtered(lambda move: move.state not in ('done', 'cancel') and move.picking_type_id.code in ('incoming', 'dropship')
                                      and not move._is_purchase_return())

    def _jakh_rest_undecided(self):
        """No delivery is open for the rest of these lines, and no rejected goods of theirs are being settled."""
        return self.filtered(lambda line: not line._jakh_open_receipts()
                             and not line.jakh_rejection_ids.filtered(lambda row: row.state not in ('draft', 'done')))

    @api.depends('product_qty', 'uom_id', 'product_id', 'jakh_closed_quantity', 'qty_received', 'order_id.state',
                 'move_ids.state', 'move_ids.product_uom_qty', 'move_ids.jakh_quality_rejection_id')
    def _compute_jakh_rest_quantity(self):
        goods = self._jakh_goods_lines()
        for line in self:
            rest = 0
            if line in goods and line.order_id.state in OPEN:
                replaced = line._jakh_open_receipts().filtered('jakh_quality_rejection_id')
                rest = float_round(line._jakh_expected_quantity() - line.qty_received - sum(
                    move.uom_id._compute_quantity(move.product_uom_qty, line.uom_id, round=False) for move in replaced), precision_digits=6)
            line.jakh_rest_quantity = rest if rest > 0 and line.uom_id.compare(rest, 0) > 0 else 0

    def _jakh_close(self):
        """Close what is not delivered of this line, checked and locked by the caller. Returns what was closed, in words."""
        self.ensure_one()
        rest, before = self.jakh_rest_quantity, self._jakh_expected_quantity()
        if self.uom_id.compare(self.qty_invoiced, self.qty_received) > 0:
            raise UserError(_('%s is billed for more than arrived. Correct the draft bill or record the credit note of the supplier first.',
                              self.product_id.display_name))
        super(PurchaseOrderLine, self).write({'jakh_closed_quantity': float_round(self.jakh_closed_quantity + rest, precision_digits=6)})
        source = self.jakh_request_line_id
        if source:
            self._jakh_free_commitment(source, rest, before)
        else:
            self._jakh_sync_direct_commitment()
        self.sudo()._jakh_open_receipts().filtered(lambda move: not move.jakh_quality_rejection_id)._action_cancel()
        return '%s, %g %s' % (self.product_id.display_name, rest, self.uom_id.name)

    def _jakh_free_commitment(self, source, rest, before):
        """The approved commitment of a requisition stays; what is no longer owed is taken off it by a fact of its own."""
        Entry, request = self.env['jakh.project.control.entry'], source.request_id
        cost = request.cost_ids.filtered(lambda row: row.line_id == source)
        places = request.currency_id.decimal_places
        committed, left = (commitment([{'quantity': quantity, 'unit_price': cost.unit_price}], places, translate=self.env._)
                           for quantity in (before, self._jakh_expected_quantity()))
        if committed == left:
            return
        # The key ends as a cancellation's does, so that reports read the source of an older commitment through it.
        ending = ':commitment_reversal:%s' % cost.id
        earlier = Entry.sudo().search_count([('source_model', '=', request._name), ('source_id', '=', request.id), ('source_key', '=like', '%' + ending)])
        Entry._record(
            name=_('%s, rest closed', self.order_id.name), company=request.company_id, project=request.project_id, wbs=request.wbs_id,
            entry_type='commitment', amount=left - committed, quantity=-rest, source_model=request._name, source_id=request.id,
            source_key='%s:%s:closed_%d%s' % (request._name, request.id, earlier + 1, ending), entry_date=fields.Date.context_today(self),
            partner=request.supplier_id, contract=source.contract_line_id.contract_id, contract_line=source.contract_line_id,
            location=source.location_id, discipline=source.discipline_id, reverses='%s:%s:approved_commitment' % (cost._name, cost.id),
            notes=_('Ordered goods that will not be delivered.'))
        request._jakh_free_reservation(float(committed - left))


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    jakh_has_closed = fields.Boolean(string='Rest closed', compute='_compute_jakh_rest', compute_sudo=True)
    jakh_can_close_rest = fields.Boolean(string='Rest can be closed', compute='_compute_jakh_rest', compute_sudo=True)
    jakh_rest_waiting = fields.Boolean(string='Rest to close', compute='_compute_jakh_rest', compute_sudo=True, search='_search_jakh_rest_waiting',
                                       help='Part of the order did not arrive and no delivery is open for it.')

    @api.depends('state', 'order_line.jakh_closed_quantity', 'order_line.jakh_rest_quantity', 'order_line.move_ids.state',
                 'order_line.jakh_rejection_ids.state')
    def _compute_jakh_rest(self):
        for order in self:
            rest = order._jakh_rest_lines()
            order.jakh_has_closed = any(order.order_line.mapped('jakh_closed_quantity'))
            order.jakh_can_close_rest = bool(rest)
            order.jakh_rest_waiting = bool(rest._jakh_rest_undecided())

    @api.depends('jakh_rest_waiting')
    def _compute_receipt_status(self):
        """The standard status asks only whether a delivery is open. Goods that never came are not "Fully Received"."""
        super()._compute_receipt_status()
        self.filtered(lambda order: order.receipt_status == 'full' and order.jakh_rest_waiting).receipt_status = 'partial'

    def _jakh_rest_lines(self):
        """Lines with goods that did not arrive, once something did. An order without any delivery is cancelled instead."""
        self.ensure_one()
        if not self.order_line.move_ids.filtered(lambda move: move.state == 'done'):
            return self.order_line.browse()
        return self.order_line.filtered('jakh_rest_quantity')

    @api.model
    def _search_jakh_rest_waiting(self, operator, value):
        if operator != 'in':
            return NotImplemented
        self.env['purchase.order.line'].flush_model(['order_id', 'product_qty', 'qty_received', 'jakh_closed_quantity'])
        self.flush_model(['state'])
        short = self.env.execute_query(SQL("""
            SELECT DISTINCT line.order_id FROM purchase_order_line line JOIN purchase_order po ON po.id = line.order_id
             WHERE po.state IN %s AND line.product_qty > COALESCE(line.qty_received, 0) + COALESCE(line.jakh_closed_quantity, 0)""", OPEN))
        waiting = self.sudo().browse(row[0] for row in short).filtered('jakh_rest_waiting')
        if True in value and False in value:
            return [(1, '=', 1)]
        return [('id', 'in' if True in value else 'not in', waiting.ids)]

    def action_jakh_close_rest(self):
        self.ensure_one()
        require_role(self.env, CLOSERS)
        self.check_access('write')
        lines = self.sudo()._jakh_rest_lines()
        if not lines:
            raise UserError(_('Nothing is left to close on this order.'))
        closing = self.env['jakh.order.closing'].create({'order_id': self.id, 'line_ids': [fields.Command.set(lines.ids)]})
        return {'type': 'ir.actions.act_window', 'res_model': closing._name, 'res_id': closing.id, 'name': _('Close the rest of the order'),
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _jakh_close_rest(self, lines, reason):
        """Close what is not delivered of ``lines``. The caller chooses the lines; the quantities are read here, under lock."""
        self.ensure_one()
        refuse_read_only(self.env)
        require_role(self.env, CLOSERS)
        self.check_access('write')
        if self.company_id not in self.env.companies:
            raise AccessError(_('Select the company of the order before acting.'))
        reason = (reason or '').strip()
        if not reason:
            raise UserError(_('Give the reason why the rest will not come.'))
        wbs = self.env['jakh.wbs'].union(*(target[1] for target in (line._jakh_cost_target() for line in lines) if target))
        wbs.project_id._jakh_assert_open()
        lock_records(lines.jakh_request_line_id.request_id, budget=True, touch=True)
        lock_records(wbs, budget=True)
        lock_records(lines, budget=True, touch=True)
        lines &= self.sudo()._jakh_rest_lines().with_env(self.env)
        if not lines:
            raise UserError(_('Nothing is left to close on this order.'))
        closed = [line._jakh_close() for line in lines]
        note = _('Closed, will not be delivered: %(lines)s. Reason: %(reason)s', lines='; '.join(closed), reason=reason)
        self.message_post(body=note)
        for request in lines.jakh_request_line_id.request_id:
            request.message_post(body='%s: %s' % (self.name, note))
        self.env['jakh.audit.event']._append(self.company_id, 'purchase.rest_closed', self, {
            'reason': reason, 'closed': {str(line.id): line.jakh_closed_quantity for line in lines}})
        self._jakh_remind_rest()
        return True

    def _jakh_remind_rest(self):
        """A to-do for the buyer while part of an order did not arrive and no delivery is open for it; gone once it is settled."""
        for order in self.sudo():
            asked = order.activity_search([REMINDER])
            if asked and not order.jakh_rest_waiting:
                asked.unlink()
            elif order.jakh_rest_waiting and not asked:
                for user in order._jakh_closers():
                    order.activity_schedule(REMINDER, user_id=user.id, note=order.with_context(lang=user.lang)._jakh_rest_note())

    def _jakh_rest_note(self):
        return '; '.join(_('%(product)s: %(rest)s of %(ordered)s %(unit)s missing', product=line.product_id.display_name,
                           rest='%g' % line.jakh_rest_quantity, ordered='%g' % line.product_qty, unit=line.uom_id.name)
                         for line in self._jakh_rest_lines()._jakh_rest_undecided())

    def _jakh_closers(self):
        """The buyer of the order, or everyone who buys for its company when the buyer cannot close it."""
        self.ensure_one()

        def able(user):
            return (user.active and self.company_id in user.company_ids and any(user.has_group('jakh_core.' + name) for name in CLOSERS)
                    and self.with_user(user).has_access('write'))
        if able(self.user_id):
            return self.user_id
        for name in CLOSERS:
            people = self.env.ref('jakh_core.' + name).sudo().user_ids.filtered(able)[:10]
            if people:
                return people
        return self.env['res.users']


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _action_done(self, cancel_backorder=False):
        orders = self.sudo().purchase_line_id.order_id
        done = super()._action_done(cancel_backorder=cancel_backorder)
        orders._jakh_remind_rest()
        return done

    def _action_cancel(self):
        orders = self.sudo().purchase_line_id.order_id
        result = super()._action_cancel()
        orders._jakh_remind_rest()
        return result


class QualityRejection(models.Model):
    _inherit = 'jakh.quality.rejection'

    def _close(self):
        super()._close()
        self.sudo().purchase_line_id.order_id._jakh_remind_rest()


class OrderClosing(models.TransientModel):
    _name = 'jakh.order.closing'
    _description = 'Close the rest of a purchase order'

    order_id = fields.Many2one('purchase.order', string='Purchase order', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='order_id.currency_id')
    line_ids = fields.Many2many('purchase.order.line', string='Goods that will not come', domain="[('order_id', '=', order_id)]")
    delivery_open = fields.Boolean(string='Delivery still open', compute='_compute_effect', compute_sudo=True)
    amount = fields.Monetary(string='Freed in the project budget', compute='_compute_effect', compute_sudo=True)
    reason = fields.Char(string='Reason')

    @api.depends('line_ids')
    def _compute_effect(self):
        for row in self:
            row.delivery_open = bool(row.line_ids._jakh_open_receipts().filtered(lambda move: not move.jakh_quality_rejection_id))
            row.amount = sum(line.price_subtotal * line.jakh_rest_quantity / line.product_qty for line in row.line_ids
                             if line.product_qty and line._jakh_cost_target())

    def action_close(self):
        self.ensure_one()
        if self.line_ids.order_id - self.order_id:
            raise UserError(_('Choose lines of this order.'))
        self.order_id._jakh_close_rest(self.line_ids, self.reason)
        return {'type': 'ir.actions.act_window_close'}
