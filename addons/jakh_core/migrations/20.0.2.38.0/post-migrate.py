"""Give the personal task columns (Inbox, Today, This Week, This Month, Later) their wording in both languages.

The engine makes them in the person's language only, so they read English on Arabic screens (docs/FAULTS.md, no. 7). Only a name that is
still one of the default words is filled in. See jakh_core.models.project_language.
"""
from odoo import SUPERUSER_ID, api

from odoo.addons.jakh_core.models.project_language import fill_stages


def migrate(cr, version):
    fill_stages(api.Environment(cr, SUPERUSER_ID, {}))
