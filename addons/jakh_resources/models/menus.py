from odoo import Command, api, models


# Native resource apps placed in JAKH navigation with contracting names. Their
# own menu groups, actions and sub-menus stay exactly as the apps define them.
# Employee services share People & HR; project time belongs to Projects. Native
# actions, menu group restrictions, access rules and existing record links remain intact.
RESOURCE_MENUS = [
    ('hr.menu_hr_root', 'Employees', 10, 'jakh_core.menu_area_people'),
    ('hr_recruitment.menu_hr_recruitment_root', 'Recruitment', 15, 'jakh_core.menu_area_people'),
    ('hr_holidays.menu_hr_holidays_root', 'Time Off', 20, 'jakh_core.menu_area_people'),
    ('hr_attendance.menu_hr_attendance_root', 'Attendance', 30, 'jakh_core.menu_area_people'),
    ('hr_expense.menu_hr_expense_root', 'Expenses & reimbursements', 40, 'jakh_core.menu_area_people'),
    ('jakh_resources.menu_my_training', 'My training', 50, 'jakh_core.menu_area_people'),
    ('jakh_resources.menu_training_root', 'Training & induction', 60, 'jakh_core.menu_area_people'),
    ('hr_timesheet.timesheet_menu_root', 'Timesheets', 25, 'jakh_core.menu_area_projects'),
    ('survey.menu_surveys', 'Assessment administration', 40, 'jakh_resources.menu_training_root'),
    ('maintenance.menu_maintenance_title', 'Maintenance', 20, 'jakh_operations.menu_area_plant'),
    ('fleet.menu_root', 'Fleet & Vehicles', 30, 'jakh_operations.menu_area_plant'),
]


class ModuleMenu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def _jakh_named_native_menus(self):
        return super()._jakh_named_native_menus() | {xmlid for xmlid, *_rest in RESOURCE_MENUS}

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
        # A custom workspace selecting the old HR app included its training
        # administration child. Keep that same visible scope after reparenting.
        hr=self.env.ref('hr.menu_hr_root',raise_if_not_found=False)
        training=self.env.ref('jakh_resources.menu_training_root',raise_if_not_found=False)
        if hr and training:
            presets=self.env['jakh.access.preset'].search([('workspace_customized','=',True),('workspace_menu_ids','in',hr.ids)])
            for preset in presets:
                if training not in preset.workspace_menu_ids:
                    preset.write({'workspace_menu_ids':[Command.link(training.id)]})
        return result
