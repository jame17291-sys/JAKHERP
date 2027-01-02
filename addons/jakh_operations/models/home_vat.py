"""5% VAT for every UAE address (2 January 2027).

The UAE chart of accounts has one 5% sales tax per emirate, one position per emirate, and a general position, "United Arab
Emirates", for an address without one. A position takes off every tax it does not know, without a word:

- the general position knew no 5% sales tax: a quotation of 8,400 to a customer without an emirate showed no VAT for 420;
- the emirates knew each other's tax only when the seller is in Dubai: an Abu Dhabi company charged a Sharjah customer none;
- the emirates knew no purchase tax: the 5% on the bill of a supplier whose address names an emirate disappeared, and with
  it the right to claim it back. Zero-rated and exempt sales lost their mark the same way, which the VAT return needs.

Each position now knows them all. What a sale to an emirate is taxed with does not change, and a sale to an address without
an emirate takes the seller's own.

Two things that a position must not decide on its own:

- A supplier without a tax registration number charges no VAT. Their contact says so ("Not registered for VAT"): their orders and
  bills then take the position without purchase VAT. A draft bill that claims VAT from a supplier without a number warns.
- The reverse charge applies to some supplies inside the UAE too. Where somebody chose it, it stays.

Designated zones are not recognised: the person who enters the document chooses the tax.
"""
from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    def _jakh_complete_uae_taxes(self):
        """Complete the tax positions of companies on the UAE chart of accounts. Running it again changes nothing."""
        for company in self.sudo().filtered(lambda row: row.chart_template == 'ae' and not row.parent_id):
            positions = self.env['account.fiscal.position'].sudo().with_context(active_test=False).search(
                [('company_id', '=', company.id), ('country_id.code', '=', 'AE'), ('jakh_unregistered', '=', False)])
            general, emirates = positions.filtered(lambda row: not row.state_ids), positions.filtered('state_ids')
            five = emirates.tax_ids.filtered(lambda tax: tax.type_tax_use == 'sale' and tax.amount > 0 and tax.fiscal_position_ids & emirates
                                             and len(tax.fiscal_position_ids & emirates) == 1)
            # The tax of any emirate becomes the tax of the customer's emirate, and the export tax abroad.
            replacing = five | self.env['account.tax'].sudo().search(
                [('company_id', '=', company.id), ('type_tax_use', '=', 'sale'), ('original_tax_ids', 'in', five.ids)])
            for tax in replacing:
                tax.original_tax_ids |= five - tax
            # What the general position keeps (purchase VAT, zero-rated, exempt, out of scope), each emirate keeps.
            shared = general.tax_ids - five
            for position in emirates:
                position.tax_ids |= shared
            home = company.account_sale_tax_id & five
            if home:
                for position in general:
                    position.tax_ids = (position.tax_ids - five) | home
            kept = general.tax_ids.filtered(lambda tax: tax.type_tax_use != 'purchase' or tax.amount <= 0)
            unregistered = self.env['account.fiscal.position'].sudo()._jakh_for_unregistered(company)
            if not unregistered:
                unregistered = unregistered.create({
                    'name': self.env._('UAE supplier not registered for VAT'), 'company_id': company.id, 'auto_apply': False, 'sequence': 76,
                    'country_id': self.env.ref('base.ae').id, 'jakh_unregistered': True})
                for code, _name in self.env['res.lang'].get_installed():
                    translated = self.with_context(lang=code).env
                    unregistered.with_env(translated).name = translated._('UAE supplier not registered for VAT')
            if unregistered.tax_ids != kept:
                unregistered.tax_ids = kept

    def write(self, values):
        result = super().write(values)
        if 'account_sale_tax_id' in values and not self.env.context.get('chart_template_load'):
            self._jakh_complete_uae_taxes()
        return result


class AccountChartTemplate(models.AbstractModel):
    _inherit = 'account.chart.template'

    def _post_load_data(self, template_code, company, template_data):
        result = super()._post_load_data(template_code, company, template_data)
        (company or self.env.company)._jakh_complete_uae_taxes()
        return result


class AccountFiscalPosition(models.Model):
    _inherit = 'account.fiscal.position'

    jakh_unregistered = fields.Boolean(string='For suppliers not registered for VAT', readonly=True, copy=False)

    @api.model
    def _jakh_for_unregistered(self, company):
        return self.with_context(active_test=False).search(
            [('company_id', '=', company.root_id.id), ('jakh_unregistered', '=', True)], limit=1)

    @api.model
    def _jakh_for_purchase(self, partner, company, found):
        """The position of a purchase: ``found``, or the one without purchase VAT when the contact says so. A position that
        somebody set on the contact always wins."""
        supplier = partner.commercial_partner_id.sudo()
        if (not supplier.jakh_not_vat_registered or supplier.country_id.code not in (False, 'AE')
                or partner.with_company(company).property_account_position_id):
            return found
        return self.sudo()._jakh_for_unregistered(company).sudo(False) or found

    def map_tax(self, taxes):
        result = super().map_tax(taxes)
        if self and self.country_id.code == 'AE' and taxes - result:
            company = self.company_id or self.env.company
            reverse = self.env['account.chart.template'].with_company(company).ref('uae_purchase_tax_reverse_charge', raise_if_not_found=False)
            if reverse and reverse in taxes:
                result |= reverse
        return result


class ResPartner(models.Model):
    _inherit = 'res.partner'

    jakh_not_vat_registered = fields.Boolean(
        string='Not registered for VAT', tracking=True,
        help='Tick it for a supplier in the UAE without a tax registration number. Their orders and bills then take no VAT, because '
             'there is none to claim back.')

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + ['jakh_not_vat_registered']


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    @api.onchange('partner_id', 'company_id')
    def onchange_partner_id(self):
        result = super().onchange_partner_id()
        if self.partner_id:
            self.fiscal_position_id = self.fiscal_position_id._jakh_for_purchase(self.partner_id, self.company_id, self.fiscal_position_id)
        return result


class AccountMove(models.Model):
    _inherit = 'account.move'

    jakh_trn_missing = fields.Boolean(compute='_compute_jakh_trn_missing', string='VAT claimed without a TRN')

    def _compute_fiscal_position_id(self):
        super()._compute_fiscal_position_id()
        for move in self:
            if move.partner_id and move.move_type in ('in_invoice', 'in_refund'):
                move.fiscal_position_id = move.fiscal_position_id._jakh_for_purchase(
                    move.partner_id, move.company_id, move.fiscal_position_id)

    @api.depends('state', 'move_type', 'partner_id.vat', 'commercial_partner_id.vat', 'commercial_partner_id.country_id',
                 'invoice_line_ids.tax_ids', 'company_id.account_fiscal_country_id')
    def _compute_jakh_trn_missing(self):
        """VAT can be claimed back only on the tax invoice of a registered supplier. A warning; it stops nobody."""
        for move in self:
            supplier = move.commercial_partner_id
            move.jakh_trn_missing = bool(
                move.move_type == 'in_invoice' and move.state == 'draft' and supplier and not supplier.vat
                and move.company_id.account_fiscal_country_id.code == 'AE' and supplier.country_id.code in (False, 'AE')
                # A reverse charge and an import are the buyer's own VAT: what is due and what is claimed cancel out.
                and any(tax.amount > 0 and not any(line.factor_percent < 0 for line in tax.invoice_repartition_line_ids)
                        for tax in move.invoice_line_ids.tax_ids))
