"""Reports clean-up (31 October 2026): one name per report.

Renamed menus, actions, PDF reports and report types keep the Arabic of their old names after
an upgrade, because an update loads catalogs without overwriting stored translations. Clearing
those translations here, before this addon's catalog loads, lets ar.po supply the new names.
Nothing else changes: removed and moved menus follow the data files.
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


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    if not translated:
        return
    for name in RENAMED:
        record = env.ref('jakh_operations.' + name, raise_if_not_found=False)
        if record:
            record.update_field_translations('name', dict.fromkeys(translated, False))
