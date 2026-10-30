"""Odoo's own onboarding tours point at Odoo screens that JAKH ERP replaces (the apps menu, the
CRM kanban as Odoo lays it out), so they would stall on first sign-in. JAKH's guides (My Work,
Guides) take their place. A user can still switch tours on from the debug menu."""
from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _compute_tour_enabled(self):
        for user in self:
            user.tour_enabled = False
