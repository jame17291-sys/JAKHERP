// SQLite storage (Node's built-in node:sqlite). One file, write-ahead log,
// foreign keys on. Schema changes are numbered migrations in PRAGMA user_version.
import { DatabaseSync } from 'node:sqlite';
import { HttpError } from './validate.mjs';

const MIGRATIONS = [
  `
  CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    password_changed_at TEXT NOT NULL
  );
  CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    seen_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
  );
  CREATE INDEX sessions_user ON sessions(user_id);
  CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

  CREATE TABLE companies (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    segment TEXT,
    size TEXT,
    emirate TEXT,
    website TEXT,
    phone TEXT,
    notes TEXT,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX companies_name ON companies(name COLLATE NOCASE);

  CREATE TABLE contacts (
    id INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    title TEXT,
    role TEXT,
    email TEXT COLLATE NOCASE,
    phone TEXT,
    language TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX contacts_company ON contacts(company_id);
  CREATE INDEX contacts_email ON contacts(email);

  CREATE TABLE deals (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    stage TEXT NOT NULL,
    source TEXT NOT NULL,
    users INTEGER,
    price_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    implementation_cents INTEGER,
    expected_close TEXT,
    demo_at TEXT,
    next_step TEXT,
    next_step_date TEXT,
    lost_reason TEXT,
    notes TEXT,
    stage_changed_at TEXT NOT NULL,
    closed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX deals_company ON deals(company_id);
  CREATE INDEX deals_stage ON deals(stage);

  CREATE TABLE enquiries (
    id INTEGER PRIMARY KEY,
    submission_id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL COLLATE NOCASE,
    company TEXT,
    phone TEXT,
    role TEXT,
    company_size TEXT,
    contact_topic TEXT,
    message TEXT NOT NULL,
    language TEXT NOT NULL,
    received_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    replied_at TEXT,
    follow_up_date TEXT,
    notes TEXT,
    deal_id INTEGER REFERENCES deals(id) ON DELETE SET NULL,
    contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
    origin TEXT NOT NULL DEFAULT 'website',
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX enquiries_status ON enquiries(status, received_at);
  CREATE INDEX enquiries_email ON enquiries(email);

  CREATE TABLE subscriptions (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    deal_id INTEGER REFERENCES deals(id) ON DELETE SET NULL,
    status TEXT NOT NULL,
    users INTEGER NOT NULL,
    price_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    billing_cycle TEXT NOT NULL,
    start_date TEXT,
    implementation_stage TEXT NOT NULL,
    go_live_target TEXT,
    system_address TEXT,
    next_step TEXT,
    next_step_date TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX subscriptions_company ON subscriptions(company_id);

  CREATE TABLE invoices (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    subscription_id INTEGER REFERENCES subscriptions(id) ON DELETE SET NULL,
    number TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT NOT NULL,
    issue_date TEXT NOT NULL,
    due_date TEXT,
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    status TEXT NOT NULL,
    paid_date TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX invoices_company ON invoices(company_id);
  CREATE INDEX invoices_status ON invoices(status, due_date);

  CREATE TABLE activities (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    body TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    company_id INTEGER REFERENCES companies(id) ON DELETE CASCADE,
    contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
    deal_id INTEGER REFERENCES deals(id) ON DELETE CASCADE,
    enquiry_id INTEGER REFERENCES enquiries(id) ON DELETE CASCADE,
    subscription_id INTEGER REFERENCES subscriptions(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
  );
  CREATE INDEX activities_company ON activities(company_id, occurred_at);
  CREATE INDEX activities_deal ON activities(deal_id, occurred_at);
  CREATE INDEX activities_enquiry ON activities(enquiry_id, occurred_at);
  CREATE INDEX activities_subscription ON activities(subscription_id, occurred_at);
  `,
  `
  CREATE TABLE quotes (
    id INTEGER PRIMARY KEY,
    number TEXT NOT NULL UNIQUE COLLATE NOCASE,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    deal_id INTEGER REFERENCES deals(id) ON DELETE SET NULL,
    contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
    status TEXT NOT NULL,
    language TEXT NOT NULL,
    currency TEXT NOT NULL,
    issue_date TEXT NOT NULL,
    valid_until TEXT,
    billing_cycle TEXT NOT NULL,
    term_months INTEGER NOT NULL,
    tax_bp INTEGER NOT NULL DEFAULT 0,
    tax_label TEXT,
    intro TEXT,
    terms TEXT,
    notes TEXT,
    sent_at TEXT,
    decided_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX quotes_company ON quotes(company_id);
  CREATE INDEX quotes_deal ON quotes(deal_id);
  CREATE INDEX quotes_status ON quotes(status, valid_until);
  CREATE TABLE quote_lines (
    id INTEGER PRIMARY KEY,
    quote_id INTEGER NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    description TEXT NOT NULL,
    frequency TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_cents INTEGER NOT NULL,
    discount_bp INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
  );
  CREATE INDEX quote_lines_quote ON quote_lines(quote_id, position);
  `,
];

export const SCHEMA_VERSION = MIGRATIONS.length;

export function openDatabase(path) {
  const db = new DatabaseSync(path);
  db.exec('PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000; PRAGMA synchronous = NORMAL;');
  const current = db.prepare('PRAGMA user_version').get().user_version;
  if (current > MIGRATIONS.length) throw new Error(`The database is newer (schema ${current}) than this JAKH CRM (schema ${MIGRATIONS.length}).`);
  for (let index = current; index < MIGRATIONS.length; index += 1) {
    transaction(db, () => {
      db.exec(MIGRATIONS[index]);
      db.exec(`PRAGMA user_version = ${index + 1}`);
    });
  }
  return db;
}

export function transaction(db, work) {
  db.exec('BEGIN IMMEDIATE');
  try {
    const result = work();
    db.exec('COMMIT');
    return result;
  } catch (error) {
    db.exec('ROLLBACK');
    throw error;
  }
}

function bindable(value) {
  if (value === undefined) return null;
  if (typeof value === 'boolean') return value ? 1 : 0;
  return value;
}

export function all(db, sql, ...params) {
  return db.prepare(sql).all(...params.map(bindable));
}

export function get(db, sql, ...params) {
  return db.prepare(sql).get(...params.map(bindable));
}

export function run(db, sql, ...params) {
  return db.prepare(sql).run(...params.map(bindable));
}

export function insert(db, table, values) {
  const keys = Object.keys(values);
  const sql = `INSERT INTO ${table} (${keys.join(', ')}) VALUES (${keys.map(() => '?').join(', ')})`;
  return Number(run(db, sql, ...keys.map(key => values[key])).lastInsertRowid);
}

/** Optimistic update: only applies when the caller saw the current version. */
export function update(db, table, id, version, values, now) {
  const keys = Object.keys(values);
  const assignments = keys.map(key => `${key} = ?`);
  const sql = `UPDATE ${table} SET ${[...assignments, 'updated_at = ?', 'version = version + 1'].join(', ')} WHERE id = ? AND version = ?`;
  const result = run(db, sql, ...keys.map(key => values[key]), now, id, version);
  if (result.changes === 1) return;
  if (!get(db, `SELECT id FROM ${table} WHERE id = ?`, id)) throw new HttpError(404, 'This record no longer exists.');
  throw new HttpError(409, 'This record was changed somewhere else. It has been reloaded; please make your change again.');
}

/** Internal update without a version check (system changes inside a transaction). */
export function touch(db, table, id, values, now) {
  const keys = Object.keys(values);
  const sql = `UPDATE ${table} SET ${[...keys.map(key => `${key} = ?`), 'updated_at = ?', 'version = version + 1'].join(', ')} WHERE id = ?`;
  run(db, sql, ...keys.map(key => values[key]), now, id);
}

export function settings(db) {
  return Object.fromEntries(all(db, 'SELECT key, value FROM settings').map(row => [row.key, row.value]));
}

export function setSetting(db, key, value) {
  run(db, 'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value', key, String(value));
}
