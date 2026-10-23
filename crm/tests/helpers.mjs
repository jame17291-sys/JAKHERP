// Test helpers: a JAKH CRM on a random local port with a throwaway database.
import { mkdtempSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp } from '../server/app.mjs';
import { createUser, sha256 } from '../server/auth.mjs';
import { openDatabase, setSetting } from '../server/db.mjs';

export const PASSWORD = 'synthetic-test-password';
export const INTAKE_KEY = 'synthetic-intake-key-for-tests-only-0123456789';

export async function startCrm({ env = {}, notify = null, mailer = null, renderPdf = null, now, fetchImpl } = {}) {
  const folder = mkdtempSync(join(tmpdir(), 'jakh-crm-test-'));
  const db = openDatabase(join(folder, 'crm.sqlite'));
  createUser(db, { email: 'owner@example.com', name: 'Test Owner', password: PASSWORD }, Date.now());
  setSetting(db, 'intake_key_sha256', sha256(INTAKE_KEY));
  const server = createServer(createApp({ db, env, notify, mailer, renderPdf, now, fetchImpl, publicDir: fileURLToPath(new URL('../public', import.meta.url)) }));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  const jar = { cookie: '', csrf: '' };

  async function request(method, path, body, { headers = {}, raw = false } = {}) {
    const response = await fetch(base + path, {
      method,
      headers: { Origin: base, ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(jar.cookie ? { Cookie: jar.cookie } : {}), ...(jar.csrf && method !== 'GET' ? { 'X-CSRF-Token': jar.csrf } : {}), ...headers },
      body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body),
    });
    const setCookie = response.headers.get('set-cookie');
    if (setCookie) jar.cookie = setCookie.split(';')[0];
    if (raw) return response;
    const text = await response.text();
    let data = null;
    try { data = JSON.parse(text); } catch { data = text; }
    return { status: response.status, data, headers: response.headers };
  }

  async function login() {
    const result = await request('POST', '/api/login', { email: 'owner@example.com', password: PASSWORD });
    jar.csrf = result.data.csrf;
    return result;
  }

  function intake(payload, key = INTAKE_KEY) {
    return fetch(`${base}/jakh-intake/enquiry`, {
      method: 'POST', headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' }, body: typeof payload === 'string' ? payload : JSON.stringify(payload),
    }).then(async response => ({ status: response.status, data: await response.json() }));
  }

  async function stop() {
    await new Promise(resolve => server.close(resolve));
    db.close();
    rmSync(folder, { recursive: true, force: true });
  }
  return { base, db, jar, request, login, intake, stop, folder };
}

let counter = 0;
export function submission(overrides = {}) {
  counter += 1;
  return {
    type: 'demo', name: 'Synthetic Visitor', email: 'visitor@example.com', company: 'Synthetic Contracting LLC',
    message: 'A synthetic demo request used only by the tests.', phone: '+971 50 000 0000', role: 'director', companySize: '51-200',
    contactTopic: '', language: 'en', submissionId: `00000000-0000-4000-8000-${String(counter).padStart(12, '0')}`, ...overrides,
  };
}
