{
    'name': 'JAKH Steelwork',
    'version': '20.0.1.0.0',
    'category': 'Construction',
    'summary': 'Structural steel from the drawing office to the site: parts lists from Excel, CSV or IFC, one record and label for each piece, machine '
               'files, mill certificates, truck loading lists, steel estimating and progress in 3D',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_manufacturing', 'jakh_estimate'],
    'external_dependencies': {'python': ['openpyxl']},
    'data': ['security/ir.access.csv', 'data/sequences.xml', 'views/menus.xml', 'views/list_views.xml', 'views/piece_views.xml', 'views/section_views.xml',
             'views/certificate_views.xml', 'views/reports.xml', 'views/load_views.xml', 'views/estimate_views.xml'],
    'assets': {'web.assets_backend': [
        'jakh_steel/static/src/scan.js', 'jakh_steel/static/src/scan.xml', 'jakh_steel/static/src/workshop.js', 'jakh_steel/static/src/viewer.js',
        'jakh_steel/static/src/model.js', 'jakh_steel/static/src/model.xml', 'jakh_steel/static/src/steel.scss']},
    'installable': True,
}
