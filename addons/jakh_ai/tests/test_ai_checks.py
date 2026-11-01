"""Every fixed check: a seeded issue, a clean control and a not-evaluable case, plus the boundaries.

The checks are pure functions of the facts a collector gathered (lib/checks.py), so these run
without business records; the collectors are covered by the other test files.
"""
from datetime import date, timedelta

from odoo.tests import TransactionCase, tagged

from ..lib import checks as C

TODAY = date(2026, 10, 31)
AED = {'currency': 'AED', 'tax': 'tax_exclusive'}


def money(raw):
    return {'raw': raw, 'value': '{:,.2f} AED'.format(raw), **AED}


def day(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


def ctx(**kwargs):
    return C.Context(TODAY, **kwargs)


def find(results, check_id):
    matches = [item for item in results if item['id'] == check_id]
    assert matches, check_id
    return matches[0]


IPC_OPEN = {'state': 'submitted', 'contract_state': 'active', 'independent': {'required': False, 'same_person': []},
            'review_since': day(-2), 'dry_run': {'amounts': {'net_before_tax': '100.00 AED (tax_exclusive)'}}}
PRICED_OUT = {'state': 'priced', 'priced': True, 'owner_priced': True, 'scope': 'out', 'client_value': money(100)}
WBS_CONTROL = {'budget': money(1000), 'variance': money(100), 'remaining': money(200), 'committed': money(800),
               'actual': money(300), 'forecast': money(900), 'forecast_approved': True}
SUMMARY = {'cpi': 1.02, 'spi': 1.0, 'actual_cost': 500.0, 'planned_value': 600.0, 'revised_revenue': 1000.0,
           'forecast_margin': 150.0, 'revised_budget': 800.0, 'commitments': 600.0, 'missing_progress_wbs': 0,
           'forecast_fallback_wbs': 0, 'unbilled_days': 3}

# (check id, model, facts, context kwargs, expected result, expected severity or None)
CASES = [
    # Generic
    ('gen.overdue_date', 'res.partner', {'due_dates': {'validity_date': day(-3)}}, {}, 'hit', 'medium'),
    ('gen.overdue_date', 'res.partner', {'due_dates': {'validity_date': day(-31)}}, {}, 'hit', 'high'),
    ('gen.overdue_date', 'res.partner', {'due_dates': {'validity_date': day(3)}}, {}, 'clear', None),
    ('gen.overdue_date', 'res.partner', {'final': True, 'due_dates': {'validity_date': day(-3)}}, {}, 'not_evaluable', None),
    ('gen.approval_overdue', 'res.partner', {'approval': {'waiting_since': day(-5), 'due_days': 2, 'step': 'PM'}}, {}, 'hit', 'high'),
    ('gen.approval_overdue', 'res.partner', {'approval': {'waiting_since': day(-1), 'due_days': 2, 'step': 'PM'}}, {}, 'clear', None),
    ('gen.approval_overdue', 'res.partner', {'approval': {'waiting_since': day(-1), 'due_days': None}}, {}, 'not_evaluable', None),
    ('gen.activity_overdue', 'res.partner', {'activities': [{'deadline': day(-1), 'evidence': 'r1'}]}, {}, 'hit', 'medium'),
    ('gen.activity_overdue', 'res.partner', {'activities': [{'deadline': day(2), 'evidence': 'r1'}]}, {}, 'clear', None),
    ('gen.activity_overdue', 'res.partner', {'activities': None}, {}, 'not_evaluable', None),
    ('gen.stale_state', 'res.partner', {'state': 'draft', 'state_since': day(-40)}, {}, 'hit', 'low'),
    ('gen.stale_state', 'res.partner', {'state': 'draft', 'state_since': day(-4)}, {}, 'clear', None),
    ('gen.stale_state', 'res.partner', {'state': 'draft', 'state_since': None}, {}, 'not_evaluable', None),
    # A steady running state (released WBS line, active contract, confirmed order) is never stale.
    ('gen.stale_state', 'jakh.wbs', {'state': 'released', 'steady': True, 'state_since': day(-400)}, {}, 'not_evaluable', None),
    ('gen.instruction_text', 'res.partner', {'instruction_text': ['f5']}, {}, 'hit', 'medium'),
    ('gen.instruction_text', 'res.partner', {}, {}, 'clear', None),
    # Client certificates
    ('ipc.dry_run', 'jakh.payment.certificate', {**IPC_OPEN, 'dry_run': {'refused': 'Deduction reason missing'}}, {}, 'hit', 'high'),
    ('ipc.dry_run', 'jakh.payment.certificate', {**IPC_OPEN, 'state': 'draft', 'dry_run': {'refused': 'x'}}, {}, 'hit', 'medium'),
    ('ipc.dry_run', 'jakh.payment.certificate', IPC_OPEN, {}, 'clear', None),
    ('ipc.dry_run', 'jakh.payment.certificate', {**IPC_OPEN, 'dry_run': None}, {}, 'not_evaluable', None),
    ('ipc.over_quantity', 'jakh.payment.certificate', {**IPC_OPEN, 'dry_run': None,
                                                        'quantity_lines': [{'cumulative': 12, 'limit': 10, 'evidence': 't1.1'}]}, {}, 'hit', 'high'),
    ('ipc.over_quantity', 'jakh.payment.certificate', {**IPC_OPEN, 'dry_run': None,
                                                        'quantity_lines': [{'cumulative': 10, 'limit': 10, 'evidence': 't1.1'}]}, {}, 'clear', None),
    ('ipc.over_quantity', 'jakh.payment.certificate', IPC_OPEN, {}, 'not_evaluable', None),
    ('ipc.contract_config', 'jakh.payment.certificate', {**IPC_OPEN, 'contract_state': 'draft'}, {}, 'hit', 'high'),
    ('ipc.contract_config', 'jakh.payment.certificate', IPC_OPEN, {}, 'clear', None),
    ('ipc.contract_config', 'jakh.payment.certificate', {**IPC_OPEN, 'contract_state': None}, {}, 'not_evaluable', None),
    ('ipc.integrity', 'jakh.payment.certificate', {'state': 'approved', 'integrity': {'problems': ['period']}}, {}, 'hit', 'low'),
    ('ipc.integrity', 'jakh.payment.certificate', {'state': 'approved', 'integrity': {'problems': []}}, {}, 'clear', None),
    ('ipc.integrity', 'jakh.payment.certificate', IPC_OPEN, {}, 'not_evaluable', None),
    ('ipc.not_invoiced', 'jakh.payment.certificate', {'state': 'approved', 'approved_at': day(-20), 'has_invoice': False}, {}, 'hit', 'high'),
    ('ipc.not_invoiced', 'jakh.payment.certificate', {'state': 'approved', 'approved_at': day(-3), 'has_invoice': False}, {}, 'clear', None),
    ('ipc.not_invoiced', 'jakh.payment.certificate', {'state': 'approved', 'invoice_visible': False}, {}, 'not_evaluable', None),
    ('ipc.review_waiting', 'jakh.payment.certificate', {**IPC_OPEN, 'review_since': day(-9)}, {}, 'hit', 'medium'),
    ('ipc.review_waiting', 'jakh.payment.certificate', IPC_OPEN, {}, 'clear', None),
    ('ipc.review_waiting', 'jakh.payment.certificate', {**IPC_OPEN, 'review_since': None}, {}, 'not_evaluable', None),
    ('ipc.independent_review', 'jakh.payment.certificate', {**IPC_OPEN, 'independent': {'required': True, 'same_person': ['finance:approved:person_1']}},
     {}, 'hit', 'high'),
    ('ipc.independent_review', 'jakh.payment.certificate', {**IPC_OPEN, 'independent': {'required': False, 'same_person': ['finance:approved:person_1']}},
     {}, 'hit', 'low'),
    ('ipc.independent_review', 'jakh.payment.certificate', IPC_OPEN, {}, 'clear', None),
    ('ipc.independent_review', 'jakh.payment.certificate', {**IPC_OPEN, 'independent': None}, {}, 'not_evaluable', None),
    # Claims: the time bar depends on whose claim it is
    ('clm.time_bar', 'jakh.claim', {'party': 'contractor', 'next_due': day(5), 'next_step': 'notice_due', 'attachments': 1}, {}, 'hit', 'critical'),
    ('clm.time_bar', 'jakh.claim', {'party': 'employer', 'next_due': day(5), 'next_step': 'notice_due', 'attachments': 1}, {}, 'hit', 'medium'),
    ('clm.time_bar', 'jakh.claim', {'party': 'contractor', 'next_due': day(20), 'next_step': 'notice_due', 'attachments': 1}, {}, 'clear', None),
    ('clm.time_bar', 'jakh.claim', {'final': True, 'attachments': 1}, {}, 'not_evaluable', None),
    ('clm.records', 'jakh.claim', {'party': 'contractor', 'change_event': False, 'attachments': 0}, {}, 'hit', 'medium'),
    ('clm.records', 'jakh.claim', {'party': 'contractor', 'change_event': True, 'attachments': 0}, {}, 'clear', None),
    ('clm.records', 'jakh.claim', {'party': 'contractor', 'attachments': None}, {}, 'not_evaluable', None),
    # Change events: a notice only for a clause-20 basis or a disputed scope, at medium
    ('chg.notice', 'jakh.change.event', {'state': 'open', 'basis': 'claim', 'scope': 'out', 'date': day(-25), 'has_claim': False}, {}, 'hit', 'medium'),
    ('chg.notice', 'jakh.change.event', {'state': 'open', 'basis': 'claim', 'scope': 'out', 'date': day(-25), 'has_claim': True}, {}, 'clear', None),
    ('chg.notice', 'jakh.change.event', {'state': 'open', 'basis': '13.3.1', 'scope': 'out', 'date': day(-60), 'has_claim': False},
     {}, 'not_evaluable', None),
    ('chg.scope_tbd', 'jakh.change.event', {'state': 'open', 'basis': '13.3.1', 'scope': 'tbd', 'date': day(-20)}, {}, 'hit', 'medium'),
    ('chg.scope_tbd', 'jakh.change.event', {'state': 'open', 'basis': '13.3.1', 'scope': 'out', 'date': day(-20)}, {}, 'clear', None),
    ('chg.scope_tbd', 'jakh.change.event', {'state': 'closed', 'scope': 'tbd'}, {}, 'not_evaluable', None),
    ('chg.negative_margin', 'jakh.change.event', {**PRICED_OUT, 'margin': money(-10)}, {}, 'hit', 'high'),
    ('chg.negative_margin', 'jakh.change.event', {**PRICED_OUT, 'margin': money(80)}, {}, 'clear', None),
    ('chg.negative_margin', 'jakh.change.event', {**PRICED_OUT, 'margin': None}, {}, 'not_evaluable', None),
    # An in-scope change priced with subcontract variations only: a cost, not an underpriced change.
    ('chg.negative_margin', 'jakh.change.event', {**PRICED_OUT, 'scope': 'in', 'owner_priced': False, 'margin': money(-40000),
                                                  'client_value': money(0)}, {}, 'not_evaluable', None),
    ('chg.negative_margin', 'jakh.change.event', {**PRICED_OUT, 'scope': 'contingency', 'margin': money(-5)}, {}, 'not_evaluable', None),
    # An omission whose credit is above the cost saved: margin lost, reported apart, low.
    ('chg.negative_margin', 'jakh.change.event', {**PRICED_OUT, 'client_value': money(-100), 'margin': money(-20)}, {}, 'not_evaluable', None),
    ('chg.omission_margin', 'jakh.change.event', {**PRICED_OUT, 'client_value': money(-100), 'margin': money(-20)}, {}, 'hit', 'low'),
    ('chg.omission_margin', 'jakh.change.event', {**PRICED_OUT, 'client_value': money(-100), 'margin': money(5)}, {}, 'clear', None),
    ('chg.omission_margin', 'jakh.change.event', {**PRICED_OUT, 'margin': money(-20)}, {}, 'not_evaluable', None),
    ('chg.time_gap', 'jakh.change.event', {'state': 'approved', 'time_requested': 6, 'time_granted': 4}, {}, 'hit', 'medium'),
    ('chg.time_gap', 'jakh.change.event', {'state': 'approved', 'time_requested': 6, 'time_granted': 6}, {}, 'clear', None),
    ('chg.time_gap', 'jakh.change.event', {'state': 'open', 'time_requested': 0}, {}, 'not_evaluable', None),
    # Variations
    ('var.priced_waiting', 'jakh.project.variation', {'state': 'priced', 'state_since': day(-20)}, {}, 'hit', 'medium'),
    ('var.priced_waiting', 'jakh.project.variation', {'state': 'priced', 'state_since': day(-2)}, {}, 'clear', None),
    ('var.priced_waiting', 'jakh.project.variation', {'state': 'draft'}, {}, 'not_evaluable', None),
    ('var.approved_not_certified', 'jakh.project.variation', {'state': 'approved', 'variation_type': 'owner', 'approved_at': day(-40)}, {}, 'hit', 'medium'),
    ('var.approved_not_certified', 'jakh.project.variation', {'state': 'approved', 'variation_type': 'owner', 'approved_at': day(-4)}, {}, 'clear', None),
    ('var.approved_not_certified', 'jakh.project.variation', {'state': 'approved', 'variation_type': 'owner'}, {}, 'not_evaluable', None),
    # Never certified by a client certificate: a subcontract variation and an unperformed scope omission.
    ('var.approved_not_certified', 'jakh.project.variation', {'state': 'approved', 'variation_type': 'subcontract', 'approved_at': day(-400)},
     {}, 'not_evaluable', None),
    ('var.approved_not_certified', 'jakh.project.variation', {'state': 'approved', 'variation_type': 'owner', 'scope_omission': True,
                                                              'approved_at': day(-400)}, {}, 'not_evaluable', None),
    ('var.cumulative_pct', 'jakh.project.variation', {'variation_type': 'owner', 'has_contract': True,
                                                       'cumulative': {'approved': 150, 'contract_value': 1000}}, {}, 'hit', 'medium'),
    ('var.cumulative_pct', 'jakh.project.variation', {'variation_type': 'owner', 'has_contract': True,
                                                       'cumulative': {'approved': 50, 'contract_value': 1000}}, {}, 'clear', None),
    ('var.cumulative_pct', 'jakh.project.variation', {'variation_type': 'owner', 'has_contract': True, 'cumulative': None},
     {}, 'not_evaluable', None),
    ('var.omission', 'jakh.project.variation', {'effect': 'omission'}, {}, 'hit', 'low'),
    ('var.omission', 'jakh.project.variation', {'effect': 'addition'}, {}, 'clear', None),
    # Requisitions: the approval's budget test without the requisition's own reservation
    ('pr.budget', 'jakh.purchase.request', {'state': 'submitted', 'budget': {'requested': 700, 'remaining_without_this': 500,
                                                                             'requested_fact': 'a', 'remaining_fact': 'b'}}, {}, 'hit', 'critical'),
    ('pr.budget', 'jakh.purchase.request', {'state': 'draft', 'budget': {'requested': 700, 'remaining_without_this': 500,
                                                                         'requested_fact': 'a', 'remaining_fact': 'b'}}, {}, 'hit', 'high'),
    ('pr.budget', 'jakh.purchase.request', {'state': 'submitted', 'budget': {'requested': 500, 'remaining_without_this': 500,
                                                                             'requested_fact': 'a', 'remaining_fact': 'b'}}, {}, 'clear', None),
    ('pr.budget', 'jakh.purchase.request', {'state': 'submitted', 'budget': None}, {}, 'not_evaluable', None),
    ('pr.wbs_not_released', 'jakh.purchase.request', {'state': 'submitted', 'wbs_state': 'draft'}, {}, 'hit', 'high'),
    ('pr.wbs_not_released', 'jakh.purchase.request', {'state': 'submitted', 'wbs_state': 'released'}, {}, 'clear', None),
    ('pr.wbs_not_released', 'jakh.purchase.request', {'state': 'approved', 'wbs_state': 'draft'}, {}, 'not_evaluable', None),
    ('pr.approved_not_ordered', 'jakh.purchase.request', {'state': 'approved', 'approved_at': day(-9)}, {}, 'hit', 'medium'),
    ('pr.approved_not_ordered', 'jakh.purchase.request', {'state': 'approved', 'approved_at': day(-2)}, {}, 'clear', None),
    ('pr.approved_not_ordered', 'jakh.purchase.request', {'state': 'draft'}, {}, 'not_evaluable', None),
    ('pr.need_date_past', 'jakh.purchase.request', {'state': 'approved', 'required_date': day(-1)}, {}, 'hit', 'high'),
    ('pr.need_date_past', 'jakh.purchase.request', {'state': 'approved', 'required_date': day(5)}, {}, 'clear', None),
    ('pr.need_date_past', 'jakh.purchase.request', {'state': 'released', 'required_date': day(-1)}, {}, 'not_evaluable', None),
    # Purchase orders
    ('po.budget', 'purchase.order', {'state': 'draft', 'budget': {'mode': 'warn', 'lines': [{'delta': 900, 'remaining_without_this': 600}]}},
     {}, 'hit', 'critical'),
    ('po.budget', 'purchase.order', {'state': 'draft', 'budget': {'mode': 'block', 'lines': [{'delta': 900, 'remaining_without_this': 600}]}},
     {}, 'hit', 'high'),
    ('po.budget', 'purchase.order', {'state': 'purchase', 'budget': {'mode': 'warn', 'lines': [{'delta': 500, 'remaining_without_this': 600}]}},
     {}, 'clear', None),
    ('po.budget', 'purchase.order', {'state': 'draft', 'budget': None}, {}, 'not_evaluable', None),
    ('po.no_wbs', 'purchase.order', {'state': 'draft', 'requires_wbs': True, 'lines_without_wbs': ['f3']}, {}, 'hit', 'high'),
    ('po.no_wbs', 'purchase.order', {'state': 'draft', 'requires_wbs': True, 'lines_without_wbs': []}, {}, 'clear', None),
    ('po.no_wbs', 'purchase.order', {'state': 'draft', 'requires_wbs': False, 'lines_without_wbs': ['f3']}, {}, 'not_evaluable', None),
    ('po.late_delivery', 'purchase.order', {'state': 'purchase', 'date_planned': day(-2), 'received_in_full': False}, {}, 'hit', 'high'),
    ('po.late_delivery', 'purchase.order', {'state': 'purchase', 'date_planned': day(-2), 'received_in_full': True}, {}, 'clear', None),
    ('po.late_delivery', 'purchase.order', {'state': 'draft', 'date_planned': day(-2), 'received_in_full': None}, {}, 'not_evaluable', None),
    ('po.price_jump', 'purchase.order', {'state': 'draft', 'price_history': [{'price': 120, 'last': 100}]}, {}, 'hit', 'medium'),
    ('po.price_jump', 'purchase.order', {'state': 'draft', 'price_history': [{'price': 110, 'last': 100}]}, {}, 'clear', None),
    ('po.price_jump', 'purchase.order', {'state': 'draft', 'price_history': None}, {}, 'not_evaluable', None),
    ('po.after_invoice', 'purchase.order', {'state': 'purchase', 'date_order': day(-1), 'bill_dates': [day(-5)]}, {}, 'hit', 'high'),
    ('po.after_invoice', 'purchase.order', {'state': 'purchase', 'date_order': day(-9), 'bill_dates': [day(-5)]}, {}, 'clear', None),
    ('po.after_invoice', 'purchase.order', {'state': 'purchase', 'date_order': day(-1), 'bill_dates': None}, {}, 'not_evaluable', None),
    # WBS: one finding for over-commitment and overrun
    ('wbs.cost_position', 'jakh.wbs', {'state': 'released', 'control': {**WBS_CONTROL, 'variance': money(-1)}}, {}, 'hit', 'high'),
    ('wbs.cost_position', 'jakh.wbs', {'state': 'released', 'control': {**WBS_CONTROL, 'variance': money(-150)}}, {}, 'hit', 'critical'),
    ('wbs.cost_position', 'jakh.wbs', {'state': 'released', 'control': {**WBS_CONTROL, 'variance': money(1)}}, {}, 'clear', None),
    ('wbs.cost_position', 'jakh.wbs', {'state': 'released', 'control': None}, {}, 'not_evaluable', None),
    ('wbs.no_forecast', 'jakh.wbs', {'state': 'released', 'control': {**WBS_CONTROL, 'forecast_approved': False}}, {}, 'hit', 'medium'),
    ('wbs.no_forecast', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL}, {}, 'clear', None),
    ('wbs.no_forecast', 'jakh.wbs', {'state': 'released', 'control': {**WBS_CONTROL, 'forecast_approved': False,
                                                                       'remaining': money(-50)}}, {}, 'not_evaluable', None),
    ('wbs.spend_vs_progress', 'jakh.wbs', {'state': 'released', 'control': {**WBS_CONTROL, 'actual': money(600)}, 'progress_percent': 20.0},
     {}, 'hit', 'medium'),
    ('wbs.spend_vs_progress', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL, 'progress_percent': 30.0}, {}, 'clear', None),
    ('wbs.spend_vs_progress', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL, 'progress_percent': None}, {}, 'not_evaluable', None),
    ('wbs.draft_with_cost', 'jakh.wbs', {'state': 'draft', 'control': WBS_CONTROL}, {}, 'hit', 'high'),
    ('wbs.draft_with_cost', 'jakh.wbs', {'state': 'draft', 'control': {**WBS_CONTROL, 'committed': money(0), 'actual': money(0)}},
     {}, 'clear', None),
    ('wbs.draft_with_cost', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL}, {}, 'not_evaluable', None),
    # A summary line (the preliminaries section, a BOQ group) stays a draft and shows the cost of the released lines
    # under it, which carry the forecasts (plan M1).
    ('wbs.draft_with_cost', 'jakh.wbs', {'state': 'draft', 'summary': True, 'control': WBS_CONTROL}, {}, 'not_evaluable', None),
    ('wbs.no_forecast', 'jakh.wbs', {'state': 'draft', 'summary': True, 'control': {**WBS_CONTROL, 'forecast_approved': False}}, {},
     'not_evaluable', None),
    ('bl.over_budget', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL, 'budget_lines': [{'over_budget': True}]}, {}, 'hit', 'medium'),
    ('bl.over_budget', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL, 'budget_lines': [{'over_budget': False}]}, {}, 'clear', None),
    ('bl.over_budget', 'jakh.wbs', {'state': 'released', 'control': WBS_CONTROL, 'budget_lines': None}, {}, 'not_evaluable', None),
    # Projects: an undefined index is not red
    ('prj.cpi', 'project.project', {'summary': {**SUMMARY, 'cpi': 0.9}}, {}, 'hit', 'high'),
    ('prj.cpi', 'project.project', {'summary': {**SUMMARY, 'cpi': 0.97}}, {}, 'hit', 'medium'),
    ('prj.cpi', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.cpi', 'project.project', {'summary': {**SUMMARY, 'cpi': 0.0, 'actual_cost': 0.0}}, {}, 'not_evaluable', None),
    ('prj.spi', 'project.project', {'summary': {**SUMMARY, 'spi': 0.5}}, {}, 'hit', 'high'),
    ('prj.spi', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.spi', 'project.project', {'summary': {**SUMMARY, 'spi': 0.0, 'planned_value': 0.0}}, {}, 'not_evaluable', None),
    ('prj.margin', 'project.project', {'summary': {**SUMMARY, 'forecast_margin': -20.0}}, {}, 'hit', 'critical'),
    ('prj.margin', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.margin', 'project.project', {'summary': {**SUMMARY, 'revised_revenue': 0.0}}, {}, 'not_evaluable', None),
    ('prj.commitment', 'project.project', {'summary': {**SUMMARY, 'commitments': 900.0}}, {}, 'hit', 'high'),
    ('prj.commitment', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.commitment', 'project.project', {'summary': {**SUMMARY, 'revised_budget': 0.0}}, {}, 'not_evaluable', None),
    ('prj.missing_progress', 'project.project', {'summary': {**SUMMARY, 'missing_progress_wbs': 2}}, {}, 'hit', 'medium'),
    ('prj.missing_progress', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.missing_progress', 'project.project', {'summary': {**SUMMARY, 'missing_progress_wbs': None}}, {}, 'not_evaluable', None),
    ('prj.fallback', 'project.project', {'summary': {**SUMMARY, 'forecast_fallback_wbs': 1}}, {}, 'hit', 'medium'),
    ('prj.fallback', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.fallback', 'project.project', {'summary': {**SUMMARY, 'forecast_fallback_wbs': None}}, {}, 'not_evaluable', None),
    ('prj.unbilled', 'project.project', {'summary': {**SUMMARY, 'unbilled_days': 45}}, {}, 'hit', 'high'),
    ('prj.unbilled', 'project.project', {'summary': SUMMARY}, {}, 'clear', None),
    ('prj.unbilled', 'project.project', {'summary': {**SUMMARY, 'unbilled_days': None}}, {}, 'not_evaluable', None),
    ('prj.alerts', 'project.project', {'summary': SUMMARY, 'alerts': [{'state': 'escalated'}]}, {}, 'hit', 'high'),
    ('prj.alerts', 'project.project', {'summary': SUMMARY, 'alerts': []}, {}, 'clear', None),
    ('prj.alerts', 'project.project', {'summary': SUMMARY, 'alerts': None}, {}, 'not_evaluable', None),
    # Approvals inbox (client action; get_inbox rows)
    ('apr.overdue', '@approvals', {'inbox': [{'overdue': True, 'age_days': 3, 'evidence': 'r1'}]}, {}, 'hit', 'high'),
    ('apr.overdue', '@approvals', {'inbox': [{'overdue': False, 'age_days': 3, 'evidence': 'r1'}]}, {}, 'clear', None),
    ('apr.overdue', '@approvals', {'inbox': None}, {}, 'not_evaluable', None),
    ('apr.oldest', '@approvals', {'inbox': [{'overdue': False, 'age_days': 20, 'evidence': 'r1'}]}, {}, 'hit', 'medium'),
    ('apr.oldest', '@approvals', {'inbox': [{'overdue': False, 'age_days': 3, 'evidence': 'r1'}]}, {}, 'clear', None),
    ('apr.oldest', '@approvals', {'inbox': None}, {}, 'not_evaluable', None),
    # Quality, documents, guarantees
    ('qa.overdue_severe', 'jakh.assurance.case', {'state': 'in_progress', 'severity': 'high', 'kind': 'incident', 'is_overdue': True,
                                                   'due_date': day(-2), 'similar_recent': 1}, {}, 'hit', 'critical'),
    ('qa.overdue_severe', 'jakh.assurance.case', {'state': 'in_progress', 'severity': 'high', 'kind': 'ncr', 'is_overdue': True,
                                                   'due_date': day(-2), 'similar_recent': 1}, {}, 'hit', 'high'),
    ('qa.overdue_severe', 'jakh.assurance.case', {'state': 'in_progress', 'severity': 'low', 'is_overdue': True, 'similar_recent': 1},
     {}, 'clear', None),
    ('qa.overdue_severe', 'jakh.assurance.case', {'state': 'closed', 'final': True, 'similar_recent': 1}, {}, 'not_evaluable', None),
    ('qa.unverified', 'jakh.assurance.case', {'state': 'resolved', 'resolved_at': day(-10), 'similar_recent': 1}, {}, 'hit', 'medium'),
    ('qa.unverified', 'jakh.assurance.case', {'state': 'resolved', 'resolved_at': day(-1), 'similar_recent': 1}, {}, 'clear', None),
    ('qa.unverified', 'jakh.assurance.case', {'state': 'draft', 'similar_recent': 1}, {}, 'not_evaluable', None),
    ('qa.recurrence', 'jakh.assurance.case', {'state': 'draft', 'similar_recent': 3}, {}, 'hit', 'medium'),
    ('qa.recurrence', 'jakh.assurance.case', {'state': 'draft', 'similar_recent': 1}, {}, 'clear', None),
    ('qa.recurrence', 'jakh.assurance.case', {'state': 'draft', 'similar_recent': None}, {}, 'not_evaluable', None),
    ('doc.review_overdue', 'jakh.document.revision', {'state': 'submitted', 'due_date': day(-2)}, {}, 'hit', 'medium'),
    ('doc.review_overdue', 'jakh.document.revision', {'state': 'submitted', 'due_date': day(2)}, {}, 'clear', None),
    ('doc.review_overdue', 'jakh.document.revision', {'state': 'approved', 'due_date': day(-2)}, {}, 'not_evaluable', None),
    ('doc.superseded_ifc', 'jakh.document.revision', {'register_status': 'superseded', 'issued_for_construction': True,
                                                       'site_issue': {'is_site_issue': True, 'current_issued': False, 'current': 'B'}}, {}, 'hit', 'high'),
    # Rev A issued for construction, then rev B issued for construction: A is history, never a finding.
    ('doc.superseded_ifc', 'jakh.document.revision', {'register_status': 'superseded', 'issued_for_construction': True,
                                                       'site_issue': {'is_site_issue': False, 'current_issued': True, 'current': 'B'}}, {}, 'clear', None),
    ('doc.superseded_ifc', 'jakh.document.revision', {'register_status': 'current', 'issued_for_construction': True}, {}, 'not_evaluable', None),
    ('bg.expiry', 'jakh.bank.guarantee', {'state': 'active', 'days_to_expiry': 5}, {}, 'hit', 'critical'),
    ('bg.expiry', 'jakh.bank.guarantee', {'state': 'active', 'days_to_expiry': 20}, {}, 'hit', 'high'),
    ('bg.expiry', 'jakh.bank.guarantee', {'state': 'active', 'days_to_expiry': 90}, {}, 'clear', None),
    ('bg.expiry', 'jakh.bank.guarantee', {'state': 'released', 'days_to_expiry': 5}, {}, 'not_evaluable', None),
    # Site diaries (working days: Monday to Saturday, the reviewed UAE holidays)
    ('dia.not_submitted', 'jakh.site.diary', {'state': 'draft', 'date': day(-3), 'diary_dates': [day(-i) for i in range(1, 8)]},
     {'working_day': lambda d: d.weekday() < 6}, 'hit', 'medium'),
    ('dia.not_submitted', 'jakh.site.diary', {'state': 'draft', 'date': day(0), 'diary_dates': []},
     {'working_day': lambda d: d.weekday() < 6}, 'clear', None),
    ('dia.not_submitted', 'jakh.site.diary', {'state': 'submitted', 'date': day(-3), 'diary_dates': []},
     {'working_day': lambda d: d.weekday() < 6}, 'not_evaluable', None),
    ('dia.missing_days', 'jakh.site.diary', {'state': 'submitted', 'date': day(-1), 'diary_dates': [day(-1)]},
     {'working_day': lambda d: d.weekday() < 6}, 'hit', 'medium'),
    ('dia.missing_days', 'jakh.site.diary', {'state': 'submitted', 'date': day(-1), 'diary_dates': [day(-i) for i in range(1, 8)]},
     {'working_day': lambda d: d.weekday() < 6}, 'clear', None),
    ('dia.missing_days', 'jakh.site.diary', {'state': 'submitted', 'date': day(-1), 'diary_dates': []}, {}, 'not_evaluable', None),
    ('dia.delay_no_event', 'jakh.site.diary', {'state': 'submitted', 'date': day(-10), 'diary_dates': [], 'has_delay': True,
                                                'change_events_after': 0}, {}, 'hit', 'high'),
    ('dia.delay_no_event', 'jakh.site.diary', {'state': 'submitted', 'date': day(-10), 'diary_dates': [], 'has_delay': True,
                                                'change_events_after': 1}, {}, 'clear', None),
    ('dia.delay_no_event', 'jakh.site.diary', {'state': 'submitted', 'date': day(-10), 'diary_dates': [], 'has_delay': False},
     {}, 'not_evaluable', None),
    # Programme
    ('sch.critical_late', 'jakh.schedule.activity', {'status': 'in_progress', 'critical': True, 'finish_variance': 4, 'total_float': 0},
     {}, 'hit', 'high'),
    ('sch.critical_late', 'jakh.schedule.activity', {'status': 'in_progress', 'critical': True, 'finish_variance': 0, 'total_float': 0},
     {}, 'clear', None),
    ('sch.critical_late', 'jakh.schedule.activity', {'status': 'in_progress', 'critical': False, 'finish_variance': 4, 'total_float': 0},
     {}, 'not_evaluable', None),
    ('sch.negative_float', 'jakh.schedule.activity', {'status': 'in_progress', 'critical': True, 'finish_variance': 0, 'total_float': -2},
     {}, 'hit', 'high'),
    ('sch.negative_float', 'jakh.schedule.activity', {'status': 'in_progress', 'critical': True, 'finish_variance': 0, 'total_float': 3},
     {}, 'clear', None),
    ('sch.negative_float', 'jakh.schedule.activity', {'status': 'complete', 'total_float': -2}, {}, 'not_evaluable', None),
    ('sch.progress_unaccepted', 'jakh.project.schedule.progress', {'state': 'submitted', 'state_since': day(-9)}, {}, 'hit', 'medium'),
    ('sch.progress_unaccepted', 'jakh.project.schedule.progress', {'state': 'submitted', 'state_since': day(-2)}, {}, 'clear', None),
    ('sch.progress_unaccepted', 'jakh.project.schedule.progress', {'state': 'accepted'}, {}, 'not_evaluable', None),
]
ALWAYS_EVALUABLE = {'gen.instruction_text', 'var.omission'}


@tagged('post_install', '-at_install', 'jakh')
class TestAiChecks(TransactionCase):
    def test_each_check_seeded_issue_clean_control_and_not_evaluable(self):
        for check_id, model, facts, context, expected, severity in CASES:
            with self.subTest(check=check_id, expected=expected, facts=facts):
                facts = {'ev': {}, **facts}
                results = C.approvals(facts, ctx(**context)) if model == '@approvals' else C.run(model, facts, ctx(**context))
                found = find(results, check_id)
                self.assertEqual(found['result'], expected)
                if severity:
                    self.assertEqual(found['severity'], severity)

    def test_every_catalogued_check_has_all_three_cases(self):
        seen = {}
        for check_id, _model, _facts, _context, expected, _severity in CASES:
            seen.setdefault(check_id, set()).add(expected)
        self.assertEqual(set(seen), set(C.CATALOGUE))
        for check_id, outcomes in seen.items():
            required = {'hit', 'clear'} | (set() if check_id in ALWAYS_EVALUABLE else {'not_evaluable'})
            self.assertLessEqual(required, outcomes, check_id)

    def test_claim_boundaries_at_seven_and_eight_days_and_passed(self):
        base = {'ev': {}, 'party': 'contractor', 'next_step': 'notice_due', 'attachments': 1}
        for offset, expected in ((7, 'hit'), (8, 'clear'), (-1, 'hit')):
            with self.subTest(offset=offset):
                found = find(C.run('jakh.claim', {**base, 'next_due': day(offset)}, ctx()), 'clm.time_bar')
                self.assertEqual((found['result'], found['days_left']), (expected, offset))
                self.assertEqual(found['source'], 'fidic_default')

    def test_variance_sign_and_missing_progress_is_never_zero(self):
        over = find(C.run('jakh.wbs', {'ev': {}, 'state': 'released', 'control': {**WBS_CONTROL, 'variance': money(-1)}}, ctx()),
                    'wbs.cost_position')
        under = find(C.run('jakh.wbs', {'ev': {}, 'state': 'released', 'control': {**WBS_CONTROL, 'variance': money(1)}}, ctx()),
                     'wbs.cost_position')
        self.assertEqual((over['result'], under['result']), ('hit', 'clear'))
        missing = find(C.run('jakh.wbs', {'ev': {}, 'state': 'released', 'control': WBS_CONTROL, 'progress_percent': None}, ctx()),
                       'wbs.spend_vs_progress')
        self.assertEqual((missing['result'], missing['reason']), ('not_evaluable', 'missing'))

    def test_one_finding_for_overcommitment_on_budget_fallback(self):
        control = {**WBS_CONTROL, 'variance': money(-200), 'remaining': money(-200), 'forecast_approved': False}
        results = C.run('jakh.wbs', {'ev': {}, 'state': 'released', 'control': control}, ctx())
        hits = [item['id'] for item in results if item['result'] == 'hit']
        self.assertEqual(hits, ['wbs.cost_position'])
        self.assertEqual(find(results, 'wbs.cost_position')['measured']['forecast_basis'], 'budget_fallback')

    def test_threshold_lookup_project_policy_then_default_with_source(self):
        facts = {'ev': {}, 'summary': {**SUMMARY, 'cpi': 0.9}}
        default = find(C.run('project.project', facts, ctx()), 'prj.cpi')
        self.assertEqual((default['threshold'], default['source']), (0.95, 'jakh_default'))
        policy = {'cpi': {'threshold': 0.85, 'comparison': 'lt', 'name': 'QA tight CPI'}}
        governed = find(C.run('project.project', facts, ctx(policies=policy)), 'prj.cpi')
        self.assertEqual((governed['result'], governed['threshold'], governed['source'], governed['policy']),
                         ('clear', 0.85, 'project_policy', 'QA tight CPI'))
        # A metric without an approved policy keeps the code default.
        self.assertEqual(find(C.run('project.project', facts, ctx(policies=policy)), 'prj.spi')['source'], 'jakh_default')
        # A policy that alerts in the other direction (margin above 25%: a front-loaded forecast?) answers
        # another question: the code default applies, and the source says so. A healthy margin stays clear.
        healthy = {'ev': {}, 'summary': {**SUMMARY, 'forecast_margin': 200.0}}       # 20%
        other = {'forecast_margin_percent': {'threshold': 25, 'comparison': 'gt', 'name': 'QA front-loading watch'}}
        margin = find(C.run('project.project', healthy, ctx(policies=other)), 'prj.margin')
        self.assertEqual((margin['result'], margin['threshold'], margin['source'], margin['policy']),
                         ('clear', 0, 'policy_other_direction', 'QA front-loading watch'))
        below = {'forecast_margin_percent': {'threshold': 25, 'comparison': 'lt', 'name': 'QA tight margin'}}
        self.assertEqual(find(C.run('project.project', healthy, ctx(policies=below)), 'prj.margin')['result'], 'hit')
        self.assertEqual(set(C.THRESHOLD_POLICY_METRICS.values()) - {'cpi', 'spi', 'forecast_margin_percent', 'commitment_percent',
                                                                     'unbilled_days', 'unbilled_amount', 'forecast_overrun_percent'}, set())

    def test_amounts_in_two_currencies_are_never_added(self):
        """Checks compare amounts of one record in one currency; the price history skips other currencies
        (collector) and no check sums amount facts. The list aggregation keeps amounts per check, not summed."""
        from ..models.collect import aggregate
        results = [C.hit('po.budget', amount=100.0), C.hit('po.budget', amount=200.0)]
        merged = aggregate(results)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]['amount'], 100.0, 'The first record\'s amount is kept, never a sum')

    def test_working_days_refuse_dates_outside_the_reviewed_holidays(self):
        from ..lib import uae_calendar

        def working(value):
            uae_calendar.require_covered(value, value)
            return value.weekday() < 6 and value not in uae_calendar.HOLIDAY_DATES
        late = C.Context(uae_calendar.COVERED_UNTIL + timedelta(days=30), working_day=working)
        found = find(C.run('jakh.site.diary', {'ev': {}, 'state': 'submitted', 'date': None, 'diary_dates': []}, late),
                     'dia.missing_days')
        self.assertEqual((found['result'], found['reason']), ('not_evaluable', 'not_covered'))
        # 2 December 2026 (National Day) is not a working day for the diary check.
        self.assertFalse(working(date(2026, 12, 2)))
