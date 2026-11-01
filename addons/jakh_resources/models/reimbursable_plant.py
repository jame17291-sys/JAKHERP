"""Company plant on reimbursable contract items (1 November 2026, plan M2; critique 49).

A reimbursable contract item is certified for its actual cost plus markup (jakh_operations
contract_measurement.py). Plant the company owns or leases reaches that cost through internal hire charges
priced at internal cost rates, which are never billed to a client. Such plant is billed instead at the client
rate of the internal rate card its charge was priced with: the booking's card, frozen at allocation, or for
returnable items the card of their product category in force on the charge's first day. A charge is billed as
its quantity at the client rate plus its standby at the client standby rate, without markup (the client rate is
the agreed price). A correction is billed by its own quantity, so a credit lowers the bill. Plant cost without a
quantity at an agreed rate is not billed: a charge whose card has no client rate, a cost Finance set for a whole
booking, a one-off charge for tools, Finance's own corrections of a charge's feed, and plant feeds from before
monthly charges (31 October 2026).
"""
from odoo import models


class ContractLineReimbursablePlant(models.Model):
    _inherit = 'jakh.project.contract.line'

    def _jakh_reimbursable_amounts(self, facts):
        plant = facts.filtered(lambda fact: fact.cost_source == 'internal_hire' or (
            not fact.cost_source and fact.source_model == 'jakh.project.actual.feed'
            and self.env['jakh.project.actual.feed'].sudo().browse(fact.source_id).exists().actual_type == 'plant'))
        cost, agreed, unbilled = super()._jakh_reimbursable_amounts(facts - plant)
        for fact in plant:
            value = self._jakh_client_value(fact)
            if value is None:
                unbilled |= fact
            else:
                agreed += value
        return cost, agreed, unbilled

    def _jakh_client_value(self, fact):
        """What the client is billed for one company plant fact at its card's client rates, or None."""
        if fact.source_model != 'jakh.project.actual.feed':
            return None
        feed = self.env['jakh.project.actual.feed'].sudo().browse(fact.source_id).exists()
        charge = feed._jakh_charge() if feed else False
        if not charge or charge.amount_by_finance or charge.kind == 'assignment':
            return None
        if charge.assignment_id:
            rate = charge.assignment_id.sudo().rate_id
        else:
            rate = self.env['jakh.equipment.rate'].sudo()._jakh_product_rate_for(charge.product_id, charge.company_id, charge.period_start)
        if not rate or not rate.client_rate:
            return None
        return charge.company_id.currency_id.round(charge.quantity * rate.client_rate + charge.standby_quantity * (rate.client_standby_rate or 0))
