{
    'name': 'JAKH AI Review',
    'version': '20.0.1.4.3',
    'category': 'Construction',
    'summary': 'An AI review button on every screen: fixed checks in code, then a summary and ranked risks by Claude, '
               'read-only, as the signed-in person',
    'author': 'JAKH', 'license': 'LGPL-3',
    # The anthropic SDK is imported lazily (lib/provider.py), not declared here: without it the
    # addon installs and runs its checks only.
    'depends': ['jakh_mcp', 'jakh_operations', 'jakh_estimate', 'jakh_assurance', 'jakh_resources', 'jakh_workflow',
                'jakh_designer', 'bus'],
    'data': ['security/ir.access.csv', 'data/cron.xml', 'views/review_views.xml', 'views/settings_views.xml'],
    'assets': {'web.assets_backend': [
        'jakh_ai/static/src/ai_context.js',
        'jakh_ai/static/src/ai_view_patches.js',
        'jakh_ai/static/src/ai_client_patches.js',
        'jakh_ai/static/src/ai_panel.js',
        'jakh_ai/static/src/ai_panel.xml',
        'jakh_ai/static/src/ai_panel.scss',
        'jakh_ai/static/src/ai_button.js',
        'jakh_ai/static/src/ai_button.xml',
        'jakh_ai/static/src/ai_key.js',
        'jakh_ai/static/src/ai_key.xml',
    ], 'web.assets_backend_lazy': [
        # Graph, pivot, activity and hierarchy views load on first use: patched in their bundle.
        'jakh_ai/static/src/ai_view_patches_lazy.js',
    ]},
    'installable': True,
}
