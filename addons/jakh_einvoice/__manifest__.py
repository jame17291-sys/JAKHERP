{
    'name': 'JAKH E-Invoicing',
    'version': '20.0.1.1.0',
    'category': 'Construction',
    'summary': 'UAE e-invoices through an accredited provider: checks a posted invoice, sends it once and shows what became of it. '
               'Connects to the provider\'s test system only',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_operations', 'account_edi_ubl_cii'],
    'data': ['security/ir.access.csv', 'data/cron.xml', 'views/connection_views.xml', 'views/submission_views.xml',
             'views/record_views.xml'],
    'installable': True,
}
