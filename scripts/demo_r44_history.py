"""History on the demonstration's documents (release R44, 18 November 2026).

The owner: "this approval is showing in my approvals, yet i don't see any history on the log on who created it,
when it was created, or there any internal notes for it". The demonstration was seeded with tracking switched
off (scripts/seed_construction_demo.CONTEXT before R44), so its documents have no creation or status history.

This phase, as the platform owner (never superuser), in the sales-demo company only, offline and with no mail
and no notification:

1. Rebuilds the missing history from stored facts only (jakh_core/chatter_history.py): a creation entry by the
   record's creator at its creation time; status entries from the immutable business events, the documents'
   own "<status>_by / <status>_at" fields and the approval requests' submissions, each with its real person and
   time; where a status has no evidence of who set it or when, "Status at demo setup: <status>" by the platform
   owner at the demonstration's setup time. Nobody is ever named for something the facts do not show, and no
   approval decision is written (the approval engine already wrote those it recorded).
2. Writes a few fictional internal notes on the documents waiting in My Approvals and on two open RFIs, each by
   the named colleague (staff.<designation>) who plausibly wrote it, consistent with the record.

Documents: every JAKH document of chatter_history.HISTORY_MODELS and the native documents of the purchasing,
sales, stores, maintenance and expense flows (NATIVE_DOCUMENTS). Accounting entries are never touched (their
rows are compared before and after). Default rolls back. Recorded in KEY; a replay finds it and changes nothing.
verify() is read-only: every document in My Approvals has a creation entry and a status entry with its author
and time; every entry the phase wrote matches the stored facts (no approval the facts do not show); no message
was mailed or notified; a replay changes nothing.
"""
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
from odoo.addons.jakh_core import chatter_history as history
from odoo.addons.jakh_core.models.approvals import _models_with_approval

KEY = 'jakh.sales_demo.r44_history.v1'
STAGE = 'history'
NATIVE_DOCUMENTS = ('purchase.order', 'purchase.requisition', 'sale.order', 'stock.picking', 'stock.picking.batch',
                    'maintenance.request', 'fleet.vehicle.log.services', 'hr.expense')
SETUP = 'Status at demo setup: %s'
STAFF = 'staff.'


def day(value):
    return '%d %s' % (value.day, value.strftime('%b')) if value else ''


# (model, domain, designation of the colleague who writes it, body, at most this many records): fictional internal
# notes, consistent with each record, on the documents waiting in My Approvals and on open RFIs.
NOTES = (
    ('jakh.subcontract.service.entry', [('state', '=', 'submitted')], 'quantity_surveyor',
     lambda row: 'Measured with the site engineer on %s; quantities match the inspection sheet.' % day(row.service_date), None),
    ('jakh.project.variation', [('state', '=', 'priced')], 'commercial_manager',
     lambda row: "Pricing checked against the contract rates; the client's instruction is recorded. Ready for approval.", None),
    ('jakh.project.budget.revision', [('state', '=', 'submitted')], 'project_manager',
     lambda row: 'Needed for the additional site entrance; please decide before the next monthly cost report.'
     if 'entrance' in (row.reason or '').lower() else 'Please decide before the next monthly cost report.', None),
    ('jakh.payment.certificate', [('state', '=', 'submitted')], 'quantity_surveyor',
     lambda row: "Quantities agreed with the client's quantity surveyor at the monthly measurement; ready for review.", None),
    ('jakh.estimate', [('state', '=', 'review')], 'estimator',
     lambda row: "Rates checked against the latest supplier quotations; ready for the Construction Director's review.", None),
    # Not its due date: the demonstration calendar moves open RFIs' due dates every week.
    ('jakh.rfi', [('state', '=', 'submitted')], 'technical_engineer',
     lambda row: "The answer is needed to keep the work on programme; I will follow it up at the next coordination meeting.", 2),
)


def documents(env, company):
    """({model: records of the sales-demo company}, {model: records skipped}) for every document model with a chatter
    and a stored status: the records the platform owner may post on (write access, as the chatter requires); the
    others are skipped and counted, never written with more rights."""
    found, skipped = {}, {}
    for name in tuple(history.HISTORY_MODELS) + NATIVE_DOCUMENTS:
        if name not in env:
            continue
        Model = env[name].with_context(active_test=False)
        state, company_field = Model._fields.get('state'), Model._fields.get('company_id')
        if ('message_ids' not in Model._fields or not (state and state.store and state.type == 'selection')
                or not (company_field and company_field.store) or not Model.has_access('read')):
            continue
        records = Model.search([('company_id', '=', company.id)], order='id')
        operation = getattr(Model, '_mail_post_access', 'write')
        writable = records.filtered(lambda record: record.has_access(operation))
        if writable:
            found[name] = writable
        if len(writable) != len(records):
            skipped[name] = len(records) - len(writable)
    return found, skipped


def waiting(env, company):
    """The documents waiting in My Approvals: every approval-bound document in a waiting status, and every document
    with a pending approval request, of the sales-demo company."""
    found = {}
    for name in _models_with_approval(env):
        Model = env[name].with_context(active_test=False)
        domain = [('state', 'in', list(Model._jakh_approval['waiting']))]
        if 'company_id' in Model._fields:
            domain.append(('company_id', '=', company.id))
        for record in Model.search(domain):
            found[(name, record.id)] = record
    # Pending requests are the engine's records; only which document they route is used.
    for request in env['jakh.approval.request'].sudo().search([('state', '=', 'pending'), ('company_id', '=', company.id)]):
        record = env[request.res_model].browse(request.res_id).exists()
        if record:
            found[(record._name, record.id)] = record
    return found


def colleague(env, designation):
    return env['res.users'].sudo().search([('login', '=', STAFF + designation), ('share', '=', False)], limit=1)


def planned_notes(env, company):
    """[(record, colleague, body)] of the fictional notes still to write (a note already written is not repeated)."""
    out = []
    for model, domain, designation, body, limit in NOTES:
        if model not in env:
            continue
        author = colleague(env, designation)
        if not author:
            continue
        Model = env[model].with_context(active_test=False)
        records = Model.search(domain + ([('company_id', '=', company.id)] if 'company_id' in Model._fields else []),
                               order='id', limit=limit)
        for record in records:
            text = body(record)
            written = env['mail.message'].sudo().search_count([
                ('model', '=', model), ('res_id', '=', record.id), ('author_id', '=', author.partner_id.id),
                ('message_type', '=', 'comment')])
            if not written:
                out.append((record, author, text))
    return out


def setup_body(record, label):
    return SETUP % label


def last_message_id(env):
    env.flush_all()
    env.cr.execute(SQL('SELECT coalesce(max(id), 0) FROM mail_message'))
    return env.cr.fetchone()[0]


def counts(env):
    """Rows that would show a message was mailed, notified or followed."""
    env.flush_all()
    out = {}
    for table in ('mail_mail', 'mail_notification', 'mail_followers'):
        env.cr.execute(SQL('SELECT count(*) FROM %s', SQL.identifier(table)))
        out[table] = env.cr.fetchone()[0]
    return out


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    quiet_before = counts(env)
    first = last_message_id(env)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        backfilled = {}
        docs, skipped = documents(env, company)
        for name, records in docs.items():
            planned = history.plan(records)
            written = history.apply(records, planned, env.user, setup_body)
            if any(written.values()):
                backfilled[name] = dict(written, records=len(planned))
        notes = []
        for record, author, text in planned_notes(env, company):
            # A fictional colleague's internal note: an author is named, nothing is sent.
            record.message_post(body=text, author_id=author.partner_id.id, message_type='comment',
                                subtype_xmlid='mail.mt_note', is_internal=True)
            notes.append({'model': record._name, 'id': record.id, 'author': author.login, 'body': text})
        last = last_message_id(env)
        if financial_baseline(env) != before:
            raise UserError('History: accounting or project-control facts changed; the transaction is refused.')
        if counts(env) != quiet_before:
            raise UserError('History: a message was mailed, notified or followed; the transaction is refused.')
        totals = {kind: sum(row[kind] for row in backfilled.values()) for kind in ('created', 'statuses', 'setup')}
        result = {'stage': STAGE, 'company': company.name, 'messages': {'first': first + 1, 'last': last},
                  'documents': backfilled, 'not_writable_by_platform_owner': skipped, 'creation_entries': totals['created'], 'status_entries': totals['statuses'],
                  'setup_entries': totals['setup'], 'notes': notes, 'waiting_in_my_approvals': len(waiting(env, company)),
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False,
                  'notifications_sent': 0}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def text(message):
    return history.plain(message.body)


def same_time(left, right):
    return bool(left and right) and abs((left - right).total_seconds()) < 1


def check_written(env, result):
    """Every message the phase wrote, against the stored facts: {kind: count} and the mismatches."""
    first, last = result['messages']['first'], result['messages']['last']
    messages = env['mail.message'].sudo().search([('id', '>=', first), ('id', '<=', last)], order='id')
    owner = env.user.partner_id
    notes = {(row['model'], row['id'], row['body']): row['author'] for row in result['notes']}
    kinds = {'created': 0, 'statuses': 0, 'setup': 0, 'notes': 0}
    mismatches, unsupported_decisions = [], []
    expected = {}
    for message in messages:
        record = env[message.model].browse(message.res_id).exists() if message.model in env else None
        if not record:
            mismatches.append((message.id, 'no document'))
            continue
        body = text(message)
        if message.message_type == 'comment':
            author = notes.get((record._name, record.id, body))
            if author and message.author_id == colleague(env, author[len(STAFF):]).partner_id:
                kinds['notes'] += 1
            else:
                mismatches.append((message.id, 'note'))
        elif message.message_type == 'tracking':
            key = (record._name, record.id)
            if key not in expected:
                facts = history.evidence(record)[record.id]
                expected[key] = history.status_entries(record, facts)
            match = [row for row in expected[key] if row[1].partner_id == message.author_id and same_time(row[0], message.date)
                     and history.status_text_matches(record, row[1], row[2], row[3], body)]
            if not match:
                mismatches.append((message.id, 'status'))
                continue
            kinds['statuses'] += 1
            # An approval or rejection on a document the engine routed must be one of its recorded decisions.
            new = match[0][3]
            requests = env['jakh.approval.request'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id)])
            if requests and new in ('approved', 'rejected') and not requests.decision_ids.filtered(
                    lambda row: row.decision == new and row.user_id.partner_id == message.author_id):
                unsupported_decisions.append(message.id)
        elif body.startswith(SETUP % '') and message.author_id == owner:
            kinds['setup'] += 1
        elif (message.author_id == record.create_uid.partner_id and same_time(message.date, record.create_date)
              and body in history.creation_texts(record, set(history.LANGUAGES) | {record.create_uid.lang})):
            kinds['created'] += 1
        else:
            mismatches.append((message.id, 'unknown'))
    mailed = env['mail.mail'].sudo().search_count([('mail_message_id', 'in', messages.ids)])
    notified = env['mail.notification'].sudo().search_count([('mail_message_id', 'in', messages.ids)])
    return kinds, mismatches, unsupported_decisions, mailed, notified


def verify(env):
    """Read-only: every document in My Approvals has a creation entry and a status entry with its author and time;
    every message the phase wrote matches the stored facts and no approval is written that the approval decisions
    do not show; nothing was mailed or notified; a replay changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if not prior:
        raise UserError('History: the phase has not been applied; verification never applies it.')
    result = json.loads(prior)
    company = env['res.company'].browse(manifest['company_id'])
    pending = waiting(env, company)
    lacking = []
    for (name, _id), record in sorted(pending.items()):
        own = history.messages_by_record(record)[record.id]
        status = history.state_tracking(record, own) + [message for message in own if text(message).startswith(SETUP % '')]
        if not history.has_creation_entry(record, own) or not all(message.author_id and message.date for message in status) or not status:
            lacking.append('%s/%s' % (name, record.id))
    if lacking:
        raise UserError('History: documents in My Approvals without a creation and a status entry: %s' % ', '.join(lacking))
    kinds, mismatches, unsupported, mailed, notified = check_written(env, result)
    if mismatches:
        raise UserError('History: entries that do not match the stored facts: %s' % mismatches[:20])
    if unsupported:
        raise UserError('History: approvals or rejections the approval decisions do not show: %s' % unsupported[:20])
    if mailed or notified:
        raise UserError('History: %d messages were mailed and %d notified.' % (mailed, notified))
    if (kinds['created'], kinds['statuses'], kinds['setup'], kinds['notes']) != (
            result['creation_entries'], result['status_entries'], result['setup_entries'], len(result['notes'])):
        raise UserError('History: the written entries differ from the recorded counts: %s' % kinds)
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('History: the replay must change nothing.')
    return {'stage': STAGE + '-verification', 'waiting_in_my_approvals': len(pending), 'with_creation_and_status': len(pending),
            'entries_checked': kinds, 'entries_not_in_stored_facts': 0, 'decisions_not_in_stored_facts': 0,
            'mailed': 0, 'notified': 0, 'read_only_transaction': True, 'new_rows_created': 0}
