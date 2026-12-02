{
    'name': 'JAKH AI Connections (MCP)',
    'version': '20.0.1.2.0',
    'category': 'Construction',
    'summary': 'Read-only Model Context Protocol endpoint with OAuth sign-in: AI apps read JAKH ERP as the signed-in person',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_core', 'jakh_branding'],
    'data': ['security/ir.access.csv', 'views/grant_views.xml', 'views/implementation_views.xml',
             'views/settings_views.xml', 'views/consent_templates.xml'],
    'installable': True,
}
