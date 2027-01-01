// Helpers every business module shares: UAE time, lookups, history lines, settings.
import { all, get, insert, run, settings } from './db.mjs';
import { DEFAULT_SETTINGS, dubaiDate } from './domain.mjs';
import { FieldError, HttpError } from './validate.mjs';
import { PACK_MAX_USERS, PACK_RATES, listRate, packTerms } from '../public/pricing.js';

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

/** What a new record starts with: the currency of the customer's subscription or deal, or the default one for everybody else. */
export function defaults(ctx, companyId = null) {
  const own = companyId ? get(ctx.db, "SELECT currency FROM subscriptions WHERE company_id = ? AND status != 'cancelled' ORDER BY id DESC LIMIT 1", companyId)
    || get(ctx.db, "SELECT currency FROM deals WHERE company_id = ? AND stage != 'lost' ORDER BY id DESC LIMIT 1", companyId) : null;
  return { currency: own?.currency || businessSettings(ctx.db).default_currency };
}

const given = value => value !== undefined && value !== null && value !== '';

/**
 * A new deal or customer without a price takes the website's user pack for its users, in US dollars or dirhams:
 * the pack's users and per-user rate, so users × price is the pack total. No users yet: the
 * list rate. A price that is given (negotiated, imported or saved) is kept as it is.
 */
export function withPackPrice(ctx, input) {
  if (given(input.price_cents)) return input;
  const currency = given(input.currency) ? input.currency : defaults(ctx).currency;
  if (!Object.hasOwn(PACK_RATES, currency)) throw new FieldError('price_cents', 'User packs are priced in US dollars and dirhams. Enter the agreed price per user.');
  if (!given(input.users)) return { ...input, currency, price_cents: listRate(currency) };
  const terms = packTerms(Number(input.users), currency);
  if (terms?.contact) throw new FieldError('price_cents', `More than ${PACK_MAX_USERS} users is priced on request. Enter the agreed price per user.`);
  if (!terms) return { ...input, currency };   // not a number of users: validation says so
  return { ...input, currency, users: terms.users, price_cents: terms.price_cents };
}

/** Numbers like JAKH-INV-2026-0001: per series and calendar year (today's, or the document's), never reused. */
export function nextNumber(ctx, table, series, year = today(ctx).slice(0, 4)) {
  const prefix = `${businessSettings(ctx.db).invoice_prefix}-${series ? `${series}-` : ''}${year}-`;
  const rows = all(ctx.db, `SELECT number FROM ${table} WHERE number LIKE ? ESCAPE '\\'`, like(prefix).slice(1));
  const highest = rows.reduce((max, row) => Math.max(max, Number(row.number.slice(prefix.length)) || 0), 0);
  return `${prefix}${String(highest + 1).padStart(4, '0')}`;
}

/** Ends a person's access at once: signed out, links dead, and no longer a contact for support. */
export function endAccess(db, id) {
  run(db, 'UPDATE portal_users SET active = 0, main_contact = 0, named_contact = 0, all_tickets = 0, totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL, recovery_hashes = NULL WHERE id = ?', id);
  run(db, 'DELETE FROM portal_sessions WHERE portal_user_id = ?', id);
  run(db, 'DELETE FROM portal_tokens WHERE portal_user_id = ?', id);
}
