"""Project journey bar (30 October 2026): tender, estimate, contract, mobilisation, budget, procurement,
certified progress and cost, in order, each with its status and a link to its screen.

Mobilisation (1 November 2026, plan M3) follows the contract: done once the mobilisation plan is approved and
its pre-mobilisation tasks are done, or not applicable for a project from before mobilisation plans."""
from odoo import api, fields, models, _

from odoo.addons.jakh_estimate.models.tender import _journey


class Project(models.Model):
    _inherit = 'project.project'

    jakh_journey = fields.Json(string='Project journey', compute='_compute_jakh_journey')

    def _compute_jakh_journey(self):
        for project in self:
            if not project.id:
                project.jakh_journey = []
                continue
            env = self.env
            estimate = project.sudo().jakh_estimate_id
            lead = estimate.opportunity_id
            contracts = env['jakh.project.contract'].sudo().search([('project_id', '=', project.id)])
            active = contracts.filtered(lambda contract: contract.state == 'active')
            wbs = env['jakh.wbs'].sudo().search([('project_id', '=', project.id), ('jakh_is_summary', '=', False)])
            released = wbs.filtered(lambda row: row.state == 'released')
            requests = env['jakh.purchase.request'].sudo().search_count([('project_id', '=', project.id), ('state', 'in', ('approved', 'released'))])
            certificates = env['jakh.payment.certificate'].sudo().search_count([('contract_id', 'in', contracts.ids), ('state', 'in', ('approved', 'invoiced'))])
            costs = env['jakh.project.control.entry'].sudo().search_count([('project_id', '=', project.id), ('entry_type', '=', 'actual_cost')])
            mobilise = project._jakh_mobilisation_status()[0]
            plan = project._jakh_mobilisation_plan()
            mobilisation_detail = (_('Not applicable') if mobilise == 'na' else
                                   dict(plan._fields['state']._description_selection(env))[plan.state] if plan else '')
            steps = [
                ('tender', _('Tender'), bool(lead) or not estimate, lead.name if lead else (_('Direct award') if not estimate else '')),
                ('estimate', _('Estimate'), bool(estimate) and estimate.state in ('approved', 'handed_over'), estimate.name or _('None')),
                ('contract', _('Contract'), bool(active), _('%s active', len(active)) if contracts else ''),
                ('mobilisation', _('Mobilisation'), mobilise in ('done', 'na'), mobilisation_detail),
                ('budget', _('Budget released'), bool(wbs) and len(released) == len(wbs),
                 _('%(released)s of %(total)s WBS lines', released=len(released), total=len(wbs)) if wbs else ''),
                ('procurement', _('Procurement'), bool(requests), _('%s requisitions approved', requests) if requests else ''),
                ('progress', _('Certified progress'), bool(certificates), _('%s certificates', certificates) if certificates else ''),
                ('cost', _('Cost report'), bool(costs), _('%s cost entries', costs) if costs else ''),
            ]
            project.jakh_journey = _journey(steps)

    def action_jakh_journey(self, key):
        self.ensure_one()
        if key == 'tender' and self.sudo().jakh_estimate_id.opportunity_id:
            return {'type': 'ir.actions.act_window', 'res_model': 'crm.lead', 'res_id': self.sudo().jakh_estimate_id.opportunity_id.id,
                    'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}
        if key in ('tender', 'estimate') and self.sudo().jakh_estimate_id:
            return {'type': 'ir.actions.act_window', 'res_model': 'jakh.estimate', 'res_id': self.sudo().jakh_estimate_id.id,
                    'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}
        method = {'contract': 'action_jakh_process_contracts', 'budget': 'action_jakh_process_wbs',
                  'procurement': 'action_jakh_process_requests', 'progress': 'action_jakh_process_certificates'}.get(key)
        if method:
            return getattr(self, method)()
        if key == 'mobilisation':
            return self.action_jakh_mobilisation()
        if key == 'cost':
            return self.env['jakh.construction.report'].action_open_for_project(self.id)
        return False
