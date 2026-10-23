import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { sha256 } from '../server/auth.mjs';
import { icsEvent } from '../server/calendar.mjs';
import { setSetting } from '../server/db.mjs';
import { replyText } from '../server/inbound.mjs';
import { createTicket } from '../server/tickets.mjs';
import { startCrm } from './helpers.mjs';

const INBOUND_KEY = 'synthetic-inbound-key-for-tests-only-0123456789';
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.from('synthetic')]);
const mail = [];
const mailer = async message => { mail.push(message); return true; };
const downloads = [];
const fetchImpl = async url => { downloads.push(url); return new Response(PNG, { status: 200 }); };

describe('replies by email (Brevo inbound parsing)', () => {
  let crm;
  let company;
  let ticket;
  const post = (items, headers = { Authorization: `Bearer ${INBOUND_KEY}` }) => fetch(`${crm.base}/jakh-inbound/brevo`, {
    method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify({ items }) }).then(async response => ({ status: response.status, data: await response.json() }));
  let counter = 0;
  const item = (fields) => ({ MessageId: `<synthetic-${(counter += 1)}@example.com>`, From: { Name: 'Portal Person', Address: 'portal.person@example.com' },
    Subject: 'A question', RawTextBody: 'Hello, a synthetic message.', Headers: {}, Attachments: [], ...fields });

  before(async () => {
    crm = await startCrm({ mailer, fetchImpl, env: { CRM_NOTIFY_TO: 'owner-alerts@example.com', BREVO_API_KEY: 'EXAMPLE_BREVO_KEY_FOR_TESTS_ONLY' } });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com', inbound_address: 'support@example.com' });
    company = (await crm.request('POST', '/api/companies', { name: 'Inbound Customer LLC' })).data.id;
    const contact = (await crm.request('POST', '/api/contacts', { company_id: company, name: 'Portal Person', email: 'portal.person@example.com' })).data.id;
    await crm.request('POST', '/api/contacts', { company_id: company, name: 'Finance Person', email: 'finance@example.com' });
    await crm.request('POST', `/api/contacts/${contact}/portal`, { action: 'invite' });
    const portalUser = crm.db.prepare('SELECT id FROM portal_users WHERE email = ?').get('portal.person@example.com').id;
    ticket = createTicket({ db: crm.db, now: Date.now(), user: null }, { companyId: company, portalUserId: portalUser, subject: 'Printing', category: 'problem', body: 'It does not print.' });
  });
  after(() => crm.stop());

  test('needs the key (bearer or Basic password) and nothing happens before it is set', async () => {
    assert.equal((await post([item()])).status, 401);
    setSetting(crm.db, 'inbound_key_sha256', sha256(INBOUND_KEY));
    assert.equal((await post([item()], { Authorization: 'Bearer wrong-key-wrong-key-wrong-key-wrong-key' })).status, 401);
    assert.equal((await post([item({ From: { Address: 'mailer-daemon@example.com' } })], { Authorization: `Basic ${Buffer.from(`brevo:${INBOUND_KEY}`).toString('base64')}` })).status, 200);
    assert.equal((await crm.request('GET', '/api/settings')).data.inbound_configured, true);
  });

  test('a reply with the ticket number from that company goes on the ticket, once, with its attachment', async () => {
    const reply = item({ Subject: `Re: Reply on your request ${ticket.number}`, ExtractedMarkdownMessage: 'Thanks, it prints now.',
      RawTextBody: 'Thanks, it prints now.\n\nOn Fri, 23 Oct 2026 JAKH wrote:\n> old text', Attachments: [{ Name: 'proof.png', ContentType: 'image/png', ContentLength: PNG.length, DownloadToken: 'token-1' }] });
    const first = await post([reply]);
    assert.deepEqual(first.data.results, ['ticket_reply']);
    assert.deepEqual((await post([reply])).data.results, ['already_here'], 'Brevo retries are handled once');
    const thread = (await crm.request('GET', `/api/tickets/${ticket.id}`)).data;
    const last = thread.messages.at(-1);
    assert.equal(last.author, 'customer');
    assert.equal(last.body, 'Thanks, it prints now.');
    assert.equal(last.files[0].name, 'proof.png');
    assert.match(downloads[0], /\/v3\/inbound\/attachments\/token-1$/);
    assert.equal(mail.at(-1).to, 'owner-alerts@example.com');
  });

  test('the same number from a stranger is only an internal note', async () => {
    const result = await post([item({ From: { Address: 'stranger@example.org' }, Subject: `Re: ${ticket.number}` })]);
    assert.deepEqual(result.data.results, ['ticket_note']);
    const last = (await crm.request('GET', `/api/tickets/${ticket.id}`)).data.messages.at(-1);
    assert.equal(last.internal, 1);
    assert.match(last.body, /not a contact of Inbound Customer LLC/);
  });

  test('without a number: portal users open a ticket, contacts go to history, others become enquiries', async () => {
    const results = (await post([
      item({ Subject: 'New question by email' }),
      item({ From: { Name: 'Finance Person', Address: 'finance@example.com' }, Subject: 'Our payment' }),
      item({ From: { Name: 'Someone New', Address: 'new.person@example.org' }, Subject: 'Interested in JAKH ERP', RawTextBody: 'Please call me about a demo.' }),
      item({ From: { Address: 'away@example.org' }, Headers: { 'Auto-Submitted': 'auto-replied' } }),
    ])).data.results;
    assert.deepEqual(results, ['new_ticket', 'history', 'enquiry', 'ignored']);
    const opened = (await crm.request('GET', '/api/tickets')).data.tickets.find(row => row.subject === 'New question by email');
    assert.equal(opened.company_id, company);
    const enquiry = crm.db.prepare("SELECT * FROM enquiries WHERE email = 'new.person@example.org'").get();
    assert.equal(enquiry.origin, 'email');
    assert.match(enquiry.message, /Interested in JAKH ERP[\s\S]*Please call me/);
    const history = crm.db.prepare("SELECT body FROM activities WHERE kind = 'email' AND company_id = ?").all(company);
    assert.ok(history.some(row => /Our payment/.test(row.body)));
    assert.equal((await crm.request('GET', '/api/inbound')).data.emails.length >= 7, true);
  });

  test('a staff reply asks customers to reply to the support address', async () => {
    await crm.request('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Glad it works.' });
    await new Promise(resolve => setTimeout(resolve, 20));
    const sent = mail.findLast(message => message.to === 'portal.person@example.com');
    assert.equal(sent.replyTo, 'support@example.com');
    assert.match(sent.subject, new RegExp(ticket.number));
    assert.match(sent.text, /Reply to this email/);
  });

  test('only the new part of a reply is kept', () => {
    assert.equal(replyText({ RawTextBody: 'Yes please.\r\n\r\n-----Original Message-----\r\nFrom: x' }), 'Yes please.');
    assert.equal(replyText({ RawTextBody: 'نعم\n\nفي يوم الجمعة، كتب:\n> قديم' }), 'نعم');
  });
});

describe('demo invitations', () => {
  let crm;
  let deal;
  before(async () => {
    crm = await startCrm({ mailer });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com', meeting_link: 'https://meet.example.com/jakh-demo' });
    deal = (await crm.request('POST', '/api/deals', { company: { name: 'Demo Customer LLC' }, title: 'Demo deal', stage: 'demo', source: 'referral', users: 15 })).data.id;
  });
  after(() => crm.stop());

  test('the calendar file is valid: CRLF, folded lines, escaped text, UTC times', () => {
    const text = icsEvent({ uid: 'u1@jakh-crm', start: '2026-11-02T06:00:00.000Z', minutes: 45, title: 'Demo; with, commas',
      description: `${'A long description. '.repeat(10)}\nSecond line`, organizer: { name: 'JAKH', email: 'hello@example.com' }, attendee: { name: 'Person', email: 'p@example.com' }, now: 0 });
    assert.ok(text.endsWith('\r\n'));
    assert.ok(text.split('\r\n').every(line => Buffer.byteLength(line) <= 75));
    assert.match(text, /DTSTART:20261102T060000Z\r\nDTEND:20261102T064500Z/);
    assert.match(text, /SUMMARY:Demo\\; with\\, commas/);
    assert.match(text.replace(/\r\n /g, ''), /DESCRIPTION:(A long description\. ){10}\\nSecond line/);
  });

  test('sending, then moving the demo, updates the same calendar event', async () => {
    let d = (await crm.request('GET', `/api/deals/${deal}`)).data.deal;
    assert.equal((await crm.request('POST', `/api/deals/${deal}/invite`, { to: 'p@example.com', minutes: 45, subject: 'Demo', message: 'See you.' })).status, 400, 'no demo time yet');
    const start = new Date(Date.now() + 3 * 86400000).toISOString();
    d = (await crm.request('PATCH', `/api/deals/${deal}`, { version: d.version, demo_at: start })).data.deal;
    const sent = await crm.request('POST', `/api/deals/${deal}/invite`, { to: 'p@example.com', minutes: 60, location: 'https://meet.example.com/jakh-demo', subject: 'JAKH ERP demo', message: 'See you then.' });
    assert.equal(sent.status, 200, JSON.stringify(sent.data));
    const first = mail.at(-1);
    assert.equal(first.attachments[0].name, 'invite.ics');
    const ics = first.attachments[0].content.toString('utf8').replace(/\r\n /g, '');
    assert.match(ics, /METHOD:REQUEST/);
    assert.match(ics, /SEQUENCE:0/);
    assert.match(ics, /ATTENDEE;CN="p@example\.com";ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:p@example\.com/);
    assert.match(ics, /ORGANIZER;CN="JAKH Enterprises":mailto:hello@example\.com/);
    assert.match(ics, /URL:https:\/\/meet\.example\.com\/jakh-demo/);
    const uid = /UID:(.+)\r\n/.exec(ics)[1];
    d = (await crm.request('GET', `/api/deals/${deal}`)).data.deal;
    assert.equal(d.demo_invited_for, start);
    d = (await crm.request('PATCH', `/api/deals/${deal}`, { version: d.version, demo_at: new Date(Date.now() + 4 * 86400000).toISOString() })).data.deal;
    await crm.request('POST', `/api/deals/${deal}/invite`, { to: 'p@example.com', minutes: 60, subject: 'New time', message: 'Moved.' });
    const second = mail.at(-1).attachments[0].content.toString('utf8');
    assert.match(second, /SEQUENCE:1/);
    assert.equal(/UID:(.+)\r\n/.exec(second)[1], uid);
    const file = await crm.request('GET', `/api/deals/${deal}/demo.ics`, undefined, { raw: true });
    assert.match(file.headers.get('content-type'), /^text\/calendar/);
    assert.match(await file.text(), /METHOD:PUBLISH/);
  });
});

describe('business reports', () => {
  let crm;
  before(async () => { crm = await startCrm(); await crm.login(); });
  after(() => crm.stop());

  test('recurring revenue moves with wins, user changes and endings; the forecast weighs open deals', async () => {
    const won = async (name, users, currency = 'USD') => {
      const id = (await crm.request('POST', '/api/deals', { company: { name }, title: name, stage: 'proposal', source: 'referral', users, currency, price_cents: 700 })).data.id;
      const d = (await crm.request('GET', `/api/deals/${id}`)).data.deal;
      return (await crm.request('POST', `/api/deals/${id}/won`, { version: d.version, users })).data.subscriptionId;
    };
    const a = await won('Report One LLC', 10);
    const b = await won('Report Two LLC', 20);
    let sub = (await crm.request('GET', `/api/customers/${a}`)).data.subscription;
    await crm.request('POST', `/api/customers/${a}/users`, { version: sub.version, users: 15 });
    sub = (await crm.request('GET', `/api/customers/${b}`)).data.subscription;
    await crm.request('POST', `/api/customers/${b}/end`, { version: sub.version });
    const next = new Date(Date.now() + 35 * 86400000).toISOString().slice(0, 10);
    await crm.request('POST', '/api/deals', { company: { name: 'Pipeline LLC' }, title: 'Pipeline', stage: 'proposal', source: 'linkedin', users: 100, price_cents: 700, expected_close: next });

    const report = (await crm.request('GET', '/api/reports')).data;
    assert.equal(report.recurring.mrr_cents, 15 * 700);
    assert.equal(report.recurring.customers, 1);
    const month = report.movement.at(-1);
    assert.equal(month.new_cents, 30 * 700);
    assert.equal(month.expansion_cents, 5 * 700);
    assert.equal(month.churn_cents, -20 * 700);
    assert.equal(month.mrr_cents, 15 * 700);
    const forecast = report.forecast.find(row => row.month === next.slice(0, 7));
    assert.equal(forecast.mrr_cents, 100 * 700);
    assert.equal(forecast.weighted_cents, 50 * 700, 'a proposal counts at 50%');
    assert.equal(report.sales.won, 2);
    assert.equal(report.sales.win_rate, 1);
    assert.ok(report.sources.find(row => row.key === 'referral').won === 2);
    const csv = await crm.request('GET', '/api/reports/mrr.csv', undefined, { raw: true });
    assert.match(await csv.text(), /^\ufeff?month,start_usd,new_usd/);
  });
});
