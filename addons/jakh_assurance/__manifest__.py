{
    'name': 'JAKH Quality, HSE and Document Control',
    'version': '20.0.2.5.2',
    'category': 'Construction',
    'summary': 'Controlled documents, inspections, NCRs, permits and corrective actions',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_core'],
    'data': ['security/ir.access.csv', 'views/assurance_views.xml', 'views/construction_context_views.xml', 'data/report_catalogue.xml', 'views/construction_navigation_views.xml'],
    # R44 fix: opening a locked controlled record does not try to save a file preview (documents.py refuses it).
    'assets': {'web.assets_backend': ['jakh_assurance/static/src/locked_files.js']},
    'installable': True,
}
