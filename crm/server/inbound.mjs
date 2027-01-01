// Email replies (Brevo inbound parsing). Mail to the support address arrives
// here as JSON. A ticket number in the subject from someone at that company
// adds the message to the ticket; a portal user without a number opens a new
// ticket; another known contact goes into the company's history; anyone else
// becomes an enquiry. Each message is handled once (by its Message-ID);
// automatic replies are ignored so two systems never answer each other forever.
import { createHash } from 'node:crypto';
import { all, get, insert, transaction } from './db.mjs';
import { iso, log } from './common.mjs';
import { acceptFiles, MAX_FILES } from './files.mjs';
import { storeEnquiry } from './intake.mjs';
import { alertOwner, isEmail } from './mailer.mjs';
import * as tickets from './tickets.mjs';

const TICKET_NUMBER = /\b([A-Z0-9]{1,12}-T-\d{4}-\d{4,6})\b/i;
const AUTOMATIC = /^(mailer-daemon|postmaster|no-?reply|do-?not-?reply|bounces?)@/i;
const header = (headers, name) => {
  const key = Object.keys(headers || {}).find(item => item.toLowerCase() === name);
  const value = key ? headers[key] : '';
  return String(Array.isArray(value) ? value[0] : value || '');
};

/** The new part of a reply: Brevo's extracted text, or the plain text up to the quoted message. */
export function replyText(item) {
  const extracted = typeof item.ExtractedMarkdownMessage === 'string' ? item.ExtractedMarkdownMessage.trim() : '';
  const text = extracted || String(item.RawTextBody || '');
  const lines = [];
  for (const line of text.replace(/\r\n?/g, '\n').split('\n')) {
    if (/^\s*>/.test(line) || /^-{2,}\s*Original Message/i.test(line) || /^On .{4,200} wrote:\s*$/.test(line) || /^\s*From: .+@/.test(line) || /كتب:\s*$/.test(line)) break;
    lines.push(line);
  }
  return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim().slice(0, 10000);
}

export function isAutomatic(item) {
  const auto = header(item.Headers, 'auto-submitted').toLowerCase();
  const precedence = header(item.Headers, 'precedence').toLowerCase();
  return (auto && auto !== 'no') || ['bulk', 'junk', 'list', 'auto_reply'].includes(precedence) || Boolean(header(item.Headers, 'x-autoreply'))
    || Boolean(header(item.Headers, 'x-autorespond')) || AUTOMATIC.test(item.From?.Address || '');
}

async function attachmentsOf(item, { fetchImpl, key }) {
  const files = [];
  const skipped = [];
  for (const attachment of (Array.isArray(item.Attachments) ? item.Attachments : []).slice(0, MAX_FILES + 5)) {
    const name = String(attachment?.Name || 'file');
    if (files.length >= MAX_FILES) { skipped.push(`${name} (more than ${MAX_FILES} files)`); continue; }
    if (!key || !attachment?.DownloadToken || Number(attachment.ContentLength) > 5 * 1024 * 1024) { skipped.push(name); continue; }
    try {
      const response = await fetchImpl(`https://api.brevo.com/v3/inbound/attachments/${encodeURIComponent(attachment.DownloadToken)}`, {
        headers: { 'api-key': key, accept: 'application/octet-stream' }, signal: AbortSignal.timeout(30_000) });
      if (!response.ok) throw new Error('download');
      const data = Buffer.from(await response.arrayBuffer());
      files.push(...acceptFiles([{ name, type: String(attachment.ContentType || '').split(';')[0].trim().toLowerCase(), data: data.toString('base64') }]));
    } catch {
      skipped.push(name);
    }
  }
  return { files, skipped };
}

export function createInbound({ db, env = {}, now, mailer = null, fetchImpl = fetch, portal = null }) {
  const ctxOf = () => ({ db, now: now(), user: null });
  const alert = (subject, text) => { alertOwner(mailer, env, { subject, text }); };

  async function one(item) {
    const ctx = ctxOf();
    const from = String(item?.From?.Address || '').trim().toLowerCase();
    const subject = String(item?.Subject || '(no subject)').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, 200) || '(no subject)';
    const messageId = String(item?.MessageId || '').slice(0, 300) || `sha256:${createHash('sha256').update(JSON.stringify([from, subject, item?.SentAtDate, item?.RawTextBody])).digest('hex')}`;
    if (get(db, 'SELECT id FROM inbound_emails WHERE message_id = ?', messageId)) return 'already_here';
    const record = (outcome, links = {}) => insert(db, 'inbound_emails', { message_id: messageId, from_address: from || '-', subject, outcome,
      ticket_id: links.ticket_id ?? null, enquiry_id: links.enquiry_id ?? null, company_id: links.company_id ?? null, received_at: iso(ctx) });
    if (!isEmail(from) || isAutomatic(item)) { record('ignored'); return 'ignored'; }
    const body = replyText(item) || '(The email had no text.)';
    const name = String(item.From?.Name || '').replace(/[\u0000-\u001f"<>]/g, '').trim().slice(0, 100);
    const portalUser = get(db, 'SELECT * FROM portal_users WHERE email = ? AND active = 1', from);
    const contact = get(db, 'SELECT * FROM contacts WHERE email = ? COLLATE NOCASE AND company_id IS NOT NULL ORDER BY id LIMIT 1', from);
    const number = TICKET_NUMBER.exec(subject)?.[1];
    const ticket = number ? get(db, 'SELECT * FROM tickets WHERE number = ? COLLATE NOCASE', number) : null;
    const { files, skipped } = ticket || portalUser ? await attachmentsOf(item, { fetchImpl, key: env.BREVO_API_KEY }) : { files: [], skipped: [] };
    const note = skipped.length ? `\n\n(Not attached: ${skipped.join(', ')}. Ask for them in the portal if needed.)` : '';

    if (ticket) {
      const company = get(db, 'SELECT name FROM companies WHERE id = ?', ticket.company_id);
      const sameCompany = (portalUser && portalUser.company_id === ticket.company_id) || (contact && contact.company_id === ticket.company_id);
      return transaction(db, () => {
        if (sameCompany && ticket.status !== 'closed') {
          tickets.addMessage(ctx, ticket.id, { author: 'customer', body: `${body}${note}`, portalUserId: portalUser?.company_id === ticket.company_id ? portalUser.id : null, files });
          record('ticket_reply', { ticket_id: ticket.id, company_id: ticket.company_id });
          alert(`Reply by email on ${ticket.number}: ${ticket.subject.slice(0, 80)}`, `${name || from} of ${company.name}:\n\n${body}${note}`);
          return 'ticket_reply';
        }
        // Not from that company (or the ticket is closed): kept as an internal note for JAKH to judge.
        tickets.addMessage(ctx, ticket.id, { author: 'staff', internal: true, files,
          body: `Email from ${name ? `${name} <${from}>` : from}${sameCompany ? ' after the ticket was closed' : `, who is not a contact of ${company.name}`}:\n\n${body}${note}` });
        record('ticket_note', { ticket_id: ticket.id, company_id: ticket.company_id });
        alert(`Email on ${ticket.number} needs a look`, `${from} wrote about ${ticket.number}; it was added as an internal note.`);
        return 'ticket_note';
      });
    }
    if (portalUser) {
      return transaction(db, () => {
        const created = tickets.createTicket(ctx, { companyId: portalUser.company_id, portalUserId: portalUser.id, subject: subject.slice(0, 160), category: 'question',
          priority: 'normal', body: `${body}${note}`, files });
        record('new_ticket', { ticket_id: created.id, company_id: portalUser.company_id });
        const contacts = all(db, 'SELECT id FROM portal_users WHERE company_id = ? AND active = 1 AND named_contact = 1', portalUser.company_id);
        if (contacts.length && !portalUser.named_contact) {
          tickets.addMessage(ctx, created.id, { author: 'staff', internal: true, body: `${portalUser.name} is not one of this customer's support contacts.` });
        }
        if (portal) setImmediate(() => { portal.mail.requestReceived(created.id).catch(() => {}); });
        alert(`Support ${created.number} (by email): ${subject.slice(0, 80)}`, `${portalUser.name} <${from}>:\n\n${body}${note}`);
        return 'new_ticket';
      });
    }
    if (contact) {
      return transaction(db, () => {
        log(ctx, 'email', `Email received from ${contact.name} <${from}>: ${subject}\n\n${body}`, { company_id: contact.company_id, contact_id: contact.id });
        record('history', { company_id: contact.company_id });
        alert(`Email from ${contact.name}: ${subject.slice(0, 80)}`, `${from} wrote to the support address. It is in the company's history in JAKH CRM.\n\n${body}`);
        return 'history';
      });
    }
    return transaction(db, () => {
      const spam = Number(item.SpamScore) >= 5;
      const message = `${subject}\n\n${body}`.slice(0, 3000);
      const { id } = storeEnquiry(db, {
        submission_id: `email-${createHash('sha256').update(messageId).digest('hex').slice(0, 40)}`, kind: 'contact', name: name || from.split('@')[0].slice(0, 100),
        email: from, company: null, message: message.length >= 10 ? message : `${message} (email)`, phone: null, role: null, company_size: null, contact_topic: null,
        language: /[؀-ۿ]/.test(message) ? 'ar' : 'en',
      }, ctx.now, { origin: 'email', status: spam ? 'spam' : 'new' });
      record('enquiry', { enquiry_id: id });
      if (!spam) alert(`New email enquiry: ${name || from}`, `${from} wrote to the support address:\n\n${subject}\n\n${body}`);
      return 'enquiry';
    });
  }

  return {
    /** Brevo posts { items: [...] }; each item is handled on its own so one bad message never blocks the rest. */
    async receive(payload) {
      const items = Array.isArray(payload?.items) ? payload.items : Array.isArray(payload) ? payload : [payload];
      const results = [];
      for (const item of items.slice(0, 50)) {
        try {
          results.push(await one(item));
        } catch (error) {
          console.warn(JSON.stringify({ event: 'crm_inbound_failure', message: String(error?.message || '').slice(0, 200) }));
          results.push('failed');
        }
      }
      return { processed: results.length, results };
    },
    recent: () => all(db, 'SELECT id, from_address, subject, outcome, ticket_id, enquiry_id, company_id, received_at FROM inbound_emails ORDER BY id DESC LIMIT 20'),
  };
}
