import { ORIGIN, alternateFor, pageById, ROUTES } from './site-routes.mjs';
import { LOWEST_PACK_RATE_USD, SOFTWARE_PRICE_USD, SOFTWARE_PRICE_UNIT, USER_PACKS } from './commercial-offer.mjs';

export const escapeHtml = value => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const jsonForHtml = value => JSON.stringify(value).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
export const canonicalFor = route => ORIGIN + route.path;

function breadcrumbs(route) {
  const home = pageById(`${route.locale}.home`);
  const parents = [home];
  if (route.kind === 'article') parents.push(pageById(`${route.locale}.resources`));
  if (route.kind === 'workflow') parents.push(pageById(`${route.locale}.solutions`));
  if (route.key !== 'home') parents.push(route);
  return parents.map((page, i) => ({ '@type': 'ListItem', position: i + 1, name: page.title, item: canonicalFor(page) }));
}

export function structuredData(route) {
  const canonical = canonicalFor(route);
  const organization = `${ORIGIN}/#organization`, website = `${ORIGIN}/#website`;
  const graph = [
    { '@type': 'Organization', '@id': organization, name: 'JAKH ERP', url: ORIGIN, logo: `${ORIGIN}/assets/jakh-brand.svg`, contactPoint: { '@type': 'ContactPoint', contactType: 'sales and enquiries', url: `${ORIGIN}/${route.locale}/contact/`, availableLanguage: ['English','Arabic'] } },
    { '@type': 'SoftwareApplication', '@id': `${ORIGIN}/#software`, name: 'JAKH ERP', applicationCategory: 'BusinessApplication', operatingSystem: 'Web browser', url: `${ORIGIN}/${route.locale}/platform/`, description: 'Construction ERP for estimating, project budgets, procurement, materials, plant, certificates, variations, portals and cost reporting, in English and Arabic.', inLanguage: ['en','ar'], screenshot: `${ORIGIN}/assets/product-portfolio-20261115-1280.webp`, publisher: { '@id': organization }, featureList: ['BOQ estimating','Estimate-to-project handover','Procurement and material lifecycle','Plant, equipment and fleet','Certificates and retention','Variations and cost forecasting','Supplier, consultant, subcontractor and client portals','Quality, HSE and document control','Excel import with review','HR, payroll and WPS','Multi-company management','English and Arabic RTL interface'] },
    { '@type': 'WebSite', '@id': website, name: 'JAKH ERP', url: ORIGIN, inLanguage: ['en', 'ar'], publisher: { '@id': organization } },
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
        ? 'تشمل كل باقة جميع التطبيقات ويختلف السعر بعدد المستخدمين فقط. استضافة Google Cloud منفصلة، وتُحدد متطلباتها وتكلفتها لكل مشروع وتُدفع مباشرة إلى Google.'
        : 'Every user pack includes all apps; only the number of users changes the price. Google Cloud hosting is separate, with requirements and cost discussed per project and paid directly to Google.',
    };
  }
  if (route.kind === 'article') {
    graph.push({ '@type': 'BlogPosting', '@id': `${canonical}#article`, headline: route.title,
      description: route.description, inLanguage: route.locale, mainEntityOfPage: { '@id': `${canonical}#webpage` }, publisher: { '@id': organization } });
  }
  // No invented author/reviewer, publish date, reviews, customers or legal identity.
  return { '@context': 'https://schema.org', '@graph': graph };
}

export function pageHead(route) {
  const url = canonicalFor(route), title = /JAKH/i.test(route.title) ? route.title : `${route.title} | JAKH ERP`;
  const links = ['en', 'ar'].map(locale => `<link rel="alternate" hreflang="${locale}" href="${canonicalFor(alternateFor(route, locale))}"/>`);
  links.push(`<link rel="alternate" hreflang="x-default" href="${canonicalFor(alternateFor(route, 'en'))}"/>`);
  return `<title>${escapeHtml(title)}</title><meta name="description" content="${escapeHtml(route.description)}"/>`
    + `<meta name="robots" content="index, follow"/><link rel="canonical" href="${url}"/>${links.join('')}`
    + `<meta property="og:url" content="${url}"/><meta property="og:type" content="${route.kind === 'article' ? 'article' : 'website'}"/>`
    + `<meta property="og:title" content="${escapeHtml(title)}"/><meta property="og:description" content="${escapeHtml(route.description)}"/>`
    + '<meta property="og:site_name" content="JAKH ERP"/>'
    + `<meta property="og:locale" content="${route.locale === 'ar' ? 'ar_AE' : 'en_GB'}"/><meta property="og:locale:alternate" content="${route.locale === 'ar' ? 'en_GB' : 'ar_AE'}"/>`
    + `<meta property="og:image" content="${ORIGIN}/assets/jakh-construction-erp-preview.png"/><meta property="og:image:width" content="1200"/><meta property="og:image:height" content="630"/><meta property="og:image:alt" content="${escapeHtml(route.locale === 'ar' ? 'JAKH ERP للمقاولات: التكلفة والمستخلصات والتغييرات' : 'JAKH construction ERP: costs, certificates and variations')}"/>`
    + `<meta name="twitter:card" content="summary_large_image"/><meta name="twitter:title" content="${escapeHtml(title)}"/><meta name="twitter:description" content="${escapeHtml(route.description)}"/><meta name="twitter:image" content="${ORIGIN}/assets/jakh-construction-erp-preview.png"/>`
    + `<script type="application/ld+json">${jsonForHtml(structuredData(route))}</script>`;
}

export function sitemapXml() {
  return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    + ROUTES.map(route => `  <url><loc>${canonicalFor(route)}</loc>`
      + ['en', 'ar', 'x-default'].map(locale => `<xhtml:link rel="alternate" hreflang="${locale}" href="${canonicalFor(alternateFor(route, locale === 'x-default' ? 'en' : locale))}"/>`).join('')
      + '</url>').join('\n') + '\n</urlset>\n';
}

export const robotsTxt = 'User-agent: *\nAllow: /\nDisallow: /web\nDisallow: /jakh\nDisallow: /api\nSitemap: https://jakh.net/sitemap.xml\n';
