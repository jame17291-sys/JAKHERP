"""Give the existing Financial Controller designation accounting administration, once.

The preset record is noupdate, so a database that already had this addon keeps
its old groups and wording; installation writes the new ones. The designation
now has the CFO's native Accounting Administrator rights (journals, chart of
accounts, taxes, fiscal positions, lock-date exceptions). People who already hold
it keep their applied access until an administrator re-applies it through
Manage Employee Access.
"""
from odoo import SUPERUSER_ID, Command, api

PREVIOUS_DESCRIPTION = (
    'Reviews project budgets, forecasts, variations and certificates, with native accounting posting and '
    'reconciliation. Does not grant Settings administration or purchasing management.')
DESCRIPTION = (
    'Reviews project budgets, forecasts, variations and certificates, with native accounting posting and '
    'reconciliation, and administers accounting: journals, chart of accounts, taxes, fiscal positions and '
    'lock-date exceptions. Company lock dates and other Settings stay with the system administrator; purchasing '
    'management is not included.')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    preset = env.ref('jakh_core.access_preset_financial_controller', raise_if_not_found=False)
    manager = env.ref('account.group_account_manager', raise_if_not_found=False)
    if not preset or not manager:
        return
    if manager not in preset.group_ids:
        preset.write({'group_ids': [Command.link(manager.id)]})
    # Only the reviewed wording is replaced; an administrator's own description stays.
    if preset.with_context(lang='en_US').description == PREVIOUS_DESCRIPTION:
        preset.with_context(lang='en_US').write({'description': DESCRIPTION})
        # Clear the old translations so this addon's catalog supplies the new text.
        others = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
        if others:
            preset.update_field_translations('description', dict.fromkeys(others, False))
