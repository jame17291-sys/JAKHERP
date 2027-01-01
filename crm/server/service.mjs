// What a customer follows after the sale, kept by JAKH in ops and shown in the portal: the project's
// milestones, maintenance hours, the monthly service note, documents shared with that customer (the signed
// contract, reports) and the guides every customer can open.
import { all, get, insert, run, touch, transaction, update } from './db.mjs';
import { iso, log, need, today } from './common.mjs';
import { addDays, addMonths, addUaeWorkingDays, dubaiDate } from './domain.mjs';
import { FieldError, HttpError, requireVersion, rules as r, validate } from './validate.mjs';

export const MILESTONE_STATUSES = { planned: 'Planned', in_progress: 'In progress', ready: 'Ready for the customer to accept', accepted: 'Accepted' };
export const DOCUMENT_KINDS = { contract: 'Signed contract', record: 'Project document', report: 'Report', other: 'Other document' };
/** The customer answers within this many UAE working days after a milestone is ready. */
export const ANSWER_DAYS = 5;
// The six milestones of JAKH's proposal and the project week each one is planned for.
export const STANDARD_MILESTONES = [
  { week: 2, en: 'M1. Kick-off and design', ar: 'M1. الانطلاق والتصميم' },
  { week: 3, en: 'M2. Set-up', ar: 'M2. الإعداد' },
  { week: 4, en: 'M3. Trial load', ar: 'M3. التحميل التجريبي' },
  { week: 7, en: 'M4. Training and testing', ar: 'M4. التدريب والاختبار' },
  { week: 8, en: 'M5. Go-live', ar: 'M5. التشغيل' },
  { week: 12, en: 'M6. End of close support', ar: 'M6. نهاية الدعم المكثف' },
];
const GO_LIVE_WEEK = 8;

const MILESTONE = {
  title_en: ['Title (English)', r.line(120, { required: true })],
  title_ar: ['Title (Arabic)', r.line(120)],
  due_date: ['Planned for', r.date()],
  status: ['Status', r.choice(MILESTONE_STATUSES, { required: true })],
  accepted_by: ['Accepted by', r.line(120)],
};
const HOURS = {
  date: ['Date', r.date({ required: true })],
  minutes: ['Hours', r.integer(30, 24 * 60, { required: true })],
  description: ['Work done', r.line(200, { required: true })],
};
const NOTE = {
  month: ['Month', (value, field) => {
    if (typeof value !== 'string' || !/^\d{4}-(0[1-9]|1[0-2])$/.test(value)) throw new FieldError(field, 'Choose the month.');
    return value;
  }],
  availability: ['Availability', r.line(200)],
  backups: ['Backups', r.line(200)],
  restore_test: ['Restore test', r.line(200)],
  storage: ['Storage used', r.line(200)],
  hosting_cost: ['Hosting cost', r.line(200)],
  note: ['Notes', r.text(4000)],
};
const DOCUMENT = { kind: ['Kind', r.choice(DOCUMENT_KINDS, { required: true })], title: ['Title', r.line(160, { required: true })] };
const GUIDE = { title_en: ['Title (English)', r.line(160, { required: true })], title_ar: ['Title (Arabic)', r.line(160)], url: ['Address', (value, field, label) => {
  const url = r.httpsUrl()(value, field, label);
  if (!url) throw new FieldError(field, 'Enter the full https:// address of the guide or video.');
  return url;
}] };

const subscription = (ctx, id) => need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
const links = sub => ({ company_id: sub.company_id, subscription_id: sub.id });

// ---- Milestones ---------------------------------------------------------------------------------

export function milestones(ctx, subscriptionId) {
  return all(ctx.db, 'SELECT * FROM milestones WHERE subscription_id = ? ORDER BY position, id', subscriptionId)
    .map(row => ({ ...row, answer_by: row.status === 'ready' && row.ready_at ? addUaeWorkingDays(dubaiDate(Date.parse(row.ready_at)), ANSWER_DAYS) : null }));
}

/** The standard six, dated from the kick-off; go-live takes the date of its milestone unless one is set. */
export function addStandardMilestones(ctx, subscriptionId, input) {
  const { kickoff } = validate({ kickoff: ['Kick-off date', r.date({ required: true })] }, input);
  return transaction(ctx.db, () => {
    const sub = subscription(ctx, subscriptionId);
    if (get(ctx.db, 'SELECT id FROM milestones WHERE subscription_id = ?', sub.id)) throw new HttpError(400, 'This customer has milestones already. Change those.');
    const due = week => addDays(kickoff, week * 7 - 1);
    STANDARD_MILESTONES.forEach((item, index) => insert(ctx.db, 'milestones', { subscription_id: sub.id, position: index + 1, title_en: item.en, title_ar: item.ar,
      due_date: due(item.week), status: 'planned', created_at: iso(ctx), updated_at: iso(ctx), version: 1 }));
    if (!sub.go_live_target) touch(ctx.db, 'subscriptions', sub.id, { go_live_target: due(GO_LIVE_WEEK) }, iso(ctx));
    log(ctx, 'system', `Milestones planned from the kick-off on ${kickoff}.`, links(sub));
    return { id: sub.id };
  });
}

export function addMilestone(ctx, subscriptionId, input) {
  const values = validate(MILESTONE, { status: 'planned', ...input });
  return transaction(ctx.db, () => {
    const sub = subscription(ctx, subscriptionId);
    if (['ready', 'accepted'].includes(values.status)) throw new FieldError('status', 'Add the milestone first, then change its status.');
    const position = (get(ctx.db, 'SELECT max(position) AS n FROM milestones WHERE subscription_id = ?', sub.id).n || 0) + 1;
    return { id: insert(ctx.db, 'milestones', { ...values, accepted_by: null, subscription_id: sub.id, position, created_at: iso(ctx), updated_at: iso(ctx), version: 1 }) };
  });
}

/** Returns { became } when the customer has something to do or to know now: 'ready'. */
export function updateMilestone(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(MILESTONE, input, { partial: true });
  return transaction(ctx.db, () => {
    const row = need(get(ctx.db, 'SELECT * FROM milestones WHERE id = ?', id), 'milestone');
    const sub = subscription(ctx, row.subscription_id);
    const status = values.status || row.status;
    if (row.accepted_ip && Object.keys(values).some(key => (values[key] ?? null) !== (row[key] ?? null))) throw new HttpError(400, 'The customer accepted this milestone in the portal, so it stays as it was accepted.');
    if (status === 'accepted' && !(values.accepted_by ?? row.accepted_by)) throw new FieldError('accepted_by', 'Who accepted it in writing? The customer can also accept it in the portal.');
    if (status !== 'accepted') values.accepted_by = null;
    if (status !== row.status) {
      values.ready_at = status === 'ready' ? iso(ctx) : status === 'accepted' ? row.ready_at : null;
      values.accepted_at = status === 'accepted' ? iso(ctx) : null;
      log(ctx, 'system', `${row.title_en}: ${MILESTONE_STATUSES[status]}${status === 'accepted' ? ` (by ${values.accepted_by ?? row.accepted_by}, recorded by JAKH)` : ''}.`, links(sub));
    }
    update(ctx.db, 'milestones', id, version, values, iso(ctx));
    return { id, became: status === 'ready' && row.status !== 'ready' ? 'ready' : null, company_id: sub.company_id };
  });
}

export function deleteMilestone(ctx, id) {
  const row = need(get(ctx.db, 'SELECT * FROM milestones WHERE id = ?', id), 'milestone');
  if (row.status === 'accepted') throw new HttpError(400, 'An accepted milestone stays.');
  run(ctx.db, 'DELETE FROM milestones WHERE id = ?', id);
  return { ok: true };
}

// ---- Maintenance hours ----------------------------------------------------------------------------

/** "1.5" from 90 minutes. */
export const hoursText = minutes => String(Math.round((minutes / 60) * 100) / 100);

/** The running year of the term the hours belong to (a shorter or unset term: the calendar year). */
export function serviceYear(sub, day) {
  if (!sub.term_end) return { from: `${day.slice(0, 4)}-01-01`, to: `${day.slice(0, 4)}-12-31` };
  const anchor = sub.start_date ? Number(sub.start_date.slice(8, 10)) : undefined;
  let from = sub.start_date || addMonths(addDays(sub.term_end, 1), -12);
  while (addMonths(from, 12, anchor) <= day) from = addMonths(from, 12, anchor);
  return { from, to: addDays(addMonths(from, 12, anchor), -1) };
}

/** { total, used, left (minutes), from, to, entries } for a subscription with yearly hours; null without. */
export function maintenance(ctx, sub, day = today(ctx)) {
  if (!sub.amc_hours) return null;
  const { from, to } = serviceYear(sub, day);
  const entries = all(ctx.db, 'SELECT id, date, minutes, description FROM service_hours WHERE subscription_id = ? AND date BETWEEN ? AND ? ORDER BY date DESC, id DESC', sub.id, from, to);
  const used = entries.reduce((total, row) => total + row.minutes, 0);
  return { total: sub.amc_hours * 60, used, left: Math.max(0, sub.amc_hours * 60 - used), from, to, entries };
}

export function addHours(ctx, subscriptionId, input) {
  const values = validate(HOURS, input);
  if (values.minutes % 30) throw new FieldError('minutes', 'Hours are counted in half hours.');
  return transaction(ctx.db, () => {
    const sub = subscription(ctx, subscriptionId);
    if (values.date > today(ctx)) throw new FieldError('date', 'This date is in the future.');
    const id = insert(ctx.db, 'service_hours', { ...values, subscription_id: sub.id, user_id: ctx.user?.id ?? null, created_at: iso(ctx) });
    log(ctx, 'system', `Maintenance: ${hoursText(values.minutes)} hours on ${values.date}. ${values.description}`, links(sub));
    return { id };
  });
}

export function deleteHours(ctx, id) {
  return transaction(ctx.db, () => {
    const row = need(get(ctx.db, 'SELECT * FROM service_hours WHERE id = ?', id), 'entry');
    run(ctx.db, 'DELETE FROM service_hours WHERE id = ?', id);
    log(ctx, 'system', `Maintenance entry of ${row.date} removed (${hoursText(row.minutes)} hours).`, links(subscription(ctx, row.subscription_id)));
    return { ok: true };
  });
}

// ---- Monthly service notes ----------------------------------------------------------------------------

export function serviceNotes(ctx, subscriptionId) {
  return all(ctx.db, 'SELECT * FROM service_notes WHERE subscription_id = ? ORDER BY month DESC', subscriptionId);
}

export function saveNote(ctx, subscriptionId, input) {
  const values = validate(NOTE, input);
  if (!Object.entries(values).some(([key, value]) => key !== 'month' && value)) throw new FieldError('availability', 'Write at least one line of the note.');
  return transaction(ctx.db, () => {
    const sub = subscription(ctx, subscriptionId);
    if (values.month > today(ctx).slice(0, 7)) throw new FieldError('month', 'This month has not started yet.');
    const existing = get(ctx.db, 'SELECT * FROM service_notes WHERE subscription_id = ? AND month = ?', sub.id, values.month);
    if (existing) {
      if (input.replace !== true) throw new FieldError('month', 'There is a note for this month already. Change that one.');
      touch(ctx.db, 'service_notes', existing.id, values, iso(ctx));
      return { id: existing.id, company_id: sub.company_id, created: false };
    }
    const id = insert(ctx.db, 'service_notes', { ...values, subscription_id: sub.id, user_id: ctx.user?.id ?? null, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    log(ctx, 'system', `Service note for ${values.month} shared in the portal.`, links(sub));
    return { id, company_id: sub.company_id, created: true };
  });
}

/** The note with the figures the records give: hours of the month, hours left at its end, requests. */
export function noteFacts(ctx, note) {
  const sub = subscription(ctx, note.subscription_id);
  const first = `${note.month}-01`;
  const last = addDays(addMonths(first, 1), -1);
  const until = last < today(ctx) ? last : today(ctx);
  const hours = maintenance(ctx, sub, until);
  const inMonth = get(ctx.db, 'SELECT coalesce(sum(minutes), 0) AS n FROM service_hours WHERE subscription_id = ? AND date BETWEEN ? AND ?', sub.id, first, last).n;
  const usedByThen = hours ? hours.entries.filter(row => row.date <= last).reduce((total, row) => total + row.minutes, 0) : 0;
  const opened = get(ctx.db, 'SELECT count(*) AS n FROM tickets WHERE company_id = ? AND created_at >= ? AND created_at < ?', sub.company_id, ...range(first, last)).n;
  return { hours: hours ? { used: inMonth, left: Math.max(0, hours.total - usedByThen) } : null,
    requests: { opened,
      resolved: get(ctx.db, `SELECT count(DISTINCT ticket_id) AS n FROM ticket_messages JOIN tickets ON tickets.id = ticket_messages.ticket_id
        WHERE tickets.company_id = ? AND author = 'system' AND body = 'Status: Resolved.' AND ticket_messages.created_at >= ? AND ticket_messages.created_at < ?`, sub.company_id, ...range(first, last)).n } };
}
/** A month of UAE days as moments (UTC+4 all year). */
const range = (first, last) => [`${addDays(first, -1)}T20:00:00.000Z`, `${last}T20:00:00.000Z`];

/** Customers in service whose note for last month is not written yet. */
export function missingNotes(ctx) {
  const month = addDays(`${today(ctx).slice(0, 7)}-01`, -1).slice(0, 7);
  return all(ctx.db, `SELECT subscriptions.id, companies.name FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id
    WHERE subscriptions.status = 'active' AND subscriptions.implementation_stage = 'complete' AND subscriptions.start_date < ?
      AND NOT EXISTS (SELECT 1 FROM service_notes WHERE subscription_id = subscriptions.id AND month = ?) ORDER BY companies.name`, `${month}-28`, month).map(row => ({ ...row, month }));
}

// ---- Documents shared with one customer -------------------------------------------------------------------

export function customerDocuments(ctx, companyId) {
  return all(ctx.db, `SELECT customer_documents.id, customer_documents.kind, customer_documents.title, customer_documents.created_at, files.name, files.size, files.type FROM customer_documents
    JOIN files ON files.id = customer_documents.file_id WHERE customer_documents.company_id = ? ORDER BY CASE customer_documents.kind WHEN 'contract' THEN 0 ELSE 1 END, customer_documents.id DESC`, companyId);
}

export function shareDocument(ctx, uploads, input) {
  const values = validate(DOCUMENT, input);
  const companyId = r.id({ required: true })(input.company_id, 'company_id', 'Customer');
  const company = need(get(ctx.db, 'SELECT id FROM companies WHERE id = ?', companyId), 'company');
  const file = uploads.take(ctx, input.upload);
  const id = transaction(ctx.db, () => {
    const fileId = insert(ctx.db, 'files', { ...file, created_at: iso(ctx) });
    const created = insert(ctx.db, 'customer_documents', { ...values, company_id: company.id, file_id: fileId, user_id: ctx.user?.id ?? null, created_at: iso(ctx) });
    log(ctx, 'system', `Shared in the portal: ${values.title}.`, { company_id: company.id });
    return created;
  });
  uploads.drop(input.upload);
  return { id, company_id: company.id, title: values.title };
}

export function unshareDocument(ctx, id) {
  return transaction(ctx.db, () => {
    const row = need(get(ctx.db, 'SELECT * FROM customer_documents WHERE id = ?', id), 'document');
    run(ctx.db, 'DELETE FROM customer_documents WHERE id = ?', id);
    run(ctx.db, 'DELETE FROM files WHERE id = ?', row.file_id);
    log(ctx, 'system', `No longer shared in the portal: ${row.title}.`, { company_id: row.company_id });
    return { ok: true };
  });
}

/** The file, only for the company it was shared with (null: any, for staff). */
export function sharedFile(ctx, id, companyId = null) {
  const file = get(ctx.db, `SELECT files.*, customer_documents.company_id FROM files JOIN customer_documents ON customer_documents.file_id = files.id WHERE customer_documents.id = ?`, id);
  return file && (companyId === null || file.company_id === companyId) ? file : null;
}

// ---- Guides for every customer ---------------------------------------------------------------------------

export const guides = ctx => all(ctx.db, 'SELECT * FROM portal_guides ORDER BY title_en COLLATE NOCASE, id');

export function saveGuide(ctx, id, input) {
  const values = validate(GUIDE, input);
  if (!id) return { id: insert(ctx.db, 'portal_guides', { ...values, created_at: iso(ctx), updated_at: iso(ctx), version: 1 }) };
  update(ctx.db, 'portal_guides', id, requireVersion(input), values, iso(ctx));
  return { id };
}

export function deleteGuide(ctx, id) {
  need(get(ctx.db, 'SELECT id FROM portal_guides WHERE id = ?', id), 'guide');
  run(ctx.db, 'DELETE FROM portal_guides WHERE id = ?', id);
  return { ok: true };
}
