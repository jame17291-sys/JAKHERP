import assert from 'node:assert/strict';
import { access, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { ROUTES, SIGN_IN_HREFS, resolvePage, pageFile } from '../scripts/site-routes.mjs';
import { loadPage } from '../scripts/page-content.mjs';
import { FOUNDER_READY } from '../src/about-founder.js';
import { NEXT_RELEASE_LIVE } from '../src/release-status.js';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const decode = text => text.replace(/&#x27;|&#39;/g, "'").replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>');
const downloads = new Set([
  '/downloads/jakh-cost-report-en.html', '/downloads/jakh-cost-report-ar.html',
  '/downloads/jakh-cost-report-en.csv', '/downloads/jakh-cost-report-ar.csv',
  '/downloads/jakh-valuation-checklist-en.html', '/downloads/jakh-valuation-checklist-ar.html',
]);

test('all 72 actual built page bodies are substantive with one H1 and matching hydration', async () => {
  const bodies = new Set();
  for (const route of ROUTES) {
    const html = await readFile(join(dist, pageFile(route)), 'utf8');
    const body = html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)[1];
    assert.equal((body.match(/<h1\b/g) || []).length, 1, route.path);
    assert.ok(body.length > 1500, route.path);bodies.add(body);
    assert.ok(html.includes(`lang="${route.locale}" dir="${route.locale === 'ar' ? 'rtl' : 'ltr'}"`));
    const page = JSON.parse(html.match(/<script id="jakh-page-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
    assert.equal(page.id, route.id);
    if (route.kind === 'article') {
      const content = decode(body.replace(/<[^>]*>/g, ''));
      assert.ok(content.includes(page.article.lead), route.path);
      for (const section of page.article.sections) assert.ok(content.includes(section.heading), `${route.path}: ${section.heading}`);
    }
    if (route.kind === 'workflow') {
      assert.equal((body.match(/class="snapshot"/g) || []).length, 2);
      for (const capability of page.workflow.capabilities) assert.ok(decode(body.replace(/<[^>]*>/g, '')).includes(capability));
    }
    for (const href of Object.values(SIGN_IN_HREFS)) assert.ok(html.includes(href), `${route.path} links ${href}`);
    assert.ok(!html.includes('/web/login?login_version='), 'the old ERP sign-in link is gone');
  }
  assert.equal(bodies.size, 72, 'No repeated homepage presented as a separate page');
});

test('actual page anchors and images resolve to canonical pages, native login, section IDs or real assets', async () => {
  for (const route of ROUTES) {
    const html = await readFile(join(dist, pageFile(route)), 'utf8');
    const body = html.split('<script id="jakh-page-data"')[0];
    for (const match of body.matchAll(/<a\b[^>]*\bhref="([^"]+)"/g)) {
      const href = decode(match[1]);
      if (Object.values(SIGN_IN_HREFS).includes(href) || href.startsWith('https://') && !href.startsWith('https://jakh.net')) continue;
      if (href === 'mailto:erpjakh@gmail.com' && route.kind === 'contact-form') continue; // The business email, contact page only.
      const url = new URL(href, 'https://jakh.net' + route.path);
      if (url.pathname.startsWith('/assets/') || downloads.has(url.pathname)) { await access(join(dist, url.pathname.slice(1)));continue; }
      assert.ok(resolvePage(url.pathname), `${route.path}: broken page link ${href}`);
      if (url.hash && url.pathname === route.path) assert.ok(body.includes(`id="${url.hash.slice(1)}"`), `${route.path}: broken section ${href}`);
    }
    for (const match of body.matchAll(/<img\b[^>]*\bsrc="([^"]+)"[^>]*>/g)) {
      assert.ok(match[1].startsWith('/assets/'));
      await access(join(dist, match[1].slice(1)));
      assert.match(match[0], /\bwidth="\d+"/);assert.match(match[0], /\bheight="\d+"/);
    }
  }
});

test('every canonical page is reachable from the home HTML without clicking to create links', async () => {
  const links = new Map();
  for (const route of ROUTES) {
    const html = await readFile(join(dist, pageFile(route)), 'utf8');
    links.set(route.path, [...html.matchAll(/<a\b[^>]*\bhref="([^"]+)"/g)]
      .map(match => new URL(decode(match[1]), 'https://jakh.net' + route.path))
      .filter(url => url.origin === 'https://jakh.net').map(url => url.pathname));
    // Disclosure targets must exist even when collapsed. The native hidden
    // attribute keeps their links out of keyboard and assistive navigation.
    for (const key of ['platform', 'solutions', 'implementation', 'resources']) {
      assert.match(html, new RegExp(`<div class="nav-dropdown" id="nav-${key}" hidden="">`), route.path);
    }
  }
  for (const locale of ['en', 'ar']) {
    const seen = new Set(), pending = [`/${locale}/`];
    while (pending.length) {
      const path = pending.pop();
      if (seen.has(path) || !links.has(path)) continue;
      seen.add(path); pending.push(...links.get(path));
    }
    assert.deepEqual(ROUTES.filter(route => !seen.has(route.path)).map(route => route.path), [], locale);
  }
});

test('home hydration excludes guide bodies, forms preserve backend contract and launch dates are never manufactured', async () => {
  for (const locale of ['en', 'ar']) {
    const home = await loadPage(resolvePage(`/${locale}/`));assert.equal(home.article, null);
    for (const kind of ['demo', 'contact']) {
      const html = await readFile(join(dist, locale, kind, 'index.html'), 'utf8');
      for (const name of ['name', 'email', 'company', 'message', 'website']) assert.ok(html.includes(`name="${name}"`));
      // The owner chose to show the business email on the contact page only (15 December 2026).
      const mailtos = html.match(/mailto:[^"]*/g) || [];
      assert.deepEqual(mailtos, kind === 'contact' ? ['mailto:erpjakh@gmail.com'] : []);assert.ok(!html.includes('@yahoo.com'));
    }
  }
  const original = JSON.parse(await readFile(new URL('../scripts/content/articles.json', import.meta.url)));
  assert.equal(original.length, 20);
  for (const article of original) {
    if (article.datePublished) assert.match(article.datePublished, /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(!article.author || typeof article.author === 'string');
  }
});

// Founder details come only from the owner. Until then the About page shows visible
// "owner to provide" boxes; this stays a TODO and the site must not be deployed.
test('About page founder details are supplied by the owner before deployment', { todo: !FOUNDER_READY && 'owner has not supplied founder details' }, async () => {
  for (const locale of ['en', 'ar']) {
    const html = await readFile(join(dist, `${locale}/about/index.html`), 'utf8');
    assert.ok(!html.includes('data-owner-input'), `${locale} About page still shows owner-input placeholders`);
  }
});

test('next-release capabilities stay labelled until the ERP release is live', async () => {
  for (const locale of ['en', 'ar']) {
    const html = await readFile(join(dist, `${locale}/roles/index.html`), 'utf8');
    assert.equal(html.includes('class="release-badge"'), !NEXT_RELEASE_LIVE, `${locale} roles page release labels`);
  }
});
