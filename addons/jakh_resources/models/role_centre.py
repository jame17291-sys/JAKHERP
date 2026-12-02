"""Role centres for the resource designations: HR Manager, Timekeeper, Plant & Equipment Manager.

Same contract and helpers as the other families (jakh_core/models/dashboard.py,
jakh_operations/models/role_centre*.py). Every figure is read with the user's
own permissions (no sudo), for the active company only. HR Manager and
Timekeeper share the hr family; each sees only the parts its native groups
cover, so a project-scoped timekeeper sees attendance and its projects' time.

The plant centre (1 November 2026, plan E7) also shows utilisation from approved
site diaries over the last 30 days, machines on hire (hire-ins of items such as
props are counted on the hire-in, not here), hire-ins past their last day and
equipment requests waiting for the plant team's sourcing: quantities, which the
plant team reads (owner decision 2). Money (internal hire Finance accepted, by
the day it posted, as the CVR counts it; hired-in plant received) shows only to
people with financial data, through the field groups that gate the amounts. A
reminder lists lifting machine types that name no operator licence, whose
operators' certificates cannot be checked (decision 14).
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

TIMESHEETS = [('project_id', '!=', False)]
LEAVE_PENDING = [('state', 'in', ['confirm', 'validate1'])]
OPEN_REQUEST = [('state', 'not in', ['done', 'cancelled'])]
REQUESTS = 'maintenance.hr_equipment_request_action'
UTILISATION_DAYS = 30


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
        reminders += self._jakh_training_reminder_rows()
        reports = []
        if user.has_group('jakh_resources.group_training_manager'):
            reports.append((self.env._('Training & renewals'), 'jakh_resources.action_training_assignments'))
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
    def _jakh_plant_equipment(self):
        """Plant and equipment: the equipment register without personal devices (laptops, phones, tablets and radios
        issued to people, R44), which are not plant."""
        if not self._jakh_readable('maintenance.equipment.category'):
            return []
        devices = self.env['maintenance.equipment.category']._jakh_device_categories()
        return [('category_id', 'not in', devices.ids)] if devices else []

    @api.model
    def _jakh_role_centre_plant(self, period):
        scope = self._jakh_scope()
        requests = self._jakh_readable('maintenance.request')
        plant = self._jakh_plant_equipment()
        kpis = [self._jakh_count_balance('equipment', self.env._('Plant and equipment'), 'maintenance.equipment', plant,
                                         'maintenance.hr_equipment_action')]
        if requests:
            kpis += [self._jakh_flow('breakdowns', self.env._('Breakdowns reported'), 'maintenance.request',
                                     scope + [('maintenance_type', '=', 'corrective')], 'jakh_reported_on', None, REQUESTS, period),
                     self._jakh_flow('completed', self.env._('Maintenance completed'), 'maintenance.request',
                                     scope + [('state', '=', 'done')], 'close_date', None, REQUESTS, period),
                     self._jakh_count_balance('open_requests', self.env._('Open maintenance requests'), 'maintenance.request',
                                              OPEN_REQUEST, REQUESTS)]
        kpis += self._jakh_plant_hire_kpis(period)
        kpis.append(self._jakh_count_balance('vehicles', self.env._('Vehicles'), 'fleet.vehicle', [], 'fleet.fleet_vehicle_action'))
        if self._jakh_readable('fleet.vehicle.log.services', 'amount'):
            kpis.append(self._jakh_flow('fleet_costs', self.env._('Fleet service costs'), 'fleet.vehicle.log.services',
                                        scope + [('state', '!=', 'cancelled')], 'date_from', 'amount',
                                        'fleet.fleet_vehicle_log_services_action', period))
        gauges, chart = [], False
        if requests and self._jakh_readable('maintenance.equipment'):
            equipment = self._jakh_total('maintenance.equipment', scope + plant)
            down = len(self.env['maintenance.request']._read_group(
                scope + OPEN_REQUEST + [('maintenance_type', '=', 'corrective'), ('equipment_id', '!=', False)]
                + [('equipment_id.' + name, operator, value) for name, operator, value in plant],
                groupby=['equipment_id']))
            gauges.append(self._jakh_gauge('availability', self.env._('Plant available (no open breakdown)'),
                                           self._jakh_ratio((equipment - down) * 100, equipment), 95, 100, 'percent', 'high',
                                           'maintenance.hr_equipment_action', scope + plant))
        utilisation = self._jakh_plant_utilisation_gauge()
        if utilisation:
            gauges.append(utilisation)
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
                 'fleet.fleet_vehicle_log_contract_action')] + self._jakh_plant_reminders(), scope)
            + self._jakh_lifting_licence_reminder(),
            'reports': self._jakh_reports([
                (self.env._('Maintenance requests'), REQUESTS),
                (self.env._('Equipment register'), 'maintenance.hr_equipment_action'),
                (self.env._('Maintenance analysis'), 'maintenance.maintenance_request_action_reports'),
                (self.env._('Vehicles'), 'fleet.fleet_vehicle_action'),
                (self.env._('Fleet costs'), 'fleet.fleet_costs_reporting_action'),
                (self.env._('Vehicle contracts'), 'fleet.fleet_vehicle_log_contract_action')] + self._jakh_plant_shortcuts()),
            'notice': self.env._('Plant, equipment and vehicles of the active company. Plant availability counts equipment without an open breakdown request; fleet costs are recorded service costs.'),
        }

    # Plant reports and hire-ins (plan E7).

    @api.model
    def _jakh_plant_hire_kpis(self, period):
        """Units on hire, hire-ins past their last day and requests waiting for sourcing (quantities); internal hire
        charged and hired-in plant received for people with financial data only (decision 2)."""
        _ = self.env._
        # Machines: a hire-in of items (props, no machine type) counts its items, not units.
        on_hire = self._jakh_scope() + [('state', '=', 'on_hire'), ('equipment_category_id', '!=', False)]
        overdue = self._jakh_hires_past_their_last_day()
        # As the ledger counts it: charges Finance accepted, on the day they posted.
        charged = self._jakh_scope() + [('state', '=', 'accepted')]
        received = self._jakh_scope() + [('entry_type', '=', 'receipt'), ('cost_source', 'in', ['hire_in', 'lease', 'borrowed'])]
        kpis = []
        if self._jakh_readable('jakh.hire.order', 'units'):
            kpis += [self._jakh_balance('units_on_hire', _('Units on hire'), 'jakh.hire.order', on_hire, 'units',
                                        'jakh_resources.action_hire_orders', unit='count'),
                     self._jakh_count_balance('overdue_off_hires', _('Hire-ins past their last day'), 'jakh.hire.order', overdue,
                                              'jakh_resources.action_hire_orders')]
        kpis.append(self._jakh_count_balance('requests_to_source', _('Requests waiting for sourcing'), 'jakh.equipment.request',
                                             self._jakh_requests_to_source(), 'jakh_resources.action_equipment_requests'))
        if self._jakh_readable('jakh.resource.charge', 'amount'):
            kpis.append(self._jakh_flow('hire_charged', _('Internal hire charged'), 'jakh.resource.charge', charged, 'posting_date',
                                        'amount', 'jakh_resources.action_resource_charges', period))
        if self._jakh_readable('jakh.project.control.entry', 'amount', 'cost_source'):
            kpis.append(self._jakh_flow('hire_in_received', _('Hired-in plant received'), 'jakh.project.control.entry', received,
                                        'date', 'amount', 'jakh_operations.action_control_entries', period))
        return kpis

    @api.model
    def _jakh_hires_past_their_last_day(self):
        return [('state', '=', 'on_hire'), ('hire_to', '<', fields.Date.to_string(fields.Date.context_today(self)))]

    @api.model
    def _jakh_requests_to_source(self):
        """Equipment and tool requests waiting for approval with a machine line the plant team has not sourced."""
        return [('state', '=', 'submitted'),
                ('line_ids', 'any', [('kind', '=', 'machine'), ('sourced_by', '=', False), ('cancelled', '=', False)])]

    @api.model
    def _jakh_plant_utilisation_gauge(self):
        """Worked hours over the hours approved site diaries recorded, over the last 30 days."""
        if not self._jakh_readable('jakh.plant.utilisation', 'worked_hours', 'recorded_hours'):
            return None
        since = fields.Date.to_string(fields.Date.context_today(self) - relativedelta(days=UTILISATION_DAYS))
        domain = self._jakh_scope() + [('date', '>=', since)]
        value = self.env['jakh.plant.utilisation']._jakh_utilisation(domain)
        return self._jakh_gauge('utilisation', self.env._('Plant utilisation (approved site diaries, 30 days)'), value, 70, 100,
                                'percent', 'high', 'jakh_resources.action_plant_utilisation', domain)

    @api.model
    def _jakh_plant_reminders(self):
        _ = self.env._
        soon = fields.Date.to_string(fields.Date.context_today(self) + relativedelta(days=30))
        lifting = ['|', ('jakh_lifting', '=', True), ('jakh_parent_id.jakh_lifting', '=', True)]
        inspections = [('category_id', 'any', lifting), ('jakh_inspection_valid_until', '!=', False),
                       ('jakh_inspection_valid_until', '<=', soon)]
        overdue = self._jakh_hires_past_their_last_day()
        to_source = self._jakh_requests_to_source()
        return [
            (_('Hire-ins past their last day'), 'jakh.hire.order', overdue, 'jakh_resources.action_hire_orders'),
            (_('Requests waiting for sourcing'), 'jakh.equipment.request', to_source, 'jakh_resources.action_equipment_requests'),
            (_('Lifting equipment inspections lapsing within 30 days'), 'maintenance.equipment', inspections,
             'maintenance.hr_equipment_action'),
        ]

    @api.model
    def _jakh_lifting_licence_reminder(self):
        """Lifting machine types and categories naming no operator licence (decision 14 cannot check their operators).
        Seeded categories are shared by every company, so this reminder is not limited to the active company's."""
        if not self._jakh_readable('maintenance.equipment.category'):
            return []
        missing = self.env['maintenance.equipment.category']._jakh_lifting_without_licence()
        domain = [('id', 'in', missing.ids)]
        label = self.env._('Lifting equipment types naming no operator licence')
        return self._jakh_reminders([(label, 'maintenance.equipment.category', domain, 'maintenance.hr_equipment_category_action')])

    @api.model
    def _jakh_plant_shortcuts(self):
        """Plant reports the user may open, under their menu names (one name per report)."""
        _ = self.env._
        rows = [(_('Plant utilisation and idle'), 'jakh_resources.action_plant_utilisation', 'jakh.plant.utilisation'),
                (_('Hire-ins'), 'jakh_resources.action_hire_orders', 'jakh.hire.order'),
                (_('Equipment and tool requests'), 'jakh_resources.action_equipment_requests', 'jakh.equipment.request'),
                (_('Tool and returnable custody'), 'jakh_resources.action_plant_custody', 'jakh.plant.custody')]
        return [(label, action) for label, action, model in rows if self._jakh_readable(model)]


    @api.model
    def _jakh_training_reminder_rows(self):
        if not self.env.user.has_group('jakh_resources.group_training_manager'):
            return []
        today = fields.Date.context_today(self)
        return [(self.env._('Inductions awaiting completion'), 'jakh.training.assignment',
                 [('state', '=', 'assigned'), ('due_date', '<=', today)], 'jakh_resources.action_training_assignments'),
                (self.env._('Training renewals due'), 'jakh.training.assignment',
                 [('state', '=', 'completed'), ('valid_until', '<', today)], 'jakh_resources.action_training_assignments')]

    @api.model
    def _jakh_role_centre_quality_docs(self, period):
        result = super()._jakh_role_centre_quality_docs(period)
        result['reminders'] += self._jakh_reminders(self._jakh_training_reminder_rows(), self._jakh_scope())
        return result
