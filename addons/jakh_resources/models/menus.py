from odoo import api, models


# Native resource apps placed in JAKH navigation with contracting names. Their
# own menu groups, actions and sub-menus stay exactly as the apps define them.
RESOURCE_MENUS = [
    ('hr.menu_hr_root', 'People & HR', 72), ('hr_holidays.menu_hr_holidays_root', 'Time Off', 73),
    ('hr_attendance.menu_hr_attendance_root', 'Attendance', 74), ('hr_timesheet.timesheet_menu_root', 'Timesheets', 75),
    ('maintenance.menu_maintenance_title', 'Plant & Equipment', 76), ('fleet.menu_root', 'Fleet', 77),
]


class ModuleMenu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def _jakh_configure_module_menus(self):
        result = super()._jakh_configure_module_menus()
        construction = self.env.ref('jakh_core.menu_construction')
        translated = [code for code, _name in self.env['res.lang'].get_installed() if code != 'en_US']
        for xmlid, name, sequence in RESOURCE_MENUS:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if not menu:
                continue
            source = menu.with_context(lang='en_US')
            renamed = source.name != name
            source.write({'parent_id': construction.id, 'name': name, 'sequence': sequence})
            if renamed and translated:
                # Upstream translations describe the replaced app name. Clearing
                # them lets this addon's native ar.po supply the contracting name.
                menu.update_field_translations('name', dict.fromkeys(translated, False))
        return result
