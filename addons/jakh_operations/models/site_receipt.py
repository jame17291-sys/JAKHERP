"""Site receipt (goods received) entered on a phone and validated in stores.

The site engineer confirms what arrived against a released project requisition
and photographs the delivery note. Stock does not move until a storekeeper
validates the receipt: the native Validate button then applies the existing
purchase-quantity and receipt controls (material_matching.py), and any
shortfall stays open as a backorder. The engineer needs no stock rights; the
open receipt is read server-side when the site receipt is created.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_core.workflow import has_server_defaults

STORES = ('jakh_core.group_storekeeper', 'jakh_core.group_manager', 'stock.group_stock_manager')
_INTERNAL = object()


class SiteReceipt(models.Model):
    _name = 'jakh.site.receipt'
    _description = 'Site receipt (goods received)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'received_on desc, id desc'

    name = fields.Char(readonly=True, copy=False, default='/')
    request_id = fields.Many2one('jakh.purchase.request', string='Project requisition', required=True, check_company=True,
                                 ondelete='restrict', index=True, domain=[('state', '=', 'released')], tracking=True)
    project_id = fields.Many2one(related='request_id.project_id', store=True, index=True)
    company_id = fields.Many2one(related='request_id.company_id', store=True, index=True)
    supplier_name = fields.Char(string='Supplier', readonly=True)
    # Preserve the signed snapshot for audit. Show the current vendor only
    # while the request still points to the same order and receipt.
    current_supplier = fields.Char(string='Supplier', compute='_compute_current_supplier', compute_sudo=True)

    @api.depends('supplier_name', 'order_reference', 'request_id.purchase_order_id.partner_id.name',
                 'request_id.purchase_order_id.name', 'picking_id.partner_id')
    def _compute_current_supplier(self):
        for receipt in self:
            order = receipt.request_id.purchase_order_id
            same = (order and order.company_id == receipt.company_id and order.name == receipt.order_reference
                    and receipt.picking_id and receipt.picking_id.partner_id == order.partner_id)
            receipt.current_supplier = order.partner_id.name if same else receipt.supplier_name

    order_reference = fields.Char(string='Purchase order', readonly=True)
    picking_id = fields.Many2one('stock.picking', string='Stock receipt', readonly=True, copy=False, groups='stock.group_stock_user')
    delivery_note_ref = fields.Char(string='Delivery note number', tracking=True)
    received_on = fields.Date(string='Received on', required=True, default=fields.Date.context_today)
    line_ids = fields.One2many('jakh.site.receipt.line', 'receipt_id', string='Items received')
    photo_ids = fields.Many2many('ir.attachment', 'jakh_site_receipt_photo_rel', 'receipt_id', 'attachment_id',
                                 string='Delivery note photos')
    notes = fields.Text(string='Remarks (damage, shortages)')
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Waiting for stores'), ('validated', 'Received in stock')],
                             required=True, default='draft', readonly=True, tracking=True, string='Status')
    submitted_by = fields.Many2one('res.users', readonly=True, copy=False)
    submitted_at = fields.Datetime(readonly=True, copy=False)
    validated_by = fields.Many2one('res.users', readonly=True, copy=False)
    validated_at = fields.Datetime(readonly=True, copy=False)
    _server_fields = {'name', 'state', 'current_supplier', 'supplier_name', 'order_reference', 'picking_id', 'submitted_by', 'submitted_at',
                      'validated_by', 'validated_at'}

    @api.model_create_multi
    def create(self, vals_list):
        if has_server_defaults(self.env, self._server_fields) or any(set(vals) & self._server_fields for vals in vals_list):
            raise AccessError(self.env._('Site receipt status and stock links are set by the workflow.'))
        records = super().create(vals_list)
        for receipt in records:
            receipt._jakh_load_expected()
        claim_photos(records, 'photo_ids')
        return records

    def write(self, vals):
        if self.env.context.get('_jakh_site_receipt') is not _INTERNAL:
            if set(vals) & self._server_fields:
                raise AccessError(self.env._('Site receipt status and stock links are set by the workflow.'))
            if any(row.state != 'draft' for row in self):
                raise ValidationError(self.env._('A submitted site receipt is locked. Stores can return it to site.'))
            if 'request_id' in vals:
                raise ValidationError(self.env._('Create a new site receipt for another requisition.'))
        result = super().write(vals)
        if 'photo_ids' in vals:
            claim_photos(self, 'photo_ids')
        return result

    def unlink(self):
        if any(row.state != 'draft' for row in self):
            raise ValidationError(self.env._('Only draft site receipts can be deleted.'))
        return super().unlink()

    def _internal(self):
        return self.with_context(_jakh_site_receipt=_INTERNAL)

    def _jakh_load_expected(self):
        """Read the open receipt of the requisition's purchase order (server-side) and list its items."""
        self.ensure_one()
        request = self.request_id
        request.check_access('read')
        order = request.sudo().purchase_order_id
        picking = order.picking_ids.filtered(
            lambda p: p.picking_type_code == 'incoming' and p.state not in ('done', 'cancel'))[:1]
        moves = picking.move_ids.filtered(lambda move: move.state not in ('done', 'cancel'))
        if not (order and moves):
            raise ValidationError(self.env._('Nothing is waiting to be received for this requisition.'))
        sequence = self.env['ir.sequence'].sudo().next_by_code('jakh.site.receipt') or '/'
        self.sudo()._internal().write({'name': sequence, 'supplier_name': order.partner_id.display_name,
                                       'order_reference': order.name, 'picking_id': picking.id})
        self.env['jakh.site.receipt.line'].sudo().with_context(_jakh_site_receipt=_INTERNAL).create([{
            'receipt_id': self.id, 'move_id': move.id, 'product_id': move.product_id.id, 'uom_id': move.uom_id.id,
            'expected_qty': move.product_uom_qty, 'received_qty': move.product_uom_qty,
        } for move in moves])

    def _transition(self, expected, state, values=None):
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM jakh_site_receipt WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset(['state'])
        if self.state not in expected:
            raise ValidationError(self.env._('This action is not valid in the current workflow state.'))
        self._internal().write({'state': state, **(values or {})})
        self.env['jakh.audit.event']._append(self.company_id, 'site_receipt.' + state, self,
                                             {'lines': len(self.line_ids)})
        return True

    def action_submit(self):
        self.ensure_one()
        if not self.photo_ids:
            raise ValidationError(self.env._('Photograph the delivery note before submitting.'))
        if not self.delivery_note_ref:
            raise ValidationError(self.env._('Enter the delivery note number.'))
        if not any(line.received_qty > 0 for line in self.line_ids):
            raise ValidationError(self.env._('Enter the quantity received for at least one item.'))
        if any(line.received_qty < 0 or line.received_qty > line.expected_qty for line in self.line_ids):
            raise ValidationError(self.env._('Received quantities must be between zero and the quantity expected.'))
        # A short delivery is never accepted silently (finding 22, 18 December 2026 demo test).
        short = self.line_ids.filtered(lambda line: line.received_qty < line.expected_qty)
        if short and not (self.notes or '').strip() and not all((line.note or '').strip() for line in short):
            raise ValidationError(self.env._('Less arrived than expected for %s. Say why in the remarks or on the item before submitting.',
                                             ', '.join(short.mapped('product_id.display_name'))))
        if short:
            self.message_post(body=self.env._('Short delivery: %s. Remarks: %s',
                                              '; '.join('%s %s of %s %s' % (line.product_id.display_name, line.received_qty,
                                                                            line.expected_qty, line.uom_id.name or '')
                                                        for line in short),
                                              self.notes or '; '.join(short.mapped('note'))))
        return self._transition(('draft',), 'submitted', {'submitted_by': self.env.uid, 'submitted_at': fields.Datetime.now()})

    def _require_stores(self):
        if not any(self.env.user.has_group(group) for group in STORES):
            raise AccessError(self.env._('Only stores can validate or return a site receipt.'))

    def action_validate(self):
        """Stores: receive exactly the confirmed quantities with the native Validate button."""
        self.ensure_one()
        self._require_stores()
        if self.submitted_by == self.env.user and not self.env.user.has_group('jakh_core.group_manager'):
            raise AccessError(self.env._('Another person must validate the receipt you confirmed on site.'))
        # Stores act with their own stock rights; the link itself is read server-side.
        picking = self.sudo().picking_id.with_env(self.env)
        if picking.state in ('done', 'cancel'):
            raise ValidationError(self.env._('The stock receipt is no longer open.'))
        for line in self.line_ids:
            move = line.sudo().move_id.with_env(self.env)
            if move.picking_id != picking or move.state in ('done', 'cancel'):
                raise ValidationError(self.env._('The stock receipt changed after the site confirmation. Return it to site.'))
            move.write({'quantity': line.received_qty, 'picked': line.received_qty > 0})
        result = picking.button_validate()
        if isinstance(result, dict) and result.get('res_model') == 'stock.backorder.confirmation':
            # A shortfall stays open as a backorder for the next delivery.
            self.env['stock.backorder.confirmation'].with_context(result.get('context', {})).create(
                {'pick_ids': [(6, 0, picking.ids)]}).process()
        if picking.state != 'done':
            raise ValidationError(self.env._('The stock receipt could not be validated.'))
        return self._transition(('submitted',), 'validated', {'validated_by': self.env.uid, 'validated_at': fields.Datetime.now()})

    def action_return_to_site(self):
        self.ensure_one()
        self._require_stores()
        self.message_post(body=self.env._('Returned to site for correction.'))
        return self._transition(('submitted',), 'draft', {'submitted_by': False, 'submitted_at': False})


class SiteReceiptLine(models.Model):
    _name = 'jakh.site.receipt.line'
    _description = 'Site receipt item'

    receipt_id = fields.Many2one('jakh.site.receipt', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='receipt_id.company_id', store=True)
    move_id = fields.Many2one('stock.move', readonly=True, groups='stock.group_stock_user')
    product_id = fields.Many2one('product.product', string='Item', readonly=True)
    uom_id = fields.Many2one('uom.uom', string='Unit', readonly=True)
    expected_qty = fields.Float(string='Expected', readonly=True, digits='Product Unit')
    received_qty = fields.Float(string='Received', digits='Product Unit')
    note = fields.Char(string='Note')
    _server_fields = {'receipt_id', 'move_id', 'product_id', 'uom_id', 'expected_qty'}

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_jakh_site_receipt') is not _INTERNAL:
            raise AccessError(self.env._('Site receipt items come from the open stock receipt.'))
        return super().create(vals_list)

    def write(self, vals):
        if self.env.context.get('_jakh_site_receipt') is not _INTERNAL:
            if set(vals) & self._server_fields:
                raise AccessError(self.env._('Site receipt items come from the open stock receipt.'))
            if any(line.receipt_id.state != 'draft' for line in self):
                raise ValidationError(self.env._('A submitted site receipt is locked. Stores can return it to site.'))
        return super().write(vals)

    def unlink(self):
        if self.env.context.get('_jakh_site_receipt') is not _INTERNAL and any(line.receipt_id.state != 'draft' for line in self):
            raise ValidationError(self.env._('A submitted site receipt is locked. Stores can return it to site.'))
        return super().unlink()


class SiteAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        # Delivery-note and diary photos are locked once the record leaves draft.
        return {**super()._jakh_controlled_attachment_states(), 'jakh.site.receipt': ('draft',), 'jakh.site.diary': ('draft',)}
