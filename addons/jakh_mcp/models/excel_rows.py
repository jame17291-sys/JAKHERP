"""Rows from an AI app instead of a workbook, for jakh_core's Excel engine (jakh.excel.transfer).

The app sends {sheet: [{column: value}]}, already checked by the import tools (models/tools.py):
the sheet is its model or title, the column its field name, English or Arabic heading, or
"JAKH ID". Row numbers count the rows as sent, from 1. Everything after the rows is the
engine's own code: the person's rights and columns, drafts only, the preview always rolled
back, the import all rows or none, and its Business Audit record.
"""
from odoo import fields, models
from odoo.exceptions import UserError

from odoo.addons.jakh_core.excel_registry import GROUPS, SHEETS
from odoo.addons.jakh_core.models.excel_transfer import ID_LABEL, _plain, _text


class ExcelTransfer(models.TransientModel):
    _inherit = 'jakh.excel.transfer'

    mcp_rows = fields.Json(readonly=True)   # the rows an AI app sent; its preview and import read these

    def write(self, vals):
        if 'mcp_rows' in vals:   # other rows need their own preview
            vals = dict(vals, state='draft', can_import=False, reviewed=False, result=False)
        return super().write(vals)

    def _parse(self, sheets):
        if not self.mcp_rows:
            return super()._parse(sheets)
        by_name = {}
        for model, spec, columns in sheets:
            for name in (model, *spec['title']):
                by_name[name.strip().lower()] = (model, spec, columns)
        rows, notes = {}, []
        for sheet, items in self.mcp_rows.items():
            model, spec, columns = by_name[sheet.strip().lower()]
            title = self._title(spec['title'])
            labels = {_plain(ID_LABEL[0]): 'id', _plain(ID_LABEL[1]): 'id', 'id': 'id'}
            for column in columns:
                for label in (column.label, column.label_ar, column.name):
                    labels[_plain(label)] = column.name
            hidden = self._hidden_labels(model, spec, columns)
            ignored, found, sent = set(), [], set()
            for number, item in enumerate(items, 1):
                values = {}
                for key, value in item.items():
                    name = labels.get(_plain(key))
                    if name:
                        values[name] = value
                        sent.add(name)
                    else:
                        ignored.add(key)
                if any(_text(value) for value in values.values()):
                    found.append((number, values))
            for key in sorted(ignored):
                if _plain(key) in hidden:
                    notes.append(self.env._('%(sheet)s: the column %(column)s was ignored; your role cannot change it.',
                                            sheet=title, column=key))
                else:
                    notes.append(self.env._('%(sheet)s: the column %(column)s was ignored; it is not a column of this sheet.',
                                            sheet=title, column=key))
            # A workbook always has every column; rows from an app need only the required ones without a default.
            defaults = self.env[model].default_get([column.name for column in columns])
            missing = [column.label for column in columns if column.required and column.name not in sent and column.name not in defaults]
            if found and missing:
                raise UserError(self.env._('Sheet %(sheet)s is missing the columns: %(columns)s', sheet=title, columns=', '.join(missing)))
            rows[model] = found
        return rows, notes

    # ------------------------------------------------------------------ for the AI tools

    def _mcp_preview(self):
        """Run the import and roll it back, as the Preview button does; return what it found."""
        transfer = self._scoped()
        summary, errors, notes = transfer._run(commit=False)
        can_import = not errors and any(any(counts[kind] for kind in ('created', 'updated')) for counts in summary.values())
        self.write({'state': 'previewed', 'reviewed': False, 'can_import': can_import,
                    'result': self._report(summary, errors, notes)})
        return summary, errors, notes, can_import

    def _mcp_import(self, client):
        """Import the previewed rows as the Import button does (all rows or none), recorded as from an AI app."""
        transfer = self._scoped()
        if self.state != 'previewed' or not self.can_import or not self.mcp_rows:
            raise UserError(self.env._('Preview the rows again, fix every row it reports, then import that preview.'))
        summary, errors, notes = transfer._run(commit=True)
        self.write({'state': 'done', 'can_import': False, 'reviewed': True, 'result': self._report(summary, errors, notes)})
        self.env['jakh.audit.event']._append(self.company_id, 'import.xlsx', self.env['ir.model']._get(GROUPS[self.group_key]['sheets'][0]), {
            'group': self.group_key, 'source': 'AI connection', 'client': (client or '')[:100],
            'sheets': {SHEETS[model]['title'][0]: counts for model, counts in summary.items()}})
        self.env['jakh.data.import.job']._record_engine_result(self, summary, self.result, 'MCP')
        return summary, notes
