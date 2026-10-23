#!/usr/bin/env node
// Owner tasks for JAKH CRM, run where the database is (inside the container):
//   node bin/crm.mjs status
//   node bin/crm.mjs add-user --email you@example.com --name "Your name"   (asks for a password)
//   node bin/crm.mjs set-password --email you@example.com                  (asks for a password)
//   node bin/crm.mjs reset-2fa --email you@example.com                     two-step sign-in off (a lost phone)
//   node bin/crm.mjs set-intake-key  < key      the website's ENQUIRY_INTAKE_KEY; only its SHA-256 is kept
//   node bin/crm.mjs set-intake-hash < sha256   the same, when only the SHA-256 is at hand
//   node bin/crm.mjs set-inbound-key < key      the key Brevo's inbound webhook presents; only its SHA-256 is kept
//   node bin/crm.mjs set-demo-key < key         the key for the demo ERP's /jakh/demo-access (kept as given: it is sent)
//   node bin/crm.mjs import-erp-enquiries FILE  enquiries exported from JAKH ERP (move_enquiries.py export format)
//   node bin/crm.mjs backup DIR                 consistent copy of the database plus a JSON export
//   node bin/crm.mjs export FILE | restore FILE complete JSON backup / restore into an empty CRM
//   node bin/crm.mjs restore-test DIR           restores the newest backup in DIR into scratch databases and
//                                               checks it (the live database is not touched)
// Passwords and keys are read from the terminal or standard input, never from arguments.
import { createHash } from 'node:crypto';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createUser, setPassword, sha256 } from '../server/auth.mjs';
import { TABLES, exportAll, restoreAll } from '../server/backup.mjs';
import { DatabaseSync } from 'node:sqlite';
import { SCHEMA_VERSION, all, get, openDatabase, setSetting, transaction } from '../server/db.mjs';
import { cleanSubmission, storeEnquiry } from '../server/intake.mjs';

const ERP_STATUS = { new: 'new', contacted: 'replied', demo_booked: 'replied', won: 'replied', not_fit: 'not_fit', spam: 'spam' };
const ERP_STATUS_LABEL = { contacted: 'Contacted', demo_booked: 'Demo booked', won: 'Won' };

function fail(message) {
  console.error(`crm: ${message}`);
  process.exit(1);
}

function option(args, name) {
  const index = args.indexOf(`--${name}`);
  return index >= 0 ? args[index + 1] : undefined;
}

async function readSecret(prompt) {
  if (!process.stdin.isTTY) {
    const chunks = [];
    for await (const chunk of process.stdin) chunks.push(chunk);
    return Buffer.concat(chunks).toString('utf8').replace(/\r?\n$/, '');
  }
  process.stderr.write(prompt);
  process.stdin.setRawMode(true);
  process.stdin.resume();
  return new Promise(done => {
    let value = '';
    process.stdin.on('data', function onData(buffer) {
      for (const character of buffer.toString('utf8')) {
        if (character === '\r' || character === '\n') {
          process.stdin.setRawMode(false);
          process.stdin.pause();
          process.stdin.off('data', onData);
          process.stderr.write('\n');
          return done(value);
        }
        if (character === '\u0003') process.exit(130);
        if (character === '\u007f') value = value.slice(0, -1);
        else value += character;
      }
    });
  });
}

async function newPassword() {
  const first = await readSecret('New password (at least 12 characters): ');
  if (process.stdin.isTTY && first !== await readSecret('Type it again: ')) fail('The two passwords are different. Nothing changed.');
  return first;
}

function counts(db) {
  return Object.fromEntries(TABLES.map(table => [table, get(db, `SELECT count(*) AS n FROM ${table}`).n]));
}

const commands = {
  status(db) {
    const intake = get(db, "SELECT value FROM settings WHERE key = 'intake_key_sha256'");
    return { schema: SCHEMA_VERSION, users: get(db, 'SELECT count(*) AS n FROM users WHERE active = 1').n, intake_key: Boolean(intake), records: counts(db),
      integrity: get(db, 'PRAGMA integrity_check').integrity_check };
  },
  async 'add-user'(db, args) {
    const email = option(args, 'email');
    const name = option(args, 'name') || 'Owner';
    if (!email || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) fail('Give --email.');
    if (get(db, 'SELECT id FROM users WHERE email = ?', email)) fail('That user already exists; use set-password.');
    const id = createUser(db, { email, name, password: await newPassword() }, Date.now());
    return { user: id, created: true };
  },
  async 'set-password'(db, args) {
    const user = get(db, 'SELECT id FROM users WHERE email = ?', option(args, 'email') || '');
    if (!user) fail('No user with that --email.');
    setPassword(db, user.id, await newPassword(), Date.now());
    return { user: user.id, password_changed: true, sessions_signed_out: true };
  },
  'reset-2fa'(db, args) {
    const user = get(db, 'SELECT id FROM users WHERE email = ?', option(args, 'email') || '');
    if (!user) fail('No user with that --email.');
    db.prepare('UPDATE users SET totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL, recovery_hashes = NULL WHERE id = ?').run(user.id);
    db.prepare('DELETE FROM sessions WHERE user_id = ?').run(user.id);
    return { user: user.id, two_step_sign_in: 'off', sessions_signed_out: true };
  },
  async 'set-intake-key'(db) {
    const key = (await readSecret('Website intake key: ')).trim();
    if (key.length < 32) fail('The key must be at least 32 characters.');
    setSetting(db, 'intake_key_sha256', sha256(key));
    return { intake_key: 'set', sha256_prefix: sha256(key).slice(0, 8) };
  },
  async 'set-inbound-key'(db) {
    const key = (await readSecret('Inbound email webhook key: ')).trim();
    if (key.length < 32 || key.length > 512 || /[\s:]/.test(key)) fail('The key must be 32 to 512 characters, without spaces or colons.');
    setSetting(db, 'inbound_key_sha256', sha256(key));
    return { inbound_key: 'set', sha256_prefix: sha256(key).slice(0, 8) };
  },
  async 'set-demo-key'(db) {
    const key = (await readSecret('Demo access key: ')).trim();
    if (key.length < 32 || key.length > 512 || /\s/.test(key)) fail('The key must be 32 to 512 characters without spaces.');
    setSetting(db, 'demo_access_key', key);
    return { demo_access_key: 'set', sha256_prefix: sha256(key).slice(0, 8) };
  },
  async 'set-intake-hash'(db) {
    const hash = (await readSecret('SHA-256 of the website intake key: ')).trim().toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(hash)) fail('Give 64 hexadecimal characters.');
    setSetting(db, 'intake_key_sha256', hash);
    return { intake_key: 'set', sha256_prefix: hash.slice(0, 8) };
  },
  'import-erp-enquiries'(db, args) {
    const file = args[0] || fail('Give the export file.');
    const rows = JSON.parse(readFileSync(file, 'utf8'));
    if (!Array.isArray(rows)) fail('The file is not a list of enquiries.');
    const result = { total: rows.length, created: 0, already_here: 0 };
    transaction(db, () => {
      for (const [index, row] of rows.entries()) {
        const values = cleanSubmission({
          type: row.kind, name: row.name, email: row.email, company: row.company || '', message: row.message, phone: row.phone || '',
          role: row.role || '', companySize: row.company_size || '', contactTopic: row.contact_topic || '', language: row.language || 'en',
          submissionId: row.submission_id,
        });
        if (!values) throw new Error(`Enquiry ${index + 1} in the file is not valid; nothing was imported.`);
        const received = new Date(`${String(row.received_at).replace(' ', 'T')}${/Z|[+-]\d\d:?\d\d$/.test(row.received_at) ? '' : 'Z'}`);
        if (Number.isNaN(received.getTime())) throw new Error(`Enquiry ${index + 1} has no readable received time; nothing was imported.`);
        const status = ERP_STATUS[row.state] || 'new';
        const notes = [row.notes || '', ERP_STATUS_LABEL[row.state] ? `JAKH ERP status: ${ERP_STATUS_LABEL[row.state]}.` : ''].filter(Boolean).join('\n\n') || null;
        const outcome = storeEnquiry(db, values, Date.now(), {
          origin: 'website', receivedAt: received.toISOString(), status, notes, followUp: row.follow_up_date || null,
          repliedAt: status === 'replied' ? received.toISOString() : null,
        });
        if (outcome.created) result.created += 1; else result.already_here += 1;
      }
    });
    const ids = new Set(all(db, 'SELECT submission_id FROM enquiries').map(row => row.submission_id));
    result.missing = rows.filter(row => !ids.has(row.submission_id)).length;
    return result;
  },
  backup(db, args) {
    const folder = resolve(args[0] || fail('Give the backup folder.'));
    mkdirSync(folder, { recursive: true, mode: 0o700 });
    const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
    const database = join(folder, `crm-${stamp}.sqlite`);
    const exported = join(folder, `crm-${stamp}.json`);
    db.exec(`VACUUM INTO '${database.replace(/'/g, "''")}'`);
    writeFileSync(exported, JSON.stringify(exportAll(db, Date.now())), { mode: 0o600 });
    const check = openDatabase(database);
    const copied = counts(check);
    const integrity = get(check, 'PRAGMA integrity_check').integrity_check;
    check.close();
    const digest = path => createHash('sha256').update(readFileSync(path)).digest('hex');
    return { database, json: exported, bytes: statSync(database).size, sha256: digest(database), json_sha256: digest(exported), integrity, records: copied,
      matches_live: JSON.stringify(copied) === JSON.stringify(counts(db)) };
  },
  export(db, args) {
    const file = args[0] || fail('Give the output file.');
    writeFileSync(file, JSON.stringify(exportAll(db, Date.now()), null, 1), { mode: 0o600 });
    return { file, records: counts(db) };
  },
  restore(db, args) {
    const file = args[0] || fail('Give the backup file.');
    return { restored: restoreAll(db, JSON.parse(readFileSync(file, 'utf8'))) };
  },
  'restore-test'(_db, args) {
    const folder = resolve(args[0] || fail('Give the folder with the backup files.'));
    const stamp = readdirSync(folder).filter(name => /^crm-\d{8}T\d{6}Z\.sqlite$/.test(name)).sort().at(-1)?.slice(4, -7);
    if (!stamp) fail(`No crm-*.sqlite backup in ${folder}.`);
    const scratch = mkdtempSync(join(tmpdir(), 'crm-restore-test-'));
    try {
      // 1. The database copy, opened as the CRM would open it after a restore (older schemas are migrated).
      copyFileSync(join(folder, `crm-${stamp}.sqlite`), join(scratch, 'copy.sqlite'));
      const probe = new DatabaseSync(join(scratch, 'copy.sqlite'), { readOnly: true });
      const schemaFrom = probe.prepare('PRAGMA user_version').get().user_version;
      probe.close();
      const copy = openDatabase(join(scratch, 'copy.sqlite'));
      const result = { backup: stamp, schema_from: schemaFrom, schema: SCHEMA_VERSION, integrity: get(copy, 'PRAGMA integrity_check').integrity_check,
        foreign_key_problems: all(copy, 'PRAGMA foreign_key_check').length, users: get(copy, 'SELECT count(*) AS n FROM users WHERE active = 1').n, records: counts(copy) };
      const files = all(copy, 'SELECT sha256, content FROM files');
      result.file_contents_match = files.every(file => file.content && createHash('sha256').update(file.content).digest('hex') === file.sha256);
      copy.close();
      // 2. The JSON export, restored into a new, empty CRM.
      let json = null;
      try { json = JSON.parse(readFileSync(join(folder, `crm-${stamp}.json`), 'utf8')); } catch { result.json = 'missing or unreadable'; }
      if (json && json.schema !== SCHEMA_VERSION) result.json = `schema ${json.schema}: restore it with that CRM version`;
      else if (json) {
        const empty = openDatabase(join(scratch, 'empty.sqlite'));
        restoreAll(empty, json);
        result.json = JSON.stringify(counts(empty)) === JSON.stringify(result.records) ? 'restored, same records' : 'restored, DIFFERENT records';
        result.json_records = counts(empty);
        empty.close();
      }
      result.ok = result.integrity === 'ok' && result.foreign_key_problems === 0 && result.users > 0 && result.file_contents_match
        && (result.json === 'restored, same records' || /^schema /.test(result.json));
      return result;
    } finally {
      rmSync(scratch, { recursive: true, force: true });
    }
  },
};

const [command, ...args] = process.argv.slice(2);
if (!commands[command]) fail(`Commands: ${Object.keys(commands).join(', ')}`);
const db = openDatabase(process.env.CRM_DB || fileURLToPath(new URL('../crm-dev.sqlite', import.meta.url)));
try {
  const result = await commands[command](db, args);
  console.log(JSON.stringify(result));
  if (result?.ok === false) process.exitCode = 1;
} catch (error) {
  fail(error.message);
} finally {
  db.close();
}
