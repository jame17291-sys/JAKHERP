import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import test from 'node:test';
import { createLandingServer } from './index.mjs';
import { ROUTES, REDIRECTS, publicRouteManifest, pageFile } from '../scripts/site-routes.mjs';

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'jakh-routes-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  await writeFile(join(root, 'site-routes.json'), JSON.stringify(publicRouteManifest()));
  for (const route of ROUTES) {
    const path = join(root, pageFile(route));await mkdir(join(path, '..'), { recursive: true });
    await writeFile(path, `<html lang="${route.locale}"><h1>${route.id}</h1></html>`);
  }
  const server = createLandingServer({ env: {}, distDir: root });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve);server.closeAllConnections(); }));
  return { root, base: `http://127.0.0.1:${server.address().port}` };
}

test('GET and HEAD resolve all 76 real pages and queries do not select another document', async t => {
  const { base } = await fixture(t);
  for (const route of ROUTES) {
    const response = await fetch(base + route.path + '?source=review');
    assert.equal(response.status, 200, route.path);
    assert.equal(await response.text(), `<html lang="${route.locale}"><h1>${route.id}</h1></html>`);
    assert.equal(response.headers.get('cache-control'), 'public, max-age=0, s-maxage=300, must-revalidate');
    const head = await fetch(base + route.path, { method: 'HEAD' });
    assert.equal(head.status, 200);assert.equal(await head.text(), '');
    assert.equal(head.headers.get('content-length'), response.headers.get('content-length'));
  }
});

test('only declared equivalent aliases redirect in one hop without caching', async t => {
  const { base } = await fixture(t);
  for (const alias of REDIRECTS) {
    const response = await fetch(base + alias.from, { redirect: 'manual' });
    assert.equal(response.status, 308, alias.from);
    assert.equal(response.headers.get('location'), alias.to);
    assert.equal(response.headers.get('cache-control'), 'no-cache');
    assert.equal((await fetch(base + alias.to)).status, 200);
  }
});

test('unknown marketing URLs and stray HTML stay404 and never return a homepage', async t => {
  const { base, root } = await fixture(t);
  await writeFile(join(root, 'en/stray.html'), 'must not be served');
  for (const path of ['/en/missing/', '/ar/missing/', '/en/stray.html', '/mind-lab', '/web/login', '/jakh', '/missing.html']) {
    const response = await fetch(base + path);
    assert.equal(response.status, 404, path);
    assert.equal(response.headers.get('cache-control'), 'no-store');
    assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow');
    assert.equal(await response.text(), 'Page not found.');
    const head = await fetch(base + path, { method: 'HEAD' });
    assert.equal(head.status, 404);assert.equal(await head.text(), '');
  }
});

test('only six fixed downloads serve HTML/CSV and CSV negotiates prepared representations', async t => {
  const { base, root } = await fixture(t);
  await mkdir(join(root, 'downloads'));
  const downloads = [
    'jakh-cost-report-en.html', 'jakh-cost-report-ar.html',
    'jakh-cost-report-en.csv', 'jakh-cost-report-ar.csv',
    'jakh-valuation-checklist-en.html', 'jakh-valuation-checklist-ar.html',
  ];
  const csv = '\uFEFFMeasure,Currency,Value\nFictional budget,USD,1000000\n';
  for (const name of downloads) await writeFile(join(root, 'downloads', name), name.endsWith('.csv') ? csv : `<h1>${name}</h1>`);
  const csvPath = join(root, 'downloads/jakh-cost-report-en.csv');
  await writeFile(csvPath + '.br', brotliCompressSync(csv));
  await writeFile(csvPath + '.gz', gzipSync(csv));
  for (const name of downloads) {
    const response = await fetch(`${base}/downloads/${name}`, { headers: { 'Accept-Encoding': 'identity' } });
    assert.equal(response.status, 200, name);
    assert.equal(response.headers.get('content-type'), name.endsWith('.csv') ? 'text/csv; charset=utf-8' : 'text/html; charset=utf-8');
    assert.equal(response.headers.get('x-robots-tag'), 'noindex, follow');
    assert.equal(response.headers.get('cache-control'), 'no-cache');
    if (name.endsWith('.csv')) {
      assert.equal(response.headers.get('content-disposition'), `attachment; filename="${name}"`);
      assert.equal(await response.text(), csv.slice(1)); // Fetch decodes and removes a UTF-8 BOM.
    } else {
      assert.equal(response.headers.get('content-disposition'), null);
      assert.equal(await response.text(), `<h1>${name}</h1>`);
    }
    const head = await fetch(`${base}/downloads/${name}`, { method: 'HEAD', headers: { 'Accept-Encoding': 'identity' } });
    assert.equal(head.status, 200);assert.equal(await head.text(), '');
    assert.equal(head.headers.get('content-length'), response.headers.get('content-length'));
  }
  for (const [encoding, suffix] of [['br', '.br'], ['gzip', '.gz']]) {
    const response = await fetch(`${base}/downloads/jakh-cost-report-en.csv`, { headers: { 'Accept-Encoding': `${encoding}, identity;q=0` } });
    assert.equal(response.status, 200);
    assert.equal(response.headers.get('content-encoding'), encoding);
    assert.equal(response.headers.get('content-type'), 'text/csv; charset=utf-8');
    assert.equal(response.headers.get('vary'), 'Accept-Encoding');
    assert.equal(Number(response.headers.get('content-length')), (await readFile(csvPath + suffix)).length);
    assert.equal(await response.text(), csv.slice(1));
  }
  assert.equal((await fetch(`${base}/api/enquiries`)).status, 405);
});

test('stray download files and representation URLs remain404 even when present on disk', async t => {
  const { base, root } = await fixture(t);
  await mkdir(join(root, 'downloads'));
  for (const name of ['not-reviewed.html', 'not-reviewed.csv', 'not-reviewed.txt', 'jakh-cost-report-fr.html', 'jakh-cost-report-en.csv.gz']) {
    await writeFile(join(root, 'downloads', name), 'Do not expose this file.');
  }
  await writeFile(join(root, 'arbitrary.csv'), 'Do not expose this file.');
  for (const path of [
    '/downloads/not-reviewed.html', '/downloads/not-reviewed.csv', '/downloads/not-reviewed.txt',
    '/downloads/jakh-cost-report-fr.html', '/downloads/jakh-cost-report-en.csv.gz',
    '//downloads/not-reviewed.txt', '/arbitrary.csv',
  ]) {
    const response = await fetch(base + path);
    assert.equal(response.status, 404, path);
    assert.equal(response.headers.get('cache-control'), 'no-store');
    assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow');
    assert.equal(await response.text(), 'Page not found.');
  }
});

test('runtime rejects missing/malformed route manifest and attempted native-app redirect', async t => {
  const { root } = await fixture(t);
  const manifest = JSON.parse(await readFile(join(root, 'site-routes.json'), 'utf8'));
  manifest.redirects.push({ from: '/web/login', to: '/en/', status: 308 });
  await writeFile(join(root, 'site-routes.json'), JSON.stringify(manifest));
  assert.throws(() => createLandingServer({ env: {}, distDir: root }), /Invalid exact marketing redirect/);
  await rm(join(root, 'site-routes.json'));
  assert.throws(() => createLandingServer({ env: {}, distDir: root }), /ENOENT/);
});

test('runtime rejects a wrong page count, duplicate IDs or an unpaired locale entry', async t => {
  const { root } = await fixture(t);
  for (const mutate of [
    manifest => manifest.pages.pop(),
    manifest => manifest.pages.push({ ...manifest.pages[0] }),
    manifest => { manifest.pages[1].id = manifest.pages[0].id; },
    manifest => { manifest.pages[0].id = 'en.no-counterpart'; },
    manifest => { manifest.pages[0].locale = 'ar'; },
  ]) {
    const manifest = publicRouteManifest();mutate(manifest);
    await writeFile(join(root, 'site-routes.json'), JSON.stringify(manifest));
    assert.throws(() => createLandingServer({ env: {}, distDir: root }), /reviewed public route registry|Invalid canonical|Incomplete paired/);
  }
});
