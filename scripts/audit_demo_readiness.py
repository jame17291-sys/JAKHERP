"""Read-only demo presentation coverage, using real menu domains and rights.

Outputs technical menu/model identities and counts, never business values,
credentials or attachment contents. Does not generate reports or run actions.
"""
import json
from lxml import etree
from odoo import api, fields
from odoo.fields import Domain
from odoo.tools.safe_eval import safe_eval, time, datetime, dateutil


def evaluate(expression, env, context):
    return safe_eval(expression or '[]', {
        **context,
        'uid': env.uid, 'user': env.user, 'context': context,
        'active_id': False, 'active_ids': [], 'time': time,
        'datetime': datetime, 'timedelta': datetime.timedelta,
        'relativedelta': dateutil.relativedelta.relativedelta,
        'context_today': lambda: fields.Date.context_today(env.user),
    })


def filter_groups(arch):
    """Native adjacent filter toggles combine with OR; separators start AND groups."""
    groups = {}
    next_group = 0
    for parent in arch.iter():
        current = None
        for child in parent:
            if child.tag != 'filter':
                current = None
                continue
            if current is None:
                next_group += 1
                current = next_group
            if child.get('name'):
                groups[child.get('name')] = current
    return groups


def audit(env):
    env.cr.execute('SET TRANSACTION READ ONLY')
    owner = env.ref('base.user_admin')
    params = env['ir.config_parameter'].sudo()
    if not params.get_bool('jakh_branding.demonstration_database'):
        raise ValueError('Existing marked demo required; no customer initialization')
    manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
    if manifest.get('scenario') != 'jakh-sales-demo-v3' or not manifest.get('company_id'):
        raise ValueError('Retained sales-demo provenance required')
    scoped = api.Environment(env.cr, owner.id, {
        'allowed_company_ids': [manifest['company_id']], 'lang': 'en_US',
        'tracking_disable': True, 'mail_create_nosubscribe': True,
    })
    menus = scoped['ir.ui.menu'].browse(sorted(scoped['ir.ui.menu']._visible_menu_ids()))
    external_ids = menus.get_external_id()
    rows = []
    for menu in menus:
        action = menu.action
        if not action or action.type != 'ir.actions.act_window' or action.res_model not in scoped:
            continue
        model = scoped[action.res_model]
        row = {'menu': external_ids.get(menu.id) or 'native-menu:%s' % menu.id,
               'model': action.res_model, 'transient': model._transient}
        if model._abstract:
            rows.append(dict(row, presentation='nonrecord_page'))
            continue
        if model._transient or action.res_model == 'res.config.settings':
            rows.append(dict(row, presentation='configuration_or_wizard'))
            continue
        try:
            with env.cr.savepoint():
                context = dict(scoped.context)
                context.update(evaluate(action.context or '{}', scoped, context))
                context['allowed_company_ids'] = [manifest['company_id']]
                target = model.with_context(context)
                domain = evaluate(action.domain, scoped, context)
                if 'company_id' in target._fields:
                    domain += [('company_id', 'in', [False, manifest['company_id']])]
                row['action_records'] = target.search_count(domain)
                filtered = list(domain)
                unresolved = []
                defaults = {key[15:]: value for key, value in context.items()
                            if key.startswith('search_default_') and value}
                arch = etree.fromstring(target.get_view(
                    view_id=action.search_view_id.id or None, view_type='search')['arch']) if defaults else None
                filters = {node.get('name'): node for node in arch.iter('filter')} if arch is not None else {}
                groups = filter_groups(arch) if arch is not None else {}
                toggled = {}
                for name, value in defaults.items():
                    if name in filters:
                        node = filters[name]
                        if node.get('domain'):
                            toggled.setdefault(groups[name], []).append(evaluate(node.get('domain'), scoped, context))
                        elif node.get('date'):
                            unresolved.append(name)
                        elif not node.get('context'):
                            unresolved.append(name)
                    elif name in target._fields and not isinstance(value, bool):
                        filtered.append((name, 'in' if isinstance(value, list) else '=', value))
                    else:
                        unresolved.append(name)
                for domains in toggled.values():
                    filtered += list(Domain.OR(domains))
                row['default_filter_records'] = target.search_count(filtered)
                row['unresolved_defaults'] = sorted(unresolved)
                row['presentation'] = 'empty' if not row['default_filter_records'] else 'populated'
        except Exception as error:
            row.update(presentation='needs_review', error_type=type(error).__name__)
        rows.append(row)
    settings = scoped['res.config.settings']
    groups = scoped.ref('base.group_user').all_implied_ids
    feature_rows = []
    for name, field in sorted(settings._fields.items()):
        xmlid = getattr(field, 'implied_group', None)
        if name.startswith('group_') and xmlid:
            group = scoped.ref(xmlid, raise_if_not_found=False)
            feature_rows.append({'field': name, 'group': xmlid,
                                 'enabled_for_internal_users': bool(group and group in groups)})
    return {'stage': 'demo-presentation-readiness', 'menus': rows, 'feature_flags': feature_rows,
            'counts': {kind: sum(row['presentation'] == kind for row in rows)
                       for kind in ('populated', 'empty', 'needs_review', 'configuration_or_wizard', 'nonrecord_page')},
            'business_values_printed': False, 'changes_performed': False,
            'default_date_filters_require_browser_confirmation': True}


if __name__ == '__main__':
    print('DEMO_READINESS_JSON:' + json.dumps(audit(env), sort_keys=True))
    env.cr.rollback()
