"""Budget examples on every budget screen (release R44, 18 November 2026).

The owner: "there are no budget examples in anything, which is alerting, follow best practices and always display demo
data". The demonstration had one budget revision, one overhead allocation and approved forecasts only. This phase
adds realistic, fictional examples in the sales-demo company (Sandstone Contracting LLC), across its open delivery
projects, made by the named colleagues (staff.<designation>) through the documents' own actions and the JAKH
approval engine, each person with their own access:

- Budget revisions on the projects' WBS lines, worded for the work of each line (substructure, frame, finishes,
  MEP, joinery, glazing): raised and submitted by the project manager (Omar Farouk) with a documented reason, some
  still in draft; rejected by the CFO (Sara Haddad) with the reason in an internal note. A document an approval rule
  would route stays in draft (Palm Crest Villas: its rule "Project budget review" names the CFO's View-as account,
  view-as.cfo, at "Finance review"; a submission would give that account an approval to-do, and R44's activity clock
  keeps every to-do with the named colleagues). The rule is not changed here; its existing waiting revision stays.
- Cost forecasts per project and month: the planning engineer's (Lina Kassem) monthly forecast as the engine
  reconciles it (posted actual cost + remaining committed + remaining uncommitted + risk allowance): October's
  rejected by the CFO where it is later than the line's last approved forecast, November's submitted or in draft.
- Project cash forecasts per project and month: the project manager's client collections and supplier and
  subcontract payments for the next three months, submitted or in draft; an early December collection rejected by
  the CFO (it ignored the payment term) and resubmitted on the due date.
- Building and location budgets: zones and floors under the existing building of two projects (Palm Crest Villas by
  villa cluster, Marina Gate Residences by floor) with reviewed replacement allocations of their BOQ items, approved
  by the Construction Director (Khalid Al Mansoori), submitted, rejected and in draft; and the glazing walkthrough's
  W01 windows allocated over its 20 floors, approved. An allocation approval writes no project-control fact and no
  accounting; the CVR reads none of it.
- Overhead allocations: the CFO's monthly head-office, site supervision, insurance and IT allocations, calculated on
  each basis the engine offers (direct cost, labour hours, fixed percentages, equal shares), in draft.

What it stops short of, and why: approving a budget revision, a cost forecast or a cash forecast records a
project-control fact (jakh_project_control_entry), and posting an overhead allocation writes a journal entry
(account_move, account_move_line) and project-control facts; accounting and project control must stay
byte-identical (financial_baseline). Those documents stay submitted (waiting in My Approvals) or in draft; nothing
is approved, posted or reversed here and no approval is bypassed. The four documents have no "returned for
revision" step (their approval binding has no return action).

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Dates follow the UAE calendar (working days, no public holiday) and no history is dated in the future; a cash
forecast's expected date is a future date by nature. Accounting, project-control facts and every project's red
problem numbers are compared before and after and must be unchanged; every document left waiting has its creation
and status history. Default rolls back. Recorded in jakh.sales_demo.r44_budgets.v1; a replay finds it and changes
nothing. verify() is read-only.
"""
from datetime import timedelta
import json
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
from uae_calendar import require_covered, working_day

KEY = 'jakh.sales_demo.r44_budgets.v1'
FEATURE = 'budgets'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
STAFF_LOGIN = 'staff.'
LANGUAGES = ('en_US', 'ar_001')
# Who does what (designation codes of the named colleagues) and the role their work needs; access is never widened.
PEOPLE = {'project_manager': 'jakh_core.group_project_manager', 'planner': 'jakh_core.group_planner',
          'cfo': 'jakh_core.group_finance', 'director': 'jakh_core.group_manager'}
# The screens a demonstration shows (menu, model, who reads it): each register lists at least MINIMUM records.
SCREENS = (('jakh_core.menu_wbs', 'jakh.wbs', 'project_manager'),
           ('jakh_operations.menu_budget_revisions', 'jakh.project.budget.revision', 'project_manager'),
           ('jakh_operations.menu_budget_lines', 'jakh.wbs.budget.line', 'project_manager'),
           ('jakh_operations.menu_forecasts', 'jakh.project.forecast', 'planner'),
           ('jakh_operations.menu_cash_forecasts', 'jakh.project.cash.forecast', 'project_manager'),
           ('jakh_operations.menu_location_budgets', 'jakh.boq.location.budget', 'project_manager'),
           ('jakh_operations.menu_cost_allocations', 'jakh.cost.allocation', 'cfo'))
MINIMUM = 5
# The states the examples reach; NOT_REACHED says why the others are not.
REACHED = {'jakh.project.budget.revision': ('draft', 'submitted', 'rejected'),
           'jakh.project.forecast': ('draft', 'submitted', 'rejected'),
           'jakh.project.cash.forecast': ('draft', 'submitted', 'rejected'),
           'jakh.boq.location.budget': ('draft', 'submitted', 'approved', 'rejected'),
           'jakh.cost.allocation': ('draft',)}
NOT_REACHED = {
    'jakh.project.budget.revision': {'approved': 'approving records a budget_revision fact in jakh_project_control_entry'},
    'jakh.project.forecast': {'approved': 'approving records a forecast_final_cost fact in jakh_project_control_entry'},
    'jakh.project.cash.forecast': {
        'approved': 'approving records a cash_in_forecast or cash_out_forecast fact in jakh_project_control_entry',
        'superseded': 'only an approved forecast is replaced, and the replacement records a reversing fact',
        'cancelled': 'only an approved forecast is cancelled, and the cancellation records a reversing fact'},
    'jakh.cost.allocation': {
        'posted': 'posting creates a journal entry (account_move, account_move_line) and actual_cost facts',
        'reversed': 'only a posted allocation is reversed (a reversal journal entry and facts)'},
}
NO_RETURN = ('jakh.project.budget.revision', 'jakh.project.forecast', 'jakh.project.cash.forecast', 'jakh.boq.location.budget')
WAITING_MODELS = ('jakh.project.budget.revision', 'jakh.project.forecast', 'jakh.project.cash.forecast', 'jakh.boq.location.budget')

# Budget revisions by the kind of work on the WBS line (the code's second part, or its first): (title, change of the
# line's budget, reason, the CFO's note when it is rejected).
REVISION_TEXTS = {
    'SUB': (('Dewatering for the foundation excavation', 0.06,
             'Groundwater met 1.2 m above the survey level at the foundation excavation. The dewatering subcontractor '
             'priced eight more weeks of pumping and a second discharge line.',
             'Not approved: the site investigation report showed the water level, so the risk sits in the contingency. '
             'Use the contingency first.'),),
    'STEEL': (('Structural steel price escalation', 0.03,
               "Hot-rolled sections rose about 7% since the estimate; the steel fabricator's revised quotation covers the "
               'remaining roof and cladding rails.',
               'Not approved: the fabrication subcontract is at a fixed price. Hold the fabricator to the subcontract '
               'rate before revising the budget.'),),
    'SUP': (('Reinforcement price escalation', 0.035,
             "Reinforcement steel rose about 9% since the estimate; the supplier's revised price list confirms it for "
             'the remaining deliveries.',
             'Not approved: the contract has a price adjustment clause for steel. Recover it from the client through '
             'the commercial team before revising the budget.'),),
    'FIN': (('Saving from the value-engineered finishes', -0.03,
             'The client accepted the alternative tile and paint specification; the saving returns to the budget of '
             'this line.',
             'Not approved: the client has not signed the specification change yet. Resubmit with the signed '
             'instruction.'),),
    'MEP': (('Chiller upgrade for the revised authority requirement', 0.04,
             "The authority's revised energy code needs higher-efficiency chillers; the MEP subcontractor's quotation "
             'is attached to the variation file.',
             'Not approved: this is a change in law. Notify the client under the contract and record a variation '
             'before the budget changes.'),),
    'JOI': (('Veneer upgrade selected by the client', 0.05,
             'The client selected oak veneer for the classroom joinery instead of the laminate in the tender.',
             'Not approved: a client selection is a variation. Price it to the client first.'),),
    'FAC': (('Revised curtain wall anchor brackets', 0.02,
             "The structural engineer's review of the slab edges needs longer anchor brackets on every floor.",
             'Not approved: the bracket supplier has not confirmed the price. Resubmit with the quotation.'),),
}
REVISION_STATES = ('submitted', 'rejected', 'draft')
REVISION_DAYS = (52, 38, 24, 11, 6, 3)

FORECAST_BASIS = ('Actual cost to the forecast date, open purchase and subcontract commitments, remaining work measured '
                  'with the site team and the risk register reviewed with the project manager.')
FORECAST_REJECTED = (
    'Not approved: the risk allowance is not supported by the risk register. Resubmit with the register items it covers.',
    'Not approved: the remaining cost leaves out the subcontract variations under review. Include them as committed cost '
    'or risk.',
    'Not approved: the actual cost is taken before the month-end accruals. Resubmit after the month-end close.',
)
CASH_REJECTED = (
    'Not approved: the collection date ignores the 45-day payment term of the contract. Move it to the due date of the '
    'certificate.',
    'Not approved: the client pays on the 25th after certification, not on the 10th. Move the collection to the due date.',
)
# Cash forecasts, by month from next month: the state of each month's forecasts, odd and even projects.
CASH_STATES = (('submitted', 'submitted'), ('submitted', 'draft'), ('draft', 'draft'))

# Zones and floors under a project's building, by the building's code: (code suffix, kind, English, Arabic, parent).
PLACES = {
    'VIL': (('CA', 'zone', 'Cluster A, villas 01 to 12', 'المجموعة أ، الفلل من 01 إلى 12', None),
            ('CB', 'zone', 'Cluster B, villas 13 to 24', 'المجموعة ب، الفلل من 13 إلى 24', None)),
    'TOW': (('B1', 'floor', 'Basement', 'القبو', None), ('GF', 'floor', 'Ground floor', 'الطابق الأرضي', None),
            ('F1', 'floor', 'First floor', 'الطابق الأول', None), ('F2', 'floor', 'Second floor', 'الطابق الثاني', None),
            ('F3', 'floor', 'Third floor', 'الطابق الثالث', None), ('F4', 'floor', 'Fourth floor', 'الطابق الرابع', None),
            ('RF', 'floor', 'Roof', 'السطح', None),
            ('GF-RET', 'zone', 'Ground floor, retail units', 'الطابق الأرضي، المحلات التجارية', 'GF'),
            ('GF-LOB', 'zone', 'Ground floor, lobby and services', 'الطابق الأرضي، الردهة والخدمات', 'GF')),
}
# Replacement allocations of a project's BOQ items, matched by the item's name: (word in the name, state,
# {location suffix: share}, reason, the Director's note when it is rejected). Villas are whole units per cluster.
ALLOCATIONS = {
    'VIL': (('superstructure', 'approved', {'CA': 0.5, 'CB': 0.5},
             'The villas are built in two clusters of twelve identical villas; the item is split equally between them.', None),
            ('substructure', 'submitted', {'CA': 0.5, 'CB': 0.5},
             "Split by cluster for the foundation subcontractor's valuations, which are measured cluster by cluster.", None),
            ('mep', 'rejected', {'CA': 14 / 24, 'CB': 10 / 24},
             'Cluster A is ahead of programme, so fourteen villas of the item are allocated there.',
             'Not approved: allocate by where the work is, not by progress. The two clusters have twelve identical villas '
             'each; split the item equally.'),
            ('finishes', 'draft', {'CA': 0.5, 'CB': 0.5},
             'Draft: split by cluster once the client confirms the finishes of the show villa.', None)),
    'TOW': (('frame', 'approved', {'B1': 0.14, 'GF': 0.16, 'F1': 0.15, 'F2': 0.15, 'F3': 0.15, 'F4': 0.15, 'RF': 0.10},
             'Quantities taken off the floor plans of the construction drawings, for the monthly cost report by floor.', None),
            ('mep', 'submitted', {'B1': 0.3, 'GF': 0.15, 'F1': 0.1, 'F2': 0.1, 'F3': 0.1, 'F4': 0.1, 'RF': 0.15},
             'Split by floor from the MEP coordination drawings: the plant rooms in the basement and on the roof take a '
             'larger share.', None),
            ('finishes', 'rejected', {'GF-RET': 0.3, 'GF-LOB': 0.2, 'F1': 0.125, 'F2': 0.125, 'F3': 0.125, 'F4': 0.125},
             'Ground floor split by zone: the retail units are handed over first.',
             "Not approved: the retail fit-out is the tenants' scope. Keep the ground floor whole until the tenancy plan "
             'is signed.'),
            ('piling', 'draft', {'B1': 1.0},
             'Draft: the whole item sits under the basement; waiting for the as-built piling records before submitting.',
             None)),
}
# A first allocation over existing floors (the glazing walkthrough): building code, reason.
FLOORS = ('CT', 'Curtain wall panels taken off the elevations: the same number of W01 windows on each of the 20 floors.')

# Overhead allocations: (description, basis, months back, amount AED).
OVERHEADS = (
    ('Head office overhead, %s', 'direct_cost', 2, 175000.0),
    ('Head office overhead, %s', 'direct_cost', 1, 180000.0),
    ('Site supervision pool, %s', 'labour_hours', 1, 42000.0),
    ("Contractor's all risks insurance, %s", 'fixed', 1, 36000.0),
    ('IT and software licences, %s', 'equal', 1, 24000.0),
)


def colleagues(env):
    """{designation code: named colleague} for PEOPLE: the colleagues R44's View-as phase recorded, each still the
    plain staff.<code> account with the role its work needs. Raises otherwise; nothing is changed."""
    from demo_view_as_dashboards import colleague_for
    recorded = json.loads(env['ir.config_parameter'].sudo().get_str(COLLEAGUES) or '{}')
    Users = env['res.users'].sudo().with_context(active_test=False)
    found = {}
    for code, group in PEOPLE.items():
        preset = env['jakh.access.preset'].sudo().search([('code', '=', code)], limit=1)
        user = Users.browse(recorded[code]).exists() if code in recorded else (colleague_for(env, preset) if preset else Users)
        if not user or user.login != STAFF_LOGIN + code or user.share or user.jakh_view_as_demo or not user.active:
            raise UserError('Budgets: the named %s is not the plain staff.%s account; nothing was changed.' % (code, code))
        if not user.has_group(group):
            raise UserError('Budgets: %s lacks the role its budget work needs; access is never widened.' % user.login)
        found[code] = user
    return found


def demo_projects(env, company, today):
    """The open delivery projects of the sales-demo company: released WBS lines, an active contract, not finished."""
    found = env['project.project']
    for project in env['project.project'].search([('company_id', '=', company.id), ('active', '=', True)], order='name, id'):
        if project.jakh_workflow_closed or (project.date and project.date < today):
            continue
        contracts = env['jakh.project.contract'].search([('project_id', '=', project.id), ('state', '=', 'active')])
        if lines_of(project) and contracts:
            found |= project
    return found


def lines_of(project):
    """Released, budgeted WBS lines that carry cost (not summary lines), largest first."""
    return project.jakh_wbs_ids.filtered(lambda row: row.state == 'released' and not row.jakh_is_summary
                                         and row.budget_amount > 0).sorted(lambda row: (-row.budget_amount, row.id))


def kind_of(wbs):
    parts = (wbs.code or '').split('-')
    kind = parts[1] if len(parts) > 2 else parts[0]
    return 'STEEL' if kind == 'SUP' and 'steel' in (wbs.with_context(lang='en_US').name or '').lower() else kind


def flush_tracking(env):
    """Write the pending status tracking now, as a commit would, so that each step is logged with its own person
    (the engine logs nothing for a record created in the same transaction until the next one)."""
    env.flush_all()
    env.cr.precommit.run()


def note(record, user, body):
    """An internal note by ``user`` on a record that user reads."""
    record.with_user(user).message_post(body=body, message_type='comment', subtype_xmlid='mail.mt_note')


def approvers(record):
    """The people who may decide the record's current approval step, when an approval rule routes it."""
    request = record.sudo()._jakh_pending_request()
    return request.sudo()._current_approvers() if request else None


def decide(record, user, decision):
    """``user`` approves or rejects ``record`` through the engine (the document's own action, which the approval
    engine wraps): refused when a rule routes it and ``user`` is not an approver of its current step."""
    named = approvers(record)
    if named is not None and user not in named:
        raise UserError('Budgets: %s is not an approver of %s at its current step; nothing was changed.' % (user.login, record.display_name))
    getattr(record.with_user(user), 'action_' + decision)()
    flush_tracking(record.env)


def routed(record):
    """Whether a JAKH approval rule routes the record (its submission would start an approval request)."""
    return bool(record.env['jakh.approval.rule'].sudo()._jakh_rule_for(record.sudo()))


def submit(record, user):
    """``user`` submits ``record``; a record a rule would route stays in draft (False): see the module notes."""
    if routed(record):
        return False
    record.with_user(user).action_submit()
    flush_tracking(record.env)
    return True


def rounded(value, step=100):
    return float(round(value / step) * step)


def require_state(record, state, label):
    if record.state != state:
        raise UserError('Budgets: %s %s ended %s instead of %s; the transaction is refused.' % (label, record.display_name, record.state, state))


def revisions(env, projects, people, today):
    """Budget revisions on each project's WBS lines: ({state: ids}, [ids kept in draft because a rule routes them])."""
    pm, cfo = people['project_manager'], people['cfo']
    Revision = env['jakh.project.budget.revision'].with_user(pm)
    Entry = env['jakh.project.control.entry'].with_user(cfo)
    done, kept = {}, []
    index = 0
    for project in projects:
        held = 0
        for wbs in lines_of(project):
            texts = REVISION_TEXTS.get(kind_of(wbs))
            if not texts or wbs.jakh_is_prelims:
                continue
            if held >= 2:
                break                            # a project whose rule keeps revisions in draft shows two of them
            title, change, reason, rejection = texts[0]
            state = REVISION_STATES[index % len(REVISION_STATES)]
            day = working_day(today - timedelta(days=REVISION_DAYS[index % len(REVISION_DAYS)]))
            current = float(Entry._effective_budget(wbs, day))
            revision = Revision.create({'name': title, 'wbs_id': wbs.id, 'date': day, 'reason': reason,
                                        'proposed_budget': max(0.0, rounded(current * (1 + change), 1000))})
            flush_tracking(env)
            index += 1
            if routed(revision):
                kept.append(revision.id)
                held += 1
                state = 'draft'
            if state != 'draft':
                submit(revision, pm)
            if state == 'rejected':
                note(revision, cfo, rejection)
                decide(revision, cfo, 'reject')
            require_state(revision, state, 'budget revision')
            done.setdefault(state, []).append(revision.id)
    return done, kept


def forecast_values(env, planner, wbs, as_of, factor, risk_rate):
    """A forecast the engine reconciles: posted actual + remaining committed + remaining uncommitted + risk."""
    Entry = env['jakh.project.control.entry'].with_user(planner)
    actual = float(Entry._sum(wbs, ['actual_cost'], as_of))
    committed = float(Entry._sum(wbs, ['commitment'], as_of))
    budget = float(Entry._effective_budget(wbs, as_of))
    remaining_committed = max(0.0, round(committed - max(0.0, actual), 2))
    risk = rounded(budget * risk_rate)
    uncommitted = max(0.0, rounded(budget * factor - actual - remaining_committed - risk))
    return {'remaining_committed_cost': remaining_committed, 'remaining_uncommitted_cost': uncommitted,
            'risk_allowance': risk, 'forecast_final_cost': round(actual + remaining_committed + uncommitted + risk, 2)}


def forecasts(env, projects, people, today):
    """Monthly cost forecasts per project, later than each line's last approved forecast: {state: ids}."""
    planner, cfo = people['planner'], people['cfo']
    Forecast = env['jakh.project.forecast'].with_user(planner)
    this_month = today.replace(day=1)
    october = working_day(this_month - timedelta(days=1))           # the last working day of last month
    november = working_day(today)
    done = {}
    for number, project in enumerate(projects):
        plan = []
        for slot, wbs in enumerate(lines_of(project)[:3]):
            last = Forecast.sudo().search([('wbs_id', '=', wbs.id), ('state', '=', 'approved')], order='as_of_date desc', limit=1)
            if slot == 0:
                if not last or last.as_of_date < october:
                    plan.append((wbs, october, 'rejected'))
                plan.append((wbs, november, 'submitted'))
            else:
                plan.append((wbs, november, 'draft' if slot == 1 else 'submitted'))
        for position, (wbs, as_of, state) in enumerate(plan):
            values = forecast_values(env, planner, wbs, as_of, (0.99, 1.02, 1.04, 1.01)[(position + number) % 4],
                                     (0.01, 0.015, 0.02)[(position + number) % 3])
            month = as_of.strftime('%B %Y')
            forecast = Forecast.create({'name': 'Monthly cost forecast, %s' % month, 'wbs_id': wbs.id, 'as_of_date': as_of,
                                        'basis': FORECAST_BASIS, **values})
            flush_tracking(env)
            if state != 'draft' and not submit(forecast, planner):
                state = 'draft'
            if state == 'rejected':
                note(forecast, cfo, FORECAST_REJECTED[number % len(FORECAST_REJECTED)])
                decide(forecast, cfo, 'reject')
            require_state(forecast, state, 'cost forecast')
            done.setdefault(state, []).append(forecast.id)
    return done


def contract_value(env, project):
    lines = env['jakh.project.contract'].sudo().search([('project_id', '=', project.id), ('state', '=', 'active')]).line_ids
    return sum(line.quantity * line.unit_price for line in lines)


def cash_forecasts(env, projects, people, today):
    """Client collections and supplier and subcontract payments per project for the next three months: {state: ids}."""
    pm, cfo = people['project_manager'], people['cfo']
    Cash = env['jakh.project.cash.forecast'].with_user(pm)
    done = {}
    for number, project in enumerate(projects):
        wbs = lines_of(project)[:1]
        value = contract_value(env, project)
        budget = sum(lines_of(project).mapped('budget_amount'))
        plan = []
        for month_index, states in enumerate(CASH_STATES):
            month = today.replace(day=1) + relativedelta(months=month_index + 1)
            state = states[number % 2]
            if month_index == 0 and number % 2 == 0:
                plan.append((month, 'in', working_day(month + relativedelta(day=10)), 'rejected', value * 0.055))
            plan.append((month, 'in', working_day(month + relativedelta(day=25)), state, value * (0.055 + 0.01 * month_index)))
            plan.append((month, 'out', working_day(month + relativedelta(day=15)), state, budget * (0.045 + 0.005 * month_index)))
        for month, direction, expected, state, amount in plan:
            require_covered(expected, expected)
            label = month.strftime('%B %Y')
            cash = Cash.create({
                'name': ('Client collection, %s' if direction == 'in' else 'Supplier and subcontract payments, %s') % label,
                'project_id': project.id, 'wbs_id': wbs.id, 'cash_direction': direction, 'expected_date': expected,
                'amount': rounded(amount, 1000), 'source_reference': '%s-%s-%s' % ('IPC' if direction == 'in' else 'PAY', project.id, month.strftime('%Y%m')),
                'basis': ('Interim certificate of the monthly valuation, paid on the 45-day term of the contract.' if direction == 'in'
                          else 'Supplier invoices and subcontract certificates due in the month, from the open orders and '
                               'the payment run calendar.')})
            flush_tracking(env)
            if state != 'draft' and not submit(cash, pm):
                state = 'draft'
            if state == 'rejected':
                note(cash, cfo, CASH_REJECTED[number // 2 % len(CASH_REJECTED)])
                decide(cash, cfo, 'reject')
            require_state(cash, state, 'cash forecast')
            done.setdefault(state, []).append(cash.id)
    return done


def translate(record, field, english, arabic):
    record.with_context(lang='en_US').write({field: english})
    record.update_field_translations(field, {'ar_001': arabic})


def places_of(env, project, director, building):
    """The zones and floors PLACES lists under ``building``, created by the Construction Director: {suffix: location}."""
    Location = env['jakh.project.location'].with_user(director)
    made = {}
    for suffix, kind, english, arabic, parent in PLACES[building.code]:
        location = Location.create({'name': english, 'code': '%s-%s' % (building.code, suffix), 'project_id': project.id,
                                    'kind': kind, 'parent_id': (made[parent] if parent else building).id})
        translate(location, 'name', english, arabic)
        made[suffix] = location
    return made


def split(old_lines, quantity, budget, shares, made):
    """Allocation rows that split ``quantity`` and ``budget`` by ``shares``; the last row takes the remainder."""
    rows, spent_quantity, spent_budget = [], 0.0, 0.0
    items = list(shares.items())
    for position, (suffix, share) in enumerate(items):
        last = position == len(items) - 1
        part_quantity = round(quantity - spent_quantity, 6) if last else round(quantity * share, 6)
        part_budget = round(budget - spent_budget, 2) if last else round(budget * share, 2)
        spent_quantity += part_quantity
        spent_budget += part_budget
        rows.append(Command.create({'location_id': made[suffix].id, 'discipline_id': old_lines[:1].discipline_id.id,
                                    'quantity': part_quantity, 'budget_amount': part_budget}))
    return rows


def allocate(plan, people, state, rejection):
    pm, director = people['project_manager'], people['director']
    flush_tracking(plan.env)
    if state != 'draft' and not submit(plan, pm):
        state = 'draft'
    if state == 'approved':
        decide(plan, director, 'approve')
    elif state == 'rejected':
        note(plan, director, rejection)
        decide(plan, director, 'reject')
    require_state(plan, state, 'building allocation')
    return state


def location_budgets(env, projects, people, today):
    """Zones and floors with replacement allocations of two projects' BOQ items, and the glazing walkthrough's windows
    over its floors: ({state: ids}, {project: location codes}, [location ids])."""
    pm, director = people['project_manager'], people['director']
    Plan = env['jakh.boq.location.budget'].with_user(pm)
    Location = env['jakh.project.location'].with_user(director)
    day = working_day(today - timedelta(days=2))
    done, places, created = {}, {}, []
    for project in projects:
        building = Location.search([('project_id', '=', project.id), ('kind', '=', 'building'), ('parent_id', '=', False)], order='id', limit=1)
        if building.code in ALLOCATIONS:
            made = places_of(env, project, director, building)
            created += [location.id for location in made.values()]
            places[project.name] = sorted(location.code for location in made.values())
            latest = Plan._latest(project, today)
            for word, state, shares, reason, rejection in ALLOCATIONS[building.code]:
                old = next((plan for plan in sorted(latest.values(), key=lambda plan: plan.id)
                            if word in (plan.contract_line_id.with_context(lang='en_US').name or '').lower()), None)
                if not old:
                    continue
                line = old.contract_line_id
                plan = Plan.create({'name': 'Allocation of %s by %s' % (line.name, 'cluster' if building.code == 'VIL' else 'floor'),
                                    'contract_line_id': line.id, 'replaces_id': old.id, 'date': max(day, old.date), 'reason': reason,
                                    'allocation_mode': 'complete',
                                    'line_ids': split(old.line_ids, line.quantity, sum(old.line_ids.mapped('budget_amount')), shares, made)})
                done.setdefault(allocate(plan, people, state, rejection), []).append(plan.id)
        elif building.code == FLOORS[0]:
            floors = Location.search([('project_id', '=', project.id), ('kind', '=', 'floor'), ('parent_id', '=', building.id)], order='code')
            for line in env['jakh.project.contract'].search([('project_id', '=', project.id), ('state', '=', 'active')]).line_ids:
                if not floors or Plan._latest(project, today).get(line.id) or line.wbs_id.state != 'released':
                    continue
                made = {floor.code: floor for floor in floors}
                shares = {floor.code: 1.0 / len(floors) for floor in floors}
                plan = Plan.create({'name': 'Allocation of %s by floor' % line.name, 'contract_line_id': line.id, 'date': day,
                                    'reason': FLOORS[1], 'allocation_mode': 'complete',
                                    'line_ids': split(env['jakh.boq.location.budget.line'], line.quantity, line.wbs_id.budget_amount, shares, made)})
                done.setdefault(allocate(plan, people, 'approved', None), []).append(plan.id)
                places[project.name] = sorted(floors.mapped('code'))
    return done, places, created


def overheads(env, people, company, today):
    """The CFO's overhead allocations, calculated, in draft: {basis: ids}."""
    cfo = people['cfo']
    Allocation = env['jakh.cost.allocation'].with_user(cfo)
    lock = max([day for day in (company.fiscalyear_lock_date, company.hard_lock_date) if day], default=None)
    done = {}
    for description, basis, back, amount in OVERHEADS:
        start = today.replace(day=1) - relativedelta(months=back)
        end = start + relativedelta(day=31)
        if lock and end <= lock:
            continue                      # never a document for a locked period
        allocation = Allocation.create({'description': description % start.strftime('%B %Y'), 'company_id': company.id,
                                        'basis': basis, 'date_from': start, 'date_to': end, 'amount': amount})
        if basis == 'fixed':
            # The insurer's split: each project with cost in the period, by its contract value; the last takes the rest.
            sharing = sorted(allocation._project_values(), key=lambda project: project.id)
            weights = {project: contract_value(env, project) or 1.0 for project in sharing}
            lines = [Command.create({'project_id': project.id, 'wbs_id': Allocation._overhead_wbs(project).id,
                                     'percent': round(weights[project] / sum(weights.values()) * 100, 4)}) for project in sharing]
            lines[-1][2]['percent'] = round(100 - sum(command[2]['percent'] for command in lines[:-1]), 4)
            allocation.write({'line_ids': lines})
        allocation.action_compute()       # equal shares: the projects with cost in the period, as the engine finds them
        flush_tracking(env)
        if allocation.state != 'draft' or allocation.sudo().move_id or not allocation.line_ids:
            raise UserError('Budgets: an overhead allocation left draft or has no projects; the transaction is refused.')
        done.setdefault(basis, []).append(allocation.id)
    return done


def health(env, company, projects):
    """{project: [status, red figures]} as the dashboard portfolio shows them."""
    env.invalidate_all()
    portfolio = env['jakh.construction.control'].with_context(allowed_company_ids=company.ids).get_portfolio(project_limit=50)
    rows = {row['id']: row for section in portfolio if section['company_id'] == company.id for row in section['projects']}
    return {project.name: [rows[project.id]['health']['status'], sorted(rows[project.id]['health']['problems'])]
            for project in projects if project.id in rows}


def own_facts(env, records):
    """Project-control facts and journal entries that came from the phase's records (must be none)."""
    facts = sum(env['jakh.project.control.entry'].sudo().search_count([('source_model', '=', model), ('source_id', 'in', ids)])
                for model, ids in records.items() if ids)
    allocations = env['jakh.cost.allocation'].sudo().browse(records.get('jakh.cost.allocation', []))
    return facts + len(allocations.filtered(lambda row: row.move_id or row.reversal_move_id))


def without_history(env, records):
    """Waiting examples without a creation entry or a status entry with its person and time (must be none): what
    R44's history verification requires of every document in My Approvals."""
    from odoo.addons.jakh_core import chatter_history as history
    lacking = []
    for model in WAITING_MODELS:
        rows = env[model].sudo().browse(records.get(model, [])).filtered(lambda row: row.state in row._jakh_approval['waiting'])
        messages = history.messages_by_record(rows)
        for row in rows:
            status = history.state_tracking(row, messages[row.id])
            if not history.has_creation_entry(row, messages[row.id]) or not status or not all(m.author_id and m.date for m in status):
                lacking.append('%s/%s' % (model, row.id))
    return lacking


def screen_counts(env, company, people, lang='en_US'):
    """{model: records} each budget screen lists in the company, read by the person who works it, with their own
    access."""
    out = {}
    for _menu, model, code in SCREENS:
        env.invalidate_all()   # each reader computes its own counts; nothing another account read is reused
        Model = env[model].with_user(people[code]).with_context(lang=lang, allowed_company_ids=company.ids, tz='Asia/Dubai')
        out[model] = Model.search_count([('company_id', '=', company.id)]) if Model.has_access('read') else None
    return out


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        for model, ids in result['records'].items():
            if len(env[model].sudo().with_context(active_test=False).browse(ids).exists()) != len(ids):
                raise UserError('Budgets: a recorded budget example is missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    today = fields.Date.context_today(env['res.users'].with_context(tz='Asia/Dubai'))
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        people = colleagues(env)
        projects = demo_projects(env, company, today)
        if len(projects) < 2:
            raise UserError('Budgets: the sales demo needs two open delivery projects; nothing was changed.')
        health_before = health(env, company, projects)
        counts_before = screen_counts(env, company, people)
        made = {}
        made['jakh.project.budget.revision'], kept = revisions(env, projects, people, today)
        made['jakh.project.forecast'] = forecasts(env, projects, people, today)
        made['jakh.project.cash.forecast'] = cash_forecasts(env, projects, people, today)
        made['jakh.boq.location.budget'], places, created = location_budgets(env, projects, people, today)
        made['jakh.cost.allocation'] = overheads(env, people, company, today)
        flush_tracking(env)
        records = {model: sorted(record_id for ids in by_state.values() for record_id in ids) for model, by_state in made.items()}
        records['jakh.project.location'] = sorted(created)
        if financial_baseline(env) != before or own_facts(env, records):
            raise UserError('Budgets: accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('Budgets: the phase queued mail; the transaction is refused.')
        health_after = health(env, company, projects)
        if health_after != health_before:
            raise UserError("Budgets: a project's red problem numbers changed; the transaction is refused: %s / %s"
                            % (health_before, health_after))
        lacking = without_history(env, records)
        if lacking:
            raise UserError('Budgets: waiting examples without their history: %s' % lacking)
        counts_after = screen_counts(env, company, people)
        result = {'stage': FEATURE, 'company': company.name, 'projects': sorted(projects.mapped('name')),
                  'people': {code: user.name for code, user in people.items()},
                  'states': {model: {state: len(ids) for state, ids in sorted(by_state.items())} for model, by_state in made.items()},
                  'records': records, 'kept_in_draft_by_approval_rule': kept, 'locations': places,
                  'screens': {'before': counts_before, 'after': counts_after}, 'not_reached': NOT_REACHED,
                  'no_return_for_revision': list(NO_RETURN), 'red_problem_numbers': health_after,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: the examples on every budget screen in their states, read by the people who use them in English
    and Arabic; every waiting one in My Approvals of someone who may decide it (the CFO's, or the step's approvers
    when a rule routes it) with its history; the CVR and the project page of every project; no fact or journal entry
    from them; a replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('Budgets: the demo phase has not been applied; verification never applies it.')
    recorded = json.loads(params.get_str(KEY))
    company = env['res.company'].browse(manifest['company_id'])
    people = colleagues(env)
    counts = {lang: screen_counts(env, company, people, lang) for lang in LANGUAGES}
    if counts['en_US'] != counts['ar_001']:
        raise UserError('Budgets: the screens list different records in Arabic: %s' % counts)
    thin = {model: count for model, count in counts['en_US'].items() if not count or count < MINIMUM}
    if thin:
        raise UserError('Budgets: these budget screens show fewer than %d examples: %s' % (MINIMUM, thin))
    states = {}
    for model, wanted in REACHED.items():
        rows = env[model].sudo().browse(recorded['records'][model]).exists()
        states[model] = {state: len(rows.filtered(lambda row: row.state == state)) for state in wanted}
        if not all(states[model].values()) or len(rows) != len(recorded['records'][model]):
            raise UserError('Budgets: %s examples are not in every state the demo shows: %s' % (model, states[model]))
    if own_facts(env, recorded['records']):
        raise UserError('Budgets: a budget example wrote project-control facts or a journal entry.')
    lacking = without_history(env, recorded['records'])
    if lacking:
        raise UserError('Budgets: waiting examples without their history: %s' % lacking)
    cfo, pm = people['cfo'], people['project_manager']
    env.invalidate_all()
    inbox = env['jakh.approval.inbox'].with_user(cfo).with_context(allowed_company_ids=company.ids).get_inbox()
    listed = {(row['model'], row['id']) for row in inbox['waiting']}
    missing, waiting = [], 0
    for model in WAITING_MODELS:
        for record in env[model].sudo().browse(recorded['records'][model]).filtered(lambda row: row.state == 'submitted'):
            waiting += 1
            named = approvers(record)
            if (named is None and (model, record.id) not in listed) or (named is not None and not named):
                missing.append('%s/%s' % (model, record.id))
    if not waiting or missing:
        raise UserError('Budgets: submitted examples nobody may decide in My Approvals: %s' % missing[:10])
    pages = {}
    projects = env['project.project'].sudo().search([('name', 'in', recorded['projects']), ('company_id', '=', company.id)])
    for project in projects:
        row = {}
        for lang in LANGUAGES:
            env.invalidate_all()
            context = {'lang': lang, 'allowed_company_ids': company.ids, 'tz': 'Asia/Dubai'}
            mine = project.with_user(pm).with_context(**context)
            cvr = env['jakh.project.control.report'].with_user(pm).with_context(**context)._calculation_rows(
                mine, fields.Date.context_today(mine))
            page = mine.get_jakh_project_workspace()['page']
            row[lang] = {'cvr_rows': len(cvr), 'status_tiles': len(page['status_tiles']), 'wip_rows': len(page['wip'])}
        if not all(row[lang]['cvr_rows'] and row[lang]['wip_rows'] for lang in LANGUAGES) or row['en_US'] != row['ar_001']:
            raise UserError('Budgets: the CVR or project page of %s shows no budget rows: %s' % (project.name, row))
        pages[project.name] = row['en_US']
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Budgets: the replay must change nothing.')
    return {'stage': FEATURE + '-verification', 'screens': counts['en_US'], 'states': states, 'waiting_for_a_decision': waiting,
            'project_pages': pages, 'facts_from_examples': 0, 'not_reached': recorded['not_reached'],
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
