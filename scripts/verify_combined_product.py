"""Rollback-only combined product acceptance; never seed live business evidence.

Full supplier/consultant submissions, denial and cross-company attachment tests
belong to marked native synthetic tests. Here existing users exercise read-only
catalogue/native view access using their actual company scope.
"""
from jakh_erp import api
from jakh_erp.exceptions import AccessError

PRODUCT_VERSIONS = {'jakh_core': '20.0.2.29.0', 'jakh_mcp': '20.0.1.1.0',
    'jakh_migration': '20.0.1.2.0', 'jakh_portal': '20.0.3.0.0',
    'jakh_operations': '20.0.6.24.0', 'jakh_branding': '20.0.1.17.0'}
NEW_MODELS = ('jakh.data.import.job', 'jakh.supplier.submission',
              'jakh.supplier.submission.line', 'jakh.supplier.remittance')
MENU_POLICIES = {
    'jakh_core.menu_data_centre': ('jakh_core.action_data_centre', ('base.group_user',)),
    'jakh_portal.supplier_submission_menu': ('jakh_portal.supplier_submission_action',
        ('jakh_core.group_manager', 'jakh_core.group_procurement', 'jakh_core.group_financial')),
    'jakh_portal.supplier_remittance_menu': ('jakh_portal.supplier_remittance_action',
        ('jakh_core.group_manager', 'jakh_core.group_financial')),
}


def verify_combined(env, require_empty=True):
    for name, version in PRODUCT_VERSIONS.items():
        assert env['ir.module.module'].sudo().search([('name', '=', name)]).installed_version == version, name
    for name in NEW_MODELS:
        assert name in env.registry.models, name
        if require_empty:
            assert not env[name].sudo().search_count([]), 'New operational records must not be fabricated'
    users = env['res.users'].sudo().search([('active', '=', True), ('share', '=', False)])
    for xmlid, (action_id, group_names) in MENU_POLICIES.items():
        menu = env.ref(xmlid)
        assert menu.active and menu.action == env.ref(action_id)
        assert set(menu.group_ids.ids) == {env.ref(name).id for name in group_names}
    landing = env.ref('jakh_portal.menu_area_contract_administration')
    landing_action = env.ref('jakh_portal.action_area_contract_administration')
    assert landing.active and not landing.parent_id and landing.action == landing_action
    assert landing_action.tag == 'jakh_area'
    assert landing_action.params == {'menu_xmlid': 'jakh_portal.menu_area_contract_administration'}
    for xmlid in ('jakh_portal.supplier_submission_menu', 'jakh_portal.supplier_remittance_menu'):
        assert env.ref(xmlid).parent_id == landing
    catalogues = 0
    for person in users:
        scoped = api.Environment(env.cr, person.id, {'allowed_company_ids': person.company_ids.ids,
            'tracking_disable': True, 'mail_create_nosubscribe': True, 'lang': 'en_US'})
        visible = scoped['ir.ui.menu']._visible_menu_ids()
        for xmlid, (action_id, group_names) in MENU_POLICIES.items():
            if env.ref(xmlid).id in visible:
                assert any(scoped.user.has_group(name) for name in group_names)
                action = env.ref(action_id)
                if action.type == 'ir.actions.act_window':
                    assert scoped[action.res_model].has_access('read')
        for lang in ('en_US', 'ar_001'):
            entries = scoped['jakh.data.centre'].with_context(lang=lang).catalogue()['entries']
            assert len(entries) == len({(row['engine'], row['key']) for row in entries})
            for row in entries:
                assert all(scoped[name].has_access('read') for name in row['models']), 'Catalogue advertises an unreadable model'
                if row['can_import'] and row['engine'] == 'module':
                    assert all(scoped[name].has_access('create') for name in row['models'])
            catalogues += 1
    admin = env.ref('base.user_admin')
    owner = api.Environment(env.cr, admin.id, {'allowed_company_ids': admin.company_ids.ids})
    for lang in ('en_US', 'ar_001'):
        for name in NEW_MODELS:
            if owner[name].has_access('read'):
                owner[name].with_context(lang=lang).get_view(view_type='form')
    for person in env['res.users'].sudo().search([('active', '=', True), ('share', '=', True)]):
        scoped = api.Environment(env.cr, person.id, {'allowed_company_ids': person.company_ids.ids})
        try:
            scoped['jakh.data.centre'].catalogue()
        except AccessError:
            pass
        else:
            raise AssertionError('External account must not access implementation catalogue')
    assert env.ref('jakh_core.action_data_centre').tag == 'jakh_data_centre'
    return {'versions_verified': len(PRODUCT_VERSIONS), 'existing_user_bilingual_catalogues': catalogues,
        'new_operational_models_compiled': len(NEW_MODELS), 'new_menu_policies_checked': len(MENU_POLICIES),
        'external_implementation_access_denied': True, 'business_records_seeded': False,
        'conditional_supplier_section_verified': True,
        'automatic_external_grants': False, 'business_writes_tested': False,
        'browser_acceptance_completed': False}


if __name__ == '__main__':
    combined_result = verify_combined(env)
    env.cr.rollback()
