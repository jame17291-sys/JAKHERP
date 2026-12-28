"""An upgraded database gets the two workshop designations as new records, but functions beside
no-update data run at installation only. Give them the employee self-service a fresh install has.

This is an end step because the HR addon that supplies those rights is not a dependency and loads later."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['jakh.access.preset']._fabrication_self_service()
