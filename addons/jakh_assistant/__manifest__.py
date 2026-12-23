{
    'name': 'JAKH Assistant',
    'version': '20.0.4.0.2',
    'category': 'Construction',
    'summary': 'The JAKH Assistant: Ask (questions answered from JAKH data, every number linked to its '
               'source), the morning brief, and jobs that prepare drafts for approval, on a tool gateway that runs every assistant tool with the '
               'asker\'s rights, with policy and source switches, an audit log and an evaluation set',
    'author': 'JAKH', 'license': 'LGPL-3',
    # The Claude connection, key handling and inference region are jakh_ai's (owner decision JA-01,
    # 18 December 2026: Ask runs inside JAKH on the Messages API).
    'depends': ['jakh_ai', 'jakh_operations', 'jakh_portal', 'purchase'],
    'data': ['security/ir.access.csv', 'data/cron.xml', 'data/nightly.xml', 'views/notice_clause_views.xml', 'views/assistant_views.xml',
             'views/jobs_views.xml'],
    'assets': {'web.assets_backend': [
        'jakh_assistant/static/src/ask_panel.js',
        'jakh_assistant/static/src/ask_panel.xml',
        'jakh_assistant/static/src/ask_panel.scss',
        'jakh_assistant/static/src/brief.js',
        'jakh_assistant/static/src/brief.xml',
        'jakh_assistant/static/src/jobs.js',
        'jakh_assistant/static/src/jobs.xml',
        'jakh_assistant/static/src/site_notes.js',
        'jakh_assistant/static/src/site_notes.xml',
        'jakh_assistant/static/src/watches.js',
        'jakh_assistant/static/src/watches.xml',
    ]},
    'installable': True,
}
