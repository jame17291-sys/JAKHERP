// Owner, 29 December 2026: no Countries section in the menu and no country pages. The old addresses forward to
// the homepage in the same language, and nothing on the site, in the sitemap or in Ask JAKH still points at them.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { FAQ_TOPICS } from '../src/chat-faq.js';
import { RETIRED_COUNTRY_PAGES, ROUTES, pageFile, redirectFor, resolvePage } from '../scripts/site-routes.mjs';
import { createLandingServer } from '../server/index.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const RETIRED = /\/(?:gcc-contractors|saudi-arabia|egypt|middle-east)(?:\/|["'#?)]|$)/m;

test('the menu keeps its Product links and has no Countries section', async () => {
  for (const route of ROUTES) {
    const html = await readFile(join(dist, pageFile(route)), 'utf8');
    const menu = html.match(/<div class="nav-dropdown" id="nav-platform"[^>]*>([\s\S]*?)<\/div>/)[1];
    assert.deepEqual([...menu.matchAll(/<p class="nav-heading">([^<]*)<\/p>/g)].map(match => match[1]), route.locale === 'ar' ? ['المنتج', 'مسارات العمل'] : ['Product', 'Workflows'], route.path);
    assert.equal((menu.match(/<a /g) || []).length, 13, route.path);
    assert.doesNotMatch(html, RETIRED, route.path);
  }
});

test('the sitemap and Ask JAKH no longer name the country pages', async () => {
  assert.deepEqual([...RETIRED_COUNTRY_PAGES], ['gcc-contractors', 'saudi-arabia', 'egypt', 'middle-east']);
  assert.doesNotMatch(await readFile(join(dist, 'sitemap.xml'), 'utf8'), RETIRED);
  assert.doesNotMatch(await readFile(join(dist, '../chat/knowledge.txt'), 'utf8'), RETIRED);
  for (const topic of FAQ_TOPICS) for (const item of topic.questions) for (const answer of item.a) assert.doesNotMatch(answer, RETIRED, item.id);
});

test('every old country address forwards to the homepage in the same language', async t => {
  const server = createLandingServer({ env: {}, distDir: dist });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  for (const locale of ['en', 'ar']) for (const page of RETIRED_COUNTRY_PAGES) for (const end of ['', '/', '/index.html']) {
    const path = `/${locale}/${page}${end}`;
    assert.equal(resolvePage(path), null, path);
    assert.equal(redirectFor(path), `/${locale}/`, path);
    const answer = await fetch(`http://127.0.0.1:${server.address().port}${path}`, { redirect: 'manual' });
    assert.equal(answer.status, 308, path);
    assert.equal(new URL(answer.headers.get('location'), 'https://jakh.net').pathname, `/${locale}/`, path);
  }
});
