"""Employee 360, vehicle history and driver recharges: demonstration data (release R45, 18 November 2026).

The owner asked for everything about a person on their employee record, and for the car history: "services done,
fines, accidents cost, deduction on the payslip etc". jakh_resources adds the employee's Overview tab, fines and
tolls, accidents and insurance claims, fuel, recharges to drivers and the UAE salary structure. In the sales-demo
company (Sandstone Contracting LLC), all fictional:

- Identity and permits: visa, work permit and Emirates ID expiry dates and the labour ministry person ID for every
  person who has none (synthetic numbers); a few expire within weeks and one has expired, each with a renewal
  activity for the HR manager.
- Salary structure: a basic wage with housing, transport and other allowances on each person's current contract
  version, by role (fictional amounts in AED), where none was set.
- Vehicles: an earlier assignment in the driver history; six months of fuel fills with odometers; Salik and Darb
  toll statements; traffic and parking fines (Abdul Basit, Heavy Vehicle Driver: a speeding fine recharged and
  approved, a bus-lane fine recharged and waiting for the HR manager; Ranjit Singh: a parking fine not recharged
  yet); two accidents with insurance claims (Abdul Basit at fault, the excess recharged in four instalments;
  Ranjit Singh hit by a third party, claim submitted) and the repair in the service log.
- The fleet coordinator's colleague records fines, accidents and recharges; the plant manager's colleague the repair;
  the HR manager's colleague approves the recharges (never the person who submitted them).

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Accounting and project-control facts are compared before and after and must be unchanged (no recharge or fine posts
anything). Default rolls back. Recorded in jakh.sales_demo.r45_employee.v1; a replay finds it and changes nothing.
verify() is read-only: the HR manager's colleague reads Abdul Basit's overview in English and Arabic (contract,
pay, permits, fines, accidents, recharges, an approval waiting), every record it returns readable by that colleague;
the fleet colleagues read each vehicle's history and cost of ownership; the Directory lists only the selected
companies and Cars History never fails for a person of a company not selected.
"""
from datetime import datetime, time, timedelta
import json
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.safe_eval import safe_eval
from odoo.addons.jakh_core import chatter_history as history

from demo_r44_history import setup_body
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r45_employee.v1'
FEATURE = 'employee_360'
LANGUAGES = ('en_US', 'ar_001')
DRIVER = 'Abdul Basit'
SECOND_DRIVER = 'Ranjit Singh'
EARLIER_VEHICLE = 'DXB H 77411'
FLEET_COLLEAGUE, PLANT_COLLEAGUE, HR_COLLEAGUE = 'fleet_coordinator', 'plant_manager', 'hr_manager'
# Fictional monthly salary structure by role keyword: (basic, housing, transport, other) in AED.
SALARY = (
    ('Director', (32000, 12000, 3000, 2000)), ('Chief', (32000, 12000, 3000, 2000)),
    ('Manager', (19000, 7500, 2000, 1000)), ('Engineer', (10500, 4000, 1200, 500)), ('Surveyor', (10500, 4000, 1200, 500)),
    ('Planner', (10500, 4000, 1200, 500)), ('Accountant', (9000, 3500, 1000, 300)), ('Controller', (9000, 3500, 1000, 300)),
    ('Supervisor', (6500, 2500, 800, 300)), ('Foreman', (5200, 2000, 600, 200)), ('Officer', (6000, 2400, 700, 300)),
    ('Mechanic', (4200, 1600, 400, 200)), ('Electrician', (4200, 1600, 400, 200)), ('Operator', (3600, 1400, 300, 200)),
    ('Driver', (2800, 1100, 300, 150)), ('Storekeeper', (4000, 1500, 400, 150)), ('Timekeeper', (4000, 1500, 400, 150)),
    ('Assistant', (4500, 1800, 500, 150)), ('Clerk', (5000, 2000, 500, 150)),
)
DEFAULT_SALARY = (7000, 2800, 800, 300)
FUEL_PRICE = 3.05
# Per model key (from the seed's vehicle names): litres per fill, km per month.
FUEL = {'pickup': (70.0, 2600.0), 'bus': (190.0, 4200.0), 'tanker': (210.0, 3100.0)}


def quiet(records):
    return records.with_context(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_auto_subscribe_no_notify=True,
                                mail_activity_quick_update=True)


def colleagues_of(env):
    from demo_r44_team import colleagues_of as r44_colleagues
    return r44_colleagues(env)


def company_people(env, company):
    return env['hr.employee'].sudo().search([('company_id', '=', company.id)], order='name, id').filtered(
        lambda row: not (row.user_id and row.user_id._is_admin()))


def person(env, company, name):
    found = company_people(env, company).filtered(lambda row: row.name == name)
    if len(found) != 1:
        raise UserError('Employee 360: the fictional employee %s is not in %s; nothing was changed.' % (name, company.name))
    return found


def vehicles_of(env, company):
    return env['fleet.vehicle'].sudo().search([('company_id', '=', company.id)], order='license_plate, id')


def kind_of(vehicle):
    name = (vehicle.model_id.with_context(lang='en_US').name or '').lower()
    return 'bus' if 'bus' in name else 'tanker' if 'tanker' in name else 'pickup'


def required_colleagues(env):
    colleagues = colleagues_of(env)
    missing = [code for code in (FLEET_COLLEAGUE, PLANT_COLLEAGUE, HR_COLLEAGUE) if code not in colleagues]
    if missing:
        raise UserError('Employee 360: the named colleagues %s are missing (R43/R44 phases first); nothing was changed.' % missing)
    return colleagues


def as_colleague(env, user, company, model):
    return quiet(env[model].with_user(user).with_context(allowed_company_ids=[company.id]))


def as_actor(env, user, company, model):
    """Documents keep their history (R44's rule): a creation entry and the status tracked, by the person who acted.
    No notification goes out (run() switches them off)."""
    return env[model].with_user(user).with_context(allowed_company_ids=[company.id], mail_auto_subscribe_no_notify=True)


class Reverted(Exception):
    """A person's schedule change would alter their stored time off or attendance: it is rolled back."""


# ------------------------------------------------------------------ people

def documents(env, company, hr):
    """Fictional permits for people who have none; a few expiring and one expired, each with a renewal activity."""
    today = fields.Date.context_today(env['res.users'])
    counts = {'people': 0, 'expiring': 0, 'expired': 0, 'activities': 0}
    renew = env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
    for index, employee in enumerate(company_people(env, company)):
        employee = quiet(employee)
        if employee.visa_expire or employee.work_permit_expiration_date or employee.jakh_emirates_id_expiry or employee.jakh_wps_person_id:
            continue
        number = 1000 + index
        visa = today + timedelta(days=90 + (index * 47) % 640)
        if index % 13 == 4:
            visa = today + timedelta(days=18 + index % 9)      # renewal due within weeks
        elif index % 17 == 9:
            visa = today - timedelta(days=6)                    # expired
        values = {'visa_no': '201/2025/7/%07d' % number, 'visa_expire': visa,
                  'permit_no': 'WP-%08d' % (90000 + number), 'work_permit_expiration_date': visa,
                  'jakh_emirates_id_expiry': visa + timedelta(days=12),
                  'jakh_wps_person_id': '%014d' % (10000000000000 + number)}
        if not employee.identification_id:
            values['identification_id'] = '784-1985-%07d-0' % number
        employee.write(values)
        counts['people'] += 1
        if visa < today or visa <= today + timedelta(days=60):
            counts['expired' if visa < today else 'expiring'] += 1
            if renew:
                quiet(env['mail.activity'].sudo()).create({
                    'res_model_id': env['ir.model']._get_id('hr.employee'), 'res_id': employee.id, 'activity_type_id': renew.id,
                    'summary': 'Renew the visa and work permit', 'user_id': hr.id,
                    'date_deadline': max(visa - timedelta(days=10), today - timedelta(days=3))})
                counts['activities'] += 1
    return counts


def salary_structure(env, company):
    """A basic wage and allowances on each person's current contract version, where no wage was set."""
    count = 0
    for employee in company_people(env, company):
        version = employee.version_id
        if not version or version.wage:
            continue
        title = employee.job_title or employee.job_id.name or ''
        basic, housing, transport, other = next((band for word, band in SALARY if word.lower() in title.lower()), DEFAULT_SALARY)
        quiet(version).write({'wage': basic, 'jakh_housing_allowance': housing, 'jakh_transport_allowance': transport,
                              'jakh_other_allowance': other})
        count += 1
    return count


# ------------------------------------------------------------------ vehicles

def earlier_assignment(env, company, driver):
    """The driver drove another vehicle before their current one (14 to 8 months ago)."""
    today = fields.Date.context_today(env['res.users'])
    vehicle = vehicles_of(env, company).filtered(lambda row: row.license_plate == EARLIER_VEHICLE)
    if not vehicle:
        return 0
    quiet(env['fleet.vehicle.assignation.log'].sudo()).create({
        'vehicle_id': vehicle.id, 'driver_id': driver.work_contact_id.id, 'driver_employee_id': driver.id,
        'date_start': today - relativedelta(months=14), 'date_end': today - relativedelta(months=8)})
    return 1


def fuel(env, company, fleet_user):
    """Six monthly fills per vehicle, the odometer rising to its current reading."""
    today = fields.Date.context_today(env['res.users'])
    Fuel = as_colleague(env, fleet_user, company, 'jakh.fleet.fuel')
    fills = 0
    for index, vehicle in enumerate(vehicles_of(env, company)):
        litres, monthly = FUEL[kind_of(vehicle)]
        current = vehicle.odometer or 30000.0 + index * 7300
        for month in range(6, 0, -1):
            day = today - relativedelta(months=month - 1, day=5 + index % 20)
            if day > today:
                day = today - timedelta(days=1)
            Fuel.create({'vehicle_id': vehicle.id, 'date': day, 'litres': litres + (index * 3 + month) % 11,
                         'price_per_litre': FUEL_PRICE, 'odometer': round(current - (month - 1) * monthly - (index * 17) % 90),
                         'station': ('Al Quoz', 'Jebel Ali', 'Al Barsha', 'Ras Al Khor')[(index + month) % 4], 'card': '%04d' % (4100 + index)})
            fills += 1
    return fills


def at(day, hour):
    return datetime.combine(day, time(hour, 0))


def tolls_and_fines(env, company, fleet_user, driver, second):
    """Toll statements for the pickups, and the drivers' fines: {name: record}."""
    today = fields.Date.context_today(env['res.users'])
    Fine = as_actor(env, fleet_user, company, 'jakh.fleet.fine')
    vehicles = vehicles_of(env, company)
    made = {}
    for index, vehicle in enumerate(vehicles.filtered(lambda row: kind_of(row) == 'pickup')):
        for month in range(1, 4):
            day = (today - relativedelta(months=month)).replace(day=28)
            trips = 22 + (index * 7 + month * 5) % 30
            toll = Fine.create({'name': 'SALIK-%s-%s' % (vehicle.license_plate.replace(' ', ''), day.strftime('%Y%m')), 'kind': 'salik',
                                'authority': 'rta', 'vehicle_id': vehicle.id, 'date': at(day, 18), 'trips': trips,
                                'amount': trips * 4, 'description': 'Monthly Salik statement', 'location': 'Dubai toll gates'})
            toll.action_mark_paid()
            made[toll.name] = toll
        if index == 0:
            day = today - timedelta(days=40)
            darb = Fine.create({'name': 'DARB-%s-%s' % (vehicle.license_plate.replace(' ', ''), day.strftime('%Y%m%d')), 'kind': 'darb',
                                'authority': 'itc', 'vehicle_id': vehicle.id, 'date': at(day, 9), 'trips': 2, 'amount': 8,
                                'description': 'Abu Dhabi supplier visit', 'location': 'Abu Dhabi toll gates'})
            darb.action_mark_paid()
            made[darb.name] = darb
    bus = vehicles.filtered(lambda row: row.driver_employee_id == driver)[:1]
    tanker = vehicles.filtered(lambda row: row.driver_employee_id == second)[:1]
    if not bus or not tanker:
        raise UserError('Employee 360: the drivers\' vehicles are missing; nothing was changed.')
    speeding = Fine.create({'name': '52813406', 'kind': 'traffic', 'authority': 'dubai_police', 'vehicle_id': bus.id,
                            'date': at(today - timedelta(days=52), 6), 'location': 'Sheikh Mohammed Bin Zayed Road',
                            'description': 'Exceeding the speed limit', 'amount': 600, 'black_points': 0})
    speeding.action_mark_paid()
    bus_lane = Fine.create({'name': '52907714', 'kind': 'traffic', 'authority': 'rta', 'vehicle_id': bus.id,
                            'date': at(today - timedelta(days=9), 17), 'location': 'Al Khail Road',
                            'description': 'Driving in a lane reserved for public buses', 'amount': 600})
    bus_lane.action_mark_paid()
    parking = Fine.create({'name': '41129058', 'kind': 'parking', 'authority': 'rta', 'vehicle_id': tanker.id,
                           'date': at(today - timedelta(days=6), 13), 'location': 'Al Quoz Industrial Area 3',
                           'description': 'Parking in a no-parking area', 'amount': 200})
    made.update({'speeding': speeding, 'bus_lane': bus_lane, 'parking': parking})
    return made, bus, tanker


def accidents(env, company, fleet_user, plant_user, bus, tanker):
    """Two accidents with their repairs and insurance claims: {name: record}."""
    today = fields.Date.context_today(env['res.users'])
    Accident = as_actor(env, fleet_user, company, 'jakh.fleet.accident')
    Service = as_colleague(env, plant_user, company, 'fleet.vehicle.log.services')
    Type = env['fleet.service.type'].sudo()
    repair_type = Type.search([('company_id', 'in', [company.id, False]), ('category', '=', 'service'),
                               ('name', 'ilike', 'repair')], limit=1) or Type.search(
        [('company_id', 'in', [company.id, False]), ('category', '=', 'service')], limit=1)
    day = today - timedelta(days=88)
    repair = Service.create({'vehicle_id': bus.id, 'service_type_id': repair_type.id, 'description': 'Rear bumper and lamp repair after an accident',
                             'date_from': day + timedelta(days=2), 'amount': 4800, 'state': 'done'})
    at_fault = Accident.create({'vehicle_id': bus.id, 'date': at(day, 7), 'location': 'Labour accommodation car park, Al Quoz',
                                'description': 'Reversed into a bollard while parking; rear bumper and lamp damaged. No injuries.',
                                'police_report': 'DXB-ACC-%s-0412' % day.strftime('%Y%m'), 'fault': 'driver', 'repair_cost': 4800,
                                'claim_number': 'CLM-%s-118' % day.strftime('%y%m'), 'claim_state': 'settled', 'excess': 1000,
                                'insurance_recovery': 3800, 'driver_charge': 1000, 'service_id': repair.id})
    at_fault.action_close()
    day = today - timedelta(days=36)
    repair = Service.create({'vehicle_id': tanker.id, 'service_type_id': repair_type.id, 'description': 'Rear chassis and tank bracket repair',
                             'date_from': day + timedelta(days=3), 'amount': 7200, 'state': 'done'})
    third_party = Accident.create({'vehicle_id': tanker.id, 'date': at(day, 16), 'location': 'Umm Suqeim Street junction',
                                   'description': 'Hit from behind by a third-party car at a red light. No injuries.',
                                   'police_report': 'DXB-ACC-%s-1187' % day.strftime('%Y%m'), 'fault': 'third_party',
                                   'repair_cost': 7200, 'other_cost': 650, 'claim_number': 'CLM-%s-204' % day.strftime('%y%m'),
                                   'claim_state': 'submitted', 'service_id': repair.id})
    return {'at_fault': at_fault, 'third_party': third_party}


def recharges(env, company, fleet_user, hr_user, fines, crashes):
    """Recharges: the speeding fine and the accident excess approved, the bus-lane fine waiting for HR."""
    today = fields.Date.context_today(env['res.users'])
    Recharge = as_actor(env, fleet_user, company, 'jakh.employee.recharge')
    made = {}
    for key, event, instalments, approve in (('speeding', fines['speeding'], 1, True), ('accident', crashes['at_fault'], 4, True),
                                             ('bus_lane', fines['bus_lane'], 1, False)):
        event = event.with_user(fleet_user).with_context(allowed_company_ids=[company.id])
        recharge = Recharge.browse(event.action_jakh_recharge()['res_id'])
        recharge.write({'informed_date': today - timedelta(days=3), 'instalments': instalments})
        recharge.action_submit()
        if approve:
            recharge.with_user(hr_user).with_context(allowed_company_ids=[company.id]).action_approve()
        made[key] = recharge
    expected = {'speeding': 'approved', 'accident': 'approved', 'bus_lane': 'submitted'}
    if {key: row.state for key, row in made.items()} != expected:
        raise UserError('Employee 360: the recharges did not reach their stages; the transaction is refused.')
    return made



# ------------------------------------------------------------------ contracts (the owner's follow-up of 18 November)

SCHEDULES = {
    # name: (working days 0=Monday, start hour, end hour); one hour's break at 12:00.
    'office': ('Office week: Monday to Friday, 08:00 to 17:00', range(5), 8, 17),
    'site': ('Site week: Monday to Saturday, 07:00 to 16:00', range(6), 7, 16),
    'part_time': ('Part-time week: Monday to Wednesday, 08:00 to 17:00', range(3), 8, 17),
}
# Work locations cannot hold a second language: their names carry both.
LOCATIONS = {'office': ('Head office, Al Quoz · المكتب الرئيسي، القوز', 'office'), 'site': ('Project sites · مواقع المشاريع', 'other')}
# Fictional templates: (name, job title, pattern, office or site, schedule, (basic, housing, transport, other),
# probation months, notice days, annual leave days, renewal).
TEMPLATES = (
    ('Full-time office staff: Monday to Friday', 'Quantity Surveyor', 'full_time', 'office', 'office', (10500, 4000, 1200, 500), 6, 60, 30, 'agreement'),
    ('Full-time site staff: six-day site week', 'Site Supervisor', 'full_time', 'site', 'site', (6500, 2500, 800, 300), 6, 30, 30, 'agreement'),
    ('Full-time heavy vehicle driver', 'Heavy Vehicle Driver', 'full_time', 'site', 'site', (2800, 1100, 300, 150), 6, 30, 30, 'agreement'),
    ('Full-time manager: three months\' notice', 'Construction Manager', 'full_time', 'office', 'office', (19000, 7500, 2000, 1000), 6, 90, 30, 'agreement'),
    ('Part-time: three days a week', 'Assistant Quantity Surveyor', 'part_time', 'office', 'part_time', (4200, 1600, 500, 0), 3, 30, 18, 'agreement'),
    ('Temporary work: until the project is handed over', 'Land Surveyor', 'temporary', 'site', 'site', (7500, 2800, 900, 300), 3, 30, 30, 'end'),
    ('Flexible work: plant electrician on call', 'Plant Electrician', 'flexible', 'site', 'site', (4200, 1600, 400, 200), 3, 30, 30, 'agreement'),
    ('Remote work: document control, part from home', 'Document Controller', 'remote', 'office', 'office', (9000, 3500, 1000, 300), 6, 60, 30, 'agreement'),
    ('Job sharing: administration assistant', 'Administration Assistant', 'job_sharing', 'office', 'part_time', (2700, 1100, 300, 0), 3, 30, 18, 'agreement'),
)
# Roles whose work pattern is not full-time (fictional): job title -> pattern.
PATTERNS = {'Assistant Quantity Surveyor': 'part_time', 'Land Surveyor': 'temporary', 'Plant Electrician': 'flexible',
            'Document Controller': 'remote', 'Administration Assistant': 'job_sharing'}
SPONSOR = {'David Morgan': 'self', 'Aisha Rahman': 'family'}
NATIONAL = ('Khalid Al Mansoori',)
SITE_DEPARTMENTS = ('Site', 'Plant', 'HSE')
# Arabic names of the demo company's job positions and departments (they are translatable; the seed made them in
# English only, so Arabic pages showed English titles).
JOBS_AR = {
    'Accountant': 'محاسب', 'Accounts Payable Clerk': 'موظف حسابات الدائنين', 'Accounts Receivable Clerk': 'موظف حسابات المدينين',
    'Administration Assistant': 'مساعد إداري', 'Assistant Quantity Surveyor': 'مساعد مهندس كميات', 'Bus Driver': 'سائق حافلة',
    'Chief Financial Officer': 'المدير المالي', 'Commercial Manager': 'المدير التجاري', 'Construction Manager': 'مدير الإنشاءات',
    'Crane Operator': 'مشغل رافعة', 'Document Controller': 'مراقب الوثائق', 'Estimator': 'مقدّر تكاليف',
    'Excavator Operator': 'مشغل حفارة', 'Foreman': 'ملاحظ عمال', 'General Foreman': 'كبير ملاحظي العمال',
    'Heavy Vehicle Driver': 'سائق مركبات ثقيلة', 'HR Manager': 'مدير الموارد البشرية', 'HR Officer': 'موظف موارد بشرية',
    'HSE Officer': 'موظف الصحة والسلامة والبيئة', 'Internal Auditor': 'مدقق داخلي', 'Inventory Manager': 'مدير المخزون',
    'Land Surveyor': 'مساح أراضٍ', 'MEP Supervisor': 'مشرف الأعمال الكهروميكانيكية', 'Operations Director': 'مدير العمليات',
    'Planning Engineer': 'مهندس تخطيط', 'Plant & Equipment Manager': 'مدير الآليات والمعدات', 'Plant Electrician': 'كهربائي آليات',
    'Plant Mechanic': 'ميكانيكي آليات', 'Procurement Officer': 'موظف مشتريات', 'Project Accountant': 'محاسب مشاريع',
    'Project Engineer': 'مهندس مشروع', 'Project Manager': 'مدير مشروع', 'Public Relations Officer': 'مندوب علاقات عامة',
    'Purchasing Manager': 'مدير المشتريات', 'QA/QC and HSE Manager': 'مدير الجودة والصحة والسلامة والبيئة',
    'Quantity Surveyor': 'مهندس كميات', 'Safety Officer': 'مسؤول السلامة', 'Senior Project Engineer': 'مهندس مشروع أول',
    'Site Engineer': 'مهندس موقع', 'Site Supervisor': 'مشرف موقع', 'Storekeeper': 'أمين مخزن', 'Subcontracts Manager': 'مدير عقود الباطن',
    'Technical Engineer': 'مهندس فني', 'Tendering Manager': 'مدير المناقصات', 'Timekeeper': 'مراقب الدوام',
}
DEPARTMENTS_AR = {'Projects': 'المشاريع', 'Site': 'الموقع', 'Commercial': 'التجاري', 'Finance': 'المالية', 'Procurement': 'المشتريات',
                  'HSE': 'الصحة والسلامة والبيئة', 'Plant': 'الآليات', 'HR & Admin': 'الموارد البشرية والإدارة'}
PART_TIME_SHARE = 0.6
REVIEW_RAISE = 0.06


def time_facts(env, employee=None):
    """Stored time off, its calendar entries, allocations and attendance."""
    facts = {}
    for table, columns in (('hr_leave', 'number_of_days, state'), ('hr_leave_allocation', 'number_of_days, state'),
                           ('hr_attendance', 'worked_hours')):
        where = 'WHERE employee_id = %d' % employee.id if employee else ''
        env.cr.execute('SELECT id, %s FROM %s %s ORDER BY id' % (columns, table, where))
        facts[table] = env.cr.fetchall()
    calendar_query = (
        'SELECT entry.id, entry.holiday_id, entry.resource_id, entry.calendar_id, '
        'entry.work_entry_type_id, entry.date_from, entry.date_to '
        'FROM resource_calendar_leaves entry JOIN hr_leave leave ON leave.id = entry.holiday_id'
    )
    if employee:
        env.cr.execute(calendar_query + ' WHERE leave.employee_id = %s ORDER BY entry.id', [employee.id])
    else:
        env.cr.execute(calendar_query + ' ORDER BY entry.id')
    facts['resource_calendar_leaves'] = env.cr.fetchall()
    return facts


def apply_schedule(env, employee, calendar):
    """The schedule on every version of the person's contract (the engine refuses time off across versions with
    different schedules), kept only when stored time off, calendar entries and attendance stay the same."""
    if not employee.version_ids.filtered(lambda row: row.resource_calendar_id != calendar):
        return 'already'
    env.flush_all()
    before = time_facts(env, employee)
    try:
        with env.cr.savepoint():
            quiet(employee.version_ids).write({'resource_calendar_id': calendar.id})
            env.flush_all()
            if time_facts(env, employee) != before:
                raise Reverted()
    except (Reverted, UserError, ValidationError):
        env.invalidate_all()
        return 'kept'
    return 'applied'


def schedules(env, company):
    Calendar = env['resource.calendar'].sudo()
    made = {}
    for key, (name, days, start, end) in SCHEDULES.items():
        calendar = Calendar.search([('name', '=', name), ('company_id', '=', company.id)], limit=1)
        if not calendar:
            lines = []
            for day in days:
                lines += [(0, 0, {'dayofweek': str(day), 'hour_from': start, 'hour_to': 12, 'day_period': 'morning'}),
                          (0, 0, {'dayofweek': str(day), 'hour_from': 13, 'hour_to': end, 'day_period': 'afternoon'})]
            calendar = Calendar.create({'name': name, 'company_id': company.id, 'attendance_ids': [(5, 0, 0)] + lines})
        made[key] = calendar
    return made


def work_locations(env, company):
    Location = env['hr.work.location'].sudo()
    made = {}
    for key, (name, kind) in LOCATIONS.items():
        made[key] = Location.search([('name', '=', name), ('company_id', '=', company.id)], limit=1) or Location.create(
            {'name': name, 'location_type': kind, 'company_id': company.id, 'address_id': company.partner_id.id})
    return made


def arabic_names(env, company):
    """Arabic names for the company's job positions and departments that have none: {'jobs', 'departments'}."""
    counts = {'jobs': 0, 'departments': 0}
    for model, names, key in (('hr.job', JOBS_AR, 'jobs'), ('hr.department', DEPARTMENTS_AR, 'departments')):
        for record in env[model].sudo().search([('company_id', '=', company.id)]):
            english = record.with_context(lang='en_US').name
            if english in names and record.with_context(lang='ar_001').name == english:
                record.update_field_translations('name', {'ar_001': names[english]})
                counts[key] += 1
    return counts


def job(env, company, title):
    return env['hr.job'].sudo().search([('company_id', '=', company.id), ('name', '=', title)], limit=1)


def templates(env, company, hr_user, calendars, locations):
    Version = as_colleague(env, hr_user, company, 'hr.version')
    plan = env.ref('jakh_resources.uae_annual_leave_plan', raise_if_not_found=False)
    today = fields.Date.context_today(env['res.users'])
    made = []
    for name, title, pattern, staff, schedule, (basic, housing, transport, other), probation, notice, leave, renewal in TEMPLATES:
        position = job(env, company, title)
        made.append(Version.create({
            'name': name, 'employee_id': False, 'company_id': company.id, 'date_version': today, 'job_id': position.id,
            'department_id': position.department_id.id, 'wage': basic, 'jakh_housing_allowance': housing,
            'jakh_transport_allowance': transport, 'jakh_other_allowance': other, 'resource_calendar_id': calendars[schedule].id,
            'jakh_work_pattern': pattern, 'jakh_staff_category': staff, 'work_location_id': locations[staff].id,
            'jakh_probation_months': probation, 'jakh_notice_days': notice, 'jakh_annual_leave_days': leave,
            'jakh_leave_plan_id': plan.id if plan else False, 'jakh_end_of_service': 'gratuity', 'jakh_visa_sponsor': 'employer',
            'jakh_renewal': renewal}).id)
    return made


def notice_for(title):
    title = title.lower()
    if 'director' in title or 'manager' in title or 'chief' in title:
        return 90
    if any(word in title for word in ('engineer', 'surveyor', 'planner', 'accountant', 'controller')):
        return 60
    return 30


def contract_terms(env, company, calendars, locations):
    """Every person's current contract gets its UAE terms, and people hired over a year ago a salary review
    version (the history): {'contracts', 'patterns', 'reviews', 'schedules_applied'}."""
    today = fields.Date.context_today(env['res.users'])
    plan = env.ref('jakh_resources.uae_annual_leave_plan', raise_if_not_found=False)
    uae = env.ref('base.ae', raise_if_not_found=False)
    # Construction projects only, never the timesheets' internal project.
    projects = env['project.project'].sudo().search([('company_id', '=', company.id), ('id', '!=', company.internal_project_id.id),
                                                     ('partner_id', '!=', False)], order='id', limit=6)
    patterns, reviews, applied, kept = {}, 0, 0, 0
    people = company_people(env, company)
    for index, employee in enumerate(people):
        version = employee.version_id
        if not version:
            continue
        title = employee.job_title or employee.job_id.name or ''
        site = (employee.department_id.name or '') in SITE_DEPARTMENTS
        pattern = PATTERNS.get(title, 'full_time')
        start = version.contract_date_start or today - relativedelta(years=1 + index % 5)
        term_years = 1 if pattern == 'temporary' else 2
        end = start + relativedelta(years=term_years, days=-1)
        while end < today + timedelta(days=45):
            end += relativedelta(years=term_years)
        national = employee.name in NATIONAL
        values = {
            'jakh_work_pattern': pattern, 'jakh_staff_category': 'site' if site else 'office',
            'work_location_id': locations['site' if site else 'office'].id,
            'jakh_site_project_id': projects[index % len(projects)].id if site and projects else False,
            'jakh_probation_months': 3 if pattern in ('temporary', 'flexible', 'job_sharing') else 6,
            'jakh_notice_days': notice_for(title), 'jakh_annual_leave_days': 18 if pattern in ('part_time', 'job_sharing') else 30,
            'jakh_leave_plan_id': plan.id if plan else False, 'jakh_renewal': 'end' if pattern == 'temporary' else 'agreement',
            'jakh_end_of_service': 'pension' if national else 'gratuity',
            'jakh_visa_sponsor': 'national' if national else SPONSOR.get(employee.name, 'employer'),
            'contract_date_start': start, 'contract_date_end': end,
            'trial_date_end': start + relativedelta(months=3 if pattern in ('temporary', 'flexible', 'job_sharing') else 6, days=-1),
        }
        if pattern in ('part_time', 'job_sharing') and version.wage:
            values.update({name: round(version[name] * PART_TIME_SHARE) for name in
                           ('wage', 'jakh_housing_allowance', 'jakh_transport_allowance', 'jakh_other_allowance')})
        # The schedule on every version of the contract (the engine refuses time off across versions with different
        # schedules): site staff the site week, office staff the office week, both within Article 17's 8 hours a day
        # and 48 a week; part-time and job-sharing staff the part-time week.
        calendar = calendars['part_time' if pattern in ('part_time', 'job_sharing') else 'site' if site else 'office']
        outcome = apply_schedule(env, employee, calendar)
        applied += outcome == 'applied'
        kept += outcome == 'kept'
        quiet(version).write(values)
        if national and uae and not employee.country_id:
            quiet(employee).write({'country_id': uae.id})
        patterns[pattern] = patterns.get(pattern, 0) + 1
        # The history: hired over a year ago, the contract got a salary review on the last anniversary.
        review = start + relativedelta(years=max((today - start).days // 365, 0))
        if review > today:
            review -= relativedelta(years=1)
        if review > start and version.wage and len(employee.version_ids) == 1:
            new = {name: round(version[name] * (1 + REVIEW_RAISE)) for name in ('wage',)}
            # Version names hold one language: the demo's carry both.
            quiet(employee).create_version({'date_version': review, 'name': 'Salary review %s · مراجعة الراتب %s' % (review.year, review.year),
                                            'contract_date_start': start, 'contract_date_end': end, **new})
            quiet(version).write({'name': 'Hire · التعيين'})
            reviews += 1
    return {'contracts': len(people), 'patterns': patterns, 'reviews': reviews, 'schedules_applied': applied,
            'schedules_kept': kept}


def advances(env, company, hr_user):
    """Salary advances and an employee loan (deductions due): recorded by HR, approved by the HR manager."""
    today = fields.Date.context_today(env['res.users'])
    Deduction = env['jakh.employee.recharge'].with_context(allowed_company_ids=[company.id], mail_auto_subscribe_no_notify=True)
    made = {}
    for name, source, amount, instalments, approve, days in (
            ('Ramesh Pillai', 'advance', 2000, 2, True, 40), ('Kareem Mostafa', 'loan', 6000, 6, True, 75),
            ('Sunil Perera', 'advance', 1500, 1, False, 3)):
        employee = person(env, company, name)
        label = 'Salary advance' if source == 'advance' else 'Employee loan, no interest'
        row = Deduction.create({'employee_id': employee.id, 'company_id': company.id, 'source': source, 'amount': amount,
                                'instalments': instalments, 'description': '%s requested by %s' % (label, name),
                                'date': today - timedelta(days=days), 'informed_date': today - timedelta(days=days),
                                'paid_date': today - timedelta(days=days - 2) if approve else False})
        row.action_submit()
        if approve:
            row.with_user(hr_user).with_context(allowed_company_ids=[company.id]).action_approve()
        made[name] = row
    return made


def fleet_labels(env, company, plant_user):
    """Model categories and tags for the company's vehicles."""
    Category = env['fleet.vehicle.model.category'].sudo()
    Tag = env['fleet.vehicle.tag'].sudo()
    categories = {key: Category.search([('name', '=', name)], limit=1) or Category.create({'name': name})
                  for key, name in (('pickup', 'Pickups'), ('bus', 'Staff buses'), ('tanker', 'Water tankers'))}
    tags = {key: Tag.search([('name', '=', name)], limit=1) or Tag.create({'name': name, 'color': color})
            for key, name, color in (('staff', 'Staff transport', 4), ('water', 'Water supply', 2), ('heavy', 'Heavy vehicle licence', 1),
                                     ('leased', 'Leased', 6), ('owned', 'Owned', 10), ('site', 'Site support', 3))}
    Vehicle = as_colleague(env, plant_user, company, 'fleet.vehicle')
    for vehicle in vehicles_of(env, company):
        kind = kind_of(vehicle)
        if not vehicle.model_id.category_id:
            quiet(vehicle.model_id.sudo()).write({'category_id': categories[kind].id})
        leased = vehicle.log_contracts.filtered(lambda contract: contract.cost_generated and contract.cost_frequency not in (False, 'no'))
        wanted = tags['leased' if leased else 'owned'] | {'pickup': tags['site'], 'bus': tags['staff'] | tags['heavy'],
                                                          'tanker': tags['water'] | tags['heavy']}[kind]
        Vehicle.browse(vehicle.id).write({'tag_ids': [(4, tag.id) for tag in wanted]})
    return {'categories': len(categories), 'tags': len(tags)}

def run(env, *, commit=False):
    params, manifest = require_demo(env)
    company = env['res.company'].browse(manifest['company_id'])
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        for model, ids in result['records'].items():
            if len(env[model].sudo().with_context(active_test=False).browse(ids).exists()) != len(ids):
                raise UserError('Employee 360: a recorded demonstration record is missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        colleagues = required_colleagues(env)
        fleet_user, plant_user, hr_user = colleagues[FLEET_COLLEAGUE], colleagues[PLANT_COLLEAGUE], colleagues[HR_COLLEAGUE]
        driver, second = person(env, company, DRIVER), person(env, company, SECOND_DRIVER)
        permits = documents(env, company, hr_user)
        structured = salary_structure(env, company)
        assignment = earlier_assignment(env, company, driver)
        fills = fuel(env, company, fleet_user)
        fines, bus, tanker = tolls_and_fines(env, company, fleet_user, driver, second)
        crashes = accidents(env, company, fleet_user, plant_user, bus, tanker)
        charged = recharges(env, company, fleet_user, hr_user, fines, crashes)
        # Contracts: schedules, locations, templates, every person's terms and history; time off and attendance as
        # stored must not change.
        env.flush_all()
        times_before = time_facts(env)
        names = arabic_names(env, company)
        calendars, locations = schedules(env, company), work_locations(env, company)
        template_ids = templates(env, company, hr_user, calendars, locations)
        contracts = contract_terms(env, company, calendars, locations)
        loans = advances(env, company, hr_user)
        recharge_ids = sorted({row.id for row in (*charged.values(), *loans.values())})
        deductions = env['jakh.employee.recharge'].browse(recharge_ids)
        history.apply(deductions, history.plan(deductions), env.user, setup_body)
        labels = fleet_labels(env, company, plant_user)
        env.flush_all()
        if time_facts(env) != times_before:
            raise UserError('Employee 360: contracts or schedules changed stored time off, calendar entries or attendance.')
        if financial_baseline(env) != before:
            raise UserError('Employee 360: accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('Employee 360: the phase queued mail; the transaction is refused.')
        records = {
            'jakh.fleet.fine': sorted(row.id for row in fines.values()),
            'jakh.fleet.accident': sorted(row.id for row in crashes.values()),
            'jakh.employee.recharge': recharge_ids,
            'hr.version': sorted(template_ids),
        }
        result = {'stage': FEATURE, 'company': company.name, 'permits': permits, 'salary_structures': structured,
                  'earlier_assignments': assignment, 'fuel_fills': fills,
                  'fines': {'traffic': 2, 'parking': 1, 'tolls': len(fines) - 3},
                  'accidents': {key: row.name for key, row in crashes.items()},
                  'recharges': {key: {'name': row.name, 'state': row.state, 'amount': row.amount, 'instalments': row.instalments}
                                for key, row in charged.items()},
                  'drivers': [driver.name, second.name], 'records': records, 'vehicles': vehicles_of(env, company).ids,
                  'templates': len(template_ids), 'contracts': contracts, 'arabic_names': names, 'advances_and_loans': {name: row.state for name, row in loans.items()},
                  'fleet_labels': labels,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


# ------------------------------------------------------------------ verification (read-only)

def readable_problems(env, user, data, context):
    problems = []
    for section in data['sections']:
        for rows in section['records']:
            Model = env[rows['model']].with_user(user).with_context(**context)
            if not Model.has_access('read') or len(Model.browse(rows['ids'])._filtered_access('read')) != len(set(rows['ids'])):
                problems.append('%s/%s' % (section['key'], rows['model']))
    return problems


def overview(env, user, employee, company, lang):
    context = {'lang': lang, 'allowed_company_ids': [company.id], 'tz': user.tz or 'Asia/Dubai'}
    env.invalidate_all()   # each account computes its own overview
    data = env['jakh.employee.360'].with_user(user).with_context(**context).get_data(employee.id)
    return data, readable_problems(env, user, data, context)


def verify(env):
    """Read-only (see the module docstring). The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('Employee 360: the demo phase has not been applied; verification never applies it.')
    company = env['res.company'].browse(manifest['company_id'])
    colleagues = required_colleagues(env)
    driver = person(env, company, DRIVER)
    hr_user, fleet_user, plant_user = colleagues[HR_COLLEAGUE], colleagues[FLEET_COLLEAGUE], colleagues[PLANT_COLLEAGUE]
    pages, leaks = {}, {}
    for lang in LANGUAGES:
        data, problems = overview(env, hr_user, driver, company, lang)
        if problems:
            leaks[lang] = problems
        pages[lang] = {'sections': sorted(section['key'] for section in data['sections']), 'attention': data['attention'],
                       'history': len(data['history'])}
    if leaks:
        raise UserError('Employee 360: the overview returned records its reader may not read: %s' % leaks)
    wanted = {'contracts', 'pay', 'documents', 'fines', 'accidents', 'recharges', 'approvals'}
    if any(not wanted <= set(page['sections']) for page in pages.values()) or pages['en_US']['sections'] != pages['ar_001']['sections']:
        raise UserError('Employee 360: the HR manager\'s overview of %s misses parts: %s' % (driver.name, pages))
    # The fleet colleagues: each vehicle's history and cost of ownership.
    vehicles = {}
    for user in (fleet_user, plant_user):
        env.invalidate_all()
        Vehicle = env['fleet.vehicle'].with_user(user).with_context(allowed_company_ids=[company.id])
        for vehicle in Vehicle.browse(json.loads(params.get_str(KEY))['vehicles']).exists():
            if not vehicle.jakh_fuel_count or vehicle.jakh_cost_total <= 0 or vehicle.jakh_cost_per_km <= 0:
                raise UserError('Employee 360: %s has no fuel or cost of ownership for %s.' % (vehicle.license_plate, user.login))
            vehicles.setdefault(vehicle.license_plate, {'fines': vehicle.jakh_fine_count, 'accidents': vehicle.jakh_accident_count,
                                                        'fuel': vehicle.jakh_fuel_count, 'total': round(vehicle.jakh_cost_total, 2),
                                                        'per_km': round(vehicle.jakh_cost_per_km, 3)})
    driver_vehicles = [plate for plate, row in vehicles.items() if row['fines'] and row['accidents']]
    if not driver_vehicles:
        raise UserError('Employee 360: no vehicle shows fines and accidents.')
    contracts = contracts_check(env, company, hr_user)
    manager = manager_check(env, company, driver)
    # The Directory and Cars History follow the selected companies (the owner's multi-company case).
    directory = directory_check(env, company, driver)
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Employee 360: the replay must change nothing.')
    return {'stage': FEATURE + '-verification', 'overview': pages, 'reader': hr_user.login, 'vehicles': vehicles,
            'directory': directory, 'contracts': contracts, 'manager': manager, 'records_not_readable': 0, 'read_only_transaction': True, 'new_rows_created': 0,
            'browser_acceptance_completed': False}


def directory_check(env, company, driver):
    """The Directory lists the selected companies only; for a person of a company not selected, Cars History shows
    no count and its button refuses with the company to select, never an access error."""
    others = env['res.company'].sudo().search([('id', '!=', company.id)])
    users = env['res.users'].sudo().search([('share', '=', False), ('company_ids', 'in', company.ids),
                                            ('all_group_ids', 'in', env.ref('fleet.fleet_group_user').ids)])
    reader = users.filtered(lambda user: others & user.company_ids)[:1]
    action = env.ref('hr.hr_employee_public_action')
    if not reader or not others:
        return {'checked': False, 'reason': 'no fleet user with two companies'}
    other = (others & reader.company_ids)[:1]
    env.invalidate_all()
    Public = env['hr.employee.public'].with_user(reader).with_context(allowed_company_ids=other.ids)
    listed = Public.search(safe_eval(action.domain, {'allowed_company_ids': other.ids}))
    if driver.id in listed.ids:
        raise UserError('Employee 360: the Directory lists %s while only %s is selected.' % (driver.name, other.name))
    profile = Public.browse(driver.id)
    if profile.jakh_company_active or profile.employee_cars_count:
        raise UserError('Employee 360: Cars History shows for a person of a company not selected.')
    try:
        profile.action_open_employee_cars()
    except AccessError as error:
        raise UserError('Employee 360: Cars History still fails with an access error: %s' % error)
    except UserError:
        pass
    else:
        raise UserError('Employee 360: Cars History opened for a company not selected.')
    env.invalidate_all()
    Public = env['hr.employee.public'].with_user(reader).with_context(allowed_company_ids=company.ids)
    count = Public.browse(driver.id).employee_cars_count
    if not count or Public.browse(driver.id).action_open_employee_cars().get('res_model') != 'fleet.vehicle.assignation.log':
        raise UserError('Employee 360: Cars History does not open in %s.' % company.name)
    return {'checked': True, 'reader': reader.login, 'not_selected': other.name, 'cars_history': count}


def contracts_check(env, company, hr_user):
    """Every person has a contract with its UAE terms and pay; the work patterns and templates cover the law's six
    patterns; people hired over a year ago have a contract history; the HR manager opens and prints a contract in
    English and Arabic (rendered, never saved)."""
    env.invalidate_all()
    Employee = env['hr.employee'].with_user(hr_user).with_context(allowed_company_ids=[company.id])
    people = Employee.browse(company_people(env, company).ids)
    missing = [row.name for row in people if not (row.version_id.jakh_work_pattern and row.version_id.wage
                                                   and row.version_id.contract_date_end and row.version_id.resource_calendar_id)]
    if missing:
        raise UserError('Employee 360: these people have no complete contract: %s' % missing)
    patterns = sorted(set(people.mapped('version_id.jakh_work_pattern')))
    Version = env['hr.version'].with_user(hr_user).with_context(allowed_company_ids=[company.id])
    template_patterns = sorted(set(Version.search([('employee_id', '=', False), ('company_id', '=', company.id)]).mapped('jakh_work_pattern')))
    wanted = {'full_time', 'part_time', 'temporary', 'flexible', 'remote', 'job_sharing'}
    if set(patterns) != wanted or not wanted <= set(template_patterns):
        raise UserError('Employee 360: contracts or templates miss work patterns: %s / %s' % (patterns, template_patterns))
    histories = len([row for row in people if len(row.version_ids) > 1])
    warnings = [row.name for row in people if row.version_id.jakh_schedule_warning]
    if not histories or warnings:
        raise UserError('Employee 360: no contract history, or schedules against the law: %s' % warnings)
    driver = Employee.browse(person(env, company, DRIVER).id)
    opened = driver.action_jakh_open_contract()
    printed = {}
    for lang in LANGUAGES:
        html = env['ir.actions.report'].with_user(hr_user).with_context(lang=lang, allowed_company_ids=[company.id])._render_qweb_html(
            'jakh_resources.employment_contract_document', [opened['res_id']])[0].decode()
        if driver.name not in html or 'Odoo' in html:
            raise UserError('Employee 360: the printed contract is wrong in %s.' % lang)
        printed[lang] = len(html)
    return {'people': len(people), 'patterns': patterns, 'template_patterns': template_patterns, 'with_history': histories,
            'printed_html': printed}


def manager_check(env, company, driver):
    """The owner's standard (a manager sees their people in one place): the driver's manager opens his overview on his
    profile, read with the manager's own access, without contract, pay or permits unless HR."""
    lead = driver.sudo().parent_id.user_id
    if not lead or lead.share:
        return {'checked': False, 'reason': 'the driver has no manager with an account'}
    env.invalidate_all()
    profile = env['hr.employee.public'].with_user(lead).with_context(allowed_company_ids=[company.id]).browse(driver.id)
    if not profile.jakh_led_by_me:
        raise UserError('Employee 360: %s does not see %s as one of their people.' % (lead.login, driver.name))
    pages = {}
    for lang in LANGUAGES:
        data, problems = overview(env, lead, driver, company, lang)
        if problems:
            raise UserError('Employee 360: the manager read records they may not read: %s' % problems)
        pages[lang] = sorted(section['key'] for section in data['sections'])
    hr = env['hr.version'].with_user(lead).has_access('read')
    if not pages['en_US'] or pages['en_US'] != pages['ar_001'] or (not hr and {'contracts', 'pay', 'documents'} & set(pages['en_US'])):
        raise UserError('Employee 360: the manager\'s overview of %s is wrong: %s' % (driver.name, pages))
    return {'checked': True, 'manager': lead.login, 'parts': pages['en_US']}
