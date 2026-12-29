// Website R37 (owner, 29 December 2026: "Videos, demo form, small faults").
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { request } from 'node:http';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { ROUTES, pageById, pageFile } from '../scripts/site-routes.mjs';
import { CLOSE_UPS, SCREEN_HEIGHT, SCREEN_NAMES, SCREEN_WIDTH, closeUp } from '../src/screens.js';
import { prepareDemoMessage } from '../src/enquiry-client.mjs';
import { createLandingServer } from '../server/index.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const built = route => readFile(dist + pageFile(route), 'utf8');
const videosIn = html => [...html.matchAll(/<video\b[\s\S]*?<\/video>/g)].map(([tag]) => tag);
const PAGES = { home: ['meet-jakh'], 'workflow.tendering-estimating': ['price-tender'], 'workflow.projects-contracts': ['commercial-cash'],
  'workflow.procurement-site-operations': ['stores', 'trace-items'], 'workflow.commercial-certificates-variations': ['certified-paid'],
  'workflow.cost-control-finance-reporting': ['final-cost'], people: ['payroll-wps'], ai: ['ai-review'], 'quality-documents': ['quality-hse'] };

test('each approved video sits on its own page, waits for a press and has both subtitles', async () => {
  for (const route of ROUTES) {
    const tags = videosIn(await built(route));
    assert.deepEqual(tags.map(tag => tag.match(/src="\/assets\/video-([a-z-]+)-20261229\.mp4"/)[1]), PAGES[route.key] ?? [], route.path);
    for (const tag of tags) {
      assert.match(tag, /^<video controls="" playsInline="" preload="none" width="720" height="1280" poster="\/assets\/video-[a-z-]+-20261229\.webp" aria-label="[^"]+">/i, route.path);
      assert.doesNotMatch(tag, /autoplay/i, route.path);
      const tracks = [...tag.matchAll(/<track [^>]*>/g)].map(([track]) => track);
      assert.deepEqual(tracks.map(track => track.match(/srclang="(\w+)"/i)[1]), ['en', 'ar'], route.path);
      assert.deepEqual(tracks.map(track => / default=""/.test(track)), [false, route.locale === 'ar'], `${route.path}: Arabic pages switch Arabic subtitles on`);
    }
  }
  assert.equal(new Set(Object.values(PAGES).flat()).size, 10);
});

test('every video, cover and subtitle file is in the build, small enough for a phone and in step', async () => {
  const files = (await readdir(`${dist}assets`)).filter(name => name.startsWith('video-'));
  assert.equal(files.length, 60, 'ten videos, ten covers, and both cuts of the twenty subtitle files (cached pages still ask for the first)');
  for (const name of Object.values(PAGES).flat()) {
    const video = await readFile(`${dist}assets/video-${name}-20261229.mp4`);
    assert.equal(video.toString('latin1', 4, 8), 'ftyp', name);
    assert.ok(video.indexOf('moov') < video.indexOf('mdat'), `${name}: starts playing before the whole file arrives`);
    assert.ok(video.length < 4 * 1024 * 1024, `${name}: ${video.length} bytes`);
    const times = {};
    for (const locale of ['en', 'ar']) {
      const text = await readFile(`${dist}assets/video-${name}-${locale}-20261229-2.vtt`, 'utf8');
      assert.match(text, /^WEBVTT\n\n/, name);
      const cues = [...text.matchAll(/(\d\d):(\d\d\.\d{3}) --> (\d\d):(\d\d\.\d{3}) line:0\n(.+)/g)].map(m => [m[1] * 60 + Number(m[2]), m[3] * 60 + Number(m[4]), m[5]]);
      assert.equal(cues.length, text.split('-->').length - 1, `${name} ${locale}: every subtitle sits at the top (R38)`);
      cues.forEach(([start, end, line], i) => {
        assert.ok(end - start > 0.7 && start >= (cues[i - 1]?.[1] ?? 0), `${name} ${locale} cue ${i + 1}`);
        assert.equal(/[\u0621-\u064a]/.test(line), locale === 'ar', `${name} ${locale}: ${line}`);
      });
      times[locale] = cues.map(([start, end]) => [start, end]);
    }
    assert.deepEqual(times.ar, times.en, name);
  }
});

test('phones get a readable close-up of every product picture', async () => {
  assert.deepEqual(Object.keys(CLOSE_UPS).sort(), [...SCREEN_NAMES].sort());
  for (const [name, crops] of Object.entries(CLOSE_UPS)) for (const [i, locale] of ['en', 'ar'].entries()) {
    const [x, y, width, height] = crops[i];
    assert.ok(x >= 0 && y >= 0 && x + width <= SCREEN_WIDTH && y + height <= SCREEN_HEIGHT, `${name} ${locale}`);
    assert.ok(width <= 800, `${name} ${locale}: ${width} px does not fit a phone`);
    const bytes = await readFile(dist + closeUp(name, locale).srcSet.slice(1));
    assert.deepEqual([bytes.readUInt16LE(26) & 0x3fff, bytes.readUInt16LE(28) & 0x3fff], [width * 2, height * 2], `${name} ${locale}`);
  }
  for (const route of ROUTES) {
    const html = await built(route);
    for (const [, before, name] of html.matchAll(/(.{0,400})<img [^>]*src="\/assets\/product-([a-z-]+?)(?:-ar)?-20261115-1280\.webp"/g)) {
      const source = `/assets/product-${name}-close${route.locale === 'ar' ? '-ar' : ''}-20261229.webp`;
      assert.ok(before.includes(`<picture><source media="(max-width: 640px)" srcSet="${source}"`), `${route.path}: ${name}`);
    }
  }
});

test('the header offers a demo and contact; the partner programme and contact are in the footer', async () => {
  for (const route of ROUTES) {
    const html = await built(route), header = html.match(/<header class="site-header">[\s\S]*?<\/header>/)[0], footer = html.match(/<footer[\s\S]*?<\/footer>/)[0], home = `/${route.locale}/`;
    assert.ok(header.includes(`href="${home}demo/#enquiry-form">${route.locale === 'ar' ? 'طلب عرض توضيحي' : 'Request a demo'}</a>`), route.path);
    assert.match(header, new RegExp(`<a class="button header-contact" href="${home}contact/"`), route.path);
    assert.ok(!header.includes(`${home}partners/`), route.path);
    for (const page of ['contact', 'partners']) assert.ok(footer.includes(`href="${home}${page}/"`), `${route.path}: ${page}`);
    assert.doesNotMatch(html, /DEMO request/, route.path);
  }
});

test('breadcrumbs show the short page name', async () => {
  for (const [id, label] of [['en.pricing', 'Pricing'], ['ar.pricing', 'الأسعار'], ['en.people', 'People &amp; payroll'], ['ar.implementation', 'التنفيذ']]) {
    assert.match(await built(pageById(id)), new RegExp(`<span aria-current="page">${label}</span></nav>`), id);
  }
});

test('a preferred day reaches the request text only when one is chosen', () => {
  assert.equal(prepareDemoMessage('', '', false, 'United Arab Emirates', 'Tuesday'), 'Request for a JAKH product demonstration.\n\nCountry: United Arab Emirates\nPreferred day: Tuesday');
  assert.equal(prepareDemoMessage('', '', false, '', ''), 'Request for a JAKH product demonstration.');
});

test('the server plays videos in parts, as Safari and seeking need', async t => {
  const server = createLandingServer({ env: {} });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  const get = (path, headers = {}, method = 'GET') => new Promise((resolve, reject) => {
    const req = request({ host: '127.0.0.1', port: server.address().port, path, headers, method }, res => {
      const chunks = []; res.on('data', chunk => chunks.push(chunk)); res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks) }));
    });
    req.on('error', reject); req.end();
  });
  const path = '/assets/video-meet-jakh-20261229.mp4', file = await readFile(dist + path.slice(1)), size = file.length;
  const whole = await get(path);
  assert.deepEqual([whole.status, whole.headers['content-type'], whole.headers['accept-ranges'], whole.headers['cache-control']], [200, 'video/mp4', 'bytes', 'public, max-age=31536000, immutable']);
  assert.ok(whole.body.equals(file));
  assert.doesNotMatch(whole.headers.etag, /^W\//);
  for (const [range, start, end] of [['bytes=0-1', 0, 1], ['bytes=100-', 100, size - 1], ['bytes=-50', size - 50, size - 1], [`bytes=10-${size * 2}`, 10, size - 1]]) {
    const part = await get(path, { Range: range });
    assert.deepEqual([part.status, part.headers['content-range'], Number(part.headers['content-length'])], [206, `bytes ${start}-${end}/${size}`, end - start + 1], range);
    assert.ok(part.body.equals(file.subarray(start, end + 1)), range);
  }
  for (const range of [`bytes=${size}-`, 'bytes=-0']) {
    const refused = await get(path, { Range: range });
    assert.deepEqual([refused.status, refused.headers['content-range']], [416, `bytes */${size}`], range);
  }
  for (const headers of [{ Range: 'bytes=5-1' }, { Range: 'bytes=0-1,4-5' }, { Range: 'items=0-1' }, { Range: 'bytes=0-1', 'If-Range': '"older"' }]) assert.equal((await get(path, headers)).status, 200, JSON.stringify(headers));
  assert.equal((await get(path, { Range: 'bytes=0-1', 'If-Range': whole.headers.etag })).status, 206);
  assert.equal((await get(path, { Range: 'bytes=0-1' }, 'HEAD')).status, 200);
  assert.equal((await get('/en/', { Range: 'bytes=0-1' })).status, 200, 'pages are never cut');
  const track = await get('/assets/video-meet-jakh-ar-20261229.vtt');
  assert.deepEqual([track.status, track.headers['content-type']], [200, 'text/vtt; charset=utf-8']);
});
