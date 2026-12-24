{
    'name': 'JAKH Health Check',
    'version': '20.0.1.3.0',
    'category': 'Construction',
    'summary': 'A read-only check of how a company is set up in JAKH: access, approvals, accounting, master data and '
               'projects, with access and approval checks',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_operations'],
    'data': ['security/ir.access.csv', 'data/cron.xml', 'views.xml', 'data/report_catalogue.xml'],
    'installable': True,
}
