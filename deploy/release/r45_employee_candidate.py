"""Source candidate: R45 Employee 360, the Directory in the active companies, vehicle history, deductions from salary,
the UAE salary structure and employment contracts (owner decisions of 18 November 2026). Not a deployment controller.

Ships in the R45 release chained on the live R44, once the owner has pasted back R44's live receipt. That release
adds these versions to its own VERSION_CHANGES, rewrites the inherited acceptance pins that name jakh_resources
20.0.1.22.0 (R44's "team" and "leave" checks among them) and jakh_core 20.0.2.33.0, rewrites R44's "history" check's
document list (jakh_core/chatter_history.HISTORY_MODELS gains jakh.employee.recharge, jakh.fleet.accident and
jakh.fleet.fine), runs deploy/release/r45_checks/employee_360.py and the demo
phase scripts/demo_r45_employee.py (KEY jakh.sales_demo.r45_employee.v1). No migration: the new tables and columns
are created by the module upgrade; no protected table gains a column.
"""
PARENT_SOURCE = '05cb28f0308b1c6ca18db9d8478280b5a876145a'  # work/r44-view-as-dashboards-2026-11-18 (R44, prepared, not yet live)
VERSION_CHANGES = {'jakh_core': '20.0.2.34.0', 'jakh_resources': '20.0.1.23.0'}
FILES = (
    'addons/jakh_core/__manifest__.py',
    'addons/jakh_core/chatter_history.py',
    'addons/jakh_core/excel_registry.py',
    'addons/jakh_resources/__manifest__.py',
    'addons/jakh_resources/data/fleet_history_data.xml',
    'addons/jakh_resources/i18n/ar.po',
    'addons/jakh_resources/models/__init__.py',
    'addons/jakh_resources/models/employee_360.py',
    'addons/jakh_resources/models/employee_360_fleet.py',
    'addons/jakh_resources/models/employment_contract.py',
    'addons/jakh_resources/models/fleet_history.py',
    'addons/jakh_resources/models/salary_structure.py',
    'addons/jakh_resources/report/employment_contract.xml',
    'addons/jakh_resources/security/ir.access.csv',
    'addons/jakh_resources/static/src/employee_360.js',
    'addons/jakh_resources/static/src/employee_360.scss',
    'addons/jakh_resources/static/src/employee_360.xml',
    'addons/jakh_resources/views/employee_360_views.xml',
    'addons/jakh_resources/views/employment_contract_views.xml',
    'addons/jakh_resources/views/fleet_history_views.xml',
)
NEW_FILES = (
    'addons/jakh_resources/data/fleet_history_data.xml',
    'addons/jakh_resources/models/employee_360.py',
    'addons/jakh_resources/models/employee_360_fleet.py',
    'addons/jakh_resources/models/employment_contract.py',
    'addons/jakh_resources/models/fleet_history.py',
    'addons/jakh_resources/models/salary_structure.py',
    'addons/jakh_resources/report/employment_contract.xml',
    'addons/jakh_resources/static/src/employee_360.js',
    'addons/jakh_resources/static/src/employee_360.scss',
    'addons/jakh_resources/static/src/employee_360.xml',
    'addons/jakh_resources/views/employee_360_views.xml',
    'addons/jakh_resources/views/employment_contract_views.xml',
    'addons/jakh_resources/views/fleet_history_views.xml',
)
DEMO_TOOL = 'scripts/demo_r45_employee.py'
ACCEPTANCE = 'deploy/release/r45_checks/employee_360.py'
