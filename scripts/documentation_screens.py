"""What the screens of the product are: every menu, who sees it, and its fields and buttons in both languages.

Runs in `odoo shell` on a private copy of the sample company, never on a live system:
    import documentation_screens; documentation_screens.write(env, '<folder>')
It reads interface definitions only: no business record, default or configuration value.

<folder>/menus.json      the inventory. scripts/build_manual.py --inventory <folder> stores it in the repository
<folder>/screens.json    labels, help and structure of each screen, from which the manual takes its names
"""
from ast import literal_eval
import json
from pathlib import Path
from types import SimpleNamespace

from lxml import etree
from odoo.exceptions import AccessError, UserError

LANGUAGES = (('en', 'en_US'), ('ar', 'ar_001'))
OWN_COLUMNS = ('list', 'form', 'kanban')


def reader(env, lang, user=None):
    return env(user=user or env.ref('base.user_admin'), su=False, context=dict(env.context, lang=lang))


def paths(menus):
    parents = {child: key for key, row in menus.items() for child in row.get('children', [])}

    def path(key):
        names = []
        while key in menus:
            names.append(menus[key]['name'])
            key = parents.get(key)
        return names[::-1]
    return path


def everything(env):
    """Every role that opens a menu, and every optional feature: some screens are for one special role only."""
    menus = env['ir.ui.menu'].sudo().search([])
    features = env['res.groups']
    for field in env['res.config.settings']._fields.values():
        for name in filter(None, (getattr(field, 'implied_group', None) or '').split(',')):
            features |= env.ref(name, raise_if_not_found=False) or features
    outside = env.ref('base.group_portal') | env.ref('base.group_public')
    return (menus.group_ids | features).filtered(lambda group: not group.all_implied_ids & outside)


def inventory(env):
    """Every menu that opens something for an administrator or for any designation, in the order of the side bar."""
    found = {}
    for group in everything(env):
        try:  # a designation's own role is refused here: the sample people below have it
            with env.cr.savepoint():
                env.ref('base.user_admin').write({'group_ids': [(4, group.id)]})
        except (UserError, AccessError):
            continue
    people = env['res.users'].search([('login', '=like', 'view-as.%'), ('share', '=', False)])
    for user in [env.ref('base.user_admin'), *people]:
        for lang, code in LANGUAGES:
            own = reader(env, code, user)
            menus = own['jakh.documentation']._menus()
            path = paths(menus)
            for key in own['jakh.documentation']._side_bar(menus):
                menu = menus[key]
                if not menu.get('action_id') or not menu.get('xmlid'):
                    continue
                row = found.setdefault(menu['xmlid'], {'menu': menu['xmlid'], 'path': {}, 'who': []})
                row['path'].setdefault(lang, path(key))
                designation = user.sudo().jakh_access_preset_id.code
                if user in people and designation and designation not in row['who']:
                    row['who'].append(designation)
                if 'action' not in row:
                    action = env[menu['action_model']].sudo().browse(menu['action_id'])
                    row.update(action=action.get_external_id()[action.id], kind=menu['action_model'].rpartition('.')[2],
                               model=getattr(action, 'res_model', '') or '', top=menus[key].get('app_id') and menus[menu['app_id']].get('xmlid') or menu['xmlid'])
    return list(found.values())


def describe(env, action, mode):
    """The visible fields and buttons of one view, in both languages, in the order of the screen."""
    view = next((ident for ident, kind in action.views if kind == mode), False)
    readers = [reader(env, code)[action.res_model] for _lang, code in LANGUAGES]
    trees = [etree.fromstring(Model.get_view(view_id=view or None, view_type=mode)['arch'].encode()) for Model in readers]
    fields, buttons, seen = [], [], set()

    def both(nodes, name):
        return [node.get(name) or '' for node in nodes]

    def control(node):
        """A button that opens an action carries a database number: its lasting name instead."""
        name = node.get('name') or ''
        if not name.isdigit():
            return name
        kind = env['ir.actions.actions'].sudo().browse(int(name)).type
        return env[kind].sudo().browse(int(name)).get_external_id()[int(name)]

    def walk(nodes, models, tab, section, parent):
        node = nodes[0]
        if not isinstance(node.tag, str) or node.get('invisible') in ('1', 'True') or node.get('column_invisible') in ('1', 'True'):
            return
        if node.tag == 'button' and 'oe_stat_button' in (node.get('class') or ''):
            return  # the counters above a form lead to other screens, which have their own pages
        if node.tag == 'setting':
            inner = [child for child in node.iter('field') if child.get('name') in models[0]._fields and child.get('invisible') not in ('1', 'True')]
            if inner:
                name = inner[0].get('name')
                metas = [Model.fields_get([name], attributes=['string', 'help']).get(name) or {} for Model in models]
                fields.append({'model': models[0]._name, 'name': name, 'type': 'setting', 'tab': tab, 'section': section, 'parent': '', 'required': False, 'choices': [],
                               'label': [each.get('string') or meta.get('string', '') for each, meta in zip(nodes, metas)],
                               'help': [str(each.get('help') or meta.get('help') or '').strip() for each, meta in zip(nodes, metas)]})
            return
        if node.tag == 'block' and node.get('title'):
            section = both(nodes, 'title')
        if node.tag == 'page':
            tab, section = both(nodes, 'string'), ['', '']
        if node.tag in ('group', 'separator') and node.get('string'):
            section = both(nodes, 'string')
        if node.tag == 'field' and node.get('name') in models[0]._fields:
            name, field = node.get('name'), models[0]._fields[node.get('name')]
            metas = [Model.fields_get([name], attributes=['string', 'help', 'type', 'required', 'selection']).get(name) for Model in models]
            if all(metas):
                if (parent, models[0]._name, name) not in seen:
                    seen.add((parent, models[0]._name, name))
                    fields.append({
                        'model': models[0]._name, 'name': name, 'type': field.type, 'tab': tab, 'section': section, 'parent': parent,
                        'label': [each.get('string') or meta['string'] for each, meta in zip(nodes, metas)],
                        'help': [str(meta.get('help') or '').strip() for meta in metas],
                        'required': bool(metas[0].get('required')) or node.get('required') in ('1', 'True'),
                        'choices': [[first[1], second[1]] for first, second in zip(metas[0].get('selection') or [], metas[1].get('selection') or [])]})
                inner = [child for child in node if child.tag in OWN_COLUMNS]
                if inner and field.type in ('one2many', 'many2many'):
                    child = [Model.env[field.comodel_name] for Model in models]
                    if child[0].has_access('read'):
                        at = [list(node).index(inner[0])] * 2
                        walk([each[at[0]] for each in nodes], child, tab, section, name)
            return
        if node.tag == 'button' and (node.get('string') or node.get('title')):
            label = [each.get('string') or each.get('title') for each in nodes]
            if label not in [row['label'] for row in buttons]:
                buttons.append({'model': models[0]._name, 'name': control(node), 'label': label})
        if len({len(each) for each in nodes}) == 1:
            for children in zip(*nodes):
                walk(children, models, tab, section, parent)
    if action.res_model == 'res.config.settings':
        # One form holds the settings of every app: only the part that this menu shows.
        app = literal_eval(action.context or '{}').get('module') if 'module' in (action.context or '') else None
        trees = [next((node for node in tree.iter('app') if node.get('name') == app), tree) for tree in trees]
    walk(trees, readers, ['', ''], ['', ''], '')
    return {'fields': fields, 'buttons': buttons}


def opened(env, action):
    """The window that a menu with a server action opens. What the action wrote is taken back."""
    try:
        with env.cr.savepoint() as point:
            result = reader(env, 'en_US')['ir.actions.server'].browse(action.id).sudo().with_context(active_model=False).run() or {}
            point.rollback()
    except Exception:  # noqa: BLE001 - such a menu keeps its page, without a table of fields
        return None
    if result.get('type') != 'ir.actions.act_window':
        return None
    views = result.get('views') or [(False, mode) for mode in result.get('view_mode', 'list').split(',')]
    return SimpleNamespace(res_model=result['res_model'], views=views, context=str(result.get('context') or {}))


def screens(env, menus):
    found, failed = {}, []
    for row in menus:
        if row['kind'] not in ('act_window', 'server') or row['action'] in found:
            continue
        action = env.ref(row['action']).sudo()
        if row['kind'] == 'server':
            action = opened(env, action)
            if not action:
                continue
            row['model'] = action.res_model
        found[row['action']] = {'views': [kind for _ident, kind in action.views]}
        for mode in ('form', 'list'):
            if mode not in found[row['action']]['views'] and (mode == 'list' or action.res_model not in env):
                continue
            try:
                found[row['action']][mode] = describe(env, action, mode)
            except Exception as error:  # noqa: BLE001 - a report of what could not be read, not a silent gap
                failed.append('%s %s: %s' % (row['action'], mode, str(error).splitlines()[0]))
    return found, failed


def write(env, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with env.cr.savepoint() as point:
        menus = inventory(env)
        special, failed = screens(env, menus)
        point.rollback()  # the roles were borrowed for reading
    # An ordinary administrator's view of each screen, and only where they have none the one of the special role.
    env.invalidate_all()
    found, _refused = screens(env, menus)
    found = {action: found.get(action) if set(special[action]) <= set(found.get(action) or ()) else special[action] for action in special}
    (folder / 'menus.json').write_text(json.dumps(menus, ensure_ascii=False, indent=1) + '\n')
    (folder / 'screens.json').write_text(json.dumps(found, ensure_ascii=False) + '\n')
    return {'menus': len(menus), 'screens': len(found), 'failed': failed}
