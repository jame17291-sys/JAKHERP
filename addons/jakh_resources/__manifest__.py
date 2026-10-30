{
    'name': 'JAKH People, Plant and Time',
    'version': '20.0.1.4.0',
    'category': 'Construction',
    'summary': 'Employees, time off, attendance, WBS timesheets, plant, fleet and purchase agreements in JAKH navigation',
    'author': 'JAKH',
    'license': 'LGPL-3',
    'depends': [
        'jakh_core', 'jakh_operations', 'hr', 'hr_holidays', 'hr_attendance', 'hr_timesheet',
        'maintenance', 'fleet', 'purchase_requisition',
    ],
    'data': ['security/groups.xml', 'security/ir.access.csv', 'views/timesheet_views.xml', 'views/labour_charge_views.xml', 'views/maintenance_views.xml', 'views/meter_views.xml', 'views/parts_views.xml', 'views/asset_views.xml', 'data/access_presets.xml', 'data/menus.xml', 'data/cron.xml', 'views/search_views.xml'],
    'uninstall_hook': 'uninstall_hook',
    'application': False,
    'installable': True,
}
