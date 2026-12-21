"""Reviewed resource-app capabilities for designation access presets.

jakh_core validates presets against its own reviewed group list plus the groups
installed JAKH addons add through jakh.access.preset._jakh_extra_business_groups.
This addon adds the native HR, attendance, timesheet, maintenance and fleet
groups, and its own maintenance technician group, only in databases where it is
installed. jakh_core's closure check still rejects any preset that grants system
administration, ownership or external users.
"""
from odoo import Command, api, models


# Employee self-service, as upstream gives every new internal user: request
# one's own time off and keep one's own attendance. Every designation except
# the read-only ones includes it.
SELF_SERVICE_GROUPS = ('hr_holidays.group_hr_holidays_employee', 'hr_attendance.group_hr_attendance_own')
RESOURCE_GROUPS = (
    'hr.group_hr_user', 'hr.group_hr_manager',
    'hr_holidays.group_hr_holidays_user', 'hr_holidays.group_hr_holidays_manager',
    'hr_attendance.group_hr_attendance_user', 'hr_attendance.group_hr_attendance_manager',
    'hr_timesheet.group_hr_timesheet_user', 'hr_timesheet.group_hr_timesheet_approver',
    'maintenance.group_equipment_manager', 'jakh_resources.group_maintenance_technician',
    'fleet.fleet_group_user', 'fleet.fleet_group_manager',
    'jakh_resources.group_stores_traceability', 'jakh_resources.group_training_manager',
    'hr_expense.group_hr_expense_team_approver', 'hr_expense.group_hr_expense_user',
    'survey.group_survey_user', 'stock.group_production_lot', 'stock.group_stock_multi_locations',
    'stock.group_adv_location', 'stock.group_stock_picking_batch', 'stock.group_tracking_lot',
    'stock.group_tracking_owner', 'stock.group_stock_sign_delivery',
    # Odoo's recruitment app (HR-23): interviewers see the applications they interview; officers manage them all.
    'hr_recruitment.group_hr_recruitment_interviewer', 'hr_recruitment.group_hr_recruitment_user',
) + SELF_SERVICE_GROUPS


class AccessPreset(models.Model):
    _inherit = 'jakh.access.preset'

    def _jakh_resource_groups(self):
        return self.env['res.groups'].union((
            group for xmlid in RESOURCE_GROUPS
            if (group := self.env.ref(xmlid, raise_if_not_found=False))
        ))

    @api.model
    def _jakh_extra_business_groups(self):
        return super()._jakh_extra_business_groups() | self._jakh_resource_groups()

    @api.model
    def _jakh_self_service_groups(self):
        return self.env['res.groups'].union(self.env.ref(xmlid) for xmlid in SELF_SERVICE_GROUPS)

    @api.model
    def _jakh_add_self_service(self):
        """Add employee self-service to every designation that grants business
        capabilities. Read-only designations (auditors) take no other group, so
        they keep theirs. Runs once at installation; people receive it when their
        designation is applied or re-applied through Manage Employee Access."""
        groups = self._jakh_self_service_groups()
        auditor = self.env.ref('jakh_core.group_auditor')
        presets = self.with_context(active_test=False).search([('group_ids', '!=', False), ('readonly_business', '=', False)])
        for preset in presets:
            missing = groups - preset.group_ids
            if missing and auditor not in preset.group_ids.all_implied_ids:
                preset.write({'group_ids': [Command.link(group.id) for group in missing]})
        return True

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


    @api.model
    def _jakh_enable_ecosystem_presets(self):
        from odoo.exceptions import AccessError
        if not self.env.is_system():
            raise AccessError(self.env._('Designation configuration requires system administration.'))
        Parameter = self.env['ir.config_parameter'].sudo()
        if Parameter.get_bool('jakh_resources.ecosystem_presets.v1'):
            return True
        choices = {
            'storekeeper': ['jakh_resources.group_stores_traceability'],
            'inventory_manager': ['jakh_resources.group_stores_traceability'],
            'quality_hse': ['jakh_resources.group_training_manager'],
            'hr_manager': ['jakh_resources.group_training_manager', 'hr_expense.group_hr_expense_team_approver'],
            'project_manager': ['hr_expense.group_hr_expense_team_approver'],
            'cfo': ['hr_expense.group_hr_expense_user'],
            'accountant': ['hr_expense.group_hr_expense_user'],
        }
        for code, xmlids in choices.items():
            preset = self.search([('code', '=', code)], limit=1)
            if preset:
                preset.write({'group_ids': [Command.link(self.env.ref(xid).id) for xid in xmlids]})
        Parameter.set_bool('jakh_resources.ecosystem_presets.v1', True)
        # Existing employees keep their reviewed grants until their designation
        # is explicitly previewed/applied again through Manage Employee Access.
        return True

    @api.model
    def _jakh_enable_recruitment_preset(self):
        """HR-23: the HR Manager designation also manages applicants in Odoo's recruitment app.

        Runs once, like the ecosystem presets above. People already holding the designation keep
        their reviewed grants until an administrator applies it again through Manage Employee Access."""
        from odoo.exceptions import AccessError
        if not self.env.is_system():
            raise AccessError(self.env._('Designation configuration requires system administration.'))
        Parameter = self.env['ir.config_parameter'].sudo()
        if Parameter.get_bool('jakh_resources.recruitment_preset.v1'):
            return True
        preset = self.search([('code', '=', 'hr_manager')], limit=1)
        if preset:
            preset.write({'group_ids': [Command.link(self.env.ref('hr_recruitment.group_hr_recruitment_user').id)]})
        Parameter.set_bool('jakh_resources.recruitment_preset.v1', True)
        return True
