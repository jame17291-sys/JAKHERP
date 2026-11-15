import assert from 'node:assert/strict';
import { request as httpRequest } from 'node:http';
import { after, before, describe, test } from 'node:test';
import { codeAt, fromBase32, base32 } from '../server/totp.mjs';
import { PASSWORD, startCrm } from './helpers.mjs';

const stepNow = () => Math.floor(Date.now() / 30000);

describe('two-step sign-in', () => {
  let crm;
  let secret;
  let recovery;
  before(async () => { crm = await startCrm(); await crm.login(); });
  after(() => crm.stop());

  test('the code generator matches RFC 6238', () => {
    const key = base32(Buffer.from('12345678901234567890'));
    assert.deepEqual(fromBase32(key), Buffer.from('12345678901234567890'));
    assert.equal(codeAt(key, Math.floor(59 / 30)), '287082');
    assert.equal(codeAt(key, Math.floor(1111111109 / 30)), '081804');
  });

  test('turning it on needs a working code and gives recovery codes once', async () => {
    assert.equal((await crm.request('GET', '/api/account')).data.two_factor.enabled, false);
    const setup = await crm.request('POST', '/api/2fa/setup', {});
    assert.equal(setup.status, 200);
    secret = setup.data.secret.replace(/\s/g, '');
    assert.match(setup.data.uri, /^otpauth:\/\/totp\/JAKH%20CRM%3Aowner%40example\.com\?secret=[A-Z2-7]+&issuer=JAKH%20CRM/);
    assert.equal((await crm.request('POST', '/api/2fa/enable', { code: '000000' === codeAt(secret, stepNow()) ? '111111' : '000000' })).status, 400);
    const enabled = await crm.request('POST', '/api/2fa/enable', { code: codeAt(secret, stepNow()) });
    assert.equal(enabled.status, 200);
    recovery = enabled.data.recovery_codes;
    assert.equal(recovery.length, 10);
    assert.deepEqual((await crm.request('GET', '/api/account')).data.two_factor, { enabled: true, recovery_left: 10 });
    const stored = crm.db.prepare('SELECT recovery_hashes FROM users').get().recovery_hashes;
    assert.ok(!recovery.some(code => stored.includes(code)), 'only hashes of the recovery codes are kept');
  });

  test('a password alone no longer signs in; the code does, once', async () => {
    const plain = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD });
    assert.equal(plain.status, 401);
    assert.equal(plain.data.two_factor, true);
    const wrong = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD, code: '12345' });
    assert.equal(wrong.status, 401);
    // The code from the previous step was used when it was turned on; the next one works once.
    const code = codeAt(secret, stepNow() + 1);
    const ok = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD, code });
    assert.equal(ok.status, 200);
    assert.equal((await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD, code })).status, 401, 'a used code cannot be replayed');
    const badPassword = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: 'not the password', code: codeAt(secret, stepNow()) });
    assert.equal(badPassword.status, 401);
    assert.notEqual(badPassword.data.two_factor, true, 'a wrong password does not reveal that two-step sign-in is on');
  });

  test('a recovery code works once', async () => {
    const first = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD, code: recovery[0] });
    assert.equal(first.status, 200);
    crm.jar.csrf = first.data.csrf;
    assert.equal((await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD, code: recovery[0] })).status, 401);
    const again = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD, code: recovery[1].toLowerCase() });
    assert.equal(again.status, 200, 'recovery codes are not case sensitive');
    crm.jar.csrf = again.data.csrf;
    assert.equal((await crm.request('GET', '/api/account')).data.two_factor.recovery_left, 8);
  });

  test('new recovery codes and turning it off both need the password', async () => {
    assert.equal((await crm.request('POST', '/api/2fa/recovery', { password: 'wrong password!' })).status, 400);
    const fresh = await crm.request('POST', '/api/2fa/recovery', { password: PASSWORD });
    assert.equal(fresh.data.recovery_codes.length, 10);
    assert.equal((await crm.request('POST', '/api/2fa/disable', { password: PASSWORD, code: 'nope' })).status, 400);
    assert.equal((await crm.request('POST', '/api/2fa/disable', { password: PASSWORD, code: codeAt(secret, stepNow()) })).status, 200);
    assert.equal((await crm.request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD })).status, 200);
  });

  test('the complete backup leaves out sign-in secrets', async () => {
    await crm.login();
    const backup = (await crm.request('GET', '/api/export/backup.json')).data;
    const text = JSON.stringify(backup);
    assert.doesNotMatch(text, /totp_secret|recovery_hashes|password_hash/);
  });
});

describe('pages reach the browser as the server wrote them', () => {
  let crm;
  before(async () => { crm = await startCrm({ env: { PORTAL_ORIGIN: 'http://portal.test' } }); await crm.login(); });
  after(() => crm.stop());
  const head = (path, host) => new Promise((resolve, reject) => {
    const { port } = new URL(crm.base);
    httpRequest({ host: '127.0.0.1', port, path, headers: { Host: host } }, response => {
      response.resume();
      resolve({ status: response.statusCode, type: response.headers['content-type'], cache: response.headers['cache-control'] });
    }).on('error', reject).end();
  });

  test('HTML says no-transform, so the CDN adds no analytics script the policy would block', async () => {
    const staff = new URL(crm.base).host;
    for (const [path, host] of [['/', staff], ['/portal/', 'portal.test']]) {
      const page = await head(path, host);
      assert.equal(page.status, 200, path);
      assert.match(page.type, /^text\/html/, path);
      assert.equal(page.cache, 'no-store, no-transform', path);
    }
    const { data: { id } } = await crm.request('POST', '/api/companies', { name: 'Statement Preview LLC' });
    const preview = await crm.request('GET', `/api/documents/statement/${id}`);
    assert.equal(preview.status, 200);
    assert.equal(preview.headers.get('cache-control'), 'no-store, no-transform', 'document previews too');
  });

  test('scripts, styles and API answers stay compressible at the edge', async () => {
    const staff = new URL(crm.base).host;
    for (const path of ['/app.js', '/app.css']) assert.doesNotMatch((await head(path, staff)).cache, /no-transform/, path);
    assert.equal((await crm.request('GET', '/api/session')).headers.get('cache-control'), 'no-store');
  });
});
