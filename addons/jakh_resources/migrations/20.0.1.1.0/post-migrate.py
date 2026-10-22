"""Give existing designations employee self-service once, as installation does.

The data file's call runs only when the addon is installed (its block is
noupdate), so a database that already had this addon gets it here, a single
time; an administrator who later removes it from a designation is not
overridden again.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['jakh.access.preset']._jakh_add_self_service()
