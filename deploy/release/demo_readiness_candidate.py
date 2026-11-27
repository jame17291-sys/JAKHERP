"""R30 source candidate: exact shared product delta from the accepted R29.

Not a deployment controller. Demo seed helpers stay separate from customer
initialization and must pass offline preservation, parity and restore checks.
"""
PARENT_SOURCE = '9f571e7ec0cbecdcdff913309d14bc224881892e'
VERSION_CHANGES = {
    'jakh_branding': '20.0.1.18.0', 'jakh_core': '20.0.2.30.0',
    'jakh_operations': '20.0.6.25.0', 'jakh_portal': '20.0.3.0.1',
}
FILES = (
    'addons/jakh_branding/__manifest__.py',
    'addons/jakh_branding/i18n/ar.po',
    'addons/jakh_branding/models/view_as.py',
    'addons/jakh_core/__manifest__.py',
    'addons/jakh_core/models/__init__.py',
    'addons/jakh_core/models/ui_views.py',
    'addons/jakh_core/data/documentation/handbook.json',
    'addons/jakh_operations/__manifest__.py',
    'addons/jakh_operations/models/construction_reporting.py',
    'addons/jakh_portal/__manifest__.py',
    'addons/jakh_portal/controllers/consultant.py',
    'addons/jakh_portal/controllers/portal.py',
    'addons/jakh_portal/controllers/supplier.py',
    'addons/jakh_portal/static/src/portal.scss',
    'addons/jakh_portal/static/src/supplier_response.js',
    'addons/jakh_portal/views/supplier_templates.xml',
)
NEW_FILES = ('addons/jakh_portal/static/src/supplier_response.js', 'addons/jakh_core/models/ui_views.py')
