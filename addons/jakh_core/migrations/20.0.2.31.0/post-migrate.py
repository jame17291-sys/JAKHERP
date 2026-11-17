"""Give existing projects' task label and default task stages their Arabic (and English) wording.

Before this version the engine stored "Tasks", "New", "In Progress", "Done" and "Cancelled" only in the
language of the person who created the project, so Arabic screens showed them in English (R40 browser
check, 16 November 2026). Only text that is still one of those default words is filled in; nothing a
person typed is renamed. See jakh_core.models.project_language.
"""
from odoo import SUPERUSER_ID, api

from odoo.addons.jakh_core.models.project_language import fill_all


def migrate(cr, version):
    fill_all(api.Environment(cr, SUPERUSER_ID, {}))
