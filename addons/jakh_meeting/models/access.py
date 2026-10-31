"""Recording capabilities in Users & Access.

The two recording groups can be given as additional capabilities, only in
databases where this addon is installed. No designation preset includes them.
jakh_core still rejects any group that implies system administration.
"""
from odoo import api, models

from .policy import ADMIN_GROUP, RECORDER_GROUP


class AccessPreset(models.Model):
    _inherit = 'jakh.access.preset'

    @api.model
    def _jakh_meeting_groups(self):
        return self.env['res.groups'].union((
            group for xmlid in (RECORDER_GROUP, ADMIN_GROUP)
            if (group := self.env.ref(xmlid, raise_if_not_found=False))
        ))

    @api.model
    def _jakh_extra_business_groups(self):
        return super()._jakh_extra_business_groups() | self._jakh_meeting_groups()
