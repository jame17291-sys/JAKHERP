"""Equipment and tool requests (1 November 2026, plan E4).

The report catalogue's Q02 is built now: it opens Plant & Equipment › Requests › Equipment and tool
requests, and its audience names stores, who source tools and items on requests. An update loads
catalogs without overwriting stored translations, so the old Arabic audience would stay; clearing it
here lets ar.po supply the new one. No business record changes: approval rules for requests are loaded
for a company with its first request.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    entry = env.ref('jakh_resources.report_q02', raise_if_not_found=False)
    if entry and translated:
        entry.update_field_translations('audience', dict.fromkeys(translated, False))
