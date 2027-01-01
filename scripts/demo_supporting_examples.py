"""Native setup and personal queues for the fictional presenter, without integration logs."""
from datetime import datetime, time, timedelta
from odoo import Command, fields
from odoo.exceptions import UserError
from demo_presentation_examples import presenter_employee


def create(coverage, presentation_records):
    env, save = coverage.env, coverage.save
    today = fields.Date.today()
    hr = coverage.actor('hr_manager')
    employee = presenter_employee(coverage)
    annual = hr['hr.work.entry.type'].search([('code', '=', 'AE-ANNUAL')], limit=1)
    if not annual:
        raise UserError('The installed annual-leave type is required.')
    allocation = save('presenter_leave_balance', hr['hr.leave.allocation'].create({
        'name': 'Fictional presenter annual leave balance', 'employee_id': employee.id,
        'work_entry_type_id': annual.id, 'number_of_days': 5, 'date_from': today,
        'date_to': today.replace(month=12, day=31)}))
    allocation.action_approve()
    leave_day = today + timedelta(days=10)
    while leave_day.weekday() > 4:
        leave_day += timedelta(days=1)
    save('presenter_time_off', env['hr.leave'].create({'name': 'Fictional presenter leave request',
        'employee_id': employee.id, 'work_entry_type_id': annual.id,
        'request_date_from': leave_day, 'request_date_to': leave_day}))
    attendance_day = today - timedelta(days=1)
    while attendance_day.weekday() > 4:
        attendance_day -= timedelta(days=1)
    start = datetime.combine(attendance_day, time(4))  # 08:00 Dubai, native UTC storage.
    if hr['hr.attendance'].search_count([('employee_id', '=', employee.id), ('check_in', '>=', start),
                                       ('check_in', '<', start + timedelta(days=1))]):
        raise UserError('Presenter already has attendance that day; review before appending the scenario.')
    save('presenter_attendance', hr['hr.attendance'].create({'employee_id': employee.id,
        'check_in': start, 'check_out': start+timedelta(hours=8)}))
    save('leave_accrual_example', hr['hr.leave.accrual.plan'].create({
        'name': 'Fictional annual leave - 2.5 days monthly', 'company_id': env.company.id,
        'work_entry_type_id': annual.id, 'level_ids': [Command.create({
            'added_value': 2.5, 'frequency': 'monthly', 'start_count': 0})]}))
    department = save('handover_department', hr['hr.department'].create({
        'name': 'Fictional glazing handover team', 'company_id': env.company.id}))
    save('handover_mandatory_day', hr['hr.leave.mandatory.day'].create({
        'name': 'Fictional glazing handover day - designated team only', 'company_id': env.company.id,
        'start_date': today+timedelta(days=45), 'end_date': today+timedelta(days=45),
        'department_ids': [Command.set(department.ids)]}))
    for model, name, steps in [
        ('crm.lead', 'Construction opportunity qualification', ('Confirm scope and decision maker', 'Review budget and bid date')),
        ('project.project', 'Construction package handover', ('Confirm approved quantities', 'Assign site and quality leads')),
        ('hr.employee', 'Site employee induction', ('Review site access and safety induction', 'Assign required training')),
    ]:
        save('activity_plan_'+model, env['mail.activity.plan'].create({'name': name,
            'company_id': env.company.id, 'res_model': model, 'template_ids': [Command.create({
                'summary': label, 'sequence': index+1, 'responsible_type': 'on_demand',
                'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
                'delay_count': index, 'delay_from': 'after_plan_date'}) for index, label in enumerate(steps)]}))
    course_type = save('training_resume_type', hr['hr.resume.line.type'].create({
        'name': 'Fictional assessed site training', 'is_course': True}))
    row = presentation_records['presentation_training_completion']
    reviewer_row = presentation_records['presentation_training_reviewer']
    reviewer = env['res.users'].browse(reviewer_row['ids']).exists()
    if len(reviewer) != 1 or not reviewer.active:
        raise UserError('The saved demonstration training reviewer requires review.')
    assignment = env(user=reviewer.id)[row['model']].browse(row['ids'])
    save('completed_training_resume', hr['hr.resume.line'].create({'name': assignment.course_id.name,
        'employee_id': assignment.employee_id.id, 'line_type_id': course_type.id,
        'date_start': today, 'date_end': today,
        'description': '<p>Fictional induction completed through the linked JAKH assignment and scored assessment. '
                       'Demonstration learning only; not a professional certification.</p>'}))
    save('project_city', env['res.city'].create({'name': 'Dubai', 'country_id': env.ref('base.ae').id}))
    save('construction_journal_group', env['account.journal.group'].create({
        'name': 'Construction project accounting - fictional setup example'}))
    part = save('repair_filter_product', env['product.product'].create({'name': 'Hydraulic filter - fictional spare',
        'default_code': 'SHOW-FILTER', 'type': 'consu', 'is_storable': True, 'company_id': env.company.id}))
    equipment = save('repair_demo_equipment', env['maintenance.equipment'].create({
        'name': 'Glazing lifting unit - service walkthrough', 'company_id': env.company.id}))
    save('repair_waiting_parts', env['maintenance.request'].create({
        'name': 'Replace hydraulic filter before next lifting shift', 'company_id': env.company.id,
        'equipment_id': equipment.id, 'maintenance_type': 'corrective',
        'jakh_part_ids': [Command.create({'product_id': part.id, 'quantity': 1})]}))
    return {'presenter_attendances': 1, 'presenter_leave_requests': 1, 'activity_plans': 3,
            'completed_training_resume': 1, 'repair_parts_waiting': 1,
            'external_transport_used': False, 'existing_personal_records_reset': False}
