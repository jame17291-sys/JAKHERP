"""Equipment register and where-is (31 October 2026, plan E1).

The report catalogue's Q01 is built now: it opens Plant & Equipment › Register › Equipment register
and where-is, and its audience no longer names stores, who do not reach it (stores follow tools and
returnables on site, a later slice). An update loads catalogs without overwriting stored
translations, so the old Arabic audience would stay; clearing it here lets ar.po supply the new one.
Machines, bookings and the ledger are not changed: where each machine is, is read from its bookings.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    entry = env.ref('jakh_resources.report_q01', raise_if_not_found=False)
    if entry and translated:
        entry.update_field_translations('audience', dict.fromkeys(translated, False))
