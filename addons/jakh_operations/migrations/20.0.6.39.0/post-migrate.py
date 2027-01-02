"""Two corrections of January 2027 for records that already exist.

UAE companies: every UAE address keeps its 5% VAT, on sales and on purchases (see models/home_vat.py).
Requisitions waiting for approval: one priced after it was submitted follows the rule for its value. One that nobody could
decide under that rule keeps its route; it is named in the log for the administrator.
"""
import logging

from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['res.company'].with_context(active_test=False).search([])._jakh_complete_uae_taxes()
    for request in env['jakh.purchase.request'].search([('state', '=', 'submitted')]):
        try:
            with cr.savepoint():
                request.with_company(request.company_id)._jakh_refresh_approval()
        except UserError as error:
            _logger.warning('Requisition %s keeps its approval route: %s', request.id, error)
