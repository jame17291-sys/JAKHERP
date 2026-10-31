"""Persistent report datasets (R2, 31 October 2026): what dashboards, pivots and later the month-end
pack read, beside the point-in-time reports (CVR, BOQ & building cost report).

- ``jakh.project.cost.analysis`` (C02): budget, commitment, receipt, actual, certified and billed
  per project, WBS line, BOQ item, cost type, cost source and month. A read-only SQL view over the
  WBS budget, its budget lines and the project-control ledger; it reconciles to the CVR:
  * budget = the WBS budgets plus approved budget revisions, the CVR's revised budget. What budget
    lines do not break down, and revisions without a cost type, are the "Not by cost type" bucket
    (critique 30). Original budgets are dated in the month their WBS line was created.
  * commitment, receipt, actual, certified and billed = the ledger facts of each kind.
  * Facts recorded before 31 October 2026 have no cost source. The view derives one from their
    source document (critique 20); the ledger itself is never rewritten. A requisition cancelled
    before then released its commitment without a cost type, under the requisition: it takes the
    cost type and source of the commitment its key names, so the two net to nothing.
- ``jakh.project.portfolio.summary`` (E01): one stored row per active project with the portfolio
  figures of the dashboard, from the same calculation (``jakh.construction.control._summaries``).
  The hourly threshold evaluation refreshes it.

Amounts need financial-data rights; rows follow the ledger's company and project rules.
"""
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import SQL

from odoo.addons.jakh_core.models.budget_lines import COST_SOURCES, COST_TYPES
from .procurement import FINANCIAL, require_role

_logger = logging.getLogger(__name__)
NOT_BY_TYPE = ('unallocated', 'Not by cost type')
# The commitment a requisition's cancellation released, for facts ``e`` recorded before 31 October
# 2026: the release names the requisition and has no cost type, but its key names the cost line, and
# the commitment of that line is keyed by it (procurement.py). Joined as ``orig``.
RELEASED_COMMITMENT = SQL("""LEFT JOIN jakh_project_control_entry orig
                         ON e.cost_source IS NULL AND e.source_model = 'jakh.purchase.request' AND orig.company_id = e.company_id
                        AND orig.source_key = 'jakh.purchase.request.cost:'
                            || substring(e.source_key FROM ':commitment_reversal:([0-9]+)$') || ':approved_commitment'""")


def flush_fields(model):
    """The source fields an SQL report reads (its ``_depends``), flushed before each query."""
    return [model.env[name]._fields[field] for name, field_names in model._depends.items() for field in field_names]


class ProjectCostAnalysis(models.Model):
    _name = 'jakh.project.cost.analysis'
    _description = 'Project cost analysis'
    _auto = False
    _order = 'date desc, project_id, wbs_id'
    _depends = {
        'jakh.project.control.entry': ['company_id', 'project_id', 'wbs_id', 'contract_line_id', 'entry_type', 'cost_type',
                                       'cost_source', 'amount', 'date', 'source_model', 'source_id', 'source_key'],
        'jakh.wbs': ['company_id', 'project_id', 'budget_amount', 'create_date'],
        'jakh.wbs.budget.line': ['wbs_id', 'cost_type', 'amount'],
        # Source documents of facts recorded before 31 October 2026, read for their cost source.
        'jakh.project.actual.feed': ['actual_type'],
        'stock.move': ['purchase_line_id'],
        'account.move.line': ['purchase_line_id'],
        'jakh.purchase.request.cost': ['line_id'],
        'jakh.purchase.request.line': ['product_id'],
        'purchase.order.line': ['product_id'],
        'product.product': ['product_tmpl_id'],
        'product.template': ['type'],
    }

    company_id = fields.Many2one('res.company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', readonly=True)
    is_prelims = fields.Boolean(related='wbs_id.jakh_is_prelims', string='Preliminaries')
    contract_line_id = fields.Many2one('jakh.project.contract.line', string='BOQ item', readonly=True)
    cost_type = fields.Selection(COST_TYPES + [NOT_BY_TYPE], string='Cost type', readonly=True,
                                 help='Not by cost type: budget its budget lines do not break down, revisions without a cost type, '
                                      'costs recorded without one, and revenue.')
    cost_source = fields.Selection(COST_SOURCES, string='Cost source', readonly=True,
                                   help='Where the cost comes from. Costs recorded before 31 October 2026 show the source read '
                                        'from their source document. Budget and revenue have none.')
    date = fields.Date(string='Month', readonly=True)
    budget = fields.Monetary(string='Revised budget', readonly=True, groups=FINANCIAL,
                             help='Budget plus approved budget revisions, as the cost report (CVR) shows it.')
    commitment = fields.Monetary(string='Committed', readonly=True, groups=FINANCIAL)
    receipt = fields.Monetary(string='Received', readonly=True, groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', readonly=True, groups=FINANCIAL)
    certified = fields.Monetary(string='Certified revenue', readonly=True, groups=FINANCIAL)
    billed = fields.Monetary(string='Billed revenue', readonly=True, groups=FINANCIAL)

    @property
    def _table_sql(self):
        # Row ids come from one source row of each group: ledger facts keep their id, budget lines
        # take even negatives and the unbroken-down part of a WBS budget odd negatives.
        return SQL("""(
            WITH facts AS (
                SELECT e.id::bigint AS row_id, e.company_id, e.project_id, e.wbs_id, e.contract_line_id,
                       COALESCE(e.cost_type, orig.cost_type, 'unallocated') AS cost_type,
                       CASE WHEN e.entry_type NOT IN ('commitment', 'receipt', 'actual_cost') THEN NULL
                            WHEN e.cost_source IS NOT NULL THEN e.cost_source
                            WHEN orig.cost_source IS NOT NULL THEN orig.cost_source
                            WHEN e.source_model = 'jakh.project.actual.feed'
                                 THEN CASE WHEN feed.actual_type = 'plant' THEN 'internal_hire' ELSE 'labour' END
                            WHEN e.source_model = 'jakh.cost.allocation.line' THEN 'overhead'
                            WHEN e.source_model = 'jakh.landed.cost.line' THEN 'purchase'
                            WHEN e.source_model = 'stock.move' AND sm.purchase_line_id IS NULL THEN 'stock_issue'
                            WHEN starts_with(e.source_model, 'jakh.subcontract.') OR COALESCE(e.cost_type, orig.cost_type) = 'subcontract'
                                 THEN 'subcontract'
                            WHEN COALESCE(e.cost_type, orig.cost_type) = 'equipment' AND pt.type = 'service' THEN 'hire_in'
                            WHEN e.source_model IN ('purchase.order.line', 'stock.move', 'account.move.line', 'jakh.purchase.request.cost')
                                 OR orig.id IS NOT NULL THEN 'purchase'
                            ELSE 'other' END AS cost_source,
                       date_trunc('month', e.date)::date AS date,
                       CASE WHEN e.entry_type = 'budget_revision' THEN e.amount ELSE 0 END AS budget,
                       CASE WHEN e.entry_type = 'commitment' THEN e.amount ELSE 0 END AS commitment,
                       CASE WHEN e.entry_type = 'receipt' THEN e.amount ELSE 0 END AS receipt,
                       CASE WHEN e.entry_type = 'actual_cost' THEN e.amount ELSE 0 END AS actual,
                       CASE WHEN e.entry_type = 'certified_revenue' THEN e.amount ELSE 0 END AS certified,
                       CASE WHEN e.entry_type = 'billed_revenue' THEN e.amount ELSE 0 END AS billed
                  FROM jakh_project_control_entry e
                  LEFT JOIN jakh_project_actual_feed feed
                         ON e.cost_source IS NULL AND e.source_model = 'jakh.project.actual.feed' AND feed.id = e.source_id
                  LEFT JOIN stock_move sm ON e.cost_source IS NULL AND e.source_model = 'stock.move' AND sm.id = e.source_id
                  LEFT JOIN account_move_line aml
                         ON e.cost_source IS NULL AND e.source_model = 'account.move.line' AND aml.id = e.source_id
                  %(released)s
                  LEFT JOIN jakh_purchase_request_cost rc
                         ON e.cost_source IS NULL AND rc.id = CASE WHEN e.source_model = 'jakh.purchase.request.cost' THEN e.source_id
                                                                   ELSE orig.source_id END
                  LEFT JOIN jakh_purchase_request_line rl ON rl.id = rc.line_id
                  LEFT JOIN purchase_order_line pol
                         ON e.cost_source IS NULL AND pol.id = CASE WHEN e.source_model = 'purchase.order.line' THEN e.source_id
                                                                    ELSE COALESCE(sm.purchase_line_id, aml.purchase_line_id) END
                  LEFT JOIN product_product pp ON pp.id = COALESCE(pol.product_id, rl.product_id)
                  LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                 WHERE e.entry_type IN ('budget_revision', 'commitment', 'receipt', 'actual_cost', 'certified_revenue', 'billed_revenue')
            ), lines AS (
                SELECT wbs_id, SUM(amount) AS amount FROM jakh_wbs_budget_line GROUP BY wbs_id
            ), budgets AS (
                SELECT -2 * bl.id::bigint AS row_id, w.company_id, w.project_id, w.id AS wbs_id, NULL::integer AS contract_line_id,
                       bl.cost_type::varchar AS cost_type, NULL::varchar AS cost_source,
                       date_trunc('month', w.create_date)::date AS date, COALESCE(bl.amount, 0) AS budget
                  FROM jakh_wbs_budget_line bl
                  JOIN jakh_wbs w ON w.id = bl.wbs_id
                 UNION ALL
                SELECT -(2 * w.id::bigint + 1), w.company_id, w.project_id, w.id, NULL::integer, 'unallocated', NULL::varchar,
                       date_trunc('month', w.create_date)::date, COALESCE(w.budget_amount, 0) - COALESCE(lines.amount, 0)
                  FROM jakh_wbs w
                  LEFT JOIN lines ON lines.wbs_id = w.id
                 WHERE COALESCE(w.budget_amount, 0) <> COALESCE(lines.amount, 0)
            ), source_rows AS (
                SELECT row_id, company_id, project_id, wbs_id, contract_line_id, cost_type, cost_source, date,
                       budget, commitment, receipt, actual, certified, billed
                  FROM facts
                 UNION ALL
                SELECT row_id, company_id, project_id, wbs_id, contract_line_id, cost_type, cost_source, date,
                       budget, 0, 0, 0, 0, 0
                  FROM budgets
            )
            SELECT MIN(row_id) AS id, company_id, project_id, wbs_id, contract_line_id, cost_type, cost_source, date,
                   SUM(budget) AS budget, SUM(commitment) AS commitment, SUM(receipt) AS receipt, SUM(actual) AS actual,
                   SUM(certified) AS certified, SUM(billed) AS billed
              FROM source_rows
             GROUP BY company_id, project_id, wbs_id, contract_line_id, cost_type, cost_source, date
        )""", released=RELEASED_COMMITMENT, to_flush=flush_fields(self))


class ProjectPortfolioSummary(models.Model):
    _name = 'jakh.project.portfolio.summary'
    _description = 'Project portfolio summary'
    _order = 'company_id, project_id'
    _check_company_auto = True

    project_id = fields.Many2one('project.project', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    as_of = fields.Date(string='As of', readonly=True)
    refreshed_at = fields.Datetime(string='Refreshed', readonly=True)
    revised_budget = fields.Monetary(readonly=True, groups=FINANCIAL, help='Budget plus approved budget revisions.')
    committed = fields.Monetary(readonly=True, groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', readonly=True, groups=FINANCIAL)
    forecast = fields.Monetary(string='Forecast at completion', readonly=True, groups=FINANCIAL,
                               help='Latest approved WBS forecasts; lines without one count at their revised budget.')
    contract_value = fields.Monetary(string='Revised contract value', readonly=True, groups=FINANCIAL)
    certified = fields.Monetary(readonly=True, groups=FINANCIAL)
    billed = fields.Monetary(readonly=True, groups=FINANCIAL)
    margin = fields.Monetary(string='Forecast margin', readonly=True, groups=FINANCIAL,
                             help='Revised contract value minus forecast at completion.')
    original_margin = fields.Monetary(string='Original margin', readonly=True, groups=FINANCIAL, help='Original contract value minus original budget.')
    fade = fields.Monetary(string='Margin fade (−) or gain (+)', readonly=True, groups=FINANCIAL,
                           help='Forecast margin minus original margin. Negative: the project is expected to earn less than tendered.')
    margin_percent = fields.Float(string='Forecast margin %', readonly=True, groups=FINANCIAL, aggregator=False, digits=(16, 2))
    cpi = fields.Float(string='CPI', readonly=True, groups=FINANCIAL, aggregator=False, digits=(16, 4),
                       help='Earned value / actual cost of the whole project; 0 while there is no actual cost.')
    spi = fields.Float(string='SPI', readonly=True, groups=FINANCIAL, aggregator=False, digits=(16, 4),
                       help='Earned value / planned value of the whole project; 0 while there is no planned value.')
    physical_percent = fields.Float(string='Physical progress %', readonly=True, aggregator=False, digits=(16, 2),
                                    help='Budget-weighted accepted progress; 0 while a funded WBS line has none.')
    open_alerts = fields.Integer(string='Open exceptions', readonly=True)

    _project_once = models.Constraint('UNIQUE(project_id)', 'A project has one portfolio summary.')

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(self.env._('The portfolio summary is refreshed from project control, not entered.'))

    def write(self, vals):
        raise AccessError(self.env._('The portfolio summary is refreshed from project control, not entered.'))

    def unlink(self):
        if self.env.su:
            return super().unlink()
        raise AccessError(self.env._('The portfolio summary is refreshed from project control, not entered.'))

    @api.model
    def _jakh_refresh(self):
        """Recalculate every active project of every company. Server bookkeeping run by the hourly threshold
        evaluation (or a manager's refresh): it reads the same figures as the dashboard portfolio for all
        projects and writes only this summary; who may read a row is decided by its own rules."""
        now = fields.Datetime.now()
        as_of = fields.Date.context_today(self)
        Summary, Control = self.sudo(), self.env['jakh.construction.control'].sudo()
        Alert = self.env['jakh.project.threshold.alert'].sudo()
        existing = {row.project_id.id: row for row in Summary.search([])}
        kept = set()
        for company in self.env['res.company'].sudo().search([]):
            projects = self.env['project.project'].sudo().search([('company_id', '=', company.id), ('active', '=', True)])
            if not projects:
                continue
            summaries = Control.with_context(allowed_company_ids=company.ids)._summaries(projects, as_of)
            alerts = dict(Alert._read_group([('project_id', 'in', projects.ids), ('state', 'in', ['open', 'escalated'])],
                                            ['project_id'], ['__count']))
            for project in projects:
                totals = summaries[project.id]
                original_margin = totals['original_revenue'] - totals['original_budget']
                values = {
                    'project_id': project.id, 'company_id': company.id, 'as_of': as_of, 'refreshed_at': now,
                    'revised_budget': totals['revised_budget'], 'committed': totals['commitments'], 'actual': totals['actual_cost'],
                    'forecast': totals['forecast_final_cost'], 'contract_value': totals['revised_revenue'],
                    'certified': totals['certified_revenue'], 'billed': totals['billed_revenue'], 'margin': totals['forecast_margin'],
                    'original_margin': original_margin, 'fade': totals['forecast_margin'] - original_margin,
                    'margin_percent': (totals['forecast_margin'] / totals['revised_revenue'] * 100) if totals['revised_revenue'] > 0 else 0.0,
                    'cpi': totals['cost_performance_index'] or 0.0, 'spi': totals['schedule_performance_index'] or 0.0,
                    'physical_percent': totals['physical_percent'] or 0.0, 'open_alerts': alerts.get(project, 0),
                }
                row = existing.get(project.id)
                if row:
                    super(ProjectPortfolioSummary, row).write(values)
                else:
                    super(ProjectPortfolioSummary, Summary).create([values])
                kept.add(project.id)
        stale = Summary.browse([row.id for project_id, row in existing.items() if project_id not in kept])
        stale.unlink()
        return len(kept)

    def action_refresh_now(self):
        """Refresh at once rather than at the next hourly run (directors and finance). A list-header
        button: the client calls it on the selected rows, often none, so it is not an api.model method."""
        require_role(self.env, ['group_manager', 'group_finance'])
        count = self._jakh_refresh()
        self.env['jakh.audit.event']._append(self.env.company, 'portfolio_summary.refreshed', self.env.company, {'projects': count})
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}


class ProjectThresholdPolicy(models.Model):
    _inherit = 'jakh.project.threshold.policy'

    @api.model
    def _cron_evaluate(self):
        super()._cron_evaluate()
        # The portfolio summary follows the same hourly run, after the exceptions it counts.
        try:
            with self.env.cr.savepoint():
                self.env['jakh.project.portfolio.summary']._jakh_refresh()
        except Exception:
            _logger.exception('JAKH portfolio summary could not be refreshed')
