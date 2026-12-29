// Search fixes of 28 December 2026: the brand in regional and home titles, JAKH's own channels in the
// organisation data, definitions at the top of three guides, reading links on the
// Egypt and Middle East pages, and long caching for dated screenshots.
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { ROUTES, pageById, pageFile, publicRouteManifest } from '../scripts/site-routes.mjs';
import { COMPANY_PROFILES, structuredData } from '../scripts/page-seo.mjs';
import { createLandingServer } from '../server/index.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const built = id => readFile(join(dist, pageFile(pageById(id))), 'utf8');

test('home and regional titles carry the product name people search for', () => {
  for (const locale of ['en', 'ar']) for (const key of ['home', 'egypt', 'middle-east']) {
    assert.match(pageById(`${locale}.${key}`).title, / \| JAKH ERP$/, `${locale}.${key}`);
  }
});

test('the organisation lists only JAKH channels, never a personal profile', () => {
  for (const route of ROUTES) {
    const org = structuredData(route)['@graph'].find(item => item['@type'] === 'Organization');
    assert.deepEqual(org.sameAs, COMPANY_PROFILES, route.path);
  }
  for (const url of COMPANY_PROFILES) assert.doesNotMatch(url, /linkedin\.com\/in\//);
});

test('three guides open with the definition their title promises', async () => {
  for (const [id, question] of [
    ['en.article.tender-to-project-handover', 'What is tender handover?'],
    ['ar.article.tender-to-project-handover', 'ما المقصود بتسليم العطاء؟'],
    ['en.article.progress-payment-certificates', 'What is a progress payment certificate?'],
    ['ar.article.progress-payment-certificates', 'ما هو المستخلص المرحلي؟'],
    ['en.article.construction-budget-commitment-actual-forecast', 'What is committed cost in construction?'],
    ['ar.article.construction-budget-commitment-actual-forecast', 'ما المقصود بالتكلفة الملتزم بها؟'],
  ]) assert.ok((await built(id)).includes(`<section id="section-1"><h2>${question}</h2>`), id);
});

test('Egypt and Middle East pages link to the workflows and guides behind their claims', async () => {
  for (const locale of ['en', 'ar']) for (const key of ['egypt', 'middle-east']) {
    const main = (await built(`${locale}.${key}`)).match(/<main\b[^>]*>([\s\S]*?)<\/main>/)[1];
    for (const target of ['workflow.commercial-certificates-variations', 'people', 'article.progress-payment-certificates']) {
      assert.ok(main.includes(`href="${pageById(`${locale}.${target}`).path}"`), `${locale}.${key} ${target}`);
    }
  }
});

test('dated screenshots are cached for a year; undated assets are still checked', async t => {
  const root = await mkdtemp(join(tmpdir(), 'jakh-cache-'));
  await mkdir(join(root, 'assets'));
  await writeFile(join(root, 'site-routes.json'), JSON.stringify(publicRouteManifest()));
  for (const name of ['product-portfolio-20261115-1280.webp', 'hero-construction.webp']) await writeFile(join(root, 'assets', name), 'x');
  for (const route of ROUTES) {
    await mkdir(join(root, route.path.slice(1)), { recursive: true });
    await writeFile(join(root, pageFile(route)), '<h1>x</h1>');
  }
  const server = createLandingServer({ env: {}, distDir: root });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  const cache = async name => (await fetch(`http://127.0.0.1:${server.address().port}/assets/${name}`)).headers.get('cache-control');
  assert.equal(await cache('product-portfolio-20261115-1280.webp'), 'public, max-age=31536000, immutable');
  assert.equal(await cache('hero-construction.webp'), 'no-cache');
});

test('the Saudi wage protection source is the live ministry page, in the page language', async () => {
  const page = '/ministry-services/services/%D8%B1%D9%81%D8%B9-';
  for (const [id, url] of [['en.saudi', `https://www.hrsd.gov.sa/en${page}`], ['ar.saudi', `https://www.hrsd.gov.sa${page}`]]) {
    const html = await built(id);
    assert.ok(html.includes(url), id);
    assert.ok(!html.includes('hrsd.gov.sa/hi/'), id);
  }
});

test('Arabic pages ask for their two font weights early and English pages do not', async () => {
  for (const route of ROUTES) {
    const preloads = [...(await built(route.id)).matchAll(/<link rel="preload" href="(\/assets\/noto-sans-arabic-[^"]+\.woff2)" as="font" type="font\/woff2" crossorigin\/>/g)];
    assert.equal(preloads.length, route.locale === 'ar' ? 2 : 0, route.path);
    for (const [, href] of preloads) assert.ok((await readFile(join(dist, href.slice(1)))).length > 0, href);
  }
});
