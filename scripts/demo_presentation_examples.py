"""Presenter queues and linked native examples; never fake integration activity."""
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit
from odoo import Command, fields
from odoo.exceptions import UserError
from demo_evidence import evidence_pdf


def training_reviewer(coverage, project):
    """Prepare a new, project-scoped demo reviewer; never regrant old personas."""
    env, save = coverage.env, coverage.save
    login = 'fictional.glazing.training-reviewer@example.invalid'
    if env['res.users'].with_context(active_test=False).search_count([('login', '=', login)]):
        raise UserError('The reserved training reviewer exists without saved preparation; review instead of changing access.')
    preset = env['jakh.access.preset'].search([('code', '=', 'quality_hse')])
    if len(preset) != 1 or not preset.available:
        raise UserError('A reviewed Quality/HSE designation is required for the new demonstration training reviewer.')
    setup = env['jakh.access.setup'].create({
        'name': 'Fictional glazing training reviewer', 'login': login, 'email': False,
        'designation': 'Fictional project induction reviewer', 'preset_id': preset.id,
        'lang': 'en_US', 'company_id': env.company.id, 'company_ids': [Command.set(env.company.ids)],
        'project_scope': 'assigned', 'project_ids': [Command.set(project.ids)],
        'extra_group_ids': [Command.set(env.ref('jakh_resources.group_training_manager').ids)],
        'reason': 'Explicit fictional project training example; preserve every existing account and access review.'})
    setup.action_preview(); setup.action_apply()
    reviewer = save('presentation_training_reviewer', setup.target_user_id)
    if (not reviewer.active or reviewer.share or reviewer.company_ids != env.company
            or not reviewer.jakh_access_managed or reviewer.jakh_project_scope != 'assigned'
            or reviewer.jakh_allowed_project_ids != project
            or not reviewer.has_group('jakh_resources.group_training_manager')
            or not reviewer.has_group('survey.group_survey_user')
            or reviewer.has_group('base.group_system')
            or reviewer.has_group('jakh_core.group_platform_owner')):
        raise UserError('The new training reviewer must retain the reviewed project-only business scope.')
    return env(user=reviewer.id)


def presenter_employee(coverage):
    """Create a missing employee only in the marked demo company; never reset HR."""
    env, save = coverage.env, coverage.save
    employees = coverage.actor('hr_manager')['hr.employee'].with_context(active_test=False)
    employee = employees.search([('company_id', '=', env.company.id), ('user_id', '=', env.uid)])
    if employee:
        if len(employee) != 1 or not employee.active:
            raise UserError('An existing presenter employee requires review; do not reactivate or replace it.')
        return save('presenter_employee', employee)
    return save('presenter_employee', employees.create({
        'name': 'Fictional demonstration presenter', 'company_id': env.company.id, 'user_id': env.uid}))


def create(coverage, material_records):
    env, save = coverage.env, coverage.save
    def material(key):
        row = material_records[key]
        return env[row['model']].browse(row['ids']).exists()
    project = material('glazing_project')
    client = material('glazing_contract').partner_id
    vendor = material('glazing_purchase_order').partner_id
    today = fields.Date.today()
    product = save('presentation_service', env['product.product'].create({'name': 'Site survey and glazing coordination',
        'default_code': 'SHOW-SURVEY', 'type': 'service', 'company_id': env.company.id,
        # Keep the company's configured sales tax default on this service.
        'supplier_taxes_id': [Command.clear()]}))
    lead = save('presenter_opportunity', env['crm.lead'].create({'name': 'Crescent Tower — follow-on façade package',
        'type': 'opportunity', 'partner_id': client.id, 'company_id': env.company.id, 'user_id': env.uid,
        'expected_revenue': 240000, 'probability': 65, 'date_deadline': today+timedelta(days=30),
        'description': '<p>Fictional presentation opportunity: façade measurements, approved materials, floor delivery sequence and consultant inspections.</p>'}))
    tender = save('presentation_tender', env['crm.lead'].create({'name': 'Crescent Tower — podium glazing tender',
        'type': 'opportunity', 'partner_id': client.id, 'company_id': env.company.id, 'user_id': env.uid,
        'expected_revenue': 180000, 'probability': 40, 'date_deadline': today+timedelta(days=45),
        'jakh_is_tender': True, 'jakh_tender_reference': 'CT-PODIUM-RFP-01',
        'jakh_submission_deadline': fields.Datetime.now()+timedelta(days=21),
        'jakh_estimator_id': coverage.people['estimator'].id, 'jakh_bid_reason': 'Approved product family and available technical capacity; confirm access and testing scope.'}))
    tender.action_jakh_bid()
    estimator = coverage.actor('estimator')
    action = tender.with_env(estimator).action_jakh_new_estimate()
    study = estimator['jakh.estimate'].browse(action['res_id'])
    study.write({'line_ids': [Command.create({
        'code': 'CT-PODIUM-01', 'name': 'Podium glazing survey and coordination',
        'quantity': 1, 'product_id': product.id, 'uom_id': product.uom_id.id,
        'resource_ids': [Command.create({'name': 'Survey crew', 'resource_type': 'labour',
                                         'quantity': 10, 'unit_cost': 850})]})]})
    save('presentation_tender_study', study)
    save('presentation_tender_clarification', env['jakh.tender.clarification'].create({'lead_id': tender.id,
        'number': 'CT-TQ-01', 'spec_reference': 'Podium glazing specification / performance and access', 'direction': 'ours',
        'question': '<p>Confirm the air/water-test standard and phased delivery access before final pricing.</p>',
        }))
    quote = save('presenter_quotation', env['sale.order'].create({'partner_id': client.id, 'company_id': env.company.id,
        'user_id': env.uid, 'opportunity_id': lead.id, 'validity_date': today+timedelta(days=30),
        'order_line': [Command.create({'product_id': product.id, 'name': 'Site survey and glazing coordination — reviewed scope',
            'product_uom_qty': 1, 'price_unit': 15000, 'product_uom_id': product.uom_id.id})]}))
    for key, record, label in [('opportunity', lead, 'Review client scope and next meeting'),
                               ('quotation', quote, 'Review quantities and validity before sending'),
                               ('material', material('glazing_plan'), 'Review floor sequencing and remaining quality hold')]:
        save('presenter_activity_' + key, env['mail.activity'].create({'res_model_id': env['ir.model']._get_id(record._name),
            'res_id': record.id, 'user_id': env.uid, 'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
            'date_deadline': today+timedelta(days=3), 'summary': label}))
    template = save('presentation_project_template', env['project.project'].create({
        'name': 'Construction package — controlled delivery template', 'company_id': env.company.id,
        'is_template': True, 'privacy_visibility': 'employees', 'allow_task_dependencies': True,
        'allow_milestones': True, 'allow_recurring_tasks': True}))
    tasks = save('presentation_template_tasks', env['project.task'].create([{'name': name, 'project_id': template.id}
        for name in ('Review specification and quantities', 'Approve material submission', 'Inspect receipt and record serials',
                     'Install and request inspection', 'Close defects and retain handover evidence')]))
    milestone = save('presentation_template_milestone', env['project.milestone'].create({
        'name': 'Material and method approved', 'project_id': template.id, 'deadline': today+timedelta(days=14)}))
    tasks[1].write({'depend_on_ids': [Command.link(tasks[0].id)], 'milestone_id': milestone.id})
    tasks[2].write({'depend_on_ids': [Command.link(tasks[1].id)]})
    save('presentation_contact_tags', env['res.partner.category'].create([
        {'name': 'Approved glazing supplier'}, {'name': 'Project consultant'}, {'name': 'Construction client'}]))
    location = save('glazing_storage_rack', env['stock.location'].create({'name': 'Crescent Tower / W01 protected rack',
        'location_id': material('glazing_demand').source_location_id.id, 'usage': 'internal', 'company_id': env.company.id}))
    save('glazing_putaway', env['stock.putaway.rule'].create({'product_id': material('glazing_product').id,
        'location_in_id': material('glazing_demand').source_location_id.id, 'location_out_id': location.id,
        'company_id': env.company.id}))
    # Native credit notes show a genuine correction, not fabricated payment proof.
    for kind, partner, journal_type in [('out_invoice', client, 'sale'), ('in_invoice', vendor, 'purchase')]:
        journal = env['account.journal'].search([('company_id', '=', env.company.id), ('type', '=', journal_type)], limit=1)
        invoice = save('presentation_' + kind, env['account.move'].create({'move_type': kind, 'partner_id': partner.id,
            'company_id': env.company.id, 'journal_id': journal.id, 'invoice_date': today,
            'ref': 'Fictional survey charge corrected by native credit note',
            'invoice_line_ids': [Command.create({'product_id': product.id, 'name': 'Duplicate survey charge — correction walkthrough',
                'quantity': 1, 'price_unit': 500, 'account_id': journal.default_account_id.id, 'tax_ids': [Command.clear()]})]}))
        invoice.action_post()
        reversal = env['account.move.reversal'].with_context(active_model='account.move', active_ids=invoice.ids).create({
            'journal_id': journal.id, 'date': today, 'reason': 'Fictional duplicate charge correction; retain both native documents.'})
        reversal.refund_moves()
        credit = save('presentation_credit_' + kind, reversal.new_move_ids)
        credit.action_post()
    # A scored, invitation-only assessment uses the normal learner attempt.
    quality = training_reviewer(coverage, project)
    survey = save('presentation_assessment', quality['survey.survey'].create({'title': 'Glazing traceability — fictional induction assessment',
        'jakh_company_id': env.company.id, 'access_mode': 'token', 'users_login_required': True,
        'scoring_type': 'scoring_with_answers', 'scoring_success_min': 80}))
    question = save('presentation_assessment_question', quality['survey.question'].create({'survey_id': survey.id,
        'title': 'What happens before a rejected window is replaced?', 'question_type': 'simple_choice',
        'suggested_answer_ids': [Command.create({'value': 'Record rejection/NCR and removal, then link the replacement serial.',
            'is_correct': True, 'answer_score': 1}), Command.create({'value': 'Delete the original installation history.'})]}))
    course = save('presentation_assessed_course', quality['jakh.training.course'].create({
        'name': 'Material receipt, serial tracking and inspection — assessed walkthrough', 'company_id': env.company.id,
        'content': '<p>Follow the approved quantity study and submittal. Inspect received serials, issue to the correct floor, '
            'record the opening and preserve rejected decisions, removal and replacement evidence. This is fictional demo learning.</p>',
        'assessment_id': survey.id, 'published': True}))
    employee = coverage.actor('hr_manager')['hr.employee'].search([
        ('company_id', '=', env.company.id), ('user_id', '=', coverage.people['project_manager'].id)], limit=1)
    if not employee:
        raise UserError('The retained fictional project-manager employee is required.')
    assignment = save('presentation_training_completion', quality['jakh.training.assignment'].create({
        'course_id': course.id, 'employee_id': employee.id, 'project_id': project.id, 'due_date': today+timedelta(days=7),
        'note': 'Fictional assessed induction, reviewed by the separate project-scoped training reviewer.'}))
    learner = coverage.people['project_manager']
    action = assignment.with_user(learner).action_start_assessment()
    answer = save('presentation_assessment_answer', assignment.answer_id)
    tokens = parse_qs(urlsplit(action['url']).query)
    if (answer.partner_id != learner.partner_id or answer.survey_id != survey
            or tokens.get('answer_token') != [answer.access_token]):
        raise UserError('The native assessment action must identify this exact assigned learner response.')
    # Native Survey serves token-checked responses as answer_sudo; the learner
    # does not acquire Survey administration rights. Keep that exact boundary.
    response = answer.with_user(learner).sudo()
    response._save_lines(question, question.suggested_answer_ids.filtered('is_correct').id)
    response._mark_done()
    evidence = quality['ir.attachment'].create({'name': 'Fictional-induction-attendance.txt',
        'raw': b'FICTIONAL DEMONSTRATION ONLY. Training attendance and assessment walkthrough, not a real professional qualification.',
        'res_model': assignment._name, 'res_id': assignment.id})
    assignment.write({'attachment_ids': [Command.set(evidence.ids)]})
    assignment.action_complete()
    # Keep production acceptance visibly draft; the demo cannot certify a customer.
    save('presentation_production_readiness', env['jakh.production.readiness'].create({
        'name': 'Implementation acceptance walkthrough — unapproved example', 'customer_reference': 'Fictional Crescent Tower tenant',
        'company_id': env.company.id, 'country': 'ae'}))
    pdf = evidence_pdf('CT-QUOTE-01','Quotation scope - site survey and coordination',project=project.name,
        day=today,metadata=[('Quotation',quote.name),('Opportunity',lead.name),('Valid until',quote.validity_date)],
        items=[('Site survey and glazing coordination - reviewed scope',1,product.uom_id.name,15000)],
        currency=env.company.currency_id.name,notes=['Review dimensions, approved material references, site access and inspection sequence before confirmation.',
        'This cover is a fictional scope example. The native quotation lines, tax and terms determine the actual order.'])
    save('presentation_quotation_cover', env['quotation.document'].create({'name': 'Crescent Tower quotation cover — fictional',
        'raw': pdf, 'mimetype': 'application/pdf', 'document_type': 'header', 'company_id': env.company.id}))
    return {'presenter_opportunities': 2, 'presenter_draft_quotations': 1, 'presenter_activities': 3,
            'native_credit_notes': 2, 'assessments_completed': 1, 'production_acceptance_signed': False,
            'external_providers_enabled': False}
