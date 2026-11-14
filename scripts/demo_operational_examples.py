"""New-project timesheet charging and native customer returns for offline demos."""
import json
from odoo import Command, fields
from odoo.exceptions import UserError



def verify_timesheet_charge(coverage, line, feed):
    """Check stored source links as the normal owner, not Finance's filtered HR view.

    Finance still creates the charge under its existing role. Reading the exact
    linkage for offline acceptance does not grant Finance native timesheet access.
    """
    env = coverage.env
    if env.su or not env.user.has_group('jakh_core.group_platform_owner'):
        raise UserError('The normal platform owner must verify the demonstration timesheet linkage.')
    source = feed.with_env(env)
    source.check_access('read')
    if len(source) != 1 or set(source.timesheet_ids.ids) != set(line.ids) or source.amount != 200:
        raise UserError('Measured timesheet source/amount did not reconcile.')


def create(coverage, finance_records):
    env, save = coverage.env, coverage.save
    def saved(rows,key):
        row=rows[key]
        return env[row['model']].browse(row['ids']).exists()
    materials=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.readiness.v2'))['records']
    finance=coverage.actor('cfo')
    project=save('timesheet_example_project',env['project.project'].create({
        'name':'Crescent Tower - measured labour and handover support','company_id':env.company.id,
        'user_id':coverage.people['project_manager'].id,'privacy_visibility':'employees','allow_timesheets':True}))
    project._jakh_prepare_cost_centre()
    wbs=save('timesheet_example_wbs',coverage.actor('director')['jakh.wbs'].create({
        'name':'Handover inspection coordination','code':'SHOW-TIME','project_id':project.id,
        'budget_amount':1000,'budget_line_ids':[Command.create({'cost_type':'labour',
        'name':'Ten hours of measured site coordination','quantity':10,'unit_rate':100})]}))
    wbs.action_release()
    employee=save('timesheet_example_employee',coverage.actor('hr_manager')['hr.employee'].create({
        'name':'Fictional glazing handover coordinator','company_id':env.company.id,'hourly_cost':100}))
    time=save('timesheet_example_hours',env['account.analytic.line'].create({
        'name':'Fictional floor-one handover checks - two measured hours','project_id':project.id,
        'employee_id':employee.id,'unit_amount':2,'date':fields.Date.today(),'jakh_wbs_id':wbs.id}))
    wizard=finance['jakh.labour.charge'].create({'project_ids':[Command.set(project.ids)],
        'date_to':fields.Date.today(),'journal_id':saved(finance_records,'walkthrough_labour_journal').id,
        'expense_account_id':saved(finance_records,'walkthrough_labour_expense').id,
        'clearing_account_id':saved(finance_records,'walkthrough_labour_clearing').id})
    if set(wizard._lines().ids)!=set(time.ids):
        raise UserError('The demo charge may include only the newly created project timesheet.')
    action=wizard.action_charge()
    feed=save('timesheet_example_charge',finance['jakh.project.actual.feed'].browse(action['domain'][0][2]))
    verify_timesheet_charge(coverage, time, feed)
    feed.with_user(coverage.people['director']).action_accept()
    save('timesheet_example_posted_journal',feed.account_move_id)

    # The customer-return report is fed by real native receipt/delivery/return
    # moves, never by direct quant edits or invented reporting rows.
    product=save('customer_return_example_product',env['product.product'].create({
        'name':'Fictional W01 maintenance handle kit','default_code':'SHOW-HANDLE',
        'company_id':env.company.id,'type':'consu','is_storable':True,'standard_price':75,
        'categ_id':saved(materials,'glazing_product').categ_id.id,
        'taxes_id':[Command.clear()],'supplier_taxes_id':[Command.clear()]}))
    vendor=saved(materials,'glazing_purchase_order').partner_id
    customer=saved(materials,'glazing_contract').partner_id
    po=save('customer_return_example_purchase',env['purchase.order'].create({'partner_id':vendor.id,
        'company_id':env.company.id,'order_line':[Command.create({'product_id':product.id,
        'name':'Three spare handle kits for handover support','product_qty':3,'price_unit':75,
        'uom_id':product.uom_id.id,'date_planned':fields.Datetime.now()})]}))
    po.button_confirm()
    receipt=save('customer_return_example_receipt',po.picking_ids)
    receipt.move_ids.write({'quantity':3,'picked':True});receipt.button_validate()
    so=save('customer_return_example_sale',env['sale.order'].create({'partner_id':customer.id,
        'company_id':env.company.id,'order_line':[Command.create({'product_id':product.id,
        'name':'Two spare handle kits delivered for handover','product_uom_qty':2,'price_unit':100})]}))
    so.action_confirm()
    delivery=save('customer_return_example_delivery',so.picking_ids)
    delivery.move_ids.write({'quantity':2,'picked':True});delivery.button_validate()
    returned=save('customer_return_example_return',delivery._create_return())
    returned.move_ids.write({'product_uom_qty':1,'quantity':1,'picked':True})
    returned.button_validate()
    if receipt.state!='done' or delivery.state!='done' or returned.state!='done':
        raise UserError('Native stock movements require completed source and return evidence.')
    returned.message_post(body='Fictional customer returned one unused handle kit; original delivery and return remain linked. No credit note is fabricated.')
    return {'timesheet_hours':2,'timesheet_posted_cost':200,'charged_projects':1,
            'customer_return_quantity':1,'native_stock_moves_completed':3,
            'original_timesheets_charged':False,'real_payroll_or_bank_transport':False}
