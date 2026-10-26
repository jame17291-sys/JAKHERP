"""Role centres for the resource designations: HR Manager, Timekeeper, Plant & Equipment Manager.

Same contract and helpers as the other families (jakh_core/models/dashboard.py,
jakh_operations/models/role_centre*.py). Every figure is read with the user's
own permissions (no sudo), for the active company only. HR Manager and
Timekeeper share the hr family; each sees only the parts its native groups
cover, so a project-scoped timekeeper sees attendance and its projects' time.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

TIMESHEETS = [('project_id', '!=', False)]
LEAVE_PENDING = [('state', 'in', ['confirm', 'validate1'])]
OPEN_REQUEST = [('state', 'not in', ['done', 'cancelled'])]
REQUESTS = 'maintenance.hr_equipment_request_action'


class Dashboard(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def _jakh_period_domain(self, date_field, period):
        day = fields.Date.to_string
        _today, (start, end), _previous = self._jakh_periods(period)
        return [(date_field, '>=', day(start)), (date_field, '<=', day(end))]

    @api.model
    def _jakh_project_time(self):
        """Timesheet lines that record project work. Approved time off is also
        booked as timesheet lines (on the company's internal project); it is
        absence, so it never counts as project time or as time without a WBS."""
        Line = self.env['account.analytic.line']
        return TIMESHEETS + [(name, '=', False) for name in ('holiday_id', 'global_leave_id') if name in Line._fields]

    @api.model
    def _jakh_role_centre_hr(self, period):
        scope = self._jakh_scope()
        user = self.env.user
        hr_officer = user.has_group('hr.group_hr_user') and self._jakh_readable('hr.employee')
        leave_officer = user.has_group('hr_holidays.group_hr_holidays_user') and self._jakh_readable('hr.leave', 'number_of_days')
        attendance = self._jakh_readable('hr.attendance', 'worked_hours')
        timesheets = self._jakh_readable('account.analytic.line', 'unit_amount', 'jakh_wbs_id')
        # Attendance has no company of its own; it follows the employee's.
        attendance_scope = [('employee_id.company_id', '=', self.env.company.id)]
        # Shifts that started today may still be running: only earlier days can miss a check-out.
        today = fields.Datetime.to_string(fields.Datetime.now().replace(hour=0, minute=0, second=0, microsecond=0))
        project_time = self._jakh_project_time()
        lines = scope + project_time
        kpis = []
        if hr_officer:
            kpis += [self._jakh_count_balance('headcount', self.env._('Headcount'), 'hr.employee', [], 'hr.open_view_employee_list_my'),
                     self._jakh_flow('joiners', self.env._('New joiners'), 'hr.employee', scope, 'first_contract_date', None,
                                     'hr.open_view_employee_list_my', period)]
        if leave_officer:
            kpis += [self._jakh_flow('leave_days', self.env._('Time off taken'), 'hr.leave', scope + [('state', '=', 'validate')],
                                     'request_date_from', 'number_of_days', 'hr_holidays.hr_leave_action_action_approve_department',
                                     period, unit='days'),
                     self._jakh_count_balance('leave_to_approve', self.env._('Time off to approve'), 'hr.leave', LEAVE_PENDING,
                                              'hr_holidays.hr_leave_action_action_approve_department')]
        if attendance:
            kpis.append(self._jakh_flow('attendance_hours', self.env._('Attended hours'), 'hr.attendance', attendance_scope,
                                        'check_in', 'worked_hours', 'hr_attendance.hr_attendance_action', period, unit='count'))
        if timesheets:
            kpis.append(self._jakh_flow('timesheet_hours', self.env._('Timesheet hours'), 'account.analytic.line', lines,
                                        'date', 'unit_amount', 'hr_timesheet.timesheet_action_all', period, unit='count'))
        gauges = []
        if timesheets:
            period_lines = lines + self._jakh_period_domain('date', period)
            charged = self._jakh_total('account.analytic.line', period_lines + [('jakh_wbs_id', '!=', False)], 'unit_amount')
            total = self._jakh_total('account.analytic.line', period_lines, 'unit_amount')
            gauges.append(self._jakh_gauge('wbs_coverage', self.env._('Timesheet hours charged to a WBS'),
                                           self._jakh_ratio(charged * 100, total), 90, 100, 'percent', 'high',
                                           'hr_timesheet.timesheet_action_all', period_lines))
        if attendance:
            since = fields.Datetime.to_string(fields.Datetime.now() - relativedelta(days=30))
            # Shifts as checked in: overtime rules split a shift into linked pieces, all closed.
            recent = attendance_scope + [('check_in', '>=', since), ('check_in', '<', today), ('source_attendance_id', '=', False)]
            closed = self._jakh_total('hr.attendance', recent + [('check_out', '!=', False)])
            gauges.append(self._jakh_gauge('checkouts', self.env._('Attendance with check-out (30 days)'),
                                           self._jakh_ratio(closed * 100, self._jakh_total('hr.attendance', recent)), 95, 100,
                                           'percent', 'high', 'hr_attendance.hr_attendance_action', recent))
        chart = False
        if timesheets:
            series = self._jakh_monthly_series([
                (self.env._('Charged to a WBS'), 'account.analytic.line', lines + [('jakh_wbs_id', '!=', False)], 'date', 'unit_amount', 1),
                (self.env._('Without a WBS'), 'account.analytic.line', lines + [('jakh_wbs_id', '=', False)], 'date', 'unit_amount', 1),
            ], period)
            chart = {'key': 'timesheet_hours', 'label': self.env._('Timesheet hours by month'), 'kind': 'bars',
                     'unit': 'count', 'series': series}
        reminders = []
        if leave_officer:
            reminders += [(self.env._('Time off to approve'), 'hr.leave', LEAVE_PENDING, 'hr_holidays.hr_leave_action_action_approve_department'),
                          (self.env._('Allocations to approve'), 'hr.leave.allocation',
                           LEAVE_PENDING + [('employee_company_id', '=', self.env.company.id)],
                           'hr_holidays.hr_leave_allocation_action_approve_department')]
        if attendance:
            reminders.append((self.env._('Missing check-outs'), 'hr.attendance',
                              attendance_scope + [('check_out', '=', False), ('check_in', '<', today)], 'hr_attendance.hr_attendance_action'))
        if timesheets:
            reminders.append((self.env._('Timesheets without a WBS'), 'account.analytic.line',
                              project_time + [('jakh_wbs_id', '=', False)] + self._jakh_period_domain('date', period),
                              'hr_timesheet.timesheet_action_all'))
        reports = []
        if hr_officer:
            reports.append((self.env._('Employees'), 'hr.open_view_employee_list_my'))
        if leave_officer:
            reports.append((self.env._('Time off'), 'hr_holidays.hr_leave_action_action_approve_department'))
        if attendance:
            reports.append((self.env._('Attendances'), 'hr_attendance.hr_attendance_action'))
        if timesheets:
            reports += [(self.env._('All timesheets'), 'hr_timesheet.timesheet_action_all'),
                        (self.env._('Timesheets by project'), 'hr_timesheet.timesheet_action_report_by_project')]
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': gauges, 'chart': chart,
            'reminders': self._jakh_reminders(reminders, scope), 'reports': self._jakh_reports(reports),
            'notice': self.env._('People, attendance and project time of the active company, within your access. Payroll and WPS stay with the specialist payroll system.'),
        }

    @api.model
    def _jakh_role_centre_plant(self, period):
        scope = self._jakh_scope()
        requests = self._jakh_readable('maintenance.request')
        kpis = [self._jakh_count_balance('equipment', self.env._('Plant and equipment'), 'maintenance.equipment', [],
                                         'maintenance.hr_equipment_action')]
        if requests:
            kpis += [self._jakh_flow('breakdowns', self.env._('Breakdowns reported'), 'maintenance.request',
                                     scope + [('maintenance_type', '=', 'corrective')], 'jakh_reported_on', None, REQUESTS, period),
                     self._jakh_flow('completed', self.env._('Maintenance completed'), 'maintenance.request',
                                     scope + [('state', '=', 'done')], 'close_date', None, REQUESTS, period),
                     self._jakh_count_balance('open_requests', self.env._('Open maintenance requests'), 'maintenance.request',
                                              OPEN_REQUEST, REQUESTS)]
        kpis.append(self._jakh_count_balance('vehicles', self.env._('Vehicles'), 'fleet.vehicle', [], 'fleet.fleet_vehicle_action'))
        if self._jakh_readable('fleet.vehicle.log.services', 'amount'):
            kpis.append(self._jakh_flow('fleet_costs', self.env._('Fleet service costs'), 'fleet.vehicle.log.services',
                                        scope + [('state', '!=', 'cancelled')], 'date_from', 'amount',
                                        'fleet.fleet_vehicle_log_services_action', period))
        gauges, chart = [], False
        if requests and self._jakh_readable('maintenance.equipment'):
            equipment = self._jakh_total('maintenance.equipment', scope)
            down = len(self.env['maintenance.request']._read_group(
                scope + OPEN_REQUEST + [('maintenance_type', '=', 'corrective'), ('equipment_id', '!=', False)],
                groupby=['equipment_id']))
            gauges.append(self._jakh_gauge('availability', self.env._('Plant available (no open breakdown)'),
                                           self._jakh_ratio((equipment - down) * 100, equipment), 95, 100, 'percent', 'high',
                                           'maintenance.hr_equipment_action', scope))
        if requests:
            # Completed work by its close date: record creation times would put
            # imported or migrated maintenance history all in one month.
            done = scope + [('state', '=', 'done')]
            since = fields.Date.to_string(fields.Date.context_today(self) - relativedelta(days=90))
            recent = done + [('close_date', '>=', since)]
            planned = self._jakh_total('maintenance.request', recent + [('maintenance_type', '=', 'preventive')])
            gauges.append(self._jakh_gauge('planned_share', self.env._('Planned share of completed maintenance (90 days)'),
                                           self._jakh_ratio(planned * 100, self._jakh_total('maintenance.request', recent)),
                                           60, 100, 'percent', 'high', REQUESTS, recent))
            chart = self._jakh_monthly_count_chart('requests', self.env._('Maintenance completed by month'), [
                (self.env._('Preventive'), 'maintenance.request', done + [('maintenance_type', '=', 'preventive')], 'close_date'),
                (self.env._('Breakdowns'), 'maintenance.request', done + [('maintenance_type', '=', 'corrective')], 'close_date')],
                period)
        now = fields.Datetime.to_string(fields.Datetime.now())
        soon = fields.Date.to_string(fields.Date.context_today(self) + relativedelta(days=30))
        return {
            'kpis': [kpi for kpi in kpis if kpi], 'gauges': gauges, 'chart': chart,
            'reminders': self._jakh_reminders([
                (self.env._('Overdue maintenance'), 'maintenance.request', OPEN_REQUEST + [('schedule_date', '<', now)], REQUESTS),
                (self.env._('Open breakdowns'), 'maintenance.request', OPEN_REQUEST + [('maintenance_type', '=', 'corrective')], REQUESTS),
                (self.env._('Booked plant with an open breakdown'), 'jakh.resource.assignment',
                 [('state', '=', 'approved'), ('end_at', '>=', now),
                  ('resource_id.equipment_id.maintenance_ids', 'any', OPEN_REQUEST + [('maintenance_type', '=', 'corrective')])],
                 'jakh_operations.action_resource_assignments'),
                (self.env._('Services due by hours'), 'maintenance.equipment', [('jakh_service_due', '=', True)],
                 'maintenance.hr_equipment_action'),
                (self.env._('Repair parts waiting for stores'), 'maintenance.request',
                 OPEN_REQUEST + [('jakh_parts_to_issue', '=', True)], REQUESTS),
                (self.env._('Vehicle services to complete'), 'fleet.vehicle.log.services', [('state', 'in', ['new', 'running'])],
                 'fleet.fleet_vehicle_log_services_action'),
                (self.env._('Vehicle contracts expired or due within 30 days'), 'fleet.vehicle.log.contract',
                 ['|', ('state', '=', 'expired'), '&', ('state', '=', 'open'), ('expiration_date', '<=', soon)],
                 'fleet.fleet_vehicle_log_contract_action')], scope),
            'reports': self._jakh_reports([
                (self.env._('Maintenance requests'), REQUESTS),
                (self.env._('Equipment register'), 'maintenance.hr_equipment_action'),
                (self.env._('Maintenance analysis'), 'maintenance.maintenance_request_action_reports'),
                (self.env._('Vehicles'), 'fleet.fleet_vehicle_action'),
                (self.env._('Fleet costs'), 'fleet.fleet_costs_reporting_action'),
                (self.env._('Vehicle contracts'), 'fleet.fleet_vehicle_log_contract_action')]),
            'notice': self.env._('Plant, equipment and vehicles of the active company. Plant availability counts equipment without an open breakdown request; fleet costs are recorded service costs.'),
        }
