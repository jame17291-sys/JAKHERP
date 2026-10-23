// Automatic user counts: once a day the CRM asks each connected customer system
// (its /jakh/usage, with a key only that system's ERP knows the SHA-256 of) how many
// people can sign in, and records it next to what the contract allows.
import { randomBytes } from 'node:crypto';
import { get, insert, run } from './db.mjs';
import { iso, log, need, today } from './common.mjs';
import { lifecycle } from './lifecycle.mjs';
import { HttpError } from './validate.mjs';

const baseOf = address => `https://${String(address).replace(/^https?:\/\//, '').replace(/\/+$/, '')}`;

export function connectUsage(ctx, id) {
  const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
  if (!sub.system_address) throw new HttpError(400, 'Add the system address first (Edit → System address).');
  const key = randomBytes(32).toString('base64url');
  run(ctx.db, 'UPDATE subscriptions SET usage_key = ?, usage_error = NULL WHERE id = ?', key, id);
  log(ctx, 'system', 'Automatic user counts connected (a new key).', { company_id: sub.company_id, subscription_id: id });
  return { key, command: `sudo python3 deploy/release/tenant.py --tenant ${lifecycle(ctx, sub).tenant} usage-key` };
}

export function disconnectUsage(ctx, id) {
  const sub = need(get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', id), 'customer subscription');
  run(ctx.db, 'UPDATE subscriptions SET usage_key = NULL, usage_error = NULL WHERE id = ?', id);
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
