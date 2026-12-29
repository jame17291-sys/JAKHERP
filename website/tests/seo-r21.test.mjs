// Website R21 (1 December 2026): site icon, per-guide social previews, short breadcrumb labels,
// guides linked from their solution pages and no skipped heading levels.
import assert from 'node:assert/strict';
import { readFile, stat } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { ORIGIN, ROUTES, pageFile } from '../scripts/site-routes.mjs';
import { SITE_ICONS, shareImagePath } from '../scripts/page-seo.mjs';
import { pageLabel } from '../src/page-labels.js';
import { copy } from '../src/site-copy.js';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const built = route => readFile(join(dist, pageFile(route)), 'utf8');
const meta = (html, property) => html.match(new RegExp(`<meta property="${property}" content="([^"]*)"`))?.[1];
const graphOf = html => JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1])['@graph'];

async function pngSize(path) {
  const data = await readFile(path);
  assert.equal(data.subarray(1, 4).toString('latin1'), 'PNG', path);
  return [data.readUInt32BE(16), data.readUInt32BE(20)];
}

test('every page declares the JAKH site icon and the icon files are built', async () => {
  assert.deepEqual(await pngSize(join(dist, SITE_ICONS.png)), [192, 192]);
  assert.deepEqual(await pngSize(join(dist, SITE_ICONS.apple)), [180, 180]);
  assert.match(await readFile(join(dist, SITE_ICONS.svg), 'utf8'), /^<svg [^>]*viewBox="0 0 64 64"/);
  for (const route of ROUTES) {
    const head = (await built(route)).split('</head>')[0];
    assert.ok(head.includes(`<link rel="icon" href="${SITE_ICONS.svg}" type="image/svg+xml"/>`), route.path);
    assert.ok(head.includes(`<link rel="icon" href="${SITE_ICONS.png}" type="image/png" sizes="192x192"/>`), route.path);
    assert.ok(head.includes(`<link rel="apple-touch-icon" href="${SITE_ICONS.apple}"/>`), route.path);
  }
});

test('each guide shares its own 1200 x 630 cover; other pages share the product preview', async () => {
  const guideImages = new Set();
  for (const route of ROUTES) {
    const html = await built(route), image = meta(html, 'og:image');
    assert.equal(html.match(/<meta name="twitter:image" content="([^"]*)"/)[1], image, route.path);
    assert.ok(meta(html, 'og:image:alt'), route.path);
    if (route.kind === 'article') {
      assert.equal(image, ORIGIN + shareImagePath(route.articleSlug), route.path);
      assert.deepEqual(await pngSize(join(dist, shareImagePath(route.articleSlug))), [1200, 630], route.path);
      assert.equal(graphOf(html).find(item => item['@type'] === 'BlogPosting').image, image, route.path);
      guideImages.add(image);
    } else {
      assert.equal(image, `${ORIGIN}/assets/jakh-construction-erp-preview.png`, route.path);
    }
  }
  assert.equal(guideImages.size, 10);   // one image per guide, shared by its English and Arabic pages
});

test('breadcrumb data uses the visible short labels, not full page titles', async () => {
  for (const route of ROUTES) {
    const trail = graphOf(await built(route)).find(item => item['@type'] === 'BreadcrumbList').itemListElement;
    const labels = copy[route.locale];
    assert.equal(trail[0].name, labels.home, route.path);
    assert.equal(trail[0].item, `${ORIGIN}/${route.locale}/`, route.path);
    if (route.kind === 'article') assert.equal(trail[1].name, labels.resources, route.path);
    if (route.kind === 'workflow') assert.equal(trail[1].name, labels.solutions, route.path);
    if (route.key !== 'home') {
      assert.equal(trail.at(-1).name, pageLabel(route), route.path);
      if (route.kind !== 'article') assert.ok(pageLabel(route).length <= 40 && !/[|:$]/.test(pageLabel(route)), `${route.path}: ${pageLabel(route)}`);
    }
    trail.forEach((crumb, index) => assert.equal(crumb.position, index + 1, route.path));
  }
});

test('every guide is linked from a solution page as well as the guide library', async () => {
  const linked = new Set();
  for (const route of ROUTES.filter(route => route.kind === 'workflow')) {
    for (const [, href] of (await built(route)).matchAll(/href="(\/(?:en|ar)\/resources\/[a-z0-9-]+\/)"/g)) linked.add(href);
  }
  for (const route of ROUTES.filter(route => route.kind === 'article')) assert.ok(linked.has(route.path), route.path);
});

test('no page skips a heading level inside its main content', async () => {
  for (const route of ROUTES) {
    const body = (await built(route)).match(/<main\b[^>]*>([\s\S]*?)<\/main>/)[1];
    let previous = 0;
    for (const [, level] of body.matchAll(/<h([1-6])\b/g)) {
      assert.ok(!previous || Number(level) <= previous + 1, `${route.path}: h${previous} followed by h${level}`);
      previous = Number(level);
    }
  }
});

test('the site icon and guide previews are ordinary built files', async () => {
  for (const path of [...Object.values(SITE_ICONS), ...ROUTES.filter(r => r.kind === 'article' && r.locale === 'en').map(r => shareImagePath(r.articleSlug))]) {
    assert.ok((await stat(join(dist, path))).isFile(), path);
  }
});
