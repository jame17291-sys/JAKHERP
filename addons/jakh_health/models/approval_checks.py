"""Company-scoped approval findings."""
from collections import defaultdict

from odoo import models
from odoo.tools.translate import LazyTranslate

from ..lib import registry as R

_lt = LazyTranslate(__name__)


def _scope_covers(first, later):
    return (
        (not first.project_ids or bool(later.project_ids) and later.project_ids <= first.project_ids)
        and first.amount_min <= later.amount_min
        and (not first.amount_max or bool(later.amount_max) and first.amount_max >= later.amount_max)
    )


class HealthApprovalChecks(models.AbstractModel):
    _inherit = 'jakh.health.check'

    def _jakh_health_checks(self):
        return super()._jakh_health_checks() + [
            R.Check('B1', 'approvals', 'high', _lt('Active rules without steps'), '_check_empty_rules'),
            R.Check('B2', 'approvals', 'high', _lt('Rules permitting submitter approval'), '_check_submitter_rules'),
            R.Check('B3', 'approvals', 'high', _lt('Pending requests without eligible approvers'), '_check_unassigned_requests'),
            R.Check('B4', 'approvals', 'medium', _lt('Overdue pending approvals'), '_check_overdue_requests'),
            R.Check('B5', 'approvals', 'medium', _lt('Approval rules shadowed by earlier rules'), '_check_shadowed_rules'),
            R.Check('B6', 'approvals', 'high', _lt('Active delegations with ineligible stand-ins'), '_check_delegations'),
        ]

    def _approval_rules(self, company, domain=()):
        return self.env['jakh.approval.rule'].search(
            [('active', '=', True), ('company_id', '=', company.id), *domain], order='sequence, id')

    def _check_empty_rules(self, context):
        rules = self._approval_rules(context.company, [('step_ids', '=', False)])
        return R.found(R.Item(rule._name, rule.id) for rule in rules)

    def _check_submitter_rules(self, context):
        rules = self._approval_rules(context.company, [('separate_submitter', '=', False)])
        return R.found(R.Item(rule._name, rule.id) for rule in rules)

    def _pending_requests(self, company, domain=(), order='id'):
        return self.env['jakh.approval.request'].search(
            [('company_id', '=', company.id), ('state', '=', 'pending'), *domain], order=order)

    def _request_can_be_approved(self, request, company):
        if not request.step_id or request.res_model not in self.env:
            return False
        record = request._record()
        if not record or record._jakh_approval_company() != company:
            return False
        final = request.step_id == request.rule_id.step_ids.sorted()[-1:]
        return any(
            user.active and not user.share and company in user.company_ids
            and record.with_user(user).has_access('read')
            and (not final or record._jakh_approval_holds_rights(user))
            for user in request._current_approvers()
        )

    def _check_unassigned_requests(self, context):
        return R.found(R.Item(request._name, request.id, amount=request.amount)
                       for request in self._pending_requests(context.company)
                       if not self._request_can_be_approved(request, context.company))

    def _check_overdue_requests(self, context):
        requests = self._pending_requests(context.company, [('step_deadline', '<', context.today)],
                                          order='step_deadline, id')
        return R.found(R.Item(request._name, request.id, amount=request.amount,
                              facts={'days_overdue': (context.today - request.step_deadline).days})
                       for request in requests)

    def _check_shadowed_rules(self, context):
        earlier = defaultdict(list)
        items = []
        for rule in self._approval_rules(context.company):
            rules = earlier[rule.document_model]
            covering = next((first for first in rules if _scope_covers(first, rule)), None)
            if covering:
                items.append(R.Item(rule._name, rule.id, facts={'earlier_rule_id': covering.id}))
            else:
                rules.append(rule)
        return R.found(items)

    def _check_delegations(self, context):
        company = context.company
        delegations = self.env['jakh.approval.delegation'].search([
            ('active', '=', True), ('date_from', '<=', context.today), ('date_to', '>=', context.today),
            ('user_id.company_ids', 'in', company.ids),
        ], order='id')
        return R.found(R.Item(delegation._name, delegation.id) for delegation in delegations
                       if self._delegation_is_ineligible(delegation, company))

    def _delegation_is_ineligible(self, delegation, company):
        delegate = delegation.delegate_id
        if not delegate.active or delegate.share or delegate == delegation.user_id or company not in delegate.company_ids:
            return True
        for name, steps in delegation._jakh_named_steps(company=company).items():
            model = self.env[name]
            if not model.with_user(delegate).has_access('read'):
                return True
            if any(step == step.rule_id.step_ids.sorted()[-1:] for step in steps):
                if not model._jakh_approval_holds_rights(delegate):
                    return True
        return False
