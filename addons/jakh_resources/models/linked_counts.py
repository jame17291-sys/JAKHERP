"""Counters on standard forms never refuse the form to a reader who may not open what they count (see jakh_operations)."""
from odoo import fields, models


class Vehicle(models.Model):
    _inherit = 'fleet.vehicle'

    # The last reading belongs to the vehicle; HR may open a vehicle and not its log.
    odometer = fields.Float(compute_sudo=True)

    def _compute_count_all(self):
        if self.env['fleet.vehicle.odometer'].has_access('read'):
            return super()._compute_count_all()
        for vehicle in self:
            vehicle.odometer_count = vehicle.service_count = vehicle.contract_count = vehicle.history_count = 0


class WorkingSchedule(models.Model):
    _inherit = 'resource.calendar'

    def _compute_employees_count(self):
        if self.env['hr.version'].has_access('read'):
            return super()._compute_employees_count()
        self.employees_count = 0


class WorkingHours(models.Model):
    _inherit = 'resource.calendar.attendance'

    def _compute_display_name(self):
        # The name shows the time type, which is for HR to change and not a secret.
        super(WorkingHours, self.sudo())._compute_display_name()
