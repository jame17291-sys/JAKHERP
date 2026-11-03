"""Hire-ins (1 November 2026, plan E6).

The report catalogue's Q04 is built now: it opens Plant & Equipment › Requests › Hire-ins, under that menu's
name, with a purpose and audience that say what it checks and who uses it. An update loads catalogs without
overwriting stored translations, so the old Arabic would stay; clearing it here lets ar.po supply the new text.
No business record changes: hire-ins are made when hire purchase orders are confirmed from now on.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    entry = env.ref('jakh_resources.report_q04', raise_if_not_found=False)
    if entry and translated:
        for field in ('name', 'purpose', 'audience'):
            entry.update_field_translations(field, dict.fromkeys(translated, False))
