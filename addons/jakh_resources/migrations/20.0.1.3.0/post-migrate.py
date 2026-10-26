"""Bring existing designations to this version's reviewed access, once.

The preset records are noupdate, so a database that already had this addon keeps
their old groups and wording; installation writes the new ones. Here the Plant &
Equipment Manager gains the plant register, and two descriptions are corrected.
The workshop supervisor, technician and fleet coordinator designations are new
records, which upgrades create. People who already hold a designation keep their
applied access until an administrator re-applies it through Manage Employee Access.
"""
from odoo import SUPERUSER_ID, Command, api

PREVIOUS_DESCRIPTION = (
    'Manages plant and equipment, maintenance requests, and the vehicle fleet with its contracts, services and '
    'costs. Includes native Maintenance equipment manager and Fleet administrator rights; purchasing, stores and '
    'finance approvals remain separate.')
DESCRIPTION = (
    'Manages plant and equipment, maintenance requests, and the vehicle fleet with its contracts, services and '
    'costs. Keeps the plant register used for project bookings and sees every plant booking, without cost '
    'accounts. Includes native Maintenance equipment manager and Fleet administrator rights; booking plant to '
    'projects, purchasing, stores and finance approvals remain separate.')
# Upstream hr_maintenance makes HR officers equipment managers; the HR Manager says so now.
HR_PREVIOUS_DESCRIPTION = (
    'Manages employee records, time off, attendance and all timesheets with native Employees, Time Off and '
    'Attendance administrator rights. Payroll, WPS and Settings administration are not included.')
HR_DESCRIPTION = (
    'Manages employee records, time off, attendance and all timesheets with native Employees, Time Off and '
    'Attendance administrator rights. Upstream Odoo also makes HR officers Maintenance equipment managers, '
    'for equipment issued to employees. Payroll, WPS and Settings administration are not included.')


def _reword(preset, previous, description):
    # Only the reviewed wording is replaced; an administrator's own description stays.
    if preset.with_context(lang='en_US').description == previous:
        preset.with_context(lang='en_US').write({'description': description})
        # Clear the old Arabic so this addon's catalog supplies the new text.
        preset._jakh_reset_translations(preset.ids, 'description')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    hr_manager = env.ref('jakh_core.access_preset_hr_manager', raise_if_not_found=False)
    if hr_manager:
        _reword(hr_manager, HR_PREVIOUS_DESCRIPTION, HR_DESCRIPTION)
    preset = env.ref('jakh_resources.access_preset_plant_manager', raise_if_not_found=False)
    plant = env.ref('jakh_core.group_plant', raise_if_not_found=False)
    if not preset or not plant:
        return
    if plant not in preset.group_ids:
        preset.write({'group_ids': [Command.link(plant.id)]})
    _reword(preset, PREVIOUS_DESCRIPTION, DESCRIPTION)
