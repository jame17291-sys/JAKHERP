"""Source candidate: fixes from the R40 browser check (16 November 2026) and English day/month/year dates
(owner decision, 17 November 2026). Not a deployment controller.

Ships only in a release chained on the R41 flattened base image; see
handover/r40-ui-findings-2026-11-16/README.md. That release adds these versions to its own
VERSION_CHANGES and rewrites the inherited R39/R40 acceptance pins for jakh_core, jakh_portal and
jakh_branding.
"""
PARENT_SOURCE = '2e9251a91af3b4357fc0d387b1d59dd6bf3e121e'  # work/demo-readiness-2026-11-14 with R41 (flattened base, live 16 November 2026) merged
VERSION_CHANGES = {'jakh_branding': '20.0.1.20.2', 'jakh_core': '20.0.2.31.0', 'jakh_portal': '20.0.3.0.5'}
FILES = (
    'addons/jakh_branding/__manifest__.py',
    'addons/jakh_branding/static/src/date_locale.js',
    'addons/jakh_branding/views/branding_templates.xml',
    'addons/jakh_core/__manifest__.py',
    'addons/jakh_core/data/date_format.xml',
    'addons/jakh_core/i18n/ar.po',
    'addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py',
    'addons/jakh_core/models/__init__.py',
    'addons/jakh_core/models/language.py',
    'addons/jakh_core/models/project_language.py',
    'addons/jakh_core/plural.py',
    'addons/jakh_core/views/project_language_views.xml',
    'addons/jakh_portal/__manifest__.py',
    'addons/jakh_portal/controllers/consultant.py',
    'addons/jakh_portal/controllers/views.py',
    'addons/jakh_portal/i18n/ar.po',
    'addons/jakh_portal/views/portal_consultant_templates.xml',
    'addons/jakh_portal/views/portal_templates.xml',
)
NEW_FILES = (
    'addons/jakh_branding/static/src/date_locale.js',
    'addons/jakh_core/data/date_format.xml',
    'addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py',
    'addons/jakh_core/models/project_language.py',
    'addons/jakh_core/plural.py',
    'addons/jakh_core/views/project_language_views.xml',
)
