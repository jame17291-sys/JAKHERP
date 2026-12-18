"""Award navigation across installed estimating and operations modules."""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.addons.jakh_operations.models.process_navigation import _action, _count, _record
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, form_action


class EstimateProcessNavigation(models.Model):
    _inherit = 'jakh.estimate'

    jakh_process_intake_count = fields.Integer(string='BOQ intakes', compute='_compute_jakh_process_intakes', groups=FINANCIAL)

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_process_intakes(self):
        for row in self:
            row.jakh_process_intake_count = _count(row, 'jakh.boq.import.batch', [('estimate_id', '=', row.id)], financial=True)

    def action_jakh_process_intakes(self):
        return _action(self, 'jakh.boq.import.batch', self.env._('Reviewed BOQ workbook intake'), [('estimate_id', '=', self.id)], financial=True)

    def action_jakh_process_opportunity(self):
        self.ensure_one()
        self.check_access('read')
        opportunity = self.opportunity_id
        opportunity.check_access('read')
        if opportunity.company_id and opportunity.company_id != self.company_id:
            raise AccessError(self.env._('The opportunity must belong to the estimate company.'))
        return form_action(opportunity)

    def action_open_commercial_contract(self):
        # Navigation is a read operation. The existing handover action retains
        # its director approval requirement and all creation/state checks.
        return _record(self, self.commercial_contract_id, financial=True)


class BoqIntakeProcessNavigation(models.Model):
    _inherit = 'jakh.boq.import.batch'

    def action_jakh_process_estimate(self):
        return _record(self, self.estimate_id, financial=True)


class SaleProcessNavigation(models.Model):
    _inherit = 'sale.order'

    def action_jakh_process_estimate(self):
        return _record(self, self.jakh_estimate_id, financial=True)

    def action_jakh_process_project(self):
        self.ensure_one()
        self.check_access('read')
        estimate = self.jakh_estimate_id
        estimate.check_access('read')
        return _record(self, estimate.project_id, financial=True)


class ProjectProcessNavigation(models.Model):
    _inherit = 'project.project'

    def action_jakh_process_estimate(self):
        return _record(self, self.jakh_estimate_id, financial=True)


class ContractProcessNavigation(models.Model):
    _inherit = 'jakh.project.contract'

    def action_jakh_process_estimate(self):
        return _record(self, self.jakh_estimate_id, financial=True)
