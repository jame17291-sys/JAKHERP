"""The physical inventory opens with everything there is to count, and a large difference needs a second person."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_amount


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    jakh_counted_by_id = fields.Many2one('res.users', string='Counted by', readonly=True, copy=False)

    @api.model
    def action_view_inventory(self):
        """Odoo opens it on "My count" for a storekeeper: the lines somebody assigned to them. Here counts are not
        assigned, so a storekeeper always met an empty screen (January 2027). The filter stays in the search."""
        action = super().action_view_inventory()
        action['context'] = {key: value for key, value in action['context'].items() if key != 'search_default_my_count'}
        return action

    def write(self, values):
        result = super().write(values)
        if 'inventory_quantity' in values and not self.env.context.get('_jakh_count_applied'):
            super(StockQuant, self.sudo()).write({'jakh_counted_by_id': self.env.uid})
        return result

    def _jakh_check_second_person(self):
        """Above the company's limit (Settings, Who decides) somebody other than the person who counted applies the count.
        The lines one person counted are valued together, so applying them one by one is the only way to stay below it."""
        if self.env.su:
            return
        for company, lines in self.filtered('company_id').grouped('company_id').items():
            limit = company.sudo().jakh_count_second_person_value
            own = lines.filtered(lambda line: line.jakh_counted_by_id == self.env.user)
            if not limit or not own:
                continue
            value = sum(abs(line.inventory_diff_quantity) * line.product_id.with_company(company).standard_price for line in own.sudo())
            if company.currency_id.compare_amounts(value, limit) > 0:
                raise UserError(_('You counted these lines and their difference is worth %(value)s, more than the limit of %(limit)s. '
                                  'Somebody else who keeps the store applies them.',
                                  value=format_amount(self.env, value, company.currency_id), limit=format_amount(self.env, limit, company.currency_id)))

    def _apply_inventory(self, date=None):
        self._jakh_check_second_person()
        result = super(StockQuant, self.with_context(_jakh_count_applied=True))._apply_inventory(date)
        super(StockQuant, self.sudo().exists()).write({'jakh_counted_by_id': False})
        return result
