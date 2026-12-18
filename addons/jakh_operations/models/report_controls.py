"""Audit and data-quality reports (R2, 31 October 2026). Read-only SQL views; nothing here posts,
files or changes a record.

- ``jakh.ledger.reconciliation`` (Z08, critique 31): per project and month, cost posted in the
  general ledger to the project's analytic account against the actual cost in the project-control
  ledger. A difference shows cost one of them has and the other has not, such as bills of direct
  purchase orders before 31 October 2026, or landed costs charged to projects before then, whose
  journal items had no analytic account. Labour charged from timesheets is listed apart: its
  journal carries no analytic distribution, because the timesheet already does.
- ``jakh.data.quality.issue`` (Z09, critique 59): records that reports cannot classify. Today:
  costs without a cost type (except a requisition's cancellation that cost reports net against
  its typed commitment) and released WBS budgets not broken down by cost type. Later slices
  add their checks through ``_jakh_quality_queries``: jakh_resources adds site diary plant not
  linked to a booked machine (plan E3); hire-ins without a hire order once hire-ins exist.
- ``jakh.vat.return.summary`` (F05, critique 59): tax-tagged amounts of posted journal items by
  box of the UAE VAT return (the VAT201 report definition that l10n_ae installs). Working figures
  for the accountant to check; the return itself is prepared and filed outside JAKH.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import SQL

from .procurement import FINANCIAL, form_action
from .report_datasets import RELEASED_COMMITMENT, flush_fields

EXPENSE_TYPES = ('expense', 'expense_direct_cost', 'expense_depreciation')
COST_FACTS = ('commitment', 'receipt', 'actual_cost', 'variation_cost')


def month_key(date_sql):
    """A number for a month, unique per year and month, for building stable report row ids."""
    return SQL("(EXTRACT(YEAR FROM %s)::bigint * 12 + EXTRACT(MONTH FROM %s)::bigint)", date_sql, date_sql)


class LedgerReconciliation(models.Model):
    _name = 'jakh.ledger.reconciliation'
    _description = 'Ledger-to-accounts reconciliation'
    _auto = False
    _order = 'date desc, project_id'
    _depends = {
        'account.move.line': ['analytic_distribution', 'balance', 'account_id', 'parent_state', 'date', 'company_id'],
        'jakh.project.control.entry': ['project_id', 'company_id', 'entry_type', 'amount', 'date', 'source_model', 'source_id'],
        'project.project': ['account_id', 'company_id'],
    }

    company_id = fields.Many2one('res.company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    date = fields.Date(string='Month', readonly=True)
    gl_cost = fields.Monetary(string='Posted to the project account', readonly=True, groups=FINANCIAL,
                              help='Posted journal items on expense accounts with the project\'s analytic account, at its share.')
    ledger_cost = fields.Monetary(string='Project-control actual cost', readonly=True, groups=FINANCIAL)
    timesheet_cost = fields.Monetary(string='Labour charged from timesheets', readonly=True, groups=FINANCIAL,
                                     help='Part of the project-control actual cost whose analytic cost is the timesheet itself, '
                                          'so its journal has none. Left out of the comparison.')
    difference = fields.Monetary(readonly=True, groups=FINANCIAL,
                                 help='Posted to the project account minus project-control actual cost (without timesheet labour). '
                                      'Positive: posted cost that project control does not have. Landed costs charged to projects '
                                      'before 31 October 2026 have no analytic account and show as a negative difference.')
    status = fields.Selection([('matched', 'Matched'), ('difference', 'Difference'), ('no_account', 'Project has no analytic account')],
                              readonly=True)

    @property
    def _table_sql(self):
        return SQL("""(
            WITH gl AS (
                SELECT p.id AS project_id, p.company_id, date_trunc('month', aml.date)::date AS date,
                       SUM(aml.balance * dist.share::numeric / 100) AS gl_cost, 0 AS ledger_cost, 0 AS timesheet_cost
                  FROM account_move_line aml
                  JOIN account_account account ON account.id = aml.account_id AND account.account_type IN %(expense)s
                 CROSS JOIN LATERAL jsonb_each_text(aml.analytic_distribution) AS dist(accounts, share)
                  JOIN project_project p ON p.account_id IS NOT NULL AND p.company_id = aml.company_id
                                        AND p.account_id::text = ANY(string_to_array(dist.accounts, ','))
                 WHERE aml.parent_state = 'posted' AND aml.analytic_distribution IS NOT NULL
                 GROUP BY p.id, p.company_id, date_trunc('month', aml.date)
            ), ledger AS (
                SELECT e.project_id, e.company_id, date_trunc('month', e.date)::date AS date, 0 AS gl_cost,
                       SUM(e.amount) AS ledger_cost,
                       SUM(CASE WHEN feed.source_system = 'timesheet' THEN e.amount ELSE 0 END) AS timesheet_cost
                  FROM jakh_project_control_entry e
                  LEFT JOIN jakh_project_actual_feed feed ON e.source_model = 'jakh.project.actual.feed' AND feed.id = e.source_id
                 WHERE e.entry_type = 'actual_cost'
                 GROUP BY e.project_id, e.company_id, date_trunc('month', e.date)
            ), joined AS (
                SELECT project_id, company_id, date, SUM(gl_cost) AS gl_cost, SUM(ledger_cost) AS ledger_cost,
                       SUM(timesheet_cost) AS timesheet_cost
                  FROM (SELECT * FROM gl UNION ALL SELECT * FROM ledger) AS both_sides
                 GROUP BY project_id, company_id, date
            )
            SELECT joined.project_id::bigint * 100000 + %(month)s AS id, joined.project_id, joined.company_id, joined.date,
                   joined.gl_cost, joined.ledger_cost, joined.timesheet_cost,
                   joined.gl_cost - (joined.ledger_cost - joined.timesheet_cost) AS difference,
                   CASE WHEN p.account_id IS NULL THEN 'no_account'
                        WHEN ABS(joined.gl_cost - (joined.ledger_cost - joined.timesheet_cost)) >= 0.005 THEN 'difference'
                        ELSE 'matched' END AS status
              FROM joined
              JOIN project_project p ON p.id = joined.project_id
        )""", expense=EXPENSE_TYPES, month=month_key(SQL('joined.date')), to_flush=flush_fields(self))


class DataQualityIssue(models.Model):
    _name = 'jakh.data.quality.issue'
    _description = 'Data-quality exception'
    _auto = False
    _order = 'date desc, id desc'
    _depends = {
        'jakh.project.control.entry': ['company_id', 'project_id', 'wbs_id', 'entry_type', 'cost_type', 'cost_source', 'amount', 'date',
                                       'name', 'source_model', 'source_key'],
        'jakh.wbs': ['company_id', 'project_id', 'budget_amount', 'state', 'code', 'create_date'],
        'jakh.wbs.budget.line': ['wbs_id', 'amount'],
    }

    kind = fields.Selection([('cost_without_type', 'Cost without a cost type'),
                             ('budget_not_by_type', 'Budget not broken down by cost type')],
                            string='Exception', readonly=True,
                            help='Costs without a cost type show as "Not by cost type" in cost reports. Budget not broken '
                                 'down cannot be compared with costs by type.')
    company_id = fields.Many2one('res.company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', readonly=True)
    date = fields.Date(readonly=True)
    reference = fields.Char(readonly=True)
    res_model = fields.Char(string='Record type', readonly=True)
    res_id = fields.Integer(string='Record', readonly=True)
    amount = fields.Monetary(readonly=True, groups=FINANCIAL)

    @api.model
    def _jakh_quality_queries(self):
        """One SELECT per check, all with the same columns: id (unique across checks: a record id times
        100 plus the check number), kind, company_id, project_id, wbs_id, date, reference, res_model,
        res_id, amount. A module adding a check extends this list and the ``kind`` selection."""
        return [
            SQL("""SELECT e.id::bigint * 100 + 1 AS id, 'cost_without_type' AS kind, e.company_id, e.project_id, e.wbs_id, e.date,
                          e.name::varchar AS reference, 'jakh.project.control.entry'::varchar AS res_model, e.id AS res_id, e.amount
                     FROM jakh_project_control_entry e
                     %s
                    WHERE e.entry_type IN %s AND e.cost_type IS NULL AND orig.cost_type IS NULL""", RELEASED_COMMITMENT, COST_FACTS),
            SQL("""SELECT w.id::bigint * 100 + 2, 'budget_not_by_type', w.company_id, w.project_id, w.id, w.create_date::date,
                          w.code::varchar, 'jakh.wbs'::varchar, w.id, COALESCE(w.budget_amount, 0) - COALESCE(lines.amount, 0)
                     FROM jakh_wbs w
                     LEFT JOIN (SELECT wbs_id, SUM(amount) AS amount FROM jakh_wbs_budget_line GROUP BY wbs_id) lines ON lines.wbs_id = w.id
                    WHERE w.state = 'released' AND COALESCE(w.budget_amount, 0) > COALESCE(lines.amount, 0)"""),
        ]

    @property
    def _table_sql(self):
        return SQL("(%s)", SQL(" UNION ALL ").join(self._jakh_quality_queries()), to_flush=flush_fields(self))

    def action_open_record(self):
        """Open the record behind the exception, under the user's own rights."""
        self.ensure_one()
        if self.res_model not in self.env:
            raise AccessError(self.env._('The record is not available.'))
        record = self.env[self.res_model].browse(self.res_id).exists()
        if not record:
            raise AccessError(self.env._('The record is not available.'))
        return form_action(record)


OUTPUT_BOXES = ('uae_1a', 'uae_1b', 'uae_1c', 'uae_1d', 'uae_1e', 'uae_1f', 'uae_1g', 'uae_2', 'uae_3', 'uae_6', 'uae_7')
INPUT_BOXES = ('uae_9', 'uae_10')
VAT_PERIOD_STARTS = [('1', 'January, April, July and October'), ('2', 'February, May, August and November'),
                     ('3', 'March, June, September and December')]


def vat_period_start(date_sql, start_month_sql):
    """First day of the quarterly VAT return period holding a date. The Federal Tax Authority staggers
    quarterly periods, so a company's periods start in month 1, 2 or 3 of the year and every third month."""
    return SQL("(date_trunc('month', %s) - make_interval(months => ((EXTRACT(MONTH FROM %s)::int - %s + 12) %% 3)))::date",
               date_sql, date_sql, start_month_sql)


class VatReturnSummary(models.Model):
    """One row per box of the UAE return and quarterly return period (finding 2 of the 18 December 2026
    demo test). Every box that tax tags can fill is listed for each period with entries, at 0 when
    empty, so a missing box is visible rather than absent. Output VAT, recoverable VAT and net VAT add
    up to boxes 8, 11 and 14 of the return in the column totals."""
    _name = 'jakh.vat.return.summary'
    _description = 'VAT summary by return box'
    _auto = False
    _order = 'date desc, report_line_id'
    _depends = {
        'account.move.line': ['tax_tag_ids', 'balance', 'parent_state', 'date', 'company_id'],
        'account.report.expression': ['formula', 'engine', 'label', 'report_line_id'],
        'res.company': ['jakh_vat_period_start'],
    }

    company_id = fields.Many2one('res.company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date = fields.Date(string='Return period start', readonly=True)
    period_end = fields.Date(string='Return period end', readonly=True)
    period = fields.Char(string='Return period', readonly=True, help='First and last month of the quarterly VAT return period.')
    report_id = fields.Many2one('account.report', string='Return', readonly=True)
    report_line_id = fields.Many2one('account.report.line', string='Box', readonly=True)
    box = fields.Char(string='Box code', readonly=True)
    base_amount = fields.Monetary(string='Amount', readonly=True, groups=FINANCIAL,
                                  help='Taxable amount of the box, signed as the return shows it.')
    tax_amount = fields.Monetary(string='VAT amount', readonly=True, aggregator=False, groups=FINANCIAL,
                                 help='VAT of the box, signed as the return shows it.')
    output_tax_amount = fields.Monetary(string='Output VAT', readonly=True, groups=FINANCIAL,
                                        help='VAT due on sales and other outputs. Its total is box 8 of the return.')
    input_tax_amount = fields.Monetary(string='Recoverable VAT', readonly=True, groups=FINANCIAL,
                                       help='VAT on expenses and other inputs. Its total is box 11 of the return.')
    net_tax_amount = fields.Monetary(string='Net VAT before adjustments', readonly=True, groups=FINANCIAL,
                                     help='Output VAT less recoverable VAT. Its total is box 14 of the return, before adjustments.')

    @property
    def _table_sql(self):
        tags = self.env['account.move.line']._fields['tax_tag_ids']
        signed = SQL("CASE WHEN starts_with(expression.formula, '-') THEN -aml.balance ELSE aml.balance END")
        period = vat_period_start(SQL('aml.date'), SQL("COALESCE(company.jakh_vat_period_start, '1')::int"))
        return SQL("""(
            WITH uae_boxes AS (
                SELECT DISTINCT line.id AS report_line_id, line.report_id, line.code
                  FROM account_report_line line
                  JOIN account_report_expression expression ON expression.report_line_id = line.id AND expression.engine = 'tax_tags'
                  JOIN account_report report ON report.id = line.report_id
                  JOIN res_country country ON country.id = report.country_id AND country.code = 'AE'
            ), tagged AS (
                SELECT aml.company_id, %(period)s AS date, line.id AS report_line_id,
                       SUM(CASE WHEN expression.label = 'base' THEN %(signed)s ELSE 0 END) AS base_amount,
                       SUM(CASE WHEN expression.label = 'tax' THEN %(signed)s ELSE 0 END) AS tax_amount
                  FROM account_move_line aml
                  JOIN res_company company ON company.id = aml.company_id
                  JOIN %(relation)s rel ON rel.%(line_column)s = aml.id
                  JOIN account_account_tag tag ON tag.id = rel.%(tag_column)s AND tag.applicability = 'taxes'
                  JOIN account_report_expression expression
                    ON expression.engine = 'tax_tags' AND LTRIM(expression.formula, '-') = tag.name->>'en_US'
                  JOIN account_report_line line ON line.id = expression.report_line_id
                  JOIN account_report report ON report.id = line.report_id AND report.country_id = tag.country_id
                  JOIN res_country country ON country.id = report.country_id AND country.code = 'AE'
                 WHERE aml.parent_state = 'posted'
                 GROUP BY aml.company_id, %(period)s, line.id
            ), periods AS (
                SELECT DISTINCT tagged.company_id, tagged.date, box.report_id
                  FROM tagged JOIN uae_boxes box ON box.report_line_id = tagged.report_line_id
            )
            SELECT box.report_line_id::bigint * 100000000 + periods.company_id::bigint * 100000 + %(month)s AS id,
                   periods.company_id, periods.date, (periods.date + INTERVAL '3 months' - INTERVAL '1 day')::date AS period_end,
                   to_char(periods.date, 'YYYY-MM') || ' to ' || to_char(periods.date + INTERVAL '2 months', 'YYYY-MM') AS period,
                   box.report_id, box.report_line_id, box.code::varchar AS box,
                   COALESCE(tagged.base_amount, 0) AS base_amount, COALESCE(tagged.tax_amount, 0) AS tax_amount,
                   CASE WHEN box.code IN %(output)s THEN COALESCE(tagged.tax_amount, 0) ELSE 0 END AS output_tax_amount,
                   CASE WHEN box.code IN %(input)s THEN COALESCE(tagged.tax_amount, 0) ELSE 0 END AS input_tax_amount,
                   CASE WHEN box.code IN %(output)s THEN COALESCE(tagged.tax_amount, 0)
                        WHEN box.code IN %(input)s THEN -COALESCE(tagged.tax_amount, 0)
                        ELSE 0 END AS net_tax_amount
              FROM periods
              JOIN uae_boxes box ON box.report_id = periods.report_id
              LEFT JOIN tagged ON tagged.company_id = periods.company_id AND tagged.date = periods.date
                              AND tagged.report_line_id = box.report_line_id
        )""", month=month_key(SQL('periods.date')), period=period, signed=signed, output=OUTPUT_BOXES, input=INPUT_BOXES,
            relation=SQL.identifier(tags.relation), line_column=SQL.identifier(tags.column1),
            tag_column=SQL.identifier(tags.column2), to_flush=flush_fields(self))


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_vat_period_start = fields.Selection(VAT_PERIOD_STARTS, string='Quarterly VAT return periods start in', default='1',
                                             help='The months your tax periods begin in, as the Federal Tax Authority '
                                                  'assigned them on your VAT registration certificate.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_vat_period_start = fields.Selection(related='company_id.jakh_vat_period_start', readonly=False)
