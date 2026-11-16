"""Read models for the portal templates: plain dicts built from explicit field lists.

Templates receive only these primitives, never a recordset, so they cannot walk to internal costs,
margins, budgets, review notes or the chatter. Money is formatted here and left out entirely when
the member may not see amounts. Owner figures come only from this project's certificates and the
invoices linked to them or to its contract cash documents (with their posted credit notes), never
from everything billed to the partner. Progress is shown as percentages and dates only, never
planned or earned value. External text is returned as text; templates escape it. Files posted in a
record's internal chatter are never listed or served.
"""
from datetime import date, timedelta

from odoo import fields
from odoo.tools import html2plaintext
from odoo.tools.misc import format_amount, format_date, format_datetime
from odoo.addons.jakh_core.plural import count_phrase
from odoo.addons.jakh_operations.models.schedule_import import planned_fraction

from ..models.parties import CONSULTANT_ROLES, OWNER_ROLES, RESPONDING_OWNER_ROLES
from .access import CERTIFICATE_STATES, FILE_TYPES, PHOTO_TYPES, VARIATION_STATES

# Codes after which the Employer side reads a submittal (approved, with or without comments).
OWNER_SUBMITTAL_CODES = ('A', 'B')

ATTENTION_DAYS = 60
PHOTOS_PER_PAGE = 24


def label(record, field):
    """The translated label of a selection value."""
    return dict(record._fields[field]._description_selection(record.env)).get(record[field], '') if record else ''


def day(env, value):
    return format_date(env, value) if value else ''


def moment(env, value):
    return format_datetime(env, value, dt_format='short') if value else ''


def money(env, value, currency):
    return format_amount(env, value or 0.0, currency)


def percent(value):
    return '%s%%' % round(value, 1)


# Count phrases in both languages (R40 browser check, 16 November 2026: "1 submittals", "1 طلبات اعتماد").
# Arabic follows the CLDR forms: one and two name the item without the digit (dual), 3-10 use the plural,
# 11-99 the singular accusative, 0 and 100+ the singular. jakh_core.plural chooses the form.
COUNT_FORMS = {
    'rfi': {'en': {'one': '{count} RFI', 'other': '{count} RFIs'},
            'ar': {'one': 'طلب استيضاح واحد', 'two': 'طلبا استيضاح', 'few': '{count} طلبات استيضاح',
                   'other': '{count} طلب استيضاح'}},
    'submittal': {'en': {'one': '{count} submittal', 'other': '{count} submittals'},
                  'ar': {'one': 'طلب اعتماد واحد', 'two': 'طلبا اعتماد', 'few': '{count} طلبات اعتماد',
                         'other': '{count} طلب اعتماد'}},
    'ncr': {'en': {'one': '{count} NCR to verify', 'other': '{count} NCRs to verify'},
            'ar': {'one': 'تقرير عدم مطابقة واحد للتحقق', 'two': 'تقريرا عدم مطابقة للتحقق',
                   'few': '{count} تقارير عدم مطابقة للتحقق', 'other': '{count} تقرير عدم مطابقة للتحقق'}},
    'inspection': {'en': {'one': '{count} inspection', 'other': '{count} inspections'},
                   'ar': {'one': 'فحص واحد', 'two': 'فحصان', 'few': '{count} فحوصات', 'many': '{count} فحصًا',
                          'other': '{count} فحص'}},
    'overdue': {'en': {'other': '{count} overdue'},
                'ar': {'one': 'بند واحد متأخر', 'two': 'بندان متأخران', 'few': '{count} بنود متأخرة',
                       'many': '{count} بندًا متأخرًا', 'other': '{count} بند متأخر'}},
    'days_late': {'en': {'one': '{count} day late', 'other': '{count} days late'},
                  'ar': {'one': 'متأخر يومًا واحدًا', 'two': 'متأخر يومين', 'few': 'متأخر {count} أيام',
                         'many': 'متأخر {count} يومًا', 'other': 'متأخر {count} يوم'}},
}


def count_text(env, kind, count):
    """Return a count phrase such as "2 RFIs" / "طلبا استيضاح" in the reader's language."""
    return count_phrase(env.lang, count, COUNT_FORMS[kind])


def court_summary(env, counts, kinds=('rfi', 'submittal', 'ncr')):
    """The parts of a "2 RFIs · 1 submittal · 1 NCR to verify" line, joined with " · " by the template."""
    return [count_text(env, kind, counts.get(kind, 0)) for kind in kinds]


def file_rows(attachments):
    return [{'id': attachment.id, 'name': attachment.name or '', 'url': '/my/jakh/files/%s' % attachment.id,
             'image': attachment.mimetype in PHOTO_TYPES}
            for attachment in attachments.sorted('id') if attachment.mimetype in FILE_TYPES]


# ---------------------------------------------------------------------- projects and tabs

def project_rows(env, members):
    rows = []
    for member in members.sorted(lambda row: (row.project_id.name or '', row.id)):
        project = member.project_id
        rows.append({'id': project.id, 'name': project.name or '', 'role': label(member, 'role'),
                     'party': member.party_id.partner_id.name or '', 'start': day(env, project.date_start),
                     'end': day(env, project.date)})
    return rows


def tabs(env, member, active):
    project = member.project_id
    base = '/my/jakh/projects/%s' % project.id
    items = [('overview', env._('Overview'), base, 'overview'), ('rfi', env._('RFIs'), base + '/rfis', 'rfi'),
             ('submittal', env._('Submittals'), base + '/submittals', 'submittal'),
             ('ncr', env._('NCRs'), base + '/ncrs', 'ncr'), ('photos', env._('Photos'), base + '/photos', 'photos')]
    return [{'key': key, 'label': text, 'url': url, 'active': key == active}
            for key, text, url, tool in items if member._jakh_can(tool)]


def header(env, member):
    project = member.project_id
    return {'project_id': project.id, 'project': project.name or '', 'role': label(member, 'role'),
            'party': member.party_id.partner_id.name or '', 'level': label(member, 'level')}


def contracts_of(member):
    """The contracts an owner-side member follows: the party's own, or the Employer's contracts on the project."""
    party = member.party_id
    Contract = member.env['jakh.project.contract'].sudo()
    if party.contract_id:
        return party.contract_id.sudo()
    employers = party.partner_id
    if party.role != 'employer':
        employers = member.env['jakh.project.party'].sudo().search([
            ('project_id', '=', party.project_id.id), ('role', '=', 'employer'), ('state', '=', 'active')]).partner_id
        employers |= party.project_id.partner_id.commercial_partner_id
    return Contract.search([('project_id', '=', party.project_id.id), ('partner_id', 'child_of', employers.ids),
                            ('state', 'in', ('active', 'closed'))])


# ---------------------------------------------------------------------- responses

def response_rows(env, responses, member):
    """Who answered what. Co-review comments and comments reach consultants only."""
    if member.role not in CONSULTANT_ROLES:
        responses = responses.filtered(lambda row: row.kind in ('decision', 'answer', 'review', 'verification'))
    rows = []
    for response in responses.sorted('id'):
        rows.append({'party': response.partner_id.name or '', 'contact': (response.member_id.partner_id or response.user_id.partner_id).name or '',
                     'kind': label(response, 'kind'), 'decision': label(response, 'decision'),
                     'code': response.review_code or '', 'comment': response.comment or '', 'date': moment(env, response.create_date),
                     'on_behalf': response.recorded_on_behalf, 'reference': response.source_reference or '',
                     'received': day(env, response.received_date),
                     'files': file_rows(response.attachment_ids | response.letter_id)})
    return rows


def receipt_rows(env, record):
    """Who first opened the item in the portal, and when: an audit fact, not a contractual delivery."""
    events = env['jakh.audit.event'].sudo().search([('operation', '=', 'portal.first_opened'), ('resource_model', '=', record._name),
                                                    ('resource_id', '=', record.id)], order='id')
    return [{'name': event.actor_id.name or '', 'date': moment(env, event.create_date)} for event in events]


# ---------------------------------------------------------------------- photos

def photo_rows(env, project, month=None, limit=8, offset=0):
    Diary = env['jakh.site.diary'].sudo()
    domain = [('project_id', '=', project.id), ('state', '=', 'approved'), ('share_with_client', '=', True)]
    diaries = Diary.search(domain, order='date desc, id desc')
    months = sorted({diary.date.strftime('%Y-%m') for diary in diaries}, reverse=True)
    if month:
        diaries = diaries.filtered(lambda diary: diary.date.strftime('%Y-%m') == month)
    rows = [{'id': photo.id, 'name': photo.name or '', 'date': day(env, diary.date), 'url': '/my/jakh/photo/%s' % photo.id}
            for diary in diaries for photo in diary.photo_ids.sorted('id') if photo.mimetype in PHOTO_TYPES]
    return rows[offset:offset + limit], len(rows), months


# ---------------------------------------------------------------------- owner: certificates and variations

def _certificate_state(env, certificate):
    """'Invoiced' only once the invoice is posted; a draft invoice is not yet issued to the client."""
    if certificate.state == 'invoiced' and certificate.invoice_id.state == 'posted':
        return env._('Invoice issued')
    return env._('Approved by the contractor')


def certificate_rows(env, member, certificates):
    amounts, can = member._jakh_amounts(), _can_respond(member)
    rows = []
    for certificate in certificates:
        response = certificate.client_response_ids[:1]
        row = {'id': certificate.id, 'name': certificate.name or '', 'date': day(env, certificate.date),
               'state': _certificate_state(env, certificate), 'response': label(response, 'decision'),
               'awaiting': can and not response}
        if amounts:
            row.update(period=money(env, certificate.period_gross, certificate.currency_id),
                       cumulative=money(env, certificate.cumulative_gross, certificate.currency_id))
        rows.append(row)
    return rows


def _can_respond(member):
    """Employer contacts answer certificates and variations only on figures they can see."""
    return member.role in RESPONDING_OWNER_ROLES and member._jakh_can('money', 'reviewer') and member._jakh_amounts()


def certificate_view(env, member, certificate):
    currency = certificate.currency_id
    figures = []
    if member._jakh_amounts():
        figures = [
            {'label': env._('Applied to date (contractor\'s statement)'), 'value': money(env, certificate.cumulative_gross, currency)},
            {'label': env._('Previously applied'), 'value': money(env, certificate.previous_gross, currency)},
            {'label': env._('This certificate'), 'value': money(env, certificate.period_gross, currency)},
            {'label': env._('Retention'), 'value': money(env, -certificate.retention_amount, currency)},
            {'label': env._('Advance recovery'), 'value': money(env, -certificate.recovery_amount, currency)},
            {'label': env._('Other deductions'), 'value': money(env, -certificate.other_deductions, currency)},
            {'label': env._('Net before tax'), 'value': money(env, certificate.net_before_tax, currency), 'strong': True},
        ]
    invoice = certificate.invoice_id
    invoice_row = None
    if (invoice and invoice.state == 'posted'
            and invoice.partner_id.commercial_partner_id == member.partner_id.commercial_partner_id):
        invoice_row = {'url': '/my/invoices/%s' % invoice.id, 'name': invoice.name or '', 'payment': label(invoice, 'payment_state')}
    return {'id': certificate.id, 'name': certificate.name or '', 'state': _certificate_state(env, certificate),
            'project': certificate.contract_id.project_id.name or '', 'project_id': certificate.contract_id.project_id.id,
            'date': day(env, certificate.date), 'figures': figures, 'invoice': invoice_row,
            'responses': response_rows(env, certificate.client_response_ids, member),
            'can_respond': _can_respond(member) and certificate.state in CERTIFICATE_STATES and not certificate.client_response_ids,
            'pdf_url': '/my/jakh/certificates/%s/pdf' % certificate.id if member._jakh_amounts() else ''}


def variation_rows(env, member, variations):
    amounts, can = member._jakh_amounts(), _can_respond(member)
    rows = []
    for variation in variations:
        response = variation.client_response_ids[:1]
        row = {'id': variation.id, 'name': variation.name or '', 'date': day(env, variation.date), 'state': _variation_state(env, variation),
               'response': label(response, 'decision'), 'awaiting': can and variation.state == 'priced' and not response}
        if amounts:
            row['amount'] = money(env, variation.amount, variation.currency_id)
        rows.append(row)
    return rows


def _variation_state(env, variation):
    return {'priced': env._('Priced, for your decision'), 'approved': env._('Approved by the contractor for certification'),
            'certified': env._('Fully certified')}.get(variation.state, label(variation, 'state'))


def variation_view(env, member, variation):
    view = {'id': variation.id, 'name': variation.name or '', 'state': _variation_state(env, variation),
            'project': variation.project_id.name or '', 'project_id': variation.project_id.id, 'date': day(env, variation.date),
            'description': variation.description or '', 'quantity': '%s %s' % (round(variation.quantity, 3), variation.uom_id.name or ''),
            'amount': money(env, variation.amount, variation.currency_id) if member._jakh_amounts() else '',
            'responses': response_rows(env, variation.client_response_ids, member),
            'can_respond': _can_respond(member) and variation.state == 'priced' and not variation.client_response_ids}
    return view


# ---------------------------------------------------------------------- owner: overview

def _contract_figures(env, member, contracts, certificates, currency):
    """Contract sum, applied, invoiced, paid, retention, advance: this project's links only."""
    Cash = env['jakh.contract.cash.document'].sudo()
    today = fields.Date.context_today(env.user)
    cash = Cash.search([('contract_id', 'in', contracts.ids), ('state', '=', 'invoiced')])
    latest = {}
    for certificate in certificates.sorted(lambda row: (row.approval_sequence, row.id)):
        latest[certificate.contract_id.id] = certificate
    invoices = (certificates.invoice_id | cash.invoice_id).filtered(lambda move: move.state == 'posted')
    # A posted credit note nets out its invoice (one level, as the construction reports do): a reversed
    # invoice is neither invoiced nor paid.
    moves = invoices | invoices.reversal_move_ids.filtered(lambda move: move.state == 'posted')
    invoiced = sum(moves.mapped('amount_total_signed'))
    outstanding = sum(moves.mapped('amount_residual_signed'))
    overdue = sum(move.amount_residual_signed for move in moves
                  if move.invoice_date_due and move.invoice_date_due < today and move.amount_residual_signed > 0)
    retention = sum(certificates.mapped('retention_amount'))

    def issued(kind):
        """Retention released and advance invoiced count once their invoice is posted and not reversed."""
        return sum(cash.filtered(lambda row: row.kind == kind and row.invoice_id.state == 'posted'
                                 and not row.invoice_id.reversal_move_ids.filtered(lambda move: move.state == 'posted'))
                   .mapped('amount'))
    released = issued('retention')
    advance = issued('advance')
    recovered = sum(certificates.mapped('recovery_amount'))
    show = lambda value: money(env, value, currency)
    return {
        'sum': [{'label': env._('Original contract sum (BOQ)'), 'value': show(sum(contracts.mapped('original_contract_value')))},
                {'label': env._('Sum with the variations the contractor approved for certification'),
                 'value': show(sum(contracts.mapped('current_contract_value')))}],
        'cash': [{'label': env._('Applied to date (contractor\'s statement)'), 'value': show(sum(row.cumulative_gross for row in latest.values()))},
                 {'label': env._('Invoiced'), 'value': show(invoiced)},
                 {'label': env._('Paid'), 'value': show(invoiced - outstanding)},
                 {'label': env._('Outstanding'), 'value': show(outstanding)},
                 {'label': env._('Overdue'), 'value': show(overdue), 'alert': overdue > 0}],
        'retention': [{'label': env._('Retention deducted'), 'value': show(retention)},
                      {'label': env._('Retention released'), 'value': show(released)},
                      {'label': env._('Retention held'), 'value': show(retention - released)}],
        'advance': [{'label': env._('Advance invoiced'), 'value': show(advance)},
                    {'label': env._('Advance recovered'), 'value': show(recovered)},
                    {'label': env._('Advance still to recover'), 'value': show(max(advance - recovered, 0))}],
        'overdue': overdue,
    }


def _guarantees(env, member, contracts, currency):
    today = fields.Date.context_today(env.user)
    Guarantee = env['jakh.bank.guarantee'].sudo()
    rows = []
    for guarantee in Guarantee.search([('contract_id', 'in', contracts.ids), ('direction', '=', 'issued'),
                                       ('state', 'in', ('active', 'claimed', 'expired', 'released'))], order='expiry_date'):
        soon = guarantee.state == 'active' and guarantee.expiry_date <= today + timedelta(days=ATTENTION_DAYS)
        rows.append({'name': guarantee.name or '', 'kind': label(guarantee, 'kind'), 'bank': guarantee.bank_id.name or '',
                     'amount': money(env, guarantee.amount, currency) if member._jakh_amounts() else '',
                     'expiry': day(env, guarantee.expiry_date), 'state': label(guarantee, 'state'), 'soon': soon})
    return rows


def progress(env, project, contracts):
    """Actual % from accepted progress (weighted by the contract BOQ value of each WBS line) and
    planned % from the programme dates. Percentages and dates only."""
    today = fields.Date.context_today(env.user)
    accepted = env['jakh.project.schedule.progress'].sudo().search([('project_id', '=', project.id), ('state', '=', 'accepted')],
                                                                  order='as_of_date desc, id desc')
    latest = {}
    for row in accepted:
        latest.setdefault(row.wbs_id.id, row)
    weights = {}
    for line in contracts.line_ids:
        weights[line.wbs_id.id] = weights.get(line.wbs_id.id, 0.0) + line.quantity * line.unit_price
    result = {}
    if latest:
        # Every WBS line of the contract counts: one without accepted progress is 0 %, not left out.
        total = sum(weights.values()) or 0.0
        if total:
            actual = sum(row.progress_percent * weights.get(wbs, 0.0) for wbs, row in latest.items()) / total
        else:
            actual = sum(row.progress_percent for row in latest.values()) / len(latest)
        finishes = [row.forecast_finish for row in latest.values() if row.forecast_finish]
        result.update(actual=percent(actual), actual_value=round(actual, 1), as_of=day(env, max(row.as_of_date for row in latest.values())),
                      forecast=day(env, max(finishes)) if finishes else '')
    activities = env['jakh.schedule.activity'].sudo().search([('project_id', '=', project.id), ('milestone', '=', False),
                                                              ('planned_start', '!=', False), ('planned_finish', '!=', False)])
    duration = sum(max((row.planned_finish - row.planned_start).days + 1, 1) for row in activities)
    if duration:
        planned = sum(planned_fraction(row.planned_start, row.planned_finish, today) * max((row.planned_finish - row.planned_start).days + 1, 1)
                      for row in activities) / duration * 100
        programme = sum(min(row.percent_complete, 100) * max((row.planned_finish - row.planned_start).days + 1, 1)
                        for row in activities) / duration
        result.update(planned=percent(planned), planned_value=round(planned, 1), programme=percent(programme))
    return result


def milestones(env, project, limit=15):
    rows = []
    for activity in env['jakh.schedule.activity'].sudo().search(
            [('project_id', '=', project.id), '|', ('milestone', '=', True), ('critical', '=', True)],
            order='planned_finish, finish, code', limit=limit):
        late = max(activity.finish_variance, 0) if activity.status != 'complete' else 0
        rows.append({'code': activity.code or '', 'name': activity.name or '', 'milestone': activity.milestone,
                     'critical': activity.critical, 'planned': day(env, activity.planned_finish),
                     'forecast': day(env, activity.actual_finish or activity.finish), 'status': label(activity, 'status'),
                     'late': late, 'late_text': count_text(env, 'days_late', late)})
    return rows


def change_rows(env, member):
    """Shared change events of the contracts the member follows: what happened and the time asked,
    with the contractor's register status. The status is the contractor's own record, never
    presented as the Employer's approval or as a notice to them. An event without a contract shows
    only to members who follow every contract of the project."""
    project = member.project_id
    contracts = contracts_of(member)
    every = env['jakh.project.contract'].sudo().search([('project_id', '=', project.id), ('state', 'in', ('active', 'closed'))])
    domain = [('project_id', '=', project.id), ('share_with_parties', '=', True)]
    if every - contracts:
        domain.append(('contract_id', 'in', contracts.ids))
    else:
        domain += ['|', ('contract_id', '=', False), ('contract_id', 'in', contracts.ids)]
    rows = []
    for event in env['jakh.change.event'].sudo().search(domain, order='date desc, id desc', limit=30):
        rows.append({'name': event.name or '', 'title': event.title or '', 'date': day(env, event.date),
                     'origin': label(event, 'origin'), 'basis': label(event, 'basis'), 'reference': event.reference or '',
                     'time_asked': event.time_requested_days or 0, 'status': label(event, 'state')})
    return rows


def owner_overview(env, member):
    project = member.project_id
    currency = project.company_id.currency_id
    contracts = contracts_of(member)
    Certificate, Variation = env['jakh.payment.certificate'].sudo(), env['jakh.project.variation'].sudo()
    certificates = Certificate.search([('contract_id', 'in', contracts.ids), ('state', 'in', CERTIFICATE_STATES)],
                                      order='date desc, id desc')
    variations = Variation.search([('project_id', '=', project.id), ('variation_type', '=', 'owner'),
                                   ('state', 'in', VARIATION_STATES), ('contract_id', 'in', contracts.ids)],
                                  order='date desc, id desc')
    amounts = member._jakh_amounts()
    figures = _contract_figures(env, member, contracts, certificates, currency) if amounts and contracts else None
    guarantees = _guarantees(env, member, contracts, currency)
    changes = change_rows(env, member)
    attention = []
    for row in certificate_rows(env, member, certificates):
        if row['awaiting']:
            attention.append({'text': env._('%s waits for your acknowledgement', row['name']), 'url': '/my/jakh/certificates/%s' % row['id']})
    for row in variation_rows(env, member, variations):
        if row['awaiting']:
            attention.append({'text': env._('%s waits for your decision', row['name']), 'url': '/my/jakh/variations/%s' % row['id']})
    if figures and figures['overdue'] > 0:
        attention.append({'text': env._('Overdue invoices: %s', money(env, figures['overdue'], currency)), 'url': '/my/invoices'})
    for row in guarantees:
        if row['soon']:
            attention.append({'text': env._('Guarantee %(name)s expires on %(date)s', name=row['name'], date=row['expiry']), 'url': ''})
    late = _late_with_engineer(env, project)
    if late:
        attention.append({'text': env._('Overdue with the Engineer: %s', late), 'url': '/my/jakh/projects/%s/rfis' % project.id})
    photos, total, _months = photo_rows(env, project, limit=8)
    return {'header': header(env, member), 'tabs': tabs(env, member, 'overview'), 'owner': True, 'amounts': amounts,
            'figures': figures, 'guarantees': guarantees, 'progress': progress(env, project, contracts),
            'milestones': milestones(env, project), 'changes': changes, 'attention': attention,
            'certificates': certificate_rows(env, member, certificates), 'variations': variation_rows(env, member, variations),
            'photos': photos, 'photo_total': total}


def _late_with_engineer(env, project):
    today = fields.Date.context_today(env.user)
    domain = [('project_id', '=', project.id), ('court', '=', 'engineer'), ('due_date', '<', today)]
    return env['jakh.rfi'].sudo().search_count(domain) + env['jakh.submittal'].sudo().search_count(domain)


def consultant_overview(env, member):
    project = member.project_id
    court = court_rows(env, member)
    photos, total, _months = photo_rows(env, project, limit=8)
    counts = {'rfi': 0, 'submittal': 0, 'ncr': 0, 'inspection': 0}
    for row in court:
        counts[row['type']] += 1
    late = len([row for row in court if row['days_late']])
    return {'header': header(env, member), 'tabs': tabs(env, member, 'overview'), 'owner': False,
            'court': court, 'counts': counts, 'summary': court_summary(env, counts),
            'late': late, 'late_text': count_text(env, 'overdue', late),
            'progress': progress(env, project, env['jakh.project.contract'].sudo().search([('project_id', '=', project.id)])),
            'milestones': milestones(env, project), 'changes': change_rows(env, member) if member._jakh_can('changes') else [],
            'photos': photos, 'photo_total': total}


# ---------------------------------------------------------------------- consultant registers

def _item_base(env, item):
    today = fields.Date.context_today(env.user)
    late = max((today - item.due_date).days if item.due_date and item.court == 'engineer' else 0, 0)
    return {'id': item.id, 'name': item.name or '', 'subject': item.subject or '', 'state': label(item, 'state'),
            'court': label(item, 'court'), 'court_key': item.court, 'due': day(env, item.due_date), 'days_late': late,
            'days_late_text': count_text(env, 'days_late', late),
            'discipline': item.discipline_id.name or '', 'submitted': day(env, item.submitted_at and item.submitted_at.date())}


def rfi_rows(env, rfis):
    return [{**_item_base(env, rfi), 'url': '/my/jakh/rfis/%s' % rfi.id, 'required_by': day(env, rfi.required_by)} for rfi in rfis]


def rfi_view(env, member, rfi):
    answering = member._jakh_can('rfi', 'reviewer') and member.role in CONSULTANT_ROLES
    return {**_item_base(env, rfi), 'header': header(env, member), 'tabs': tabs(env, member, 'rfi'),
            'question': rfi.question or '', 'proposal': rfi.proposed_solution or '', 'reference': rfi.spec_section or '',
            'required_by': day(env, rfi.required_by), 'cost_impact': label(rfi, 'cost_impact'), 'time_impact': label(rfi, 'time_impact'),
            'answer': rfi.answer or '', 'answered_at': moment(env, rfi.answered_at), 'files': file_rows(rfi.attachment_ids),
            'receipts': receipt_rows(env, rfi),
            'responses': response_rows(env, rfi.response_ids, member),
            'can_answer': answering and member.role == 'engineer' and rfi.state == 'submitted'
                          and not rfi.response_ids.filtered(lambda row: row.kind == 'answer'),
            'can_comment': answering and rfi.state in ('submitted', 'answered')}


def record_files(env, record):
    """The files of a controlled record (a document revision, an NCR), without those posted in its
    internal chatter: a colleague's markup or note sent with a chatter message is not the document."""
    Attachment = env['ir.attachment'].sudo()
    files = Attachment.search([('res_model', '=', record._name), ('res_id', '=', record.id)])
    chatter = env['mail.message'].sudo().search([('model', '=', record._name), ('res_id', '=', record.id),
                                                 ('attachment_ids', '!=', False)]).attachment_ids
    return files - chatter


def revision_files(env, revision):
    return record_files(env, revision)


def ncr_files(env, case):
    """The evidence the Engineer verifies: before and after photos and the case's own files."""
    photos = (case.photo_before_ids | case.photo_after_ids).filtered(
        lambda attachment: attachment.res_model == case._name and attachment.res_id == case.id)
    return photos | record_files(env, case)


def submittal_rows(env, submittals):
    return [{**_item_base(env, row), 'url': '/my/jakh/submittals/%s' % row.id, 'code': row.review_code or '',
             'document': row.document_id.display_name or '', 'revision': row.revision or ''} for row in submittals]


def submittal_view(env, member, submittal):
    reviewing = member._jakh_can('submittal', 'reviewer') and member.role in CONSULTANT_ROLES
    codes = dict(submittal._fields['review_code']._description_selection(submittal.env))
    return {**_item_base(env, submittal), 'header': header(env, member), 'tabs': tabs(env, member, 'submittal'),
            'document': submittal.document_id.display_name or '', 'revision': submittal.revision or '',
            'document_kind': label(submittal, 'document_kind'), 'description': submittal.description or '',
            'code': submittal.review_code or '', 'code_label': codes.get(submittal.review_code, ''),
            'previous': submittal.previous_id.name or '', 'files': file_rows(revision_files(env, submittal.document_revision_id)),
            'receipts': receipt_rows(env, submittal),
            'responses': response_rows(env, submittal.response_ids, member),
            'codes': [{'key': key, 'label': text} for key, text in codes.items()],
            'can_review': reviewing and member.role == 'engineer' and submittal.state == 'submitted'
                          and not submittal.response_ids.filtered(lambda row: row.kind == 'review'),
            'can_comment': reviewing and submittal.state in ('submitted', 'reviewed')}


def ncr_rows(env, cases):
    rows = []
    for case in cases:
        rows.append({'id': case.id, 'name': case.name or '', 'severity': label(case, 'severity'), 'state': label(case, 'state'),
                     'court': label(case, 'engineer_court'), 'court_key': case._jakh_court(), 'due': day(env, case._jakh_due()),
                     'url': '/my/jakh/ncrs/%s' % case.id})
    return rows


def ncr_view(env, member, case):
    verifying = member._jakh_can('ncr', 'reviewer') and member.role in CONSULTANT_ROLES
    return {'id': case.id, 'name': case.name or '', 'header': header(env, member), 'tabs': tabs(env, member, 'ncr'),
            'severity': label(case, 'severity'), 'state': label(case, 'state'), 'court': label(case, 'engineer_court'),
            'due': day(env, case._jakh_due()), 'location': case.location_id.name or '',
            'description': html2plaintext(case.description or ''), 'resolution': html2plaintext(case.resolution or ''),
            'files': file_rows(ncr_files(env, case)),
            'receipts': receipt_rows(env, case),
            'responses': response_rows(env, case.response_ids, member),
            'can_verify': verifying and member.role == 'engineer' and case._jakh_court() == 'engineer',
            'can_comment': verifying and case.state not in ('closed', 'cancelled')}


def visible_items(env, member, model):
    """The register rows a member may see: shared states, own disciplines for sub-consultants."""
    Model = env[model].sudo()
    if model == 'jakh.assurance.case':
        return Model.search([('project_id', '=', member.project_id.id), ('kind', '=', 'ncr'), ('share_with_parties', '=', True),
                             ('state', 'in', ('submitted', 'in_progress', 'resolved', 'closed'))], order='id desc')
    domain = [('project_id', '=', member.project_id.id), ('state', 'not in', ('draft', 'void'))]
    if member.role == 'sub_consultant':
        domain.append(('discipline_id', 'in', member.discipline_ids.ids))
    if model == 'jakh.submittal' and member.role in OWNER_ROLES:
        domain += [('review_code', 'in', OWNER_SUBMITTAL_CODES), ('state', 'in', ('reviewed', 'closed'))]
    return Model.search(domain, order='id desc')


def court_rows(env, member):
    """Items waiting for the Engineer on this member's project, soonest due first."""
    rows = []
    if member.role not in CONSULTANT_ROLES or not member._jakh_can('court'):
        return rows
    for kind, model, label_text in (('rfi', 'jakh.rfi', env._('RFI')), ('submittal', 'jakh.submittal', env._('Submittal'))):
        for item in visible_items(env, member, model).filtered(lambda row: row.court == 'engineer'):
            base = _item_base(env, item)
            rows.append({**base, 'type': kind, 'type_label': label_text, 'project': member.project_id.name or '',
                         'project_id': member.project_id.id,
                         'url': '/my/jakh/%ss/%s' % (kind, item.id), 'sort': item.due_date or date.max})
    if member.role == 'engineer':
        for case in visible_items(env, member, 'jakh.assurance.case').filtered(lambda row: row._jakh_court() == 'engineer'):
            due = case._jakh_due()
            today = fields.Date.context_today(env.user)
            rows.append({'id': case.id, 'name': case.name or '', 'subject': env._('Verify the correction'), 'type': 'ncr',
                         'type_label': env._('NCR'), 'project': member.project_id.name or '', 'project_id': member.project_id.id,
                         'due': day(env, due),
                         'days_late': max((today - due).days, 0) if due else 0, 'url': '/my/jakh/ncrs/%s' % case.id,
                         'sort': due or date.max, 'state': label(case, 'state'), 'court': label(case, 'engineer_court'),
                         'court_key': 'engineer', 'discipline': '', 'submitted': ''})
    if member._jakh_can('inspection'):
        inspections = env['jakh.assurance.case'].sudo().search([
            ('portal_inspection_party_id', '=', member.party_id.id), ('project_id', '=', member.project_id.id),
            ('portal_inspection_requested_at', '!=', False), ('state', 'in', ('in_progress', 'resolved'))])
        for case in inspections.filtered(lambda row: not row.portal_inspection_response_id):
            due = case.due_date
            today = fields.Date.context_today(env.user)
            rows.append({'id': case.id, 'name': case.name, 'subject': env._('Review receipt or installation'),
                         'type': 'inspection', 'type_label': env._('Inspection'), 'project': member.project_id.name,
                         'project_id': member.project_id.id, 'due': day(env, due),
                         'days_late': max((today - due).days, 0) if due else 0,
                         'url': '/my/jakh/inspections/%s' % case.id, 'sort': due or date.max,
                         'state': label(case, 'state'), 'court': env._('Engineer'), 'court_key': 'engineer',
                         'discipline': '', 'submitted': moment(env, case.portal_inspection_requested_at)})
    rows.sort(key=lambda row: (row['sort'], row['name']))
    for row in rows:
        row.pop('sort')
    return rows
