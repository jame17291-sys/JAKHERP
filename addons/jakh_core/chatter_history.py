"""Document history in the chatter, from stored facts only (release R44, 18 November 2026).

The owner opened a subcontract work entry waiting in My Approvals and found no history: who created it, when, or
any note ("No messages yet."). Every JAKH document a person approves or edits keeps its history in the chatter:
the engine writes a creation entry and tracks the status (``HISTORY_MODELS``, checked by the native tests and the
R44 acceptance). Documents created with tracking switched off (the demonstration seeds before R44) have none.

These helpers rebuild that history from what the database already records, never from guesses:

- a creation entry, authored by the record's creator (``create_uid``) at its creation time (``create_date``);
- status entries from stored evidence, each with its real person and time: the immutable business events
  (``jakh.audit.event`` operations ending in a status), the document's own "<status>_by / <status>_at" fields
  (approved_by / approved_at, submitted_by / submitted_at ...) and the submissions of approval requests;
- where a status exists without evidence of who set it or when, one setup entry by the caller (for the
  demonstration: "Status at demo setup: Submitted", authored by the platform owner) instead of a guessed person.

A record that already has a creation entry keeps it; a record with any status tracking keeps its status history
as it is. Entries go through the chatter's own API (``message_post`` with its author and date), as internal
notes: the caller decides about notifications (the demonstration phase sends none).
"""
from lxml import html as lxml_html

# Every JAKH document a person approves or edits through a workflow status (product sweep, 18 November 2026): each
# has a chatter, a creation entry and its status tracked. tests/test_chatter_history and the R44 acceptance check it.
# R45 adds deductions from salary, vehicle accidents and fines (jakh_resources); its release rewrites R44's list.
# Payroll periods (live R47 code) joined on 2 December 2026, with their chatter and tracked status; final settlements
# and payroll provisions (HR Phase 1) on 19 December 2026; document renewals (HR-10) and midday break flags (HR-12) on 20 December 2026.
HISTORY_MODELS = (
    'jakh.assurance.case', 'jakh.bank.guarantee', 'jakh.boq.import.batch', 'jakh.boq.location.budget',
    'jakh.cashflow.policy', 'jakh.change.event', 'jakh.claim', 'jakh.contract.boq.revision', 'jakh.contract.cash.document',
    'jakh.cost.allocation', 'jakh.cost.snapshot', 'jakh.curing', 'jakh.document.renewal', 'jakh.document.revision',
    'jakh.employee.recharge', 'jakh.employee.review', 'jakh.equipment.rate',
    'jakh.equipment.request', 'jakh.equipment.transfer', 'jakh.estimate',
    'jakh.fabrication.adjustment', 'jakh.fabrication.concession', 'jakh.fabrication.custody', 'jakh.fabrication.cutting', 'jakh.fabrication.loss',
    'jakh.fabrication.notice', 'jakh.fabrication.relabel', 'jakh.fabrication.release',
    'jakh.fabrication.replacement', 'jakh.fabrication.reversal', 'jakh.fabrication.rework',
    'jakh.fabrication.scrap', 'jakh.fabrication.tool', 'jakh.fabrication.tool.service', 'jakh.fabrication.transfer', 'jakh.fabrication.waste',
    'jakh.final.settlement', 'jakh.fixed.asset', 'jakh.fleet.accident',
    'jakh.fleet.fine', 'jakh.health.insurance', 'jakh.hire.order', 'jakh.integration.binding',
    'jakh.landed.cost', 'jakh.material.batch.release', 'jakh.material.installation', 'jakh.material.plan',
    'jakh.material.request', 'jakh.material.request.batch', 'jakh.material.return', 'jakh.midday.flag', 'jakh.mobilisation.plan',
    'jakh.payment.certificate', 'jakh.payroll', 'jakh.payroll.provision', 'jakh.plant.fuel.issue', 'jakh.production.readiness', 'jakh.project.actual.feed',
    'jakh.project.budget.revision', 'jakh.project.cash.forecast', 'jakh.project.contract', 'jakh.project.final.account',
    'jakh.project.forecast', 'jakh.project.party', 'jakh.project.schedule.progress', 'jakh.project.stock.release', 'jakh.project.threshold.alert',
    'jakh.project.threshold.policy', 'jakh.project.variation', 'jakh.purchase.request',
    'jakh.quality.check', 'jakh.quality.recovery', 'jakh.quality.rejection', 'jakh.resource.assignment',
    'jakh.returnable.writedown', 'jakh.returnable.writeoff', 'jakh.rfi', 'jakh.schedule.import', 'jakh.site.diary',
    'jakh.site.receipt', 'jakh.steel.certificate', 'jakh.steel.list', 'jakh.steel.load', 'jakh.subcontract.amendment', 'jakh.subcontract.application', 'jakh.subcontract.cash.document',
    'jakh.subcontract.finance.agreement', 'jakh.subcontract.payment.certificate', 'jakh.subcontract.service.entry',
    'jakh.subcontract.service.reversal', 'jakh.submittal', 'jakh.supplier.submission', 'jakh.training.assignment',
    'jakh.wbs', 'jakh.website.enquiry', 'jakh.wip.policy',
)
# JAKH models with a status that are not documents a person approves or edits there, and why.
NOT_DOCUMENTS = {
    'jakh.ai.review': 'an assistant job the system runs and records itself',
    'jakh.approval.request': "the approval engine's route; its decisions are written on the document",
    'jakh.contract.line.milestone': 'a line of a contract, its status follows measurements and certificates',
    'jakh.cost.snapshot.line': 'a line of a cost snapshot', 'jakh.cost.snapshot.type': 'a setting',
    'jakh.data.import.job': 'an import run with its own log', 'jakh.implementation.import': 'an import run with its own log',
    'jakh.earned.value': 'a computed report row', 'jakh.integration.event': 'an inbound message from another system',
    'jakh.mcp.grant': 'an assistant connection with its own audit events',
    'jakh.meeting.recording.notice': 'a single setting; every approved version is kept with who approved it and when',
    'jakh.mobilisation.task': 'a line of a mobilisation plan', 'jakh.project.party.member': 'a membership of a project party',
    'jakh.report.delivery': 'a scheduled report run', 'jakh.report.schedule': 'a report schedule',
    'jakh.resource.charge': 'a charge the system computes from bookings', 'jakh.supplier.remittance': 'a payment advice the system publishes',
    'jakh.tender.clarification': 'a question whose status follows its answer',
}
# Methods that move a document through its workflow: a model with a status and one of them is a document.
WORKFLOW_ACTIONS = ('action_submit', 'action_approve', 'action_reject', 'action_cancel', 'action_accept', 'action_release',
                    'action_close', 'action_post', 'action_confirm', 'action_issue', 'action_complete', 'action_price',
                    'action_review_approve', 'action_start')
LANGUAGES = ('en_US', 'ar_001')
# "<status>_by" / "<status>_at" pairs whose names differ from the status they record. Checked in the code: a service
# entry's acceptance is its approval (execution_controls.SubcontractServiceEntry.action_approve).
EXTRA_PAIRS = {'jakh.subcontract.service.entry': (('accepted_by', 'accepted_at', 'approved'),)}


def state_keys(record):
    return [key for key, _label in record._fields['state']._description_selection(record.env)]


def state_label(record, key, lang=None):
    labels = dict(record.with_context(lang=lang or record.env.lang)._fields['state']._description_selection(
        record.with_context(lang=lang or record.env.lang).env))
    return labels.get(key, key)


def initial_state(record):
    """The status a new record starts in: the field's default, else its first status."""
    field = record._fields['state']
    default = field.default(record.browse()) if callable(field.default) else field.default
    keys = state_keys(record)
    return default if default in keys else keys[0]


def messages_by_record(records):
    """{record id: its chatter messages, oldest first}. Read with full rights: only messages of ``records``, which
    the caller found under its own access."""
    found = {record.id: [] for record in records}
    if records:
        messages = records.env['mail.message'].sudo().search(
            [('model', '=', records._name), ('res_id', 'in', records.ids)], order='id')
        for message in messages:
            found[message.res_id].append(message)
    return found


def creation_texts(record, langs=LANGUAGES):
    return {plain(record.with_context(lang=lang)._creation_message()) for lang in langs if lang}


def has_creation_entry(record, messages, langs=LANGUAGES):
    """Whether one of ``messages`` is the record's creation entry (its "<Document> created" log, in any language,
    or a message of its creation subtype)."""
    subtype = record._creation_subtype()
    texts = creation_texts(record, set(langs) | {record.create_uid.lang})
    return any(message.message_type == 'notification' and (
        (subtype and message.subtype_id == subtype) or plain(message.body) in texts)
        for message in messages)


def state_tracking(record, messages):
    """The messages tracking the record's status (the engine's "Draft → Submitted (Status)")."""
    labels = {record.with_context(lang=lang)._fields['state']._description_string(record.with_context(lang=lang).env)
              for lang in LANGUAGES}
    if 'Status' in labels and record._name.startswith('jakh.'):
        labels.add('State')  # R44 and earlier stored this label in the message body.
    return [message for message in messages if message.message_type == 'tracking'
            and any('(%s)' % label in plain(message.body) for label in labels)]


def evidence(records):
    """{record id: [(time, user, status, source)]} of stored facts saying who moved each record to which status, and
    when. Business events and approval requests are read with full rights: only their actor, time and operation, for
    records the caller already reads."""
    env = records.env
    keys = state_keys(records) if records else []
    found = {record.id: [] for record in records}
    if not records:
        return found
    if 'jakh.audit.event' in env:
        events = env['jakh.audit.event'].sudo().search(
            [('resource_model', '=', records._name), ('resource_id', 'in', records.ids)], order='id')
        for event in events:
            status = event.operation.rsplit('.', 1)[-1]
            if status in keys and event.resource_id in found:
                found[event.resource_id].append((event.create_date, event.actor_id, status, 'event:%d' % event.id))
    pairs = [(user, time, key) for key in keys for user in (key + '_by', key + '_by_id') for time in (key + '_at',)
             if user in records._fields and time in records._fields
             and records._fields[user].type == 'many2one' and records._fields[user].comodel_name == 'res.users'
             and records._fields[time].type == 'datetime']
    pairs += [pair for pair in EXTRA_PAIRS.get(records._name, ()) if pair[2] in keys]
    for user_field, time_field, key in pairs:
        for record in records.sudo():
            if record[user_field] and record[time_field]:
                found[record.id].append((record[time_field], record[user_field], key, 'field:%s' % user_field))
    spec = getattr(records, '_jakh_approval', None)
    if spec and spec.get('waiting') and spec['waiting'][0] in keys and 'jakh.approval.request' in env:
        requests = env['jakh.approval.request'].sudo().search(
            [('res_model', '=', records._name), ('res_id', 'in', records.ids)], order='id')
        for request in requests:
            if request.res_id in found:
                found[request.res_id].append((request.submitted_at, request.submitted_by_id, spec['waiting'][0],
                                              'request:%d' % request.id))
    return found


def status_entries(record, facts):
    """The status changes ``facts`` show, oldest first: [(time, user, old status, new status, sources)]. Facts about
    the same status by the same person are one change (an event and the field it set), at the latest of their times
    (business events carry their transaction's start)."""
    keys = state_keys(record)
    merged = {}
    for time, user, status, source in facts:
        if not (time and user):
            continue
        row = merged.setdefault((status, user.id), [time, user, status, []])
        row[0] = max(row[0], time)
        row[3].append(source)
    ordered = sorted(merged.values(), key=lambda row: (row[0], keys.index(row[2])))
    entries, previous = [], initial_state(record)
    for time, user, status, sources in ordered:
        if status == previous:
            continue
        if entries and time < entries[-1][0]:
            time = entries[-1][0]
        entries.append((time, user, previous, status, sorted(sources)))
        previous = status
    return entries


def plan(records, messages=None):
    """{record id: {'created': (time, user) or None, 'statuses': [...], 'setup': (time, status) or None}}: the
    history entries ``records`` lack, from stored facts. ``setup`` is the record's status when no fact shows who set
    it (or when the facts end in another status), at the later of its last change and its creation."""
    messages = messages if messages is not None else messages_by_record(records)
    facts = evidence(records)
    result = {}
    for record in records:
        own = messages[record.id]
        created = None if has_creation_entry(record, own) or not record.create_uid else (record.create_date, record.create_uid)
        statuses, setup = [], None
        if not state_tracking(record, own):
            statuses = status_entries(record, facts[record.id])
            reached = statuses[-1][3] if statuses else initial_state(record)
            if record.state != reached:
                setup = (max([record.create_date] + [row[0] for row in statuses]), record.state)
        if created or statuses or setup:
            result[record.id] = {'created': created, 'statuses': statuses, 'setup': setup}
    return result


def post_creation(record, time, user):
    """The creation entry, in its creator's language, as the engine writes it."""
    lang = user.lang or 'en_US'
    return record.with_context(lang=lang).message_post(
        body=record.with_context(lang=lang)._creation_message(), author_id=user.partner_id.id, date=time,
        message_type='notification', subtype_xmlid='mail.mt_note', is_internal=True)


def status_tracking(record, user, old, new):
    """The tracking values of a status change, in ``user``'s language, as the engine prepares them."""
    localized = record.with_context(lang=user.lang or 'en_US')
    info = localized.fields_get(['state'], attributes=('selection', 'string', 'type'))['state']
    return localized._create_mail_tracking_values(old, new, 'state', info)


def status_text(record, user, old, new):
    """The plain text of that change as the chatter shows it ("Draft → Submitted (Status)")."""
    localized = record.with_context(lang=user.lang or 'en_US')
    return plain(localized._message_compute_body_with_trackings('', [status_tracking(record, user, old, new)]))


def status_text_matches(record, user, old, new, body):
    expected = status_text(record, user, old, new)
    if record._name.startswith('jakh.') and expected.endswith(' (Status)') and body.endswith(' (State)'):
        body = body.removesuffix(' (State)') + ' (Status)'
    return expected == body


def plain(body):
    """The text a message shows, on one line ("Draft → Submitted (Status)")."""
    if not body:
        return ''
    return ' '.join(lxml_html.fragment_fromstring(str(body), create_parent='div').text_content().split())


def post_status(record, time, user, old, new):
    """A status change as the engine tracks it ("Draft → Submitted (Status)"), by ``user`` at ``time``."""
    localized = record.with_context(lang=user.lang or 'en_US')
    return localized.message_post(body='', author_id=user.partner_id.id, date=time, message_type='tracking',
                                  subtype_xmlid='mail.mt_note', tracking_values=[status_tracking(record, user, old, new)],
                                  is_internal=True)


def post_note(record, time, user, body):
    """A plain internal note by ``user`` at ``time`` (a setup entry)."""
    return record.with_context(lang=user.lang or 'en_US').message_post(
        body=body, author_id=user.partner_id.id, date=time, message_type='notification',
        subtype_xmlid='mail.mt_note', is_internal=True)


def apply(records, planned, setup_author, setup_body):
    """Write ``planned`` (from plan()) on ``records``, oldest entry first. ``setup_body(record, status label)``
    words the setup entry, authored by ``setup_author``. Returns {'created': n, 'statuses': n, 'setup': n}."""
    counts = {'created': 0, 'statuses': 0, 'setup': 0}
    for record in records:
        entry = planned.get(record.id)
        if not entry:
            continue
        if entry['created']:
            post_creation(record, *entry['created'])
            counts['created'] += 1
        for time, user, old, new, _sources in entry['statuses']:
            post_status(record, time, user, old, new)
            counts['statuses'] += 1
        if entry['setup']:
            time, status = entry['setup']
            lang = setup_author.lang or 'en_US'
            post_note(record, time, setup_author, setup_body(record, state_label(record, status, lang)))
            counts['setup'] += 1
    return counts
