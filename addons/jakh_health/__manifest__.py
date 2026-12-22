{
    'name': 'JAKH Health Check',
    'version': '20.0.1.0.0',
    'category': 'Construction',
    'summary': 'A read-only check of how a company is set up in JAKH: access, approvals, accounting, master data and '
               'projects. This version is the engine: the queue, the results and the rules every check follows',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_operations'],
    'data': ['security/ir.access.csv', 'data/cron.xml'],
    'installable': True,
}
