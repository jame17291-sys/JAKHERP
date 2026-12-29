import { ORIGIN, alternateFor, pageById, ROUTES } from './site-routes.mjs';
import { LOWEST_PACK_RATE_USD, SOFTWARE_PRICE_USD, SOFTWARE_PRICE_UNIT, USER_PACKS } from './commercial-offer.mjs';
import { copy } from '../src/site-copy.js';
import { guideCovers } from '../src/guide-covers.js';
import { pageLabel } from '../src/page-labels.js';

export const escapeHtml = value => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const jsonForHtml = value => JSON.stringify(value).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
export const canonicalFor = route => ORIGIN + route.path;

// R21 (1 December 2026): the site icon, declared on every page so search results and browser tabs
// show JAKH's own mark. Files live under /assets/, which the gateway already routes to the website.
export const SITE_ICONS = Object.freeze({ svg: '/assets/jakh-icon.svg', png: '/assets/jakh-icon-192.png', apple: '/assets/jakh-icon-180.png' });
export const iconLinks = () => `<link rel="icon" href="${SITE_ICONS.svg}" type="image/svg+xml"/>`
  + `<link rel="icon" href="${SITE_ICONS.png}" type="image/png" sizes="192x192"/>`
  + `<link rel="apple-touch-icon" href="${SITE_ICONS.apple}"/>`;

// Social previews: each guide shares its own cover (1200 x 630 PNG made from the guide's SVG cover);
// every other page shares the general product preview.
const DEFAULT_SHARE = Object.freeze({ path: '/assets/jakh-construction-erp-preview.png',
  alt: { en: 'JAKH construction ERP: costs, certificates and variations', ar: 'JAKH ERP \u0644\u0644\u0645\u0642\u0627\u0648\u0644\u0627\u062a: \u0627\u0644\u062a\u0643\u0644\u0641\u0629 \u0648\u0627\u0644\u0645\u0633\u062a\u062e\u0644\u0635\u0627\u062a \u0648\u0627\u0644\u062a\u063a\u064a\u064a\u0631\u0627\u062a' } });
export const shareImagePath = slug => `/assets/share-${slug}.png`;
export function shareImage(route) {
  const cover = route.kind === 'article' ? guideCovers[route.key] : null;
  return cover ? { url: ORIGIN + shareImagePath(route.articleSlug), alt: cover.alt[route.locale] }
    : { url: ORIGIN + DEFAULT_SHARE.path, alt: DEFAULT_SHARE.alt[route.locale] };
}

// JAKH's own channels, so search engines can tie them to jakh.net. Company accounts only: never the
// owner's personal profiles (owner, 15 November 2026).
export const COMPANY_PROFILES = Object.freeze(['https://www.youtube.com/@JAKHERP', 'https://www.tiktok.com/@erpjakh']);

// The breadcrumb trail uses the same short labels as the visible breadcrumbs, not each page's search title.
function breadcrumbs(route) {
  const labels = copy[route.locale];
  const trail = [{ name: labels.home, item: canonicalFor(pageById(`${route.locale}.home`)) }];
  if (route.kind === 'article') trail.push({ name: labels.resources, item: canonicalFor(pageById(`${route.locale}.resources`)) });
  if (route.kind === 'partner-agreement') trail.push({ name: labels.partners, item: canonicalFor(pageById(`${route.locale}.partners`)) });
  if (route.kind === 'workflow') trail.push({ name: labels.solutions, item: canonicalFor(pageById(`${route.locale}.solutions`)) });
  if (route.key !== 'home') trail.push({ name: pageLabel(route), item: canonicalFor(route) });
  return trail.map((crumb, i) => ({ '@type': 'ListItem', position: i + 1, ...crumb }));
}

export function structuredData(route) {
  const canonical = canonicalFor(route);
  const organization = `${ORIGIN}/#organization`, website = `${ORIGIN}/#website`;
  const graph = [
    { '@type': 'Organization', '@id': organization, name: 'JAKH Enterprises', alternateName: ['JAKH', 'JAKH ERP'], url: ORIGIN, logo: `${ORIGIN}/assets/jakh-brand.svg`, sameAs: [...COMPANY_PROFILES], contactPoint: { '@type': 'ContactPoint', contactType: 'sales and enquiries', url: `${ORIGIN}/${route.locale}/contact/`, availableLanguage: ['English','Arabic'] } },
    { '@type': 'SoftwareApplication', '@id': `${ORIGIN}/#software`, name: 'JAKH ERP', applicationCategory: 'BusinessApplication', operatingSystem: 'Web browser', url: `${ORIGIN}/${route.locale}/platform/`, description: 'Construction ERP for estimating, project budgets, procurement, materials, plant, certificates, variations, portals and cost reporting, in English and Arabic.', inLanguage: ['en','ar'], screenshot: `${ORIGIN}/assets/product-portfolio-20261115-1280.webp`, publisher: { '@id': organization }, featureList: ['BOQ estimating','Estimate-to-project handover','Procurement and material lifecycle','Plant, equipment and fleet','Certificates and retention','Variations and cost forecasting','Supplier, consultant, subcontractor and client portals','Quality, HSE and document control','Excel import with review','HR, payroll and WPS','Multi-company management','English and Arabic RTL interface'] },
    { '@type': 'WebSite', '@id': website, name: 'JAKH ERP', alternateName: 'JAKH construction ERP', url: ORIGIN, inLanguage: ['en', 'ar'], publisher: { '@id': organization } },
    { '@type': 'WebPage', '@id': `${canonical}#webpage`, url: canonical, name: route.title,
      description: route.description, inLanguage: route.locale, isPartOf: { '@id': website }, breadcrumb: { '@id': `${canonical}#breadcrumb` } },
    { '@type': 'BreadcrumbList', '@id': `${canonical}#breadcrumb`, itemListElement: breadcrumbs(route) },
  ];
  // Publish the confirmed offer where its scope and separate hosting charge are
  // explained visibly. A unit price does not establish a billing commitment.
  if (route.kind === 'pricing') {
    graph.find(item => item['@type'] === 'SoftwareApplication').offers = {
      '@type': 'AggregateOffer', url: canonical, lowPrice: LOWEST_PACK_RATE_USD, highPrice: SOFTWARE_PRICE_USD,
      priceCurrency: 'USD', offerCount: USER_PACKS.length,
      name: route.locale === 'ar'
        ? `من ${SOFTWARE_PRICE_USD} إلى ${LOWEST_PACK_RATE_USD} دولارات أمريكية لكل مستخدم شهريًا بحسب الباقة، وجميع التطبيقات مشمولة`
        : `$${SOFTWARE_PRICE_USD} down to $${LOWEST_PACK_RATE_USD} USD ${SOFTWARE_PRICE_UNIT} by user pack, all apps included`,
      description: route.locale === 'ar'
        ? 'تشمل كل باقة جميع التطبيقات ويختلف السعر بعدد المستخدمين فقط. الاستضافة منفصلة: تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله.'
        : 'Every user pack includes all apps; only the number of users changes the price. Hosting is separate: Google bills your company directly for the server, and JAKH runs it.',
    };
  }
  if (route.kind === 'article') {
    graph.push({ '@type': 'BlogPosting', '@id': `${canonical}#article`, headline: route.title,
      description: route.description, inLanguage: route.locale, image: shareImage(route).url,
      mainEntityOfPage: { '@id': `${canonical}#webpage` }, publisher: { '@id': organization } });
  }
  // Company name from the owner (15 December 2026). No invented author/reviewer, publish date,
  // reviews, customers, licence number, address or phone.
  return { '@context': 'https://schema.org', '@graph': graph };
}

export function pageHead(route) {
  const url = canonicalFor(route), title = /JAKH/i.test(route.title) ? route.title : `${route.title} | JAKH ERP`, share = shareImage(route);
  const links = ['en', 'ar'].map(locale => `<link rel="alternate" hreflang="${locale}" href="${canonicalFor(alternateFor(route, locale))}"/>`);
  links.push(`<link rel="alternate" hreflang="x-default" href="${canonicalFor(alternateFor(route, 'en'))}"/>`);
  return `<title>${escapeHtml(title)}</title><meta name="description" content="${escapeHtml(route.description)}"/>${iconLinks()}`
    + `<meta name="robots" content="index, follow"/><link rel="canonical" href="${url}"/>${links.join('')}`
    + `<meta property="og:url" content="${url}"/><meta property="og:type" content="${route.kind === 'article' ? 'article' : 'website'}"/>`
    + `<meta property="og:title" content="${escapeHtml(title)}"/><meta property="og:description" content="${escapeHtml(route.description)}"/>`
    + '<meta property="og:site_name" content="JAKH ERP"/>'
    + `<meta property="og:locale" content="${route.locale === 'ar' ? 'ar_AE' : 'en_GB'}"/><meta property="og:locale:alternate" content="${route.locale === 'ar' ? 'en_GB' : 'ar_AE'}"/>`
    + `<meta property="og:image" content="${share.url}"/><meta property="og:image:width" content="1200"/><meta property="og:image:height" content="630"/><meta property="og:image:alt" content="${escapeHtml(share.alt)}"/>`
    + `<meta name="twitter:card" content="summary_large_image"/><meta name="twitter:title" content="${escapeHtml(title)}"/><meta name="twitter:description" content="${escapeHtml(route.description)}"/><meta name="twitter:image" content="${share.url}"/>`
    + `<script type="application/ld+json">${jsonForHtml(structuredData(route))}</script>`;
}

export function sitemapXml() {
  return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    + ROUTES.map(route => `  <url><loc>${canonicalFor(route)}</loc>`
      + ['en', 'ar', 'x-default'].map(locale => `<xhtml:link rel="alternate" hreflang="${locale}" href="${canonicalFor(alternateFor(route, locale === 'x-default' ? 'en' : locale))}"/>`).join('')
      + '</url>').join('\n') + '\n</urlset>\n';
}

export const robotsTxt = 'User-agent: *\nAllow: /\nDisallow: /web\nDisallow: /jakh\nDisallow: /api\nSitemap: https://jakh.net/sitemap.xml\n';
