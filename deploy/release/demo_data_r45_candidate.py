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
    'addons/jakh_operations/views/subcontract_agreement_views.xml',
)
NEW_FILES = (
    'addons/jakh_operations/data/dashboards/D7.osheet.json',
    'addons/jakh_operations/models/procurement_dashboard.py',
    'addons/jakh_operations/views/subcontract_agreement_views.xml',
)
# The demo phases the release runs, in this order, before the pictures phase (demo_r45_pictures).
DEMO_PHASES = ('scripts/demo_r45_partners.py', 'scripts/demo_r45_screens.py', 'scripts/demo_r45_people.py')
# The two new menus, each a reviewed exception to the release's exact menu comparison: added for exactly the internal
# users in these groups, nothing removed, no access rule changed.
MENU_EXCEPTIONS = (
    # Owner, 18 November 2026: "Yes, add the menu (Recommended)". Managers and procurement only (budgets on screen).
    {'menu': 'jakh_operations.menu_procurement_dashboard', 'action': 'jakh_operations.action_dashboard_d7',
     'groups': ('jakh_core.group_manager', 'jakh_core.group_procurement')},
    # Walkthrough finding 13; owner, 19 November 2026: "Yes, add in R45 (Recommended)". The Subcontracts area's groups
    # that may read purchase orders.
    {'menu': 'jakh_operations.menu_subcontract_agreements', 'action': 'jakh_operations.action_subcontract_agreements',
     'groups': ('jakh_core.group_manager', 'jakh_core.group_finance', 'jakh_core.group_procurement')},
)
# The four settings the owner asked to "always enable" (Margin Analysis, Expiration Dates, Landed Costs, Dropshipping)
# install product_margin, product_expiry, stock_landed_costs and stock_dropshipping, which bring the bridges
# project_stock_landed_costs and sale_stock_product_expiry. None of the six is in the clean runtime (only the
# dependency closure of deploy/runtime-modules.json's 160 modules is packaged), so the live image has no code for
# them: they need a runtime rebuild, not this overlay release. Not in R45 (19 November 2026).
