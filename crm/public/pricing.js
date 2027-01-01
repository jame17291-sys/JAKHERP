// JAKH ERP software prices: the website's user packs (owner decision, 15 November 2026;
// website/scripts/commercial-offer.mjs). Every app is in every pack; only the number of users
// changes the price. Google Cloud hosting is separate and is paid to Google directly.
// Shared by the server and the browser. tests/pricing.test.mjs fails if this table or
// packQuote ever disagrees with the website's.
export const PACK_CURRENCY = 'USD';
// Customers can be charged in dirhams: the same packs at the fixed rate of 3.6725 to the dollar, so the
// $12 user is AED 44.07. The website shows US dollars.
export const PACK_RATES = Object.freeze({ USD: 1, AED: 3.6725 });
export const LIST_RATE_USD = 12;
export const PACK_MAX_USERS = 250;

export const USER_PACKS = Object.freeze([
  Object.freeze({ id: 'starter', users: 10, rate: 12, price: null, name: ['Starter', 'البداية'] }),
  Object.freeze({ id: 'team', users: 25, rate: 10, price: 250, name: ['Team', 'الفريق'] }),
  Object.freeze({ id: 'company', users: 100, rate: 8, price: 800, name: ['Company', 'الشركة'] }),
  Object.freeze({ id: 'group', users: 250, rate: 6, price: 1500, name: ['Group', 'المجموعة'] }),
]);

export function packTotal(pack, users) {
  return pack.price === null ? users * pack.rate : pack.price + Math.max(0, users - pack.users) * pack.rate;
}

/** As on the website: the cheapest pack for this many users: { pack, total, perUser }, { contact: true } above 250, or null. */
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

/**
 * The same price as OPS records it: users × price per user (USD cents). A pack's users are what the
 * customer pays for and may use, so 22 users (cheaper as the 25-user Team pack) are 25 users at $10.
 * { contact: true } above 250 users (priced on request), null for no valid number of users.
 */
export function packTerms(users, currency = PACK_CURRENCY) {
  const quote = packQuote(users);
  if (!quote || quote.contact) return quote;
  const { pack, total } = quote;
  const seats = pack.price === null ? users : Math.max(users, pack.users);
  if (seats * pack.rate !== total) return null;   // never a figure other than the website's
  if (!Object.hasOwn(PACK_RATES, currency)) return null;
  const price = Math.round(pack.rate * 100 * PACK_RATES[currency]);
  return { pack, users: seats, price_cents: price, monthly_cents: seats * price };
}

/** The pack a saved price is, or null: in its currency, exactly that pack's users and rate. Older prices are not packs. */
export function packOf(users, priceCents, currency) {
  const terms = packTerms(users, currency);
  return terms && !terms.contact && terms.users === users && terms.price_cents === priceCents ? terms.pack : null;
}

/** The list price per user without a number of users yet, in the currency's minor units; null for another currency. */
export const listRate = currency => (Object.hasOwn(PACK_RATES, currency) ? Math.round(LIST_RATE_USD * 100 * PACK_RATES[currency]) : null);

/** "Team pack" / "باقة الفريق", as on the website. */
export function packName(pack, language = 'en') {
  return language === 'ar' ? `باقة ${pack.name[1]}` : `${pack.name[0]} pack`;
}
