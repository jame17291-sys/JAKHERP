"""Fictional manual labour posting, draft WIP mapping and employment template.

No payroll connector is simulated and no statutory/customer acceptance is signed.
"""
from odoo import Command, fields


def create(coverage, material_records):
    env, save = coverage.env, coverage.save
    company = env.company
    finance = coverage.actor('cfo')
    director = coverage.actor('director')
    row = material_records['glazing_project']
    project = finance[row['model']].browse(row['ids'])

    def account(key, code, name, kind):
        return save(key, finance['account.account'].with_context(skip_auto_account_journal_creation=True).create({
            'name': name, 'code': code, 'account_type': kind, 'company_ids': [Command.set(company.ids)]}))

    expense = account('walkthrough_labour_expense', 'SHOWL01', 'Fictional glazing labour costs', 'expense_direct_cost')
    clearing = account('walkthrough_labour_clearing', 'SHOWL02', 'Fictional labour accrual clearing', 'liability_current')
    journal = save('walkthrough_labour_journal', finance['account.journal'].create({
        'name': 'Fictional labour cost walkthrough', 'code': 'SHLAB', 'type': 'general', 'company_id': company.id}))
    wbs = save('walkthrough_labour_wbs', director['jakh.wbs'].create({
        'name': 'Glazing coordination labour - manual verified cost', 'code': 'CT-LAB', 'project_id': project.id,
        'budget_amount': 2000, 'budget_line_ids': [Command.create({'cost_type': 'labour',
            'name': 'Twenty hours of site coordination at AED 100/hour', 'quantity': 20, 'unit_rate': 100})]}))
    wbs.action_release()
    feed = save('walkthrough_manual_labour', finance['jakh.project.actual.feed'].create({
        'name': 'Fictional glazing coordination - reviewed manual labour', 'source_system': 'verified',
        'actual_type': 'labour', 'external_id': 'SHOW-CT-LAB-01',
        'source_reference': 'Fictional signed daily labour worksheet CT-LAB-01; no payroll integration',
        'project_id': project.id, 'wbs_id': wbs.id, 'work_date': fields.Date.today(),
        'resource_reference': 'Fictional glazing coordination crew', 'quantity': 8, 'unit_label': 'hours',
        'amount': 800, 'journal_id': journal.id, 'expense_account_id': expense.id,
        'offset_account_id': clearing.id}))
    feed.action_submit()
    feed.with_user(coverage.people['director']).action_accept()
    save('walkthrough_labour_posted_journal', feed.account_move_id)
    under = account('walkthrough_wip_asset', 'SHOWW01', 'Fictional WIP under-billing asset', 'asset_current')
    over = account('walkthrough_wip_liability', 'SHOWW02', 'Fictional WIP over-billing liability', 'liability_current')
    revenue = account('walkthrough_wip_revenue', 'SHOWW03', 'Fictional WIP revenue adjustment', 'income')
    wip_journal = save('walkthrough_wip_journal', finance['account.journal'].create({
        'name': 'Fictional WIP policy review', 'code': 'SHWIP', 'type': 'general', 'company_id': company.id}))
    save('walkthrough_wip_policy', finance['jakh.wip.policy'].create({
        'name': 'Fictional WIP mapping - awaiting Finance policy approval', 'company_id': company.id,
        'basis': 'Demonstration mapping only. Finance must review recognition basis, approved snapshots, '
                 'contract balances and statutory treatment before activation. No WIP journal is posted by this example.',
        'journal_id': wip_journal.id, 'under_account_id': under.id, 'over_account_id': over.id,
        'counterpart_account_id': revenue.id}))
    save('walkthrough_employment_template', coverage.actor('hr_manager')['hr.version'].create({
        'name': 'Fictional site engineer employment template - review before use',
        'employee_id': False, 'company_id': company.id, 'wage': 8500,
        'date_version': fields.Date.today()}))
    return {'manual_labour_hours': 8, 'manual_labour_cost': 800, 'native_posted_cost_journals': 1,
            'payroll_integration_used': False, 'wip_policy_approved': False, 'employment_templates': 1}
