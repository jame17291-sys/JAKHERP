// Browser-safe metadata only. Full article bodies are loaded per page at build time.
import routeData from './content/route-data.json' with { type: 'json' };

export const ORIGIN = 'https://jakh.net';
// Sign-in links (owner, 23 October 2026): customers sign in to the JAKH customer portal; the footer
// keeps two small links, to JAKH's own CRM and to the demo ERP for leads given a demo account.
// jakh.net/web/login itself forwards to demo.jakh.net, so old bookmarks keep working.
export const SIGN_IN_HREFS = Object.freeze({
  portal: 'https://my.jakh.net/portal/', ops: 'https://ops.jakh.net/', demo: 'https://demo.jakh.net/web/login',
});
// JAKH's own channels: the footer links them, and the search data ties them to jakh.net. Company accounts only: never the
// owner's personal profiles (owner, 15 November 2026).
export const COMPANY_PROFILES = Object.freeze(['https://www.youtube.com/@JAKHERP', 'https://www.tiktok.com/@erpjakh']);
export const LOCALES = Object.freeze(['en', 'ar']);
export const ROUTES = Object.freeze(routeData.map(route => Object.freeze({ ...route })));
const byPath = new Map(ROUTES.map(route => [route.path, route]));
const byId = new Map(ROUTES.map(route => [route.id, route]));

if (ROUTES.length !== 72 || byPath.size !== ROUTES.length || byId.size !== ROUTES.length) {
  throw new Error('Expected 72 unique canonical marketing pages.');
}
for (const route of ROUTES) {
  if (!LOCALES.includes(route.locale) || !new RegExp(`^/${route.locale}/(?:[a-z0-9-]+/)*$`).test(route.path)
      || route.id !== `${route.locale}.${route.key}`
      || !route.title || !route.description || !byId.has(`${route.locale === 'en' ? 'ar' : 'en'}.${route.key}`)) {
    throw new Error(`Invalid paired public route: ${route.id}`);
  }
}

export function resolvePage(pathname) { return byPath.get(pathname) ?? null; }
export function pageById(id) { return byId.get(id) ?? null; }
export function alternateFor(route, locale = route.locale === 'en' ? 'ar' : 'en') {
  return byId.get(`${locale}.${route.key}`) ?? null;
}

const aliases = new Map([['/', '/en/'], ['/index.html', '/en/']]);
for (const route of ROUTES) {
  aliases.set(route.path.slice(0, -1), route.path);
  aliases.set(`${route.path}index.html`, route.path);
}
// Retired page (owner, 27 November 2026: no "what's new" category). Its old addresses forward to the
// Platform page so bookmarks and search results keep working.
for (const locale of LOCALES) {
  for (const from of [`/${locale}/whats-new`, `/${locale}/whats-new/`, `/${locale}/whats-new/index.html`]) aliases.set(from, `/${locale}/platform/`);
}
// Retired country pages (owner, 29 December 2026: no Countries menu and no country pages). Their old
// addresses forward to the homepage in the same language, the page that names the same markets.
export const RETIRED_COUNTRY_PAGES = Object.freeze(['gcc-contractors', 'saudi-arabia', 'egypt', 'middle-east']);
for (const locale of LOCALES) for (const page of RETIRED_COUNTRY_PAGES) {
  for (const from of [`/${locale}/${page}`, `/${locale}/${page}/`, `/${locale}/${page}/index.html`]) aliases.set(from, `/${locale}/`);
}
// Retired Solutions overview (owner, 29 December 2026: merged into Platform). Its five workflow pages keep their addresses.
for (const locale of LOCALES) {
  for (const from of [`/${locale}/solutions`, `/${locale}/solutions/`, `/${locale}/solutions/index.html`]) aliases.set(from, `/${locale}/platform/`);
}
export const REDIRECTS = Object.freeze([...aliases].map(([from, to]) => Object.freeze({ from, to, status: 308 })));
export function redirectFor(pathname) { return aliases.get(pathname) ?? null; }
export function pageFile(route) { return `${route.path.slice(1)}index.html`; }
export function isMarketingNamespace(pathname) { return /^\/(?:en|ar)(?:\/|$)/.test(pathname); }

// Build consumers (Node serving, gateway mapping and sitemap) derive from this registry.
export function publicRouteManifest() {
  return {
    schema: 1, origin: ORIGIN, signInHrefs: { ...SIGN_IN_HREFS },
    pages: ROUTES.map(route => ({ id: route.id, path: route.path, locale: route.locale, file: pageFile(route) })),
    redirects: REDIRECTS.map(route => ({ ...route })),
    marketingNamespaces: ['/en/', '/ar/'], unknownMarketingStatus: 404,
  };
}
