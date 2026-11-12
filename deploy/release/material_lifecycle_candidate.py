"""Material lifecycle source candidate inventory. This is NOT a deploy command.

A new host rehearsal/transport must admit the two new role-scoped menu actions,
not weaken the previous release's exact menu/action preservation check. Collect
fresh R25/R26 host identity and use matched backups before any future rollout.
"""
VERSION_CHANGES = {'jakh_operations': '20.0.6.24.0'}
FILES = (
    'addons/jakh_operations/__manifest__.py',
    'addons/jakh_operations/i18n/ar.po',
    'addons/jakh_operations/models/__init__.py',
    'addons/jakh_operations/models/material_lifecycle.py',
    'addons/jakh_operations/security/ir.access.csv',
    'addons/jakh_operations/views/material_lifecycle_views.xml',
    'addons/jakh_operations/static/src/material_lifecycle.scss',
)
NEW_MENU_ACTIONS = (
    ('jakh_operations.menu_material_plans', 'ir.actions.act_window', 'jakh_operations.action_material_plans'),
    ('jakh_operations.menu_material_installations', 'ir.actions.act_window', 'jakh_operations.action_material_installations'),
)
