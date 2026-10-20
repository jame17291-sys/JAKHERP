// Browser-safe metadata only. Full article bodies are loaded per page at build time.
import routeData from './content/route-data.json' with { type: 'json' };

export const ORIGIN = 'https://jakh.net';
export const NATIVE_SIGN_IN_HREF = 'https://jakh.net/web/login?login_version=20261016-csrf2';
export const LOCALES = Object.freeze(['en', 'ar']);
export const ROUTES = Object.freeze(routeData.map(route => Object.freeze({ ...route })));
const byPath = new Map(ROUTES.map(route => [route.path, route]));
const byId = new Map(ROUTES.map(route => [route.id, route]));

if (ROUTES.length !== 56 || byPath.size !== ROUTES.length || byId.size !== ROUTES.length) {
  throw new Error('Expected 56 unique canonical marketing pages.');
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
export const REDIRECTS = Object.freeze([...aliases].map(([from, to]) => Object.freeze({ from, to, status: 308 })));
export function redirectFor(pathname) { return aliases.get(pathname) ?? null; }
export function pageFile(route) { return `${route.path.slice(1)}index.html`; }
export function isMarketingNamespace(pathname) { return /^\/(?:en|ar)(?:\/|$)/.test(pathname); }

// Build consumers (Node serving, gateway mapping and sitemap) derive from this registry.
export function publicRouteManifest() {
  return {
    schema: 1, origin: ORIGIN, nativeSignInHref: NATIVE_SIGN_IN_HREF,
    pages: ROUTES.map(route => ({ id: route.id, path: route.path, locale: route.locale, file: pageFile(route) })),
    redirects: REDIRECTS.map(route => ({ ...route })),
    marketingNamespaces: ['/en/', '/ar/'], unknownMarketingStatus: 404,
  };
}
