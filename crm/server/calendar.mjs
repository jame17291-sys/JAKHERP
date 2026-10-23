// Calendar invitations (RFC 5545): one event per deal demo. Re-sending after a
// change keeps the same UID with a higher SEQUENCE, so calendars move the
// meeting instead of adding a second one.
import { randomUUID } from 'node:crypto';
import { get, run } from './db.mjs';
import { businessSettings, iso, log, need } from './common.mjs';
import { isEmail } from './mailer.mjs';
import { HttpError, rules as r, validate } from './validate.mjs';

const stamp = date => new Date(date).toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
const escape = text => String(text ?? '').replace(/[,;\\]/g, found => `\\${found}`).replace(/\r?\n/g, '\\n');
const param = text => `"${String(text ?? '').replace(/["\r\n]/g, ' ')}"`;   // parameter values are quoted, not escaped

/** Lines of at most 75 octets, continued with a space (RFC 5545 section 3.1). */
function fold(line) {
  const bytes = Buffer.from(line, 'utf8');
  if (bytes.length <= 75) return line;
  const parts = [];
  let start = 0;
  while (start < bytes.length) {
    let end = Math.min(start + (start ? 74 : 75), bytes.length);
    while (end < bytes.length && (bytes[end] & 0xc0) === 0x80) end -= 1;   // never split a UTF-8 character
    parts.push(bytes.subarray(start, end).toString('utf8'));
    start = end;
  }
  return parts.join('\r\n ');
}

export function icsEvent({ uid, sequence = 0, start, minutes, title, description, location, url, organizer, attendee, method = 'REQUEST', now = Date.now() }) {
  const end = Date.parse(start) + minutes * 60_000;
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//JAKH//JAKH CRM//EN', 'CALSCALE:GREGORIAN', `METHOD:${method}`, 'BEGIN:VEVENT',
    `UID:${uid}`, `SEQUENCE:${sequence}`, `DTSTAMP:${stamp(now)}`, `DTSTART:${stamp(start)}`, `DTEND:${stamp(end)}`,
    `SUMMARY:${escape(title)}`, ...(description ? [`DESCRIPTION:${escape(description)}`] : []), ...(location ? [`LOCATION:${escape(location)}`] : []),
    ...(url ? [`URL:${escape(url)}`] : []),
    ...(organizer ? [`ORGANIZER;CN=${param(organizer.name)}:mailto:${organizer.email}`] : []),
    ...(attendee ? [`ATTENDEE;CN=${param(attendee.name || attendee.email)};ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:${attendee.email}`] : []),
    `STATUS:${method === 'CANCEL' ? 'CANCELLED' : 'CONFIRMED'}`, 'TRANSP:OPAQUE', 'END:VEVENT', 'END:VCALENDAR'];
  return `${lines.map(fold).join('\r\n')}\r\n`;
}

const INVITE = {
  to: ['To', r.email({ required: true })],
  minutes: ['Length', r.integer(15, 240, { required: true })],
  location: ['Where', r.line(300)],
  subject: ['Subject', r.line(200, { required: true })],
  message: ['Message', r.text(5000, { required: true })],
};

function eventFor(ctx, deal, { minutes, location, attendee }) {
  const settings = businessSettings(ctx.db);
  const company = get(ctx.db, 'SELECT name FROM companies WHERE id = ?', deal.company_id);
  const link = /^https:\/\//.test(location || '') ? location : null;
  return {
    uid: deal.demo_invite_uid || `${randomUUID()}@jakh-crm`, start: deal.demo_at, minutes,
    title: `JAKH ERP demo: ${company.name}`, location: location || null, url: link,
    description: `JAKH ERP demonstration for ${company.name}.${link ? `\n\nJoin: ${link}` : ''}`,
    organizer: isEmail(settings.business_email) ? { name: settings.legal_name, email: settings.business_email } : null, attendee, now: ctx.now,
  };
}

/** The demo as a calendar file for the owner's own calendar (not sent anywhere). */
export function demoFile(ctx, dealId) {
  const deal = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', dealId), 'deal');
  if (!deal.demo_at) throw new HttpError(400, 'Set the demo date and time first.');
  const settings = businessSettings(ctx.db);
  return icsEvent({ ...eventFor(ctx, deal, { minutes: deal.demo_minutes || Number(settings.demo_minutes) || 45, location: settings.meeting_link || null }),
    sequence: deal.demo_invite_sequence, method: 'PUBLISH' });
}

/** Emails the customer an invitation they can accept in their calendar. */
export async function sendDemoInvite(ctx, dealId, input, { mailer }) {
  const values = validate(INVITE, input);
  const settings = businessSettings(ctx.db);
  if (!mailer) throw new HttpError(400, 'Email is not set up on this server.');
  if (!isEmail(settings.business_email)) throw new HttpError(400, 'Add the public business email in Settings → Letterhead first; invitations come from it.');
  const deal = need(get(ctx.db, 'SELECT * FROM deals WHERE id = ?', dealId), 'deal');
  if (!deal.demo_at) throw new HttpError(400, 'Set the demo date and time first.');
  if (Date.parse(deal.demo_at) < ctx.now) throw new HttpError(400, 'The demo time has passed. Change it first.');
  const contact = get(ctx.db, 'SELECT name FROM contacts WHERE company_id = ? AND email = ? COLLATE NOCASE', deal.company_id, values.to);
  const event = eventFor(ctx, deal, { minutes: values.minutes, location: values.location, attendee: { name: contact?.name || values.to, email: values.to } });
  const sequence = deal.demo_invite_uid ? deal.demo_invite_sequence + 1 : 0;
  const ics = icsEvent({ ...event, sequence });
  let status = 'sent';
  try {
    await mailer({ to: values.to, fromName: settings.legal_name, replyTo: settings.business_email, subject: values.subject, text: values.message,
      attachments: [{ name: 'invite.ics', content: Buffer.from(ics, 'utf8') }] });
  } catch (error) {
    status = 'failed';
    run(ctx.db, `INSERT INTO emails (kind, record_id, company_id, to_address, subject, body, attachment, status, error, user_id, created_at)
      VALUES ('demo_invite', ?, ?, ?, ?, ?, 'invite.ics', 'failed', ?, ?, ?)`, dealId, deal.company_id, values.to, values.subject, values.message, error.message, ctx.user?.id ?? null, iso(ctx));
    throw error;
  }
  run(ctx.db, `INSERT INTO emails (kind, record_id, company_id, to_address, subject, body, attachment, status, user_id, created_at)
    VALUES ('demo_invite', ?, ?, ?, ?, ?, 'invite.ics', ?, ?, ?)`, dealId, deal.company_id, values.to, values.subject, values.message, status, ctx.user?.id ?? null, iso(ctx));
  run(ctx.db, 'UPDATE deals SET demo_invite_uid = ?, demo_invite_sequence = ?, demo_invited_at = ?, demo_invited_for = ?, demo_minutes = ? WHERE id = ?',
    event.uid, sequence, iso(ctx), deal.demo_at, values.minutes, dealId);
  log(ctx, 'email', `Calendar invitation sent to ${values.to}${sequence ? ' (updated time)' : ''}.`, { company_id: deal.company_id, deal_id: dealId });
  return { id: dealId, sequence };
}
