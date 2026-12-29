{
    'name': 'JAKH Fabrication',
    'version': '20.0.14.1.0',
    'license': 'LGPL-3', 'author': 'JAKH',
    'depends': ['jakh_operations', 'jakh_resources', 'project_mrp_account', 'sale_mrp', 'stock_landed_costs'],
    'data': ['security.xml', 'ir.access.csv', 'demand.xml', 'release.xml', 'revision.xml', 'replacement.xml', 'parts.xml', 'rework.xml', 'capacity.xml', 'scrap.xml', 'cost.xml', 'loss.xml', 'sharing.xml', 'relabel.xml', 'notice.xml', 'custody.xml', 'reports.xml', 'report.xml'],
    'installable': True, 'application': False, 'auto_install': False, 'uninstall_hook': 'uninstall_hook',
}
