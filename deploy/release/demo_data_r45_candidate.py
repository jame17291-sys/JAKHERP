"""Source candidate: R45 demo data (18 November 2026). Not a deployment controller.

Presentable partners and thin screens (demo phases) and the Procurement dashboard D7 with its one owner-approved menu;
see handover/demo-data-r45-2026-11-18/README.md. The R45 release controller (after R44's live receipt) adds these
versions to its own VERSION_CHANGES, carries the demo phases as reviewed tools and records the menu exception.
"""
PARENT_SOURCE = 'cfdeae3fa6bdbf5084b2825b05b66bf9c6df844a'  # R44 branch as merged on 19 November 2026 (R44, not yet live)
VERSION_CHANGES = {'jakh_operations': '20.0.6.28.0'}
FILES = (
    'addons/jakh_operations/__manifest__.py',
    'addons/jakh_operations/data/construction_dashboards.xml',
    'addons/jakh_operations/data/dashboards/D7.osheet.json',
    'addons/jakh_operations/i18n/ar.po',
    'addons/jakh_operations/models/__init__.py',
    'addons/jakh_operations/models/construction_overview.py',
    'addons/jakh_operations/models/procurement_dashboard.py',
    'addons/jakh_operations/models/report_distribution.py',
    'addons/jakh_operations/static/src/construction_overview.js',
    'addons/jakh_operations/static/src/construction_overview.scss',
    'addons/jakh_operations/static/src/construction_overview.xml',
)
NEW_FILES = (
    'addons/jakh_operations/data/dashboards/D7.osheet.json',
    'addons/jakh_operations/models/procurement_dashboard.py',
)
# The demo phases the release runs, in this order, before the pictures phase (demo_r45_pictures).
DEMO_PHASES = ('scripts/demo_r45_partners.py', 'scripts/demo_r45_screens.py', 'scripts/demo_r45_people.py')
# The one new menu (owner, 18 November 2026: "Yes, add the menu (Recommended)"), for managers and procurement only.
MENU_EXCEPTION = {'menu': 'jakh_operations.menu_procurement_dashboard', 'action': 'jakh_operations.action_dashboard_d7',
                  'groups': ('jakh_core.group_manager', 'jakh_core.group_procurement')}
