"""Keep measured construction billing separate from ordinary Sales invoicing.

The stored policy contains only an order's billing mode. Native stored-compute
privileges derive it from contract links even when a Sales user cannot read the
contract; no contract details or additional access rights are exposed.
"""
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .procurement import creation_parents, lock_records


_POLICY_FIELDS = {'jakh_measured_billing', 'jakh_measured_contract_ids'}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    jakh_measured_contract_ids = fields.One2many(
        'jakh.project.contract', 'sale_order_id', readonly=True, copy=False,
        groups='jakh_core.group_financial', string='Measured construction contracts')
    jakh_measured_billing = fields.Boolean(
        compute='_compute_jakh_measured_billing', store=True, compute_sudo=True,
        readonly=True, copy=False, string='Uses measured construction billing')

    @api.depends('jakh_measured_contract_ids')
    def _compute_jakh_measured_billing(self):
        for order in self:
            order.jakh_measured_billing = bool(order.jakh_measured_contract_ids)

    @api.model_create_multi
    def create(self, values_list):
        if (any('default_' + field in self.env.context for field in _POLICY_FIELDS)
                or any(set(values) & _POLICY_FIELDS for values in values_list)):
            raise AccessError(_('Construction billing policy is derived from its contract links and cannot be assigned directly.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & _POLICY_FIELDS:
            raise AccessError(_('Construction billing policy is derived from its contract links and cannot be assigned directly.'))
        return super().write(values)

    def _jakh_requires_measured_billing(self):
        if not self:
            return False
        self.check_access('read')
        return bool(self.filtered('jakh_measured_billing') or (
            'jakh_estimate_id' in self._fields and self.filtered('jakh_estimate_id')))

    def _jakh_assert_standard_billing_allowed(self):
        if self:
            lock_records(self, budget=True, touch=True)
        if self._jakh_requires_measured_billing():
            raise UserError(_('Bill this construction order through its linked JAKH contract certificates, advances or retention releases. Standard Sales invoices and down payments are disabled.'))

    def _jakh_assert_measured_link_allowed(self):
        if not self:
            return
        # Contract linkage and billing use the same row/version lock. If an
        # invoice wins first, linkage must review that newly committed history;
        # if linkage wins first, billing must re-read the derived policy.
        lock_records(self, budget=True, touch=True)
        invoices = self.env['account.move'].search([
            ('line_ids.sale_line_ids.order_id', 'in', self.ids),
            ('move_type', 'in', ['out_invoice', 'out_refund']), ('state', '!=', 'cancel'),
        ])
        cleared = self.env['account.move']
        for invoice in invoices.filtered(lambda row: row.state == 'posted' and row.move_type == 'out_invoice' and not row.reversed_entry_id):
            credits = invoice.reversal_move_ids.filtered(lambda row: row.state == 'posted')
            if len(credits) != 1 or credits.reversal_move_ids.filtered(lambda row: row.state == 'posted'):
                continue
            if not credits._jakh_is_complete_sales_reversal():
                continue
            receivables = (invoice | credits).line_ids.filtered(lambda row: row.account_id.account_type == 'asset_receivable')
            if receivables and all(line.reconciled for line in receivables):
                cleared |= invoice | credits
        if invoices - cleared:
            raise UserError(_('Before linking this order to a measured JAKH contract, cancel its draft Sales invoices and fully reverse and reconcile its posted Sales invoices. Existing invoice history is not changed automatically.'))

    def _create_invoices(self, final=False, grouped=False):
        self._jakh_assert_standard_billing_allowed()
        return super()._create_invoices(final=final, grouped=grouped)


class SaleAdvancePayment(models.TransientModel):
    _inherit = 'sale.advance.payment.inv'

    def _create_invoices(self, sale_orders):
        # Percentage/fixed down payments do not call sale.order._create_invoices.
        (sale_orders | self.sale_order_ids)._jakh_assert_standard_billing_allowed()
        return super()._create_invoices(sale_orders)


class ContractMeasuredBilling(models.Model):
    _inherit = 'jakh.project.contract'

    @api.model_create_multi
    def create(self, values_list):
        self.check_access('create')
        orders = creation_parents(self, values_list, 'sale_order_id', 'sale.order')
        orders._jakh_assert_measured_link_allowed()
        return super().create(values_list)

    def write(self, values):
        self.check_access('write')
        if values.get('sale_order_id') and self.filtered(lambda row: row.sale_order_id.id != values['sale_order_id']):
            old_orders = self.sale_order_id
            target = self.env['sale.order'].browse(values['sale_order_id'])
            lock_records(old_orders | target, budget=True, touch=True)
            target._jakh_assert_measured_link_allowed()
        return super().write(values)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _jakh_is_complete_sales_reversal(self):
        """Allow correction of a posted ordinary invoice that predates linkage.

        A reversal is evidence, not a context capability or a new billing route.
        Construction certificate/cash reversals retain their existing controls.
        """
        self.ensure_one()
        original = self.reversed_entry_id
        opposite = {'out_invoice': 'out_refund', 'out_refund': 'out_invoice'}
        if not original:
            return False
        # Serialize concurrent corrections using the existing native-ORM access
        # and row-version guard, before reading prior posted reversal evidence.
        lock_records(original, touch=True)
        if (original.state != 'posted'
                or self.move_type != opposite.get(original.move_type)
                or self.company_id != original.company_id
                or self.partner_id != original.partner_id
                or self.currency_id != original.currency_id
                or self.journal_id != original.journal_id
                or self.currency_id.compare_amounts(self.amount_total, original.amount_total)
                or original.reversal_move_ids.filtered(lambda row: row.state == 'posted' and row != self)):
            return False

        def signature(move):
            return sorted((line.account_id.id, line.quantity, line.price_unit, line.discount,
                           tuple(sorted(line.tax_ids.ids)), tuple(sorted(line.sale_line_ids.ids)))
                          for line in move.invoice_line_ids.filtered(lambda row: row.display_type == 'product'))

        return signature(self) == signature(original)

    def _post(self, soft=True):
        # Covers drafts created outside the Sales wizard, and late source-link
        # edits. Check the entire batch before native accounting posts anything.
        incoming = self.filtered(lambda row: row.move_type in ('out_invoice', 'out_refund'))
        orders = incoming.line_ids.sale_line_ids.order_id
        if orders:
            lock_records(orders, budget=True, touch=True)
        reversing = set()
        for move in incoming:
            orders = move.line_ids.sale_line_ids.order_id
            if not orders._jakh_requires_measured_billing():
                continue
            if (not move._jakh_is_complete_sales_reversal()
                    or move.reversed_entry_id.id in reversing):
                orders._jakh_assert_standard_billing_allowed()
            reversing.add(move.reversed_entry_id.id)
        return super()._post(soft=soft)
