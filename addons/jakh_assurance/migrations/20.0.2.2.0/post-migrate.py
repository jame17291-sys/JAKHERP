"""Reports clean-up (31 October 2026): one name per report.

Document revisions and Review turnaround were renamed. An upgrade loads catalogs without
overwriting stored translations, so their old Arabic names are cleared here, before this
addon's catalog loads, and ar.po supplies the new ones. The two Reports entries that repeated
area actions are removed by the data files.
"""
from odoo import SUPERUSER_ID, api

RENAMED = ('menu_revisions', 'action_revisions', 'menu_document_reports', 'action_document_turnaround')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    if not translated:
        return
    for name in RENAMED:
        record = env.ref('jakh_assurance.' + name, raise_if_not_found=False)
        if record:
            record.update_field_translations('name', dict.fromkeys(translated, False))
