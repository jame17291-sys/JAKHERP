"""Site engineers and the store ask for material; the procurement officer corrects supplier pages (2 January 2027).

The designations are written once, at installation, so an installed database gets the change here. People who already hold
them keep their reviewed rights until an administrator applies the designation again through Manage Employee Access.
"""
from odoo import SUPERUSER_ID, Command, api

ADDED = {
    'jakh_core.access_preset_site_engineer': 'jakh_core.group_material_requester',
    'jakh_core.access_preset_storekeeper': 'jakh_core.group_material_requester',
    'jakh_core.access_preset_inventory_manager': 'jakh_core.group_material_requester',
    'jakh_core.access_preset_procurement': 'jakh_core.group_supplier_editor',
}


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for preset, group in ADDED.items():
        preset = env.ref(preset, raise_if_not_found=False)
        if preset:
            preset.write({'group_ids': [Command.link(env.ref(group).id)]})
