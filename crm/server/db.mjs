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
  `
  ALTER TABLE companies ADD COLUMN address TEXT;
  ALTER TABLE companies ADD COLUMN trn TEXT;
  ALTER TABLE companies ADD COLUMN vat_treatment TEXT NOT NULL DEFAULT 'standard';
  ALTER TABLE quotes ADD COLUMN agreement_version INTEGER;
  ALTER TABLE quotes ADD COLUMN accepted_name TEXT;
  ALTER TABLE quotes ADD COLUMN accepted_title TEXT;
  ALTER TABLE quotes ADD COLUMN accepted_ip TEXT;
  ALTER TABLE quotes ADD COLUMN accepted_sha256 TEXT;
  ALTER TABLE quotes ADD COLUMN decline_reason TEXT;
  ALTER TABLE subscriptions ADD COLUMN quote_id INTEGER REFERENCES quotes(id) ON DELETE SET NULL;
  ALTER TABLE subscriptions ADD COLUMN term_months INTEGER NOT NULL DEFAULT 12;
  ALTER TABLE subscriptions ADD COLUMN term_end TEXT;
  ALTER TABLE subscriptions ADD COLUMN auto_renew INTEGER NOT NULL DEFAULT 1;
  ALTER TABLE subscriptions ADD COLUMN billed_until TEXT;

  ALTER TABLE invoices ADD COLUMN kind TEXT NOT NULL DEFAULT 'invoice';
  ALTER TABLE invoices ADD COLUMN language TEXT NOT NULL DEFAULT 'en';
  ALTER TABLE invoices ADD COLUMN contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL;
  ALTER TABLE invoices ADD COLUMN quote_id INTEGER REFERENCES quotes(id) ON DELETE SET NULL;
  ALTER TABLE invoices ADD COLUMN source_id INTEGER REFERENCES invoices(id) ON DELETE SET NULL;
  ALTER TABLE invoices ADD COLUMN period_start TEXT;
  ALTER TABLE invoices ADD COLUMN period_end TEXT;
  ALTER TABLE invoices ADD COLUMN issued_at TEXT;
  ALTER TABLE invoices ADD COLUMN snapshot TEXT;
  CREATE INDEX invoices_kind ON invoices(kind, status);
  CREATE TABLE invoice_lines (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    description TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_cents INTEGER NOT NULL,
    discount_bp INTEGER NOT NULL DEFAULT 0,
    tax_bp INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
  );
  CREATE INDEX invoice_lines_invoice ON invoice_lines(invoice_id, position);
  INSERT INTO invoice_lines (invoice_id, position, description, quantity, unit_cents, discount_bp, tax_bp, created_at)
    SELECT id, 1, description, 1, amount_cents, 0, 0, created_at FROM invoices;

  CREATE TABLE payments (
    id INTEGER PRIMARY KEY,
    number TEXT NOT NULL UNIQUE COLLATE NOCASE,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    method TEXT NOT NULL,
    reference TEXT,
    notes TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX payments_company ON payments(company_id, date);
  CREATE TABLE payment_allocations (
    id INTEGER PRIMARY KEY,
    payment_id INTEGER NOT NULL REFERENCES payments(id) ON DELETE CASCADE,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    amount_cents INTEGER NOT NULL,
    created_at TEXT NOT NULL
  );
  CREATE INDEX allocations_invoice ON payment_allocations(invoice_id);
  CREATE INDEX allocations_payment ON payment_allocations(payment_id);

  CREATE TABLE legal_documents (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL,
    version INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    status TEXT NOT NULL,
    published_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (key, version)
  );

  CREATE TABLE emails (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    record_id INTEGER,
    company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,
    to_address TEXT NOT NULL,
    cc TEXT,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    attachment TEXT,
    status TEXT NOT NULL,
    error TEXT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
  );
  CREATE INDEX emails_record ON emails(kind, record_id);
  `,
  `
  CREATE TABLE portal_users (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    contact_id INTEGER UNIQUE REFERENCES contacts(id) ON DELETE CASCADE,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    active INTEGER NOT NULL DEFAULT 1,
    invited_at TEXT,
    last_login_at TEXT,
    created_at TEXT NOT NULL
  );
  CREATE TABLE portal_tokens (
    token_hash TEXT PRIMARY KEY,
    portal_user_id INTEGER NOT NULL REFERENCES portal_users(id) ON DELETE CASCADE,
    next_path TEXT,
    expires_at INTEGER NOT NULL,
    used_at INTEGER,
    created_at INTEGER NOT NULL
  );
  CREATE TABLE portal_sessions (
    token_hash TEXT PRIMARY KEY,
    portal_user_id INTEGER NOT NULL REFERENCES portal_users(id) ON DELETE CASCADE,
    csrf TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    seen_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
  );
  CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    number TEXT NOT NULL UNIQUE,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    portal_user_id INTEGER REFERENCES portal_users(id) ON DELETE SET NULL,
    subject TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    request TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX tickets_company ON tickets(company_id, status);
  CREATE TABLE ticket_messages (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    author TEXT NOT NULL,
    portal_user_id INTEGER REFERENCES portal_users(id) ON DELETE SET NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    body TEXT NOT NULL,
    internal INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
  );
  CREATE INDEX ticket_messages_ticket ON ticket_messages(ticket_id, id);
  ALTER TABLE quotes ADD COLUMN accepted_signature TEXT;
  ALTER TABLE quotes ADD COLUMN accepted_user_agent TEXT;
  ALTER TABLE subscriptions ADD COLUMN non_renewal_at TEXT;
  `,
  `
  ALTER TABLE subscriptions ADD COLUMN activated_at TEXT;
  ALTER TABLE subscriptions ADD COLUMN ended_at TEXT;
  ALTER TABLE subscriptions ADD COLUMN tenant_name TEXT;
  CREATE TABLE subscription_tasks (
    id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    phase TEXT NOT NULL,
    key TEXT NOT NULL,
    done_at TEXT,
    note TEXT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    UNIQUE (subscription_id, phase, key)
  );
  CREATE TABLE usage_records (
    id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    active_users INTEGER NOT NULL,
    source TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
  );
  CREATE INDEX usage_subscription ON usage_records(subscription_id, date);
  `,
  `
  ALTER TABLE quotes ADD COLUMN scope TEXT;
  ALTER TABLE subscriptions ADD COLUMN suspension_notice_at TEXT;
  CREATE TABLE reminders (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    UNIQUE (invoice_id, kind)
  );
  CREATE TABLE automation_runs (
    id INTEGER PRIMARY KEY,
    ran_at TEXT NOT NULL,
    day TEXT NOT NULL,
    result TEXT NOT NULL
  );
  `,
  `
  ALTER TABLE users ADD COLUMN totp_secret TEXT;
  ALTER TABLE users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE users ADD COLUMN totp_last_step INTEGER;
  ALTER TABLE users ADD COLUMN recovery_hashes TEXT;
  CREATE TABLE files (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    size INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    content BLOB,
    created_at TEXT NOT NULL
  );
  CREATE TABLE ticket_files (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    message_id INTEGER REFERENCES ticket_messages(id) ON DELETE CASCADE,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE
  );
  CREATE INDEX ticket_files_ticket ON ticket_files(ticket_id);
  `,
  `
  CREATE TABLE inbound_emails (
    id INTEGER PRIMARY KEY,
    message_id TEXT NOT NULL UNIQUE,
    from_address TEXT NOT NULL,
    subject TEXT NOT NULL,
    outcome TEXT NOT NULL,
    ticket_id INTEGER REFERENCES tickets(id) ON DELETE SET NULL,
    enquiry_id INTEGER REFERENCES enquiries(id) ON DELETE SET NULL,
    company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,
    received_at TEXT NOT NULL
  );
  ALTER TABLE deals ADD COLUMN demo_minutes INTEGER;
  ALTER TABLE deals ADD COLUMN demo_invite_uid TEXT;
  ALTER TABLE deals ADD COLUMN demo_invite_sequence INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE deals ADD COLUMN demo_invited_at TEXT;
  ALTER TABLE deals ADD COLUMN demo_invited_for TEXT;
  -- Monthly recurring revenue, in US cents (AED at the peg), each time a subscription's changes.
  CREATE TABLE mrr_events (
    id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    kind TEXT NOT NULL,
    usd_before_cents INTEGER NOT NULL,
    usd_after_cents INTEGER NOT NULL,
    created_at TEXT NOT NULL
  );
  CREATE INDEX mrr_events_day ON mrr_events(day);
  CREATE INDEX mrr_events_subscription ON mrr_events(subscription_id);
  INSERT INTO mrr_events (subscription_id, company_id, day, kind, usd_before_cents, usd_after_cents, created_at)
    SELECT id, company_id, coalesce(start_date, substr(created_at, 1, 10)), 'new', 0,
      CASE currency WHEN 'AED' THEN CAST(round(users * price_cents / 3.6725) AS INTEGER) ELSE users * price_cents END, created_at
    FROM subscriptions WHERE status IN ('onboarding', 'active') OR (status = 'cancelled' AND ended_at IS NOT NULL);
  INSERT INTO mrr_events (subscription_id, company_id, day, kind, usd_before_cents, usd_after_cents, created_at)
    SELECT id, company_id, substr(ended_at, 1, 10), 'churn',
      CASE currency WHEN 'AED' THEN CAST(round(users * price_cents / 3.6725) AS INTEGER) ELSE users * price_cents END, 0, ended_at
    FROM subscriptions WHERE status = 'cancelled' AND ended_at IS NOT NULL;
  `,
  `
  ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'admin';
  ALTER TABLE users ADD COLUMN invite_hash TEXT;
  ALTER TABLE users ADD COLUMN invite_expires_at INTEGER;
  ALTER TABLE deals ADD COLUMN owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL;
  UPDATE deals SET owner_id = (SELECT min(id) FROM users);
  ALTER TABLE tickets ADD COLUMN assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL;
  ALTER TABLE portal_users ADD COLUMN role TEXT NOT NULL DEFAULT 'admin';
  ALTER TABLE portal_users ADD COLUMN invited_by INTEGER REFERENCES portal_users(id) ON DELETE SET NULL;
  CREATE TABLE announcements (
    id INTEGER PRIMARY KEY,
    level TEXT NOT NULL,
    title_en TEXT NOT NULL,
    body_en TEXT NOT NULL,
    title_ar TEXT,
    body_ar TEXT,
    starts_at TEXT NOT NULL,
    ends_at TEXT,
    emailed_at TEXT,
    emailed_count INTEGER,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  ALTER TABLE payments ADD COLUMN external_id TEXT;
  CREATE UNIQUE INDEX payments_external ON payments(external_id) WHERE external_id IS NOT NULL;
  CREATE TABLE stripe_events (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    outcome TEXT NOT NULL,
    received_at TEXT NOT NULL
  );
  `,
  `
  ALTER TABLE subscriptions ADD COLUMN usage_key TEXT;
  ALTER TABLE subscriptions ADD COLUMN usage_checked_at TEXT;
  ALTER TABLE subscriptions ADD COLUMN usage_error TEXT;
  -- Requests about a person's data: who asked is kept only as a SHA-256 of the address.
  CREATE TABLE privacy_log (
    id INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    email_sha256 TEXT NOT NULL,
    counts TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
  );
  `,
  `
  -- Leads' demo accounts on the demo ERP (demo.jakh.net). The password is never stored here.
  CREATE TABLE demo_access (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    deal_id INTEGER REFERENCES deals(id) ON DELETE SET NULL,
    company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,
    contact_id INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
    status TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    last_login_at TEXT,
    checked_at TEXT,
    ended_at TEXT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL
  );
  CREATE INDEX demo_access_deal ON demo_access(deal_id);
  `,
  `
  -- The subscription state last reported to the customer's system for its AI connections
  -- (POST /jakh/subscription, the usage key), the system's answer and the last attempt.
  ALTER TABLE subscriptions ADD COLUMN mcp_status TEXT;
  ALTER TABLE subscriptions ADD COLUMN mcp_valid_until TEXT;
  ALTER TABLE subscriptions ADD COLUMN mcp_state TEXT;
  ALTER TABLE subscriptions ADD COLUMN mcp_checked_at TEXT;
  ALTER TABLE subscriptions ADD COLUMN mcp_error TEXT;
  `,
  `
  -- JAKH's own documents (staff only) and every version of each one's file.
  CREATE TABLE library_documents (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    access TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE TABLE library_files (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES library_documents(id) ON DELETE CASCADE,
    file_id INTEGER NOT NULL UNIQUE REFERENCES files(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL
  );
  CREATE INDEX library_files_document ON library_files(document_id);
  `,
  `
  -- The customer portal before the first client (2 January 2027): who may sign for a customer, support
  -- contacts, a second sign-in step, a history of what people did, milestones, maintenance hours,
  -- monthly service notes, documents and guides shared with customers, and price changes at renewal.
  ALTER TABLE portal_users ADD COLUMN main_contact INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE portal_users ADD COLUMN named_contact INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE portal_users ADD COLUMN all_tickets INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE portal_users ADD COLUMN totp_secret TEXT;
  ALTER TABLE portal_users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0;
  ALTER TABLE portal_users ADD COLUMN totp_last_step INTEGER;
  ALTER TABLE portal_users ADD COLUMN recovery_hashes TEXT;
  -- Until now everyone who was emailed a document became an admin. The first person of each customer stays
  -- admin and is its main contact; the others are members (an admin or JAKH can raise them again).
  UPDATE portal_users SET main_contact = 1, all_tickets = 1, role = 'admin'
    WHERE id IN (SELECT min(id) FROM portal_users WHERE active = 1 GROUP BY company_id);
  UPDATE portal_users SET role = 'member' WHERE main_contact = 0 AND invited_by IS NULL;
  UPDATE portal_users SET named_contact = 1 WHERE active = 1
    AND (SELECT count(*) FROM portal_users earlier WHERE earlier.company_id = portal_users.company_id AND earlier.active = 1 AND earlier.id < portal_users.id) < 3;
  CREATE TABLE portal_events (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    portal_user_id INTEGER REFERENCES portal_users(id) ON DELETE SET NULL,
    actor TEXT NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL
  );
  CREATE INDEX portal_events_company ON portal_events(company_id, id);
  ALTER TABLE quotes ADD COLUMN sent_terms TEXT;
  -- A quotation not yet answered no longer refers to an agreement that was never published.
  UPDATE quotes SET agreement_version = NULL WHERE status = 'sent'
    AND agreement_version NOT IN (SELECT version FROM legal_documents WHERE key = 'subscription_agreement' AND status = 'published');
  ALTER TABLE subscriptions ADD COLUMN notice_by TEXT;
  ALTER TABLE subscriptions ADD COLUMN amc_hours INTEGER;
  ALTER TABLE subscriptions ADD COLUMN next_price_cents INTEGER;
  ALTER TABLE subscriptions ADD COLUMN renewal_mailed_for TEXT;
  ALTER TABLE subscriptions ADD COLUMN period_high_cents INTEGER;
  ALTER TABLE subscriptions ADD COLUMN period_high_until TEXT;
  CREATE TABLE milestones (
    id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    title_en TEXT NOT NULL,
    title_ar TEXT,
    due_date TEXT,
    status TEXT NOT NULL,
    ready_at TEXT,
    accepted_at TEXT,
    accepted_by TEXT,
    accepted_ip TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
  CREATE INDEX milestones_subscription ON milestones(subscription_id, position);
  CREATE TABLE service_hours (
    id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    description TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
  );
  CREATE INDEX service_hours_subscription ON service_hours(subscription_id, date);
  CREATE TABLE service_notes (
    id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    month TEXT NOT NULL,
    availability TEXT,
    backups TEXT,
    restore_test TEXT,
    storage TEXT,
    hosting_cost TEXT,
    note TEXT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    UNIQUE (subscription_id, month)
  );
  CREATE TABLE customer_documents (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    file_id INTEGER NOT NULL UNIQUE REFERENCES files(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
  );
  CREATE INDEX customer_documents_company ON customer_documents(company_id);
  CREATE TABLE portal_guides (
    id INTEGER PRIMARY KEY,
    title_en TEXT NOT NULL,
    title_ar TEXT,
    url TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1
  );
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

const open = new WeakMap();

/** One transaction; work that calls another transactional step joins it (all or nothing). */
export function transaction(db, work) {
  if (open.get(db)) return work();
  db.exec('BEGIN IMMEDIATE');
  open.set(db, true);
  try {
    const result = work();
    db.exec('COMMIT');
    return result;
  } catch (error) {
    db.exec('ROLLBACK');
    throw error;
  } finally {
    open.delete(db);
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
