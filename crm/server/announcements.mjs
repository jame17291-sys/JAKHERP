// Announcements for every customer: planned maintenance, a service problem or
// news. Shown at the top of the portal while current; can also be emailed to
// everyone with portal access, in their language.
import { all, get, insert, run, transaction, update } from './db.mjs';
import { businessSettings, iso, need } from './common.mjs';
import { isEmail } from './mailer.mjs';
import { FieldError, HttpError, requireVersion, rules as r, validate } from './validate.mjs';

export const LEVELS = { info: 'News', maintenance: 'Planned maintenance', incident: 'Service problem' };
const FIELDS = {
  level: ['Kind', r.choice(LEVELS, { required: true })],
  title_en: ['Title (English)', r.line(160, { required: true })],
  body_en: ['Text (English)', r.text(3000, { required: true })],
  title_ar: ['Title (Arabic)', r.line(160)],
  body_ar: ['Text (Arabic)', r.text(3000)],
  starts_at: ['Shown from', r.instant({ required: true })],
  ends_at: ['Shown until', r.instant()],
};

export function listAnnouncements(ctx) {
  return all(ctx.db, 'SELECT * FROM announcements ORDER BY starts_at DESC, id DESC LIMIT 100')
    .map(row => ({ ...row, current: row.starts_at <= iso(ctx) && (!row.ends_at || row.ends_at > iso(ctx)) }));
}

export function current(db, at) {
  return all(db, 'SELECT * FROM announcements WHERE starts_at <= ? AND (ends_at IS NULL OR ends_at > ?) ORDER BY CASE level WHEN \'incident\' THEN 0 WHEN \'maintenance\' THEN 1 ELSE 2 END, starts_at DESC LIMIT 3', at, at);
}

function check(values) {
  if (values.ends_at && values.starts_at && values.ends_at <= values.starts_at) throw new FieldError('ends_at', 'It must end after it starts.');
  if (Boolean(values.title_ar) !== Boolean(values.body_ar) && (values.title_ar !== undefined || values.body_ar !== undefined)) {
    throw new FieldError(values.title_ar ? 'body_ar' : 'title_ar', 'Give both the Arabic title and text, or neither.');
  }
}

export function createAnnouncement(ctx, input) {
  const values = validate(FIELDS, { starts_at: iso(ctx), ...input });
  check(values);
  return { id: insert(ctx.db, 'announcements', { ...values, user_id: ctx.user?.id ?? null, created_at: iso(ctx), updated_at: iso(ctx), version: 1 }) };
}

export function updateAnnouncement(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(FIELDS, input, { partial: true });
  return transaction(ctx.db, () => {
    const before = need(get(ctx.db, 'SELECT * FROM announcements WHERE id = ?', id), 'announcement');
    check({ ...before, ...values });
    update(ctx.db, 'announcements', id, version, values, iso(ctx));
    return { id };
  });
}

export function deleteAnnouncement(ctx, id) {
  need(get(ctx.db, 'SELECT id FROM announcements WHERE id = ?', id), 'announcement');
  run(ctx.db, 'DELETE FROM announcements WHERE id = ?', id);
  return { ok: true };
}

/** One email per person with portal access, in their language. */
export async function emailAnnouncement(ctx, id, { mailer, portalOrigin }) {
  if (!mailer) throw new HttpError(400, 'Email is not set up on this server.');
  const item = need(get(ctx.db, 'SELECT * FROM announcements WHERE id = ?', id), 'announcement');
  // Claimed before sending, so a second click (or a second admin) cannot email everyone twice.
  if (item.emailed_at || !run(ctx.db, 'UPDATE announcements SET emailed_at = ? WHERE id = ? AND emailed_at IS NULL', iso(ctx), id).changes) {
    throw new HttpError(400, 'This announcement was already emailed.');
  }
  const settings = businessSettings(ctx.db);
  const people = all(ctx.db, 'SELECT portal_users.email, portal_users.name, portal_users.language FROM portal_users JOIN companies ON companies.id = portal_users.company_id WHERE portal_users.active = 1');
  let sent = 0;
  for (const person of people.filter(row => isEmail(row.email))) {
    const arabic = person.language === 'ar' && item.title_ar;
    const link = portalOrigin ? `\n\n${arabic ? 'بوابة العملاء' : 'Customer portal'}: ${portalOrigin}/portal/` : '';
    try {
      await mailer({ to: person.email, fromName: settings.legal_name, replyTo: settings.business_email || undefined,
        subject: arabic ? item.title_ar : item.title_en, text: `${arabic ? item.body_ar : item.body_en}${link}` });
      sent += 1;
    } catch { /* counted below */ }
  }
  run(ctx.db, 'UPDATE announcements SET emailed_count = ? WHERE id = ?', sent, id);
  return { sent, of: people.length };
}
