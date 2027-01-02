from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

from .estimate import EDITORS, FINANCIAL, _has_role


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    jakh_source_system = fields.Char(string='Original CRM system', readonly=True, copy=False)
    jakh_source_id = fields.Char(string='Original CRM reference', readonly=True, copy=False, index=True)
    jakh_source_currency_id = fields.Many2one('res.currency', string='Original CRM currency', readonly=True, copy=False, groups=FINANCIAL)
    jakh_source_amount = fields.Monetary(string='Original CRM amount', currency_field='jakh_source_currency_id', readonly=True, copy=False, groups=FINANCIAL)
    jakh_source_payload = fields.Json(string='Original CRM fields', readonly=True, copy=False, groups=FINANCIAL)
    jakh_estimate_ids = fields.One2many('jakh.estimate', 'opportunity_id', string='Construction estimates', readonly=True)
    jakh_estimate_count = fields.Integer(string='Estimates', compute='_compute_jakh_estimate_count')
    jakh_has_estimate = fields.Boolean(string='Has an estimate', compute='_compute_jakh_has_estimate', compute_sudo=True)
    jakh_linked_contract_count = fields.Integer(string='Contracts', compute='_compute_jakh_linked_counts')
    jakh_linked_project_count = fields.Integer(string='Projects', compute='_compute_jakh_linked_counts')
    _unique_jakh_source = models.Constraint('UNIQUE(company_id, jakh_source_system, jakh_source_id)', 'An original CRM reference can be registered only once in the company.')

    @api.depends('jakh_estimate_ids')
    def _compute_jakh_estimate_count(self):
        for lead in self:
            lead.jakh_estimate_count = len(lead.jakh_estimate_ids)

    @api.depends('jakh_estimate_ids')
    def _compute_jakh_has_estimate(self):
        for lead in self:
            lead.jakh_has_estimate = bool(lead.jakh_estimate_ids)

    @api.constrains('jakh_source_amount', 'jakh_source_currency_id')
    def _check_source_currency(self):
        if any(lead.jakh_source_amount < 0 or lead.jakh_source_amount and not lead.jakh_source_currency_id for lead in self):
            raise ValidationError(_('An original CRM amount requires its original currency and cannot be negative.'))

    def write(self, values):
        source = {'jakh_source_system', 'jakh_source_id', 'jakh_source_currency_id', 'jakh_source_amount', 'jakh_source_payload'}
        if source.intersection(values):
            if not _has_role(self.env, EDITORS):
                raise AccessError(_('Only construction estimators/managers can register the original CRM source.'))
            if any(lead.jakh_source_id or lead.jakh_source_payload for lead in self):
                raise AccessError(_('Original CRM source data is retained unchanged.'))
        return super().write(values)

    def action_jakh_new_estimate(self):
        self.ensure_one()
        if not _has_role(self.env, EDITORS):
            raise AccessError(_('Only construction estimators/managers can prepare a tender estimate.'))
        if self.type != 'opportunity':
            raise UserError(_('Convert the lead to an opportunity before preparing an estimate.'))
        if not self.partner_id:
            raise UserError(_('Select a customer before preparing an estimate.'))
        company = self.company_id or self.env.company
        estimate = self.env['jakh.estimate'].create({'title': self.name, 'company_id': company.id, 'partner_id': self.partner_id.id, 'opportunity_id': self.id, 'currency_id': company.currency_id.id})
        # Native expected_revenue and original source currency/amount are never relabelled.
        return {'type': 'ir.actions.act_window', 'name': _('Construction estimate'), 'res_model': 'jakh.estimate', 'res_id': estimate.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}

    def action_jakh_estimates(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Construction estimates'), 'res_model': 'jakh.estimate', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('opportunity_id', '=', self.id)], 'context': {'default_opportunity_id': self.id, 'default_partner_id': self.partner_id.id, 'default_title': self.name}}

    def _jakh_linked_domain(self, model):
        self.ensure_one()
        self.check_access('read')
        domains = {
            'jakh.project.contract': ['|', ('sale_order_id.opportunity_id', '=', self.id),
                                      ('project_id.jakh_estimate_id.opportunity_id', '=', self.id)],
            'project.project': [('jakh_estimate_id.opportunity_id', '=', self.id)],
        }
        if model not in domains:
            raise UserError(_('Unsupported linked document.'))
        companies = self.company_id.ids or self.env.companies.ids
        return domains[model] + [('company_id', 'in', companies)]

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_linked_counts(self):
        for lead in self:
            for model, field in (('jakh.project.contract', 'jakh_linked_contract_count'),
                                 ('project.project', 'jakh_linked_project_count')):
                target = self.env[model]
                lead[field] = target.search_count(lead._jakh_linked_domain(model)) if lead.id and target.has_access('read') else 0

    def _jakh_open_linked(self, model, title):
        domain = self._jakh_linked_domain(model)
        target = self.env[model]
        target.check_access('read')
        records = target.search(domain, limit=2)
        action = {'type': 'ir.actions.act_window', 'name': title, 'res_model': model,
                  'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': domain, 'context': {'create': False}, 'target': 'current'}
        if len(records) == 1:
            action.update(view_mode='form', views=[(False, 'form')], res_id=records.id)
        return action

    def action_jakh_linked_contracts(self):
        return self._jakh_open_linked('jakh.project.contract', _('Project contracts'))

    def action_jakh_linked_projects(self):
        return self._jakh_open_linked('project.project', _('Awarded projects'))


class SalesTeamMember(models.Model):
    _inherit = 'crm.team.member'

    def _get_lead_from_date(self, date_from, active_test=False):
        # An invoice or survey links to its sales team: a reader without rights to leads opens it, without lead counts.
        if self.env['crm.lead'].has_access('read'):
            return super()._get_lead_from_date(date_from, active_test=active_test)
        return {}
