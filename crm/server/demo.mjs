// Leads' demo accounts on the demo ERP (demo.jakh.net), given after the qualification
// meeting. JAKH CRM asks the demo ERP's /jakh/demo-access with a key only the two of them
// know (the ERP keeps its SHA-256). The lead signs in with their own email; the password
// is shown once here for the owner to pass on and is never stored.
import { all, get, insert, run, transaction } from './db.mjs';
import { businessSettings, iso, log, need } from './common.mjs';
import { isEmail } from './mailer.mjs';
import { FieldError, HttpError } from './validate.mjs';

export const DEMO_ORIGIN = 'https://demo.jakh.net';
export const DEMO_SIGN_IN = `${DEMO_ORIGIN}/web/login`;
export const MAX_DAYS = 14;
const ENDPOINT = `${DEMO_ORIGIN}/jakh/demo-access`;

// What the demo ERP's refusals mean for the owner.
const ERRORS = {
  other_account: 'This address already belongs to another account in the demo ERP (JAKH staff, for example). Use another address.',
  not_found: 'The demo ERP has no demo account for this address. Give access again.',
  not_active: 'This demo account has ended. Give access again for a new password.',
  role_not_limited: 'The demo ERP stopped for safety: its demo role is not limited. Nothing was changed; tell whoever looks after the demo ERP.',
  invalid_email: 'The demo ERP refused the email address.',
  invalid_name: 'The demo ERP refused the name.',
  invalid_days: `Give between 1 and ${MAX_DAYS} days.`,
  invalid_emails: 'The demo ERP refused the list of addresses.',
  invalid_json: 'The demo ERP could not read the request.',
  invalid_request: 'The demo ERP could not read the request.',
  too_large: 'The request was too large for the demo ERP.',
};

export function demoConfigured(db) {
  return Boolean(businessSettings(db).demo_access_key);
}

async function call(ctx, body, fetchImpl) {
  const key = businessSettings(ctx.db).demo_access_key;
  if (!key) throw new HttpError(400, 'Demo accounts are not connected yet: the key is set on the server (deploy/CRM-RUNBOOK.md, demo accounts).');
  let response;
  try {
    response = await fetchImpl(ENDPOINT, { method: 'POST', redirect: 'error', signal: AbortSignal.timeout(20_000),
      headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(body) });
  } catch {
    throw new HttpError(502, 'The demo ERP could not be reached. Try again in a minute.');
  }
  const data = await response.json().catch(() => ({}));
  if (response.ok && data.ok === true) return data;
  if (response.status === 404) throw new HttpError(502, 'Demo accounts are not switched on in the demo ERP yet.');
  if (response.status === 401) throw new HttpError(502, 'The demo ERP refused the key. Set the same key on both sides again (the runbook has the one line).');
  throw new HttpError(response.status === 409 ? 409 : 502, ERRORS[data.error] || `The demo ERP refused the request (HTTP ${response.status}).`);
}

function days(ctx, value) {
  const wanted = value === undefined || value === null || value === '' ? Number(businessSettings(ctx.db).demo_access_days) || 3 : Number(value);
  if (!Number.isInteger(wanted) || wanted < 1 || wanted > MAX_DAYS) throw new FieldError('days', `Give between 1 and ${MAX_DAYS} days.`);
  return wanted;
}

export function dealDemoAccess(db, dealId) {
  return all(db, 'SELECT * FROM demo_access WHERE deal_id = ? ORDER BY granted_at DESC', dealId);
}

/** A demo account for the deal's lead: a new password each time (an earlier account is reused). */
export async function grantDemo(ctx, dealId, input, fetchImpl = fetch) {
  const deal = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', dealId), 'deal');
  const email = String(input.email || '').trim().toLowerCase();
  if (!isEmail(email)) throw new FieldError('email', 'Enter the lead’s email address; they sign in with it.');
  const name = String(input.name || '').replace(/[\u0000-\u001f]/g, ' ').trim();
  if (name.length < 2 || name.length > 100) throw new FieldError('name', 'Enter the lead’s name.');
  const language = input.language === 'ar' ? 'ar' : 'en';
  const length = days(ctx, input.days);
  const answer = await call(ctx, { action: 'grant', email, name, days: length, lang: language }, fetchImpl);
  const contact = get(ctx.db, 'SELECT id FROM contacts WHERE email = ? COLLATE NOCASE AND company_id = ?', email, deal.company_id);
  transaction(ctx.db, () => {
    const values = { name, language, deal_id: dealId, company_id: deal.company_id, contact_id: contact?.id ?? null, status: 'active',
      granted_at: iso(ctx), expires_at: answer.expires_at, ended_at: null, checked_at: iso(ctx), user_id: ctx.user?.id ?? null };
    const existing = get(ctx.db, 'SELECT id FROM demo_access WHERE email = ?', email);
    if (existing) run(ctx.db, `UPDATE demo_access SET ${Object.keys(values).map(key => `${key} = ?`).join(', ')} WHERE id = ?`, ...Object.values(values), existing.id);
    else insert(ctx.db, 'demo_access', { email, ...values });
    log(ctx, 'system', `Demo access given to ${name} <${email}> for ${length} day${length === 1 ? '' : 's'} (until ${answer.expires_at.replace('T', ' ').replace('Z', ' UTC')}).`,
      { company_id: deal.company_id, deal_id: dealId, contact_id: contact?.id ?? null });
  });
  return { login: answer.login || email, password: answer.password, expires_at: answer.expires_at, sign_in: DEMO_SIGN_IN, days: length };
}

export async function extendDemo(ctx, id, input, fetchImpl = fetch) {
  const row = need(get(ctx.db, 'SELECT * FROM demo_access WHERE id = ?', id), 'demo account');
  const length = days(ctx, input.days);
  const answer = await call(ctx, { action: 'extend', email: row.email, days: length }, fetchImpl);
  run(ctx.db, 'UPDATE demo_access SET expires_at = ?, status = ?, checked_at = ? WHERE id = ?', answer.expires_at, 'active', iso(ctx), id);
  log(ctx, 'system', `Demo access for ${row.name} extended until ${answer.expires_at.replace('T', ' ').replace('Z', ' UTC')}.`, { company_id: row.company_id, deal_id: row.deal_id });
  return { id, expires_at: answer.expires_at };
}

export async function revokeDemo(ctx, id, fetchImpl = fetch) {
  const row = need(get(ctx.db, 'SELECT * FROM demo_access WHERE id = ?', id), 'demo account');
  await call(ctx, { action: 'revoke', email: row.email }, fetchImpl);
  run(ctx.db, "UPDATE demo_access SET status = 'ended', ended_at = ?, checked_at = ? WHERE id = ?", iso(ctx), iso(ctx), id);
  log(ctx, 'system', `Demo access for ${row.name} ended.`, { company_id: row.company_id, deal_id: row.deal_id });
  return { id };
}

/** Last sign-ins and endings from the demo ERP, for every account not yet ended. Returns who signed in since the last check. */
export async function syncDemo(ctx, fetchImpl = fetch) {
  const rows = all(ctx.db, "SELECT * FROM demo_access WHERE status = 'active' ORDER BY id LIMIT 200");
  if (!rows.length || !demoConfigured(ctx.db)) return { checked: 0, signed_in: [] };
  const answer = await call(ctx, { action: 'status', emails: rows.map(row => row.email) }, fetchImpl);
  const found = new Map((answer.users || []).map(user => [String(user.email).toLowerCase(), user]));
  const signedIn = [];
  transaction(ctx.db, () => {
    for (const row of rows) {
      const user = found.get(row.email.toLowerCase());
      const ended = !user || !user.active;
      const lastLogin = user?.last_login_at || row.last_login_at;
      if (lastLogin && lastLogin !== row.last_login_at) signedIn.push(row);
      run(ctx.db, 'UPDATE demo_access SET status = ?, expires_at = coalesce(?, expires_at), last_login_at = ?, checked_at = ?, ended_at = ? WHERE id = ?',
        ended ? 'ended' : 'active', user?.expires_at ?? null, lastLogin ?? null, iso(ctx), ended ? (row.ended_at || iso(ctx)) : null, row.id);
    }
  });
  return { checked: rows.length, signed_in: signedIn.map(row => ({ name: row.name, deal_id: row.deal_id })) };
}
