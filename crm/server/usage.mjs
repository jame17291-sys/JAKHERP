// Automatic user counts: once a day the CRM asks each connected customer system
// (its /jakh/usage, with a key only that system's ERP knows the SHA-256 of) how many
// people can sign in, and records it next to what the contract allows. With the same
// key it reports the subscription state the system's AI connections follow
// (POST /jakh/subscription, docs/MCP.md): daily, and within ten minutes of a change.
import { randomBytes } from 'node:crypto';
import { all, get, insert, run } from './db.mjs';
import { businessSettings, iso, log, need, today } from './common.mjs';
import { addDays } from './domain.mjs';
import { lifecycle } from './lifecycle.mjs';
import { HttpError } from './validate.mjs';

const baseOf = address => `https://${String(address).replace(/^https?:\/\//, '').replace(/\/+$/, '')}`;
// A new or removed key starts the subscription report afresh (sent again within ten minutes).
const NO_REPORT = 'mcp_status = NULL, mcp_valid_until = NULL, mcp_state = NULL, mcp_checked_at = NULL, mcp_error = NULL';

export function connectUsage(ctx, id) {
  const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
  if (!sub.system_address) throw new HttpError(400, 'Add the system address first (Edit → System address).');
  const key = randomBytes(32).toString('base64url');
  run(ctx.db, `UPDATE subscriptions SET usage_key = ?, usage_error = NULL, ${NO_REPORT} WHERE id = ?`, key, id);
  log(ctx, 'system', 'Automatic user counts connected (a new key).', { company_id: sub.company_id, subscription_id: id });
  return { key, command: `sudo python3 deploy/release/tenant.py --tenant ${lifecycle(ctx, sub).tenant} usage-key` };
}

export function disconnectUsage(ctx, id) {
  const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
  run(ctx.db, `UPDATE subscriptions SET usage_key = NULL, usage_error = NULL, ${NO_REPORT} WHERE id = ?`, id);
  log(ctx, 'system', 'Automatic user counts disconnected.', { company_id: sub.company_id, subscription_id: id });
  return { id };
}

/** Asks the customer's system now; one automatic record per day (a second check that day replaces it). */
export async function checkUsage(ctx, id, fetchImpl = fetch) {
  const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
  if (!sub.usage_key || !sub.system_address) throw new HttpError(400, 'Automatic user counts are not connected for this customer.');
  let data = null;
  let problem = null;
  try {
    const response = await fetchImpl(`${baseOf(sub.system_address)}/jakh/usage`, { headers: { Authorization: `Bearer ${sub.usage_key}`, Accept: 'application/json' },
      redirect: 'error', signal: AbortSignal.timeout(15_000) });
    if (response.status === 401) problem = 'The system refused the key: run the usage-key command on the server again.';
    else if (response.status === 404) problem = 'The system does not offer user counts yet (it needs the JAKH release with /jakh/usage).';
    else if (!response.ok) problem = `The system answered with an error (HTTP ${response.status}).`;
    else data = await response.json();
  } catch {
    problem = 'The system could not be reached.';
  }
  if (!problem && !(Number.isInteger(data?.internal_users) && data.internal_users >= 0)) problem = 'The system gave an answer JAKH CRM does not understand.';
  if (problem) {
    run(ctx.db, 'UPDATE subscriptions SET usage_checked_at = ?, usage_error = ? WHERE id = ?', iso(ctx), problem, id);
    return { id, ok: false, problem };
  }
  const day = today(ctx);
  const note = Number.isInteger(data.active_30_days) ? `${data.active_30_days} signed in within 30 days` : null;
  run(ctx.db, "DELETE FROM usage_records WHERE subscription_id = ? AND date = ? AND source = 'automatic'", id, day);
  insert(ctx.db, 'usage_records', { subscription_id: id, date: day, active_users: data.internal_users, source: 'automatic', note, created_at: iso(ctx) });
  run(ctx.db, 'UPDATE subscriptions SET usage_checked_at = ?, usage_error = NULL WHERE id = ?', iso(ctx), id);
  const over = data.internal_users > sub.users;
  if (over && !get(ctx.db, "SELECT id FROM activities WHERE subscription_id = ? AND body LIKE 'Automatic count:%' AND substr(occurred_at, 1, 10) = ?", id, day)) {
    log(ctx, 'system', `Automatic count: ${data.internal_users} users can sign in, ${data.internal_users - sub.users} more than the ${sub.users} contracted.`, { company_id: sub.company_id, subscription_id: id });
  }
  return { id, ok: true, users: data.internal_users, contracted: sub.users, over };
}

// ---- The subscription report for AI connections ------------------------------------------------

const REPORT_AHEAD_DAYS = 399;   // the system takes at most 400 days from its own (UTC) today
const RETRY_AFTER_MS = 60 * 60 * 1000;

/**
 * What the customer's system is told: active only while the subscription is Active, until the last
 * day the agreement still owes the service without a newer payment (section 5.3: the service may be
 * suspended once an invoice is the overdue days past its due date, after 10 days' notice). The
 * earliest unpaid invoice sets it; with none, the next period's invoice, as if due its payment terms
 * after the period starts. A CRM outage never closes access early; an unpaid subscription closes on its own.
 */
export function subscriptionReport(ctx, sub) {
  if (sub.status !== 'active') return { status: 'inactive' };
  const settings = businessSettings(ctx.db);
  const grace = (Number(settings.suspension_days) || 30) + 10;
  const unpaid = get(ctx.db, "SELECT min(due_date) AS due FROM invoices WHERE subscription_id = ? AND kind = 'invoice' AND status = 'sent' AND due_date IS NOT NULL", sub.id).due;
  let until = unpaid ? addDays(unpaid, grace)
    : addDays(sub.billed_until ? addDays(sub.billed_until, 1) : sub.start_date || today(ctx), (Number(settings.payment_terms_days) || 14) + grace);
  if ((sub.non_renewal_at || !sub.auto_renew) && sub.term_end && sub.term_end < until) until = sub.term_end;   // not renewing: open to the term's last day
  const latest = addDays(today(ctx), REPORT_AHEAD_DAYS);
  return { status: 'active', valid_until: until < latest ? until : latest };
}

/** Sends the report now and records the system's answer (404: the system has no AI connections yet). */
export async function reportSubscription(ctx, id, fetchImpl = fetch) {
  const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
  if (!sub.usage_key || !sub.system_address) throw new HttpError(400, 'Connect automatic user counts first: the subscription report uses the same key.');
  const report = subscriptionReport(ctx, sub);
  let data = null;
  let problem = null;
  let state = null;
  try {
    const response = await fetchImpl(`${baseOf(sub.system_address)}/jakh/subscription`, { method: 'POST', body: JSON.stringify(report),
      headers: { Authorization: `Bearer ${sub.usage_key}`, 'Content-Type': 'application/json', Accept: 'application/json' }, redirect: 'error', signal: AbortSignal.timeout(15_000) });
    if (response.status === 404) state = 'unavailable';
    else if (response.status === 401) problem = 'The system refused the key: run the usage-key command on the server again.';
    else {
      data = await response.json().catch(() => null);
      if (response.status === 400) problem = `The system refused the report (${data?.error || 'HTTP 400'}).`;
      else if (!response.ok) problem = `The system answered with an error (HTTP ${response.status}).`;
    }
  } catch {
    problem = 'The system could not be reached.';
  }
  if (!problem && !state) {
    if (data?.ok === true && ['open', 'closed'].includes(data.mcp)) state = data.mcp;
    else problem = 'The system gave an answer JAKH CRM does not understand.';
  }
  if (problem) {
    run(ctx.db, 'UPDATE subscriptions SET mcp_checked_at = ?, mcp_error = ? WHERE id = ?', iso(ctx), problem, id);
    return { id, ok: false, problem };
  }
  run(ctx.db, 'UPDATE subscriptions SET mcp_status = ?, mcp_valid_until = ?, mcp_state = ?, mcp_checked_at = ?, mcp_error = NULL WHERE id = ?',
    report.status, report.valid_until || null, state, iso(ctx), id);
  if (state !== sub.mcp_state && (state === 'open' || sub.mcp_state === 'open')) {   // opened, or closed after being open
    log(ctx, 'system', state === 'open' ? `AI connections open in their system until ${report.valid_until}.` : 'AI connections closed in their system.',
      { company_id: sub.company_id, subscription_id: id });
  }
  return { id, ok: true, status: report.status, valid_until: report.valid_until || null, mcp: state };
}

/** Connected subscriptions the daily round reports: current ones, and ended ones until the end is confirmed. */
export function reportedSubscriptions(ctx) {
  return all(ctx.db, `SELECT subscriptions.*, companies.name FROM subscriptions JOIN companies ON companies.id = subscriptions.company_id
    WHERE subscriptions.usage_key IS NOT NULL AND subscriptions.system_address IS NOT NULL
      AND (subscriptions.status IN ('onboarding', 'active', 'paused') OR subscriptions.mcp_status IS NULL OR subscriptions.mcp_status != 'inactive')`);
}

/** Every ten minutes: a report whose state or last day changed is sent (a failed one again after an hour). */
export async function reportChangedSubscriptions(ctx, fetchImpl = fetch) {
  let sent = 0;
  for (const sub of reportedSubscriptions(ctx)) {
    const report = subscriptionReport(ctx, sub);
    if (report.status === sub.mcp_status && (report.valid_until || null) === sub.mcp_valid_until) continue;
    if (sub.mcp_error && sub.mcp_checked_at && ctx.now - Date.parse(sub.mcp_checked_at) < RETRY_AFTER_MS) continue;
    await reportSubscription(ctx, sub.id, fetchImpl).catch(() => null);
    sent += 1;
  }
  return { sent };
}
