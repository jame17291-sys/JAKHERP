// Helpers every business module shares: UAE time, lookups, history lines, settings.
import { all, insert, settings } from './db.mjs';
import { DEFAULT_SETTINGS, dubaiDate } from './domain.mjs';
import { HttpError } from './validate.mjs';

export function iso(ctx) {
  return new Date(ctx.now).toISOString();
}

export function today(ctx) {
  return dubaiDate(ctx.now);
}

export function need(row, what = 'record') {
  if (!row) throw new HttpError(404, `This ${what} no longer exists.`);
  return row;
}

export function log(ctx, kind, body, links) {
  insert(ctx.db, 'activities', { kind, body, occurred_at: links.occurred_at || iso(ctx), company_id: links.company_id ?? null, contact_id: links.contact_id ?? null,
    deal_id: links.deal_id ?? null, enquiry_id: links.enquiry_id ?? null, subscription_id: links.subscription_id ?? null, user_id: ctx.user?.id ?? null, created_at: iso(ctx) });
}

export function activities(ctx, column, id) {
  return all(ctx.db, `SELECT activities.*, users.name AS user_name, deals.title AS deal_title FROM activities
    LEFT JOIN users ON users.id = activities.user_id LEFT JOIN deals ON deals.id = activities.deal_id
    WHERE activities.${column} = ? ORDER BY activities.occurred_at DESC, activities.id DESC LIMIT 500`, id).map(row => {
    // Keep structured audit evidence in storage/export; present readable history in the app.
    if (row.kind === 'system' && row.body.startsWith('Activation review: ')) {
      try {
        const event=JSON.parse(row.body.slice('Activation review: '.length));
        if(event.schema===1) return {...row,body:`Activation review: ${event.exception_reason ? 'Documented exception approved' : 'Accepted order and full first payment verified'} by ${event.actor_name || event.actor_role}. Service starts ${event.start_date}.`};
      } catch { /* Historical or nonmatching system text remains readable as stored. */ }
    }
    return row;
  });
}

export function like(q) {
  return `%${q.replace(/[\\%_]/g, character => `\\${character}`)}%`;
}

export function query(value) {
  return typeof value === 'string' ? value.trim().slice(0, 100) : '';
}

export function businessSettings(db) {
  return { ...DEFAULT_SETTINGS, ...settings(db) };
}

export function defaults(ctx) {
  const values = businessSettings(ctx.db);
  return { price_cents: Number(values.default_price_cents), currency: values.default_currency };
}

/** Numbers like JAKH-INV-2026-0001: per series and calendar year (today's, or the document's), never reused. */
export function nextNumber(ctx, table, series, year = today(ctx).slice(0, 4)) {
  const prefix = `${businessSettings(ctx.db).invoice_prefix}-${series ? `${series}-` : ''}${year}-`;
  const rows = all(ctx.db, `SELECT number FROM ${table} WHERE number LIKE ? ESCAPE '\\'`, like(prefix).slice(1));
  const highest = rows.reduce((max, row) => Math.max(max, Number(row.number.slice(prefix.length)) || 0), 0);
  return `${prefix}${String(highest + 1).padStart(4, '0')}`;
}
