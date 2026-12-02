"""Give existing task stages that still carry a default name ("Done", "Cancelled", ...) their wording in both languages.

The engine makes personal stages for each person who gets a task, in that person's language only. R43's demo phase gave
the public demo's tasks to named colleagues, whose "Done" and "Cancelled" then read English on Arabic screens (R44
rehearsal, 18 November 2026). Stages only: a project's task label is never written here. Only a name that is still one of
the default words is filled in; nothing a person typed is renamed. See jakh_core.models.project_language.
"""
from odoo import SUPERUSER_ID, api

from odoo.addons.jakh_core.models.project_language import fill_stages


def migrate(cr, version):
    fill_stages(api.Environment(cr, SUPERUSER_ID, {}))
