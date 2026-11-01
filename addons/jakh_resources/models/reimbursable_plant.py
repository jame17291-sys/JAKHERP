"""Company plant on reimbursable contract items (1 November 2026, plan M2; critique 49).

A reimbursable contract item is certified for its actual cost plus markup (jakh_operations
contract_measurement.py). Plant the company owns or leases reaches that cost through internal hire charges
priced at internal cost rates, which are never billed to a client. Such plant is billed instead at the client
rate of the internal rate card its charge was priced with, kept on the charge: the booking's card, frozen at
allocation, or for returnable items the card of their product category in force on the charge's first day.
Cards approved, retired or added later change nothing already charged. A charge is billed as its quantity at
the client rate plus its standby at the client standby rate, without markup (the client rate is the agreed
price). A correction charge is billed by its own quantity, so a credit lowers the bill; Finance's own cost
correction of a charge's feed is billed in proportion to the cost it corrects, so a credit of half the cost
takes half the client value off. Plant cost without a quantity at an agreed rate is not billed: a charge whose
card has no client rate (or prices another basis), a cost Finance set for a whole booking, a one-off charge for
tools, and plant feeds from before monthly charges (31 October 2026).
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
        if not feed:
            return None
        charge = feed._jakh_charge()
        if charge:
            return self._jakh_charge_client_value(charge)
        original = feed.correction_of_id._jakh_charge() if feed.correction_of_id else False
        if not original:
            return None
        # Finance's own correction of a charge's feed: its share of the cost it corrects, at that charge's client value.
        value = self._jakh_charge_client_value(original)
        if value is None or original.company_id.currency_id.is_zero(original.amount) or original.amount < 0:
            return None
        return original.company_id.currency_id.round(value * fact.amount / original.amount)

    def _jakh_charge_client_value(self, charge):
        """One charge at the client rates of the card it was priced with, or None when it is not billed."""
        charge = charge.sudo()
        if charge.amount_by_finance or charge.kind == 'assignment':
            return None
        # The card kept on the charge; charges prepared before it was kept take their booking's frozen card.
        rate = charge.rate_id or charge.assignment_id.rate_id
        if not rate or not rate.client_rate or rate.basis != charge.basis:
            return None
        return charge.company_id.currency_id.round(charge.quantity * rate.client_rate + charge.standby_quantity * (rate.client_standby_rate or 0))
