"""Measured synthetic payroll acceptance inside the protected cloud workload."""
from datetime import date
from odoo import api, Command
from odoo.exceptions import AccessError, UserError

company = env['res.company'].with_context(chart_template_load=True).create({'name':'Synthetic R47 Payroll Company',
    'country_id':env.ref('base.ae').id,'currency_id':env.ref('base.AED').id})
ctx={'allowed_company_ids':[company.id]}
env=api.Environment(env.cr,1,ctx)
env.cr.flush()
employee=env['hr.employee'].create({'name':'Synthetic R47 Payroll Employee','company_id':company.id})
version=employee.version_id
version.write({'contract_date_start':date(2026,11,1),'date_version':date(2026,11,1),'wage':6000,'jakh_housing_allowance':1200})
group_hr=env.ref('hr.group_hr_manager')
group_fin=env.ref('jakh_core.group_finance')
base=env.ref('base.group_user')
users=[]
for number,group in enumerate((group_hr,group_hr,group_fin,base)):
    user=env['res.users'].create({'name':'Synthetic Payroll Reviewer '+str(number),
        'login':'payroll-r47-'+str(number)+'@synthetic.test','company_id':company.id,
        'company_ids':[Command.set([company.id])],'group_ids':[Command.set([base.id,group.id])]})
    users.append(user)
employee.user_id=users[3]
accounts=env['account.account']
for i,kind in enumerate(('expense','liability_current','asset_current')):
    accounts |= env['account.account'].create({'name':'Synthetic Payroll '+str(i),'code':'R47'+str(i),'account_type':kind,'company_ids':[Command.set([company.id])]})
recharge=env['jakh.employee.recharge'].with_user(users[0]).create({'company_id':company.id,'employee_id':employee.id,
    'source':'advance','description':'Synthetic payroll advance','date':date(2026,11,1),
    'paid_date':date(2026,11,1),'informed_date':date(2026,11,1),'amount':900,'instalments':3})
recharge.action_submit()
recharge.with_user(users[1]).action_approve()
journal=env['account.journal'].create({'name':'Synthetic Payroll Journal','code':'R47','type':'general','company_id':company.id})
payroll=env['jakh.payroll'].with_user(users[0]).create({'company_id':company.id,'month':date(2026,11,1),
    'journal_id':journal.id,'expense_account_id':accounts[0].id,'payable_account_id':accounts[1].id,'deduction_account_id':accounts[2].id})
payroll.action_prepare()
assert len(payroll.line_ids)==1
assert payroll.line_ids.net==6900
try:
    with env.cr.savepoint(): payroll.action_approve()
except UserError: pass
else: raise AssertionError('Self approval allowed')
try:
    with env.cr.savepoint(): payroll.write({'state':'posted'})
except AccessError: pass
else: raise AssertionError('Direct state change allowed')
try:
    with env.cr.savepoint(): payroll.with_user(users[2]).action_post()
except UserError: pass
else: raise AssertionError('Posting before approval allowed')
payroll.with_user(users[1]).action_approve()
payroll.with_user(users[2]).action_post()
assert payroll.move_id.state=='posted'
assert sum(payroll.move_id.line_ids.mapped('balance'))==0
assert recharge.amount_deducted==300 and recharge.balance==600
try:
    with env.cr.savepoint(): payroll.move_id.with_user(users[2]).button_draft()
except UserError: pass
else: raise AssertionError('Payroll journal reset outside payroll allowed')
assert payroll.line_ids.with_user(users[3]).read(['net'])[0]['net']==6900
try:
    with env.cr.savepoint(): payroll.with_user(users[2]).action_post()
except UserError: pass
else: raise AssertionError('Duplicate post allowed')
try:
    with env.cr.savepoint(): payroll.line_ids.with_user(users[0]).write({'net':1})
except AccessError: pass
else: raise AssertionError('Slip mutation allowed')
html,_=env['ir.actions.report'].with_user(users[0])._render_qweb_html('jakh_resources.payslip_document',payroll.line_ids.ids)
assert b'6900' in html.replace(b',',b'')
employee_html,_=env['ir.actions.report'].with_user(users[3])._render_qweb_html('jakh_resources.payslip_document',payroll.line_ids.ids)
assert b'6900' in employee_html.replace(b',',b'')
pdf,kind=env['ir.actions.report'].with_user(users[3])._render_qweb_pdf('jakh_resources.payslip_document',payroll.line_ids.ids)
assert kind=='pdf' and pdf.startswith(b'%PDF')

outsider=env['res.users'].create({'name':'Synthetic unrelated employee','login':'unrelated-r47@synthetic.test',
    'company_id':company.id,'company_ids':[Command.set([company.id])],'group_ids':[Command.set([base.id])]})
try:
    with env.cr.savepoint(): payroll.line_ids.with_user(outsider).read(['net'])
except AccessError: pass
else: raise AssertionError('Another employee read the payslip')
assert payroll.wps_status=='Pending agent selection'
payroll.with_user(users[2]).action_reverse()
assert payroll.reversal_id.state=='posted' and payroll.state=='reversed'
assert recharge.amount_deducted==0 and recharge.balance==900
assert not payroll.line_ids.with_user(users[3]).search([('id','=',payroll.line_ids.id)])
env['ir.attachment'].create({'name':'R47 synthetic payslip.pdf', 'raw':pdf,
    'res_model':'jakh.payroll.slip','res_id':payroll.line_ids.id})
assert payroll.action_post.__func__.__code__.co_filename.startswith('<jakh-protected:')
env.cr.commit()
print('R47_WORKFLOW_PASSED',flush=True)
