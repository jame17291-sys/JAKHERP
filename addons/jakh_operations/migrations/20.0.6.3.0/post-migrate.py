"""Report catalogue and datasets (31 October 2026).

- "Cost by cost type" became "Budget vs committed vs actual by cost type": its menu now opens the
  cost analysis dataset, which adds budgets and the unallocated bucket. Saved filters of the old
  ledger pivot move to Cost ledger detail, the screen over the same ledger facts; the update
  removes the old action after this script, and removing an action deletes its saved filters.
- "Cost snapshots" is named "Month-end cost history", as in the report catalogue.
- Renamed menus and actions keep the Arabic of their old names after an upgrade, because an update
  loads catalogs without overwriting stored translations. Clearing them here lets ar.po supply the
  new names.
The portfolio summary fills on the next hourly threshold run; no ledger fact or amount changes.
"""
from odoo import SUPERUSER_ID, api

RENAMED = ('menu_cost_by_type', 'menu_cost_snapshots', 'action_cost_snapshots')
# (removed action, the action that replaced it); both on the same model.
REPLACED_ACTIONS = (
    ('jakh_operations.action_cost_by_type', 'jakh_operations.action_commitments_by_supplier'),
)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    for name in RENAMED if translated else ():
        record = env.ref('jakh_operations.' + name, raise_if_not_found=False)
        if record:
            record.update_field_translations('name', dict.fromkeys(translated, False))
    Filters = env['ir.filters'].with_context(active_test=False)
    for old, new in REPLACED_ACTIONS:
        removed, replacement = env.ref(old, raise_if_not_found=False), env.ref(new, raise_if_not_found=False)
        if removed and replacement:
            Filters.search([('action_id', '=', removed.id)]).write({'action_id': replacement.id})
