"""Which screens of the menu have no example record? A read-only check of the sample company.

    odoo shell -d <private copy of the demo> ... <<< "import check_demo_coverage; check_demo_coverage.report(env)"

A screen without an example shows an empty page in the middle of a demonstration. The check opens every menu as the
platform owner with the action's own filter, counts the records and changes nothing. Menus that are meant to be empty
are listed in EXPECTED_EMPTY with the reason.
"""
import json
from datetime import date

EXPECTED_EMPTY = {
}


def empty_menus(env):
    """[(menu path, model, action xmlid)] of every list or form menu that shows nothing to the platform owner."""
    from odoo.tools import safe_eval
    company = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest'))['company_id']
    owners = env.ref('jakh_core.group_platform_owner').sudo().user_ids.filtered(lambda user: user.active and company in user.company_ids.ids)
    owner = env(user=owners.sorted('id')[0].id, su=False, context={'allowed_company_ids': [company], 'lang': 'en_US'})
    names = {'uid': owner.uid, 'allowed_company_ids': [company], 'context': {}, 'time': safe_eval.time, 'context_today': date.today}
    found, unread = [], []
    for menu in owner['ir.ui.menu'].search([('action', '!=', False)]):
        action = menu.action
        if action._name != 'ir.actions.act_window' or action.res_model not in owner:
            continue
        model = owner[action.res_model]
        if model._transient or model._abstract:
            continue
        xmlid = action.get_external_id().get(action.id) or ''
        try:
            with env.cr.savepoint():
                count = model.search_count(safe_eval.safe_eval(action.domain or '[]', names))
        except Exception as error:  # noqa: BLE001 - reported, never hidden
            unread.append((menu.complete_name, action.res_model, type(error).__name__))
            continue
        if not count:
            found.append((menu.complete_name, action.res_model, xmlid))
    return found, unread


def report(env):
    found, unread = empty_menus(env)
    env.cr.rollback()
    for path, model, xmlid in found:
        print('EMPTY %s | %s | %s%s' % (path, model, xmlid, ' | expected: ' + EXPECTED_EMPTY[xmlid] if xmlid in EXPECTED_EMPTY else ''))
    for path, model, error in unread:
        print('NOT READ %s | %s | %s' % (path, model, error))
    missing = [xmlid for _path, _model, xmlid in found if xmlid not in EXPECTED_EMPTY]
    print('DEMO COVERAGE %s: %s screens without an example, %s not read' % ('OK' if not missing and not unread else 'INCOMPLETE', len(missing), len(unread)))
    return not missing and not unread
