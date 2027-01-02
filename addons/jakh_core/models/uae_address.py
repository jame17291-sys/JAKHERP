"""Addresses in the United Arab Emirates name the emirate (January 2027).

The engine prints the code of a region, as "Dubai DU" on the page a client sees. Nobody here writes an emirate so.
"""
from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _prepare_display_address(self, without_name=False):
        address_format, args = super()._prepare_display_address(without_name)
        if self.country_id.code == 'AE' and self.state_id:
            city = (args['city'] or '').strip().casefold()
            args['state_code'] = '' if city == self.state_id.name.casefold() else self.state_id.name
        return address_format, args
