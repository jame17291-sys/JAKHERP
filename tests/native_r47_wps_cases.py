"""Run ONLY in an isolated synthetic Odoo shell; all business changes roll back.

No provider endpoints, real identities, bank accounts, credentials or payment.
The native harness verifies retained database/filestore markers independently.
"""
import csv
from datetime import date
import io
from odoo import api, Command
from odoo.exceptions import AccessError, UserError


def refused(call):
    try:
        with env.cr.savepoint():
            call()
    except (AccessError, UserError):
        return
    raise AssertionError('Forbidden WPS operation succeeded')


root = env
fixtures = []
for index in (1, 2):
    company = root['res.company'].with_context(chart_template_load=True).create({'name':f'Synthetic WPS Company {index}',
        'country_id':root.ref('base.ae').id, 'currency_id':root.ref('base.AED').id})
    env = api.Environment(root.cr, 1, {'allowed_company_ids':[company.id]})
    # Complete the normal company chart initialization before referencing journals.
    env.cr.flush()
    users = []
    for number, group in enumerate(('hr.group_hr_manager','hr.group_hr_manager',
                                    'jakh_core.group_finance','base.group_user')):
        users.append(env['res.users'].create({'name':f'Synthetic WPS {index} {number}',
            'login':f'synthetic-wps-{index}-{number}@synthetic.test', 'company_id':company.id,
            'company_ids':[Command.set([company.id])],
            'group_ids':[Command.set([env.ref('base.group_user').id,env.ref(group).id])]}))
    employee = env['hr.employee'].create({'name':f'Synthetic WPS Employee {index}', 'company_id':company.id,
        'user_id':users[3].id, 'jakh_wps_person_id':f'{index:014d}',
        'jakh_wps_routing':'000000001','jakh_wps_account':f'{index:012d}'})
    employee.version_id.write({'contract_date_start':date(2026,11,1),'date_version':date(2026,11,1),
                              'wage':6000,'jakh_housing_allowance':1200})
    # Finance can read public team/leave-manager data without prefetching bank
    # fields. Explicit bank-field reads remain restricted to HR.
    employee.invalidate_recordset()
    assert employee.with_user(users[2]).leave_manager_id == employee.sudo().leave_manager_id
    refused(lambda: employee.with_user(users[2]).read(['jakh_wps_routing','jakh_wps_account']))
    assert employee.with_user(users[0]).read(['jakh_wps_account'])[0]['jakh_wps_account'] == f'{index:012d}'
    accounts = env['account.account']
    for number, kind in enumerate(('expense','liability_current','asset_current')):
        accounts |= env['account.account'].create({'name':f'Synthetic WPS account {number}',
            'code':f'W{index}{number}', 'account_type':kind, 'company_ids':[Command.set([company.id])]})
    journal = env['account.journal'].create({'name':'Synthetic WPS journal','code':f'W{index}',
                                            'type':'general','company_id':company.id})
    recharge = env['jakh.employee.recharge'].with_user(users[0]).create({'company_id':company.id,
        'employee_id':employee.id,'source':'advance','description':'Synthetic WPS advance',
        'date':date(2026,11,1),'paid_date':date(2026,11,1),'informed_date':date(2026,11,1),
        'amount':900,'instalments':3})
    recharge.action_submit()
    recharge.with_user(users[1]).action_approve()
    payroll = env['jakh.payroll'].with_user(users[0]).create({'company_id':company.id,'month':date(2026,11,1),
        'journal_id':journal.id,'expense_account_id':accounts[0].id,
        'payable_account_id':accounts[1].id,'deduction_account_id':accounts[2].id})
    assert payroll.wps_status == 'Pending agent selection'
    config_action = payroll.with_context(default_accepted_fingerprint='forged',
        default_accepted_by_id=users[2].id, default_profile='unreviewed').action_wps_settings()
    settings = env['jakh.wps.company'].browse(config_action['res_id']).with_user(users[0])
    assert settings.provider == 'none' and settings.status == 'pending'
    assert not settings.accepted_fingerprint and not settings.accepted_by_id
    assert settings.profile == 'al-ansari-uae-reference-1'
    refused(lambda: settings.write({'accepted_fingerprint':'forged'}))
    refused(lambda: env['jakh.wps.company'].with_user(users[0]).create(
        {'company_id':company.id,'accepted_by_id':users[0].id}))
    settings.write({'provider':'other','other_provider_name':'Synthetic alternative provider'})
    refused(payroll.action_wps_test)
    settings.write({'provider':'al_ansari','employer_id':f'{index:013d}', 'employer_routing':'000000002',
                    'specification':'SYNTHETIC reference profile review only; no real provider approval'})
    refused(payroll.action_wps_test)
    payroll.action_prepare()
    payroll.with_user(users[1]).action_approve()
    payroll.with_user(users[2]).action_post()
    assert payroll.line_ids.net == 6900 and payroll.with_user(users[2]).move_id.state == 'posted'
    assert recharge.amount_deducted == 300
    refused(lambda: payroll.with_user(users[2]).action_wps_production())
    settings.write({'provider':'other'})
    refused(payroll.action_wps_test)
    settings.write({'provider':'al_ansari'})
    # Changing the employee after preparation must not change the frozen file.
    employee.write({'jakh_wps_account':'999999999999'})
    action = payroll.action_wps_test()
    export = env['jakh.wps.export'].browse(action['res_id']).with_user(users[0])
    rows = list(csv.reader(io.StringIO(export.data.content.decode('ascii'))))
    assert rows[0][1] == f'{index:014d}' and rows[0][3] == f'{index:012d}'
    assert rows[0][7:9] == ['6900.00','0.00'] and rows[-1][6:9] == ['1','6900.00','AED']
    assert export.filename.startswith('TEST_NOT_FOR_PAYMENT_') and export.total == 6900
    binary = env['ir.binary'].with_user(users[0])
    downloadable = binary._find_record(res_model='jakh.wps.export',res_id=export.id,field='data')
    stream = binary._get_stream_from(downloadable, field_name='data', filename_field='filename')
    assert stream.read() == export.data.content and stream.download_name == export.filename
    refused(lambda: env['ir.binary'].with_user(users[3])._find_record(
        res_model='jakh.wps.export',res_id=export.id,field='data'))
    for model, view in [('jakh.wps.company','wps_company_form'), ('jakh.wps.export','wps_export_form')]:
        architecture = env[model].with_user(users[0]).get_view(
            view_id=env.ref('jakh_resources.'+view).id, view_type='form')['arch']
        assert '<form' in architecture
    assert payroll.with_user(users[2]).move_id.state == 'posted' and recharge.amount_deducted == 300
    refused(lambda: export.write({'filename':'forged.SIF'}))
    refused(export.unlink)
    refused(lambda: env['jakh.wps.export'].with_user(users[0]).create({'filename':'forged'}))
    refused(lambda: export.with_user(users[3]).read(['data']))
    refused(lambda: settings.with_user(users[3]).read(['acceptance_evidence']))
    refused(lambda: payroll.line_ids.with_user(users[3]).read(['wps_snapshot']))
    settings.write({'test_export_id':export.id,'acceptance_reference':'SYNTHETIC-NOT-REAL-ACCEPTANCE',
                    'acceptance_evidence':'Synthetic test fixture exercising the gate. No provider contacted.'})
    refused(settings.action_accept_test)
    settings.with_user(users[2]).action_accept_test()
    assert settings.status == 'accepted' and settings.accepted_by_id == users[2]
    production = env['jakh.wps.export'].browse(payroll.with_user(users[2]).action_wps_production()['res_id'])
    assert production.purpose == 'production' and production.accepted_test_id == export
    stream = env['ir.binary'].with_user(users[2])._get_stream_from(
        production.with_user(users[2]), field_name='data', filename_field='filename')
    assert stream.download_name == production.filename and stream.download_name.endswith('.SIF')
    assert not stream.download_name.endswith('.SIF.sif')
    assert production.acceptance_reference == 'SYNTHETIC-NOT-REAL-ACCEPTANCE'
    assert payroll.with_user(users[2]).action_wps_production()['res_id'] == production.id
    refused(lambda: payroll.with_user(users[0]).action_wps_production())
    settings.write({'specification':'SYNTHETIC changed mapping; needs another acceptance'})
    assert settings.status == 'pending'
    if env['res.lang'].search_count([('code','=','ar_001'),('active','=',True)]):
        assert payroll.with_context(lang='ar_001').wps_status == 'حماية الأجور للإنتاج قيد الانتظار'
    refused(lambda: payroll.with_user(users[2]).action_wps_production())
    # Existing production evidence remains immutable after configuration edits.
    assert production.acceptance_reference == 'SYNTHETIC-NOT-REAL-ACCEPTANCE'
    with env.cr.savepoint() as sp:
        env.cr.execute('UPDATE jakh_payroll_slip SET wps_snapshot=NULL WHERE payroll_id=%s',[payroll.id])
        payroll.line_ids.invalidate_recordset(['wps_snapshot'])
        refused(payroll.action_wps_test)
        sp.rollback()
    payroll.with_user(users[2]).action_reverse()
    refused(payroll.action_wps_test)
    assert recharge.amount_deducted == 0
    fixtures.append((company,users,settings,export,payroll))

first, second = fixtures
env = first[2].env
for model, record, field in [('jakh.wps.company', second[2], 'employer_id'),
                              ('jakh.wps.export',second[3],'data')]:
    refused(lambda model=model,record=record,field=field:
        env[model].with_user(first[1][0]).browse(record.id).read([field]))
refused(lambda: first[2].write({'test_export_id':second[3].id}))
refused(lambda: second[4].with_env(env).with_user(first[1][0]).action_wps_exports())
# Every synthetic provider acceptance, payroll, file and person is discarded.
env.cr.rollback()
print('R47_WPS_NATIVE_PASSED: two companies, access rules, immutable files, acceptance and reversal gates', flush=True)
