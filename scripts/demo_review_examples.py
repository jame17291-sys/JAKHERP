"""Fictional pending salvage review, measured training goals and project feedback."""
import json
from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import UserError
from demo_evidence import evidence_pdf


def create(coverage, operational_records):
    env, save = coverage.env, coverage.save
    def saved(rows,key):
        row=rows[key]
        return env[row['model']].browse(row['ids']).exists()
    project=saved(operational_records,'timesheet_example_project')
    product=saved(operational_records,'customer_return_example_product')
    finance, director, pm = coverage.actor('cfo'),coverage.actor('director'),coverage.actor('project_manager')
    warehouse=env['stock.warehouse'].search([('company_id','=',env.company.id)],limit=1)
    if not warehouse or warehouse.lot_stock_id._name!='stock.location':
        raise UserError('A real retained store is required.')
    wbs=save('salvage_example_wbs',director['jakh.wbs'].create({'name':'Handover support - reusable handle kits',
        'code':'SHOW-REUSE','project_id':project.id,'jakh_is_prelims':True,'budget_amount':150,
        'budget_line_ids':[Command.create({'name':'Two reusable handover handle kits','cost_type':'material',
            'product_id':product.id,'quantity':2,'unit_rate':75,'uom_id':product.uom_id.id})]}))
    wbs.action_release()
    material_expense=finance['account.journal'].search([('company_id','=',env.company.id),('type','=','purchase')],limit=1).default_account_id
    if not material_expense:
        raise UserError('A configured material purchase expense account is required.')
    consumption=save('salvage_example_consumption',env['stock.location'].create({
        'name':'Fictional handover support / project consumption','usage':'inventory','company_id':env.company.id,
        'valuation_account_id':material_expense.id}))
    demand=save('salvage_example_demand',pm['jakh.material.request'].create({
        'name':'One reusable handover kit - issue and condition review','project_id':project.id,'wbs_id':wbs.id,
        'product_id':product.id,'quantity':1,'source_location_id':warehouse.lot_stock_id.id,
        'consumption_location_id':consumption.id,'reason':'Use for the fictional site handover, then inspect the returned condition.'}))
    demand.action_submit();demand.with_env(director).action_approve()
    picking=env['stock.picking'].browse(demand.with_env(director).action_prepare_issue()['res_id'])
    picking.move_ids.write({'quantity':1,'picked':True});picking.move_ids._action_done()
    save('salvage_example_issue',picking)
    # The platform owner configures the explicit demonstration policy. This is not a customer
    # default or approval of any existing return, nor a change to an old ledger.
    env.company.write({'jakh_salvage_credit':True})
    returned=save('salvage_example_pending',pm['jakh.material.return'].create({
        'name':'Fictional reusable handle kit - assessed return awaiting Finance','issue_move_id':picking.move_ids.id,
        'quantity':1,'reason':'Handover kit returned with cosmetic wear; assess reuse before store receipt.',
        'valuation':'assessed','recoverable_percent':50,
        'assessment_note':'Fictional visual condition assessment: reusable after cleaning; proposed recovery 50%. Independent Finance decision still required.'}))
    raw=evidence_pdf('CT-SALVAGE-01','Returned reusable kit - condition assessment',project=project.name,
        day=fields.Date.today(),metadata=[('Product',product.name),('Quantity','One kit'),('Proposed recovery','50% of original issue cost'),
        ('Decision','Awaiting independent Finance approval')],notes=['Fictional cosmetic-wear assessment for a reusable handover kit.',
        'No return receipt or job-cost credit is posted before Finance approves the recovery. Original issue remains traceable.'])
    attachment=pm['ir.attachment'].create({'name':'CT-salvage-condition.pdf','raw':raw,'mimetype':'application/pdf',
        'res_model':returned._name,'res_id':returned.id})
    returned.write({'evidence_attachment_ids':[Command.set(attachment.ids)]})
    returned.action_submit();returned.with_env(director).action_approve()
    if returned.salvage_status!='to_approve' or returned.picking_ids:
        raise UserError('The example must remain awaiting independent Finance, with no return stock or credit.')
    definition=save('training_goal_definition',env['gamification.goal.definition'].create({
        'name':'Fictional learning goal - reviewed training completions','description':'Counts actual reviewed training assignments; no certificate or completion is invented.',
        'computation_mode':'count','model_id':env['ir.model']._get_id('jakh.training.assignment'),
        'domain':"[('state','=','completed'),('employee_id.user_id','=',user.id)]",'suffix':'reviewed completions'}))
    participant=coverage.people['project_manager']
    if participant.company_id != env.company:
        raise UserError('The learning participant must belong to the demonstration company.')
    challenge=save('training_goal_challenge',env['gamification.challenge'].create({
        'name':'Fictional learning challenge - complete one reviewed induction',
        'description':'Demonstrates actual learning progress; no payroll, prize or statutory qualification.',
        'manager_id':env.uid,'user_ids':[Command.set(participant.ids)],'user_domain':False,
        'period':'once','start_date':fields.Date.today(),'end_date':fields.Date.today()+timedelta(days=30),
        'report_message_frequency':'never','remind_update_delay':0,
        'line_ids':[Command.create({'definition_id':definition.id,'target_goal':1})]}))
    # Explicitly suppress the native all-internal-users domain default. The
    # retained fictional participant is inactive until View-as selects them;
    # no accounts, memberships or primary companies are changed here.
    challenge.with_context(active_test=False).action_start()
    challenge.with_context(active_test=False).action_check()
    if challenge.user_ids != participant:
        raise UserError('The native challenge must not expand beyond the named demo participant.')
    goals=save('training_example_goals',env['gamification.goal'].with_context(active_test=False).search([('challenge_id','=',challenge.id)]))
    if not goals:
        raise UserError('Native challenge did not generate its participant goals.')
    materials=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.readiness.v2'))['records']
    client=saved(materials,'glazing_contract').partner_id
    task=save('feedback_example_task',env['project.task'].create({
        'name':'Fictional client feedback - handover coordination','project_id':project.id,'partner_id':client.id,
        'user_ids':[Command.set(env.user.ids)],'description':'<p>Fictional feedback example only; not a consultant installation acceptance.</p>'}))
    token=task._rating_get_access_token(partner=client)
    save('feedback_example_rating',task.rating_apply(4,token=token,
        feedback='Fictional demonstration feedback: clear handover pack; improve the delivery-slot communication. This is not an installation approval.'))
    return {'pending_assessed_returns':1,'salvage_credit_posted':False,
        'demo_finance_salvage_policy_enabled':True,'customer_policy_changed':False,
        'native_training_goals':len(goals),'fictional_project_feedback':1,'notifications_enabled':False}
