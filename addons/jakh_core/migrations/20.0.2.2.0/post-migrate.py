"""Retire the Financial Controller designation; the CFO remains (owner decision, 26 October 2026).

The preset records are noupdate, so an upgrade must remove the old one itself.
People who hold it move to the CFO designation with exactly the groups they were
given: no access changes here. Their applied version is set to 0, which no preset
version equals, so the next review in Manage Employee Access shows and applies the
CFO's rights.
"View as" demonstration users of the retired designation are archived. Each move
is audited. The CFO description now names the company lock dates it can set.
"""
from odoo import SUPERUSER_ID, api

from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN

CFO_PREVIOUS_DESCRIPTION = (
    'Oversees company finance and JAKH finance approvals, with native accounting management, posting and '
    'reconciliation. Does not grant Platform Owner, Settings or procurement-manager rights.')
CFO_DESCRIPTION = (
    'Oversees company finance and JAKH finance approvals, with native accounting management, posting and '
    'reconciliation, and sets the company lock dates. Does not grant Platform Owner, Settings or '
    'procurement-manager rights.')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    retired = env.ref('jakh_core.access_preset_financial_controller', raise_if_not_found=False)
    cfo = env.ref('jakh_core.access_preset_cfo', raise_if_not_found=False)
    if retired:
        Users = env['res.users'].with_context(active_test=False, _jakh_access_apply=_APPLY_TOKEN, mail_notrack=True)
        holders = Users.search([('jakh_access_preset_id', '=', retired.id)])
        demos = holders.filtered(lambda user: 'jakh_view_as_demo' in user._fields and user.jakh_view_as_demo)
        demos.write({'active': False})
        people = holders - demos
        if people and cfo:
            people.write({'jakh_access_preset_id': cfo.id, 'jakh_access_preset_version': 0})
        for user in holders:
            env['jakh.audit.event']._append(user.company_id, 'access.preset_retired', user, {
                'retired': retired.code, 'moved_to': cfo.code if cfo and user in people else False,
                'archived_demonstration_user': user in demos, 'groups_unchanged': sorted(user.group_ids.ids)})
        retired.unlink()
    if cfo and cfo.with_context(lang='en_US').description == CFO_PREVIOUS_DESCRIPTION:
        # Only the reviewed wording is replaced; an administrator's own description stays.
        cfo.with_context(lang='en_US').write({'description': CFO_DESCRIPTION})
        others = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
        if others:
            cfo.update_field_translations('description', dict.fromkeys(others, False))
