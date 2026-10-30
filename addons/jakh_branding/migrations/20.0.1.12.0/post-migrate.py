"""Existing databases: switch off Odoo's onboarding tours once (see models/onboarding.py)."""


def migrate(cr, version):
    if version:
        cr.execute("UPDATE res_users SET tour_enabled = FALSE WHERE tour_enabled")
