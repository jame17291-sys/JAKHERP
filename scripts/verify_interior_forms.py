"""Native rollback-only interior acceptance; executed in the isolated release CLI.

Never executes arbitrary menu/server actions: many create, approve or post records.
Inventory distinguishes compiled views from browser and transaction acceptance.
"""
import json
from lxml import etree
from jakh_erp import api
from jakh_erp.addons.base.models.assetsbundle import AssetsBundle


def verify(env):
    # Use the exact native asset pipeline: an absent executable can otherwise
    # silently return LTR CSS under a .rtl asset URL.
    rtl = AssetsBundle.run_rtlcss(None, '.jakh-rtl-probe { direction: ltr; margin-left: 7px; }')
    assert 'direction: rtl' in rtl and 'margin-right: 7px' in rtl, 'Native RTL conversion must work before publication'
    owner = env.ref('base.user_admin')
    scoped = api.Environment(env.cr, owner.id, {
        'allowed_company_ids': owner.company_ids.ids, 'lang': 'en_US',
        'tracking_disable': True, 'mail_create_nosubscribe': True,
    })
    views = []
    models = set()
    targets = {
        'project.project': 'project.edit_project',
        'crm.lead': 'crm.crm_lead_view_form',
        'jakh.estimate': 'jakh_estimate.view_estimate_form',
        'jakh.project.contract': 'jakh_operations.contract_form',
        'jakh.purchase.request': 'jakh_operations.request_form',
        'sale.order': 'sale.view_order_form',
        'account.move': 'account.view_move_form',
        'jakh.wbs': 'jakh_core.view_wbs_form',
        'jakh.construction.report': 'jakh_operations.construction_report_form',
    }
    for lang in ('en_US', 'ar_001'):
        for model, xmlid in targets.items():
            arch = scoped[model].with_context(lang=lang).get_view(
                view_id=env.ref(xmlid).id, view_type='form')['arch']
            doc = etree.fromstring(arch)
            assert 'jakh-interior-form' in doc.get('class', ''), (model, 'missing layout')
            if model == 'project.project':
                assert doc.xpath('//notebook/page[1]')[0].get('name') == 'jakh_overview'
                if scoped.user.has_group('jakh_core.group_manager'):
                    assert doc.xpath('//page[@name="jakh_project_setup"]//button[@name="action_jakh_prepare_cost_centre"]'), 'Project setup controls must move with their permissions'
            elif model == 'jakh.project.contract':
                assert doc.xpath('//page[@name="jakh_approval_policy"]//field[@name="certificate_independent_review"]')
            elif model == 'jakh.estimate':
                if scoped.user.has_group('jakh_core.group_financial'):
                    assert doc.xpath('//page[@name="jakh_pricing_setup"]//field[@name="profit_percent"]')
                    assert doc.xpath('//group[contains(@class,"jakh-work-summary")]/field[@name="sell_amount"]')
            elif model == 'account.move':
                if scoped.user.has_group('account.group_account_invoice'):
                    assert doc.xpath('//details[contains(@class,"jakh-corrections")]//button[@name="action_reverse"]')
                    assert doc.xpath('//details[contains(@class,"jakh-corrections")]//button[@name="button_draft"]')
                    assert doc.xpath('//details[contains(@class,"jakh-corrections")]//button[@name="action_debit_note"]')
            views.append((model, lang))
        # All accessible JAKH forms, not just the redesigned screens.
        for model in sorted(env.registry.models):
            target = scoped[model]
            if model.startswith('jakh.') and not target._abstract and target.has_access('read'):
                target.with_context(lang=lang).get_view(view_type='form')
                models.add(model)
    # Compile every visible native window action at its specified views. Do not invoke server actions.
    menus = scoped['ir.ui.menu'].search([])
    visible = scoped['ir.ui.menu']._visible_menu_ids()
    action_checks, skipped_actions = set(), set()
    for menu in menus.filtered(lambda item: item.id in visible):
        action = menu.action
        if not action:
            continue
        if action._name != 'ir.actions.act_window':
            skipped_actions.add((action._name, action.id))
            continue
        if action.id in action_checks:
            continue
        target = scoped[action.res_model]
        if not target.has_access('read'):
            continue
        for view_id, kind in action.views:
            for lang in ('en_US', 'ar_001'):
                target.with_context(lang=lang).get_view(view_id=view_id or None, view_type=kind)
        action_checks.add(action.id)
    return {
        'interior_forms_compiled': len(views), 'native_jakh_models_compiled_bilingually': len(models),
        'visible_window_actions_compiled_bilingually': len(action_checks),
        'client_and_server_actions_inventoried_not_executed': len(skipped_actions),
        'controls_and_modifiers_retained': True, 'native_rtl_asset_transform_verified': True, 'business_writes_tested': False,
        'browser_acceptance_completed': False,
    }


if __name__ == '__main__':
    result = verify(env)
    env.cr.rollback()
    print('INTERIOR_REVIEW_JSON:' + json.dumps(result, sort_keys=True))
