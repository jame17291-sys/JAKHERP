"""Timesheet lines under R44's delete rule (jakh_core/models/delete_guard.py).

A timesheet line has no parent document with a draft state: its task's states are progress, not approval. JAKH's
posting step for time is the labour charge, which links the line to the project cost it was charged in
(``jakh_actual_feed_id``). So an uncharged timesheet line is the person's draft time and stays removable by whoever
may edit it; once charged, only an administrator removes it (and the labour-costing rule already asks for a
correcting line instead). Time written by approved time off is not the person's draft either. Analytic lines that
are not timesheets (accounting's analytic entries) follow the general rule.
"""
from odoo import models

# Lines the time-off apps write when leave is approved (public holidays and personal time off).
TIME_OFF_LINKS = ('holiday_id', 'global_leave_id')


class AnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    # Timesheet lists inside a task or project keep their delete for uncharged lines.
    _jakh_draft_line_capable = True

    def _jakh_draft_lines(self):
        lines = super()._jakh_draft_lines()
        links = [name for name in TIME_OFF_LINKS if name in self._fields]
        # sudo: whether a line was charged to project cost or written by time off, read the way the labour-costing
        # rule reads it.
        timesheets = self.sudo().filtered(lambda line: line.project_id and not any(line[name] for name in links))
        uncharged = timesheets - timesheets._jakh_charged()
        return lines | self.browse(uncharged.ids)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _jakh_delete_advice(self):
        # A depreciation entry is prepared again from its asset once removed; it has no cancel step of its own.
        # sudo: whether the entry belongs to an asset, for the refusal message only.
        if any(self.sudo().mapped('jakh_asset_id')):
            return 'administrator'
        return super()._jakh_delete_advice()
