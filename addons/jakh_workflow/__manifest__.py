{
    'name': 'JAKH Estimate-to-Commercial Handover', 'version': '20.0.2.12.1',
    'author': 'JAKH', 'license': 'LGPL-3',
    # jakh_resources since 1 November 2026 (plan M3): mobilisation plans raise equipment and tool requests.
    'depends': ['jakh_estimate', 'jakh_operations', 'jakh_resources'],
    'data': ['security/ir.access.csv', 'views/handover_views.xml', 'views/process_navigation_views.xml', 'views/onboarding_views.xml', 'views/search_views.xml', 'views/journey_views.xml',
             'data/mobilisation_data.xml', 'data/mobilisation_templates.xml', 'views/mobilisation_views.xml', 'views/mobilisation_report_views.xml',
             'data/report_catalogue.xml'],
    # The project set-up checklist's layout (R44).
    'assets': {'web.assets_backend': ['jakh_workflow/static/src/onboarding.scss']},
    'installable': True,
}
