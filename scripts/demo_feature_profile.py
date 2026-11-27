"""Explicit offline demo capability profile; never an upgrade/customer seed hook.

Requires retained sales-demo provenance, the normal platform owner, exactly the
demo company and no other database clients. Caller owns checkpoint and commit.
No provider credentials, outgoing notifications or business records are created.
"""
import json

from odoo.exceptions import AccessError, UserError
from customer_product import FEATURE_GROUPS, COMPANY_SETTINGS
from complete_demo_showcase import protected_access_matrix, financial_hashes
from seed_connected_demo import require_exclusive_database

KEY = 'jakh.sales_demo.feature_profile.v2'


def run(env):
    if env.su or not env.user.has_group('jakh_core.group_platform_owner'):
        raise AccessError('Use the normal platform owner for the selected demo company.')
    params = env['ir.config_parameter'].sudo()
    manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
    if (not params.get_bool('jakh_branding.demonstration_database')
            or manifest.get('scenario') != 'jakh-sales-demo-v3'
            or not manifest.get('company_id')
            or env.context.get('allowed_company_ids') != [manifest['company_id']]
            or env.company.id != manifest['company_id']):
        raise UserError('Select only the retained sales-demo company; customer databases are refused.')
    require_exclusive_database(env)
    internal = env.ref('base.group_user').sudo()
    features = {xmlid: env.ref(xmlid) for xmlid in FEATURE_GROUPS}
    if any(name not in env.company._fields for name in COMPANY_SETTINGS):
        raise UserError('Required shared product setting is absent.')
    saved = params.get_str(KEY)
    if saved:
        saved = json.loads(saved)
        if (saved.get('groups') != list(FEATURE_GROUPS)
                or any(group not in internal.all_implied_ids for group in features.values())
                or any(env.company[name] != value for name, value in COMPANY_SETTINGS.items())):
            raise UserError('Saved feature profile differs; inspect before changing configuration.')
        return dict(saved, already_present=True)
    users = env['res.users'].sudo().search([('active', '=', True), ('share', '=', False), ('id', '>', 1)])
    access = protected_access_matrix(env, users)
    financial = financial_hashes(env)
    changes = []
    with env.cr.savepoint():
        for xmlid, feature in features.items():
            if feature not in internal.all_implied_ids:
                internal._apply_group(feature.sudo())
                changes.append(xmlid)
        for name, value in COMPANY_SETTINGS.items():
            if env.company[name] != value:
                env.company.write({name: value})
        if access != protected_access_matrix(env, users) or financial != financial_hashes(env):
            raise UserError('Protected access or existing financial facts changed; profile rolled back.')
        result = {'stage': 'demo-shared-feature-profile', 'groups': list(FEATURE_GROUPS),
                  'enabled': changes, 'protected_access_unchanged': True,
                  'financial_facts_unchanged': True, 'business_records_seeded': False,
                  'external_services_enabled': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    return result
