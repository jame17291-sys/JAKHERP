"""Close public self sign-up once; administrators invite users instead.

Runs a single time when an existing database upgrades to this version, so an
owner who later re-enables free sign-up in Settings is not overridden again.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['ir.config_parameter'].set_str('auth_signup.invitation_scope', 'b2b')
