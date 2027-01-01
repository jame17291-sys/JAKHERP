{
    'name': 'JAKH Construction Estimates',
    'version': '20.0.2.10.0',
    'author': 'JAKH',
    'summary': 'Controlled BOQ studies, repeated buildings and native sales/project handover',
    'description': 'Construction estimating with controlled BOQ intake, resource build-ups, repeated-building quantities, reviewed revisions and approved contract/project handover.',
    'category': 'Construction',
    'license': 'LGPL-3',
    'depends': ['jakh_core', 'sale_management', 'sale_crm', 'project', 'mail',
                # Equipment categories of itemised preliminaries (plan M1, 1 November 2026); installed since release r4.
                'maintenance'],
    'external_dependencies': {'python': ['openpyxl', 'pypdf']},
    'data': [
        'security/ir.access.csv',
        'data/sequences.xml',
        'views/estimate_views.xml', 'views/tender_views.xml',
        'views/crm_views.xml',
        'views/boq_intake_views.xml',
        'views/excel_views.xml', 'data/report_catalogue.xml', 'views/interior_views.xml'],
    'application': False,
    'installable': True,
}
