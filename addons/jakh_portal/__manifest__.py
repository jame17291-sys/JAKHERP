{
    'name': 'JAKH Client, Consultant and Supplier Portals',
    'version': '20.0.3.3.11',
    'summary': 'Owners follow their projects and answer certificates and variations; the Engineer answers RFIs, '
               'codes submittals and inspects receipts/installations; suppliers quote and invoice; subcontractors apply for payment',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_operations', 'portal', 'auth_signup'],
    'data': ['security/ir.access.csv', 'data/portal_cron.xml', 'views/internal_views.xml', 'views/party_views.xml',
             'views/register_views.xml', 'views/menus.xml', 'views/portal_templates.xml',
             'views/portal_consultant_templates.xml', 'views/external_workflows.xml', 'views/supplier_templates.xml', 'report/client_certificate.xml', 'data/portal_entries.xml', 'views/construction_navigation_views.xml',
             'report/construction_forms.xml', 'views/construction_form_exports.xml',
             'data/project_correspondence.xml', 'views/project_correspondence_views.xml', 'views/correspondence_extension_views.xml', 'views/transmittal_portal.xml'],
    'assets': {'web.assets_frontend': ['jakh_portal/static/src/portal.scss', 'jakh_portal/static/src/supplier_response.js']},
    'installable': True,
}
