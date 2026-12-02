"""Supplier responses are immutable evidence; procurement/Finance retain internal authority."""
import math
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import lock_records, require_role
from .external_scope import order_project, supplier_orders
from .portal import follow_up
from odoo.addons.jakh_core.workflow import has_server_defaults


def payment_label(env, invoice):
    if not invoice or invoice.state != 'posted':
        return env._('Not issued')
    return dict(invoice._fields['payment_state']._description_selection(invoice.env)).get(invoice.payment_state, env._('Unpaid'))


class SupplierSubmission(models.Model):
    _name = 'jakh.supplier.submission'
    _description = 'Supplier quotation, invoice or message'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    name = fields.Char(readonly=True)
    order_id = fields.Many2one('purchase.order', required=True, readonly=True, ondelete='restrict')
    project_id = fields.Many2one('project.project', required=True, readonly=True, ondelete='restrict')
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    partner_id = fields.Many2one(related='order_id.partner_id', store=True)
    kind = fields.Selection([('quote', 'Quotation and availability'), ('invoice', 'Supplier invoice'), ('message', 'Message')], required=True, readonly=True)
    reference = fields.Char(required=True, readonly=True)
    user_id = fields.Many2one('res.users', readonly=True)
    member_id = fields.Many2one('jakh.project.party.member', required=True, readonly=True)
    previous_id = fields.Many2one('jakh.supplier.submission', readonly=True, ondelete='restrict')
    valid_until = fields.Date(readonly=True)
    invoice_date = fields.Date(readonly=True)
    _one_resubmission = models.UniqueIndex('(previous_id) WHERE previous_id IS NOT NULL')
    comment = fields.Text(readonly=True)
    line_ids = fields.One2many('jakh.supplier.submission.line', 'submission_id', readonly=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Supplier files', readonly=True)
    state = fields.Selection([('submitted', 'Awaiting review'), ('accepted', 'Reviewed / accepted'), ('rejected', 'Revise and resubmit')], default='submitted', readonly=True,
                             tracking=True, string='Status')
    review_note = fields.Text(string='Reply / requested corrections')
    reviewed_by = fields.Many2one('res.users', readonly=True)
    reviewed_at = fields.Datetime(readonly=True)
    bill_id = fields.Many2one('account.move', string='Draft bill', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Submit supplier responses through the portal.'))

    @api.model
    def _submit(self, order, member, kind, reference, comment, lines=(), uploads=(), previous=None, valid_until=None, invoice_date=None):
        user = self.env.user
        if (not user.active or member.user_id != user or member not in self.env['jakh.project.party.member']._jakh_live()
                or not member._jakh_can('supplier', 'reviewer') or order not in supplier_orders(self.env)
                or order_project(order) != member.project_id):
            raise AccessError(_('Current supplier project access is required.'))
        lock_records(order.sudo())
        if kind not in ('quote', 'invoice', 'message') or not (reference or '').strip():
            raise ValidationError(_('Choose a response type and enter its reference.'))
        if kind == 'quote' and (order.state not in ('draft', 'sent') or not valid_until or valid_until < fields.Date.today()):
            raise ValidationError(_('Quote on an open RFQ with a future validity date.'))
        if kind == 'invoice' and (order.state != 'purchase' or not uploads or not invoice_date or invoice_date > fields.Date.today()):
            raise ValidationError(_('Submit a dated invoice file against a confirmed order.'))
        if kind == 'message' and not (comment or '').strip():
            raise ValidationError(_('Enter your message.'))
        if previous and self.sudo().search_count([('previous_id', '=', previous.id)]):
            raise ValidationError(_('This response already has a resubmission.'))
        if previous and (previous.order_id != order or previous.kind != kind or previous.member_id != member or previous.state != 'rejected'):
            raise ValidationError(_('Resubmit only your rejected response for this order.'))
        commands = []
        allowed = order.order_line.filtered(lambda l: not l.display_type)
        seen = set()
        for line, quantity, price, available, delivery in lines:
            if line not in allowed or line.id in seen or not all(math.isfinite(v) and v >= 0 for v in (quantity, price, available)) or quantity <= 0 or not delivery:
                raise ValidationError(_('Use each order line once, with positive quantity, non-negative price/availability and a delivery date.'))
            seen.add(line.id)
            commands.append(Command.create({'purchase_line_id': line.id, 'quantity': quantity, 'price': price,
                                             'available': available, 'delivery_date': delivery}))
        if kind != 'message' and not commands:
            raise ValidationError(_('Enter the quantities and prices for at least one order line.'))
        if kind == 'invoice' and self.sudo().search_count([('order_id', '=', order.id), ('kind', '=', 'invoice'),
                                                          ('reference', '=', reference.strip()), ('state', '!=', 'rejected')]):
            raise ValidationError(_('This invoice reference was already submitted.'))
        vals = {'order_id': order.id, 'project_id': member.project_id.id, 'kind': kind, 'reference': reference.strip()[:120],
                'comment': (comment or '').strip()[:4000], 'member_id': member.id, 'user_id': user.id,
                'previous_id': previous.id if previous else False, 'valid_until': valid_until, 'invoice_date': invoice_date, 'line_ids': commands}
        record = super(SupplierSubmission, self.sudo()).create(vals)
        super(SupplierSubmission, record).write({'name': 'SUP-%06d' % record.id})
        attachments = self.env['ir.attachment'].sudo()
        for name, raw, mimetype in uploads:
            attachments |= attachments.create({'name': name, 'raw': raw, 'mimetype': mimetype, 'public': False,
                                                 'res_model': self._name, 'res_id': record.id})
        super(SupplierSubmission, record).write({'attachment_ids': [Command.set(attachments.ids)]})
        self.env['jakh.audit.event'].sudo()._append(record.company_id, 'supplier.submitted', record, {'kind': kind, 'user_id': user.id})
        follow_up(record, order.user_id or member.project_id.user_id, _('Review supplier response %s', record.name))
        return record

    def write(self, vals):
        if set(vals) - {'review_note'} or self.filtered(lambda row: row.state != 'submitted'):
            raise AccessError(_('Supplier submissions are immutable; use the review actions or request a resubmission.'))
        require_role(self.env, ['group_manager', 'group_procurement', 'group_financial'])
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Keep the supplier response history.'))

    def _review(self, state):
        self.ensure_one()
        self.check_access('write')
        require_role(self.env, ['group_manager', 'group_procurement', 'group_financial'])
        lock_records(self)
        if self.state != 'submitted' or not (self.review_note or '').strip():
            raise UserError(_('Review a pending response and write a reply or correction instructions.'))
        super().write({'state': state, 'reviewed_by': self.env.uid, 'reviewed_at': fields.Datetime.now()})
        self.env['jakh.audit.event']._append(self.company_id, 'supplier.' + state, self, {})
        return True

    def action_accept(self):
        return self._review('accepted')

    def action_reject(self):
        return self._review('rejected')

    def action_apply_quote(self):
        self.ensure_one()
        require_role(self.env, ['group_manager', 'group_procurement'])
        self.check_access('write')
        lock_records(self)
        order = self.order_id
        lock_records(order)
        if self.kind != 'quote' or self.state != 'accepted' or order.state not in ('draft', 'sent') or self.valid_until < fields.Date.today():
            raise UserError(_('Apply a reviewed, valid quotation to an open RFQ.'))
        if order.jakh_request_id:
            raise UserError(_('This order follows an approved requisition. Revise and reapprove its quantities/prices using the supplier quotation as evidence.'))
        for line in self.line_ids:
            line.purchase_line_id.write({'product_qty': line.quantity, 'price_unit': line.price, 'date_planned': line.delivery_date})
        self.env['jakh.audit.event']._append(self.company_id, 'supplier.quote_applied', self, {'order_id': order.id})
        return True

    def action_prepare_bill(self):
        self.ensure_one()
        require_role(self.env, ['group_manager', 'group_financial'])
        self.check_access('write')
        lock_records(self)
        if self.kind != 'invoice' or self.state != 'accepted' or self.bill_id or self.order_id.state != 'purchase':
            raise UserError(_('Prepare a draft bill once from a reviewed supplier invoice on a confirmed order.'))
        values = self.order_id._prepare_invoice()
        values.update(ref=self.reference, invoice_date=self.invoice_date, invoice_line_ids=[Command.create({
            **line.purchase_line_id._prepare_account_move_line(), 'quantity': line.quantity, 'price_unit': line.price,
        }) for line in self.line_ids])
        bill = self.env['account.move'].with_company(self.company_id).create(values)
        super().write({'bill_id': bill.id})
        for file in self.attachment_ids:
            file.copy({'res_model': 'account.move', 'res_id': bill.id, 'public': False})
        self.env['jakh.audit.event']._append(self.company_id, 'supplier.bill_drafted', self, {'bill_id': bill.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': bill.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class SupplierSubmissionLine(models.Model):
    _name = 'jakh.supplier.submission.line'
    _description = 'Supplier response line evidence'
    submission_id = fields.Many2one('jakh.supplier.submission', required=True, ondelete='restrict')
    purchase_line_id = fields.Many2one('purchase.order.line', required=True)
    company_id = fields.Many2one(related='submission_id.company_id', store=True)
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2)
    price = fields.Float(required=True, digits=(16, 6), min_display_digits=2)
    available = fields.Float(string='Available now', digits=(16, 6), min_display_digits=2)
    delivery_date = fields.Date(required=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_('Supplier response lines are recorded by the portal.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(_('Keep the original supplier response.'))

    def unlink(self):
        raise AccessError(_('Keep the original supplier response.'))


class SupplierRemittance(models.Model):
    _name = 'jakh.supplier.remittance'
    _description = 'Published supplier remittance advice'
    _rec_name = 'reference'
    invoice_id = fields.Many2one('account.move', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='invoice_id.company_id', store=True)
    reference = fields.Char(required=True)
    note = fields.Text()
    proof = fields.Binary(required=True, attachment=True)
    filename = fields.Char(required=True)
    state = fields.Selection([('draft', 'Draft'), ('published', 'Shared with supplier')], default='draft', readonly=True, string='Status')
    published_by = fields.Many2one('res.users', readonly=True)
    published_at = fields.Datetime(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        require_role(self.env, ['group_manager', 'group_financial'])
        if has_server_defaults(self.env, {'state', 'published_by', 'published_at'}) or any(set(v) & {'state', 'published_by', 'published_at'} for v in vals_list):
            raise AccessError(_('Publish remittance advice with the action.'))
        return super().create(vals_list)

    def write(self, vals):
        require_role(self.env, ['group_manager', 'group_financial'])
        lock_records(self)
        if set(vals) & {'state', 'published_by', 'published_at'} or self.filtered(lambda r: r.state != 'draft'):
            raise AccessError(_('Published remittance advice is immutable.'))
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda r: r.state != 'draft'):
            raise AccessError(_('Keep published payment evidence.'))
        return super().unlink()

    def action_publish(self):
        require_role(self.env, ['group_manager', 'group_financial'])
        for row in self:
            row.check_access('write')
            lock_records(row)
            bill = row.invoice_id
            if (row.state != 'draft' or bill.state != 'posted' or bill.move_type != 'in_invoice'
                    or not bill._get_reconciled_payments()):
                raise UserError(_('Share proof only for a posted supplier bill with a reconciled payment.'))
            from odoo.tools.mimetypes import guess_mimetype
            import base64
            if len(row.proof.content) > 20 * 1024 * 1024 or guess_mimetype(row.proof.content) not in ('application/pdf', 'image/png', 'image/jpeg'):
                raise UserError(_('Payment evidence must be a PDF, PNG or JPEG file.'))
            super(SupplierRemittance, row).write({'state': 'published', 'published_by': self.env.uid, 'published_at': fields.Datetime.now()})
            self.env['jakh.audit.event']._append(row.company_id, 'supplier.remittance_published', row, {'invoice_id': bill.id})
        return True
