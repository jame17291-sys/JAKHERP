"""Shared product capabilities and a read-only comparison for customer copies.

Only explicit fresh owner enrollment applies defaults. Upgrades can compare
settings on a restored customer copy. Demo fixtures and customer approval
policies are managed separately.
"""
import ast
import hashlib
from pathlib import Path

REQUIRED_ADDONS = ('jakh_ai', 'jakh_assistant', 'jakh_assurance', 'jakh_branding', 'jakh_core', 'jakh_designer',
    'jakh_einvoice', 'jakh_estimate', 'jakh_health', 'jakh_manufacturing', 'jakh_mcp', 'jakh_meeting', 'jakh_migration', 'jakh_operations',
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
# Match the reviewed R44 settings phase and the native settings definitions.
R44_GROUP_SETTINGS = {
    'group_analytic_accounting': ('analytic.group_analytic_accounting', ('base.group_user',)),
    'group_stock_production_lot': ('stock.group_production_lot', ('base.group_user', 'base.group_portal')),
    'group_lot_on_delivery_slip': ('stock.group_lot_on_delivery_slip', ('base.group_user', 'base.group_portal')),
    'group_stock_tracking_owner': ('stock.group_tracking_owner', ('base.group_user',)),
    'group_lot_on_invoice': ('stock_account.group_lot_on_invoice', ('base.group_user',)),
    'group_use_lead': ('crm.group_use_lead', ('base.group_user',)),
    'group_use_recurring_revenues': ('crm.group_use_recurring_revenues', ('base.group_user',)),
}
MTO_ROUTE = 'stock.route_warehouse0_mto'
PROFILE_COMPANY_SETTINGS = {
    **COMPANY_SETTINGS,
    'restrictive_audit_trail': True,
    'jakh_ai_enabled': True,
    # Each certificate approval stage by a different person (finding 6, 18 December 2026 demo test).
    'jakh_certificate_independent_default': True,
    'jakh_variation_cost_required': True,
    # Project purchases are charged to a project's WBS; company stock goes through the company-purchase route (finding 15).
    'jakh_require_wbs_on_purchases': True,
    # Who decides (jakh_core/models/duties.py). The limit for stock counts and the director's payroll approval start off.
    'jakh_owner_named_only': True,
    'jakh_reviewer_can_approve': True,
    'jakh_action_owner_replies': True,
    'jakh_recall_raiser_decides': True,
}
# UAE chart tax names as the user reads them (finding 34, 18 December 2026 demo test): "5% DU" becomes "VAT 5% (Dubai)".
# The emirate stays in the name because the VAT return reports sales by emirate. Only the template name is replaced,
# so a name a customer changed is kept.
UAE_TAX_NAMES = {
    'uae_sale_tax_5_dubai': ('5% DU', 'VAT 5% (Dubai)'),
    'uae_sale_tax_5_abu_dhabi': ('5% AZ', 'VAT 5% (Abu Dhabi)'),
    'uae_sale_tax_5_sharjah': ('5% SH', 'VAT 5% (Sharjah)'),
    'uae_sale_tax_5_ajman': ('5% AJ', 'VAT 5% (Ajman)'),
    'uae_sale_tax_5_umm_al_quwain': ('5% UQ', 'VAT 5% (Umm Al Quwain)'),
    'uae_sale_tax_5_ras_al_khaima': ('5% RK', 'VAT 5% (Ras Al Khaimah)'),
    'uae_sale_tax_5_fujairah': ('5% FU', 'VAT 5% (Fujairah)'),
    'uae_purchase_tax_5': ('5%', 'VAT 5% (purchases)'),
}


def rename_uae_taxes(env):
    """Give the UAE chart's taxes readable names in every company that has them. Returns how many were renamed."""
    renamed = 0
    for company in env['res.company'].sudo().search([]):
        for key, (template_name, name) in UAE_TAX_NAMES.items():
            tax = env.ref('account.%s_%s' % (company.id, key), raise_if_not_found=False)
            if tax and tax._name == 'account.tax' and tax.with_context(lang='en_US').name == template_name:
                tax.with_context(lang='en_US').write({'name': name})
                renamed += 1
    return renamed


# Every new customer starts with one rule: goods are checked before they enter the store. It names no limit; the customer's
# quality manager adds the points and limits of its own products, or switches this one off.
RECEIVING_CHECK = ('All goods received', 'كل البضاعة المستلمة')
RECEIVING_QUESTIONS = (
    ('The goods match the order and the delivery note', 'البضاعة مطابقة للأمر ولإذن التسليم'),
    ('No visible damage', 'لا يوجد تلف ظاهر'),
)


def add_receiving_check(env):
    """Give each company that has no control point the general check at receiving. Returns how many were added."""
    Point = env['jakh.quality.point'].sudo().with_context(active_test=False, lang='en_US')
    arabic = [code for code, _name in env['res.lang'].get_installed() if code.startswith('ar')]
    added = 0
    for company in env['res.company'].sudo().search([]):
        if Point.search_count([('company_id', '=', company.id)]):
            continue
        point = Point.create({'name': RECEIVING_CHECK[0], 'stage': 'receipt', 'sequence': 90, 'company_id': company.id,
                              'line_ids': [(0, 0, {'name': question, 'kind': 'yes_no'}) for question, _translation in RECEIVING_QUESTIONS]})
        for code in arabic:
            point.with_context(lang=code).name = RECEIVING_CHECK[1]
            for line, (_question, translation) in zip(point.line_ids, RECEIVING_QUESTIONS, strict=True):
                line.with_context(lang=code).name = translation
        added += 1
    return added


AI_ENABLED = 'jakh_ai.enabled'
AI_PROVIDER = 'jakh_ai.provider'
AI_DESIGNATIONS = 'jakh_ai.designations'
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
    # Quality, project stock and the workshop (29 December 2026).
    'jakh.quality.gauge', 'jakh.quality.check', 'jakh.quality.rejection', 'jakh.quality.recovery', 'jakh.project.stock.release',
    'mrp.production', 'mrp.bom', 'mrp.workcenter', 'jakh.fabrication.release', 'jakh.fabrication.concession', 'jakh.fabrication.scrap',
    'jakh.fabrication.rework', 'jakh.fabrication.reversal', 'jakh.fabrication.notice', 'jakh.fabrication.custody', 'jakh.fabrication.waste',
    'jakh.fabrication.loss', 'jakh.fabrication.adjustment', 'jakh.fabrication.stoppage', 'jakh.fabrication.tool',
    'jakh.fabrication.tool.service', 'jakh.fabrication.cutting', 'jakh.curing', 'jakh.curing.plan',
    # People, pay, letters and control (30 December 2026).
    'jakh.payroll', 'jakh.payroll.provision', 'jakh.wps.company', 'jakh.wps.exclusion', 'jakh.final.settlement', 'jakh.camp',
    'jakh.transport.route', 'jakh.health.insurance', 'jakh.document.renewal', 'jakh.employee.review', 'jakh.midday.flag',
    'jakh.emiratisation.year', 'jakh.workforce.localization', 'hr.applicant', 'jakh.project.correspondence', 'jakh.correspondence.policy',
    'jakh.assistant.notice.clause', 'jakh.report.inbox', 'jakh.health.run', 'jakh.health.acceptance',
)
DEMO_PARAMETERS = (
    'jakh_branding.demonstration_database', 'jakh_branding.demo_accounts',
    'jakh.demo_access_key_sha256', 'jakh.sales_demo.manifest',
    'jakh.sales_demo.showcase.v1',
    'jakh.sales_demo.feature_profile.v2', 'jakh.sales_demo.readiness.v2',
    'jakh.sales_demo.portal_walkthrough.v1', 'jakh.sales_demo.presentation_examples.v1',
    'jakh.sales_demo.supporting_examples.v1', 'jakh.sales_demo.finance_examples.v1', 'jakh.sales_demo.operational_examples.v1', 'jakh.sales_demo.review_examples.v1',
    'jakh.sales_demo.workshop.v1', 'jakh.sales_demo.people_contracts.v1', 'jakh.sales_demo.order_closing.v1',
    'jakh.sales_demo.planning.v1', 'jakh.sales_demo.corrections.v1',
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
    """Use the selected verified image; never an independent smaller customer list. The image holds every country's
    localisation, and a customer system (deploy/release/tenant.py) installs its own country's only."""
    runtime = Path(runtime)
    from build_framework_fork import verify_runtime
    manifest, _ = verify_runtime(runtime)
    expected = set(manifest['includedModules'])
    if not set(REQUIRED_ADDONS).issubset(expected):
        raise ValueError('Customer image omits a shared JAKH product addon')
    actual = set(env['ir.module.module'].sudo().search([('state','=','installed')]).mapped('name'))
    if actual - expected or any(not name.startswith('l10n_') for name in expected - actual):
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


def profile_groups(env):
    internal = env.ref('base.group_user').sudo()
    r44_features = {definition[0] for definition in R44_GROUP_SETTINGS.values()}
    groups = {
        xmlid: (internal, env.ref(xmlid).sudo())
        for xmlid in FEATURE_GROUPS if xmlid not in r44_features
    }
    settings = env['res.config.settings']._get_classified_fields(list(R44_GROUP_SETTINGS))['group']
    for name, targets, feature in settings:
        feature_xmlid, target_xmlids = R44_GROUP_SETTINGS[name]
        if feature.get_external_id().get(feature.id) != feature_xmlid or set(targets.get_external_id().values()) != set(target_xmlids):
            raise ValueError('Unexpected product setting definition: ' + name)
        groups[feature_xmlid] = (targets.sudo(), feature.sudo())
    if not r44_features <= groups.keys():
        raise ValueError('Required product settings are absent')
    return groups


def crm_teams_missing_leads(env):
    teams = env['crm.team'].sudo()
    return teams.search([('use_opportunities', '=', True), ('use_leads', '=', False)])


def product_profile_status(env):
    """Compare the selected release defaults without writing customer settings.

    Only configuration flags, purchase approval settings, and company IDs are
    included. CRM records, company names and provider credentials are excluded.
    """
    store = env['ir.config_parameter'].sudo()
    return {
        'profile': 'r44-shared-v1',
        'feature_groups': {
            xmlid: {
                target.get_external_id()[target.id]: feature in target.all_implied_ids
                for target in targets
            }
            for xmlid, (targets, feature) in sorted(profile_groups(env).items())
        },
        'replenish_on_order': env.ref(MTO_ROUTE).sudo().active,
        'crm_teams_missing_leads': len(crm_teams_missing_leads(env)),
        'ai_review_enabled': store.get_bool(AI_ENABLED),
        'ai_checks_only_provider': (store.get_str(AI_PROVIDER) or 'off') == 'off',
        'ai_restricted_to_selected_designations': bool(store.get_str(AI_DESIGNATIONS)),
        'companies': {
            str(company.id): {
                'settings_match': {
                    name: company[name] == expected for name, expected in PROFILE_COMPANY_SETTINGS.items()
                },
                'purchase_approval': {
                    'mode': company.po_double_validation,
                    'minimum': company.po_double_validation_amount,
                    'currency': company.currency_id.name,
                },
            }
            for company in env['res.company'].sudo().search([], order='id')
        },
    }


def apply_fresh_product_defaults(env, *, runtime):
    require_empty_customer(env)
    inventory = verify_release_inventory(env, runtime)
    groups = profile_groups(env)
    store = env['ir.config_parameter'].sudo()
    if (store.get_str(AI_PROVIDER) or 'off') != 'off' or store.get_str(AI_DESIGNATIONS):
        raise ValueError('Inspect preconfigured AI settings before applying fresh product defaults')
    with env.cr.savepoint():
        for targets, feature in groups.values():
            targets._apply_group(feature)
        route = env.ref(MTO_ROUTE).sudo().with_context(active_test=False)
        if not route.active:
            route.write({'active': True})
        teams = crm_teams_missing_leads(env)
        if teams:
            teams.write({'use_leads': True})  # crm.team also updates alias defaults
        for company in env['res.company'].sudo().search([]):
            values = {name: value for name, value in PROFILE_COMPANY_SETTINGS.items() if company[name] != value}
            if values:
                company.write(values)
        rename_uae_taxes(env)
        add_receiving_check(env)
        if not store.get_bool(AI_ENABLED):
            store.set_bool(AI_ENABLED, True)
            env['jakh.audit.event']._append(env.company, 'ai.switched_on', env['ir.model']._get('jakh.ai.review'), {})
        require_empty_customer(env)
    return inventory


def main():
    """Report on an already-restored, isolated customer database."""
    import argparse
    import json

    from runtime_config import identifier

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--database', required=True)
    args = parser.parse_args()
    identifier(args.database)

    import odoo
    from odoo import api
    from odoo.modules.registry import Registry
    odoo.tools.config.parse_config(['-c', str(args.config), '-d', args.database, '--no-http'], setup_logging=True)
    with Registry(args.database).cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        env = api.Environment(cursor, odoo.SUPERUSER_ID, {})
        result = product_profile_status(env)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
