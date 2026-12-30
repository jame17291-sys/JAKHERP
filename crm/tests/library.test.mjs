import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { createUser } from '../server/auth.mjs';
import { restoreAll } from '../server/backup.mjs';
import { all, get, openDatabase, run } from '../server/db.mjs';
import { PART_BYTES } from '../server/library.mjs';
import { startCrm } from './helpers.mjs';

const WORD = ['synthetic', 'library', 'login', '1'].join('-');   // built, so no password-shaped literal
const pdf = text => Buffer.from(`%PDF-1.4 ${text}`);

describe('JAKH’s own documents: staff only, by role, with versions', () => {
  let crm;
  let clock = Date.parse('2026-12-30T08:00:00Z');
  const staff = {};
  before(async () => {
    crm = await startCrm({ now: () => clock });
    await crm.login();
    for (const role of ['sales', 'admin']) {
      const userId = createUser(crm.db, { email: `${role}@example.com`, name: `Test ${role}`, password: WORD }, clock);
      run(crm.db, 'UPDATE users SET role = ? WHERE id = ?', role, userId);
      const jar = { cookie: '', csrf: '' };
      const call = async (method, path, body, raw = false) => {
        const response = await fetch(crm.base + path, { method, headers: { Origin: crm.base, 'Content-Type': 'application/json', Cookie: jar.cookie, 'X-CSRF-Token': jar.csrf },
          body: method === 'GET' ? undefined : JSON.stringify(body ?? {}) });
        const cookie = response.headers.get('set-cookie');
        if (cookie) jar.cookie = cookie.split(';')[0];
        return raw ? response : { status: response.status, data: await response.json().catch(() => null) };
      };
      jar.csrf = (await call('POST', '/api/login', { email: `${role}@example.com`, password: WORD })).data.csrf;
      staff[role] = call;
    }
  });
  after(() => crm.stop());

  async function send(content, { name = 'pack.pdf', type = 'application/pdf', request = crm.request } = {}) {
    const started = await request('POST', '/api/library/uploads', { name, type, size: content.length });
    assert.equal(started.status, 200, JSON.stringify(started.data));
    const { upload, part_bytes: size } = started.data;
    for (let index = 0; index * size < content.length; index += 1) {
      const data = content.subarray(index * size, (index + 1) * size).toString('base64');
      assert.ok(JSON.stringify({ upload, index, data }).length < 1024 * 1024, 'every part fits the gateway’s 1 MB limit');
      assert.equal((await request('POST', '/api/library/uploads/part', { upload, index, data })).status, 200);
    }
    return upload;
  }
  const list = async (request = crm.request) => (await request('GET', '/api/library')).data.documents;

  test('a file larger than one request arrives complete and downloads as it was', async () => {
    const content = Buffer.concat([pdf('large '), Buffer.alloc(PART_BYTES * 3 + 17, 'x')]);
    const added = await crm.request('POST', '/api/library', { title: 'Synthetic pack', access: 'admin', note: 'Internal.', upload: await send(content) });
    assert.equal(added.status, 200, JSON.stringify(added.data));
    const [document] = await list();
    assert.equal(document.title, 'Synthetic pack');
    assert.equal(document.files.length, 1);
    assert.equal(document.files[0].size, content.length);
    assert.equal(document.files[0].added_by, 'Test Owner');
    assert.ok(!('content' in document.files[0]) && !('sha256' in document.files[0]));
    const response = await crm.request('GET', `/api/library/files/${document.files[0].id}`, undefined, { raw: true });
    assert.equal(response.headers.get('content-disposition'), 'attachment; filename="pack.pdf"');
    assert.match(response.headers.get('content-security-policy'), /sandbox/);
    assert.ok(Buffer.from(await response.arrayBuffer()).equals(content));
  });

  test('an “Admins only” document does not exist for the other roles; a team one does', async () => {
    const [document] = await list();
    const file = document.files[0].id;
    assert.deepEqual(await list(staff.sales), []);
    assert.equal((await staff.sales('GET', `/api/library/files/${file}`)).status, 404);
    assert.equal((await staff.admin('GET', `/api/library/files/${file}`, undefined, true)).status, 200);
    const shared = await crm.request('PATCH', `/api/library/${document.id}`, { version: document.version, access: 'team' });
    assert.equal(shared.status, 200);
    assert.equal((await list(staff.sales)).length, 1);
    assert.equal((await staff.sales('GET', `/api/library/files/${file}`, undefined, true)).status, 200);
    assert.equal((await crm.request('PATCH', `/api/library/${document.id}`, { version: document.version, access: 'admin' })).status, 409, 'an old version is refused');
    assert.equal((await crm.request('PATCH', `/api/library/${document.id}`, { version: document.version + 1, access: 'admin' })).status, 200);
    assert.deepEqual(await list(staff.sales), []);
  });

  test('only admins add, change or delete', async () => {
    const [document] = await list();
    for (const [method, path] of [['POST', '/api/library'], ['POST', '/api/library/uploads'], ['POST', '/api/library/uploads/part'], ['PATCH', `/api/library/${document.id}`],
      ['POST', `/api/library/${document.id}/files`], ['DELETE', `/api/library/${document.id}`]]) {
      assert.equal((await staff.sales(method, path, { version: document.version })).status, 403, `${method} ${path}`);
    }
    assert.equal((await list()).length, 1);
  });

  test('without signing in, from the portal or through ticket files, there is nothing', async () => {
    const [document] = await list();
    const file = document.files[0].id;
    for (const path of ['/api/library', `/api/library/files/${file}`]) assert.equal((await fetch(crm.base + path)).status, 401, path);
    assert.equal((await crm.request('GET', `/api/files/${file}`)).status, 404, 'the ticket download only knows ticket files');
    const portal = await fetch(`${crm.base}/portal/files/${file}`, { redirect: 'manual' });
    assert.notEqual(portal.status, 200);
  });

  test('a new version keeps the earlier one; the same file again is refused', async () => {
    const [document] = await list();
    clock += 60_000;
    assert.equal((await crm.request('POST', `/api/library/${document.id}/files`, { upload: await send(pdf('two'), { name: 'pack-2.pdf' }) })).status, 200);
    const [after2] = await list();
    assert.deepEqual(after2.files.map(file => file.name), ['pack-2.pdf', 'pack.pdf']);
    assert.equal(after2.version, document.version + 1);
    const again = await crm.request('POST', `/api/library/${document.id}/files`, { upload: await send(pdf('two'), { name: 'copy.pdf' }) });
    assert.equal(again.status, 400);
    assert.equal(again.data.field, 'file');
    assert.equal((await crm.request('POST', '/api/library/999/files', { upload: await send(pdf('lost')) })).status, 404);
  });

  test('wrong types, sizes, order, owner and age are refused, and nothing is saved', async () => {
    const start = body => crm.request('POST', '/api/library/uploads', body);
    assert.equal((await start({ name: 'page.html', type: 'text/html', size: 10 })).status, 400);
    assert.equal((await start({ name: 'big.pdf', type: 'application/pdf', size: 5 * 1024 * 1024 + 1 })).status, 400);
    assert.equal((await start({ name: 'none.pdf', type: 'application/pdf', size: 0 })).status, 400);
    const save = upload => crm.request('POST', '/api/library', { title: 'Refused', access: 'admin', upload });
    assert.equal((await save(undefined)).data.field, 'file');
    assert.match((await save(await send(Buffer.from('<script>alert(1)</script>')))).data.message, /does not match its type/);

    const { upload } = (await start({ name: 'a.pdf', type: 'application/pdf', size: 20 })).data;
    const part = (index, bytes, request = crm.request) => request('POST', '/api/library/uploads/part', { upload, index, data: Buffer.from(bytes).toString('base64') });
    assert.equal((await part(1, '%PDF-')).status, 400, 'out of order');
    assert.equal((await part(0, '%PDF-', staff.admin)).status, 400, 'someone else’s upload');
    assert.equal((await part(0, 'x'.repeat(21))).status, 400, 'more than announced');
    assert.equal((await part(0, '%PDF-1.4 ')).status, 200);
    assert.match((await save(upload)).data.message, /interrupted/, 'incomplete');
    assert.equal((await part(1, 'x'.repeat(11))).status, 200);
    clock += 16 * 60_000;
    assert.match((await save(upload)).data.message, /interrupted/, 'too old');
    assert.equal((await crm.request('POST', '/api/library', { title: 'Refused', access: 'everyone', upload: await send(pdf('x')) })).status, 400);
    assert.equal((await list()).length, 1);
  });

  test('the backup has the documents and restores them; deleting removes every version', async () => {
    const backup = (await crm.request('GET', '/api/export/backup.json')).data;
    assert.equal(backup.tables.library_documents.length, 1);
    assert.equal(backup.tables.library_files.length, 2);
    assert.ok(backup.tables.files.every(row => !('content' in row)));
    const empty = openDatabase(':memory:');
    restoreAll(empty, backup);
    assert.deepEqual(all(empty, 'SELECT title, access FROM library_documents').map(row => ({ ...row })), [{ title: 'Synthetic pack', access: 'admin' }]);
    assert.equal(get(empty, 'SELECT count(*) AS n FROM library_files').n, 2);
    assert.equal(all(empty, 'PRAGMA foreign_key_check').length, 0);
    empty.close();
    const [document] = await list();
    assert.equal((await crm.request('DELETE', `/api/library/${document.id}`)).status, 200);
    assert.deepEqual(await list(), []);
    for (const table of ['library_documents', 'library_files', 'files']) assert.equal(get(crm.db, `SELECT count(*) AS n FROM ${table}`).n, 0, table);
    assert.equal(all(crm.db, 'PRAGMA foreign_key_check').length, 0);
    assert.equal((await crm.request('DELETE', `/api/library/${document.id}`)).status, 404);
  });
});
