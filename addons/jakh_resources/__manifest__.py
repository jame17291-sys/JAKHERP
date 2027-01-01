{
    'name': 'JAKH People, Plant and Time',
    'version': '20.0.1.54.1',
    'category': 'Construction',
    'summary': 'Employees, time off, attendance, WBS timesheets, plant, fleet and purchase agreements in JAKH navigation',
    'author': 'JAKH',
    'license': 'LGPL-3',
    'depends': [
        'jakh_core', 'jakh_operations', 'hr', 'hr_holidays', 'portal', 'hr_attendance', 'hr_timesheet',
        'maintenance', 'fleet', 'purchase_requisition',
        # Used by plant categories, equipment locations and custody; auto-installed until 31 October 2026.
        'stock_maintenance', 'hr_skills', 'hr_maintenance', 'hr_expense', 'survey', 'board',
        # Driver history of vehicles (Cars History) for the Directory and the employee overview (R45).
        'hr_fleet',
        # Odoo's recruitment app: applicants hired as employees start their onboarding plan (HR-23).
        'hr_recruitment',
    ],
    # The phone setup code is drawn as a QR code (HR-14b), as Odoo's two-factor setup does.
    'external_dependencies': {'python': ['qrcode']},
    'data': ['security/groups.xml', 'data/ecosystem_groups.xml', 'security/ir.access.csv', 'views/timesheet_views.xml', 'views/labour_charge_views.xml', 'views/maintenance_views.xml', 'views/meter_views.xml', 'views/parts_views.xml', 'views/asset_views.xml', 'views/plant_category_views.xml', 'views/plant_rate_views.xml', 'views/whereabouts_views.xml', 'views/resource_charge_views.xml', 'views/transfer_views.xml', 'views/equipment_request_views.xml', 'views/hire_order_views.xml', 'views/operator_views.xml', 'views/plant_report_views.xml', 'data/access_presets.xml', 'data/ecosystem_presets.xml', 'data/plant_categories.xml',  'data/cron.xml', 'data/transfer_data.xml', 'data/hire_data.xml', 'data/fuel_data.xml', 'views/search_views.xml', 'views/ecosystem_views.xml', 'data/menus.xml', 'data/report_catalogue.xml', 'data/construction_dashboards.xml', 'views/interior_views.xml', 'views/vendor_name_views.xml', 'views/maintenance_settings_views.xml', 'views/my_team_views.xml',
             'views/kiosk_language.xml',
             # UAE private-sector leave types and annual leave accrual plans (R44).
             'data/uae_leave_types.xml', 'views/time_off_views.xml', 'data/saudi_leave_types.xml', 'views/company_localization_views.xml',
             # No car makers' trademarks: car makes show a neutral badge on install and every update (R45).
             'data/fleet_make_data.xml',
             # Employee 360, the Directory in the active companies, vehicle history and driver recharges (R45).
             'data/fleet_history_data.xml', 'views/fleet_history_views.xml', 'views/employee_360_views.xml',
             # Employment contracts to UAE best practice and their printed contract (R45).
             'views/employment_contract_views.xml', 'report/employment_contract.xml', 'report/payslip.xml', 'views/payroll_views.xml', 'views/payroll_wps_views.xml',
             'data/wage_protection_data.xml', 'views/payroll_payment_views.xml',
             'views/payroll_overtime_views.xml', 'report/final_settlement.xml', 'views/final_settlement_views.xml',
             'views/payroll_labour_views.xml', 'data/document_renewal_data.xml', 'views/document_renewal_views.xml',
             'views/midday_break_views.xml', 'views/labour_trueup_views.xml', 'views/self_service_views.xml',
             # Camps, beds and worker buses, recharged to the projects (HR-22).
             'views/housing_views.xml',
             # Emiratisation counted from live records against the year's figures entered by HR (HR-20).
             'views/emiratisation_views.xml',
             # Hiring through Odoo's recruitment app, onboarding plans started on hire, employee reviews (HR-23).
             'data/onboarding_plan_data.xml', 'views/hiring_views.xml',
             'views/health_insurance_views.xml', 'views/linked_counts_views.xml'],
    'assets': {
        # The attendance kiosk device page (its own bundle): no vendor logo (R40).
        'hr_attendance.assets_public_attendance': ['jakh_resources/static/src/kiosk_identity.xml'],'web.assets_backend': ['jakh_resources/static/src/onboarding_icons.xml', 'jakh_resources/static/src/employee_avatar.js', 'jakh_resources/static/src/employee_avatar.xml',
                               # My team (R44): a manager's people, reached from the role centre's reports.
                               'jakh_resources/static/src/my_team.js', 'jakh_resources/static/src/my_team.xml',
                               'jakh_resources/static/src/my_team.scss',
                               # Employee 360 (R45): the employee record's Overview tab.
                               'jakh_resources/static/src/employee_360.js', 'jakh_resources/static/src/employee_360.xml',
                               'jakh_resources/static/src/employee_360.scss']},
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
    'application': False,
    'installable': True,
}
