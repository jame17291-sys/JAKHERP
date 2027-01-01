// A person's data: everything held under one email address, as a download, and
// erasure on request (UAE PDPL; the same rights most customers' own laws give).
// Invoices, quotations and payments stay: they are business and tax records the
// law requires keeping, and they name the company, not the person. A log keeps
// only a SHA-256 of the address, so a request can be shown as handled.
import { createHash } from 'node:crypto';
import { all, insert, run, transaction } from './db.mjs';
import { businessSettings, iso } from './common.mjs';
import { isEmail } from './mailer.mjs';
import { FieldError, HttpError } from './validate.mjs';

const ERASED = '[erased]';
const digest = email => createHash('sha256').update(email.trim().toLowerCase()).digest('hex');

function wanted(email) {
  if (typeof email !== 'string' || !isEmail(email.trim())) throw new FieldError('email', 'Enter the person’s email address.');
  return email.trim();
}

function records(db, email) {
  const contacts = all(db, 'SELECT * FROM contacts WHERE email = ? COLLATE NOCASE', email);
  const portal = all(db, 'SELECT id, company_id, contact_id, email, name, language, role, active, invited_at, last_login_at, created_at FROM portal_users WHERE email = ?', email);
  const portalIds = portal.map(row => row.id);
  const inList = ids => (ids.length ? ids.map(() => '?').join(', ') : 'NULL');
  return {
    enquiries: all(db, 'SELECT * FROM enquiries WHERE email = ? COLLATE NOCASE ORDER BY received_at', email),
    contacts,
    portal_accounts: portal,
    support_messages: all(db, `SELECT ticket_messages.id, tickets.number, tickets.subject, ticket_messages.body, ticket_messages.created_at FROM ticket_messages
      JOIN tickets ON tickets.id = ticket_messages.ticket_id WHERE ticket_messages.portal_user_id IN (${inList(portalIds)}) ORDER BY ticket_messages.id`, ...portalIds),
    emails_sent_to_them: all(db, 'SELECT id, kind, subject, body, status, created_at FROM emails WHERE to_address = ? COLLATE NOCASE ORDER BY id', email),
    emails_from_them: all(db, 'SELECT id, subject, outcome, received_at FROM inbound_emails WHERE from_address = ? COLLATE NOCASE ORDER BY id', email),
    portal_history: all(db, `SELECT id, kind, detail, created_at FROM portal_events WHERE portal_user_id IN (${inList(portalIds)}) ORDER BY id`, ...portalIds),
    demo_accounts: all(db, 'SELECT id, name, status, granted_at, expires_at, last_login_at FROM demo_access WHERE email = ? COLLATE NOCASE', email),
  };
}

export function findPerson(ctx, email) {
  const address = wanted(email);
  const found = records(ctx.db, address);
  return { email: address, counts: Object.fromEntries(Object.entries(found).map(([key, rows]) => [key, rows.length])) };
}

export function exportPerson(ctx, email) {
  const address = wanted(email);
  const found = records(ctx.db, address);
  insert(ctx.db, 'privacy_log', { action: 'export', email_sha256: digest(address), counts: JSON.stringify(Object.fromEntries(Object.entries(found).map(([key, rows]) => [key, rows.length]))),
    user_id: ctx.user?.id ?? null, created_at: iso(ctx) });
  return { format: 'jakh-crm-personal-data', exported_at: iso(ctx), controller: businessSettings(ctx.db).legal_name, email: address, ...found };
}

/** Removes the person's details everywhere except the business records the law requires keeping. */
export function erasePerson(ctx, { email, confirm }) {
  const address = wanted(email);
  if (typeof confirm !== 'string' || confirm.trim().toLowerCase() !== address.toLowerCase()) throw new FieldError('confirm', 'Type the email address again to confirm.');
  return transaction(ctx.db, () => {
    const found = records(ctx.db, address);
    const names = [...new Set([...found.contacts.map(row => row.name), ...found.enquiries.map(row => row.name), ...found.portal_accounts.map(row => row.name)])].filter(name => name && name.length > 2);
    const scrub = text => names.reduce((out, name) => out.split(name).join(ERASED), String(text ?? '').split(address).join(ERASED));
    for (const row of found.enquiries) {
      run(ctx.db, `UPDATE enquiries SET name = ?, email = ?, phone = NULL, company = NULL, role = NULL, message = ?, notes = NULL, updated_at = ?, version = version + 1 WHERE id = ?`,
        ERASED, `erased-${row.id}@erased.invalid`, ERASED, iso(ctx), row.id);
    }
    for (const row of found.portal_accounts) {
      run(ctx.db, 'DELETE FROM portal_sessions WHERE portal_user_id = ?', row.id);
      run(ctx.db, 'DELETE FROM portal_tokens WHERE portal_user_id = ?', row.id);
      run(ctx.db, `UPDATE portal_users SET email = ?, name = ?, active = 0, main_contact = 0, named_contact = 0, all_tickets = 0, totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL,
        recovery_hashes = NULL WHERE id = ?`, `erased-${row.id}@erased.invalid`, ERASED, row.id);
      run(ctx.db, 'UPDATE portal_events SET actor = ? WHERE portal_user_id = ?', ERASED, row.id);
      for (const event of all(ctx.db, 'SELECT id, detail FROM portal_events WHERE company_id = ? AND detail IS NOT NULL', row.company_id)) run(ctx.db, 'UPDATE portal_events SET detail = ? WHERE id = ?', scrub(event.detail), event.id);
      run(ctx.db, 'UPDATE ticket_messages SET body = ? WHERE portal_user_id = ?', ERASED, row.id);
    }
    for (const row of found.contacts) {
      run(ctx.db, 'UPDATE contacts SET name = ?, title = NULL, email = NULL, phone = NULL, notes = NULL, updated_at = ?, version = version + 1 WHERE id = ?', ERASED, iso(ctx), row.id);
      for (const activity of all(ctx.db, 'SELECT id, body FROM activities WHERE contact_id = ?', row.id)) run(ctx.db, 'UPDATE activities SET body = ? WHERE id = ?', scrub(activity.body), activity.id);
    }
    for (const activity of all(ctx.db, 'SELECT id, body FROM activities WHERE body LIKE ?', `%${address}%`)) run(ctx.db, 'UPDATE activities SET body = ? WHERE id = ?', scrub(activity.body), activity.id);
    run(ctx.db, 'UPDATE emails SET to_address = ?, body = ? WHERE to_address = ? COLLATE NOCASE', 'erased@erased.invalid', ERASED, address);
    for (const mail of all(ctx.db, 'SELECT id, subject, body FROM emails WHERE body LIKE ?', `%${address}%`)) run(ctx.db, 'UPDATE emails SET subject = ?, body = ? WHERE id = ?', scrub(mail.subject), scrub(mail.body), mail.id);
    run(ctx.db, 'UPDATE inbound_emails SET from_address = ?, subject = ? WHERE from_address = ? COLLATE NOCASE', 'erased@erased.invalid', ERASED, address);
    // The demo ERP removes the account itself 30 days after it ends; the record here goes now.
    run(ctx.db, 'DELETE FROM demo_access WHERE email = ? COLLATE NOCASE', address);
    const counts = Object.fromEntries(Object.entries(found).map(([key, rows]) => [key, rows.length]));
    insert(ctx.db, 'privacy_log', { action: 'erase', email_sha256: digest(address), counts: JSON.stringify(counts), user_id: ctx.user?.id ?? null, created_at: iso(ctx) });
    if (!Object.values(counts).some(Boolean)) throw new HttpError(404, 'Nothing is held under that address.');
    return { erased: counts, kept: 'Invoices, quotations, signed acceptances and payments are kept as the law requires; they name the company, not the person.' };
  });
}

export function privacyLog(ctx) {
  return all(ctx.db, 'SELECT privacy_log.action, privacy_log.counts, privacy_log.created_at, users.name AS user_name FROM privacy_log LEFT JOIN users ON users.id = privacy_log.user_id ORDER BY privacy_log.id DESC LIMIT 20')
    .map(row => ({ ...row, counts: JSON.parse(row.counts) }));
}

/** Spam and ignored email after the retention period; expired sign-in links and sessions. */
export function retentionCleanUp(ctx) {
  const days = Number(businessSettings(ctx.db).spam_retention_days) || 90;
  const before = new Date(ctx.now - days * 86400000).toISOString();
  return transaction(ctx.db, () => ({
    spam_enquiries: run(ctx.db, "DELETE FROM enquiries WHERE status = 'spam' AND received_at < ?", before).changes,
    ignored_emails: run(ctx.db, "DELETE FROM inbound_emails WHERE outcome = 'ignored' AND received_at < ?", before).changes,
    expired_links: run(ctx.db, 'DELETE FROM portal_tokens WHERE expires_at < ?', ctx.now).changes,
    expired_sessions: run(ctx.db, 'DELETE FROM sessions WHERE expires_at < ?', ctx.now).changes
      + run(ctx.db, 'DELETE FROM portal_sessions WHERE expires_at < ?', ctx.now).changes,
  }));
}
