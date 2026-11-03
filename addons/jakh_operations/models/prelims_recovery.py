"""Preliminaries recovery (1 November 2026, plan M6; design 2.7 and 3.4 M03; critiques 30, 48 and 51).

What preliminaries cost, against what the client was certified and billed for them, per project, WBS line, charge
(fixed, time-related, removal) and month. A read-only SQL report over the cost analysis dataset (C02,
report_datasets.py), so its figures are the CVR's and the ledger's:
- a preliminaries WBS line (``jakh_is_prelims``) reports everything on it: revised budget, commitments, receipts,
  actual cost, certified and billed revenue. A line holding the client's priced preliminaries item (handover makes it
  a child of the preliminaries section, critique 48) is recovered through that item, so its certified value stands
  against its cost. A heading line of preliminaries spread into rates has no item of its own: the client pays for it
  inside the measured rates, and only its cost shows here;
- projects whose estimate kept an indirect cost pool, older projects among them (critique 51), carry their
  preliminaries as "Allocated site indirects" budget lines and preliminaries-typed costs on every WBS line: those rows
  are listed as spread over the BOQ, again with no certified value of their own.
Certified less cost is certified revenue minus actual cost. Its charge is the WBS line's preliminaries charge, else
its client item's. Amounts need financial-data rights; rows follow the ledger's company and project rules. "Export
XLSX" writes the rows selected (or all those the reader sees), by project and WBS line, to a one-off workbook.
"""
from odoo import fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL

from odoo.addons.jakh_core.models.budget_lines import COST_SOURCES, COST_TYPES
from odoo.addons.jakh_core.models.foundation import PRELIMS_HEADINGS

from .construction_reporting import _sections_workbook
from .contract_measurement import MEASUREMENT_METHODS, PRELIM_CHARGES
from .month_end import XLSX_MIME, _choices, _generated_at, _labels
from .procurement import FINANCIAL
from .report_datasets import NOT_BY_TYPE, flush_fields

RECOVERY_ROUTES = [('boq_item', "Client's preliminaries item"), ('rates', 'Measured rates, own WBS line'),
                   ('spread', 'Measured rates, spread over the BOQ')]
AMOUNTS = ('budget', 'commitment', 'actual', 'certified', 'billed', 'balance')


class PrelimsRecovery(models.Model):
    _name = 'jakh.prelims.recovery'
    _description = 'Preliminaries recovery'
    _auto = False
    _order = 'date desc, project_id, wbs_id'
    _rec_name = 'wbs_id'
    # Beside what the cost analysis reads (its own query flushes those).
    _depends = {
        'jakh.wbs': ['jakh_is_prelims', 'prelims_charge_type', 'prelims_heading', 'parent_id'],
        'jakh.project.contract.line': ['wbs_id', 'prelims_charge_type', 'measurement_method'],
    }

    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', readonly=True)
    parent_wbs_id = fields.Many2one('jakh.wbs', string='Parent WBS line', readonly=True)
    prelims_heading = fields.Selection(PRELIMS_HEADINGS, string='Preliminaries heading', readonly=True)
    charge_type = fields.Selection(PRELIM_CHARGES + [('unset', 'Not set')], string='Charge', readonly=True,
                                   help='Fixed: charged once. Time-related: for each month on site. Removal: at demobilisation.')
    recovered_through = fields.Selection(RECOVERY_ROUTES, string='Recovered through', readonly=True,
                                         help="Client's preliminaries item: certified for it, against its cost. Measured rates: the "
                                              'client pays for it inside the rates of measured work, so no certified value shows here.')
    contract_line_id = fields.Many2one('jakh.project.contract.line', string='BOQ item', readonly=True)
    measurement_method = fields.Selection(MEASUREMENT_METHODS, string='Measured by', readonly=True)
    cost_type = fields.Selection(COST_TYPES + [NOT_BY_TYPE], string='Cost type', readonly=True)
    cost_source = fields.Selection(COST_SOURCES, string='Cost source', readonly=True)
    date = fields.Date(string='Month', readonly=True)
    budget = fields.Monetary(string='Revised budget', readonly=True, groups=FINANCIAL)
    commitment = fields.Monetary(string='Committed', readonly=True, groups=FINANCIAL)
    receipt = fields.Monetary(string='Received', readonly=True, groups=FINANCIAL)
    actual = fields.Monetary(string='Actual cost', readonly=True, groups=FINANCIAL)
    certified = fields.Monetary(string='Certified revenue', readonly=True, groups=FINANCIAL)
    billed = fields.Monetary(string='Billed revenue', readonly=True, groups=FINANCIAL)
    balance = fields.Monetary(string='Certified less cost', readonly=True, groups=FINANCIAL,
                              help='Certified revenue minus actual cost: above zero, the client has been certified more than the '
                                   'preliminaries cost so far.')

    @property
    def _table_sql(self):
        analysis = self.env['jakh.project.cost.analysis']._table_sql
        return SQL("""(
            WITH items AS (
                SELECT wbs_id, MIN(id) AS id FROM jakh_project_contract_line GROUP BY wbs_id
            )
            SELECT a.id, a.company_id, a.project_id, a.wbs_id, w.parent_id AS parent_wbs_id, w.prelims_heading,
                   CASE WHEN w.jakh_is_prelims THEN COALESCE(w.prelims_charge_type, item.prelims_charge_type, 'unset')
                        ELSE 'unset' END AS charge_type,
                   CASE WHEN NOT COALESCE(w.jakh_is_prelims, FALSE) THEN 'spread' WHEN items.id IS NOT NULL THEN 'boq_item' ELSE 'rates' END
                       AS recovered_through,
                   CASE WHEN w.jakh_is_prelims THEN COALESCE(a.contract_line_id, items.id) ELSE a.contract_line_id END
                       AS contract_line_id,
                   CASE WHEN w.jakh_is_prelims THEN item.measurement_method END AS measurement_method,
                   a.cost_type, a.cost_source, a.date, a.budget, a.commitment, a.receipt, a.actual, a.certified, a.billed,
                   a.certified - a.actual AS balance
              FROM %(analysis)s a
              JOIN jakh_wbs w ON w.id = a.wbs_id
              LEFT JOIN items ON items.wbs_id = w.id
              LEFT JOIN jakh_project_contract_line item ON item.id = COALESCE(a.contract_line_id, items.id)
             WHERE w.jakh_is_prelims OR a.cost_type = 'preliminaries'
        )""", analysis=analysis, to_flush=flush_fields(self))

    def action_export_xlsx(self):
        """The rows selected, or all those the reader sees, by project and WBS line, in a one-off workbook."""
        rows = self or self.search(self.env.context.get('active_domain') or [])
        if not rows:
            raise UserError(self.env._('There are no preliminaries costs or budgets to export.'))
        if len(rows.company_id) > 1:
            raise UserError(self.env._('Export the preliminaries of one company at a time.'))
        company = rows.company_id
        labels = _labels(self.env, self._name, ('project_id', 'wbs_id', 'prelims_heading', 'charge_type', 'recovered_through',
                                                'contract_line_id') + AMOUNTS)
        choices = {name: _choices(self.env, self._name, name) for name in ('prelims_heading', 'charge_type', 'recovered_through')}
        grouped = {}
        for row in rows.sorted(lambda row: (row.project_id.display_name or '', row.wbs_id.code or '', row.id)):
            key = (row.project_id, row.wbs_id, row.recovered_through)
            line = grouped.setdefault(key, {
                'project': row.project_id.display_name, 'wbs': row.wbs_id.display_name,
                'heading': choices['prelims_heading'].get(row.prelims_heading, ''),
                'charge': choices['charge_type'].get(row.charge_type, ''),
                'route': choices['recovered_through'].get(row.recovered_through, ''),
                'item': row.contract_line_id.display_name or '', **dict.fromkeys(AMOUNTS, 0.0)})
            for name in AMOUNTS:
                line[name] += row[name]
        table = list(grouped.values())
        columns = [('project', labels['project_id'], 'text'), ('wbs', labels['wbs_id'], 'text'),
                   ('heading', labels['prelims_heading'], 'text'), ('charge', labels['charge_type'], 'text'),
                   ('route', labels['recovered_through'], 'text'), ('item', labels['contract_line_id'], 'text')]
        columns += [(name, labels[name], 'money') for name in AMOUNTS]
        title = self.env._('Preliminaries recovery')
        section = {'title': title, 'columns': columns, 'rows': table,
                   'note': self.env._('Preliminaries WBS lines with everything on them, and preliminaries spread over the BOQ. Lines '
                                      'recovered through measured rates have no certified value of their own: the client pays for '
                                      'them inside the rates of measured work.'),
                   'total': {'project': self.env._('Total'), **{name: sum(line[name] for line in table) for name in AMOUNTS}}}
        metadata = [(self.env._('Company'), company.display_name), (self.env._('Currency'), company.currency_id.name),
                    _generated_at(self.env)]
        attachment = self.env['ir.attachment'].create({
            'name': 'JAKH-preliminaries-recovery-%s.xlsx' % fields.Date.context_today(self).strftime('%Y-%m-%d'),
            'raw': _sections_workbook(self.env, company, metadata, [section]), 'mimetype': XLSX_MIME,
            'res_model': self._name, 'res_id': False, 'public': False})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}
