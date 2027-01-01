"""Documents routed through JAKH approval rules (30 October 2026).

Each binding names the document's own approver groups (the last rule step must be one of
them), its waiting states, the amount and project rules match on, and whether it can be
rejected or returned. Documents with no matching rule keep their existing approval.
"""
from odoo import api, models

MANAGER, FINANCE, PROJECT_MANAGER = 'jakh_core.group_manager', 'jakh_core.group_finance', 'jakh_core.group_project_manager'
TECHNICAL, COMMERCIAL = 'jakh_core.group_technical', 'jakh_core.group_commercial'


def binding(groups, sequence, amount=None, reject=False, waiting=('submitted',), project='project_id', **extra):
    return {'groups': groups, 'waiting': waiting, 'amount': amount, 'project': project, 'reject': reject,
            'return': None, 'sequence': sequence, **extra}


class PurchaseRequest(models.Model):
    _name = 'jakh.purchase.request'
    _inherit = ['jakh.approval.mixin', 'jakh.purchase.request']
    _jakh_approval = binding((MANAGER, PROJECT_MANAGER, FINANCE), 10, amount=True)

    def _jakh_approval_amount(self):
        """Priced value of the requisition: quantity × approved unit price of every line."""
        self.ensure_one()
        return sum(cost.line_id.quantity * cost.unit_price for cost in self.sudo().cost_ids)

    def _jakh_approval_conditions(self):
        # Critique 12 of the plant plan: the need of a requisition raised for an approved equipment or tool
        # request was approved there, so its rule can skip the project manager and keep the price approval.
        _ = self.env._
        direct = _('Raised directly, not for an approved request')
        from_request = _('Raised for an approved equipment or tool request')
        return [('requisition_direct', direct), ('requisition_from_request', from_request)]

    def _jakh_approval_step_applies(self, code):
        if code == 'requisition_direct':
            return not self.sudo().jakh_need_approved
        if code == 'requisition_from_request':
            return self.sudo().jakh_need_approved
        return super()._jakh_approval_step_applies(code)

    def _jakh_approval_submitter(self):
        event = self.env['jakh.audit.event'].sudo().search(
            [('resource_model', '=', self._name), ('resource_id', '=', self.id), ('operation', '=', 'requisition.submitted')],
            order='id desc', limit=1)
        return event.actor_id or super()._jakh_approval_submitter()


class PurchaseRequestLine(models.Model):
    _inherit = 'jakh.purchase.request.line'

    def write(self, values):
        result = super().write(values)
        if 'quantity' in values:
            self.request_id._jakh_refresh_approval()
        return result

    def unlink(self):
        requests = self.request_id
        result = super().unlink()
        requests._jakh_refresh_approval()
        return result


class PurchaseRequestCost(models.Model):
    """Quantities can be submitted before they are priced: the approval rule follows the price when it comes."""
    _inherit = 'jakh.purchase.request.cost'

    @api.model_create_multi
    def create(self, values_list):
        costs = super().create(values_list)
        costs.line_id.request_id._jakh_refresh_approval()
        return costs

    def write(self, values):
        result = super().write(values)
        if 'unit_price' in values:
            self.line_id.request_id._jakh_refresh_approval()
        return result

    def unlink(self):
        requests = self.line_id.request_id
        result = super().unlink()
        requests._jakh_refresh_approval()
        return result


class Variation(models.Model):
    _name = 'jakh.project.variation'
    _inherit = ['jakh.approval.mixin', 'jakh.project.variation']
    # A variation is approved once priced, so its route starts at pricing.
    _jakh_approval = binding((MANAGER, FINANCE), 20, amount='amount', reject=True, waiting=('priced',))

    def action_price(self):
        result = super().action_price()
        self.filtered(lambda row: row.state == 'priced')._jakh_start_approval()
        return result


class BudgetRevision(models.Model):
    _name = 'jakh.project.budget.revision'
    _inherit = ['jakh.approval.mixin', 'jakh.project.budget.revision']
    _jakh_approval = binding((MANAGER, FINANCE), 30, amount='proposed_budget', reject=True)


class Forecast(models.Model):
    _name = 'jakh.project.forecast'
    _inherit = ['jakh.approval.mixin', 'jakh.project.forecast']
    _jakh_approval = binding((MANAGER, FINANCE), 35, amount='forecast_final_cost', reject=True)


class CashForecast(models.Model):
    _name = 'jakh.project.cash.forecast'
    _inherit = ['jakh.approval.mixin', 'jakh.project.cash.forecast']
    _jakh_approval = binding((MANAGER, FINANCE), 36, amount='amount', reject=True)


class MaterialRequest(models.Model):
    _name = 'jakh.material.request'
    _inherit = ['jakh.approval.mixin', 'jakh.material.request']
    _jakh_approval = binding((MANAGER, PROJECT_MANAGER), 40)


class MaterialReturn(models.Model):
    _name = 'jakh.material.return'
    _inherit = ['jakh.approval.mixin', 'jakh.material.return']
    _jakh_approval = binding((MANAGER, PROJECT_MANAGER), 41, reject=True)


class ContractBoqRevision(models.Model):
    _name = 'jakh.contract.boq.revision'
    _inherit = ['jakh.approval.mixin', 'jakh.contract.boq.revision']
    _jakh_approval = binding((MANAGER, FINANCE), 50, reject=True)


class BoqLocationBudget(models.Model):
    _name = 'jakh.boq.location.budget'
    _inherit = ['jakh.approval.mixin', 'jakh.boq.location.budget']
    _jakh_approval = binding((MANAGER, FINANCE), 51, reject=True)


class PaymentCertificate(models.Model):
    # Certificates keep their own review route (contract settings); listed in My Approvals.
    _name = 'jakh.payment.certificate'
    _inherit = ['jakh.approval.mixin', 'jakh.payment.certificate']
    _jakh_approval = binding((MANAGER, FINANCE, TECHNICAL, COMMERCIAL), 55, amount='net_before_tax', reject=True,
                             project='contract_id.project_id', rules=False)


class ContractCashDocument(models.Model):
    _name = 'jakh.contract.cash.document'
    _inherit = ['jakh.approval.mixin', 'jakh.contract.cash.document']
    _jakh_approval = binding((MANAGER, FINANCE), 60, amount='amount')


class FinalAccount(models.Model):
    _name = 'jakh.project.final.account'
    _inherit = ['jakh.approval.mixin', 'jakh.project.final.account']
    _jakh_approval = binding((MANAGER,), 65, amount='certified_gross')


class ServiceEntry(models.Model):
    _name = 'jakh.subcontract.service.entry'
    _inherit = ['jakh.approval.mixin', 'jakh.subcontract.service.entry']
    _jakh_approval = binding((MANAGER, FINANCE), 70, amount='value_amount', reject=True)


class SubcontractAmendment(models.Model):
    _name = 'jakh.subcontract.amendment'
    _inherit = ['jakh.approval.mixin', 'jakh.subcontract.amendment']
    _jakh_approval = binding((MANAGER, FINANCE), 71, amount='commitment_delta', reject=True)


class ServiceReversal(models.Model):
    _name = 'jakh.subcontract.service.reversal'
    _inherit = ['jakh.approval.mixin', 'jakh.subcontract.service.reversal']
    _jakh_approval = binding((MANAGER, FINANCE), 72, amount='reversed_amount', reject=True)


class SubcontractCertificate(models.Model):
    _name = 'jakh.subcontract.payment.certificate'
    _inherit = ['jakh.approval.mixin', 'jakh.subcontract.payment.certificate']
    _jakh_approval = binding((MANAGER, FINANCE), 73, amount='net_before_tax')


class SubcontractCashDocument(models.Model):
    _name = 'jakh.subcontract.cash.document'
    _inherit = ['jakh.approval.mixin', 'jakh.subcontract.cash.document']
    _jakh_approval = binding((MANAGER, FINANCE), 74, amount='amount')
