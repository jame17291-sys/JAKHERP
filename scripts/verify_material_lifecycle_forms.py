"""Rollback-only material lifecycle acceptance on an upgraded retained copy.

Compiles actual native views and checks exact role-scoped menu identities. It does
not seed studies, approve documents, alter budgets or execute workflow buttons.
"""
from lxml import etree
from jakh_erp import api

MODELS = ('jakh.material.plan', 'jakh.material.plan.allocation', 'jakh.material.batch.release',
          'jakh.material.installation', 'jakh.material.installation.decision')
MENU_POLICY = {
    'jakh_operations.menu_material_plans': ('jakh_operations.action_material_plans',
        ('group_manager','group_project_manager','group_procurement','group_quality','group_technical','group_finance')),
    'jakh_operations.menu_material_installations': ('jakh_operations.action_material_installations',
        ('group_manager','group_project_manager','group_quality','group_technical')),
}


def verify_material(env):
    owner = env.ref('base.user_admin')
    scoped = api.Environment(env.cr, owner.id, {'allowed_company_ids': owner.company_ids.ids,
        'lang': 'en_US', 'tracking_disable': True, 'mail_create_nosubscribe': True})
    assert env['ir.module.module'].search([('name','=','jakh_operations')]).installed_version == '20.0.6.24.0'
    for model in MODELS:
        assert model in env.registry.models
        # This additive release never fabricates operational evidence or demo approvals.
        assert not env[model].sudo().search_count([]), 'New material records must remain empty during this release'
        for lang in ('en_US','ar_001'):
            scoped[model].with_context(lang=lang).get_view(view_type='form')
    for lang in ('en_US','ar_001'):
        for xmlid, policy in MENU_POLICY.items():
            action = env.ref(policy[0])
            assert action.type == 'ir.actions.act_window' and action.views
            target = scoped[action.res_model].with_context(lang=lang)
            for view_id, kind in action.views:
                target.get_view(view_id=view_id or None, view_type=kind)
        plan = etree.fromstring(scoped['jakh.material.plan'].with_context(lang=lang).get_view(view_type='form')['arch'])
        assert len(plan.xpath('//div[contains(@class,"jakh-material-summary-card")]')) == 4
        assert len(plan.xpath('//notebook/page')) == 4
        install = etree.fromstring(scoped['jakh.material.installation'].with_context(lang=lang).get_view(view_type='form')['arch'])
        assert install.xpath('//div[contains(@class,"alert-danger")][@invisible="state != \'rejected\'"]')
        assert install.xpath('//div[contains(@class,"alert-danger")][@invisible="not loss_review_pending"]')
    people = env['res.users'].sudo().search([('active','=',True),('share','=',False)])
    for xmlid, (action_id, roles) in MENU_POLICY.items():
        menu = env.ref(xmlid)
        assert menu.parent_id == env.ref('jakh_core.menu_area_stores') and menu.active
        assert menu.action == env.ref(action_id)
        groups = env['res.groups'].browse([env.ref('jakh_core.' + name).id for name in roles])
        assert set(menu.group_ids.ids) == set(groups.ids)
        for person in people:
            user = api.Environment(env.cr, person.id, {'allowed_company_ids':person.company_ids.ids,'lang':'en_US'})
            visible = menu.id in user['ir.ui.menu']._visible_menu_ids()
            if visible:
                assert any(user.user.has_group('jakh_core.' + name) for name in roles)
                assert user[menu.action.res_model].has_access('read')
    style = __import__('pathlib').Path('/opt/jakh-runtime/addons/jakh_branding/static/src/interior.scss').read_text()
    assert 'overflow-wrap' in style and 'white-space: normal' in style
    return {'new_models_compiled_bilingually':len(MODELS), 'role_scoped_new_menu_actions':len(MENU_POLICY),
        'internal_users_checked':len(people),'material_records_seeded':False,'budget_or_stock_writes':False,
        'quantity_cards_and_exception_alerts':True,'visibility_fix_included':True,'browser_acceptance_completed':False}


if __name__ == '__main__':
    material_result = verify_material(env)
    env.cr.rollback()
