import assert from 'node:assert/strict';
import { mkdir, mkdtemp, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { createLandingServer } from './index.mjs';
import { publicRouteManifest } from '../scripts/site-routes.mjs';
import { brevoTransport, createEnquiryMiddleware, spamReasons, validateEnquiry } from './enquiries.mjs';
import { createServer, request } from 'node:http';

const env = {
  PUBLIC_ORIGIN: 'https://example.test',
  SMTP_FROM: 'website@example.test',
  ENQUIRY_RECIPIENT: 'private-destination@example.test',
};
const valid = { name: 'A Customer', email: 'customer@example.test', company: 'Example Contracting', message: 'Please arrange a demonstration for our contracting team.', type: 'demo', website: '' };

async function running(t, options = {}, middleware) {
  if (!middleware && !options.distDir) {
    const distDir = await mkdtemp(join(tmpdir(), 'jakh-enquiry-routes-'));
    t.after(() => rm(distDir, { recursive: true, force: true }));
    await writeFile(join(distDir, 'site-routes.json'), JSON.stringify(publicRouteManifest()));
    options = { ...options, distDir };
  }
  const server = middleware ? createServer(middleware) : createLandingServer(options);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  return `http://127.0.0.1:${server.address().port}`;
}

function post(base, payload = valid, headers = {}) {
  return fetch(base + '/api/enquiries', { method: 'POST', headers: {
    Origin: env.PUBLIC_ORIGIN, 'Content-Type': 'application/json', ...headers,
  }, body: typeof payload === 'string' ? payload : JSON.stringify(payload) });
}

test('successful injected delivery keeps destination and transport details private', async t => {
  const messages = [];
  const base = await running(t, { env, transport: { async sendMail(message) {
    messages.push(message); return { accepted: [env.ENQUIRY_RECIPIENT] };
  } } });
  const response = await post(base);
  assert.equal(response.status, 200);
  const body = await response.text();
  assert.equal(JSON.parse(body).ok, true);
  assert.ok(!body.includes(env.ENQUIRY_RECIPIENT));
  assert.ok(!body.includes('SMTP'));
  assert.equal(response.headers.get('cache-control'), 'no-store');
  assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow');
  assert.equal(messages.length, 1);
  assert.equal(messages[0].to, env.ENQUIRY_RECIPIENT);
  assert.equal(messages[0].replyTo, valid.email);
  assert.equal(messages[0].subject, 'JAKH demo enquiry');
  assert.ok(messages[0].text.includes(valid.company));
  assert.equal(messages[0].disableFileAccess, true);
  assert.equal(messages[0].disableUrlAccess, true);
});

test('optional qualification fields reach only the single private contact message', async t => {
  const messages = [];
  const base = await running(t, { env, transport: { async sendMail(message) {
    messages.push(message);return { accepted: [env.ENQUIRY_RECIPIENT] };
  } } });
  const payload = { ...valid, type: 'contact', phone: ' +971 (50) 123-4567 x12 ', role: 'commercial', companySize: '51-200', contactTopic: 'implementation' };
  const response = await post(base, payload);
  assert.equal(response.status, 200);
  const body = await response.text();
  assert.equal(JSON.parse(body).ok, true);
  assert.equal(messages.length, 1, 'No automatic reply or second notification');
  const message = messages[0];
  assert.equal(message.to, env.ENQUIRY_RECIPIENT);
  assert.equal(message.replyTo, valid.email);
  assert.equal(message.subject, 'JAKH contact enquiry');
  assert.ok(message.text.includes('Phone: +971 (50) 123-4567 x12\n'));
  assert.ok(message.text.includes('Role: Commercial\n'));
  assert.ok(message.text.includes('Company size: 51-200\n'));
  assert.ok(message.text.includes('Contact topic: Implementation\n'));
  for (const value of [env.ENQUIRY_RECIPIENT, payload.phone.trim(), valid.email, valid.message]) assert.ok(!body.includes(value));
  assert.equal(message.attachments, undefined);
});

test('checklist requests accept a missing company and send one resource-specific private message', async t => {
  const messages = [];
  const base = await running(t, { env, transport: { async sendMail(message) {
    messages.push(message);return { accepted: [env.ENQUIRY_RECIPIENT] };
  } } });
  const payload = { name: valid.name, email: valid.email, type: 'resource', message: 'Request for the contractor commercial controls checklist.', website: '' };
  const response = await post(base, payload);
  assert.equal(response.status, 200);
  assert.equal((await response.json()).ok, true);
  assert.equal(messages.length, 1);
  assert.equal(messages[0].subject, 'JAKH checklist request');
  assert.equal(messages[0].to, env.ENQUIRY_RECIPIENT);
  assert.equal(messages[0].replyTo, valid.email);
  assert.ok(messages[0].text.includes('Enquiry: resource\n'));
  assert.ok(messages[0].text.includes('Company: Not provided\n'));
  assert.ok(messages[0].text.endsWith(payload.message));
  assert.ok(!messages[0].text.includes('undefined'));
  assert.equal(messages[0].attachments, undefined);
});

test('qualification contract accepts only the named optional values and keeps company required for demo/contact', () => {
  for (const role of ['owner', 'director', 'commercial', 'finance', 'operations', 'it', 'other']) assert.equal(validateEnquiry({ ...valid, role }).role, role);
  for (const companySize of ['1-10', '11-50', '51-200', '201-500', '500+']) assert.equal(validateEnquiry({ ...valid, companySize }).companySize, companySize);
  for (const contactTopic of ['sales', 'implementation', 'support', 'privacy', 'other']) assert.equal(validateEnquiry({ ...valid, contactTopic }).contactTopic, contactTopic);
  assert.ok(validateEnquiry({ ...valid, phone: '1'.repeat(40) }));
  assert.equal(validateEnquiry({ ...valid, phone: '+٩٧١ ٥٠ ١٢٣٤٥٦٧' }).phone, '+٩٧١ ٥٠ ١٢٣٤٥٦٧');
  assert.ok(validateEnquiry({ ...valid, phone: '', role: '', companySize: '', contactTopic: '' }));
  for (const type of ['demo', 'contact']) {
    assert.equal(validateEnquiry({ ...valid, type, company: '' }), null);
    assert.equal(validateEnquiry({ ...valid, type, company: undefined }), null);
  }
  assert.ok(validateEnquiry({ ...valid, type: 'resource', company: '' }));
  for (const field of ['name', 'email']) assert.equal(validateEnquiry({ ...valid, type: 'resource', [field]: '' }), null);
});

test('invalid optional values, phone injection and resource field abuse never send', async t => {
  let sends = 0;
  const transport = { async sendMail() { sends++;return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  const invalid = [
    { phone: '+971\r\nBcc: other@example.test' }, { phone: '1'.repeat(41) },
    { phone: 'tel:+9711234567' }, { phone: '<script>123</script>' }, { phone: '++--' }, { phone: null },
    { role: 'owner\nBcc: victim@example.test' }, { role: 'admin' }, { role: 'constructor' }, { role: ['owner'] },
    { companySize: '501+' }, { companySize: '500+\r\nInjected' }, { companySize: 50 },
    { contactTopic: 'support\r\nInjected' }, { contactTopic: 'billing' }, { contactTopic: { sales: true } },
    { type: { toString: 'resource' } }, { type: 'resource', company: 123 },
    { type: 'resource', company: 'Company\nInjected' }, { type: 'resource', message: '' },
    { type: 'resource', email: 'customer@example.test\r\nBcc: other@example.test' },
  ];
  for (const fields of invalid) {
    const base = await running(t, { env, transport });
    const response = await post(base, { ...valid, ...fields });
    assert.equal(response.status, 400, JSON.stringify(fields));
    assert.equal((await response.json()).ok, false);
  }
  assert.equal(sends, 0);
});

test('unconfigured SMTP returns an honest unavailable response', async t => {
  const base = await running(t, { env: { PUBLIC_ORIGIN: env.PUBLIC_ORIGIN } });
  const response = await post(base);
  assert.equal(response.status, 503);
  assert.equal(response.headers.get('x-robots-tag'), 'noindex, nofollow');
  const body = await response.json();
  assert.equal(body.ok, false);
  assert.match(body.message, /has not been sent/);
});

test('SMTP failure and rejected delivery never report success or reveal the exception', async t => {
  for (const transport of [
    { async sendMail() { throw new Error('private-smtp-password-and-address'); } },
    { async sendMail() { return { accepted: [], rejected: [env.ENQUIRY_RECIPIENT] }; } },
  ]) {
    const base = await running(t, { env, transport });
    const response = await post(base);
    assert.equal(response.status, 503);
    const text = await response.text();
    assert.equal(JSON.parse(text).ok, false);
    assert.ok(!text.includes(env.ENQUIRY_RECIPIENT));
    assert.ok(!text.includes('private-smtp'));
  }
});

test('SMTP diagnostics log only fixed identifiers and numeric status, never private exception fields', async t => {
  const logs = [];
  t.mock.method(console, 'warn', (...args) => logs.push(args));
  const canary = 'CANARY-PRIVATE-PASSWORD-address@example.test';
  const error = Object.assign(new Error(canary), {
    code: 'EENVELOPE', responseCode: 554, command: 'RCPT TO',
    response: canary, envelope: { from: canary, to: [canary] },
    user: canary, password: canary,
  });
  const transport = { async sendMail() { throw error; } };
  const base = await running(t, { env, transport });
  const response = await post(base);
  assert.equal(response.status, 503);
  assert.ok(!(await response.text()).includes(canary));
  assert.equal(logs.length, 1);
  assert.equal(logs[0].length, 1);
  assert.deepEqual(JSON.parse(logs[0][0]), {
    event: 'enquiry_smtp_failure', code: 'EENVELOPE', responseCode: 554, command: 'RCPT TO',
  });
  assert.ok(!JSON.stringify(logs).includes(canary));

  error.code = `EAUTH ${canary}`;
  error.command = `RCPT TO:<${canary}>`;
  error.responseCode = `554 ${canary}`;
  assert.equal((await post(base)).status, 503);
  assert.deepEqual(JSON.parse(logs[1][0]), { event: 'enquiry_smtp_failure' });
  assert.ok(!JSON.stringify(logs).includes(canary));
  for (const invalid of [NaN, Infinity, 99, 600, 554.5]) {
    error.responseCode = invalid;
    const isolated = await running(t, { env, transport });
    assert.equal((await post(isolated)).status, 503);
    assert.deepEqual(JSON.parse(logs.at(-1)[0]), { event: 'enquiry_smtp_failure' });
  }
});

test('invalid fields, header injection, honeypot and malformed JSON do not send', async t => {
  let sends = 0;
  const transport = { async sendMail() { sends++; return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  for (const payload of [
    { ...valid, email: 'customer@example.test\r\nBcc: other@example.test' },
    { ...valid, name: 'Customer\nHeader' },
    { ...valid, message: 'short' },
    { ...valid, website: 'spam.test' },
    { ...valid, type: 'unrecognised' },
    '{broken json',
  ]) {
    const base = await running(t, { env, transport });
    assert.equal((await post(base, payload)).status, 400);
  }
  assert.equal(sends, 0);
});

test('cross-origin, absent origin, wrong media type, oversized input and wrong methods fail', async t => {
  const base = await running(t, { env });
  assert.equal((await post(base, valid, { Origin: 'https://other.test' })).status, 403);
  assert.equal((await post(base, valid, { Origin: 'null' })).status, 403);
  assert.equal((await fetch(base + '/api/enquiries', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).status, 403);
  assert.equal((await post(base, valid, { 'Content-Type': 'text/plain' })).status, 415);
  assert.equal((await post(base, { ...valid, message: 'x'.repeat(9000) })).status, 413);
  assert.equal((await fetch(base + '/api/enquiries')).status, 405);
});

test('rate limit ignores spoofed forwarded addresses by default', async t => {
  const transport = { async sendMail() { return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  const base = await running(t, { env, transport });
  for (let i = 1; i <= 5; i++) assert.equal((await post(base, valid, { 'X-Forwarded-For': `192.0.2.${i}` })).status, 200);
  const response = await post(base, valid, { 'X-Forwarded-For': '192.0.2.99' });
  assert.equal(response.status, 429);
  assert.ok(Number(response.headers.get('retry-after')) > 0);
});

test('chunked requests cannot bypass body-size limits', async t => {
  const base = await running(t, { env });
  const status = await new Promise((resolve, reject) => {
    const req = request(base + '/api/enquiries', { method: 'POST', headers: {
      Origin: env.PUBLIC_ORIGIN, 'Content-Type': 'application/json', 'Transfer-Encoding': 'chunked',
    } }, response => { response.resume(); response.on('end', () => resolve(response.statusCode)); });
    req.on('error', reject);
    req.write(JSON.stringify({ ...valid, message: 'x'.repeat(9000) }));
    req.end();
  });
  assert.equal(status, 413);
});

test('explicit loopback proxy supports separate clients and expiry', async t => {
  let time = 1000;
  const transport = { async sendMail() { return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  const middleware = createEnquiryMiddleware({ env: { ...env, TRUST_PROXY_LOOPBACK: 'true' }, transport, now: () => time });
  const base = await running(t, {}, middleware);
  for (let i = 0; i < 5; i++) assert.equal((await post(base, valid, { 'X-Forwarded-For': '192.0.2.1' })).status, 200);
  assert.equal((await post(base, valid, { 'X-Forwarded-For': '192.0.2.1' })).status, 429);
  assert.equal((await post(base, valid, { 'X-Forwarded-For': '192.0.2.2' })).status, 200);
  time += 15 * 60 * 1000 + 1;
  assert.equal((await post(base, valid, { 'X-Forwarded-For': '192.0.2.1' })).status, 200);
});

test('an exact configured proxy IP separates clients; other peers cannot spoof forwarding', async t => {
  const transport = { async sendMail() { return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  const accepted = await running(t, { env: { ...env, TRUST_PROXY_IP: '127.0.0.1' }, transport });
  for (let i = 0; i < 5; i++) assert.equal((await post(accepted, valid, { 'X-Forwarded-For': '192.0.2.1' })).status, 200);
  assert.equal((await post(accepted, valid, { 'X-Forwarded-For': '192.0.2.1' })).status, 429);
  assert.equal((await post(accepted, valid, { 'X-Forwarded-For': '192.0.2.2' })).status, 200);
  const rejected = await running(t, { env: { ...env, TRUST_PROXY_IP: '192.0.2.10' }, transport });
  for (let i = 0; i < 5; i++) assert.equal((await post(rejected, valid, { 'X-Forwarded-For': `192.0.2.${i}` })).status, 200);
  assert.equal((await post(rejected, valid, { 'X-Forwarded-For': '192.0.2.99' })).status, 429);
  assert.throws(() => createEnquiryMiddleware({ env: { TRUST_PROXY_IP: '0.0.0.0/0' } }), /Invalid TRUST_PROXY_IP/);
});

test('standalone server serves built assets and cannot expose server code or secret files', async t => {
  const distDir = await mkdtemp(join(tmpdir(), 'jakh-landing-test-'));
  t.after(() => rm(distDir, { recursive: true, force: true }));
  await writeFile(join(distDir, 'site-routes.json'), JSON.stringify(publicRouteManifest()));
  await mkdir(join(distDir, 'en'));
  await writeFile(join(distDir, 'en/index.html'), '<html lang="en"><h1>JAKH</h1></html>');
  await mkdir(join(distDir, 'ar'));
  await writeFile(join(distDir, 'ar/index.html'), '<html lang="ar" dir="rtl"><h1>جاك</h1></html>');
  await mkdir(join(distDir, 'assets'));
  await writeFile(join(distDir, 'assets/index-D7exZpCd.js'), 'console.log("test");');
  await writeFile(join(distDir, 'assets/construction.webp'), 'test-image');
  await writeFile(join(distDir, 'assets/project-1.webp'), 'test-image');
  await writeFile(join(distDir, '.env'), 'private');
  await symlink(fileURLToPath(import.meta.url), join(distDir, 'linked-server-code.mjs'));
  const base = await running(t, { env, distDir });
  const response = await fetch(base + '/');
  assert.equal(response.status, 200);
  assert.match(response.headers.get('content-type'), /^text\/html/);
  assert.equal(response.headers.get('cache-control'), 'public, max-age=0, s-maxage=300, must-revalidate');
  assert.equal(await response.text(), '<html lang="en"><h1>JAKH</h1></html>');
  const arabic = await fetch(base + '/ar/');
  assert.equal(arabic.status, 200);
  assert.equal(arabic.headers.get('cache-control'), 'public, max-age=0, s-maxage=300, must-revalidate');
  assert.equal(await arabic.text(), '<html lang="ar" dir="rtl"><h1>جاك</h1></html>');
  for (const alias of ['/index.html', '/ar/index.html']) {
    const response = await fetch(base + alias, { redirect: 'manual' });
    assert.equal(response.status, 308);
    assert.equal(response.headers.get('cache-control'), 'no-cache');
  }
  const api = await fetch(base + '/api/enquiries');
  assert.equal(api.status, 405);
  assert.equal(api.headers.get('cache-control'), 'no-store');
  const arabicRedirect = await fetch(base + '/ar', { redirect: 'manual' });
  assert.equal(arabicRedirect.status, 308);
  assert.equal(arabicRedirect.headers.get('location'), '/ar/');
  const bundle = await fetch(base + '/assets/index-D7exZpCd.js');
  assert.equal(bundle.status, 200);
  assert.equal(bundle.headers.get('cache-control'), 'public, max-age=31536000, immutable');
  for (const image of ['construction.webp', 'project-1.webp']) {
    const response = await fetch(base + '/assets/' + image);
    assert.equal(response.status, 200);
    assert.equal(response.headers.get('cache-control'), 'no-cache');
    assert.ok(!response.headers.get('cache-control').includes('immutable'));
  }
  assert.equal((await fetch(base + '/.env')).status, 404);
  assert.equal((await fetch(base + '/server/enquiries.mjs')).status, 404);
  assert.equal((await fetch(base + '/linked-server-code.mjs')).status, 404);
  assert.equal((await fetch(base + '/missing-page')).status, 404);
});

test('JAKH ERP intake is the system of record; email is only the fallback', async t => {
  const saved = [];
  const messages = [];
  const transport = { async sendMail(message) { messages.push(message); return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  const base = await running(t, { env, transport, intake: async payload => { saved.push(payload); return true; } });
  const response = await post(base, { ...valid, language: 'ar', phone: '+971 50 000 0000', role: 'director' });
  assert.equal(response.status, 200);
  assert.equal(messages.length, 0, 'A saved enquiry is notified by JAKH ERP, not emailed twice');
  assert.equal(saved.length, 1);
  assert.match(saved[0].submissionId, /^[0-9a-f-]{36}$/);
  assert.equal(saved[0].type, 'demo');
  assert.equal(saved[0].language, 'ar');
  assert.equal(saved[0].role, 'director');
  assert.equal('website' in saved[0], false, 'The honeypot never reaches the ERP');
  assert.equal((await post(base, { ...valid, language: 'fr' })).status, 400);
});

test('likely spam is scored from timing, links and wording, and real enquiries are left alone', () => {
  const clean = validateEnquiry(valid);
  assert.deepEqual(spamReasons(clean, 45_000), []);
  assert.deepEqual(spamReasons(clean, undefined), [], 'Older cached pages send no timing and are never flagged for speed');
  assert.deepEqual(spamReasons(clean, -1), []);
  assert.deepEqual(spamReasons(clean, 900), ['too-fast']);
  assert.deepEqual(spamReasons({ ...clean, name: 'Visit https://cheap.example' }, 45_000), ['link-in-name']);
  assert.deepEqual(spamReasons({ ...clean, message: 'Our ERP project site is www.example.test, please call.' }, 45_000), [], 'One link alone is fine');
  assert.deepEqual(spamReasons({ ...clean, message: 'We offer SEO services and backlinks: https://a.test https://b.test https://c.test' }, 45_000), ['many-links', 'spam-words']);
  assert.deepEqual(spamReasons({ ...clean, message: 'We sell guest posts for your blog, reply today.' }, 45_000), [], 'One weak signal alone is not enough');
  assert.deepEqual(spamReasons({ ...clean, message: 'Здравствуйте, предлагаем услуги продвижения сайта.' }, 45_000), []);
  assert.deepEqual(spamReasons({ ...clean, message: 'Здравствуйте, предлагаем услуги продвижения сайта.' }, 1200), ['too-fast', 'unexpected-script']);
  assert.deepEqual(spamReasons({ ...clean, message: 'نريد عرضاً تجريبياً لنظام المقاولات لدينا.' }, 1200), ['too-fast'], 'Arabic is an expected script');
  assert.equal(validateEnquiry({ ...valid, elapsedMs: 'soon' }).elapsedMs, undefined, 'Odd timing values are ignored, never rejected');
});

test('likely spam is still accepted, then filed as spam in the ERP or marked in the fallback email', async t => {
  const saved = [];
  const messages = [];
  const transport = { async sendMail(message) { messages.push(message); return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  t.mock.method(console, 'warn', () => {});
  const base = await running(t, { env, transport, intake: async payload => { saved.push(payload); return true; } });
  const fast = await post(base, { ...valid, elapsedMs: 800 });
  assert.equal(fast.status, 200, 'A bot gets the usual reply');
  assert.deepEqual(saved[0].spamReasons, ['too-fast']);
  assert.equal('elapsedMs' in saved[0], false);
  assert.equal((await post(base, { ...valid, elapsedMs: 30_000 })).status, 200);
  assert.equal('spamReasons' in saved[1], false);
  const mailOnly = await running(t, { env, transport });
  assert.equal((await post(mailOnly, { ...valid, elapsedMs: 500 })).status, 200);
  assert.equal(messages.at(-1).subject, '[Likely spam] JAKH demo enquiry');
});

test('ERP intake retries once with the same submission, then falls back to email', async t => {
  const attempts = [];
  const messages = [];
  const transport = { async sendMail(message) { messages.push(message); return { accepted: [env.ENQUIRY_RECIPIENT] }; } };
  const warn = t.mock.method(console, 'warn', () => {});
  const base = await running(t, { env, transport, intake: async payload => { attempts.push(payload.submissionId); throw new Error('ERP offline'); } });
  assert.equal((await post(base)).status, 200);
  assert.equal(attempts.length, 2);
  assert.equal(attempts[0], attempts[1], 'A retry must not create a second ERP record');
  assert.equal(messages.length, 1);
  assert.ok(warn.mock.calls.some(call => String(call.arguments[0]).includes('enquiry_erp_intake_failure')));
  assert.ok(warn.mock.calls.every(call => !String(call.arguments[0]).includes(valid.email)));
});

test('ERP and email both unavailable never report success', async t => {
  t.mock.method(console, 'warn', () => {});
  const base = await running(t, { env: { PUBLIC_ORIGIN: env.PUBLIC_ORIGIN }, intake: async () => false });
  assert.equal((await post(base)).status, 503);
});

test('the real ERP intake sends the bearer key to the configured internal listener only', async t => {
  const received = [];
  const erp = createServer((req, res) => {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      received.push({ url: req.url, host: req.headers.host, auth: req.headers.authorization, body: JSON.parse(body) });
      res.writeHead(200, { 'Content-Type': 'application/json' }).end('{"ok": true, "id": 7}');
    });
  });
  await new Promise(resolve => erp.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => erp.close(resolve)));
  const key = 'k'.repeat(48);
  const intakeEnv = { PUBLIC_ORIGIN: env.PUBLIC_ORIGIN, ENQUIRY_INTAKE_KEY: key,
    ENQUIRY_INTAKE_URL: `http://127.0.0.1:${erp.address().port}/jakh-intake/enquiry` };
  const base = await running(t, { env: intakeEnv });
  const response = await post(base);
  assert.equal(response.status, 200);
  assert.equal(received.length, 1);
  assert.equal(received[0].url, '/jakh-intake/enquiry');
  assert.equal(received[0].host, 'jakh.net');
  assert.equal(received[0].auth, `Bearer ${key}`);
  assert.equal(received[0].body.email, valid.email);
  assert.ok(!(await response.text()).includes(key));
});

test('Brevo API transport sends a plain-text enquiry and treats refusals as failures', async () => {
  const calls = [];
  const transport = brevoTransport('k'.repeat(40), { fetchImpl: async (url, init) => {
    calls.push({ url, init });
    return { ok: calls.length === 1, status: calls.length === 1 ? 201 : 401 };
  } });
  const message = { from: 'notifications@jakh.net', to: 'owner@example.test', replyTo: 'visitor@example.test',
    subject: 'JAKH demo enquiry', text: 'Hello' };
  assert.deepEqual(await transport.sendMail(message), { accepted: ['owner@example.test'] });
  assert.equal(calls[0].url, 'https://api.brevo.com/v3/smtp/email');
  assert.equal(calls[0].init.headers['api-key'], 'k'.repeat(40));
  assert.deepEqual(JSON.parse(calls[0].init.body), { sender: { email: 'notifications@jakh.net' },
    to: [{ email: 'owner@example.test' }], replyTo: { email: 'visitor@example.test' }, subject: 'JAKH demo enquiry', textContent: 'Hello' });
  await assert.rejects(transport.sendMail(message), error => error.code === 'EMESSAGE' && error.responseCode === 401);
});
