"""Reports clean-up (31 October 2026).

- One name per report. Renamed menus, actions, PDF reports and report types keep the Arabic of
  their old names after an upgrade, because an update loads catalogs without overwriting stored
  translations. Clearing those translations here, before this addon's catalog loads, lets ar.po
  supply the new names.
- Saved filters on the two removed duplicate screens (Variation register, Posted Journal
  Entries) move to the screen that replaced each. The update removes those actions after this
  script, and removing an action deletes its saved filters with it.
- Workspaces an administrator customised that list Reports gain the places its moved reports
  went (jakh_core workspace.REPORTS_MOVED_OUT); reviewed defaults list them already.
- Approved forecasts the cost report uses are flagged, for Cost forecast analysis. Only the new
  flag column is written; no forecast, fact or amount changes.
"""
from odoo import SUPERUSER_ID, api

RENAMED = (
    'menu_financial_report', 'action_financial_report', 'report_financial_control',
    'menu_construction_reports', 'action_construction_reports', 'report_construction_control',
    'menu_unbilled_reports', 'action_unbilled_reports',
    'menu_cashflow_report', 'action_cashflow_report', 'report_project_cash_forecast',
    'menu_schedule_progress', 'action_schedule_progress',
    'menu_commitments_by_supplier', 'action_commitments_by_supplier',
    'selection__jakh_construction_report__report_type__cost',
    'selection__jakh_construction_report__report_type__unbilled',
    'selection__jakh_report_schedule__report_type__construction_cost',
    'selection__jakh_report_schedule__report_type__unbilled',
)
# (removed action, the action that replaced it); both on the same model.
REPLACED_ACTIONS = (
    ('jakh_operations.action_variation_register', 'jakh_operations.action_variations'),
    ('jakh_core.action_journals', 'account.action_move_journal_line'),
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
    env['jakh.access.preset']._jakh_keep_moved_reports()
    Forecast = env['jakh.project.forecast']
    Forecast._jakh_mark_current(Forecast.search([('state', '=', 'approved')]).wbs_id)
