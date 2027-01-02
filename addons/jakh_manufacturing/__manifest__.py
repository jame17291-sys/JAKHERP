{
    'name': 'JAKH Fabrication',
    'version': '20.0.17.0.1',
    'license': 'LGPL-3', 'author': 'JAKH',
    'depends': ['jakh_operations', 'jakh_resources', 'project_mrp_account', 'sale_mrp', 'stock_landed_costs'],
    'data': ['security.xml', 'ir.access.csv', 'menus.xml', 'demand.xml', 'release.xml', 'revision.xml', 'replacement.xml', 'parts.xml', 'rework.xml', 'capacity.xml', 'scrap.xml', 'cost.xml', 'loss.xml', 'sharing.xml', 'relabel.xml', 'notice.xml', 'custody.xml', 'quality.xml', 'method.xml', 'labels.xml', 'curing.xml', 'cutting.xml', 'tooling.xml', 'board.xml', 'supply.xml', 'reports.xml', 'report.xml', 'linked_counts.xml', 'place.xml'],
    'assets': {'web.assets_backend': [
        'jakh_manufacturing/static/src/screen.js', 'jakh_manufacturing/static/src/screen.xml', 'jakh_manufacturing/static/src/screen.scss',
        'jakh_manufacturing/static/src/drawing.js', 'jakh_manufacturing/static/src/drawing.xml', 'jakh_manufacturing/static/src/drawing.scss',
        'jakh_manufacturing/static/src/board.js', 'jakh_manufacturing/static/src/board.xml', 'jakh_manufacturing/static/src/board.scss']},
    'installable': True, 'application': False, 'auto_install': False, 'uninstall_hook': 'uninstall_hook',
}
