// Website R22 (3 December 2026): jakh.net answers unknown addresses with a real bilingual 404 page instead of
// forwarding them to the demo ERP, serves /favicon.ico itself, and the server serves only public files.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { ROUTES } from '../scripts/site-routes.mjs';
import { createLandingServer } from '../server/index.mjs';
import { ERP_PATH_PREFIXES, PUBLIC_ROOT_FILES } from '../../gateway/build-routes.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const pages = new Set(ROUTES.map(route => route.path));

test('the 404 page is bilingual, not indexed, script-free and links only to real pages', async () => {
  const html = await readFile(join(dist, '404.html'), 'utf8');
  assert.match(html, /<meta name="robots" content="noindex, follow"\/>/);
  assert.match(html, /<title>Page not found \| JAKH ERP<\/title>/);
  assert.equal(html.match(/<h1>/g).length, 1);
  assert.match(html, /<section class="not-found-part" lang="en" dir="ltr">/);
  assert.match(html, /<section class="not-found-part" lang="ar" dir="rtl">/);
  assert.match(html, /<h2>الصفحة غير موجودة<\/h2>/);
  // The page security policy allows no inline script or style (tests/security-headers.test.mjs).
  assert.doesNotMatch(html, /<script|style=|<style|\son[a-z]+=/i);
  assert.match(html, /<link rel="stylesheet" href="\/assets\/not-found\.css"\/>/);
  assert.match(await readFile(join(dist, 'assets/not-found.css'), 'utf8'), /\.not-found\b/);
  const links = [...html.matchAll(/href="(\/[^"]*)"/g)].map(match => match[1]).filter(href => !href.startsWith('/assets/'));
  assert.ok(links.length >= 10);
  for (const href of links) assert.ok(pages.has(href), href);
  for (const href of ['/en/', '/ar/', '/en/pricing/', '/ar/contact/']) assert.ok(links.includes(href), href);
});

test('favicon.ico holds the JAKH icon at 16, 32 and 48 px as PNG images', async () => {
  const data = await readFile(join(dist, 'favicon.ico'));
  assert.deepEqual([data.readUInt16LE(0), data.readUInt16LE(2), data.readUInt16LE(4)], [0, 1, 3]);
  const sizes = [];
  for (let index = 0; index < 3; index++) {
    const entry = 6 + 16 * index, length = data.readUInt32LE(entry + 8), offset = data.readUInt32LE(entry + 12);
    assert.equal(data.subarray(offset + 1, offset + 4).toString('latin1'), 'PNG');
    assert.ok(offset + length <= data.length);
    sizes.push([data.readUInt8(entry), data.subarray(offset + 16, offset + 20).readUInt32BE(0)]);
  }
  assert.deepEqual(sizes, [[16, 16], [32, 32], [48, 48]]);
});

test('the server serves only public files and answers everything else with the 404 page', async t => {
  const server = createLandingServer({ env: {}, distDir: dist });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  const base = `http://127.0.0.1:${server.address().port}`;
  const notFound = await readFile(join(dist, '404.html'), 'utf8');
  for (const path of ['/humans.txt', '/anything', '/site-routes.json', '/404.html', '/en/no-such-page/', '/assets/missing.png',
    '/licenses/', '/.env', '/apple-touch-icon.png', '/web/login']) {
    const response = await fetch(base + path);
    assert.equal(response.status, 404, path);
    assert.equal(response.headers.get('content-type'), 'text/html; charset=utf-8', path);
    assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow', path);
    assert.equal(response.headers.get('cache-control'), 'no-store', path);
    assert.equal(await response.text(), notFound, path);
    const head = await fetch(base + path, { method: 'HEAD' });
    assert.equal(head.status, 404); assert.equal(await head.text(), '');
  }
  for (const [path, type] of [['/favicon.ico', 'image/x-icon'], ['/assets/not-found.css', 'text/css; charset=utf-8'],
    ['/robots.txt', 'text/plain; charset=utf-8'], ['/sitemap.xml', 'application/xml; charset=utf-8'], ['/en/', 'text/html; charset=utf-8']]) {
    const response = await fetch(base + path);
    assert.equal(response.status, 200, path);
    assert.equal(response.headers.get('content-type'), type, path);
  }
});

test('the ERP paths that keep their redirect never include the website\'s own', () => {
  assert.deepEqual(PUBLIC_ROOT_FILES, ['/favicon.ico']);
  const own = new Set(['', 'en', 'ar', 'assets', 'licenses', 'downloads', 'api', 'robots.txt', 'sitemap.xml', 'favicon.ico', '404.html']);
  for (const prefix of ERP_PATH_PREFIXES) {
    assert.ok(!own.has(prefix), prefix);
    assert.match(prefix, /^[A-Za-z0-9_.-]+$/, prefix);
  }
  for (const prefix of ['web', 'my', 'mail', 'report', 'websocket', 'jakh', 'portal', 'survey', 'payment']) {
    assert.ok(ERP_PATH_PREFIXES.includes(prefix), prefix);
  }
});
