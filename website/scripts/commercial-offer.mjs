// Owner-confirmed software offer. Hosting is a separate Google Cloud charge.
// User packs (owner decisions, 15 November 2026: packs, then $12 down to $6): every app is included in every pack; only the
// number of users changes the price. Up to 10 users pay the list price per user. Users above a
// pack's size cost that pack's per-user rate, and the customer is always billed whichever pack
// total is cheaper. More than 250 users: priced on request (no published figure).
export const SOFTWARE_PRICE_USD = 12;
export const SOFTWARE_PRICE_UNIT = 'per user per month';
export const LOWEST_PACK_RATE_USD = 6;
export const PACK_MAX_USERS = 250;

export const USER_PACKS = Object.freeze([
  Object.freeze({ id: 'starter', users: 10, rate: 12, price: null, name: ['Starter', 'البداية'] }),
  Object.freeze({ id: 'team', users: 25, rate: 10, price: 250, name: ['Team', 'الفريق'] }),
  Object.freeze({ id: 'company', users: 50, rate: 9, price: 450, name: ['Company', 'الشركة'] }),
  Object.freeze({ id: 'enterprise', users: 100, rate: 8, price: 800, name: ['Enterprise', 'المؤسسة'] }),
  Object.freeze({ id: 'group', users: 250, rate: 6, price: 1500, name: ['Group', 'المجموعة'] }),
]);

function packTotal(pack, users) {
  return pack.price === null ? users * pack.rate : pack.price + Math.max(0, users - pack.users) * pack.rate;
}

/** The cheapest pack for this many users: { pack, total, perUser }, { contact: true } above 250, or null. */
export function packQuote(users) {
  if (!Number.isSafeInteger(users) || users <= 0) return null;
  if (users > PACK_MAX_USERS) return { contact: true };
  let best = null;
  for (const pack of USER_PACKS) {
    const total = packTotal(pack, users);
    if (!best || total <= best.total) best = { pack, total };   // a tie goes to the bigger pack
  }
  return { pack: best.pack, total: best.total, perUser: Math.round(best.total / users * 100) / 100 };
}

/** Monthly software subscription in USD for 1 to 250 users; null otherwise. */
export function monthlySoftwareEstimate(users) {
  const quote = packQuote(users);
  return quote && !quote.contact ? quote.total : null;
}
