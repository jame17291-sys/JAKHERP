"""Read-only native checks for fields and buttons consumed by browser views.

This supplements browser and business transaction tests. A valid binding does
not prove that an arbitrary posting/approval button is safe to execute.
"""
import json
from lxml import etree
from jakh_erp import api


def inspect_arch(scoped, node, model, source, checks, failures):
    current = model
    field = scoped[model]._fields.get(node.get('name'))
    if node.tag == 'groupby' or (node.tag == 'field' and any(
            child.tag in ('list', 'form', 'kanban') for child in node)):
        if field and field.type in ('one2many', 'many2many', 'many2one'):
            current = field.comodel_name
    if node.tag == 'field' and node.get('name') and not field:
        failures.append({'model': model, 'missing_field': node.get('name'), 'source': source})
    if node.tag == 'button':
        name, kind = node.get('name'), node.get('type')
        if name and kind in ('object', 'action'):
            if kind == 'object':
                present = callable(getattr(scoped[model], name, None))
            else:
                action = (scoped['ir.actions.actions'].browse(int(name)).exists()
                          if name.isdecimal() else scoped.ref(name, raise_if_not_found=False))
                present = bool(action)
            row = {'model': model, 'type': kind, 'name': name, 'present': present}
            checks.append(row)
            if not present:
                failures.append({**row, 'source': source})
    for child in node:
        inspect_arch(scoped, child, current, source, checks, failures)


def verify(env):
    owner = env.ref('base.user_admin')
    scoped = api.Environment(env.cr, owner.id, {
        'allowed_company_ids': owner.company_ids.ids, 'tracking_disable': True,
        'mail_create_nosubscribe': True,
    })
    menus = scoped['ir.ui.menu'].browse(sorted(scoped['ir.ui.menu']._visible_menu_ids()))
    actions = list({a.id: a for a in menus.mapped('action')
                    if a and a.type == 'ir.actions.act_window'}.values())
    seen, checks, failures = set(), [], []
    for action in actions:
        if not action.res_model or action.res_model not in scoped:
            continue
        target = scoped[action.res_model]
        if not target.has_access('read'):
            continue
        for lang in ('en_US', 'ar_001'):
            # Search views may inherit another model's search. Compilation alone
            # does not detect the client-side Unknown field error.
            for view_id, kind in list(action.views) + [(action.search_view_id.id or False, 'search')]:
                if kind not in ('form', 'list', 'kanban', 'search'):
                    continue
                key = (action.res_model, view_id, kind, lang)
                if key in seen:
                    continue
                seen.add(key)
                source = {'action': action.id, 'view': view_id, 'kind': kind, 'lang': lang}
                arch = target.with_context(lang=lang).get_view(
                    view_id=view_id or None, view_type=kind)['arch']
                inspect_arch(scoped, etree.fromstring(arch), action.res_model, source, checks, failures)
    assert not failures, json.dumps(failures, sort_keys=True)
    settings = scoped['res.config.settings']
    names = ['jakh_ai_provider', 'jakh_ai_model', 'jakh_ai_inference_geo']
    values = settings.default_get(names)
    virtual = settings.new(values)
    for name in names:
        assert virtual[name] in dict(settings._fields[name]._description_selection(scoped)), name
    # Execute a real SQL read, retaining native ACL/company scope. No report rows
    # or financial facts are fabricated to obtain a nonempty result.
    scoped['timesheets.analysis.report']._read_group([], ['jakh_wbs_id'], ['unit_amount:sum'])
    return {
        'visible_menu_window_actions': len(actions), 'compiled_views': len(seen),
        'button_instances': len(checks),
        'unique_button_bindings': len({tuple(sorted(row.items())) for row in checks}),
        'search_fields_and_button_bindings_valid': True,
        'settings_initial_choices_valid': True, 'timesheet_wbs_sql_read_valid': True,
        'business_buttons_executed': False, 'business_records_written': False,
        'browser_acceptance_completed': False,
    }


if __name__ == '__main__':
    browser_binding_result = verify(env)
    env.cr.rollback()
    print('BROWSER_BINDINGS_JSON:' + json.dumps(browser_binding_result, sort_keys=True))
