"""Forms open for readers who may not open what the form counts."""
from odoo import Command
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.tests.forms import open_form


@tagged('post_install', '-at_install', 'jakh', 'jakh_linked_counts')
class TestLinkedCounts(TransactionCase):
    def test_a_timekeeper_opens_own_leave(self):
        timekeeper = new_test_user(self.env, login='counts.timekeeper', groups='hr_holidays.group_hr_holidays_employee,hr_attendance.group_hr_attendance_officer')
        person = self.env['hr.employee'].create({'name': 'Counts timekeeper', 'user_id': timekeeper.id})
        kind = self.env['hr.work.entry.type'].create({'name': 'Counts leave', 'code': 'COUNTS', 'count_as': 'absence', 'requires_allocation': False})
        leave = self.env['hr.leave'].create({'employee_id': person.id, 'work_entry_type_id': kind.id,
            'request_date_from': '2027-01-11', 'request_date_to': '2027-01-12'})
        self.assertEqual(open_form(leave, timekeeper)['work_entry_type_id']['id'], kind.id)

    def test_a_timekeeper_enters_attendance(self):
        """The form proposes the worker's site work package to a timekeeper, who reads people by their public profile."""
        timekeeper = new_test_user(self.env, login='counts.clock', groups='hr_attendance.group_hr_attendance_user')
        worker = self.env['hr.employee'].create({'name': 'Counts worker'})
        form = Form(self.env['hr.attendance'].with_user(timekeeper))
        form.employee_id = worker
        form.check_in, form.check_out = '2027-01-11 04:00:00', '2027-01-11 12:00:00'
        self.assertEqual(form.save().employee_id, worker)

    def test_hr_opens_a_vehicle_without_its_logs(self):
        officer = new_test_user(self.env, login='counts.hr', groups='hr.group_hr_user')
        fleet = new_test_user(self.env, login='counts.fleet', groups='fleet.fleet_group_manager')
        person = self.env['hr.employee'].create({'name': 'Counts driver'})
        brand = self.env['fleet.vehicle.model.brand'].create({'name': 'Counts'})
        car = self.env['fleet.vehicle'].create({'model_id': self.env['fleet.vehicle.model'].create({'name': 'Counts bus', 'brand_id': brand.id}).id,
            'license_plate': 'COUNTS-1', 'odometer': 1200, 'driver_id': person.work_contact_id.id})
        self.assertFalse(self.env['fleet.vehicle.odometer'].with_user(officer).has_access('read'))
        seen = open_form(car, officer)
        self.assertEqual((seen['odometer'], 'odometer_count' in seen), (1200, False), 'The reading belongs to the vehicle, its log to the fleet')
        self.assertEqual(open_form(car, fleet)['odometer_count'], 1)

    def test_a_planner_opens_a_working_schedule(self):
        planner = new_test_user(self.env, login='counts.planner', groups='project.group_project_user')
        schedule = self.env['resource.calendar'].create({'name': 'Counts shift', 'company_id': self.env.company.id,
            'attendance_ids': [Command.create({'dayofweek': '0', 'hour_from': 7, 'hour_to': 12})]})
        self.assertEqual(open_form(schedule, planner)['name'], 'Counts shift')
