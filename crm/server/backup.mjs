// Complete JSON backup (every business record, no passwords or sessions),
// spreadsheet-safe CSV exports, and restore into an empty database.
import { all, get, insert, setSetting, transaction } from './db.mjs';
import { SCHEMA_VERSION } from './db.mjs';
import { HttpError } from './validate.mjs';

export const FORMAT = 'jakh-crm-backup';
// Parents before children, so foreign keys hold during a restore.
export const TABLES = ['companies', 'contacts', 'deals', 'enquiries', 'quotes', 'quote_lines', 'subscriptions', 'invoices', 'invoice_lines', 'payments',
  'payment_allocations', 'legal_documents', 'emails', 'portal_users', 'tickets', 'ticket_messages', 'files', 'ticket_files', 'library_documents', 'library_files', 'subscription_tasks', 'usage_records',
  'inbound_emails', 'mrr_events', 'milestones', 'service_hours', 'service_notes', 'customer_documents', 'portal_guides', 'portal_events', 'announcements', 'stripe_events', 'privacy_log', 'demo_access', 'activities'];
const PRIVATE_SETTINGS = new Set(['intake_key_sha256', 'inbound_key_sha256', 'demo_access_key']);

export function exportAll(db, now) {
  // File contents stay in the database copy; the JSON lists them without their bytes.
  const tables = Object.fromEntries(TABLES.map(table => [table, all(db, table === 'files' ? 'SELECT id, name, type, size, sha256, created_at FROM files ORDER BY id' : `SELECT * FROM ${table} ORDER BY id`)
    .map(row => (table === 'subscriptions' ? { ...row, usage_key: null }   // usage keys are made again after a restore
      : table === 'portal_users' ? { ...row, totp_secret: null, totp_enabled: 0, totp_last_step: null, recovery_hashes: null } : row))]));   // and so is a customer's second sign-in step
  return {
    format: FORMAT, schema: SCHEMA_VERSION, exported_at: new Date(now).toISOString(),
    users: all(db, 'SELECT id, email, name, role FROM users ORDER BY id'),
    settings: Object.fromEntries(all(db, 'SELECT key, value FROM settings').filter(row => !PRIVATE_SETTINGS.has(row.key)).map(row => [row.key, row.value])),
    tables,
  };
}

export function restoreAll(db, backup) {
  if (!backup || backup.format !== FORMAT || !backup.tables || typeof backup.tables !== 'object') throw new HttpError(400, 'This is not a JAKH CRM backup.');
  if (backup.schema !== SCHEMA_VERSION) throw new HttpError(400, `This backup is schema ${backup.schema}; this JAKH CRM restores schema ${SCHEMA_VERSION}.`);
  return transaction(db, () => {
    // A row may refer to a later one of its own table (a colleague invited again by someone newer): checked at the end.
    db.exec('PRAGMA defer_foreign_keys = ON');
    for (const table of TABLES) {
      if (get(db, `SELECT count(*) AS n FROM ${table}`).n) throw new HttpError(400, 'Restore only into a new, empty JAKH CRM.');
    }
    const userIds = new Set(all(db, 'SELECT id FROM users').map(row => row.id));
    const columns = Object.fromEntries(TABLES.map(table => [table, new Set(all(db, `PRAGMA table_info(${table})`).map(row => row.name))]));
    const counts = {};
    for (const table of TABLES) {
      const rows = backup.tables[table] || [];
      if (!Array.isArray(rows)) throw new HttpError(400, `The backup's ${table} are not a list.`);
      for (const row of rows) {
        const values = Object.fromEntries(Object.entries(row).filter(([key]) => columns[table].has(key)));
        for (const key of ['user_id', 'owner_id', 'assignee_id']) {
          if (Object.hasOwn(values, key) && !userIds.has(values[key])) values[key] = null;
        }
        insert(db, table, values);
      }
      counts[table] = rows.length;
    }
    for (const [key, value] of Object.entries(backup.settings || {})) {
      if (!PRIVATE_SETTINGS.has(key) && typeof value === 'string') setSetting(db, key, value);
    }
    return counts;
  });
}

const CSV_COLUMNS = {
  companies: ['id', 'name', 'segment', 'size', 'emirate', 'website', 'phone', 'address', 'trn', 'vat_treatment', 'archived', 'notes', 'created_at', 'updated_at'],
  contacts: ['id', 'company_id', 'name', 'title', 'role', 'email', 'phone', 'language', 'notes', 'created_at', 'updated_at'],
  deals: ['id', 'company_id', 'title', 'stage', 'source', 'users', 'price_cents', 'currency', 'implementation_cents', 'expected_close', 'demo_at',
    'next_step', 'next_step_date', 'lost_reason', 'closed_at', 'notes', 'created_at', 'updated_at'],
  enquiries: ['id', 'kind', 'status', 'received_at', 'replied_at', 'name', 'email', 'company', 'phone', 'role', 'company_size', 'contact_topic',
    'language', 'message', 'follow_up_date', 'notes', 'deal_id'],
  subscriptions: ['id', 'company_id', 'status', 'users', 'price_cents', 'currency', 'billing_cycle', 'start_date', 'implementation_stage',
    'go_live_target', 'system_address', 'next_step', 'next_step_date', 'notes'],
  invoices: ['id', 'kind', 'company_id', 'subscription_id', 'quote_id', 'source_id', 'number', 'description', 'issue_date', 'due_date', 'period_start', 'period_end',
    'amount_cents', 'currency', 'status', 'paid_date', 'issued_at', 'notes'],
  invoice_lines: ['id', 'invoice_id', 'position', 'description', 'quantity', 'unit_cents', 'discount_bp', 'tax_bp'],
  payments: ['id', 'number', 'company_id', 'date', 'amount_cents', 'currency', 'method', 'reference', 'notes'],
  payment_allocations: ['id', 'payment_id', 'invoice_id', 'amount_cents'],
  quotes: ['id', 'number', 'company_id', 'deal_id', 'contact_id', 'status', 'language', 'currency', 'issue_date', 'valid_until',
    'billing_cycle', 'term_months', 'tax_bp', 'tax_label', 'sent_at', 'decided_at', 'notes'],
  quote_lines: ['id', 'quote_id', 'position', 'description', 'frequency', 'quantity', 'unit_cents', 'discount_bp'],
  activities: ['id', 'kind', 'occurred_at', 'company_id', 'contact_id', 'deal_id', 'enquiry_id', 'subscription_id', 'body'],
};

function cell(value) {
  if (value === null || value === undefined) return '';
  let text = String(value);
  // A spreadsheet would run a cell that starts like a formula.
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function csv(db, table) {
  const columns = CSV_COLUMNS[table];
  if (!columns) throw new HttpError(404, 'There is no such export.');
  const rows = all(db, `SELECT ${columns.join(', ')} FROM ${table} ORDER BY id`);
  return `\ufeff${[columns.join(','), ...rows.map(row => columns.map(column => cell(row[column])).join(','))].join('\r\n')}\r\n`;
}

export const CSV_TABLES = Object.keys(CSV_COLUMNS);
