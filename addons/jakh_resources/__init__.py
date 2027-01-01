from odoo import Command

from . import models
from .models.access import SELF_SERVICE_GROUPS

# Built-in jakh_core presets that this addon enables. Without the addon they
# are unavailable again, so no one is offered capabilities it cannot validate.
ENABLED_PRESETS = ('jakh_core.access_preset_hr_manager', 'jakh_core.access_preset_timekeeper')


def post_init_hook(env):
    # Only a new database: an existing one keeps the kinds of leave that its administrator offers.
    env['hr.work.entry.type']._jakh_hide_replaced_kinds()


def uninstall_hook(env):
    for xmlid in ENABLED_PRESETS:
        preset = env.ref(xmlid, raise_if_not_found=False)
        if preset:
            preset.write({'group_ids': [Command.clear()], 'required_module': 'hr'})
    # Self-service is only reviewed while this addon is installed.
    ecosystem = ('hr_expense.group_hr_expense_team_approver', 'hr_expense.group_hr_expense_user')
    env['ir.config_parameter'].sudo().set_bool('jakh_resources.ecosystem_presets.v1', False)
    groups = [group.id for xmlid in SELF_SERVICE_GROUPS + ecosystem if (group := env.ref(xmlid, raise_if_not_found=False))]
    presets = env['jakh.access.preset'].with_context(active_test=False).search([('group_ids', 'in', groups)])
    for preset in presets:
        preset.write({'group_ids': [Command.unlink(group) for group in groups]})

from . import controllers
