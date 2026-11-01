"""Operators, lifting equipment and plant reports (1 November 2026, plan E7).

The seeded categories Lifting and material handling and Lifting gear are lifting equipment: their bookings need an
operator holding valid licences and a valid inspection (owner decision 14). They are noupdate seed data, which an
update does not load again, so the flag is set here; a category a company already marked keeps its mark.

The report catalogue's C07, Q05, Q06, Q07 and Q09 are built now: they open their Plant & Equipment › Analysis menus
under the menus' names, with purposes and audiences that say what they hold and who reads them. An update loads
catalogs without overwriting stored translations, so the old Arabic would stay; clearing it lets ar.po supply it.
No business record changes: bookings allocated before keep their operator as "No operator" and are checked when
their operator changes.
"""
from odoo import SUPERUSER_ID, api

LIFTING = ('jakh_resources.equipment_category_lifting', 'jakh_resources.equipment_category_lifting_gear')
BUILT = ('jakh_resources.report_c07', 'jakh_resources.report_q05', 'jakh_resources.report_q06', 'jakh_resources.report_q07',
         'jakh_resources.report_q09')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in LIFTING:
        category = env.ref(xmlid, raise_if_not_found=False)
        if category and not category.jakh_lifting:
            category.jakh_lifting = True
    translated = [code for code, _name in env['res.lang'].get_installed() if code != 'en_US']
    if not translated:
        return
    for xmlid in BUILT:
        entry = env.ref(xmlid, raise_if_not_found=False)
        if entry:
            for field in ('name', 'purpose', 'audience'):
                entry.update_field_translations(field, dict.fromkeys(translated, False))
