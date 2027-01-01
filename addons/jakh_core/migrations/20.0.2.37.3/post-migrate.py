"""The Subcontract Manager designation also records measured subcontract work (owner decision, 1 January 2027).

The designations are written once, at installation, so an installed database gets the change here. People who already hold
the designation keep their reviewed rights until an administrator applies it again through Manage Employee Access.
"""
from odoo import SUPERUSER_ID, Command, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    preset = env.ref('jakh_core.access_preset_subcontractor_manager', raise_if_not_found=False)
    if preset:
        preset.write({'group_ids': [Command.link(env.ref('jakh_core.group_service_recorder').id)]})
