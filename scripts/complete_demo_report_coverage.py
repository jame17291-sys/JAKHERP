"""Complete the operational gaps found in the hosted R30 browser audit.

Offline, additive and demo-only. New examples use native workflows; existing
examples, approvals, user grants and financial rows are never reset. The release
controller must checkpoint, rehearse and verify the default report domains.
"""
import json
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError

from extend_demo_readiness import require_demo, REVIEW_KEY
from expand_sales_demo import KEY as EXPANDED_KEY, Coverage, financial_baseline, verify_financial_baseline
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.report_coverage.v1'
TARGET_ACTIONS = (
    'jakh_resources.action_meter_readings',
    'jakh_resources.action_equipment_requests',
    'jakh_resources.action_equipment_whereabouts',
    'jakh_resources.action_fixed_assets',
    'jakh_resources.action_equipment_transfers',
    'jakh_resources.action_plant_utilisation',
    'jakh_resources.action_plant_recovery',
    'jakh_resources.action_plant_cost_by_machine',
    'jakh_resources.action_plant_custody',
    'jakh_resources.action_plant_recharge_log',
    'jakh_resources.action_hire_orders',
    'jakh_workflow.action_mobilisation_status',
    'jakh_workflow.action_mobilisation_assets',
    'jakh_operations.action_cost_allocations',
    'jakh_operations.action_landed_costs',
    'hr_expense.hr_expense_actions_all',
)


def finance_examples(c):
    """Create new review examples without reapproving existing snapshots."""
    finance, save = c.actor('cfo'), c.save
    prelims = c.actor('director')['jakh.wbs'].create({
        'name': 'Fictional site establishment and returnable facilities',
        'code': 'SHOW-SITE-PRELIMS', 'project_id': c.project.id, 'budget_amount': 65000,
        'jakh_is_prelims': True, 'prelims_charge_type': 'fixed',
        'prelims_heading': 'site_establishment', 'jakh_exclude_from_progress': True})
    prelims.action_release()
    c.prelims = save('coverage_preliminaries', prelims)
    save('coverage_overheads', finance['jakh.cost.allocation'].create({
        'company_id': c.company.id, 'description': 'Fictional head-office support — pending allocation review',
        'date_from': c.today.replace(day=1), 'date_to': c.today, 'basis': 'equal', 'amount': 25000,
        'line_ids': [Command.create({'project_id': p.id,
            'wbs_id': p.jakh_wbs_ids.filtered(lambda w: w.state == 'released' and not w.jakh_is_summary)[:1].id})
            for p in c.projects]}))
    save('coverage_landed_cost', finance['jakh.landed.cost'].create({
        'company_id': c.company.id, 'description': 'Fictional freight and handling — awaiting allocation review'}))

    def account(code, name, kind):
        return finance['account.account'].with_context(skip_auto_account_journal_creation=True).create({
            'code': code, 'name': name, 'account_type': kind,
            'company_ids': [Command.set(c.company.ids)]})
    asset = account('SHOW31501', 'Fictional survey equipment', 'asset_fixed')
    accumulated = account('SHOW31502', 'Fictional survey accumulated depreciation', 'asset_fixed')
    expense = account('SHOW36501', 'Fictional survey depreciation', 'expense_depreciation')
    journal = finance['account.journal'].search([('company_id', '=', c.company.id), ('type', '=', 'general')], limit=1)
    fixed = finance['jakh.fixed.asset'].create({
        'name': 'Fictional total station TS-31', 'company_id': c.company.id,
        'acquisition_date': c.today.replace(day=1), 'acquisition_value': 24000,
        'salvage_value': 2400, 'useful_life_months': 36, 'asset_account_id': asset.id,
        'accumulated_account_id': accumulated.id, 'expense_account_id': expense.id, 'journal_id': journal.id})
    fixed.action_confirm()
    save('coverage_fixed_asset', fixed)


def plant_examples(c):
    from seed_sales_demo_plant import seed_plant_examples
    suppliers = c.env['res.partner'].search([
        ('company_id', 'in', [False, c.company.id]), ('supplier_rank', '>', 0)])
    if not suppliers:
        raise UserError('The retained demonstration needs its existing supplier sources.')
    demo = SimpleNamespace(
        company=c.company, env=c.env, people=c.people, real_today=c.today,
        actor_env=lambda role: c.actor({'finance': 'cfo'}.get(role, role)),
        jobs=[{'spec': {}, 'project': c.project, 'wbs_list': [c.wbs], 'contract': c.contract}],
        suppliers=suppliers, save=c.save)
    seed_plant_examples(demo)
    plan = c.env['jakh.mobilisation.plan'].browse(c.records['plant_example_mobilisation']['ids'])
    template = c.env['jakh.mobilisation.template'].search([
        ('company_id', 'in', [False, c.company.id])], limit=1)
    if not template:
        raise UserError('A native mobilisation checklist template is required.')
    plan.with_env(c.actor('project_manager')).write({'template_id': template.id})
    plan.with_env(c.actor('project_manager')).action_load_template()
    c.save('coverage_mobilisation_tasks', plan.task_ids)
    c.save('coverage_mobilisation_items', plan.item_ids)


def expense_example(c):
    from demo_presentation_examples import presenter_employee
    employee = presenter_employee(c)
    product = c.env['product.product'].search([
        ('can_be_expensed', '=', True), ('type', '=', 'service'),
        ('company_id', 'in', [False, c.company.id])], limit=1)
    if not product:
        raise UserError('The native expense example requires its existing expense product.')
    c.save('coverage_presenter_expense', c.env['hr.expense'].create({
        'name': 'Fictional site coordination travel — awaiting review',
        'employee_id': employee.id, 'company_id': c.company.id, 'product_id': product.id,
        'total_amount_currency': 75, 'tax_ids': [Command.clear()],
        'payment_mode': 'own_account', 'jakh_wbs_id': c.wbs.id}))


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    if not params.get_str(REVIEW_KEY):
        raise UserError('Complete and verify the retained R30 phases first.')
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        for row in result['records'].values():
            if len(env[row['model']].with_context(active_test=False).browse(row['ids']).exists()) != len(row['ids']):
                raise UserError('Saved report examples are missing; inspect rather than reseed.')
        return dict(result, already_present=True)
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        coverage = Coverage(env, manifest)
        finance_examples(coverage)
        if not params.get_str(EXPANDED_KEY):  # the full expansion made these already, with the same serial numbers
            coverage.plant()
            coverage.supporting_examples()
        # The first examples hold this machine since the plant examples joined them; only an older demonstration lacks it.
        if not env['maintenance.equipment'].sudo().with_context(active_test=False).search_count([('serial_no', '=', 'JSD-PL-EXAMPLE')]):
            plant_examples(coverage)
        expense_example(coverage)
        integrity = verify_financial_baseline(env, before)
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('Report examples queued mail; the transaction is refused.')
        result = {'stage': 'demo-report-coverage-completion', 'records': coverage.records,
                  'integrity': integrity, 'mail_queued': False, 'customer_seeding': False,
                  'original_labels_changed': False, 'existing_snapshots_reapproved': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only default-menu-domain gate, not just model or form existence."""
    from audit_demo_readiness import audit
    result = audit(env)
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('Report coverage has not been prepared; verification never seeds it.')
    visible = env['ir.ui.menu'].browse(sorted(env['ir.ui.menu']._visible_menu_ids()))
    menu_ids = visible.get_external_id()
    by_menu = {row['menu']: row for row in result['menus']}
    checks = []
    for xmlid in TARGET_ACTIONS:
        action = env.ref(xmlid)
        menus = visible.filtered(lambda m: m.action == action)
        rows = [by_menu.get(menu_ids.get(m.id) or 'native-menu:%s' % m.id) for m in menus]
        if not rows or any(not row or row['presentation'] != 'populated' for row in rows):
            raise UserError('Required default demonstration report remains empty: ' + xmlid)
        checks.append({'action': xmlid, 'populated_default_menus': len(rows)})
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Report completion replay must create no new records.')
    return {'stage': 'demo-report-coverage-verification', 'target_actions': checks,
            'read_only_transaction': True, 'new_rows_created': 0,
            'customer_seeding': False, 'browser_acceptance_completed': False}
