"""Exports and history of the month end (plan R3, 1 November 2026).

- The CVR (C01) and the month-end cost history (C05) export to XLSX and to a company-branded PDF.
  Both present governed calculations only: the CVR rows of ``_calculation_rows`` under the reader's
  own rights, and a snapshot's frozen lines.
- WIP schedule (K10): each snapshot's revenue earned against billing, listed for the months and
  projects chosen, with an XLSX and a PDF of the selection. Locked with the snapshot's approval.
- Earned value and S-curve (C06): planned value, earned value and actual cost of each snapshot as
  three series over the months (``jakh.earned.value``), so one line chart draws the S-curve.
- Month-end project pack: for one project and month, one multi-sheet XLSX and one PDF with the CVR at
  the month end, the month's movement, cost by type, WIP and earned value, commitments by supplier,
  variations, the project cash flow ahead, preliminaries recovery where the project has preliminaries
  lines, and what other modules add (plant charges, jakh_resources). Both files are attached to the
  approved snapshot of that month, which keeps the latest pair.

The pack reports the month as approved: its CVR, supplier and preliminaries sections come from the CVR
rows and supplier totals the snapshot recorded and locked with the rest (``pack_basis``), so a fact dated
in the month and recorded after the approval changes none of its sheets. Registers with a status of their
own (variations, the cash flow ahead, plant charges) are shown as they stand when the pack is prepared, and
say so. Months approved before the snapshot recorded its CVR are recalculated, with a note.

Every section the pack reads beyond the snapshot uses the preparer's own access; a section whose records
the preparer cannot open is left out with a note, never filled with elevated reads. The files are read
only by the pack's roles and auditors (``PACK_READERS``), who may open every section: they are attached
through a field restricted to them, so the snapshot's other readers neither list nor download them.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools import SQL
from odoo.tools.misc import format_date, formatLang

from .construction_reporting import XLSX_FORMATS, _sections_workbook
from .cost_snapshot import PACK_READERS, month_end
from .procurement import FINANCIAL, form_action, refuse_read_only, require_role
from .report_datasets import flush_fields
from .reporting_workflow import _totals

XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
PACK_ROLES = ['group_manager', 'group_finance', 'group_project_manager']
# CVR columns in the files; the PDF keeps the ones that fit an A4 landscape page.
CVR_AMOUNTS = ('original_budget', 'revised_budget', 'commitments', 'received_cost', 'actual_cost', 'forecast_final_cost',
               'forecast_to_complete', 'revised_revenue', 'certified_revenue', 'billed_revenue', 'forecast_margin',
               'planned_value', 'earned_value')
CVR_PDF = ('wbs', 'revised_budget', 'commitments', 'actual_cost', 'forecast_final_cost', 'revised_revenue',
           'certified_revenue', 'billed_revenue', 'forecast_margin')
MOVEMENT_AMOUNTS = ('revised', 'committed', 'committed_movement', 'actual', 'actual_movement', 'forecast', 'forecast_movement',
                    'variance', 'certified', 'margin')
MOVEMENT_PDF = ('wbs', 'revised', 'actual', 'actual_movement', 'forecast', 'forecast_movement', 'variance', 'certified')
TYPE_COLUMNS = ('revised', 'revised_movement', 'committed', 'committed_movement', 'received', 'actual', 'actual_movement',
                'certified', 'billed')
WIP_AMOUNTS = ('contract_value', 'forecast_final_cost', 'actual', 'earned_revenue', 'billed', 'over_billing', 'under_billing',
               'estimated_margin', 'revenue_this_period')
# The one WIP amount that is a movement of the month: the others are balances to date and never add up across months.
WIP_FLOWS = ('revenue_this_period',)
EARNED_VALUE = ('planned_value', 'earned_value', 'actual')
WIP_PDF = ('project', 'period', 'contract_value', 'actual', 'percent_complete', 'earned_revenue', 'billed', 'over_billing',
           'under_billing')


def _labels(env, model, keys):
    described = env[model].fields_get(list(keys), ['string'])
    return {key: described[key]['string'] for key in keys}


def _choices(env, model, field):
    return dict(env[model]._fields[field]._description_selection(env))


def _cell(env, currency, value, kind):
    """One table cell of a PDF, in the reader's language."""
    if value is None:
        return env._('Not enough data') if kind in XLSX_FORMATS else ''
    if value is False:
        return ''
    if kind == 'money':
        return formatLang(env, float(value), digits=currency.decimal_places)
    if kind in ('number', 'percent'):
        return formatLang(env, float(value), digits=2) + ('%' if kind == 'percent' else '')
    if kind == 'index':
        return '%.4f' % value
    if kind == 'date':
        return format_date(env, value)
    return str(value)


def pdf_tables(env, currency, sections):
    """The sections as text tables for the governed PDF templates (the XLSX keeps the numbers)."""
    tables = []
    for section in sections:
        shown = section.get('pdf') or [key for key, _label, _kind in section['columns']]
        columns = [column for column in section['columns'] if column[0] in shown]

        def cells(row):
            kinds = row.get('_kinds', {})
            return [_cell(env, currency, row.get(key), kinds.get(key, kind)) for key, _label, kind in columns]
        tables.append({
            'title': section['title'], 'note': section.get('note') or '',
            'headers': [label for _key, label, _kind in columns],
            'numeric': [kind in XLSX_FORMATS for _key, _label, kind in columns],
            'rows': [cells(row) for row in section['rows']],
            'total': cells(section['total']) if section.get('total') else None,
            'empty': section.get('empty') or env._('Nothing to show for this month.'),
        })
    return tables


def _generated_at(env):
    return (env._('Generated at'), '%s UTC' % fields.Datetime.to_string(fields.Datetime.now()))


class ProjectControlReport(models.TransientModel):
    _inherit = 'jakh.project.control.report'

    @api.model
    def _jakh_cvr_section(self, rows):
        """The CVR rows of one project as an export section (the calculation stays ``_calculation_rows``)."""
        Line = 'jakh.project.control.report.line'
        labels = _labels(self.env, Line, ('wbs_id', 'forecast_basis') + CVR_AMOUNTS + ('cost_performance_index', 'schedule_performance_index'))
        sources = _choices(self.env, Line, 'forecast_basis')
        # Names only, of WBS lines the calculation already returned under the reader's checks.
        names = {wbs.id: wbs.display_name for wbs in self.env['jakh.wbs'].sudo().browse([row['wbs_id'] for row in rows])}
        table = [{'wbs': names[row['wbs_id']], 'forecast_basis': sources.get(row['forecast_basis'], ''),
                  **{key: row[key] for key in CVR_AMOUNTS},
                  'cost_performance_index': row['cost_performance_index'] if row['actual_cost'] > 0 else None,
                  'schedule_performance_index': row['schedule_performance_index'] if row['planned_value'] > 0 else None}
                 for row in rows]
        totals = _totals(rows)
        return {
            'title': self.env._('Project cost & forecast (CVR)'), 'sheet': 'CVR', 'note': self._basis_note(), 'pdf': CVR_PDF,
            'columns': [('wbs', labels['wbs_id'], 'text'), ('forecast_basis', labels['forecast_basis'], 'text')]
                       + [(key, labels[key], 'money') for key in CVR_AMOUNTS]
                       + [(key, labels[key], 'index') for key in ('cost_performance_index', 'schedule_performance_index')],
            'rows': table,
            'total': {'wbs': self.env._('Project total'), 'forecast_basis': False, **{key: totals[key] for key in CVR_AMOUNTS},
                      'cost_performance_index': totals['cost_performance_index'],
                      'schedule_performance_index': totals['schedule_performance_index']},
        }

    def _jakh_payload(self):
        """Title, header lines and the CVR section of this report, recalculated under current access."""
        self.ensure_one(); self.check_access('read')
        rows = self._calculation_rows(self.project_id, self.as_of_date)
        return {'title': self.env._('Project cost & forecast (CVR)'),
                'metadata': [(self.env._('Company'), self.company_id.display_name), (self.env._('Project'), self.project_id.display_name),
                             (self.env._('Currency'), self.currency_id.name), (self.env._('Report date'), format_date(self.env, self.as_of_date)),
                             _generated_at(self.env)],
                'sections': [self._jakh_cvr_section(rows)]}

    def action_export_xlsx(self):
        self.ensure_one(); self.check_access('write')
        payload = self._jakh_payload()
        attachment = self.env['ir.attachment'].create({
            'name': 'JAKH-CVR-%s-%s.xlsx' % (self.project_id.id, self.as_of_date),
            'raw': _sections_workbook(self.env, self.company_id, payload['metadata'], payload['sections']),
            'mimetype': XLSX_MIME, 'res_model': self._name, 'res_id': self.id, 'public': False,
        })
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}

    def action_print_pdf(self):
        self.ensure_one(); self._jakh_payload()
        return self.env.ref('jakh_operations.report_project_control').report_action(self)


class CostSnapshot(models.Model):
    _inherit = 'jakh.cost.snapshot'

    # The files hang on these fields (``res_field``), so only the pack's readers list or download them.
    pack_xlsx_id = fields.Many2one('ir.attachment', string='Month-end pack (XLSX)', readonly=True, copy=False, groups=PACK_READERS)
    pack_pdf_id = fields.Many2one('ir.attachment', string='Month-end pack (PDF)', readonly=True, copy=False, groups=PACK_READERS)
    pack_prepared_at = fields.Datetime(string='Pack prepared on', readonly=True, copy=False)
    pack_prepared_by = fields.Many2one('res.users', string='Pack prepared by', readonly=True, copy=False)

    # ------------------------------------------------------------------ sections

    def _jakh_metadata(self):
        self.ensure_one()
        status = _choices(self.env, self._name, 'state')[self.state]
        if self.approved_by:
            status = self.env._('%(status)s by %(person)s', status=status, person=self.approved_by.name)
        return [(self.env._('Company'), self.company_id.display_name), (self.env._('Project'), self.project_id.display_name),
                (self.env._('Currency'), self.currency_id.name), (self.env._('Period end'), format_date(self.env, self.period)),
                (self.env._('Status'), status), _generated_at(self.env)]

    def _jakh_movement_section(self):
        """The month's movement by WBS line: the snapshot's frozen lines."""
        self.ensure_one()
        Line = 'jakh.cost.snapshot.line'
        labels = _labels(self.env, Line, ('wbs_id',) + MOVEMENT_AMOUNTS)
        lines = self.line_ids
        rows = [{'wbs': line.wbs_id.sudo().display_name, **{key: line[key] for key in MOVEMENT_AMOUNTS}} for line in lines]
        note = self.env._('Compared with %(month)s.', month=self.previous_id.name) if self.previous_id else self.env._(
            'No approved month before this one: the movement is the whole amount to date.')
        return {'title': self.env._('Month-end cost history'), 'note': note, 'pdf': MOVEMENT_PDF,
                'columns': [('wbs', labels['wbs_id'], 'text')] + [(key, labels[key], 'money') for key in MOVEMENT_AMOUNTS],
                'rows': rows,
                'total': {'wbs': self.env._('Project total'), **{key: sum(lines.mapped(key)) for key in MOVEMENT_AMOUNTS}}}

    def _jakh_type_section(self):
        """Cost by cost type, frozen with the snapshot (critique 60)."""
        self.ensure_one()
        Type = 'jakh.cost.snapshot.type'
        labels = _labels(self.env, Type, ('cost_type',) + TYPE_COLUMNS)
        types = _choices(self.env, Type, 'cost_type')
        rows = [{'cost_type': types[line.cost_type], **{key: line[key] for key in TYPE_COLUMNS}} for line in self.type_line_ids]
        note = self.env._('The month before was approved before costs were recorded by cost type: the trend by cost type starts '
                          'this month, with no movement of its own.') if self.trend_start else ''
        return {'title': self.env._('By cost type'), 'note': note,
                'columns': [('cost_type', labels['cost_type'], 'text')] + [(key, labels[key], 'money') for key in TYPE_COLUMNS],
                'rows': rows,
                'total': {'cost_type': self.env._('Project total'),
                          **{key: sum(self.type_line_ids.mapped(key)) for key in TYPE_COLUMNS}}}

    def _jakh_wip_section(self):
        """WIP schedule (K10) of these snapshots: one row per project and month."""
        labels = _labels(self.env, self._name, ('project_id', 'period', 'percent_complete') + WIP_AMOUNTS)
        snapshots = self.filtered('history_detail')
        rows = [{'project': row.project_id.display_name, 'period': row.period.strftime('%Y-%m'),
                 'percent_complete': row.percent_complete, **{key: row[key] for key in WIP_AMOUNTS}} for row in snapshots]
        # Column specifications come before any translated text: the code extractor would read their keys as messages.
        columns = ([('project', labels['project_id'], 'text'), ('period', labels['period'], 'text')]
                   + [(key, labels[key], 'money') for key in WIP_AMOUNTS[:3]]
                   + [('percent_complete', labels['percent_complete'], 'percent')]
                   + [(key, labels[key], 'money') for key in WIP_AMOUNTS[3:]])
        # Balances to date add up across projects at one month end only; across months only the revenue earned in each
        # month does (a project's September and October are not two contracts).
        total = None
        if len(snapshots) > 1:
            one_month = len(set(snapshots.mapped('period'))) == 1
            total = {**dict.fromkeys(('period', 'percent_complete') + WIP_AMOUNTS, False),
                     **{key: sum(snapshots.mapped(key)) for key in (WIP_AMOUNTS if one_month else WIP_FLOWS)}}
            total['project'] = self.env._('Total') if one_month else self.env._('Earned in these months')
        return {'title': self.env._('WIP schedule'), 'pdf': WIP_PDF, 'columns': columns,
                'note': '%s %s' % (
                    self.env._('Revenue earned = contract value × the share of the forecast final cost spent (cost to cost). '
                               'Over-billing is billing beyond the revenue earned; under-billing is revenue earned not yet billed. '
                               'A management schedule from the project-control ledger, not a statutory revenue measurement.'),
                    self.env._("The forecast final cost is the CVR's. Amounts to date are totalled only for one month end; across "
                               'months only the revenue earned in each month is. Where the forecast passes the contract value, the '
                               'estimated margin is the whole expected loss, while the earned margin to date holds only its share '
                               'so far.')),
                'rows': rows, 'total': total,
                'empty': self.env._('Recorded with month-end snapshots drafted from November 2026.')}

    def _jakh_earned_value_section(self):
        """Earned value (C06) of these snapshots."""
        indices = ('cost_performance_index', 'schedule_performance_index')
        labels = _labels(self.env, self._name, ('project_id', 'period') + EARNED_VALUE + indices)
        rows = [{'project': row.project_id.display_name, 'period': row.period.strftime('%Y-%m'),
                 **{key: row[key] for key in EARNED_VALUE}, **{key: row[key] or None for key in indices}}
                for row in self.filtered('history_detail')]
        columns = ([('project', labels['project_id'], 'text'), ('period', labels['period'], 'text')]
                   + [(key, labels[key], 'money') for key in EARNED_VALUE] + [(key, labels[key], 'index') for key in indices])
        return {'title': self.env._('Earned value'), 'columns': columns,
                'note': self.env._('Planned and earned value from the latest accepted schedule progress of each WBS line; '
                                   'CPI = earned value ÷ actual cost and SPI = earned value ÷ planned value, above 1 is good.'),
                'rows': rows, 'empty': self.env._('Recorded with month-end snapshots drafted from November 2026.')}

    def _jakh_supplier_section(self, recorded=None):
        """Commitments, receipts and actual cost by supplier to the month end: ``recorded`` (the totals the snapshot
        locked, ``_supplier_totals``), or the ledger read now with the reader's own access."""
        self.ensure_one()
        if recorded is None:
            Entry = self.env['jakh.project.control.entry']
            found = {}
            for partner, entry_type, amount in Entry._read_group(
                    [('project_id', '=', self.project_id.id), ('date', '<=', self.period),
                     ('entry_type', 'in', ('commitment', 'receipt', 'actual_cost'))], ['partner_id', 'entry_type'], ['amount:sum']):
                found.setdefault(partner.id, [partner.id, 0.0, 0.0, 0.0])[
                    {'commitment': 1, 'receipt': 2, 'actual_cost': 3}[entry_type]] += amount
            recorded = list(found.values())
        # Names only, of suppliers the ledger already holds for this project.
        names = {partner.id: partner.display_name for partner in self.env['res.partner'].sudo().browse(
            [partner_id for partner_id, *_amounts in recorded if partner_id]).exists()}
        rows = sorted(({'supplier': names.get(partner_id) or self.env._('No supplier'), 'committed': committed, 'received': received,
                        'actual': actual} for partner_id, committed, received, actual in recorded), key=lambda row: -row['committed'])
        labels = _labels(self.env, 'jakh.cost.snapshot.type', ('committed', 'received', 'actual'))
        supplier = self.env._('Supplier')
        columns = [('supplier', supplier, 'text')] + [(key, labels[key], 'money') for key in ('committed', 'received', 'actual')]
        return {'title': self.env._('Commitments by supplier'), 'columns': columns,
                'rows': rows, 'total': {'supplier': self.env._('Project total'),
                                        **{key: sum(row[key] for row in rows) for key in ('committed', 'received', 'actual')}}}

    def _jakh_variation_section(self):
        self.ensure_one()
        Variation = self.env['jakh.project.variation']
        keys = ('name', 'variation_type', 'effect', 'date', 'state', 'amount')
        labels = _labels(self.env, Variation._name, keys)
        choices = {key: _choices(self.env, Variation._name, key) for key in ('variation_type', 'effect', 'state')}
        # The amount is signed already: an omission or credit is negative.
        rows = [{'name': row.name, **{key: choices[key].get(row[key], '') for key in choices}, 'date': row.date, 'amount': row.amount}
                for row in Variation.search([('project_id', '=', self.project_id.id), ('date', '<=', self.period)], order='date, id')]
        columns = [(key, labels[key], {'date': 'date', 'amount': 'money'}.get(key, 'text')) for key in keys]
        return {'title': self.env._('Variations'), 'columns': columns, 'rows': rows,
                'note': self.env._('Every variation dated to the month end, with its status when the pack was prepared; omissions are '
                                   'negative.')}

    def _jakh_cash_section(self):
        """The approved project cash flow for six months: the pack's month and the five after it."""
        self.ensure_one()
        Cash = self.env['jakh.project.cashflow.report']
        start = self.period.replace(day=1)
        rows = Cash._calculation_rows(self.project_id, start, month_end(start + relativedelta(months=5)), 0)
        keys = ('period', 'cash_in', 'cash_out', 'net_cash', 'closing_cash')
        labels = _labels(self.env, 'jakh.project.cashflow.report.line', keys)
        columns = [(key, labels[key], 'money' if key != 'period' else 'text') for key in keys]
        table = [{**row, 'period': row['period'].strftime('%Y-%m')} for row in rows]
        return {'title': self.env._('Project cash flow'), 'columns': columns, 'rows': table,
                'note': '%s %s' % (Cash._basis_note(), self.env._('Six months from the month of the pack, from the forecasts approved '
                                                                  'when it was prepared; the closing cash starts from zero.'))}

    def _jakh_prelims_section(self, rows):
        """Preliminaries recovery, where the project has preliminaries WBS lines: what they cost against what
        was certified and billed on them, from the CVR ``rows``."""
        self.ensure_one()
        lines = self.env['jakh.wbs'].sudo().browse([row['wbs_id'] for row in rows])
        prelims = {wbs.id: wbs for wbs in lines if wbs.jakh_is_prelims}
        if not prelims:
            return None
        Line = 'jakh.project.control.report.line'
        keys = ('revised_budget', 'actual_cost', 'certified_revenue', 'billed_revenue')
        labels = _labels(self.env, Line, ('wbs_id',) + keys)
        charges = _choices(self.env, 'jakh.wbs', 'prelims_charge_type')
        table = [{'wbs': prelims[row['wbs_id']].display_name, 'charge': charges.get(prelims[row['wbs_id']].prelims_charge_type, ''),
                  **{key: row[key] for key in keys}, 'balance': row['certified_revenue'] - row['actual_cost']}
                 for row in rows if row['wbs_id'] in prelims]
        charge, balance = _labels(self.env, 'jakh.wbs', ('prelims_charge_type',))['prelims_charge_type'], self.env._('Certified less cost')
        columns = ([('wbs', labels['wbs_id'], 'text'), ('charge', charge, 'text')] + [(key, labels[key], 'money') for key in keys]
                   + [('balance', balance, 'money')])
        return {'title': self.env._('Preliminaries recovery'), 'columns': columns,
                'note': self.env._('Certified and billed revenue on the preliminaries WBS lines against their cost. Preliminaries '
                                   'priced into the rates of measured work are recovered on those lines and are not counted here.'),
                'rows': table,
                'total': {'wbs': self.env._('Project total'), 'charge': False,
                          **{key: sum(row[key] for row in table) for key in keys + ('balance',)}}}

    def _jakh_pack_sections(self):
        """The month-end pack's sections, in order. Other modules add theirs (plant charges, jakh_resources).

        The CVR, supplier and preliminaries sections report what the snapshot recorded when it was approved
        (``pack_basis``), like its other sheets; a month approved before it recorded them is recalculated now."""
        self.ensure_one()
        Report = self.env['jakh.project.control.report']
        basis = self.pack_basis or {}
        if 'cvr' in basis:
            # The same governed calculation, as it stood at the approval; the preparer's role may read the CVR.
            Report.check_access('read')
            rows, suppliers = basis['cvr'], basis['suppliers']
            as_recorded = self.env._('As recorded when the month was approved: facts dated in the month and recorded later are '
                                     'not included.')
        else:
            rows, suppliers = Report._calculation_rows(self.project_id, self.period), None
            as_recorded = self.env._('Recalculated when the pack was prepared: this month was approved before its CVR was recorded '
                                     'with it, so facts dated in the month and recorded since are included.')
        cvr = Report._jakh_cvr_section(rows)
        cvr['note'] = '%s %s' % (as_recorded, cvr['note'])
        sections = [cvr, self._jakh_movement_section()]
        if self.history_detail:
            sections += [self._jakh_type_section(), self._jakh_wip_section(), self._jakh_earned_value_section()]
        for model, build in (('jakh.project.control.entry', lambda: self._jakh_supplier_section(suppliers)),
                             ('jakh.project.variation', self._jakh_variation_section),
                             ('jakh.project.cash.forecast', self._jakh_cash_section)):
            sections.append(build() if self.env[model].has_access('read') else self._jakh_left_out(model))
        prelims = self._jakh_prelims_section(rows)
        if prelims:
            sections.append(prelims)
        return sections

    def _jakh_left_out(self, model):
        """A section the reader's role cannot open: named, with nothing read for it."""
        return {'title': self.env['ir.model']._get(model).name, 'columns': [], 'rows': [],
                'empty': self.env._('Not included: your role cannot open these records.')}

    def _jakh_history_payload(self):
        """Month-end cost history of this snapshot (C05): its movement by WBS line, cost by type, WIP and earned value."""
        self.ensure_one(); self.check_access('read')
        sections = [self._jakh_movement_section()]
        if self.history_detail:
            sections += [self._jakh_type_section(), self._jakh_wip_section(), self._jakh_earned_value_section()]
        return {'title': self.env._('Month-end cost history'), 'metadata': self._jakh_metadata(), 'sections': sections}

    def _jakh_pack_payload(self):
        self.ensure_one(); self.check_access('read')
        require_role(self.env, PACK_ROLES)
        if self.state != 'approved':
            raise UserError(_('Prepare the month-end pack from an approved snapshot: approval locks the month it reports.'))
        return {'title': self.env._('Month-end project pack'), 'metadata': self._jakh_metadata(), 'sections': self._jakh_pack_sections()}

    def _jakh_wip_payload(self):
        self.check_access('read')
        if not self:
            raise UserError(_('Select the months to put in the WIP schedule.'))
        if len(self.company_id) > 1:
            raise UserError(_('A WIP schedule covers one company: select the months of one company.'))
        periods = sorted(set(self.mapped('period')))
        months = format_date(self.env, periods[0]) + ('' if len(periods) == 1 else ' – ' + format_date(self.env, periods[-1]))
        return {'title': self.env._('WIP schedule'),
                'metadata': [(self.env._('Company'), self.company_id.display_name), (self.env._('Currency'), self.company_id.currency_id.name),
                             (self.env._('Period end'), months), _generated_at(self.env)],
                'sections': [self.sorted(lambda row: (row.period, row.project_id.display_name))._jakh_wip_section()]}

    # ------------------------------------------------------------------ actions

    def _jakh_download(self, name, content):
        """A one-off file for the person exporting: kept apart from the snapshot's own attachments."""
        attachment = self.env['ir.attachment'].create({'name': name, 'raw': content, 'mimetype': XLSX_MIME,
                                                       'res_model': self._name, 'res_id': False, 'public': False})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}

    def action_export_xlsx(self):
        self.ensure_one()
        payload = self._jakh_history_payload()
        return self._jakh_download('JAKH-month-end-cost-history-%s-%s.xlsx' % (self.project_id.id, self.period.strftime('%Y-%m')),
                                   _sections_workbook(self.env, self.company_id, payload['metadata'], payload['sections']))

    def action_print_pdf(self):
        self.ensure_one(); self._jakh_history_payload()
        return self.env.ref('jakh_operations.report_cost_snapshot').report_action(self)

    def action_export_wip_xlsx(self):
        payload = self._jakh_wip_payload()
        return self._jakh_download('JAKH-WIP-schedule-%s.xlsx' % max(self.mapped('period')).strftime('%Y-%m'),
                                   _sections_workbook(self.env, self.company_id, payload['metadata'], payload['sections']))

    def action_print_wip_pdf(self):
        self._jakh_wip_payload()
        return self.env.ref('jakh_operations.report_wip_schedule').report_action(self)

    def action_prepare_pack(self):
        """One multi-sheet XLSX and one PDF of the approved month, attached to this snapshot."""
        self.ensure_one()
        refuse_read_only(self.env)
        payload = self._jakh_pack_payload()
        content = _sections_workbook(self.env, self.company_id, payload['metadata'], payload['sections'])
        document, kind = self.env['ir.actions.report']._render_qweb_pdf('jakh_operations.report_month_end_pack', self.ids)
        name = 'JAKH-month-end-pack-%s-%s' % (self.project_id.id, self.period.strftime('%Y-%m'))
        # Attached to the approved snapshot as the server (nobody writes snapshots), through the pack fields: only the
        # pack's readers, who may open every section, list or download them (``res_field`` access follows the field's
        # groups). Native test runs render HTML instead of PDF; the name and type say which it is.
        Attachment = self.env['ir.attachment'].sudo()
        workbook = Attachment.create({'name': name + '.xlsx', 'raw': content, 'mimetype': XLSX_MIME, 'res_model': self._name,
                                      'res_id': self.id, 'res_field': 'pack_xlsx_id', 'public': False})
        pdf = Attachment.create({'name': name + ('.pdf' if kind == 'pdf' else '.html'), 'raw': document,
                                 'mimetype': 'application/pdf' if kind == 'pdf' else 'text/html', 'res_model': self._name,
                                 'res_id': self.id, 'res_field': 'pack_pdf_id', 'public': False})
        super(CostSnapshot, self.sudo()).write({'pack_xlsx_id': workbook.id, 'pack_pdf_id': pdf.id,
                                                'pack_prepared_at': fields.Datetime.now(), 'pack_prepared_by': self.env.uid})
        self.env['jakh.audit.event']._append(self.company_id, 'cost_snapshot.pack_prepared', self, {
            'project': self.project_id.id, 'period': str(self.period), 'xlsx': workbook.id, 'pdf': pdf.id,
            'sections': [section['title'] for section in payload['sections']]})
        self.sudo().message_post(body=self.env._('Month-end pack prepared: %(files)s.', files=', '.join((workbook.name, pdf.name))),
                                 author_id=self.env.user.partner_id.id)
        return form_action(self)

    def _jakh_pack_file(self, field):
        self.ensure_one(); self.check_access('read')
        attachment = self[field]
        if not attachment:
            raise UserError(_('Prepare the month-end pack first.'))
        attachment.check_access('read')
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % attachment.id, 'target': 'self'}

    def action_download_pack_xlsx(self):
        return self._jakh_pack_file('pack_xlsx_id')

    def action_download_pack_pdf(self):
        return self._jakh_pack_file('pack_pdf_id')


class MonthEndPack(models.TransientModel):
    """Month-end project pack: choose a project and a month; the pack attaches to that month's approved snapshot."""
    _name = 'jakh.month.end.pack'
    _description = 'Month-end project pack'
    _check_company_auto = True

    project_id = fields.Many2one('project.project', string='Project', required=True)
    company_id = fields.Many2one(related='project_id.company_id')
    period = fields.Date(string='Month', required=True, default=lambda self: fields.Date.context_today(self).replace(day=1) - relativedelta(days=1),
                         help='Any day of the month: the pack reports its month end.')
    snapshot_id = fields.Many2one('jakh.cost.snapshot', string='Approved snapshot', compute='_compute_snapshot')

    @api.depends('project_id', 'period')
    def _compute_snapshot(self):
        for wizard in self:
            wizard.snapshot_id = self.env['jakh.cost.snapshot'].search([
                ('project_id', '=', wizard.project_id.id), ('period', '=', month_end(wizard.period)), ('state', '=', 'approved'),
            ], limit=1) if wizard.project_id and wizard.period else False

    def action_prepare(self):
        self.ensure_one()
        require_role(self.env, PACK_ROLES)
        refuse_read_only(self.env)
        if not self.snapshot_id:
            raise UserError(_('Approve the month-end cost snapshot of %(project)s for %(month)s before preparing its pack.',
                              project=self.project_id.display_name, month=format_date(self.env, month_end(self.period))))
        return self.snapshot_id.action_prepare_pack()


class EarnedValue(models.Model):
    """Earned value and S-curve (C06): planned value, earned value and actual cost of every snapshot recorded
    with them, one row per series, so one line chart over the months draws the three curves."""
    _name = 'jakh.earned.value'
    _description = 'Earned value and S-curve'
    _auto = False
    _order = 'period, project_id, series'
    _depends = {'jakh.cost.snapshot': ['project_id', 'company_id', 'period', 'state', 'history_detail', 'planned_value',
                                       'earned_value', 'actual']}

    snapshot_id = fields.Many2one('jakh.cost.snapshot', string='Snapshot', readonly=True)
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    period = fields.Date(string='Period end', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Approved')], string='Status', readonly=True)
    series = fields.Selection([('planned', 'Planned value'), ('earned', 'Earned value'), ('actual', 'Actual cost')],
                              string='Series', readonly=True)
    amount = fields.Monetary(string='Amount to date', readonly=True, groups=FINANCIAL,
                             help='Cumulative to the period end, so the months draw an S-curve.')

    @property
    def _table_sql(self):
        return SQL("""(
            SELECT s.id * 3 + v.n AS id, s.id AS snapshot_id, s.project_id, s.company_id, s.period, s.state,
                   v.series, COALESCE(v.amount, 0) AS amount
              FROM jakh_cost_snapshot s
             CROSS JOIN LATERAL (VALUES (0, 'planned', s.planned_value), (1, 'earned', s.earned_value),
                                        (2, 'actual', s.actual)) AS v(n, series, amount)
             WHERE s.history_detail
        )""", to_flush=flush_fields(self))


class ProjectControlPdf(models.AbstractModel):
    _name = 'report.jakh_operations.project_control_document'
    _description = 'Permission-scoped CVR PDF'

    @api.model
    def _get_report_values(self, docids, data=None):
        reports = self.env['jakh.project.control.report'].browse(docids)
        reports.check_access('read')
        payloads = {}
        for report in reports:
            payload = report._jakh_payload()
            payloads[report.id] = {**payload, 'tables': pdf_tables(self.env, report.currency_id, payload['sections'])}
        return {'doc_ids': docids, 'doc_model': reports._name, 'docs': reports, 'payloads': payloads}


class CostSnapshotPdf(models.AbstractModel):
    _name = 'report.jakh_operations.cost_snapshot_document'
    _description = 'Month-end cost history PDF'

    @api.model
    def _get_report_values(self, docids, data=None):
        snapshots = self.env['jakh.cost.snapshot'].browse(docids)
        snapshots.check_access('read')
        payloads = {}
        for snapshot in snapshots:
            payload = snapshot._jakh_history_payload()
            payloads[snapshot.id] = {**payload, 'tables': pdf_tables(self.env, snapshot.currency_id, payload['sections'])}
        return {'doc_ids': docids, 'doc_model': snapshots._name, 'docs': snapshots, 'payloads': payloads}


class MonthEndPackPdf(models.AbstractModel):
    _name = 'report.jakh_operations.month_end_pack_document'
    _description = 'Month-end project pack PDF'

    @api.model
    def _get_report_values(self, docids, data=None):
        snapshots = self.env['jakh.cost.snapshot'].browse(docids)
        snapshots.check_access('read')
        payloads = {}
        for snapshot in snapshots:
            payload = snapshot._jakh_pack_payload()
            payloads[snapshot.id] = {**payload, 'tables': pdf_tables(self.env, snapshot.currency_id, payload['sections'])}
        return {'doc_ids': docids, 'doc_model': snapshots._name, 'docs': snapshots, 'payloads': payloads}


class WipSchedulePdf(models.AbstractModel):
    _name = 'report.jakh_operations.wip_schedule_document'
    _description = 'WIP schedule PDF'

    @api.model
    def _get_report_values(self, docids, data=None):
        snapshots = self.env['jakh.cost.snapshot'].browse(docids)
        payload = snapshots._jakh_wip_payload()
        return {'doc_ids': docids, 'doc_model': snapshots._name, 'docs': snapshots[:1],
                'payload': {**payload, 'tables': pdf_tables(self.env, snapshots.company_id.currency_id, payload['sections'])}}
