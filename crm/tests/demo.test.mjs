import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { setSetting } from '../server/db.mjs';
import { startCrm } from './helpers.mjs';

// A synthetic key, built here so no secret-shaped literal is in the source.
const DEMO_KEY = ['synthetic', 'demo', 'access', 'k'.repeat(24)].join('-');
const DAY = 86400000;
const stamp = ms => new Date(ms).toISOString().replace(/\.\d+Z$/, 'Z');

/** The demo ERP's /jakh/demo-access as its controller behaves (jakh_branding, branch demo-access). */
function fakeDemoErp() {
  const erp = { on: true, users: new Map(), staff: new Set(['owner@jakh.example']), calls: [] };
  erp.fetch = async (url, options) => {
    erp.calls.push({ url, auth: options.headers.Authorization, body: JSON.parse(options.body) });
    const reply = (status, payload) => new Response(JSON.stringify(payload), { status, headers: { 'Content-Type': 'application/json' } });
    if (url !== 'https://demo.jakh.net/jakh/demo-access') return reply(404, { ok: false });
    if (!erp.on) return reply(404, { ok: false });
    if (options.headers.Authorization !== `Bearer ${DEMO_KEY}`) return reply(401, { ok: false });
    const body = JSON.parse(options.body);
    const now = Date.now();
    const days = value => Number.isInteger(value) && value >= 1 && value <= 14;
    if (body.action === 'grant') {
      if (!days(body.days)) return reply(400, { ok: false, error: 'invalid_days' });
      if (erp.staff.has(body.email)) return reply(409, { ok: false, error: 'other_account' });
      const user = { active: true, expires: now + body.days * DAY, last_login: null, name: body.name.split(' ')[0], lang: body.lang };
      erp.users.set(body.email, user);
      return reply(200, { ok: true, login: body.email, password: 'pw-' + erp.users.size + '-' + now, expires_at: stamp(user.expires) });
    }
    if (body.action === 'extend') {
      const user = erp.users.get(body.email);
      if (!user) return reply(409, { ok: false, error: 'not_found' });
      if (!user.active) return reply(409, { ok: false, error: 'not_active' });
      user.expires = Math.min(Math.max(now, user.expires) + body.days * DAY, now + 14 * DAY);
      return reply(200, { ok: true, expires_at: stamp(user.expires) });
    }
    if (body.action === 'revoke') {
      const user = erp.users.get(body.email);
      if (user) user.active = false;
      return reply(200, { ok: true });
    }
    if (body.action === 'status') {
      return reply(200, { ok: true, users: body.emails.filter(email => erp.users.has(email)).map(email => {
        const user = erp.users.get(email);
        return { email, active: user.active, expires_at: stamp(user.expires), last_login_at: user.last_login };
      }) });
    }
    return reply(400, { ok: false, error: 'invalid_request' });
  };
  return erp;
}

describe('demo accounts for leads', () => {
  let crm;
  let erp;
  let deal;
  before(async () => {
    erp = fakeDemoErp();
    crm = await startCrm({ fetchImpl: erp.fetch });
    await crm.login();
    deal = (await crm.request('POST', '/api/deals', { company: { name: 'Demo Lead LLC' }, title: 'Demo lead', stage: 'demo', source: 'referral', users: 20 })).data.id;
  });
  after(() => crm.stop());
  const give = body => crm.request('POST', `/api/deals/${deal}/demo`, { email: 'Lina.Lead@example.com', name: 'Lina Lead', language: 'ar', ...body });

  test('nothing is sent until the key is set; the key never leaves the server', async () => {
    const refused = await give();
    assert.equal(refused.status, 400);
    assert.match(refused.data.message, /not connected/);
    assert.equal(erp.calls.length, 0);
    setSetting(crm.db, 'demo_access_key', DEMO_KEY);
    const settings = (await crm.request('GET', '/api/settings')).data;
    assert.equal(settings.demo_access_configured, true);
    assert.equal(settings.demo_access_days, 3);
    assert.doesNotMatch(JSON.stringify(settings), new RegExp(DEMO_KEY));
    assert.doesNotMatch(JSON.stringify((await crm.request('GET', '/api/export/backup.json')).data), new RegExp(DEMO_KEY));
  });

  test('giving access: 3 days by default, the lead signs in with their email, the password is shown once', async () => {
    const given = await give();
    assert.equal(given.status, 200, JSON.stringify(given.data));
    assert.equal(given.data.login, 'lina.lead@example.com');
    assert.match(given.data.password, /^pw-/);
    assert.equal(given.data.sign_in, 'https://demo.jakh.net/web/login');
    const sent = erp.calls.at(-1);
    assert.equal(sent.auth, `Bearer ${DEMO_KEY}`);
    assert.deepEqual(sent.body, { action: 'grant', email: 'lina.lead@example.com', name: 'Lina Lead', days: 3, lang: 'ar' });
    const shown = (await crm.request('GET', `/api/deals/${deal}`)).data.demo_access;
    assert.equal(shown.length, 1);
    assert.equal(shown[0].status, 'active');
    assert.ok(!('password' in shown[0]));
    assert.doesNotMatch(JSON.stringify(crm.db.prepare('SELECT * FROM demo_access').all()), new RegExp(given.data.password), 'the password is not stored');
    assert.equal((await give({ days: 15 })).status, 400, 'at most 14 days');
  });

  test("an address the demo ERP already uses for someone else is refused plainly", async () => {
    const refused = await give({ email: 'owner@jakh.example', name: 'Owner' });
    assert.equal(refused.status, 409);
    assert.match(refused.data.message, /another account/);
  });

  test('extend, the daily check (sign-ins are a follow-up hint), and ending access', async () => {
    const row = crm.db.prepare("SELECT * FROM demo_access WHERE email = 'lina.lead@example.com'").get();
    const extended = await crm.request('POST', `/api/demo/${row.id}/extend`, { days: 2 });
    assert.equal(extended.status, 200);
    assert.ok(extended.data.expires_at > row.expires_at);
    erp.users.get('lina.lead@example.com').last_login = stamp(Date.now());
    const round = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.equal(round.demo_checked, 1);
    assert.ok(round.needs_you.some(item => /Lina Lead signed in to the demo/.test(item)));
    assert.ok(crm.db.prepare('SELECT last_login_at FROM demo_access WHERE id = ?').get(row.id).last_login_at);
    assert.equal((await crm.request('POST', `/api/demo/${row.id}/revoke`, {})).status, 200);
    assert.equal(crm.db.prepare('SELECT status FROM demo_access WHERE id = ?').get(row.id).status, 'ended');
    const late = await crm.request('POST', `/api/demo/${row.id}/extend`, { days: 2 });
    assert.equal(late.status, 409);
    assert.match(late.data.message, /has ended/);
  });

  test('the demo ERP being off or refusing the key is explained', async () => {
    erp.on = false;
    assert.match((await give()).data.message, /not switched on/);
    erp.on = true;
    setSetting(crm.db, 'demo_access_key', 'x'.repeat(40));
    assert.match((await give()).data.message, /refused the key/);
    setSetting(crm.db, 'demo_access_key', DEMO_KEY);
  });

  test('the key is set from standard input, as the runbook line pipes it', () => {
    const cli = fileURLToPath(new URL('../bin/crm.mjs', import.meta.url));
    const db = `${crm.folder}/cli.sqlite`;
    const ok = spawnSync(process.execPath, [cli, 'set-demo-key'], { input: DEMO_KEY, env: { ...process.env, CRM_DB: db }, encoding: 'utf8' });
    assert.equal(ok.status, 0, ok.stderr);
    assert.doesNotMatch(ok.stdout, new RegExp(DEMO_KEY), 'the key is not printed');
    assert.equal(spawnSync(process.execPath, [cli, 'set-demo-key'], { input: 'short', env: { ...process.env, CRM_DB: db }, encoding: 'utf8' }).status, 1);
  });
});
