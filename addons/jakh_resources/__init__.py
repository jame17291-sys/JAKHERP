from odoo import Command

from . import models

# Built-in jakh_core presets that this addon enables. Without the addon they
# are unavailable again, so no one is offered capabilities it cannot validate.
ENABLED_PRESETS = ('jakh_core.access_preset_hr_manager', 'jakh_core.access_preset_timekeeper')


def uninstall_hook(env):
    for xmlid in ENABLED_PRESETS:
        preset = env.ref(xmlid, raise_if_not_found=False)
        if preset:
            preset.write({'group_ids': [Command.clear()], 'required_module': 'hr'})
