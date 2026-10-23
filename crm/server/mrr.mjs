// Monthly recurring revenue history: after anything that can change a
// subscription's monthly amount, the new amount (US cents, AED at the peg) is
// compared with the last recorded one and the difference is kept as an event.
import { get, insert } from './db.mjs';
import { iso, today } from './common.mjs';
import { BILLED_SUBSCRIPTION_STATUSES, monthlyCents, toUsdCents } from './domain.mjs';

export const MRR_KINDS = { new: 'New', reactivation: 'Back', expansion: 'More users or price', contraction: 'Fewer users or price', pause: 'Paused', churn: 'Ended' };

export function usdMrr(sub) {
  return BILLED_SUBSCRIPTION_STATUSES.includes(sub.status) ? toUsdCents(monthlyCents(sub.users, sub.price_cents), sub.currency) : 0;
}

export function syncMrr(ctx, subscriptionId, day = today(ctx)) {
  const sub = get(ctx.db, 'SELECT * FROM subscriptions WHERE id = ?', subscriptionId);
  if (!sub) return null;
  const last = get(ctx.db, 'SELECT usd_after_cents FROM mrr_events WHERE subscription_id = ? ORDER BY day DESC, id DESC LIMIT 1', subscriptionId);
  const before = last?.usd_after_cents ?? 0;
  const after = usdMrr(sub);
  if (before === after) return null;
  const kind = before === 0 ? (last ? 'reactivation' : 'new') : after === 0 ? (sub.status === 'paused' ? 'pause' : 'churn') : after > before ? 'expansion' : 'contraction';
  return insert(ctx.db, 'mrr_events', { subscription_id: subscriptionId, company_id: sub.company_id, day, kind, usd_before_cents: before, usd_after_cents: after, created_at: iso(ctx) });
}
