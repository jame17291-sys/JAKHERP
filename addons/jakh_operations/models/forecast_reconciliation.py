"""Reconcile new forecasts without rewriting previously approved cost facts."""
import math

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

from .procurement import FINANCIAL, lock_records, require_role
from .project_control import ProjectForecast as OriginalForecast
from .execution_controls import _has_server_defaults


class ProjectForecast(models.Model):
    _inherit = 'jakh.project.forecast'

    remaining_committed_cost = fields.Monetary(groups=FINANCIAL,
        help='Reviewed cost still to be incurred on approved purchase and subcontract commitments. Exclude amounts already included in actual cost.')
    remaining_uncommitted_cost = fields.Monetary(groups=FINANCIAL,
        help='Reviewed cost of remaining work that is not covered by approved commitments.')
    risk_allowance = fields.Monetary(groups=FINANCIAL)
    commitment_adjustment_reason = fields.Text(groups=FINANCIAL,
        help='Explain any reduction below approved commitments less posted actual cost. That comparison is a minimum exposure check, not a supplier-by-supplier reconciliation.')
    actual_cost_snapshot = fields.Monetary(readonly=True, copy=False, groups=FINANCIAL)
    commitments_snapshot = fields.Monetary(readonly=True, copy=False, groups=FINANCIAL)
    breakdown_recorded = fields.Boolean(readonly=True, copy=False)
    current_actual_cost = fields.Monetary(compute='_compute_cost_basis', groups=FINANCIAL)
    current_commitments = fields.Monetary(compute='_compute_cost_basis', groups=FINANCIAL)

    _server_fields = OriginalForecast._server_fields | {
        'actual_cost_snapshot', 'commitments_snapshot', 'breakdown_recorded',
    }

    @api.model_create_multi
    def create(self, values_list):
        if _has_server_defaults(self.env, self._server_fields):
            raise AccessError(_('Forecast snapshots and workflow values cannot be supplied through defaults.'))
        return super().create(values_list)

    @api.depends('wbs_id', 'as_of_date')
    def _compute_cost_basis(self):
        Entry = self.env['jakh.project.control.entry']
        for row in self:
            row.current_actual_cost = float(Entry._sum(row.wbs_id, ['actual_cost'], row.as_of_date)) if row.wbs_id else 0
            row.current_commitments = float(Entry._sum(row.wbs_id, ['commitment'], row.as_of_date)) if row.wbs_id else 0

    @api.onchange('remaining_committed_cost', 'remaining_uncommitted_cost', 'risk_allowance', 'wbs_id', 'as_of_date')
    def _onchange_remaining_costs(self):
        for row in self:
            if row.state == 'draft' and row.wbs_id:
                row.forecast_final_cost = (row.current_actual_cost + row.remaining_committed_cost
                    + row.remaining_uncommitted_cost + row.risk_allowance)

    def _reconciled_cost_basis(self):
        self.ensure_one()
        Entry = self.env['jakh.project.control.entry']
        actual = float(Entry._sum(self.wbs_id, ['actual_cost'], self.as_of_date))
        committed = float(Entry._sum(self.wbs_id, ['commitment'], self.as_of_date))
        components = (self.remaining_committed_cost, self.remaining_uncommitted_cost, self.risk_allowance)
        if not all(math.isfinite(value) and value >= 0 for value in components):
            raise ValidationError(_('Remaining costs and risk allowance must be finite, non-negative amounts.'))
        if not math.isfinite(self.forecast_final_cost) or self.currency_id.compare_amounts(
                self.forecast_final_cost, actual + sum(components)):
            raise UserError(_('Forecast final cost must equal posted actual cost plus remaining committed cost, remaining uncommitted cost and risk allowance.'))
        minimum_exposure = max(0, committed - max(0, actual))
        if (self.currency_id.compare_amounts(self.remaining_committed_cost, minimum_exposure) < 0
                and not (self.commitment_adjustment_reason or '').strip()):
            raise UserError(_('Explain why remaining committed cost is below approved commitments less posted actual cost. Reconcile the purchase and subcontract balances before submission.'))
        return actual, committed

    def action_submit(self):
        require_role(self.env, ['group_manager', 'group_project_manager', 'group_finance', 'group_planner'])
        for row in self:
            lock_records(row); lock_records(row.wbs_id, budget=True)
            if row.state != 'draft':
                raise UserError(_('Only draft forecasts can be submitted.'))
            actual, committed = row._reconciled_cost_basis()
            super(ProjectForecast, row).action_submit()
            row._transition(actual_cost_snapshot=actual, commitments_snapshot=committed, breakdown_recorded=True)
        return True

    def action_approve(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self:
            lock_records(row); lock_records(row.wbs_id, budget=True)
            if row.state == 'approved':
                continue
            if not row.breakdown_recorded:
                raise UserError(_('This forecast has no submitted cost breakdown. Reject it and submit a reconciled revision.'))
            actual, committed = row._reconciled_cost_basis()
            if (row.currency_id.compare_amounts(actual, row.actual_cost_snapshot)
                    or row.currency_id.compare_amounts(committed, row.commitments_snapshot)):
                raise UserError(_('Actual cost or commitments changed after submission. Reject this forecast and submit a fresh reconciliation.'))
            super(ProjectForecast, row).action_approve()
        return True
