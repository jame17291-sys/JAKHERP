// Website R39 (owner, 29 December 2026, "Yes" to: merge Solutions into Platform, one Help page, plainer main pages, and a
// count of four visitor steps with no names or cookies).
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { COMPANY_PROFILES, ROUTES, pageById, pageFile, redirectFor, resolvePage } from '../scripts/site-routes.mjs';
import { WORKFLOW_TOPICS } from '../src/chat-workflows.js';
import { WORKFLOW_GUIDE_STEPS } from '../src/workflow-guide-steps.js';
import { VISITOR_STEPS, countStep } from '../src/visitor-steps.js';
import { VISITOR_STEPS as SERVER_STEPS, createLandingServer, createStepCounter } from '../server/index.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const built = route => readFile(dist + pageFile(route), 'utf8');
const mainOf = html => html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)[1];

test('the Solutions overview forwards to Platform, and its five workflow pages keep their addresses', async () => {
  for (const locale of ['en', 'ar']) {
    for (const end of ['', '/', '/index.html']) assert.equal(redirectFor(`/${locale}/solutions${end}`), `/${locale}/platform/`);
    assert.equal(resolvePage(`/${locale}/solutions/`), null);
    assert.equal(ROUTES.filter(route => route.path.startsWith(`/${locale}/solutions/`)).length, 5);
    const platform = mainOf(await built(pageById(`${locale}.platform`)));
    for (const route of ROUTES.filter(route => route.locale === locale && route.kind === 'workflow')) {
      assert.equal(platform.split(`href="${route.path}"`).length - 1, 1, `${route.path}: introduced once on the Platform page`);
    }
  }
  for (const route of ROUTES) assert.doesNotMatch(await built(route), /href="\/(?:en|ar)\/solutions\/"/, route.path);
});

test('every guide sits on the Help page once and on no other page', async () => {
  const ids = Object.keys(WORKFLOW_GUIDE_STEPS);
  for (const route of ROUTES) {
    const html = await built(route), guides = [...html.matchAll(/<details class="workflow-guide" id="guide-([a-z0-9-]+)"/g)].map(match => match[1]);
    assert.deepEqual(guides.sort(), route.kind === 'help' ? [...ids].sort() : [], route.path);
    if (route.kind !== 'help') continue;
    for (const topic of WORKFLOW_TOPICS) {
      assert.ok(html.includes(`href="#${topic.id}"`) && html.includes(`id="${topic.id}"`), topic.id);
    }
    assert.ok(html.includes(`href="/${route.locale}/data-migration/#guide-import-workbook"`), 'the Excel import steps stay on their own page');
  }
  for (const route of ROUTES) assert.ok((await built(route)).includes(`href="/${route.locale}/help/"`), `${route.path}: Help is in the menu`);
  for (const route of ROUTES.filter(route => route.kind === 'workflow')) {
    const target = (await built(route)).match(new RegExp(`href="/${route.locale}/help/#([a-z-]+)"`))[1];
    assert.ok(WORKFLOW_TOPICS.some(topic => topic.id === target), route.path);
  }
});

test('a guide address saved before R39 opens the same guide on the Help page', async () => {
  // The built server bundle holds the page code; the rule itself is small enough to read from its source.
  const source = await readFile(new URL('../src/workflow-guides.jsx', import.meta.url), 'utf8');
  const rule = source.match(/export function forwardOldGuideLink\(page, browser = window\) (\{[\s\S]*?\n\})/)[1];
  const topics = WORKFLOW_TOPICS.map(({ questions }) => ({ guides: questions.filter(item => WORKFLOW_GUIDE_STEPS[item.id]) }));
  const forward = new Function('topics', 'pageById', 'page', 'browser', rule).bind(null, topics, pageById);
  const opened = (id, hash) => { let to = null; forward(pageById(id), { location: { hash, replace: path => { to = path; } } }); return to; };
  assert.equal(opened('en.workflow.procurement-site-operations', '#guide-requisition'), '/en/help/#guide-requisition');
  assert.equal(opened('ar.platform', '#guide-approvals'), '/ar/help/#guide-approvals');
  assert.equal(opened('en.help', '#guide-approvals'), null);
  assert.equal(opened('en.data-migration', '#guide-import-workbook'), null);
  assert.equal(opened('en.platform', '#companies'), null);
  assert.equal(opened('en.platform', ''), null);
});

test('no page closes with two banners', async () => {
  for (const route of ROUTES) {
    const html = await built(route);
    assert.ok(html.split('class="cta-band"').length - 1 <= 1, route.path);
    assert.doesNotMatch(html, /form-invitation|Your next step is a simple form|خطوتك التالية نموذج بسيط/, route.path);
  }
});

test('the main pages say what a contractor loses today, in both languages', async () => {
  const words = { en: { home: /unbilled variations and cost overruns/, 'workflow.commercial-certificates-variations': /Bill everything you have done/, 'workflow.cost-control-finance-reporting': /See where the job will finish/ },
    ar: { home: /أوامر التغيير غير المفوترة وتجاوزات التكلفة/, 'workflow.commercial-certificates-variations': /أصدر فواتير كل ما نفّذته/, 'workflow.cost-control-finance-reporting': /اعرف أين ستنتهي تكلفة المشروع/ } };
  for (const [locale, pages] of Object.entries(words)) for (const [key, text] of Object.entries(pages)) assert.match(mainOf(await built(pageById(`${locale}.${key}`))), text, key);
  for (const key of ['home', 'platform', ...ROUTES.filter(route => route.kind === 'workflow' && route.locale === 'en').map(route => route.key)]) {
    const text = mainOf(await built(pageById(`en.${key}`))).replace(/<[^>]*>/g, ' ');
    for (const word of ['traceable', 'commitments', 'evidence']) assert.ok((text.match(new RegExp(`\\b${word}\\b`, 'gi')) || []).length <= 1, `${key}: "${word}"`);
  }
});

test('a step is sent once per page view, by name only and without cookies', () => {
  const calls = [], seen = new Set(), fetchImpl = (...call) => { calls.push(call); return Promise.reject(new Error('offline')); };
  for (const step of ['tour_opened', 'tour_opened', 'form_sent', 'someone@example.org']) countStep(step, { fetchImpl, seen });
  assert.deepEqual(calls.map(([path, options]) => [path, options.body]), [['/api/steps', '{"step":"tour_opened"}'], ['/api/steps', '{"step":"form_sent"}']]);
  for (const [, options] of calls) assert.deepEqual([options.method, options.credentials, Object.keys(options.headers)], ['POST', 'omit', ['Content-Type']]);
  countStep('form_started', { fetchImpl: () => { throw new Error('blocked'); }, seen });
});

test('the server logs the step alone, refuses anything else and caps a flood', async t => {
  assert.deepEqual([...SERVER_STEPS], [...VISITOR_STEPS]);
  const lines = [], server = createLandingServer({ env: { PUBLIC_ORIGIN: 'https://jakh.net' }, distDir: dist, stepLog: line => lines.push(line) });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  const address = `http://127.0.0.1:${server.address().port}/api/steps`;
  const post = (body, headers = {}) => fetch(address, { method: 'POST', body, headers: { origin: 'https://jakh.net', 'content-type': 'application/json', cookie: 'id=1', 'x-forwarded-for': '203.0.113.9', ...headers } });
  const status = await fetch(address);
  assert.deepEqual([status.status, await status.json()], [200, { steps: [...VISITOR_STEPS] }]);
  for (const step of VISITOR_STEPS) {
    const answer = await post(JSON.stringify({ step }));
    assert.equal(answer.status, 204, step);
    assert.equal(answer.headers.get('set-cookie'), null);
    assert.equal(answer.headers.get('cache-control'), 'no-store');
  }
  assert.deepEqual(lines, VISITOR_STEPS.map(step => JSON.stringify({ event: 'visitor_step', step })), 'no address, cookie, page or time of the visitor');
  assert.equal((await post('{"step":"tour_opened"}', { origin: 'https://example.org' })).status, 403);
  for (const body of ['{"step":"name"}', '{"step":["tour_opened"]}', 'null', 'x', '', JSON.stringify({ step: 'tour_opened', name: 'A visitor with a very long name and more' })]) assert.equal((await post(body)).status, 400, body);
  assert.equal((await fetch(address, { method: 'PUT', headers: { origin: 'https://jakh.net' } })).status, 405);
  assert.equal(lines.length, 4);
});

test('the flood cap covers the whole site and opens again a minute later', async () => {
  let time = 0;
  const lines = [], steps = createStepCounter({ env: { PUBLIC_ORIGIN: 'https://jakh.net' }, now: () => time, log: line => lines.push(line) });
  const { EventEmitter } = await import('node:events');
  const send = () => {
    const req = Object.assign(new EventEmitter(), { url: '/api/steps', method: 'POST', headers: { origin: 'https://jakh.net' }, setEncoding() {} });
    steps(req, { writeHead() {}, end() {} }, () => assert.fail('not passed on'));
    req.emit('data', '{"step":"video_played"}'); req.emit('end');
  };
  for (let at = 0; at < 500; at += 1) send();
  assert.equal(lines.length, 120);
  time = 60_000; send();
  assert.equal(lines.length, 121);
});

test('the tour, videos and forms count their step, and the privacy notice says so', async () => {
  const source = name => readFile(new URL(`../src/${name}`, import.meta.url), 'utf8');
  const forms = await source('buyer-experience.jsx');
  for (const step of ['tour_opened', 'form_started', 'form_sent']) assert.equal(forms.split(`countStep('${step}')`).length - 1, 1, step);
  assert.match(forms, /if\(result\.ok\)\{countStep\('form_sent'\)/, 'only a form that was accepted counts as sent');
  assert.match(await source('product-video.jsx'), /onPlay=\{\(\) => \{ setWaiting\(false\); countStep\('video_played'\); \}\}/);
  assert.match(await built(pageById('en.privacy')), /We count four steps on this website[^<]*It holds no name, cookie, IP address or browsing history\./);
  assert.match(await built(pageById('ar.privacy')), /نحصي أربع خطوات على هذا الموقع/);
});

test('every footer links JAKH’s own YouTube and TikTok pages, and no other outside page', async () => {
  assert.deepEqual([...COMPANY_PROFILES], ['https://www.youtube.com/@JAKHERP', 'https://www.tiktok.com/@erpjakh']);
  for (const route of ROUTES) {
    const footer = (await built(route)).match(/<footer[\s\S]*?<\/footer>/)[0];
    const outside = [...footer.matchAll(/<a href="(https:\/\/(?![a-z]+\.jakh\.net\/)[^"]+)" target="_blank" rel="noopener noreferrer" aria-label="([^"]+)"><bdi>([^<]+)<\/bdi>/g)].map(match => match.slice(1));
    const label = name => route.locale === 'ar' ? `JAKH على ${name} (يفتح في تبويب جديد)` : `JAKH on ${name} (opens in a new tab)`;
    assert.deepEqual(outside, ['YouTube', 'TikTok'].map((name, at) => [COMPANY_PROFILES[at], label(name), name]), route.path);
    assert.equal(footer.split('href="https://').length - 1, 4, `${route.path}: two channels and two sign-in links`);
  }
});
