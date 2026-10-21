"""Reviewed resource-app capabilities for designation access presets.

jakh_core validates presets against its own reviewed group list. This addon
adds the native HR, attendance, timesheet, maintenance and fleet groups to that
list, only in databases where it is installed. jakh_core's closure check still
rejects any preset that grants system administration, ownership or external
users.
"""
from odoo import api, models
from odoo.addons.jakh_core.models import access_setup


RESOURCE_GROUPS = (
    'hr.group_hr_user', 'hr.group_hr_manager',
    'hr_holidays.group_hr_holidays_user', 'hr_holidays.group_hr_holidays_manager',
    'hr_attendance.group_hr_attendance_user', 'hr_attendance.group_hr_attendance_manager',
    'hr_timesheet.group_hr_timesheet_user', 'hr_timesheet.group_hr_timesheet_approver',
    'maintenance.group_equipment_manager',
    'fleet.fleet_group_user', 'fleet.fleet_group_manager',
)


def _extend_allowed_groups():
    core = getattr(access_setup._allowed_groups, 'jakh_core_original', access_setup._allowed_groups)

    def allowed_groups(env):
        groups = core(env)
        # The marker exists only in registries where this addon is loaded, so
        # other databases served by the same process keep jakh_core's list.
        if hasattr(env.registry.get('jakh.access.preset'), '_jakh_resource_groups'):
            groups |= env['jakh.access.preset']._jakh_resource_groups()
        return groups

    allowed_groups.jakh_core_original = core
    access_setup._allowed_groups = allowed_groups


_extend_allowed_groups()


class AccessPreset(models.Model):
    _inherit = 'jakh.access.preset'

    def _jakh_resource_groups(self):
        return self.env['res.groups'].union((
            group for xmlid in RESOURCE_GROUPS
            if (group := self.env.ref(xmlid, raise_if_not_found=False))
        ))

    @api.model
    def _jakh_reset_translations(self, preset_ids, field_name):
        # The jakh_core catalog describes these presets as unavailable. Clear the
        # stale translations so this addon's native ar.po supplies the new text.
        translated = [code for code, _name in self.env['res.lang'].get_installed() if code != 'en_US']
        if translated:
            for preset in self.browse(preset_ids):
                preset.update_field_translations(field_name, dict.fromkeys(translated, False))
        return True

    def _compute_is_builtin(self):
        super()._compute_is_builtin()
        xmlids = self._get_external_ids()
        for preset in self.filtered(lambda row: not row.is_builtin):
            preset.is_builtin = any(xmlid.startswith('jakh_resources.access_preset_') for xmlid in xmlids.get(preset.id, ()))
