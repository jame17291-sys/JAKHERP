import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { ROUTES, REDIRECTS, SIGN_IN_HREFS, resolvePage, redirectFor, pageFile, alternateFor, publicRouteManifest } from './site-routes.mjs';
import { LOWEST_PACK_RATE_USD, SOFTWARE_PRICE_USD, USER_PACKS } from './commercial-offer.mjs';
import { loadPage } from './page-content.mjs';
import { pageHead, sitemapXml, structuredData, escapeHtml } from './page-seo.mjs';
import { prerenderAll, renderDocument } from './prerender.mjs';

const template = '<!doctype html><html lang="en" dir="ltr"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width"/><title>Old</title><meta name="description" content="Old"/><link rel="canonical" href="https://jakh.net/"/><link rel="alternate" hreflang="ar" href="https://jakh.net/ar/"/><script type="module" src="/assets/app-Abcd1234.js"></script><link rel="stylesheet" href="/assets/app-Abcd1234.css"/></head><body><div id="root"></div></body></html>';

test('72 real paired routes, only equivalent aliases and exact native login', () => {
  assert.equal(ROUTES.length, 72);
  for (const locale of ['en', 'ar']) {
    assert.equal(ROUTES.filter(route => route.locale === locale).length, 36);
    assert.equal(ROUTES.filter(route => route.locale === locale && route.kind === 'workflow').length, 5);
    assert.equal(ROUTES.filter(route => route.locale === locale && route.kind === 'article').length, 10);
  }
  for (const route of ROUTES) {
    assert.equal(resolvePage(route.path), route);
    assert.equal(alternateFor(alternateFor(route)), route);
    assert.equal(alternateFor(route).key, route.key);
    assert.ok(route.description && route.title && !route.path.includes('#'));
  }
  assert.equal(REDIRECTS.length, 182);
  for (const alias of REDIRECTS) {
    assert.ok(resolvePage(alias.to));
    assert.equal(alias.status, 308);
    assert.ok(alias.from === '/' || alias.from === '/index.html' || /^\/(en|ar)\/whats-new(\/|\/index\.html)?$/.test(alias.from) && /^\/(en|ar)\/platform\/$/.test(alias.to)
      || /^\/(en|ar)\/solutions(\/|\/index\.html)?$/.test(alias.from) && alias.to === `${alias.from.slice(0, 4)}platform/`
      || /^\/(en|ar)\/(gcc-contractors|saudi-arabia|egypt|middle-east)(\/|\/index\.html)?$/.test(alias.from) && alias.to === alias.from.slice(0, 4)
      || alias.from === alias.to.slice(0, -1) || alias.from === `${alias.to}index.html`);
  }
  for (const path of ['/web/login', '/jakh', '/mind-lab', '/tendering/', '/en/missing/']) {
    assert.equal(resolvePage(path), null);
    assert.equal(REDIRECTS.find(alias => alias.from === path), undefined);
  }
  assert.deepEqual({ ...SIGN_IN_HREFS }, { portal: 'https://my.jakh.net/portal/', ops: 'https://ops.jakh.net/', demo: 'https://demo.jakh.net/web/login' });
  const manifest = publicRouteManifest();
  assert.equal(manifest.pages.length, 72);
  assert.equal(manifest.redirects.length, 182);
  assert.deepEqual(manifest.pages, ROUTES.map(route => ({ id: route.id, path: route.path, locale: route.locale, file: pageFile(route) })));
});

test('pricing and about have genuine paired routes, aliases and route-specific metadata', async () => {
  for (const locale of ['en', 'ar']) {
    for (const key of ['pricing', 'about']) {
      const route = resolvePage(`/${locale}/${key}/`);
      assert.equal(route.id, `${locale}.${key}`);
      assert.equal(route.kind, key);
      assert.equal(route.key, key);
      assert.equal(alternateFor(route).path, `/${locale === 'en' ? 'ar' : 'en'}/${key}/`);
      assert.equal(redirectFor(`/${locale}/${key}`), route.path);
      assert.equal(redirectFor(`/${locale}/${key}/index.html`), route.path);
      assert.equal(pageFile(route), `${locale}/${key}/index.html`);
      const page = await loadPage(route);
      assert.equal(page.article, null);
      assert.equal(page.workflow, null);
      assert.equal(page.id, route.id);
      if (key === 'pricing') {
        assert.match(route.title, /12/);
        assert.match(route.description, locale === 'en' ? /Hosting is separate, billed to your company by Google/ : /الاستضافة منفصلة وتُصدر Google فاتورتها لشركتك/);
        assert.match(route.description, locale === 'en' ? /Every app is included/ : /جميع التطبيقات مشمولة/);
      } else {
        assert.match(route.title, /JAKH/);
        assert.notEqual(route.description, resolvePage(`/${locale}/`).description);
      }
    }
  }
  assert.equal(new Set(ROUTES.map(route => route.title)).size, 72);
  assert.equal(new Set(ROUTES.map(route => route.description)).size, 72);
});

test('article pairs contain substantive source-linked content without invented editorial identity', async () => {
  for (const route of ROUTES.filter(route => route.kind === 'article')) {
    const page = await loadPage(route);
    assert.equal(page.article.language, route.locale);
    assert.equal(page.article.title, route.title);
    assert.ok(page.article.sections.length >= 5);
    assert.ok(page.article.sections.some(section => section.bullets?.length >= 4));
    assert.ok(page.article.sourceLinks.every(source => source.url.startsWith('https://')));
    const graph = structuredData(route)['@graph'];
    assert.equal(graph.find(item => item['@type'] === 'BlogPosting').inLanguage, route.locale);
    for (const field of ['author', 'reviewedBy', 'datePublished', 'dateModified', 'aggregateRating', 'offers']) {
      assert.ok(!JSON.stringify(graph).includes(`"${field}"`));
    }
  }
  const home = await loadPage(resolvePage('/en/'));
  assert.equal(home.article, null);
  assert.ok(!JSON.stringify(home).includes('sourceLinks'));
  for (const route of ROUTES.filter(route => route.kind === 'workflow')) {
    const { workflow } = await loadPage(route);
    assert.equal(typeof workflow.title, 'string');
    assert.ok(workflow.capabilities.length >= 3);
    assert.ok(!JSON.stringify(workflow).includes('addons/'));
    if (route.locale === 'ar') assert.match(workflow.capabilities.join(' '), /[\u0600-\u06ff]/);
  }
});

test('each head has one clean self-canonical, reciprocal language versions and truthful schema', () => {
  const sitemap = sitemapXml();
  assert.equal((sitemap.match(/<url>/g) || []).length, 72);
  assert.ok(!sitemap.includes('<lastmod>'));
  assert.ok(!sitemap.includes('/web/login'));
  assert.ok(!sitemap.includes('/downloads/'));
  for (const route of ROUTES) {
    const head = pageHead(route);
    assert.equal((head.match(/<title>/g) || []).length, 1);
    assert.equal((head.match(/rel="canonical"/g) || []).length, 1);
    assert.ok(head.includes(`rel="canonical" href="https://jakh.net${route.path}"`));
    for (const locale of ['en', 'ar']) assert.ok(head.includes(`hreflang="${locale}" href="https://jakh.net${alternateFor(route, locale).path}"`));
    assert.ok(head.includes(`hreflang="x-default" href="https://jakh.net${alternateFor(route, 'en').path}"`));
    assert.ok(sitemap.includes(`<loc>https://jakh.net${route.path}</loc>`));
  }
});

test('pricing schema describes only the confirmed software unit price and separates hosting', () => {
  for (const route of ROUTES) {
    const graph = structuredData(route)['@graph'];
    const software = graph.find(item => item['@type'] === 'SoftwareApplication');
    const serialized = JSON.stringify(graph);
    for (const field of ['aggregateRating', 'review', 'reviewedBy', 'customer', 'founder', 'foundingDate', 'address', 'telephone', 'email']) {
      assert.ok(!serialized.includes(`"${field}"`));
    }
    if (route.kind !== 'pricing') {
      assert.equal(software.offers, undefined);
      continue;
    }
    assert.equal(software.offers['@type'], 'AggregateOffer');
    assert.equal(software.offers.url, `https://jakh.net${route.path}`);
    assert.equal(software.offers.highPrice, SOFTWARE_PRICE_USD);
    assert.equal(software.offers.highPrice, 12);
    assert.equal(software.offers.lowPrice, LOWEST_PACK_RATE_USD);
    assert.equal(software.offers.lowPrice, 6);
    assert.equal(software.offers.offerCount, USER_PACKS.length);
    assert.equal(software.offers.priceCurrency, 'USD');
    assert.match(software.offers.name, route.locale === 'en' ? /all apps included/ : /جميع التطبيقات مشمولة/);
    assert.match(software.offers.description, route.locale === 'en' ? /Google bills your company directly for the server, and JAKH runs it/ : /تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله/);
    assert.match(software.offers.description, route.locale === 'en' ? /Hosting is separate/ : /منفصلة/);
    for (const field of ['billingDuration', 'billingIncrement', 'eligibleQuantity', 'valueAddedTaxIncluded', 'priceValidUntil', 'availability']) {
      assert.ok(!JSON.stringify(software.offers).includes(`"${field}"`));
    }
    assert.doesNotMatch(JSON.stringify(software.offers), /free trial|annual billing|support included|implementation included/i);
  }
});

test('prerender emits all 72 distinct documents with route-specific hydration data and keeps Sites scaffold entry', async t => {
  const outDir = await mkdtemp(join(tmpdir(), 'jakh-prerender-'));
  t.after(() => rm(outDir, { recursive: true, force: true }));
  const result = await prerenderAll({ template, outDir, renderPage: page => `<main><h1>${escapeHtml(page.title)}</h1>${page.article ? `<p>${escapeHtml(page.article.lead)}</p>` : ''}</main>` });
  assert.equal(result.canonicalPages, 72);
  for (const route of ROUTES) {
    const html = await readFile(join(outDir, pageFile(route)), 'utf8');
    assert.ok(html.includes(`<html lang="${route.locale}" dir="${route.locale === 'ar' ? 'rtl' : 'ltr'}">`));
    assert.equal((html.match(/<title>/g) || []).length, 1);
    assert.ok(html.includes(`/assets/app-Abcd1234.js`));
    assert.ok(html.includes(`/assets/app-Abcd1234.css`));
    const page = JSON.parse(html.match(/<script id="jakh-page-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
    assert.equal(page.id, route.id);
    if (route.kind === 'article') assert.ok(html.includes(escapeHtml(page.article.lead)));
    else assert.equal(page.article, null);
  }
  const manifest = JSON.parse(await readFile(join(outDir, 'site-routes.json'), 'utf8'));
  assert.equal(manifest.pages.length, 72);
  assert.equal(manifest.redirects.length, 182);
  assert.ok((await readFile(join(outDir, 'index.html'), 'utf8')).includes('noindex, follow'));
  assert.ok((await readFile(join(outDir, 'robots.txt'), 'utf8')).includes('Disallow: /web'));
});

test('hydration and schema JSON cannot break out of inert script elements', () => {
  const page = { ...resolvePage('/en/'), extra: '</script><script>alert(1)</script>\u2028\u2029' };
  const html = renderDocument(template, page, '<main>Real body</main>');
  assert.ok(!html.includes('<script>alert(1)</script>'));
  const value = html.match(/<script id="jakh-page-data" type="application\/json">([\s\S]*?)<\/script>/)[1];
  assert.equal(JSON.parse(value).extra, page.extra);
  assert.ok(!value.includes('\u2028') && !value.includes('\u2029'));
});

test('metadata dollar patterns remain literal and cannot substitute the HTML template', () => {
  const page = { ...resolvePage('/en/'), title: "Cost $& $` $' $$ controls", description: "Review $& $` $' $$ safely." };
  const html = renderDocument(template, page, '<main>Body</main>');
  assert.equal((html.match(/<\/head>/g) || []).length, 1);
  assert.ok(html.includes(`<title>${escapeHtml(page.title)} | JAKH ERP</title>`));
  assert.ok(html.includes(`<meta name="description" content="${escapeHtml(page.description)}"/>`));
  const schema = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
  assert.equal(schema['@graph'].find(item => item['@type'] === 'WebPage').name, page.title);
});
