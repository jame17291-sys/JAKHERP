from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only, require_role

from ..lib import document as D
from .submission import STATES

CUSTOMER_DOCUMENTS = ('out_invoice', 'out_refund')


class AccountMove(models.Model):
    _inherit = 'account.move'

    jakh_einvoice_ids = fields.One2many('jakh.einvoice.submission', 'move_id', string='E-invoice attempts', readonly=True)
    jakh_einvoice_state = fields.Selection([('none', 'Not sent'), *STATES], string='E-invoice', compute='_compute_jakh_einvoice_state')
    jakh_einvoice_connected = fields.Boolean(string='Connected to an e-invoicing provider', compute='_compute_jakh_einvoice_connected')
    jakh_einvoice_continuous = fields.Boolean(string='Continuous supply', copy=True,
                                              help='Work supplied over a period and invoiced in stages under one contract.')
    jakh_einvoice_reason = fields.Selection([
        ('DL8.61.1.A', 'The supply was cancelled'), ('DL8.61.1.B', 'The nature of the supply changed its tax treatment'),
        ('DL8.61.1.C', 'The agreed price changed'), ('DL8.61.1.D', 'Goods or services were returned'),
        ('DL8.61.1.E', 'Tax was charged by mistake')], string='Reason for the credit note', copy=False)

    @api.depends('jakh_einvoice_ids.state')
    def _compute_jakh_einvoice_state(self):
        for move in self:
            # By id: inside one transaction the newest attempt stands last, not first.
            move.jakh_einvoice_state = move.sudo().jakh_einvoice_ids.sorted('id')[-1:].state or 'none'

    @api.depends('company_id')
    def _compute_jakh_einvoice_connected(self):
        connected = self.env['jakh.einvoice.connection'].sudo().search([('company_id', 'in', self.company_id.ids)]).company_id
        for move in self:
            move.jakh_einvoice_connected = move.company_id in connected

    # ------------------------------------------------------------ the document

    def _jakh_einvoice_source(self):
        return '%s-%s' % (self.env['ir.config_parameter'].sudo().get_str('database.uuid')[:36], self.id)

    def _jakh_einvoice_earlier_certificate(self):
        """The invoice that a certificate going down corrects: the contract's latest one before it that covers the amount."""
        certificate = self.sudo().jakh_certificate_id
        if self.move_type != 'out_refund' or not certificate:
            return self.browse()
        earlier = certificate.search([('contract_id', '=', certificate.contract_id.id), ('approval_sequence', '<', certificate.approval_sequence),
                                      ('invoice_id.state', '=', 'posted'), ('invoice_id.move_type', '=', 'out_invoice')],
                                     order='approval_sequence desc').invoice_id
        return earlier.filtered(lambda move: move.payment_state != 'reversed' and move.amount_untaxed >= self.amount_untaxed)[:1]

    def _jakh_einvoice_certificate(self, lines):
        """What an invoice made under a contract adds to the plain values, its own or the one a credit note reverses."""
        origin = (self | self.reversed_entry_id).sudo()
        certificate, cash = origin.jakh_certificate_id[:1], origin.jakh_cash_document_id[:1]
        contract = certificate.contract_id or cash.contract_id
        if not contract:
            return {}
        values = {'continuous_supply': True, 'contract_reference': contract.name, 'release': cash.kind == 'retention'}
        if certificate:
            # The same three amounts and accounts that posting checks the invoice against.
            waiting = [('held', contract.retention_account_id, certificate.retention_amount),
                       ('held', contract.advance_account_id, certificate.recovery_amount),
                       ('deduction', contract.deduction_account_id, certificate.other_deductions)]
            for line, plain in lines:
                match = next((row for row in waiting if row[2] and row[1] == line.account_id
                              and self.currency_id.is_zero(row[2] + line.price_unit)), None)
                if match:
                    waiting.remove(match)
                plain['role'] = match[0] if match else 'work' if line.price_unit > 0 else ''
            advances = contract.cash_document_ids.filtered(lambda row: row.kind == 'advance').invoice_id.filtered(
                lambda move: move.state == 'posted' and move.invoice_date <= self.invoice_date)
            values.update(certificate=certificate.name, advance_recovered=bool(certificate.recovery_amount),
                          advances=[{'number': move.name, 'issue_date': move.invoice_date} for move in advances.sorted('id')]
                          if certificate.recovery_amount else [])
        return values

    def _jakh_einvoice_document(self):
        """This posted invoice as the plain values ``lib/document.py`` reads."""
        self.ensure_one()
        partner = self.partner_id
        legal = partner.commercial_partner_id
        lines = []
        for line in self.invoice_line_ids.filtered(lambda row: row.display_type == 'product'):
            tax = line.tax_ids
            single = len(tax) == 1 and tax.amount_type == 'percent' and not tax.price_include
            category = single and (tax.ubl_cii_tax_category_code or (tax.amount == 5 and 'S')) or ''
            lines.append((line, {'description': line.name or line.product_id.display_name, 'quantity': line.quantity, 'unit_price': line.price_unit,
                          'discount': line.discount, 'unit_code': line.product_uom_id._get_unece_code() if line.product_uom_id else 'C62',
                          'untaxed': not tax, 'tax_category': category, 'tax_percent': tax.amount if single else None,
                          'exempt_reason': single and tax.ubl_cii_tax_exemption_reason_code or ''}))
        original = self.reversed_entry_id or self._jakh_einvoice_earlier_certificate()
        sent = original.sudo().jakh_einvoice_ids.filtered(lambda row: row.state == 'accepted')[:1]
        return {
            'kind': 'credit_note' if self.move_type == 'out_refund' else 'invoice', 'number': self.name,
            'source_id': self._jakh_einvoice_source(), 'issue_date': self.invoice_date, 'due_date': self.invoice_date_due,
            'currency': self.currency_id.name, 'rate': self.invoice_currency_rate and 1 / self.invoice_currency_rate,
            'seller_vat': self.company_id.vat, 'net': self.amount_untaxed, 'tax': self.amount_tax, 'total': self.amount_total,
            'continuous_supply': self.jakh_einvoice_continuous, 'buyer_reference': self.ref, 'reason': self.jakh_einvoice_reason,
            'customer': {
                'is_company': legal.is_company, 'name': legal.name, 'vat': legal.vat, 'tin': legal.jakh_einvoice_tin,
                'street': ' '.join(filter(None, (legal.street, legal.street2))), 'city': legal.city, 'state': legal.state_id.code,
                'country': legal.country_id.code, 'registration_type': legal.jakh_registration_type,
                'registration_number': legal.jakh_registration_number, 'registration_authority': legal.jakh_registration_authority,
                'registration_country': legal.jakh_registration_country_id.code},
            'lines': [plain for _line, plain in lines],
            'original': original and {'document_id': sent.document_id, 'number': original.name, 'issue_date': original.invoice_date},
            **self._jakh_einvoice_certificate(lines),
        }

    def _jakh_einvoice_problem(self, code, label):
        _ = self.env._
        text = {
            'seller_trn': _('Your company needs its 15-digit UAE VAT number.'),
            'number': _('The invoice number is missing or longer than 64 characters.'),
            'source_id': _('The invoice has no reference of its own.'),
            'issue_date': _('The invoice date is missing.'),
            'due_date': _('The due date is missing.'),
            'no_lines': _('The invoice has no lines.'),
            'too_many_lines': _('The invoice has more than 1,000 lines.'),
            'totals': _('The totals worked out line by line differ from the posted ones. Ask Finance to check the VAT rounding.'),
            'currency': _('The exchange rate to AED is missing.'),
            'credit_reason': _('Choose the reason for the credit note.'),
            'credit_original': _('The credit note is not linked to the invoice it corrects.'),
            'certificate_lines': _('The lines do not match the payment certificate.'),
            'nothing_payable': _('Nothing is payable on this certificate after retention and the advance, so there is no e-invoice to send.'),
            'held_vat': _('"%(line)s" has another VAT rate than the work. Give retention and advance recovery the same VAT as the work '
                          'on the contract.', line=label),
            'deduction_vat': _('"%(line)s" has VAT. A deduction that changes the price needs a credit note; other deductions have no VAT.',
                               line=label),
            'advance_invoice': _('This certificate recovers an advance, but the contract has no posted advance invoice.'),
            'release_without_vat': _('VAT on this retention was charged with the work, so its release needs no e-invoice.'),
            'customer_private': _('Sales to private individuals are not sent as e-invoices. If the customer is a business, mark it as a company.'),
            'customer_abroad': _('Customers outside the UAE are not supported yet.'),
            'customer_trn': _('The customer\'s VAT number is not a 15-digit UAE number.'),
            'customer_tin': _('The customer\'s tax identification number is not 10 digits starting with 1.'),
            'customer_name': _('The customer has no name.'),
            'customer_street': _('The customer has no street.'),
            'customer_city': _('The customer has no city.'),
            'customer_emirate': _('The customer has no emirate.'),
            'customer_authority': _('Enter who issued the customer\'s trade licence.'),
            'customer_passport_country': _('Enter the country that issued the customer\'s passport.'),
            'customer_identity': _('Enter the customer\'s VAT number, tax identification number or licence.'),
            'minus_line': _('"%(line)s" takes money off the invoice. Minus lines are not sent.', line=label),
            'empty_line': _('"%(line)s" has no quantity or no price.', line=label),
            'discount': _('"%(line)s" has a discount that cannot be sent.', line=label),
            'tax': _('"%(line)s" needs one VAT rate: 5%%, or 0%% with its tax category chosen on the tax.', line=label),
            'exempt_reason': _('"%(line)s" is exempt from VAT but its tax names no exemption reason.', line=label),
            'description': _('Line %(line)s has no description.', line=label),
        }
        return text.get(code, code)

    def _jakh_einvoice_build(self):
        """(kind, the bytes to send), or a message that names everything to correct."""
        self.ensure_one()
        require_role(self.env, ['group_manager', 'group_finance'])
        refuse_read_only(self.env)
        self.check_access('write')
        if self.state != 'posted' or self.move_type not in CUSTOMER_DOCUMENTS:
            raise UserError(self.env._('Only a posted customer invoice or credit note can be sent as an e-invoice.'))
        if not self.jakh_einvoice_connected:
            raise UserError(self.env._('This company is not connected to an e-invoicing provider.'))
        plain = self._jakh_einvoice_document()
        request, problems = D.build(plain)
        if problems:
            lines = dict.fromkeys(self._jakh_einvoice_problem(code, label) for code, label in problems)
            raise UserError(self.env._('This invoice cannot be sent yet:') + '\n- ' + '\n- '.join(lines))
        return plain['kind'], D.canonical(request)

    def action_jakh_einvoice_check(self):
        """Ask the provider's test system to check the invoice. Nothing is kept, delivered or reported."""
        kind, body = self._jakh_einvoice_build()
        client = self.env['jakh.einvoice.connection']._of(self.company_id)._client()
        if not client:
            raise UserError(self.env._('The connection is not complete. Ask your system administrator to check its key and taxpayer ID.'))
        answer = client.check(kind, body)
        if answer.kind == 'refused':
            raise UserError(self.env._('The provider found something to correct:') + '\n' + (answer.message or answer.code))
        if answer.kind != 'accepted':
            raise UserError(self.env._('The provider did not answer the check (%(code)s). Try again later.', code=answer.code))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': self.env._('The provider\'s test system accepts this invoice. Nothing was sent.')}}

    def action_jakh_einvoice_send(self):
        kind, body = self._jakh_einvoice_build()
        lock_records(self)
        if self.sudo().jakh_einvoice_ids.filtered(lambda row: row.state != 'refused'):
            raise UserError(self.env._('This invoice is already sent or waiting to be sent.'))
        self.env['jakh.einvoice.submission']._queue(self, body, self._jakh_einvoice_source(), kind)
        return True
