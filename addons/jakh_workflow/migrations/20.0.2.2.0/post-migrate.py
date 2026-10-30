"""Budget lines from the approved estimate for WBS lines handed over before r15 (30 October 2026).

jakh_operations 20.0.6.0.0 gives every budgeted WBS line one budget line of its cost code's type
(source "upgrade"). A WBS line handed over from an approved estimate gets the estimator's build-up
by cost type instead, exactly as handover now creates it, when that build-up still adds up to the
WBS budget. Any other line keeps its single line. This module depends on both jakh_estimate and
jakh_operations, so it migrates after the upgrade lines exist.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    Line = env['jakh.wbs.budget.line'].with_context(jakh_budget_line_system=True)
    snapshots = {}
    for wbs in Line.search([('source', '=', 'upgrade')]).wbs_id.with_context(active_test=False):
        estimate_line = wbs.jakh_estimate_line_id
        version_record = estimate_line.estimate_id.approved_version_id
        if not version_record or wbs.budget_line_ids.filtered(lambda line: line.source != 'upgrade') or len(wbs.budget_line_ids) != 1:
            continue
        items = snapshots.setdefault(version_record.id, {item['id']: item for item in (version_record.snapshot_json or {}).get('lines', [])})
        item = items.get(estimate_line.line_uuid)
        if not item or item.get('is_group'):
            continue
        rows = estimate_line.estimate_id._jakh_budget_lines(item, wbs)
        if not rows or wbs.currency_id.compare_amounts(sum(row['amount'] for row in rows), wbs.budget_amount):
            continue
        wbs.budget_line_ids.with_context(jakh_budget_line_system=True).unlink()
        Line.create(rows)
