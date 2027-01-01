"""An order whose rest still has to be closed is partially received, not fully (30 December 2026)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {'tracking_disable': True})
    env['purchase.order'].search([('receipt_status', '=', 'full'), ('jakh_rest_waiting', '=', True)])._compute_receipt_status()
