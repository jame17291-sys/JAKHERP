{
    'name': 'JAKH Client and Subcontractor Portals',
    'version': '20.0.1.0.0',
    'summary': 'Clients review certificates, variations and site photos; subcontractors apply for payment online',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_operations', 'portal'],
    'data': ['security/ir.access.csv', 'views/internal_views.xml', 'views/portal_templates.xml',
             'report/client_certificate.xml', 'data/portal_entries.xml'],
    'installable': True,
}
