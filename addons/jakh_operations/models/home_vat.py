"""5% VAT for every UAE address (2 January 2027).

The UAE chart of accounts has one 5% sales tax per emirate, one position per emirate, and a general position, "United Arab
Emirates", for an address without one. A position takes off every tax it does not know, without a word:

- the general position knew no 5% sales tax: a quotation of 8,400 to a customer without an emirate showed no VAT for 420;
- the emirates knew each other's tax only when the seller is in Dubai: an Abu Dhabi company charged a Sharjah customer none;
- the emirates knew no purchase tax: the 5% on the bill of a supplier whose address names an emirate disappeared, and with
  it the right to claim it back. Zero-rated and exempt sales lost their mark the same way, which the VAT return needs.

Each position now knows them all. What a sale to an emirate is taxed with does not change, and a sale to an address without
an emirate takes the seller's own.
"""
from odoo import models


class ResCompany(models.Model):
    _inherit = 'res.company'

    def _jakh_complete_uae_taxes(self):
        """Complete the tax positions of companies on the UAE chart of accounts. Running it again changes nothing."""
        for company in self.sudo().filtered(lambda row: row.chart_template == 'ae' and not row.parent_id):
            positions = self.env['account.fiscal.position'].sudo().with_context(active_test=False).search(
                [('company_id', '=', company.id), ('country_id.code', '=', 'AE')])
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
