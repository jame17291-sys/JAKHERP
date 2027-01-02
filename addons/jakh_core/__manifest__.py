{
    'name': 'JAKH Construction Foundation',
    'version': '20.0.2.45.0',
    'category': 'Construction',
    'summary': 'Unified contracting ERP, typed WBS and cost codes, shared module navigation',
    'author': 'JAKH',
    'license': 'LGPL-3',
    'depends': ['web', 'mail', 'crm', 'sale_management', 'project', 'purchase_stock', 'account', 'auth_totp'],
    'data': ['security/groups.xml', 'security/access_roles.xml', 'security/ir.access.csv', 'views/approval_views.xml', 'views/core_views.xml', 'views/construction_setup_views.xml', 'views/project_language_views.xml', 'data/access_presets.xml', 'data/export_defaults.xml', 'views/access_setup_views.xml', 'views/lock_dates_views.xml', 'views/duties_views.xml', 'views/excel_views.xml', 'views/data_centre_views.xml', 'views/report_catalogue_views.xml', 'data/report_catalogue.xml', 'data/date_format.xml'],
    'assets': {'web.assets_backend': [
        'jakh_core/static/src/navigation.js', 'jakh_core/static/src/data_centre.js', 'jakh_core/static/src/data_centre.xml', 'jakh_core/static/src/data_centre.scss',
        'jakh_core/static/src/problem_number.js', 'jakh_core/static/src/problem_number.xml', 'jakh_core/static/src/chart.js', 'jakh_core/static/src/chart.xml',
        'jakh_core/static/src/reorder.js', 'jakh_core/static/src/reorder.scss',
        'jakh_core/static/src/dashboard.js',
        'jakh_core/static/src/dashboard.xml',
        'jakh_core/static/src/theme.scss', 'jakh_core/static/src/home.js', 'jakh_core/static/src/home.xml', 'jakh_core/static/src/home.scss', 'jakh_core/static/src/guides.js', 'jakh_core/static/src/guides.xml', 'jakh_core/static/src/documentation.scss', 'jakh_core/static/src/approvals.js', 'jakh_core/static/src/approvals.xml', 'jakh_core/static/src/delegations.js', 'jakh_core/static/src/delegations.xml', 'jakh_core/static/src/journey.js', 'jakh_core/static/src/journey.xml',
        'jakh_core/static/src/delete_guard.js', 'jakh_core/static/src/activity_menu.js',
    ],
        # R44: posted messages and attachments in the portal chatter follow the same delete rule.
        'portal.assets_chatter_helpers': ['jakh_core/static/src/delete_guard.js'],
    },
    'application': True,
    'installable': True,
}
