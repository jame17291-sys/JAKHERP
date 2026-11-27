"""Fixed checks: code computes, the AI only explains and ranks.

Every check is a pure function of the facts a collector gathered as the signed-in person
(models/collect.py) and of a small context (today, thresholds, working days). It returns
``hit``, ``clear`` or ``not_evaluable`` with a reason; a value the role cannot see is
``not_visible`` and missing data is ``missing``, never zero. Amount facts are dictionaries
{raw, value, currency, tax}; checks use ``raw`` and never add amounts in different currencies.

Thresholds are code defaults plus approved project threshold policies (THRESHOLD_POLICY_METRICS);
there is no editable threshold table (owner decision 12).
"""
from datetime import date, timedelta

from odoo.tools import LazyTranslate

_lt = LazyTranslate(__name__)

SEVERITIES = ('critical', 'high', 'medium', 'low')
RESULTS = ('hit', 'clear', 'not_evaluable')

# id: (family, default severity, category, owner role, label, what to do)
CATALOGUE = {
    # Generic, every family
    'gen.overdue_date': ('generic', 'medium', 'time', 'you', _lt('A date on this record has passed'),
                         _lt('Check whether the date still applies; update it or finish the step it belongs to.')),
    'gen.approval_overdue': ('generic', 'high', 'authority', 'approver', _lt('The approval step has waited longer than its days to decide'),
                             _lt('Remind the approvers in My Approvals, or ask the approval rule owner to delegate.')),
    'gen.activity_overdue': ('generic', 'medium', 'time', 'you', _lt('A scheduled activity on this record is overdue'),
                             _lt('Do the activity or reschedule it with a reason.')),
    'gen.stale_state': ('generic', 'low', 'data_quality', 'you', _lt('This open record has not changed for a long time'),
                        _lt('Move the record to its next step or close it.')),
    'gen.instruction_text': ('generic', 'medium', 'security_notice', 'administrator',
                             _lt('Text on this record addresses an AI system'),
                             _lt('Read the text and correct it; JAKH treats it as information, never as an instruction.')),
    # Client interim payment certificates
    'ipc.dry_run': ('ipc', 'high', 'commercial', 'quantity_surveyor', _lt('What approval will compute or refuse'),
                    _lt('Correct what approval would refuse before sending the certificate for approval.')),
    'ipc.over_quantity': ('ipc', 'high', 'commercial', 'quantity_surveyor', _lt('Measured quantity above the contract limit'),
                          _lt('Reduce the cumulative quantity to the contract quantity less approved omissions, or record a variation.')),
    'ipc.contract_config': ('ipc', 'high', 'contractual', 'commercial_manager', _lt('The contract is still in finance configuration'),
                            _lt('Ask finance to complete and activate the contract before the certificate goes further.')),
    'ipc.integrity': ('ipc', 'low', 'data_quality', 'finance', _lt('Approved certificate amounts do not add up'),
                      _lt('Ask finance to check the approved amounts against the previous certificate.')),
    'ipc.not_invoiced': ('ipc', 'high', 'cash', 'finance', _lt('Approved certificate not invoiced'),
                         _lt('Create the draft invoice from the certificate.')),
    'ipc.review_waiting': ('ipc', 'medium', 'authority', 'approver', _lt('The certificate review stage has waited too long'),
                           _lt('Remind the reviewer of the current stage, or return the certificate with a reason.')),
    'ipc.independent_review': ('ipc', 'high', 'authority', 'commercial_manager', _lt('Independent review of the certificate'),
                               _lt('Have another authorised person take the next review step.')),
    # Claims
    'clm.time_bar': ('claim', 'critical', 'contractual', 'commercial_manager', _lt('Claim notice or detailed claim time bar'),
                     _lt('Give the notice or detailed claim before the due date, or record the date it was given.')),
    'clm.records': ('claim', 'medium', 'evidence', 'quantity_surveyor', _lt('Claim without a change event or attachments'),
                    _lt('Link the change event and attach the contemporary records (instructions, diaries, letters).')),
    # Change events
    'chg.notice': ('change', 'medium', 'contractual', 'commercial_manager', _lt('A notice may be needed for this change'),
                   _lt('Consider giving a notice of claim and link it to this change event.')),
    'chg.scope_tbd': ('change', 'medium', 'commercial', 'commercial_manager', _lt('Scope still to be decided'),
                      _lt('Decide whether the change is in or out of scope.')),
    'chg.negative_margin': ('change', 'high', 'commercial', 'quantity_surveyor', _lt('Change priced below its cost'),
                            _lt('Review the pricing of the variations before submitting the change to the client.')),
    'chg.omission_margin': ('change', 'low', 'commercial', 'quantity_surveyor', _lt('Omission credit above the cost saved'),
                            _lt('Check the omission credit against the cost actually saved.')),
    'chg.time_gap': ('change', 'medium', 'time', 'planner', _lt('Less time granted than asked'),
                     _lt('Check whether the shortfall needs a claim or a recovery plan.')),
    # Variations
    'var.priced_waiting': ('variation', 'medium', 'commercial', 'commercial_manager', _lt('Priced variation waiting for approval'),
                           _lt('Approve or reject the priced variation.')),
    'var.approved_not_certified': ('variation', 'medium', 'cash', 'quantity_surveyor', _lt('Approved variation not yet certified'),
                                   _lt('Measure the variation on the next payment certificate.')),
    'var.cumulative_pct': ('variation', 'medium', 'commercial', 'commercial_manager', _lt('Approved variations as a share of the contract sum'),
                           _lt('Review the change pattern and the contract sum with the commercial manager.')),
    'var.omission': ('variation', 'low', 'commercial', 'commercial_manager', _lt('Omission from the contract'),
                     _lt('Check whether the omitted work is re-awarded elsewhere.')),
    # Purchase requisitions
    'pr.budget': ('pr', 'high', 'cost', 'project_manager', _lt('Requisition against the remaining WBS budget'),
                  _lt('Reduce the requisition, or revise the WBS budget before approval.')),
    'pr.wbs_not_released': ('pr', 'high', 'cost', 'project_manager', _lt('The WBS line is not released'),
                            _lt('Release the WBS budget line before the requisition is approved.')),
    'pr.approved_not_ordered': ('pr', 'medium', 'time', 'procurement', _lt('Approved requisition not ordered'),
                                _lt('Create the purchase order from the requisition.')),
    'pr.need_date_past': ('pr', 'high', 'time', 'procurement', _lt('Required date passed and nothing is ordered'),
                          _lt('Order now or agree a new required date with the site.')),
    # Purchase orders
    'po.budget': ('po', 'high', 'cost', 'project_manager', _lt('Order lines against the remaining WBS budget'),
                  _lt('Revise the WBS budget or reduce the order before it is confirmed.')),
    'po.no_wbs': ('po', 'high', 'cost', 'procurement', _lt('Order line without a WBS line'),
                  _lt('Charge every line to a released WBS line.')),
    'po.late_delivery': ('po', 'high', 'time', 'procurement', _lt('Delivery date passed and goods not fully received'),
                         _lt('Chase the supplier and update the expected date.')),
    'po.price_jump': ('po', 'medium', 'pattern', 'procurement', _lt('Unit price above the last purchase price'),
                      _lt('Check the quotation and the reason for the higher price.')),
    'po.after_invoice': ('po', 'high', 'authority', 'finance', _lt('Order dated after its bill'),
                         _lt('Check why the order was raised after the bill.')),
    # WBS and budget lines
    'wbs.cost_position': ('wbs', 'high', 'cost', 'project_manager', _lt('WBS line over budget or over-committed'),
                          _lt('Approve a forecast, revise the budget or stop further commitments on this line.')),
    'wbs.no_forecast': ('wbs', 'medium', 'data_quality', 'project_manager', _lt('No approved forecast'),
                        _lt('Prepare and approve a cost forecast for this line.')),
    'wbs.spend_vs_progress': ('wbs', 'medium', 'cost', 'project_manager', _lt('Spend ahead of physical progress'),
                              _lt('Check the cost to complete against the remaining work.')),
    'wbs.draft_with_cost': ('wbs', 'high', 'data_quality', 'project_manager', _lt('Draft WBS line with cost'),
                            _lt('Release the WBS line or move the cost to a released line.')),
    'bl.over_budget': ('wbs', 'medium', 'cost', 'project_manager', _lt('Budget line over budget'),
                       _lt('Review the budget line and its material use.')),
    # Projects, cost value reconciliation and dashboards
    'prj.cpi': ('project', 'high', 'cost', 'project_manager', _lt('Cost performance index below the band'),
                _lt('Review the cost overrun drivers and the forecast.')),
    'prj.spi': ('project', 'high', 'time', 'planner', _lt('Schedule performance index below the band'),
                _lt('Review the programme and the recovery plan.')),
    'prj.margin': ('project', 'critical', 'commercial', 'commercial_manager', _lt('Forecast margin below the threshold'),
                   _lt('Review the forecast with the commercial manager and record recovery actions.')),
    'prj.commitment': ('project', 'high', 'cost', 'project_manager', _lt('Commitments above the revised budget'),
                       _lt('Revise the budget or stop further commitments.')),
    'prj.missing_progress': ('project', 'medium', 'data_quality', 'planner', _lt('WBS lines without accepted progress'),
                             _lt('Record and accept progress for these WBS lines.')),
    'prj.fallback': ('project', 'medium', 'data_quality', 'project_manager', _lt('Forecasts on budget fallback'),
                     _lt('Approve forecasts for the lines that have none.')),
    'prj.unbilled': ('project', 'high', 'cash', 'finance', _lt('Approved work not billed for too long'),
                     _lt('Invoice the approved certificates.')),
    'prj.alerts': ('project', 'high', 'cost', 'project_manager', _lt('Open threshold alerts'),
                   _lt('Resolve or escalate the open threshold alerts.')),
    # Approvals inbox
    'apr.overdue': ('approvals', 'high', 'authority', 'you', _lt('Approvals past their days to decide'),
                    _lt('Decide the overdue approvals first.')),
    'apr.oldest': ('approvals', 'medium', 'authority', 'you', _lt('Approvals waiting a long time'),
                   _lt('Decide or return the oldest approvals.')),
    # Quality, HSE, documents and guarantees
    'qa.overdue_severe': ('assurance', 'high', 'quality', 'quality_hse', _lt('Severe case overdue'),
                          _lt('Resolve the case or agree a new due date with the responsible party.')),
    'qa.unverified': ('assurance', 'medium', 'quality', 'quality_hse', _lt('Resolved case not verified'),
                      _lt('Verify and close the case.')),
    'qa.recurrence': ('assurance', 'medium', 'pattern', 'quality_hse', _lt('Repeated cases of the same kind on the project'),
                      _lt('Look for a common cause and a corrective action.')),
    'doc.review_overdue': ('assurance', 'medium', 'evidence', 'document_controller', _lt('Document review overdue'),
                           _lt('Chase the reviewer or escalate the review.')),
    'doc.superseded_ifc': ('assurance', 'high', 'evidence', 'document_controller',
                           _lt('The latest construction issue is superseded and the current revision is not issued for construction'),
                           _lt('Issue the current revision for construction, or confirm on site which revision to build from.')),
    'bg.expiry': ('assurance', 'high', 'contractual', 'finance', _lt('Guarantee expiring'),
                  _lt('Ask the bank to extend the guarantee, or release it if it is no longer needed.')),
    # Site diaries
    'dia.not_submitted': ('site', 'medium', 'evidence', 'site_engineer', _lt('Site diary not submitted'),
                          _lt('Complete and submit the diary.')),
    'dia.missing_days': ('site', 'medium', 'evidence', 'site_engineer', _lt('Working days without a site diary'),
                         _lt('Write the missing diaries while the facts are fresh.')),
    'dia.delay_no_event': ('site', 'high', 'contractual', 'project_manager', _lt('Delay recorded without a change event'),
                           _lt('Open a change event for the delay so the notice clock is managed.')),
    # Programme
    'sch.critical_late': ('schedule', 'high', 'time', 'planner', _lt('Critical activity finishing late'),
                          _lt('Review the critical path and the recovery plan.')),
    'sch.negative_float': ('schedule', 'high', 'time', 'planner', _lt('Negative float'),
                           _lt('Review the logic and the recovery plan.')),
    'sch.progress_unaccepted': ('schedule', 'medium', 'data_quality', 'planner', _lt('Progress validated but not accepted'),
                                _lt('Accept or reject the progress update.')),
}

# Code defaults: id -> (value, unit). Source "JAKH default" unless the context says otherwise.
THRESHOLDS = {
    'gen.overdue_date': (30, 'days'),          # days after which an overdue date becomes high
    'gen.stale_state': (30, 'days'),
    'ipc.not_invoiced': (14, 'days'),
    'ipc.review_waiting': (7, 'days'),
    'clm.time_bar': (7, 'days'),
    'chg.notice': (28, 'days'),
    'chg.scope_tbd': (14, 'days'),
    'var.priced_waiting': (14, 'days'),
    'var.approved_not_certified': (30, 'days'),
    'var.cumulative_pct': (10, 'percent'),
    'pr.approved_not_ordered': (7, 'days'),
    'po.price_jump': (15, 'percent'),
    'wbs.cost_position': (10, 'percent'),       # share of the revised budget that makes an overrun critical
    'wbs.spend_vs_progress': (15, 'points'),
    'prj.cpi': (0.95, 'index'),
    'prj.spi': (0.95, 'index'),
    'prj.margin': (0, 'percent'),
    'prj.commitment': (100, 'percent'),
    'prj.unbilled': (30, 'days'),
    'apr.oldest': (14, 'days'),
    'qa.unverified': (7, 'days'),
    'qa.recurrence': (3, 'cases in 90 days'),
    'bg.expiry': (30, 'days'),
    'dia.missing_days': (7, 'days'),
    'dia.delay_no_event': (7, 'days'),
    'sch.progress_unaccepted': (7, 'days'),
}
AMBER = {'prj.cpi': 0.98, 'prj.spi': 0.98}

# Which approved jakh.project.threshold.policy metric replaces a code default (same project only).
# Every other check uses the code default; the source label says which applied.
THRESHOLD_POLICY_METRICS = {
    'prj.cpi': 'cpi',
    'prj.spi': 'spi',
    'prj.margin': 'forecast_margin_percent',
    'prj.commitment': 'commitment_percent',
    'prj.unbilled': 'unbilled_days',
}
# The direction each check alerts in: "lt" below the threshold, "gt" above it. A policy that alerts
# in the other direction (jakh.project.threshold.policy.comparison) answers another question, so the
# code default applies and the source says why.
CHECK_DIRECTION = {'prj.cpi': 'lt', 'prj.spi': 'lt', 'prj.margin': 'lt', 'prj.commitment': 'gt', 'prj.unbilled': 'gt'}

SOURCES = {
    'jakh_default': _lt('JAKH default'),
    'fidic_default': _lt('JAKH default (FIDIC 2017 Sub-Clauses 20.2.1 and 20.2.4); the Particular Conditions may change it'),
    'contract': _lt('Contract terms'),
    'project_policy': _lt('Approved project threshold policy'),
    'company_setting': _lt('Company setting'),
    'system_rule': _lt('JAKH system rule'),
    'policy_other_direction': _lt('JAKH default (the approved project policy alerts in the other direction)'),
}

REASONS = {
    'not_visible': _lt('Not visible to your role'),
    'missing': _lt('The data is missing'),
    'not_applicable': _lt('Does not apply in this status'),
    'not_covered': _lt('The UAE public holidays are not reviewed for these dates'),
    'undefined_index': _lt('Undefined: no actual cost or planned value yet'),
}


# What the person sees for a check's measured values (31 October 2026). Claude reads the keys and
# codes; the panel shows these labels, in the person's language, with names instead of pseudonyms.
MEASURED_LABELS = {
    'asked': _lt('Time asked'), 'attachments': _lt('Attachments'), 'budget_check': _lt('Budget check'),
    'cases_90_days': _lt('Cases in the last 90 days'), 'claim': _lt('Claim'), 'client_value': _lt('Client value'),
    'commitment_percent': _lt('Committed (% of budget)'), 'covered_by': _lt('Covered by'),
    'current_revision': _lt('Current revision'), 'date': _lt('Date'), 'days': _lt('Days'), 'days_late': _lt('Days late'),
    'days_left': _lt('Days left'), 'days_since_approval': _lt('Days since approval'),
    'days_since_delay': _lt('Days since the delay'), 'days_to_expiry': _lt('Days to expiry'),
    'direct_wbs_lines': _lt('Lines charged straight to a WBS line'), 'effect': _lt('Effect'), 'escalated': _lt('Escalated'),
    'expected': _lt('Expected'), 'field': _lt('Field'), 'fields': _lt('Fields'),
    'finish_variance_days': _lt('Finish variance (days)'), 'first_bill': _lt('First supplier bill'),
    'forecast_basis': _lt('Forecast basis'), 'granted': _lt('Time granted'), 'lines': _lt('Lines'),
    'lines_over': _lt('Lines over'), 'margin': _lt('Margin'), 'next_step': _lt('Next step'), 'older': _lt('Older'),
    'oldest_days': _lt('Oldest (days)'), 'open': _lt('Open'), 'order_date': _lt('Order date'), 'overdue': _lt('Overdue'),
    'pending_days': _lt('Days pending'), 'percent': _lt('Percent'), 'policy': _lt('Contract policy'),
    'problems': _lt('Problems'), 'progress_percent': _lt('Progress (%)'), 'received': _lt('Received'),
    'refusal': _lt('Approval would refuse'), 'remaining_to_commit': _lt('Remaining to commit'),
    'required_date': _lt('Required date'), 'same_person_steps': _lt('Steps taken by the same person'),
    'scope': _lt('Scope'), 'spent_percent': _lt('Spent (% of budget)'), 'stage': _lt('Stage'), 'state': _lt('Status'),
    'total_float_days': _lt('Total float (days)'), 'unpriced_lines': _lt('Unpriced lines'), 'variance': _lt('Variance'),
    'waiting': _lt('Waiting'), 'wbs_lines': _lt('WBS lines'), 'wbs_lines_over': _lt('WBS lines over budget'),
    # Keys without a label read in English in Arabic ("Index: 0.75 · Red below: 0.9", 15 November 2026).
    'amber_below': _lt('Amber below'), 'days_to_decide': _lt('Days to decide'), 'due': _lt('Due'),
    'forecast_margin_percent': _lt('Forecast margin (%)'), 'index': _lt('Index'), 'party': _lt('Claim party'),
    'red_below': _lt('Red below'), 'remaining_without_this': _lt('Budget remaining before this request'),
    'requested': _lt('Requested amount'), 'step': _lt('Approval step'), 'waiting_since': _lt('Waiting since'),
    # What approving the certificate would record (ipc.dry_run: services.certificate_amounts keys).
    'cumulative_gross': _lt('Cumulative gross'), 'previous_gross': _lt('Previously approved gross'),
    'period_gross': _lt('Gross this period'), 'retention_amount': _lt('Retention'),
    'recovery_amount': _lt('Advance recovery'), 'other_deductions': _lt('Other deductions'),
    'net_before_tax': _lt('Net before tax'),
}
MEASURED_VALUES = {
    'required': _lt('Independent review required'), 'not_required': _lt('Independent review not required'),
    'addition': _lt('Addition'), 'omission': _lt('Omission'), 'none': _lt('None'), 'linked': _lt('Linked'),
    'sub_lines': _lt('The lines under it'),
    'approved_forecast': _lt('Approved forecast'), 'budget_fallback': _lt('Budget (no approved forecast)'),
    'notice_due': _lt('Notice of the claim'), 'detailed_due': _lt('Fully detailed claim'),
    'contractor': _lt('Contractor (us)'), 'employer': _lt('Employer'),
    'block': _lt('Block over-budget commitments'), 'warn': _lt('Warn in the document history'),
}
# Measured selection codes shown with the record's own selection label: measured key -> field.
MEASURED_SELECTIONS = {'state': 'state', 'stage': 'review_stage'}


class Context:
    """Today's date, thresholds (code default or approved project policy) and the working calendar."""

    def __init__(self, today, policies=None, working_day=None):
        self.today = today
        self.policies = policies or {}        # metric -> {'threshold', 'comparison', 'name'}
        self.working_day = working_day        # callable(date) -> bool, or raises ValueError when not covered

    def threshold(self, check_id):
        metric = THRESHOLD_POLICY_METRICS.get(check_id)
        value = THRESHOLDS.get(check_id, (None, None))[0]
        if metric and metric in self.policies:
            policy = self.policies[metric]
            if (policy.get('comparison') or 'gt') != CHECK_DIRECTION[check_id]:
                return value, 'policy_other_direction', policy.get('name')
            return policy['threshold'], 'project_policy', policy.get('name')
        return value, 'jakh_default', None


def result(check_id, outcome, severity=None, measured=None, threshold=None, source='system_rule', evidence=(),
           days_left=None, amount=None, reason=None, policy=None):
    assert outcome in RESULTS and check_id in CATALOGUE
    return {
        'id': check_id, 'result': outcome, 'severity': severity or CATALOGUE[check_id][1],
        'measured': measured or {}, 'threshold': threshold, 'source': source, 'policy': policy,
        'evidence_ids': [item for item in dict.fromkeys(evidence) if item],
        'days_left': days_left, 'amount': amount, 'reason': reason,
    }


def hit(check_id, **values):
    return result(check_id, 'hit', **values)


def clear(check_id, **values):
    return result(check_id, 'clear', **values)


def unknown(check_id, reason='missing', **values):
    return result(check_id, 'not_evaluable', reason=reason, **values)


def raw(value):
    """The number of an amount fact, a plain number, or None (missing or not visible)."""
    if isinstance(value, dict):
        return value.get('raw')
    return value


def days_between(first, second):
    return (second - first).days


def as_date(value):
    if isinstance(value, date):
        return value
    if isinstance(value, str) and len(value) >= 10:
        return date.fromisoformat(value[:10])
    return None


def ev(facts, *names):
    return [facts.get('ev', {}).get(name) for name in names]


# ---------------------------------------------------------------------- generic

def gen_overdue_dates(facts, ctx):
    """Dates (due, deadline, expiry, planned, valid until) passed while the record is not final.
    Collectors leave out fields a family check already covers."""
    if facts.get('final'):
        return [unknown('gen.overdue_date', 'not_applicable')]
    found = []
    limit = THRESHOLDS['gen.overdue_date'][0]
    for name, value in sorted((facts.get('due_dates') or {}).items()):
        day = as_date(value)
        if day and day < ctx.today:
            late = days_between(day, ctx.today)
            found.append(hit('gen.overdue_date', severity='high' if late > limit else 'medium',
                             measured={'field': name, 'date': day.isoformat(), 'days_late': late},
                             threshold=limit, source='jakh_default', evidence=ev(facts, name), days_left=-late))
    return found or [clear('gen.overdue_date')]


def gen_approval_overdue(facts, ctx):
    approval = facts.get('approval')
    if approval is None:
        return unknown('gen.approval_overdue', 'not_visible' if facts.get('approval_hidden') else 'not_applicable')
    since, due_days = as_date(approval.get('waiting_since')), approval.get('due_days')
    if not since or due_days is None:
        return unknown('gen.approval_overdue', 'missing', evidence=[approval.get('evidence')])
    due = since + timedelta(days=due_days)
    measured = {'waiting_since': since.isoformat(), 'days_to_decide': due_days, 'step': approval.get('step')}
    if ctx.today > due:
        return hit('gen.approval_overdue', measured=measured, threshold=due_days, source='system_rule',
                   evidence=[approval.get('evidence')], days_left=days_between(ctx.today, due))
    return clear('gen.approval_overdue', measured=measured, threshold=due_days, days_left=days_between(ctx.today, due))


def gen_activity_overdue(facts, ctx):
    activities = facts.get('activities')
    if activities is None:
        return unknown('gen.activity_overdue', 'not_visible')
    late = [item for item in activities if as_date(item['deadline']) and as_date(item['deadline']) < ctx.today]
    if late:
        worst = min(as_date(item['deadline']) for item in late)
        return hit('gen.activity_overdue', measured={'overdue': len(late)}, evidence=[item.get('evidence') for item in late],
                   days_left=days_between(ctx.today, worst))
    return clear('gen.activity_overdue', measured={'open': len(activities)})


def gen_stale_state(facts, ctx):
    if facts.get('final') or facts.get('steady') or not facts.get('state'):
        # Finished, or a steady running state (released, active, confirmed): not "stale".
        return unknown('gen.stale_state', 'not_applicable')
    since = as_date(facts.get('state_since'))
    if not since:
        return unknown('gen.stale_state', 'missing')
    limit, source, policy = ctx.threshold('gen.stale_state')
    days = days_between(since, ctx.today)
    if days > limit:
        return hit('gen.stale_state', measured={'state': facts.get('state'), 'days': days}, threshold=limit, source=source,
                   evidence=ev(facts, 'state'))
    return clear('gen.stale_state', measured={'days': days}, threshold=limit, source=source)


def gen_instruction_text(facts, ctx):
    flagged = facts.get('instruction_text') or []
    if flagged:
        return hit('gen.instruction_text', measured={'fields': len(flagged)}, evidence=flagged)
    return clear('gen.instruction_text')


def generic(facts, ctx):
    return [*gen_overdue_dates(facts, ctx), gen_approval_overdue(facts, ctx), gen_activity_overdue(facts, ctx),
            gen_stale_state(facts, ctx), gen_instruction_text(facts, ctx)]


# ---------------------------------------------------------------------- client certificates

def ipc(facts, ctx):
    state, found = facts.get('state'), []
    dry = facts.get('dry_run')
    contract_state = facts.get('contract_state')
    open_states = ('draft', 'submitted')
    # What approval will do: computed by the same pure services.certificate_amounts approval uses.
    if state not in open_states:
        found.append(unknown('ipc.dry_run', 'not_applicable'))
    elif dry is None:
        found.append(unknown('ipc.dry_run', 'not_visible'))
    elif dry.get('refused'):
        found.append(hit('ipc.dry_run', severity='high' if state == 'submitted' else 'medium',
                         measured={'refusal': dry['refused']}, source='system_rule', evidence=dry.get('evidence', ())))
    else:
        found.append(clear('ipc.dry_run', measured=dry.get('amounts', {}), source='contract', evidence=dry.get('evidence', ())))
    # Quantities against the measurement limit, for roles that cannot see prices.
    lines = facts.get('quantity_lines')
    if state not in open_states:
        found.append(unknown('ipc.over_quantity', 'not_applicable'))
    elif dry is not None:
        found.append(unknown('ipc.over_quantity', 'not_applicable', measured={'covered_by': 'ipc.dry_run'}))
    elif lines is None:
        found.append(unknown('ipc.over_quantity', 'not_visible'))
    else:
        over = [line for line in lines if line['cumulative'] > line['limit'] + 1e-6]
        if over:
            found.append(hit('ipc.over_quantity', severity='high' if state == 'submitted' else 'medium',
                             measured={'lines_over': len(over)}, evidence=[line.get('evidence') for line in over]))
        else:
            found.append(clear('ipc.over_quantity', measured={'lines': len(lines)}))
    if contract_state is None:
        found.append(unknown('ipc.contract_config', 'missing'))
    elif contract_state == 'draft' and state in open_states:
        found.append(hit('ipc.contract_config', evidence=ev(facts, 'contract_id')))
    else:
        found.append(clear('ipc.contract_config'))
    integrity = facts.get('integrity')
    if state not in ('approved', 'invoiced'):
        found.append(unknown('ipc.integrity', 'not_applicable'))
    elif integrity is None:
        found.append(unknown('ipc.integrity', 'not_visible'))
    elif integrity.get('problems'):
        found.append(hit('ipc.integrity', measured={'problems': integrity['problems']}, evidence=integrity.get('evidence', ())))
    else:
        found.append(clear('ipc.integrity'))
    if state != 'approved':
        found.append(unknown('ipc.not_invoiced', 'not_applicable'))
    elif facts.get('invoice_visible') is False:
        found.append(unknown('ipc.not_invoiced', 'not_visible'))
    else:
        approved = as_date(facts.get('approved_at'))
        limit, source, policy = ctx.threshold('ipc.not_invoiced')
        if not approved:
            found.append(unknown('ipc.not_invoiced', 'missing'))
        elif not facts.get('has_invoice') and days_between(approved, ctx.today) > limit:
            found.append(hit('ipc.not_invoiced', measured={'days_since_approval': days_between(approved, ctx.today)},
                             threshold=limit, source=source, evidence=ev(facts, 'approved_at', 'state'),
                             amount=raw(facts.get('period_gross'))))
        else:
            found.append(clear('ipc.not_invoiced', threshold=limit, source=source))
    if state != 'submitted':
        found.append(unknown('ipc.review_waiting', 'not_applicable'))
    else:
        since = as_date(facts.get('review_since'))
        limit, source, policy = ctx.threshold('ipc.review_waiting')
        if not since:
            found.append(unknown('ipc.review_waiting', 'missing'))
        elif days_between(since, ctx.today) > limit:
            found.append(hit('ipc.review_waiting', measured={'stage': facts.get('review_stage'), 'days': days_between(since, ctx.today)},
                             threshold=limit, source=source, evidence=ev(facts, 'review_stage')))
        else:
            found.append(clear('ipc.review_waiting', threshold=limit, source=source))
    review = facts.get('independent')
    if review is None:
        found.append(unknown('ipc.independent_review', 'not_visible'))
    elif review.get('same_person'):
        if review.get('required'):
            found.append(hit('ipc.independent_review', severity='high', source='contract',
                             measured={'policy': 'required', 'same_person_steps': review['same_person']},
                             evidence=review.get('evidence', ())))
        else:
            # The contract does not require different people: the policy state, not a breach.
            found.append(hit('ipc.independent_review', severity='low', source='contract',
                             measured={'policy': 'not_required', 'same_person_steps': review['same_person']},
                             evidence=review.get('evidence', ())))
    else:
        found.append(clear('ipc.independent_review', source='contract',
                           measured={'policy': 'required' if review.get('required') else 'not_required'}))
    return found


# ---------------------------------------------------------------------- claims

def claim(facts, ctx):
    found = []
    if facts.get('final'):
        found.append(unknown('clm.time_bar', 'not_applicable'))
    else:
        due = as_date(facts.get('next_due'))
        if not due:
            found.append(clear('clm.time_bar', measured={'next_step': 'none'}))
        else:
            left = days_between(ctx.today, due)
            window = THRESHOLDS['clm.time_bar'][0]
            step = facts.get('next_step')
            measured = {'next_step': step, 'due': due.isoformat(), 'days_left': left, 'party': facts.get('party')}
            if left <= window:
                # A time bar on our own claim can lose the entitlement for good; on the employer's
                # claim it is the employer's risk, and it is worth checking, not chasing.
                severity = 'critical' if facts.get('party') == 'contractor' else 'medium'
                found.append(hit('clm.time_bar', severity=severity, measured=measured, threshold=window,
                                 source='fidic_default', evidence=ev(facts, step, 'awareness_date'), days_left=left))
            else:
                found.append(clear('clm.time_bar', measured=measured, threshold=window, source='fidic_default', days_left=left))
    if facts.get('attachments') is None:
        found.append(unknown('clm.records', 'not_visible'))
    elif not facts.get('change_event') and not facts.get('attachments'):
        found.append(hit('clm.records', evidence=ev(facts, 'change_event_id')))
    else:
        found.append(clear('clm.records', measured={'attachments': facts.get('attachments')}))
    return found


# ---------------------------------------------------------------------- change events

def change(facts, ctx):
    found = []
    received = as_date(facts.get('date'))
    open_state = facts.get('state') in ('open', 'priced', 'submitted')
    # Only a clause-20 basis or a disputed scope can need a notice; a variation by instruction
    # (13.3.1) is valued under clause 13 and needs no notice of claim.
    needs_notice = facts.get('basis') == 'claim' or facts.get('scope') == 'tbd'
    if not open_state or not needs_notice:
        found.append(unknown('chg.notice', 'not_applicable'))
    elif facts.get('has_claim'):
        found.append(clear('chg.notice', measured={'claim': 'linked'}))
    elif not received:
        found.append(unknown('chg.notice', 'missing'))
    else:
        period = THRESHOLDS['chg.notice'][0]
        left = days_between(ctx.today, received + timedelta(days=period))
        if left <= 7:
            found.append(hit('chg.notice', measured={'received': received.isoformat(), 'days_left': left},
                             threshold=period, source='fidic_default', evidence=ev(facts, 'date', 'basis', 'scope'),
                             days_left=left))
        else:
            found.append(clear('chg.notice', threshold=period, source='fidic_default', days_left=left))
    if facts.get('scope') != 'tbd' or not open_state:
        found.append(clear('chg.scope_tbd') if open_state else unknown('chg.scope_tbd', 'not_applicable'))
    elif not received:
        found.append(unknown('chg.scope_tbd', 'missing'))
    else:
        limit, source, policy = ctx.threshold('chg.scope_tbd')
        age = days_between(received, ctx.today)
        found.append((hit if age > limit else clear)('chg.scope_tbd', measured={'days': age}, threshold=limit, source=source,
                                                      evidence=ev(facts, 'scope')))
    found.extend(change_margin(facts))
    asked, granted = facts.get('time_requested'), facts.get('time_granted')
    if not asked:
        found.append(unknown('chg.time_gap', 'not_applicable'))
    elif facts.get('state') not in ('approved', 'closed') and not granted:
        found.append(unknown('chg.time_gap', 'missing'))
    elif (granted or 0) < asked:
        found.append(hit('chg.time_gap', measured={'asked': asked, 'granted': granted or 0},
                         evidence=ev(facts, 'time_requested_days', 'time_granted_days')))
    else:
        found.append(clear('chg.time_gap'))
    return found


def change_margin(facts):
    """Underpricing exists only where the client pays: an out-of-scope or undecided change priced
    with owner variations. An in-scope or contingency change has a cost and no price, so its
    "margin" is just the cost. A net omission's negative margin is margin lost on the credit
    (chg.omission_margin), not underpricing."""
    margin, value = facts.get('margin'), facts.get('client_value')
    scope_priced = facts.get('scope') in ('out', 'tbd')
    if not scope_priced:
        return [unknown('chg.negative_margin', 'not_applicable', measured={'scope': facts.get('scope')}),
                unknown('chg.omission_margin', 'not_applicable')]
    if margin is None:
        return [unknown('chg.negative_margin', 'not_visible'), unknown('chg.omission_margin', 'not_visible')]
    if not facts.get('owner_priced'):
        return [unknown('chg.negative_margin', 'missing'), unknown('chg.omission_margin', 'missing')]
    if value is not None and raw(value) < 0:
        found = [unknown('chg.negative_margin', 'not_applicable', measured={'effect': 'omission'})]
        if raw(margin) < 0:
            found.append(hit('chg.omission_margin', measured={'margin': margin, 'client_value': value}, evidence=ev(facts, 'margin'),
                             amount=-raw(margin)))
        else:
            found.append(clear('chg.omission_margin', measured={'margin': margin}))
        return found
    omission = unknown('chg.omission_margin', 'not_applicable', measured={'effect': 'addition'})
    if raw(margin) < 0:
        return [hit('chg.negative_margin', measured={'margin': margin}, evidence=ev(facts, 'margin'), amount=-raw(margin)), omission]
    return [clear('chg.negative_margin', measured={'margin': margin}), omission]


# ---------------------------------------------------------------------- variations

def variation(facts, ctx):
    found = []
    state = facts.get('state')
    since = as_date(facts.get('state_since'))
    if state != 'priced':
        found.append(unknown('var.priced_waiting', 'not_applicable'))
    elif not since:
        found.append(unknown('var.priced_waiting', 'missing'))
    else:
        limit, source, policy = ctx.threshold('var.priced_waiting')
        age = days_between(since, ctx.today)
        found.append((hit if age > limit else clear)('var.priced_waiting', measured={'days': age}, threshold=limit,
                                                      source=source, evidence=ev(facts, 'state')))
    approved = as_date(facts.get('approved_at'))
    if state != 'approved' or facts.get('variation_type') != 'owner' or facts.get('scope_omission'):
        # Only a client payment certificate certifies, and only owner variations: a subcontract
        # variation or an unperformed scope omission stays "approved" for good.
        found.append(unknown('var.approved_not_certified', 'not_applicable'))
    elif not approved:
        found.append(unknown('var.approved_not_certified', 'missing'))
    else:
        limit, source, policy = ctx.threshold('var.approved_not_certified')
        age = days_between(approved, ctx.today)
        found.append((hit if age > limit else clear)('var.approved_not_certified', measured={'days': age}, threshold=limit,
                                                      source=source, evidence=ev(facts, 'approved_at'),
                                                      amount=raw(facts.get('amount'))))
    share = facts.get('cumulative')
    if facts.get('variation_type') != 'owner' or not facts.get('has_contract'):
        found.append(unknown('var.cumulative_pct', 'not_applicable'))
    elif share is None:
        found.append(unknown('var.cumulative_pct', 'not_visible'))
    elif not share.get('contract_value'):
        found.append(unknown('var.cumulative_pct', 'missing'))
    else:
        limit, source, policy = ctx.threshold('var.cumulative_pct')
        percent = share['approved'] * 100 / share['contract_value']
        found.append((hit if percent > limit else clear)('var.cumulative_pct', measured={'percent': round(percent, 2)},
                                                          threshold=limit, source=source, evidence=share.get('evidence', ())))
    if facts.get('effect') == 'omission':
        found.append(hit('var.omission', evidence=ev(facts, 'effect')))
    else:
        found.append(clear('var.omission'))
    return found


# ---------------------------------------------------------------------- purchase requisitions and orders

def pr(facts, ctx):
    found = []
    state = facts.get('state')
    budget = facts.get('budget')
    if state in ('cancelled',):
        found.append(unknown('pr.budget', 'not_applicable'))
    elif budget is None:
        found.append(unknown('pr.budget', 'not_visible'))
    elif budget.get('unpriced'):
        found.append(unknown('pr.budget', 'missing', measured={'unpriced_lines': budget['unpriced']}))
    else:
        # Dry run of the approval's availability check, leaving out this requisition's own reservation.
        remaining = budget['remaining_without_this']
        measured = {'requested': budget['requested_fact'], 'remaining_without_this': budget['remaining_fact']}
        if budget['requested'] > remaining + 0.005:
            severity = 'critical' if state == 'submitted' else 'high'
            found.append(hit('pr.budget', severity=severity, measured=measured, source='system_rule',
                             evidence=budget.get('evidence', ()), amount=budget['requested'] - remaining))
        else:
            found.append(clear('pr.budget', measured=measured, source='system_rule'))
    wbs_state = facts.get('wbs_state')
    if state not in ('draft', 'submitted'):
        found.append(unknown('pr.wbs_not_released', 'not_applicable'))
    elif not wbs_state:
        found.append(unknown('pr.wbs_not_released', 'missing'))
    elif wbs_state != 'released':
        found.append(hit('pr.wbs_not_released', evidence=ev(facts, 'wbs_id')))
    else:
        found.append(clear('pr.wbs_not_released'))
    approved = as_date(facts.get('approved_at'))
    if state != 'approved':
        found.append(unknown('pr.approved_not_ordered', 'not_applicable'))
    elif not approved:
        found.append(unknown('pr.approved_not_ordered', 'missing'))
    else:
        limit, source, policy = ctx.threshold('pr.approved_not_ordered')
        age = days_between(approved, ctx.today)
        found.append((hit if age > limit else clear)('pr.approved_not_ordered', measured={'days': age}, threshold=limit,
                                                      source=source, evidence=ev(facts, 'approved_at')))
    need = as_date(facts.get('required_date'))
    if state not in ('draft', 'submitted', 'approved'):
        found.append(unknown('pr.need_date_past', 'not_applicable'))
    elif not need:
        found.append(unknown('pr.need_date_past', 'missing'))
    elif need < ctx.today:
        found.append(hit('pr.need_date_past', measured={'required_date': need.isoformat()},
                         evidence=ev(facts, 'required_date'), days_left=days_between(ctx.today, need)))
    else:
        found.append(clear('pr.need_date_past', days_left=days_between(ctx.today, need)))
    return found


def po(facts, ctx):
    found = []
    state = facts.get('state')
    budget = facts.get('budget')
    if state == 'cancel':
        found.append(unknown('po.budget', 'not_applicable'))
    elif budget is None:
        found.append(unknown('po.budget', 'not_visible'))
    elif not budget.get('lines'):
        found.append(unknown('po.budget', 'not_applicable', measured={'direct_wbs_lines': 0}))
    else:
        over = [line for line in budget['lines'] if line['delta'] > line['remaining_without_this'] + 0.005]
        if over:
            confirmed = state in ('purchase', 'done')
            mode = budget.get('mode')
            severity = 'high' if confirmed or mode == 'block' else 'critical'
            found.append(hit('po.budget', severity=severity, measured={'wbs_lines_over': len(over), 'budget_check': mode},
                             source='company_setting', evidence=[line.get('evidence') for line in over],
                             amount=sum(line['delta'] - line['remaining_without_this'] for line in over)))
        else:
            found.append(clear('po.budget', measured={'wbs_lines': len(budget['lines'])}, source='company_setting'))
    requires = facts.get('requires_wbs')
    missing = facts.get('lines_without_wbs')
    if requires is None or missing is None:
        found.append(unknown('po.no_wbs', 'missing'))
    elif not requires:
        found.append(unknown('po.no_wbs', 'not_applicable'))
    elif missing:
        found.append(hit('po.no_wbs', measured={'lines': len(missing)}, source='company_setting', evidence=missing))
    else:
        found.append(clear('po.no_wbs', source='company_setting'))
    planned = as_date(facts.get('date_planned'))
    if state not in ('purchase', 'done') or facts.get('received_in_full') is None:
        found.append(unknown('po.late_delivery', 'not_applicable'))
    elif not planned:
        found.append(unknown('po.late_delivery', 'missing'))
    elif planned < ctx.today and not facts['received_in_full']:
        found.append(hit('po.late_delivery', measured={'expected': planned.isoformat()}, evidence=ev(facts, 'date_planned'),
                         days_left=days_between(ctx.today, planned)))
    else:
        found.append(clear('po.late_delivery'))
    prices = facts.get('price_history')
    if prices is None:
        found.append(unknown('po.price_jump', 'not_visible'))
    elif not prices:
        found.append(unknown('po.price_jump', 'missing'))
    else:
        limit, source, policy = ctx.threshold('po.price_jump')
        jumps = [item for item in prices if item['last'] > 0 and (item['price'] - item['last']) * 100 / item['last'] > limit]
        if jumps:
            found.append(hit('po.price_jump', measured={'lines': len(jumps)}, threshold=limit, source=source,
                             evidence=[item.get('evidence') for item in jumps]))
        else:
            found.append(clear('po.price_jump', threshold=limit, source=source))
    bills = facts.get('bill_dates')
    order_date = as_date(facts.get('date_order'))
    if bills is None:
        found.append(unknown('po.after_invoice', 'not_visible'))
    elif not bills or not order_date:
        found.append(unknown('po.after_invoice', 'not_applicable'))
    elif order_date > min(as_date(day) for day in bills):
        found.append(hit('po.after_invoice', measured={'order_date': order_date.isoformat(), 'first_bill': min(bills)},
                         evidence=ev(facts, 'date_order', 'invoice_ids')))
    else:
        found.append(clear('po.after_invoice'))
    return found


# ---------------------------------------------------------------------- WBS and budget lines

def wbs(facts, ctx):
    found = []
    control = facts.get('control')
    if control is None:
        found.append(unknown('wbs.cost_position', 'not_visible'))
        found.append(unknown('wbs.no_forecast', 'not_visible'))
        found.append(unknown('wbs.spend_vs_progress', 'not_visible'))
        found.append(unknown('wbs.draft_with_cost', 'not_visible'))
    else:
        budget, variance, remaining = raw(control['budget']), raw(control['variance']), raw(control['remaining'])
        approved = control.get('forecast_approved')
        # One finding for one fact: without an approved forecast the forecast is max(budget, committed,
        # actual), so an over-commitment also shows as an overrun. Report it once, with its basis.
        if variance < 0 or remaining < 0:
            gap = min(variance, remaining)
            percent, source, policy = ctx.threshold('wbs.cost_position')
            severity = 'critical' if budget and -gap * 100 / budget >= percent else 'high'
            basis = 'approved_forecast' if approved else 'budget_fallback'
            found.append(hit('wbs.cost_position', severity=severity,
                             measured={'variance': control['variance'], 'remaining_to_commit': control['remaining'],
                                       'forecast_basis': basis},
                             threshold=percent, source=source, evidence=ev(facts, 'control_variance', 'control_remaining'),
                             amount=-gap))
            found.append(unknown('wbs.no_forecast', 'not_applicable', measured={'covered_by': 'wbs.cost_position'}))
        else:
            found.append(clear('wbs.cost_position', measured={'variance': control['variance']}))
            if facts.get('summary'):
                # Forecasts are approved on the lines under a summary line, never on the summary line itself.
                found.append(unknown('wbs.no_forecast', 'not_applicable', measured={'covered_by': 'sub_lines'}))
            elif approved:
                found.append(clear('wbs.no_forecast'))
            elif raw(control['committed']) or raw(control['actual']):
                found.append(hit('wbs.no_forecast', evidence=ev(facts, 'control_forecast')))
            else:
                found.append(unknown('wbs.no_forecast', 'not_applicable'))
        progress = facts.get('progress_percent')
        if progress is None:
            found.append(unknown('wbs.spend_vs_progress', 'missing'))
        elif not budget:
            found.append(unknown('wbs.spend_vs_progress', 'missing'))
        else:
            spent = raw(control['actual']) * 100 / budget
            limit, source, policy = ctx.threshold('wbs.spend_vs_progress')
            gap = spent - progress
            found.append((hit if gap > limit else clear)('wbs.spend_vs_progress',
                                                          measured={'spent_percent': round(spent, 2), 'progress_percent': progress},
                                                          threshold=limit, source=source, evidence=ev(facts, 'control_actual')))
        if facts.get('summary'):
            # A summary line stays a draft and shows its sub-lines' cost, which is charged to released sub-lines.
            found.append(unknown('wbs.draft_with_cost', 'not_applicable', measured={'covered_by': 'sub_lines'}))
        elif facts.get('state') == 'draft' and (raw(control['committed']) or raw(control['actual'])):
            found.append(hit('wbs.draft_with_cost', evidence=ev(facts, 'state', 'control_committed')))
        elif facts.get('state') == 'draft':
            found.append(clear('wbs.draft_with_cost'))
        else:
            found.append(unknown('wbs.draft_with_cost', 'not_applicable'))
    lines = facts.get('budget_lines')
    if lines is None:
        found.append(unknown('bl.over_budget', 'not_visible'))
    elif not lines:
        found.append(unknown('bl.over_budget', 'missing'))
    else:
        over = [line for line in lines if line.get('over_budget')]
        found.append(hit('bl.over_budget', measured={'lines': len(over)}, evidence=[line.get('evidence') for line in over])
                     if over else clear('bl.over_budget', measured={'lines': len(lines)}))
    return found


# ---------------------------------------------------------------------- projects

def _index(check_id, value, ctx, measured_amount, evidence):
    if measured_amount is None or not measured_amount:
        # CPI and SPI are stored as 0 when there is no actual cost or planned value: undefined, not red.
        return unknown(check_id, 'undefined_index')
    if value is None:
        return unknown(check_id, 'not_visible')
    red, source, policy = ctx.threshold(check_id)
    amber = AMBER.get(check_id) if source in ('jakh_default', 'policy_other_direction') else None
    measured = {'index': round(value, 4), 'red_below': red, **({'amber_below': amber} if amber else {})}
    if value < red:
        return hit(check_id, severity='high', measured=measured, threshold=red, source=source, policy=policy, evidence=evidence)
    if amber and value < amber:
        return hit(check_id, severity='medium', measured=measured, threshold=amber, source=source, policy=policy, evidence=evidence)
    return clear(check_id, measured=measured, threshold=red, source=source, policy=policy)


def project(facts, ctx):
    summary = facts.get('summary')
    found = []
    if summary is None:
        reason = facts.get('summary_reason', 'not_visible')
        return [unknown(check_id, reason) for check_id in
                ('prj.cpi', 'prj.spi', 'prj.margin', 'prj.commitment', 'prj.missing_progress', 'prj.fallback', 'prj.unbilled')] + \
            [project_alerts(facts, ctx)]
    found.append(_index('prj.cpi', summary.get('cpi'), ctx, summary.get('actual_cost'), ev(facts, 'cpi')))
    found.append(_index('prj.spi', summary.get('spi'), ctx, summary.get('planned_value'), ev(facts, 'spi')))
    revenue, margin = summary.get('revised_revenue'), summary.get('forecast_margin')
    if margin is None:
        found.append(unknown('prj.margin', 'not_visible'))
    elif not revenue:
        found.append(unknown('prj.margin', 'missing'))
    else:
        limit, source, policy = ctx.threshold('prj.margin')
        percent = margin * 100 / revenue
        measured = {'forecast_margin_percent': round(percent, 2)}
        if percent < limit:
            found.append(hit('prj.margin', severity='critical' if margin < 0 else 'high', measured=measured, threshold=limit,
                             source=source, policy=policy, evidence=ev(facts, 'forecast_margin'), amount=-margin if margin < 0 else None))
        else:
            found.append(clear('prj.margin', measured=measured, threshold=limit, source=source, policy=policy))
    budget, commitments = summary.get('revised_budget'), summary.get('commitments')
    if commitments is None:
        found.append(unknown('prj.commitment', 'not_visible'))
    elif not budget:
        found.append(unknown('prj.commitment', 'missing'))
    else:
        limit, source, policy = ctx.threshold('prj.commitment')
        percent = commitments * 100 / budget
        found.append((hit if percent > limit else clear)('prj.commitment', measured={'commitment_percent': round(percent, 2)},
                                                          threshold=limit, source=source, policy=policy,
                                                          evidence=ev(facts, 'commitments')))
    missing = summary.get('missing_progress_wbs')
    found.append(unknown('prj.missing_progress', 'missing') if missing is None else
                 (hit('prj.missing_progress', measured={'wbs_lines': missing}, evidence=ev(facts, 'missing_progress_wbs'))
                  if missing else clear('prj.missing_progress')))
    fallback = summary.get('forecast_fallback_wbs')
    found.append(unknown('prj.fallback', 'missing') if fallback is None else
                 (hit('prj.fallback', measured={'wbs_lines': fallback}, evidence=ev(facts, 'forecast_fallback_wbs'))
                  if fallback else clear('prj.fallback')))
    unbilled = summary.get('unbilled_days')
    if unbilled is None:
        found.append(unknown('prj.unbilled', 'not_visible'))
    else:
        limit, source, policy = ctx.threshold('prj.unbilled')
        found.append((hit if unbilled > limit else clear)('prj.unbilled', measured={'days': unbilled}, threshold=limit,
                                                           source=source, policy=policy, evidence=ev(facts, 'unbilled_days')))
    found.append(project_alerts(facts, ctx))
    return found


def project_alerts(facts, ctx):
    alerts = facts.get('alerts')
    if alerts is None:
        return unknown('prj.alerts', 'not_visible')
    if alerts:
        escalated = [item for item in alerts if item['state'] == 'escalated']
        return hit('prj.alerts', severity='high' if escalated else 'medium',
                   measured={'open': len(alerts), 'escalated': len(escalated)}, evidence=[item.get('evidence') for item in alerts])
    return clear('prj.alerts')


# ---------------------------------------------------------------------- approvals inbox

def approvals(facts, ctx):
    rows = facts.get('inbox')
    if rows is None:
        return [unknown('apr.overdue', 'missing'), unknown('apr.oldest', 'missing')]
    overdue = [row for row in rows if row.get('overdue')]
    found = [hit('apr.overdue', measured={'overdue': len(overdue)}, evidence=[row.get('evidence') for row in overdue])
             if overdue else clear('apr.overdue', measured={'waiting': len(rows)})]
    limit, source, policy = ctx.threshold('apr.oldest')
    old = [row for row in rows if (row.get('age_days') or 0) > limit]
    found.append(hit('apr.oldest', measured={'older': len(old), 'oldest_days': max(row['age_days'] for row in old)},
                     threshold=limit, source=source, evidence=[row.get('evidence') for row in old])
                 if old else clear('apr.oldest', threshold=limit, source=source))
    return found


# ---------------------------------------------------------------------- quality, documents and guarantees

HSE_KINDS = ('incident', 'permit', 'risk')


def assurance_case(facts, ctx):
    found = []
    if facts.get('final'):
        found.append(unknown('qa.overdue_severe', 'not_applicable'))
    elif facts.get('severity') in ('high', 'critical') and facts.get('is_overdue'):
        found.append(hit('qa.overdue_severe', severity='critical' if facts.get('kind') in HSE_KINDS else 'high',
                         evidence=ev(facts, 'due_date', 'severity'),
                         days_left=days_between(ctx.today, as_date(facts['due_date'])) if as_date(facts.get('due_date')) else None))
    else:
        found.append(clear('qa.overdue_severe'))
    resolved = as_date(facts.get('resolved_at'))
    if facts.get('state') != 'resolved':
        found.append(unknown('qa.unverified', 'not_applicable'))
    elif not resolved:
        found.append(unknown('qa.unverified', 'missing'))
    else:
        limit, source, policy = ctx.threshold('qa.unverified')
        age = days_between(resolved, ctx.today)
        found.append((hit if age > limit else clear)('qa.unverified', measured={'days': age}, threshold=limit, source=source,
                                                      evidence=ev(facts, 'resolved_at')))
    similar = facts.get('similar_recent')
    if similar is None:
        found.append(unknown('qa.recurrence', 'missing'))
    else:
        limit, source, policy = ctx.threshold('qa.recurrence')
        found.append((hit if similar >= limit else clear)('qa.recurrence', measured={'cases_90_days': similar}, threshold=limit,
                                                          source=source, evidence=ev(facts, 'kind')))
    return found


def document_revision(facts, ctx):
    found = []
    due = as_date(facts.get('due_date'))
    if facts.get('state') != 'submitted':
        found.append(unknown('doc.review_overdue', 'not_applicable'))
    elif not due:
        found.append(unknown('doc.review_overdue', 'missing'))
    elif due < ctx.today:
        found.append(hit('doc.review_overdue', measured={'pending_days': facts.get('pending_days')}, evidence=ev(facts, 'due_date'),
                         days_left=days_between(ctx.today, due)))
    else:
        found.append(clear('doc.review_overdue', days_left=days_between(ctx.today, due)))
    issue = facts.get('site_issue')
    if facts.get('register_status') != 'superseded' or not facts.get('issued_for_construction'):
        found.append(unknown('doc.superseded_ifc', 'not_applicable'))
    elif issue is None:
        found.append(unknown('doc.superseded_ifc', 'missing'))
    elif issue.get('is_site_issue') and not issue.get('current_issued'):
        # This superseded revision is still the latest issue for construction: the site builds from
        # it until the current revision is issued for construction.
        found.append(hit('doc.superseded_ifc', measured={'current_revision': issue.get('current')},
                         evidence=ev(facts, 'register_status', 'issued_for_construction') + [issue.get('evidence')]))
    else:
        # A later revision is issued for construction: this one is history, locked with its revision.
        found.append(clear('doc.superseded_ifc', measured={'current_revision': issue.get('current')}))
    return found


def guarantee(facts, ctx):
    if facts.get('state') != 'active':
        return [unknown('bg.expiry', 'not_applicable')]
    days = facts.get('days_to_expiry')
    if days is None:
        return [unknown('bg.expiry', 'missing')]
    limit, source, policy = ctx.threshold('bg.expiry')
    if days <= limit:
        return [hit('bg.expiry', severity='critical' if days <= 7 else 'high', measured={'days_to_expiry': days},
                    threshold=limit, source=source, evidence=ev(facts, 'expiry_date'), days_left=days)]
    return [clear('bg.expiry', threshold=limit, source=source, days_left=days)]


# ---------------------------------------------------------------------- site diaries

def site_diary(facts, ctx):
    found = []
    day = as_date(facts.get('date'))
    if facts.get('state') != 'draft':
        found.append(unknown('dia.not_submitted', 'not_applicable'))
    elif not day:
        found.append(unknown('dia.not_submitted', 'missing'))
    elif day < ctx.today - timedelta(days=1):
        found.append(hit('dia.not_submitted', measured={'date': day.isoformat()}, evidence=ev(facts, 'date', 'state')))
    else:
        found.append(clear('dia.not_submitted'))
    found.append(missing_diary_days(facts, ctx))
    if not facts.get('has_delay'):
        found.append(unknown('dia.delay_no_event', 'not_applicable'))
    elif facts.get('change_events_after') is None:
        found.append(unknown('dia.delay_no_event', 'not_visible'))
    else:
        limit, source, policy = ctx.threshold('dia.delay_no_event')
        elapsed = days_between(day, ctx.today) if day else 0
        if facts['change_events_after']:
            found.append(clear('dia.delay_no_event'))
        elif elapsed > limit:
            found.append(hit('dia.delay_no_event', measured={'days_since_delay': elapsed}, threshold=limit, source=source,
                             evidence=ev(facts, 'delays', 'lost_hours')))
        else:
            found.append(clear('dia.delay_no_event', measured={'days_since_delay': elapsed}, threshold=limit, source=source))
    return found


def missing_diary_days(facts, ctx):
    diaries = facts.get('diary_dates')
    if diaries is None:
        return unknown('dia.missing_days', 'not_visible')
    if ctx.working_day is None:
        return unknown('dia.missing_days', 'missing')
    limit, source, policy = ctx.threshold('dia.missing_days')
    missing = []
    try:
        for offset in range(1, limit + 1):
            day = ctx.today - timedelta(days=offset)
            if ctx.working_day(day) and day.isoformat() not in diaries:
                missing.append(day.isoformat())
    except ValueError:
        return unknown('dia.missing_days', 'not_covered')
    if missing:
        return hit('dia.missing_days', measured={'days': missing}, threshold=limit, source='company_setting',
                   evidence=ev(facts, 'project_id'))
    return clear('dia.missing_days', threshold=limit, source='company_setting')


# ---------------------------------------------------------------------- programme

def schedule_activity(facts, ctx):
    found = []
    if facts.get('status') == 'complete':
        return [unknown('sch.critical_late', 'not_applicable'), unknown('sch.negative_float', 'not_applicable')]
    variance = facts.get('finish_variance')
    if not facts.get('critical'):
        found.append(unknown('sch.critical_late', 'not_applicable'))
    elif variance is None:
        found.append(unknown('sch.critical_late', 'missing'))
    elif variance > 0:
        found.append(hit('sch.critical_late', measured={'finish_variance_days': variance}, evidence=ev(facts, 'finish_variance')))
    else:
        found.append(clear('sch.critical_late'))
    total_float = facts.get('total_float')
    if total_float is None:
        found.append(unknown('sch.negative_float', 'missing'))
    elif total_float < 0:
        found.append(hit('sch.negative_float', measured={'total_float_days': total_float}, evidence=ev(facts, 'total_float')))
    else:
        found.append(clear('sch.negative_float'))
    return found


def schedule_progress(facts, ctx):
    if facts.get('state') != 'submitted':
        return [unknown('sch.progress_unaccepted', 'not_applicable')]
    since = as_date(facts.get('state_since')) or as_date(facts.get('as_of_date'))
    if not since:
        return [unknown('sch.progress_unaccepted', 'missing')]
    limit, source, policy = ctx.threshold('sch.progress_unaccepted')
    age = days_between(since, ctx.today)
    return [(hit if age > limit else clear)('sch.progress_unaccepted', measured={'days': age}, threshold=limit, source=source,
                                            evidence=ev(facts, 'state'))]


# Record checks per model; generic checks run on every record as well.
MODEL_CHECKS = {
    'jakh.payment.certificate': ipc,
    'jakh.claim': claim,
    'jakh.change.event': change,
    'jakh.project.variation': variation,
    'jakh.purchase.request': pr,
    'purchase.order': po,
    'jakh.wbs': wbs,
    'project.project': project,
    'jakh.project.control.report': project,
    'jakh.assurance.case': assurance_case,
    'jakh.document.revision': document_revision,
    'jakh.bank.guarantee': guarantee,
    'jakh.site.diary': site_diary,
    'jakh.schedule.activity': schedule_activity,
    'jakh.project.schedule.progress': schedule_progress,
}


def run(model, facts, ctx):
    """All checks for one record: the family's own, then the generic ones."""
    found = list(MODEL_CHECKS[model](facts, ctx)) if model in MODEL_CHECKS else []
    found.extend(generic(facts, ctx))
    return found


def summarize(results):
    counts = {outcome: 0 for outcome in RESULTS}
    for item in results:
        counts[item['result']] += 1
    return counts
