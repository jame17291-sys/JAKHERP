"""Company memory (spec: "Company memory"; tickets JA-42 and JA-66).

A fact the assistant suggests in Ask is saved as "suggested" and used only after the person who was
asked says yes ("Remember this?" in Ask). Administrators edit, forget and teach facts in Trust
settings. Only active facts go into a prompt (lib/request.py), so a forgotten fact is in none built
after it.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import policy as policy_lib


class AssistantFact(models.Model):
    _inherit = 'jakh.assistant.fact'

    suggested_by = fields.Many2one('res.users', string='Suggested to', readonly=True, help='Who was asked "Remember this?".')
    confirmed_at = fields.Datetime(string='Confirmed on', readonly=True)
    scope_name = fields.Char(string='About', compute='_compute_scope_name')

    @api.depends('scope', 'scope_id')
    def _compute_scope_name(self):
        for fact in self:
            model = {'project': 'project.project', 'partner': 'res.partner'}.get(fact.scope)
            record = self.env[model].browse(fact.scope_id).exists() if model and fact.scope_id else None
            fact.scope_name = record.sudo().display_name if record else self.env._('Company')

    def _own_suggestion(self, fact_id):
        fact = self.sudo().browse(fact_id).exists()
        if not fact or fact.suggested_by != self.env.user or fact.company_id not in self.env.user.company_ids:
            raise AccessError(self.env._('That suggestion is not yours to answer.'))
        if fact.status != 'suggested':
            raise UserError(self.env._('This suggestion was already answered.'))
        return fact

    @api.model
    def remember(self, fact_id, yes):
        """The answer to "Remember this?" in Ask: yes saves the fact; no drops it."""
        fact = self._own_suggestion(fact_id)
        if yes:
            fact.write({'status': 'active', 'confirmed_by': self.env.uid, 'confirmed_at': fields.Datetime.now()})
        else:
            fact.unlink()
        return True

    @api.model_create_multi
    def create(self, vals_list):
        """Taught in Trust settings: confirmed by the administrator who teaches it."""
        for vals in vals_list:
            if not self.env.su and vals.get('status', 'active') == 'active':
                vals.setdefault('confirmed_by', self.env.uid)
                vals.setdefault('confirmed_at', fields.Datetime.now())
                vals.setdefault('source', self.env._('Taught in Trust settings by %s', self.env.user.name))
        return super().create(vals_list)

    def action_restore(self):
        self.write({'status': 'active'})


class AssistantPolicy(models.Model):
    _inherit = 'jakh.assistant.policy'

    locked = fields.Boolean(string='Locked', compute='_compute_locked')

    @api.depends('action')
    def _compute_locked(self):
        for row in self:
            row.locked = bool(row.action and policy_lib.ACTIONS[row.action][2])

    @api.model
    def action_open(self):
        """Trust settings, "What it may do": the locked rows show for every company, and cannot be changed."""
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only administrators open Trust settings.'))
        role = self.env.ref('base.group_user')
        for action, (default, _choices, locked) in policy_lib.ACTIONS.items():
            if locked and not self.search_count([('company_id', '=', self.env.company.id), ('role', '=', role.id),
                                                 ('action', '=', action)]):
                self.create({'company_id': self.env.company.id, 'role': role.id, 'action': action, 'setting': default})
        return self.env['ir.actions.act_window']._for_xml_id('jakh_assistant.action_trust_policy')


class AssistantSource(models.Model):
    _inherit = 'jakh.assistant.source'

    @api.model
    def action_open(self):
        """Trust settings, "What it can read": one switch per source for the company."""
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only administrators open Trust settings.'))
        for source, enabled in policy_lib.SOURCES.items():
            if not self.search_count([('company_id', '=', self.env.company.id), ('source', '=', source)]):
                self.create({'company_id': self.env.company.id, 'source': source, 'enabled': enabled})
        return self.env['ir.actions.act_window']._for_xml_id('jakh_assistant.action_trust_sources')


class AssistantAudit(models.Model):
    _inherit = 'jakh.assistant.audit'

    can_undo = fields.Boolean(string='Can undo', related='proposal_id.can_undo')

    def action_undo(self):
        """Undo a data fix from the log (administrators, or the people on its proposal)."""
        self.ensure_one()
        return self.proposal_id.action_undo()
