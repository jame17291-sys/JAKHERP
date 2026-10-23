import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { sha256, verifyPassword } from '../server/auth.mjs';
import { get, openDatabase } from '../server/db.mjs';

const CLI = fileURLToPath(new URL('../bin/crm.mjs', import.meta.url));
let folder;
let env;
const crm = (args, input = '') => {
  const result = spawnSync(process.execPath, [CLI, ...args], { env, input, encoding: 'utf8' });
  return { code: result.status, out: result.stdout.trim() ? JSON.parse(result.stdout) : null, err: result.stderr };
};

before(() => {
  folder = mkdtempSync(join(tmpdir(), 'jakh-crm-cli-'));
  env = { ...process.env, CRM_DB: join(folder, 'crm.sqlite') };
});
after(() => rmSync(folder, { recursive: true, force: true }));

test('add-user and set-password read the password from standard input', () => {
  assert.equal(crm(['add-user', '--email', 'owner@example.com', '--name', 'Owner'], 'too-short\n').code, 1);
  assert.equal(crm(['add-user', '--email', 'owner@example.com', '--name', 'Owner'], 'a-long-enough-password\n').code, 0);
  assert.equal(crm(['set-password', '--email', 'owner@example.com'], 'another-long-password\n').code, 0);
  const db = openDatabase(env.CRM_DB);
  assert.ok(verifyPassword('another-long-password', get(db, 'SELECT password_hash FROM users').password_hash));
  db.close();
});

test('the intake key is kept only as its SHA-256', () => {
  const key = 'k'.repeat(48);
  assert.equal(crm(['set-intake-key'], `${key}\n`).code, 0);
  const db = openDatabase(env.CRM_DB);
  assert.equal(get(db, "SELECT value FROM settings WHERE key = 'intake_key_sha256'").value, sha256(key));
  db.close();
  assert.equal(crm(['set-intake-hash'], 'not-a-hash\n').code, 1);
});

test('import-erp-enquiries takes the move_enquiries.py export and is repeatable', () => {
  const rows = [
    { submission_id: 'erp-export-0000000001', kind: 'demo', name: 'Exported Person', email: 'exported@example.com', company: 'Exported LLC', phone: null, role: 'owner',
      company_size: '11-50', contact_topic: null, message: 'An exported synthetic enquiry for the test.', language: 'en', received_at: '2026-10-22 18:31:02',
      state: 'contacted', follow_up_date: '2026-10-28', notes: 'Spoke on the phone.' },
    { submission_id: 'erp-export-0000000002', kind: 'contact', name: 'Second Person', email: 'second@example.com', company: 'Second LLC', phone: '+971 4 000 0000', role: null,
      company_size: null, contact_topic: 'sales', message: 'Another exported synthetic enquiry.', language: 'ar', received_at: '2026-10-21 08:00:00',
      state: 'new', follow_up_date: null, notes: null },
  ];
  const file = join(folder, 'export.json');
  writeFileSync(file, JSON.stringify(rows));
  assert.deepEqual(crm(['import-erp-enquiries', file]).out, { total: 2, created: 2, already_here: 0, missing: 0 });
  assert.deepEqual(crm(['import-erp-enquiries', file]).out, { total: 2, created: 0, already_here: 2, missing: 0 });
  const db = openDatabase(env.CRM_DB);
  const first = get(db, "SELECT * FROM enquiries WHERE submission_id = 'erp-export-0000000001'");
  assert.equal(first.received_at, '2026-10-22T18:31:02.000Z');
  assert.equal(first.status, 'replied');
  assert.equal(first.follow_up_date, '2026-10-28');
  assert.match(first.notes, /Spoke on the phone\.\n\nJAKH ERP status: Contacted\./);
  db.close();

  writeFileSync(file, JSON.stringify([{ ...rows[0], submission_id: 'erp-export-0000000003', email: 'broken' }]));
  assert.equal(crm(['import-erp-enquiries', file]).code, 1, 'one bad row imports nothing');
});

test('backup makes a checked copy and status reports counts only', () => {
  const result = crm(['backup', join(folder, 'backups')]);
  assert.equal(result.code, 0, result.err);
  assert.equal(result.out.integrity, 'ok');
  assert.equal(result.out.matches_live, true);
  assert.equal(result.out.records.enquiries, 2);
  const status = crm(['status']).out;
  assert.equal(status.users, 1);
  assert.equal(status.intake_key, true);
  assert.equal(status.integrity, 'ok');
  assert.doesNotMatch(JSON.stringify(status), /example\.com/);
});

test('restore-test restores the newest backup into scratch databases and checks it', () => {
  const db = openDatabase(env.CRM_DB);
  const content = Buffer.from('%PDF-1.4 synthetic attachment');
  db.prepare("INSERT INTO files (name, type, size, sha256, content, created_at) VALUES ('a.pdf', 'application/pdf', ?, ?, ?, '2026-10-23T00:00:00Z')")
    .run(content.length, sha256(content), content);
  db.close();
  const backups = join(folder, 'restore-test');
  assert.equal(crm(['backup', backups]).code, 0);
  const result = crm(['restore-test', backups]);
  assert.equal(result.code, 0, result.err);
  assert.equal(result.out.ok, true);
  assert.equal(result.out.integrity, 'ok');
  assert.equal(result.out.foreign_key_problems, 0);
  assert.equal(result.out.file_contents_match, true);
  assert.equal(result.out.json, 'restored, same records');
  assert.equal(result.out.records.files, 1);

  // A damaged copy fails, with a non-zero exit for the timer and the alert.
  const damaged = join(folder, 'damaged');
  crm(['backup', damaged]);
  const name = readdirSync(damaged).find(item => item.endsWith('.sqlite'));
  const copy = openDatabase(join(damaged, name));
  copy.prepare("UPDATE files SET content = X'00'").run();
  copy.close();
  const failed = crm(['restore-test', damaged]);
  assert.equal(failed.code, 1);
  assert.equal(failed.out.ok, false);
  assert.equal(failed.out.file_contents_match, false);
  assert.equal(crm(['restore-test', join(folder, 'nothing-here')]).code, 1);
});
