{
    'name': 'JAKH Assistant',
    'version': '20.0.0.1.0',
    'category': 'Construction',
    'summary': 'Phase 0 foundations of the JAKH Assistant: its tables, the tool gateway that runs every '
               'assistant tool with the asker\'s rights, policy and source switches, the audit log and the '
               'evaluation set',
    'author': 'JAKH', 'license': 'LGPL-3',
    # The Claude connection, key handling and inference region are jakh_ai's (owner decision JA-01,
    # 18 December 2026: Ask runs inside JAKH on the Messages API).
    'depends': ['jakh_ai', 'jakh_operations', 'jakh_portal', 'purchase'],
    'data': ['security/ir.access.csv'],
    'installable': True,
}
