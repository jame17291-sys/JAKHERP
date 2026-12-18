"""Stored policy and source switches, read through the gateway's 60-second cache (JA-11)."""
from odoo import api, models

from ..lib import policy as policy_lib

_CACHE = policy_lib.TtlCache()


class AssistantSettings(models.AbstractModel):
    _name = 'jakh.assistant.settings'
    _description = 'Assistant policy and sources (cached)'

    @api.model
    def _load(self, company, user):
        """(settings per action, sources) for ``user`` in ``company``, at most 60 seconds old."""
        role_ids = frozenset(user.all_group_ids.ids)
        key = (self.env.cr.dbname, company.id, role_ids)

        def load():
            Policy = self.env['jakh.assistant.policy'].sudo()
            rows = Policy.search_read([('company_id', '=', company.id)], ['role', 'action', 'setting'])
            stored = [(row['role'][0], row['action'], row['setting']) for row in rows]
            switches = self.env['jakh.assistant.source'].sudo().search_read([('company_id', '=', company.id)],
                                                                             ['source', 'enabled'])
            return (policy_lib.effective_settings(stored, role_ids),
                    policy_lib.effective_sources({row['source']: row['enabled'] for row in switches}))
        return _CACHE.get(key, load)

    @api.model
    def _clear(self):
        _CACHE.clear()
