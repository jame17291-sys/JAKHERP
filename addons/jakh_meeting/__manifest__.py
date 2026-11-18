{
    'name': 'JAKH Meetings and Recording',
    'version': '20.0.1.1.0',
    'category': 'Construction',
    'summary': 'Video-meeting recording through the built-in media server: who may record, consent from every participant, '
               'project and company scope, retention and legal hold',
    'author': 'JAKH', 'license': 'LGPL-3',
    'depends': ['jakh_core', 'jakh_branding', 'mail', 'calendar', 'project'],
    'data': [
        'security/groups.xml',
        'security/ir.access.csv',
        'data/notice_default.xml',
        'data/cron.xml',
        'views/notice_views.xml',
        'views/consent_views.xml',
        'views/call_history_views.xml',
        'views/calendar_views.xml',
        'views/settings_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'jakh_meeting/static/src/**/*',
        ],
        # Guests join calendar meetings from the public /meet and /chat pages.
        'mail.assets_public': [
            'jakh_meeting/static/src/**/*',
        ],
    },
    'post_init_hook': '_jakh_meeting_post_init',
    'installable': True,
}
