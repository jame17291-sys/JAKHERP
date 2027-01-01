"""People, time, plant and fleet for the JAKH sales demonstration (jakh_resources).

seed_sales_demo.SalesDemo.run() calls seed_resources(demo) when the HR apps are
installed, in the same transaction. Everything goes into the demonstration
company through the normal actions, as the named demonstration people:

- HR Manager: departments, job positions and 60 employees (the demonstration
  users are linked to their own employee records), annual leave allocations
  and a year of time off, with requests and allocations waiting for approval;
- Timekeeper: two weeks of attendance (a few check-outs still missing) and
  three months of weekly timesheets on the live projects and their WBS;
- Plant & Equipment Manager: the plant register with a year of preventive
  maintenance and breakdowns (three open, one overdue), and vehicles with
  services and insurance or lease contracts (one expiring soon).

People with an account request their own time off (employee self-service comes
with their designation); department managers with an account approve their
team's requests first, which upstream records as the Time Off Responsible group.
The standard UAE time-off types are used as they are. The data follows the UAE
calendar year (uae_calendar.py): HR enters the official UAE public holidays as
the company's public holidays, annual leave is allocated from 1 January to
31 December and each leave stays within one year, and time off, attendance and
timesheets fall on UAE working days only (offices Monday to Friday, sites also
on Saturday, never on a public holiday). No other country's calendar is used.
The only records shared with other companies are three fictional vehicle brands
and their models.
Everyone works on Dubai time. Names are fictional
and partners and brands carry "(Demo)". No email, payroll, WPS or vendor
transport is used. Community timesheets have no validation step, so none wait.
"""
from datetime import date, datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from uae_calendar import holidays_between, is_working_day, working_day, working_days

# Dubai has no daylight saving: local site times are UTC + 4.
DUBAI = timedelta(hours=4)

DEPARTMENTS = [('projects', 'Projects'), ('site', 'Site'), ('commercial', 'Commercial'), ('finance', 'Finance'),
               ('procurement', 'Procurement'), ('hse', 'HSE'), ('plant', 'Plant'), ('admin', 'HR & Admin')]
# Demonstration users (designation preset code) -> department and job position.
USER_JOBS = {
    'director': ('projects', 'Operations Director'), 'project_manager': ('projects', 'Project Manager'),
    'planner': ('projects', 'Planning Engineer'), 'technical_engineer': ('projects', 'Technical Engineer'),
    'document_controller': ('projects', 'Document Controller'), 'site_engineer': ('site', 'Site Engineer'),
    'commercial_manager': ('commercial', 'Commercial Manager'), 'quantity_surveyor': ('commercial', 'Quantity Surveyor'),
    'tendering_manager': ('commercial', 'Tendering Manager'), 'estimator': ('commercial', 'Estimator'),
    'cfo': ('finance', 'Chief Financial Officer'),
    'accountant': ('finance', 'Accountant'), 'project_accountant': ('finance', 'Project Accountant'),
    'ap_clerk': ('finance', 'Accounts Payable Clerk'), 'ar_clerk': ('finance', 'Accounts Receivable Clerk'),
    'auditor': ('finance', 'Internal Auditor'), 'purchase_manager': ('procurement', 'Purchasing Manager'),
    'procurement': ('procurement', 'Procurement Officer'), 'subcontractor_manager': ('procurement', 'Subcontracts Manager'),
    'inventory_manager': ('procurement', 'Inventory Manager'), 'storekeeper': ('procurement', 'Storekeeper'),
    'quality_hse': ('hse', 'QA/QC and HSE Manager'), 'plant_manager': ('plant', 'Plant & Equipment Manager'),
    'hr_manager': ('admin', 'HR Manager'), 'timekeeper': ('admin', 'Timekeeper'),
}
# Employees without a user account: fictional names.
STAFF = [
    ('Bilal Chaudhry', 'site', 'Construction Manager'), ('Ramesh Pillai', 'site', 'Site Supervisor'),
    ('Kareem Mostafa', 'site', 'Site Supervisor'), ('Sunil Perera', 'site', 'Site Supervisor'),
    ('Jomon Varghese', 'site', 'General Foreman'), ('Arif Hossain', 'site', 'General Foreman'),
    ('Ajay Thakur', 'site', 'Land Surveyor'), ('Mahmoud Saeed', 'site', 'Land Surveyor'),
    ('Prakash Iyer', 'site', 'MEP Supervisor'), ('Elias Mansour', 'site', 'MEP Supervisor'),
    ('Dinesh Rao', 'site', 'Foreman'), ('Babu Thomas', 'site', 'Foreman'),
    ('Shafiq Rahman', 'site', 'Foreman'), ('Nabil Aoun', 'site', 'Foreman'),
    ('Gaurav Malhotra', 'plant', 'Plant Mechanic'), ('Ali Akbar', 'plant', 'Plant Mechanic'),
    ('Senthil Kumar', 'plant', 'Crane Operator'), ('Rizwan Ahmed', 'plant', 'Crane Operator'),
    ('Manoj Pandey', 'plant', 'Excavator Operator'), ('Kamal Uddin', 'plant', 'Excavator Operator'),
    ('Abdul Basit', 'plant', 'Heavy Vehicle Driver'), ('Ranjit Singh', 'plant', 'Heavy Vehicle Driver'),
    ('Wasim Qadir', 'plant', 'Bus Driver'), ('Lalith Fernando', 'plant', 'Plant Electrician'),
    ('Hamza Tariq', 'hse', 'HSE Officer'), ('Rachel Dsouza', 'hse', 'HSE Officer'),
    ('Kevin Fernandes', 'hse', 'Safety Officer'), ('Salma Khalil', 'admin', 'Public Relations Officer'),
    ('Noor Fatima', 'admin', 'Administration Assistant'), ('Deepa Krishnan', 'admin', 'HR Officer'),
    ('Hani Barakat', 'projects', 'Senior Project Engineer'), ('Sneha Kulkarni', 'projects', 'Project Engineer'),
    ('Faisal Qasim', 'projects', 'Project Engineer'), ('Rohan Desai', 'commercial', 'Assistant Quantity Surveyor'),
]
# Department key -> manager (designation code or staff name).
MANAGERS = {'projects': 'director', 'site': 'Bilal Chaudhry', 'commercial': 'commercial_manager', 'finance': 'cfo',
            'procurement': 'purchase_manager', 'hse': 'quality_hse', 'plant': 'plant_manager', 'admin': 'hr_manager'}
SITE_DEPARTMENTS = ('site', 'plant', 'hse')  # six-day week, 07:00-17:00; offices work five days, 08:00-17:00
# Office people who book their week across the live projects.
PROJECT_OFFICE = ('project_manager', 'planner', 'technical_engineer', 'document_controller', 'quantity_surveyor', 'quality_hse')

# Plant register: (name, category, purchase value AED, service interval in months, job key).
EQUIPMENT = [
    ('Tower crane TC-01', 'Cranes', 950000, 1, 'tower'), ('Tower crane TC-02', 'Cranes', 880000, 1, 'villas'),
    ('Mobile crane 50 t', 'Cranes', 1350000, 1, 'warehouse'),
    ('Crawler excavator 30 t EX-01', 'Earthmoving', 720000, 1, 'warehouse'),
    ('Crawler excavator 30 t EX-02', 'Earthmoving', 720000, 1, 'villas'),
    ('Wheel loader 3.5 m³', 'Earthmoving', 540000, 1, 'warehouse'),
    ('Backhoe loader BL-01', 'Earthmoving', 310000, 1, 'villas'), ('Backhoe loader BL-02', 'Earthmoving', 310000, 1, 'school'),
    ('Diesel generator 500 kVA GEN-01', 'Power and air', 210000, 1, 'tower'),
    ('Diesel generator 500 kVA GEN-02', 'Power and air', 210000, 1, 'warehouse'),
    ('Diesel generator 250 kVA GEN-03', 'Power and air', 120000, 1, 'villas'),
    ('Diesel generator 250 kVA GEN-04', 'Power and air', 120000, 1, 'school'),
    ('Air compressor 750 cfm', 'Power and air', 95000, 3, 'tower'),
    ('Concrete pump truck 42 m', 'Concrete and compaction', 1100000, 1, 'tower'),
    ('Vibratory roller 10 t', 'Concrete and compaction', 260000, 3, 'warehouse'),
    ('Dewatering pump 6 in DP-01', 'Pumps', 45000, 3, 'tower'), ('Dewatering pump 6 in DP-02', 'Pumps', 45000, 3, 'warehouse'),
    ('Submersible pump 3 in', 'Pumps', 12000, 3, 'villas'),
    ('Telehandler 17 m TH-01', 'Access and handling', 330000, 1, 'tower'),
    ('Telehandler 17 m TH-02', 'Access and handling', 330000, 1, 'villas'),
]
# Completed breakdown repairs: (equipment index, months ago, fault, repair hours).
BREAKDOWNS = [
    (3, 11, 'Hydraulic hose burst on the boom', 6), (8, 10, 'Alternator bearing failure', 10),
    (0, 9, 'Slew brake fault', 8), (13, 8, 'Boom cylinder seal leak', 12), (5, 8, 'Starter motor failure', 4),
    (17, 7, 'Overheating: fan belt replaced', 3), (9, 6, 'Fuel injector fault', 7), (2, 5, 'Hoist rope damaged, replaced', 14),
    (6, 4, 'Radiator leak', 5), (14, 4, 'Vibration drum bearing noise', 6), (10, 3, 'Battery and charging fault', 2),
    (4, 2, 'Track tension and roller wear', 9), (15, 2, 'Pump impeller wear', 4), (18, 1, 'Stabiliser sensor fault', 3),
]
# Open breakdowns: (equipment index, reported days ago, scheduled days from today, fault, priority).
OPEN_BREAKDOWNS = [
    (4, 2, 1, 'Hydraulic oil leak at the boom cylinder', '2'),
    (10, 9, -5, 'AVR fault: voltage fluctuation under load', '3'),  # overdue
    (1, 1, 2, 'Slew ring noise under load', '3'),
]
# Vehicles: (model key, plate, driver staff name or designation code, purchase value AED).
MODELS = {'pickup': ('Double-cab pickup 4x4', 'Falcon Motors', 'car', 5),
          'bus': ('Staff bus 66 seats', 'Gulf Coachworks', 'other', 66),
          'tanker': ('Water tanker 5,000 gallons', 'Oasis Trucks', 'other', 2)}
VEHICLES = [
    ('pickup', 'DXB K 48213', 'site_engineer', 135000), ('pickup', 'DXB K 48214', 'Bilal Chaudhry', 135000),
    ('pickup', 'DXB L 51907', 'Ramesh Pillai', 128000), ('pickup', 'DXB L 51908', 'Hamza Tariq', 128000),
    ('pickup', 'DXB M 60342', 'plant_manager', 142000),
    ('bus', 'DXB F 21566', 'Wasim Qadir', 420000), ('bus', 'DXB F 21567', 'Abdul Basit', 420000), ('bus', 'DXB F 30118', False, 395000),
    ('tanker', 'DXB H 77410', 'Ranjit Singh', 380000), ('tanker', 'DXB H 77411', False, 380000),
]


def _working_days(start, count, six_day):
    """`count` UAE working days from `start`: Monday to Friday, Saturday too on site, no public holidays."""
    return working_days(start, count, six_day)


def _monday(day):
    return day - timedelta(days=day.weekday())


def _utc(day, hour, minute=0):
    """A Dubai local time on `day` as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour, 0)) + timedelta(minutes=minute) - DUBAI


class Resources:
    def __init__(self, demo):
        from odoo import fields
        self.demo, self.company = demo, demo.company
        self.today = demo.real_today
        # Wall-clock now, read before any frozen clock: today's open shifts never start in the future.
        self.now = fields.Datetime.now()

        self.hr, self.timekeeper, self.plant = (self._person(demo.people[code]) for code in ('hr_manager', 'timekeeper', 'plant_manager'))
        self.employees, self.departments, self.leaves, self.site_staff = {}, {}, {}, set()

    def _person(self, user):
        """A demonstration person acting in the demonstration company only."""
        return self.demo.env(user=user, context=dict(self.demo.env.context, allowed_company_ids=[self.company.id]))

    # ------------------------------------------------------------ people

    def people(self):
        env, company = self.hr, self.company
        self.departments = {key: env['hr.department'].create({'name': name, 'company_id': company.id})
                            for key, name in DEPARTMENTS}
        titles = sorted({title for _department, title in USER_JOBS.values()} | {title for _name, _department, title in STAFF})
        jobs = {title: job for title, job in zip(titles, env['hr.job'].create([{'name': title, 'company_id': company.id} for title in titles]))}
        rows = [(code, user.name, *USER_JOBS[code], user) for code, user in self.demo.people.items() if code in USER_JOBS]
        rows += [(name, name, department, title, None) for name, department, title in STAFF]
        values = []
        for index, (_key, name, department, title, user) in enumerate(rows):
            # Joined between one and eight years ago.
            hired = self.today - relativedelta(years=1 + index % 7, months=index % 11, day=1)
            values.append({'name': name, 'company_id': company.id, 'department_id': self.departments[department].id,
                           'job_id': jobs[title].id, 'job_title': title, 'tz': 'Asia/Dubai',
                           'date_version': hired, 'contract_date_start': hired,
                           **({'user_id': user.id} if user else {})})
        for (key, _name, department, *_rest), employee in zip(rows, env['hr.employee'].create(values)):
            self.employees[key] = employee
            if department in SITE_DEPARTMENTS:
                self.site_staff.add(key)
        for key, manager in MANAGERS.items():
            self.departments[key].manager_id = self.employees[manager]
        # HR names each department manager who has an account as the team's time off
        # approver (upstream then gives them the Time Off Responsible group).
        for key, manager in MANAGERS.items():
            approver = self.employees[manager].user_id
            team = self.departments[key].member_ids - self.employees[manager]
            if approver and team:
                team.write({'leave_manager_id': approver.id})
        self.demo.save('resources_department_site', self.departments['site'])
        self.demo.save('resources_employee_hr_manager', self.employees['hr_manager'])

    # ------------------------------------------------------------ time off

    def _type(self, code):
        Types = self.hr['hr.work.entry.type']
        types = Types.search([('code', '=', code), ('country_id', 'in', [self.company.country_id.id, False]),
                              ('time_off_selectable', '=', True)])
        return types.filtered(lambda kind: kind.country_id == self.company.country_id)[:1] or types[:1]

    def public_holidays(self):
        """HR enters each official UAE public holiday for the company two weeks ahead, for
        last year, this year and as far into next year as the data goes."""
        kind = self.hr.ref('hr_work_entry.uae_public_holiday_entry_type', raise_if_not_found=False)
        if self.company.country_id.code != 'AE' or not kind:
            from seed_construction_demo import RecoveryRejected
            raise RecoveryRejected('The demonstration company must be in the UAE, with the UAE public holiday time type.')
        first = date(self.today.year - 1, 1, 1)
        last = max(date(self.today.year, 12, 31), self.today + timedelta(days=60))
        holidays, opening = self.hr['resource.calendar.leaves'], working_days(first, 1)[0]
        for start, end, occasion in holidays_between(first, last):
            with self.demo.at(max(start - timedelta(days=14), opening)):
                # No working hours given: the holiday applies to every working schedule of the company.
                holidays |= self.hr['resource.calendar.leaves'].create({
                    'name': occasion, 'company_id': self.company.id, 'calendar_id': False, 'work_entry_type_id': kind.id,
                    'date_from': _utc(start, 0), 'date_to': _utc(end, 23, 59) + timedelta(seconds=59)})
        self.summary = {'public_holidays': len(holidays)}

    def time_off(self):
        demo, env = self.demo, self.hr
        # Public holidays first, so leave durations leave them out.
        self.public_holidays()
        annual, sick, compensatory = self._type('AE-ANNUAL'), self._type('AE-SICK-FULL'), self._type('LEAVE105')
        if not (annual and sick and compensatory):
            from seed_construction_demo import RecoveryRejected
            raise RecoveryRejected('The standard paid, sick and compensatory time-off types are missing.')
        employees = list(self.employees.values())
        allocations = env['hr.leave.allocation']
        # The holidays asked for below lie up to six weeks ahead, so near the end of a year the next one is needed too.
        for year in range(self.today.year - 1, (self.today + timedelta(days=45)).year + 1):
            with demo.at(datetime(year, 1, 4).date()):
                batch = env['hr.leave.allocation'].create([{
                    'name': 'Annual leave %d' % year, 'employee_id': employee.id, 'work_entry_type_id': annual.id,
                    'number_of_days': 30, 'date_from': datetime(year, 1, 1).date(), 'date_to': datetime(year, 12, 31).date(),
                } for employee in employees])
                batch.action_approve()
                allocations |= batch
        # About thirty approved holidays over the year and a few sick days, all
        # over by three weeks ago (attendance and recent timesheets follow).
        for index, employee in enumerate(employees[::2]):
            start = _monday(self.today - timedelta(days=335 - index * 10))
            days = _working_days(start, (5, 10, 3, 14, 7)[index % 5], False)
            # Each year's allocation covers that year: a holiday ends by 31 December.
            days = [day for day in days if day.year == start.year]
            self._leave(employee, annual, days, 'Annual leave', requested=start - timedelta(days=21), approved=start - timedelta(days=14))
        for index, employee in enumerate(employees[1::7]):
            start = self.today - timedelta(days=300 - index * 35)
            days = _working_days(start, 1 + index % 2, False)
            self._leave(employee, sick, days, 'Sick leave (medical certificate on file)', requested=days[-1] + timedelta(days=1),
                        approved=days[-1] + timedelta(days=1))
        # Waiting for approval now (HR's own entries are approved at once): three people
        # asked for holidays themselves and a manager asked for a crane operator, who has
        # no account. Managers approved two at the first level, so those wait for HR.
        # Two allocation requests wait too.
        pending = env['hr.leave']
        for index, (key, first_level) in enumerate((('estimator', False), ('ap_clerk', True), ('Senthil Kumar', True), ('planner', False))):
            employee = self.employees[key]
            requester, manager = (self._person(user) for user in (employee.user_id or employee.leave_manager_id, employee.leave_manager_id))
            start = _monday(self.today + timedelta(days=10 + index * 7))
            days = _working_days(start, (10, 5, 3, 5)[index], False)
            days = [day for day in days if day.year == start.year]
            requested = self.today - timedelta(days=4 - index)
            leave = self._leave(employee, annual, days, 'Annual leave', requested=requested, env=requester)
            if first_level:
                with demo.at(requested + timedelta(days=1)):
                    leave.with_env(manager).action_approve()
            pending |= leave
        with demo.at(self.today - timedelta(days=2)):
            requests = env['hr.leave.allocation'].create([{
                'name': 'Compensatory days: Sunday concrete pours', 'employee_id': self.employees[key].id,
                'work_entry_type_id': compensatory.id, 'number_of_days': 2, 'date_from': self.today,
            } for key in ('Jomon Varghese', 'Arif Hossain')])
        demo.save('resources_leave_waiting', pending[:1])
        demo.save('resources_allocation_waiting', requests[:1])
        self.summary.update(allocations=len(allocations), pending_leaves=len(pending), pending_allocations=len(requests))

    def _leave(self, employee, kind, days, name, requested, approved=None, env=None):
        with self.demo.at(requested):
            leave = (env or self.hr)['hr.leave'].create({'name': name, 'employee_id': employee.id, 'work_entry_type_id': kind.id,
                                                'request_date_from': days[0], 'request_date_to': days[-1]})
        if approved:
            with self.demo.at(approved):
                while leave.state != 'validate':
                    leave.action_approve()
        self.leaves.setdefault(employee.id, []).append((days[0], days[-1]))
        return leave

    def _on_leave(self, employee, first, last):
        return any(start <= last and end >= first for start, end in self.leaves.get(employee.id, ()))

    # ------------------------------------------------------------ attendance and timesheets

    def attendance(self):
        env = self.timekeeper
        first = self.today - timedelta(days=14)
        # Three people forgot to check out (the last working day and the one before); they have not checked in since.
        forgot = {'Dinesh Rao': 1, 'Babu Thomas': 1, 'Manoj Pandey': 2}
        values = []
        for index, (key, employee) in enumerate(self.employees.items()):
            site = key in self.site_staff
            start = 7 if site else 8  # Dubai time: sites start at 07:00, offices at 08:00
            days = [day for day in _working_days(first, 14, site) if day < self.today]
            if key in forgot:
                days = days[:len(days) - forgot[key] + 1]
            for number, day in enumerate(days):
                if self._on_leave(employee, day, day):
                    continue
                check_in = _utc(day, start, (index * 7 + number * 3) % 20)
                # An unpaid lunch hour: offices work eight hours, sites nine (one hour of overtime).
                worked = timedelta(hours=10, minutes=(index + number) % 20) if site else timedelta(hours=9)
                open_shift = key in forgot and number == len(days) - 1
                values.append({'employee_id': employee.id, 'check_in': check_in} if open_shift else
                              {'employee_id': employee.id, 'check_in': check_in, 'check_out': check_in + worked, 'break_duration': 1.0})
            # On site this morning (still checked in).
            check_in = _utc(self.today, start, index % 15)
            if site and key not in forgot and is_working_day(self.today, six_day=True) and check_in < self.now:
                values.append({'employee_id': employee.id, 'check_in': check_in})
        records = env['hr.attendance'].create(values)
        self.summary.update(attendance=len(records), missing_checkouts=len(forgot))

    def timesheets(self):
        jobs = [job for job in self.demo.jobs if not job['spec'].get('closed')]
        if not jobs:
            return
        people = [key for key in self.employees if key in self.site_staff or key in PROJECT_OFFICE]
        people = [key for key in people if key not in ('plant_manager', 'Ali Akbar', 'Gaurav Malhotra', 'Lalith Fernando', 'Wasim Qadir')]
        values = []
        for week in range(13, -1, -1):
            monday = _monday(self.today) - timedelta(weeks=week)
            for index, key in enumerate(people):
                employee = self.employees[key]
                site = key in self.site_staff
                last = min(monday + timedelta(days=5 if site else 4), self.today - timedelta(days=1))
                if last < monday or self._on_leave(employee, monday, last):
                    continue
                # Public holidays are booked by the native time-off timesheets, not to projects.
                worked = [day for day in (monday + timedelta(days=offset) for offset in range((last - monday).days + 1))
                          if is_working_day(day, six_day=site)]
                if not worked:
                    continue
                last, hours = worked[-1], (9 if site else 8) * len(worked)
                # Office people split the week between two projects; site people stay on theirs.
                shares = [(jobs[index % len(jobs)], 1.0)] if site else [(jobs[index % len(jobs)], 0.5), (jobs[(index + 1) % len(jobs)], 0.5)]
                for number, (job, share) in enumerate(shares):
                    wbs_list = job['wbs_list']
                    wbs = wbs_list[(week + index + number) % len(wbs_list)]
                    general = (week * len(people) + index) % 13 == 0  # some time is booked to the project only
                    values.append({
                        'name': 'Site supervision and general attendance' if general else 'Week %s: %s' % (monday.strftime('%V'), wbs.name),
                        'project_id': job['project'].id, 'jakh_wbs_id': False if general else wbs.id,
                        'employee_id': employee.id, 'date': last, 'unit_amount': hours * share})
        lines = self.timekeeper['account.analytic.line'].create(values)
        self.summary.update(timesheet_lines=len(lines), timesheet_hours=sum(lines.mapped('unit_amount')))
        self.demo.save('resources_timesheet', lines[-1:])

    # ------------------------------------------------------------ plant and equipment

    def equipment(self):
        demo, env, company = self.demo, self.plant, self.company
        done, in_progress = env.ref('maintenance.stage_3'), env.ref('maintenance.stage_1')
        team = env['maintenance.team'].create({'name': 'Plant workshop', 'company_id': company.id})
        categories = {}
        for _name, category, *_rest in EQUIPMENT:
            if category not in categories:
                categories[category] = env['maintenance.equipment.category'].create({
                    'name': category, 'company_id': company.id, 'technician_user_id': demo.people['plant_manager'].id})
        projects = {job['spec']['key']: job['project'] for job in demo.jobs}
        technician = demo.people['plant_manager']
        equipment = env['maintenance.equipment'].create([{
            'name': name, 'category_id': categories[category].id, 'company_id': company.id, 'maintenance_team_id': team.id,
            'technician_user_id': technician.id, 'equipment_assign_to': 'department', 'department_id': self.departments['plant'].id,
            'effective_date': self.today - relativedelta(years=1 + index % 4, months=index % 7), 'cost': cost,
            'serial_no': 'JSD-PL-%03d' % (index + 1),
            'note': '<p>Deployed to %s.</p>' % projects[job].name if job in projects else False,
        } for index, (name, category, cost, _interval, job) in enumerate(EQUIPMENT)])
        # Preventive services recur monthly or quarterly; each completed service schedules the next.
        overdue_service = 2  # the mobile crane's latest monthly service has slipped
        services = 0
        for index, (machine, (_name, _category, _cost, interval, _job)) in enumerate(zip(equipment, EQUIPMENT)):
            first = working_day(self.today - relativedelta(months=11, day=5 + index), six_day=True)
            with demo.at(first - timedelta(days=7)):
                request = env['maintenance.request'].create({
                    'name': '%s service' % ('250-hour' if interval == 1 else 'Quarterly'), 'equipment_id': machine.id,
                    'maintenance_type': 'preventive', 'maintenance_team_id': team.id, 'user_ids': [(6, 0, technician.ids)],
                    'schedule_date': _utc(first, 7), 'duration': 4 if interval == 1 else 6, 'recurring_maintenance': True,
                    'repeat_interval': interval, 'repeat_unit': 'month', 'repeat_type': 'forever'})
            while True:
                due = request.schedule_date.date()
                if due >= self.today - timedelta(days=2) or (index == overdue_service and due >= self.today - timedelta(days=20)):
                    break
                with demo.at(due + timedelta(days=index % 2)):
                    request.write({'stage_id': done.id, 'state': 'done'})
                services += 1
                request = env['maintenance.request'].search([('equipment_id', '=', machine.id), ('maintenance_type', '=', 'preventive'),
                                                             ('state', 'not in', ['done', 'cancelled'])], limit=1)
        for index, months, fault, hours in BREAKDOWNS:
            day = working_day(self.today - relativedelta(months=months, day=3 + index), six_day=True)
            with demo.at(day):
                request = env['maintenance.request'].create({
                    'name': fault, 'equipment_id': equipment[index].id, 'maintenance_type': 'corrective', 'priority': '2',
                    'maintenance_team_id': team.id, 'user_ids': [(6, 0, technician.ids)], 'schedule_date': _utc(day, 8), 'duration': hours})
            with demo.at(day + timedelta(days=1 + hours // 8)):
                request.write({'stage_id': done.id, 'state': 'done'})
        open_breakdowns = env['maintenance.request']
        for index, reported, scheduled, fault, priority in OPEN_BREAKDOWNS:
            with demo.at(self.today - timedelta(days=reported)):
                open_breakdowns |= env['maintenance.request'].create({
                    'name': fault, 'equipment_id': equipment[index].id, 'maintenance_type': 'corrective', 'priority': priority,
                    'maintenance_team_id': team.id, 'user_ids': [(6, 0, technician.ids)], 'stage_id': in_progress.id,
                    'schedule_date': _utc(self.today + timedelta(days=scheduled), 8), 'duration': 6})
        demo.save('resources_equipment_tower_crane', equipment[0])
        demo.save('resources_breakdown_overdue', open_breakdowns[1])
        self.summary.update(equipment=len(equipment), preventive_done=services, breakdowns=len(BREAKDOWNS) + len(open_breakdowns))

    # ------------------------------------------------------------ fleet

    def fleet(self):
        demo, env, company = self.demo, self.plant, self.company
        # Vendors are master data: the director adds them, as for the other suppliers.
        partner = demo.actor_env('director')['res.partner'].create
        workshop = partner({'name': 'Al Quoz Auto Workshop', 'is_company': True, 'company_id': company.id, 'supplier_rank': 1})
        insurer = partner({'name': 'Sandstone Insurance', 'is_company': True, 'company_id': company.id, 'supplier_rank': 1})
        lessor = partner({'name': 'Dunes Fleet Leasing', 'is_company': True, 'company_id': company.id, 'supplier_rank': 1})
        Type = env['fleet.service.type']
        kinds = {key: Type.create({'name': name, 'category': category, 'company_id': company.id}) for key, name, category in (
            ('service', 'Periodic service', 'service'), ('tyres', 'Tyre replacement', 'service'),
            ('brakes', 'Brake and suspension repair', 'service'), ('insurance', 'Comprehensive insurance', 'contract'),
            ('lease', 'Operating lease', 'contract'))}
        models = {}
        for key, (name, brand, kind, seats) in MODELS.items():
            brand = env['fleet.vehicle.model.brand'].search([('name', '=', brand)], limit=1) or env['fleet.vehicle.model.brand'].create({'name': brand})
            models[key] = env['fleet.vehicle.model'].create({'name': name, 'brand_id': brand.id, 'vehicle_type': kind,
                                                             'seats': seats, 'default_fuel_type': 'diesel'})
        registered = env.ref('fleet.fleet_vehicle_state_registered', raise_if_not_found=False)
        vehicles = env['fleet.vehicle'].create([{
            'model_id': models[model].id, 'license_plate': plate, 'company_id': company.id, 'fuel_type': 'diesel',
            'acquisition_date': self.today - relativedelta(years=1 + index % 3, months=index * 2 % 9), 'car_value': value,
            'driver_employee_id': self.employees[driver].id if driver else False, 'manager_id': demo.people['plant_manager'].id,
            **({'state_id': registered.id} if registered else {}),
        } for index, (model, plate, driver, value) in enumerate(VEHICLES)])
        # Quarterly services over the year, tyres for the heavy vehicles, and two jobs in the workshop now.
        services = env['fleet.vehicle.log.services']
        for index, (vehicle, (model, *_rest)) in enumerate(zip(vehicles, VEHICLES)):
            for quarter in range(4):
                # Staggered so the workshop sees a few vehicles every month.
                day = working_day(min(self.today - relativedelta(months=11 - quarter * 3 - index % 3, day=6 + index * 2),
                                      self.today - timedelta(days=1)), six_day=True)
                with demo.at(day):
                    services |= env['fleet.vehicle.log.services'].create({
                        'vehicle_id': vehicle.id, 'service_type_id': kinds['service'].id, 'vendor_id': workshop.id,
                        'description': '%s km service' % ('10,000' if model == 'pickup' else '15,000'), 'date_from': day,
                        'amount': {'pickup': 650, 'bus': 1850, 'tanker': 2400}[model] + index * 35, 'state': 'done'})
            if model != 'pickup':
                day = working_day(self.today - relativedelta(months=4 + index % 3, day=12), six_day=True)
                with demo.at(day):
                    services |= env['fleet.vehicle.log.services'].create({
                        'vehicle_id': vehicle.id, 'service_type_id': kinds['tyres'].id, 'vendor_id': workshop.id,
                        'description': 'Six tyres replaced', 'date_from': day, 'amount': 7200, 'state': 'done'})
        with demo.at(self.today - timedelta(days=3)):
            services |= env['fleet.vehicle.log.services'].create([
                {'vehicle_id': vehicles[6].id, 'service_type_id': kinds['brakes'].id, 'vendor_id': workshop.id,
                 'description': 'Brake pads and rear shock absorbers', 'date_from': self.today - timedelta(days=3), 'amount': 3100,
                 'state': 'running'},
                {'vehicle_id': vehicles[2].id, 'service_type_id': kinds['service'].id, 'vendor_id': workshop.id,
                 'description': '10,000 km service', 'date_from': self.today + timedelta(days=6), 'amount': 690, 'state': 'new'}])
        # Buses are leased; the others are insured yearly. One insurance renews in twelve days.
        contracts = env['fleet.vehicle.log.contract']
        for index, (vehicle, (model, *_rest)) in enumerate(zip(vehicles, VEHICLES)):
            if model == 'bus':
                start = self.today - relativedelta(months=14 + index)
                values = {'cost_subtype_id': kinds['lease'].id, 'insurer_id': lessor.id, 'amount': 0, 'cost_generated': 9500,
                          'cost_frequency': 'monthly', 'start_date': start, 'expiration_date': start + relativedelta(years=3),
                          'name': 'Operating lease, 36 months'}
            else:
                start = (self.today - relativedelta(years=1) + timedelta(days=12) if index == 3
                         else self.today - relativedelta(months=2 + index % 8, day=1))
                values = {'cost_subtype_id': kinds['insurance'].id, 'insurer_id': insurer.id, 'amount': 3800 if model == 'pickup' else 9600,
                          'cost_frequency': 'no', 'start_date': start, 'expiration_date': start + relativedelta(years=1),
                          'name': 'Comprehensive motor insurance'}
            with demo.at(min(values['start_date'], self.today)):
                contracts |= env['fleet.vehicle.log.contract'].create({'vehicle_id': vehicle.id, 'state': 'open', **values})
        demo.save('resources_vehicle_contract_due', contracts[3])
        self.summary.update(vehicles=len(vehicles), vehicle_services=len(services), vehicle_contracts=len(contracts))

    def run(self):
        self.people()
        self.time_off()
        self.attendance()
        self.timesheets()
        self.equipment()
        self.fleet()
        return self.summary


def seed_resources(demo):
    """Create the resource demonstration in the caller's transaction; returns a short summary."""
    missing = {'hr_manager', 'timekeeper', 'plant_manager'} - set(demo.people)
    if missing:
        from seed_construction_demo import RecoveryRejected
        raise RecoveryRejected('Designations needed for people, plant and fleet are unavailable: %s' % ', '.join(sorted(missing)))
    summary = Resources(demo).run()
    from seed_sales_demo_plant import seed_plant_examples
    summary.update(seed_plant_examples(demo))
    return summary
