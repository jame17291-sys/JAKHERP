"""The physical inventory opens with everything there is to count."""
from odoo import api, models


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    @api.model
    def action_view_inventory(self):
        """Odoo opens it on "My count" for a storekeeper: the lines somebody assigned to them. Here counts are not
        assigned, so a storekeeper always met an empty screen (January 2027). The filter stays in the search."""
        action = super().action_view_inventory()
        action['context'] = {key: value for key, value in action['context'].items() if key != 'search_default_my_count'}
        return action
