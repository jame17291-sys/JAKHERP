from odoo import Command

from . import models
from .models.access import SELF_SERVICE_GROUPS

# Built-in jakh_core presets that this addon enables. Without the addon they
# are unavailable again, so no one is offered capabilities it cannot validate.
ENABLED_PRESETS = ('jakh_core.access_preset_hr_manager', 'jakh_core.access_preset_timekeeper')


def uninstall_hook(env):
    for xmlid in ENABLED_PRESETS:
        preset = env.ref(xmlid, raise_if_not_found=False)
        if preset:
            preset.write({'group_ids': [Command.clear()], 'required_module': 'hr'})
    # Self-service is only reviewed while this addon is installed.
    groups = [group.id for xmlid in SELF_SERVICE_GROUPS if (group := env.ref(xmlid, raise_if_not_found=False))]
    presets = env['jakh.access.preset'].with_context(active_test=False).search([('group_ids', 'in', groups)])
    for preset in presets:
        preset.write({'group_ids': [Command.unlink(group) for group in groups]})
