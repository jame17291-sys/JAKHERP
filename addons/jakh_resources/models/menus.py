from odoo import api, models


# Native resource apps placed in JAKH navigation with contracting names. Their
# own menu groups, actions and sub-menus stay exactly as the apps define them.
# People apps are apps of their own on the home screen; Maintenance and Fleet sit in the
# Plant & Equipment area beside the plant register and plant bookings.
RESOURCE_MENUS = [
    ('hr.menu_hr_root', 'People & HR', 80, None), ('hr_holidays.menu_hr_holidays_root', 'Time Off', 81, None),
    ('hr_attendance.menu_hr_attendance_root', 'Attendance', 82, None), ('hr_timesheet.timesheet_menu_root', 'Timesheets', 83, None),
    ('hr_expense.menu_hr_expense_root', 'Expenses & reimbursements', 84, None),
    ('survey.menu_surveys', 'Assessment administration', 40, 'jakh_resources.menu_training_root'),
    ('maintenance.menu_maintenance_title', 'Maintenance', 20, 'jakh_operations.menu_area_plant'),
    ('fleet.menu_root', 'Fleet & Vehicles', 30, 'jakh_operations.menu_area_plant'),
]


class ModuleMenu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def _jakh_configure_module_menus(self):
        result = super()._jakh_configure_module_menus()
        translated = [code for code, _name in self.env['res.lang'].get_installed() if code != 'en_US']
        for xmlid, name, sequence, parent in RESOURCE_MENUS:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if not menu:
                continue
            source = menu.with_context(lang='en_US')
            renamed = source.name != name
            source.write({'parent_id': parent and self.env.ref(parent).id, 'name': name, 'sequence': sequence})
            if renamed and translated:
                # Upstream translations describe the replaced app name. Clearing
                # them lets this addon's native ar.po supply the contracting name.
                menu.update_field_translations('name', dict.fromkeys(translated, False))
        return result
