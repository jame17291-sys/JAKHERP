"""The site engineer books their own hours to the project (2 January 2027). People who already hold the designation keep
their reviewed rights until an administrator applies it again."""
from odoo import SUPERUSER_ID, Command, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    preset = env.ref('jakh_core.access_preset_site_engineer', raise_if_not_found=False)
    if preset:
        preset.write({'group_ids': [Command.link(env.ref('hr_timesheet.group_hr_timesheet_user').id)]})
