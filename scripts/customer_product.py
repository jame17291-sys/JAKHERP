"""Shared product capabilities on a NEW customer database, without sample data.

Only explicit fresh owner enrollment invokes this policy. Normal serve, upgrades
and existing customers never run it. Demo-specific identities/reset/mail guards
remain separate. Parity with the retained demo settings is regression checked.
"""
import ast
import hashlib
from pathlib import Path

REQUIRED_ADDONS = ('jakh_ai', 'jakh_assurance', 'jakh_branding', 'jakh_core', 'jakh_designer',
    'jakh_estimate', 'jakh_mcp', 'jakh_meeting', 'jakh_migration', 'jakh_operations',
    'jakh_portal', 'jakh_resources', 'jakh_workflow')


FEATURE_GROUPS = (
    'project.group_project_stages', 'sale.group_discount_per_so_line',
    'sale.group_proforma_sales', 'stock.group_production_lot',
    'stock.group_tracking_lot', 'stock.group_warning_stock',
    'uom.group_uom', 'product.group_product_variant',
    'product.group_product_pricelist', 'sale.group_warning_sale',
    'purchase.group_warning_purchase', 'stock.group_stock_multi_locations',
    'stock.group_adv_location', 'stock.group_lot_on_delivery_slip',
    'stock.group_stock_sign_delivery',
)
# Reviewed native capability flags, not security roles or external integrations.
# The same profile is used by the explicit offline demo extension. Existing
# customers are never silently reconfigured by an ordinary upgrade.
FEATURE_PURPOSES = {
    'uom.group_uom': 'Purchase, stock and consume quantities in explicit compatible units.',
    'product.group_product_variant': 'Distinguish window sizes, finishes and other product variants.',
    'product.group_product_pricelist': 'Show customer-specific price policies on quotations.',
    'sale.group_warning_sale': 'Display customer/product cautions before sales confirmation.',
    'purchase.group_warning_purchase': 'Display supplier/product cautions before purchase confirmation.',
    'stock.group_stock_multi_locations': 'Trace stores, quarantine and site storage locations.',
    'stock.group_adv_location': 'Support reviewed receipt, quality and delivery routes.',
    'stock.group_lot_on_delivery_slip': 'Retain lot/serial identification on delivery paperwork.',
    'stock.group_stock_sign_delivery': 'Capture delivery acknowledgement when used by the operator.',
}
COMPANY_SETTINGS = {
    'quotation_validity_days': 30,
    'display_product_images_on_so': True,
    'show_sol_numbers': True,
}
# Infrastructure users/companies, countries, currencies, roles, sequences, workflow
# and report templates are required reference data, not fictitious business facts.
EMPTY_BUSINESS_MODELS = (
    'rating.rating', 'gamification.goal', 'crm.lead', 'sale.order', 'purchase.order', 'account.move', 'account.payment',
    'project.project', 'project.task', 'hr.employee', 'hr.leave', 'hr.attendance',
    'hr.expense', 'account.analytic.line', 'stock.quant', 'stock.move', 'stock.lot', 'maintenance.equipment', 'fleet.vehicle',
    'jakh.estimate', 'jakh.project.contract', 'jakh.wbs', 'jakh.payment.certificate',
    'jakh.assurance.case', 'jakh.document', 'jakh.cost.snapshot', 'jakh.project.control.entry',
    'jakh.material.plan', 'jakh.material.plan.allocation', 'jakh.material.batch.release',
    'jakh.material.installation', 'jakh.material.installation.decision',
    'jakh.supplier.submission', 'jakh.supplier.submission.line', 'jakh.supplier.remittance',
    'jakh.project.party', 'jakh.project.party.member', 'jakh.client.response',
    'jakh.data.import.job', 'jakh.training.course', 'jakh.training.assignment',
    'survey.survey', 'survey.user_input', 'maintenance.request', 'stock.picking',
)
DEMO_PARAMETERS = (
    'jakh_branding.demonstration_database', 'jakh_branding.demo_accounts',
    'jakh.demo_access_key_sha256', 'jakh.sales_demo.manifest',
    'jakh.sales_demo.showcase.v1',
    'jakh.sales_demo.feature_profile.v2', 'jakh.sales_demo.readiness.v2',
    'jakh.sales_demo.portal_walkthrough.v1', 'jakh.sales_demo.presentation_examples.v1',
    'jakh.sales_demo.supporting_examples.v1', 'jakh.sales_demo.finance_examples.v1', 'jakh.sales_demo.operational_examples.v1', 'jakh.sales_demo.review_examples.v1',
)


def require_empty_customer(env):
    owner = env.ref('base.user_admin')
    if owner.login != 'admin':
        raise ValueError('Customer product setup is fresh-enrollment only')
    for key in DEMO_PARAMETERS:
        if env['ir.config_parameter'].sudo().get_str(key) not in (None, False, '', 'False', 'false', '0'):
            raise ValueError('Demo configuration is not a customer provisioning source')
    companies = env['res.company'].sudo().search([])
    internal = companies.mapped('internal_project_id')
    # Native HR/timesheets creates a technical internal project and setup tasks
    # even with --without-demo. Keep those exact unbooked setup references; they
    # are not sample construction projects and must not be deleted to fake emptiness.
    reference_tasks = internal.with_context(active_test=False).task_ids.filtered(
        lambda task: task.name in ('Training', 'Meeting', 'Time Off')
        and not task.effective_hours and not task.allocated_hours)
    welcome = env['project.task'].sudo().with_context(active_test=False).search([
        ('project_id','=',False), ('name','=','Welcome Administrator!'),
        ('create_uid','=',env.ref('base.user_root').id), ('user_ids','in',[owner.id])])
    if len(welcome) > 1 or any(task.effective_hours or task.allocated_hours for task in welcome):
        raise ValueError('Unexpected records in native onboarding setup')
    reference_tasks |= welcome
    for model in EMPTY_BUSINESS_MODELS:
        if model not in env.registry.models:
            raise ValueError('Required customer feature is absent: ' + model)
        domain = [('id','not in',internal.ids)] if model == 'project.project' else (
            [('id','not in',reference_tasks.ids)] if model == 'project.task' else [])
        if env[model].sudo().with_context(active_test=False).search_count(domain):
            raise ValueError('Customer initialization contains business/sample records: ' + model)
    if env['res.users'].sudo().with_context(active_test=False).search_count([('jakh_demo_lead','=',True)]):
        raise ValueError('Demo visitor accounts cannot enter customer enrollment')


def verify_release_inventory(env, runtime):
    """Use the selected verified image; never an independent smaller customer list."""
    runtime = Path(runtime)
    from build_framework_fork import verify_runtime
    manifest, _ = verify_runtime(runtime)
    expected = set(manifest['includedModules'])
    if not set(REQUIRED_ADDONS).issubset(expected):
        raise ValueError('Customer image omits a shared JAKH product addon')
    actual = set(env['ir.module.module'].sudo().search([('state','=','installed')]).mapped('name'))
    if actual != expected:
        raise ValueError('Customer installed-module inventory differs from the selected product image')
    manifests = sorted((runtime/'addons').glob('jakh_*/__manifest__.py'))
    if not set(REQUIRED_ADDONS).issubset(path.parent.name for path in manifests):
        raise ValueError('Customer image is missing maintained addon manifests')
    for path in manifests:
        spec = ast.literal_eval(path.read_text())
        module = env['ir.module.module'].sudo().search([('name','=',path.parent.name)])
        if module.installed_version != spec['version']:
            raise ValueError('Customer addon version differs from its selected product image')
    return {'modules':len(expected),'runtime_manifest_sha256':hashlib.sha256(
        (runtime/'runtime-manifest.json').read_bytes()).hexdigest()}


def apply_fresh_product_defaults(env, *, runtime):
    require_empty_customer(env)
    inventory = verify_release_inventory(env, runtime)
    internal = env.ref('base.group_user').sudo()
    for xmlid in FEATURE_GROUPS:
        feature = env.ref(xmlid)
        if feature not in internal.all_implied_ids:
            internal._apply_group(feature.sudo())
    for company in env['res.company'].sudo().search([]):
        for name, value in COMPANY_SETTINGS.items():
            if name not in company._fields:
                raise ValueError('Required product setting is absent: ' + name)
            company.write({name:value})
    require_empty_customer(env)
    return inventory
