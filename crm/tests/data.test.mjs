import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { createTicket } from '../server/tickets.mjs';
import * as usage from '../server/usage.mjs';
import { startCrm, submission } from './helpers.mjs';

describe('importing from a spreadsheet', () => {
  let crm;
  before(async () => { crm = await startCrm(); await crm.login(); });
  after(() => crm.stop());
  const count = table => crm.db.prepare(`SELECT count(*) AS n FROM ${table}`).get().n;

  test('a preview changes nothing; the import keeps good rows, skips duplicates and names bad rows', async () => {
    const csv = '﻿Company name;Emirate;Website;Notes\r\nImport One LLC;Dubai;one.example.com;"Met at a fair; keen"\r\nImport Two LLC;abu dhabi;;\r\n;Dubai;;no name\r\nImport Three LLC;Dubai;not a website!;\r\n';
    const before = count('companies');
    const preview = await crm.request('POST', '/api/import/preview', { kind: 'companies', csv });
    assert.equal(preview.status, 200, JSON.stringify(preview.data));
    assert.equal(preview.data.created, 2);
    assert.equal(preview.data.errors, 2);
    assert.deepEqual(preview.data.problems.map(row => row.line), [4, 5]);
    assert.equal(count('companies'), before, 'the preview saved nothing');
    const done = await crm.request('POST', '/api/import', { kind: 'companies', csv });
    assert.equal(done.data.created, 2);
    const one = crm.db.prepare("SELECT * FROM companies WHERE name = 'Import One LLC'").get();
    assert.equal(one.emirate, 'dubai');
    assert.equal(one.notes, 'Met at a fair; keen');
    assert.equal(crm.db.prepare("SELECT emirate FROM companies WHERE name = 'Import Two LLC'").get().emirate, 'abu_dhabi');
    const again = await crm.request('POST', '/api/import', { kind: 'companies', csv });
    assert.equal(again.data.created, 0);
    assert.equal(again.data.duplicates, 2);
  });

  test('leads become a company, a contact and an open deal, with stage and source by name', async () => {
    const csv = 'Company,Deal name,First name,Last name,Email,Stage,Source,Users,Price per user,Currency,Expected close,Unknown column\n'
      + 'Lead Co LLC,JAKH ERP for Lead Co,Lina,Lead,lina@example.com,Qualified,Referral,40,7,USD,2026-12-15,x\n';
    const done = await crm.request('POST', '/api/import', { kind: 'leads', csv });
    assert.equal(done.data.created, 1, JSON.stringify(done.data));
    assert.deepEqual(done.data.columns_ignored, ['Unknown column']);
    const deal = crm.db.prepare("SELECT * FROM deals WHERE title = 'JAKH ERP for Lead Co'").get();
    assert.equal(deal.stage, 'qualified');
    assert.equal(deal.source, 'referral');
    assert.equal(deal.users, 40);
    assert.equal(deal.price_cents, 700);
    assert.equal(crm.db.prepare('SELECT name FROM contacts WHERE id = ?').get(deal.contact_id).name, 'Lina Lead');
    assert.equal((await crm.request('POST', '/api/import', { kind: 'leads', csv })).data.duplicates, 1);
    const template = await crm.request('GET', '/api/import/template/leads.csv', undefined, { raw: true });
    assert.match(await template.text(), /^﻿?Company,Deal name,Contact name/);
    assert.equal((await crm.request('POST', '/api/import/preview', { kind: 'contacts', csv: 'Foo,Bar\n1,2\n' })).status, 400, 'unknown columns are refused');
  });
});

describe('personal data requests and retention', () => {
  let crm;
  const mail = [];
  before(async () => {
    crm = await startCrm({ mailer: async message => { mail.push(message); return true; } });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
  });
  after(() => crm.stop());

  test('find, export and erase a person; business records stay; the log keeps no address', async () => {
    assert.equal((await crm.intake(submission({ email: 'erase.me@example.com', name: 'Erin Erase', message: 'Please call me about JAKH ERP, Erin.' }))).status, 200);
    const company = (await crm.request('POST', '/api/companies', { name: 'Erase Co LLC' })).data.id;
    const contact = (await crm.request('POST', '/api/contacts', { company_id: company, name: 'Erin Erase', email: 'erase.me@example.com', phone: '+971 50 111 1111' })).data.id;
    await crm.request('POST', `/api/contacts/${contact}/portal`, { action: 'invite' });
    const portalUser = crm.db.prepare("SELECT id FROM portal_users WHERE email = 'erase.me@example.com'").get().id;
    createTicket({ db: crm.db, now: Date.now(), user: null }, { companyId: company, portalUserId: portalUser, subject: 'Help', category: 'question', body: 'My number is +971 50 111 1111.' });
    const invoice = (await crm.request('POST', '/api/invoices', { company_id: company, amount_cents: 5000, description: 'Kept' })).data.id;

    const found = await crm.request('POST', '/api/privacy/find', { email: 'erase.me@example.com' });
    assert.deepEqual(found.data.counts, { enquiries: 1, contacts: 1, portal_accounts: 1, support_messages: 1, emails_sent_to_them: 0, emails_from_them: 0, portal_history: 0, demo_accounts: 0 });
    const exported = (await crm.request('POST', '/api/privacy/export', { email: 'erase.me@example.com' })).data;
    assert.equal(exported.enquiries[0].name, 'Erin Erase');
    assert.equal(exported.portal_accounts[0].email, 'erase.me@example.com');
    assert.ok(!('token_hash' in exported.portal_accounts[0]));

    assert.equal((await crm.request('POST', '/api/privacy/erase', { email: 'erase.me@example.com', confirm: 'other@example.com' })).status, 400);
    const erased = await crm.request('POST', '/api/privacy/erase', { email: 'erase.me@example.com', confirm: 'ERASE.ME@example.com' });
    assert.equal(erased.status, 200, JSON.stringify(erased.data));
    const text = JSON.stringify([crm.db.prepare('SELECT * FROM enquiries').all(), crm.db.prepare('SELECT * FROM contacts').all(), crm.db.prepare('SELECT * FROM portal_users').all(),
      crm.db.prepare('SELECT * FROM ticket_messages').all(), crm.db.prepare('SELECT * FROM emails').all(), crm.db.prepare('SELECT * FROM activities').all()]);
    assert.doesNotMatch(text, /erase\.me@example\.com|Erin Erase|111 1111/);
    assert.equal(crm.db.prepare('SELECT active FROM portal_users WHERE id = ?').get(portalUser).active, 0);
    assert.equal(crm.db.prepare('SELECT amount_cents FROM invoices WHERE id = ?').get(invoice).amount_cents, 5000, 'the invoice is kept');
    const log = (await crm.request('GET', '/api/privacy')).data.log;
    assert.deepEqual(log.map(row => row.action), ['erase', 'export']);
    assert.doesNotMatch(JSON.stringify(crm.db.prepare('SELECT * FROM privacy_log').all()), /erase\.me/);
    assert.equal((await crm.request('POST', '/api/privacy/erase', { email: 'erase.me@example.com', confirm: 'erase.me@example.com' })).status, 404);
  });

  test('spam is deleted after the retention period; recent spam stays', async () => {
    await crm.intake(submission({ email: 'old.spam@example.com' }));
    await crm.intake(submission({ email: 'new.spam@example.com' }));
    crm.db.prepare("UPDATE enquiries SET status = 'spam', received_at = ? WHERE email = 'old.spam@example.com'").run(new Date(Date.now() - 100 * 86400000).toISOString());
    crm.db.prepare("UPDATE enquiries SET status = 'spam' WHERE email = 'new.spam@example.com'").run();
    const done = (await crm.request('POST', '/api/privacy/clean-up', {})).data;
    assert.equal(done.spam_enquiries, 1);
    assert.deepEqual(crm.db.prepare("SELECT email FROM enquiries WHERE status = 'spam'").all().map(row => row.email), ['new.spam@example.com']);
  });
});

describe('automatic user counts', () => {
  let crm;
  let sub;
  const asked = [];
  let answer = { status: 200, body: { ok: true, internal_users: 30, active_30_days: 21, at: '2026-10-23T10:00:00Z' } };
  const fetchImpl = async (url, options) => { asked.push({ url, auth: options.headers.Authorization }); return new Response(JSON.stringify(answer.body), { status: answer.status }); };
  before(async () => {
    crm = await startCrm({ fetchImpl });
    await crm.login();
    const deal = (await crm.request('POST', '/api/deals', { company: { name: 'Counted Customer LLC' }, title: 'Counted', stage: 'proposal', source: 'referral', users: 25 })).data.id;
    const d = (await crm.request('GET', `/api/deals/${deal}`)).data.deal;
    sub = (await crm.request('POST', `/api/deals/${deal}/won`, { version: d.version, users: 25 })).data.subscriptionId;
    const s = (await crm.request('GET', `/api/customers/${sub}`)).data.subscription;
    await crm.request('PATCH', `/api/customers/${sub}`, { version: s.version, system_address: 'counted.example.com' });
  });
  after(() => crm.stop());

  test('connecting shows the key once and the server command; the key never reaches the browser again', async () => {
    const connected = await crm.request('POST', `/api/customers/${sub}/usage/connect`, {});
    assert.equal(connected.status, 200, JSON.stringify(connected.data));
    assert.match(connected.data.key, /^[A-Za-z0-9_-]{43}$/);
    assert.match(connected.data.command, /tenant\.py --tenant counted-customer usage-key$/);
    const record = (await crm.request('GET', `/api/customers/${sub}`)).data.subscription;
    assert.equal(record.usage_connected, true);
    assert.ok(!('usage_key' in record));
    assert.doesNotMatch(JSON.stringify((await crm.request('GET', '/api/customers')).data), new RegExp(connected.data.key));
    assert.doesNotMatch(JSON.stringify((await crm.request('GET', '/api/export/backup.json')).data), new RegExp(connected.data.key));
    const checked = (await crm.request('POST', `/api/customers/${sub}/usage/check`, {})).data;
    assert.deepEqual([checked.ok, checked.users, checked.over], [true, 30, true]);
    assert.equal(asked.at(-1).url, 'https://counted.example.com/jakh/usage');
    assert.equal(asked.at(-1).auth, `Bearer ${connected.data.key}`);
    await crm.request('POST', `/api/customers/${sub}/usage/check`, {});
    const records = crm.db.prepare("SELECT * FROM usage_records WHERE subscription_id = ? AND source = 'automatic'").all(sub);
    assert.equal(records.length, 1, 'one automatic count per day');
    assert.equal(records[0].note, '21 signed in within 30 days');
    const life = (await crm.request('GET', `/api/customers/${sub}`)).data.lifecycle;
    assert.equal(life.over_contract, true);
  });

  test('a refused key or an older system is reported, and the daily round lists it', async () => {
    answer = { status: 401, body: { ok: false } };
    const refused = (await crm.request('POST', `/api/customers/${sub}/usage/check`, {})).data;
    assert.equal(refused.ok, false);
    assert.match(refused.problem, /refused the key/);
    answer = { status: 404, body: {} };
    const round = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.ok(round.needs_you.some(item => /Counted Customer LLC: user count failed\. The system does not offer user counts yet/.test(item)));
    assert.match((await crm.request('GET', `/api/customers/${sub}`)).data.subscription.usage_error, /does not offer user counts/);
  });
});

describe('the subscription report for AI connections', () => {
  let crm;
  let sub;
  let clock = Date.parse('2026-11-10T06:00:00Z');
  const sent = [];
  // Answers as the ERP's /jakh/subscription does (open while active and on or before the last day).
  let refuse = null;
  const fetchImpl = async (url, options) => {
    if (!url.endsWith('/jakh/subscription')) return new Response(JSON.stringify({ ok: true, internal_users: 3 }), { status: 200 });
    sent.push({ url, method: options.method, auth: options.headers.Authorization, type: options.headers['Content-Type'], body: JSON.parse(options.body) });
    if (refuse) return new Response(JSON.stringify(refuse.body), { status: refuse.status });
    const { status, valid_until: until = null } = sent.at(-1).body;
    const open = status === 'active' && until >= new Date(clock).toISOString().slice(0, 10);
    return new Response(JSON.stringify({ ok: true, mcp: open ? 'open' : 'closed', valid_until: until }), { status: 200 });
  };
  const ctx = () => ({ db: crm.db, now: clock, user: null });
  const record = async () => (await crm.request('GET', `/api/customers/${sub}`)).data.subscription;
  const tick = () => usage.reportChangedSubscriptions(ctx(), fetchImpl);
  before(async () => {
    crm = await startCrm({ fetchImpl, now: () => clock });
    await crm.login();
    const deal = (await crm.request('POST', '/api/deals', { company: { name: 'Connected Customer LLC' }, title: 'Connected', stage: 'proposal', source: 'referral', users: 5 })).data.id;
    const d = (await crm.request('GET', `/api/deals/${deal}`)).data.deal;
    sub = (await crm.request('POST', `/api/deals/${deal}/won`, { version: d.version, users: 5 })).data.subscriptionId;
    const s = await record();
    await crm.request('PATCH', `/api/customers/${sub}`, { version: s.version, system_address: 'connected.example.com' });
  });
  after(() => crm.stop());

  test('nothing is sent until automatic counts are connected; then onboarding is reported as inactive', async () => {
    assert.equal((await crm.request('POST', `/api/customers/${sub}/usage/report`, {})).status, 400);
    assert.deepEqual(await tick(), { sent: 0 });
    const key = (await crm.request('POST', `/api/customers/${sub}/usage/connect`, {})).data.key;
    assert.deepEqual(await tick(), { sent: 1 });
    assert.deepEqual(sent.at(-1), { url: 'https://connected.example.com/jakh/subscription', method: 'POST', auth: `Bearer ${key}`, type: 'application/json', body: { status: 'inactive' } });
    const s = await record();
    assert.deepEqual([s.mcp_status, s.mcp_valid_until, s.mcp_state, s.mcp_error], ['inactive', null, 'closed', null]);
    assert.deepEqual(await tick(), { sent: 0 }, 'an unchanged state is not sent again');
  });

  test('active and paid: open until the agreement would allow a suspension; each change is sent', async () => {
    let s = await record();
    await crm.request('POST', `/api/customers/${sub}/activate`, { version: s.version, start_date: '2026-11-01', term_months: 12, override: true, override_reason: 'Synthetic entitlement timing fixture; no order is asserted.' });
    await tick();
    // Nothing invoiced yet: the first period's invoice as if due 14 days after 1 November, 30 overdue days, 10 days' notice.
    assert.deepEqual(sent.at(-1).body, { status: 'active', valid_until: '2026-12-25' });
    assert.equal((await record()).mcp_state, 'open');
    const opened = crm.db.prepare("SELECT body FROM activities WHERE subscription_id = ? AND body LIKE 'AI connections%' ORDER BY id").all(sub).map(row => row.body);
    assert.deepEqual(opened, ['AI connections open in their system until 2026-12-25.']);
    // November invoiced on 10 November (due 24 November): that invoice now sets the last day.
    const invoice = (await crm.request('POST', `/api/customers/${sub}/invoice`, {})).data.id;
    const draft = (await crm.request('GET', `/api/invoices/${invoice}`)).data.invoice;
    await crm.request('POST', `/api/invoices/${invoice}/issue`, { version: draft.version });
    await tick();
    assert.deepEqual(sent.at(-1).body, { status: 'active', valid_until: '2027-01-03' });
    // Paid: the next period (from 1 December) takes over.
    const issued = (await crm.request('GET', `/api/invoices/${invoice}`)).data.invoice;
    await crm.request('POST', '/api/payments', { company_id: issued.company_id, amount_cents: issued.amount_cents, currency: 'USD' });
    await tick();
    assert.deepEqual(sent.at(-1).body, { status: 'active', valid_until: '2027-01-24' });
    // Paused (suspended): inactive within the next ten minutes, and the history says so.
    s = await record();
    await crm.request('PATCH', `/api/customers/${sub}`, { version: s.version, status: 'paused' });
    await tick();
    assert.deepEqual(sent.at(-1).body, { status: 'inactive' });
    assert.equal((await record()).mcp_state, 'closed');
    assert.ok(crm.db.prepare("SELECT 1 FROM activities WHERE subscription_id = ? AND body = 'AI connections closed in their system.'").get(sub));
    s = await record();
    await crm.request('POST', `/api/customers/${sub}/activate`, { version: s.version, start_date: '2026-11-01', term_months: 12, override: true, override_reason: 'Synthetic entitlement timing fixture; no order is asserted.' });
    await tick();
    assert.equal((await record()).mcp_state, 'open');
  });

  test('the last day caps at the term end after notice, and at 399 days ahead', async () => {
    const row = crm.db.prepare('SELECT * FROM subscriptions WHERE id = ?').get(sub);
    assert.equal(usage.subscriptionReport(ctx(), { ...row, non_renewal_at: '2026-11-05T00:00:00Z', term_end: '2026-12-31' }).valid_until, '2026-12-31');
    assert.equal(usage.subscriptionReport(ctx(), { ...row, billed_until: '2029-10-31' }).valid_until, '2027-12-14');
  });

  test('an older system, a refused key and a closed system: the daily round says what needs the owner', async () => {
    refuse = { status: 404, body: {} };
    let round = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.equal((await record()).mcp_state, 'unavailable');
    assert.equal(round.subscriptions_reported, 0);
    assert.ok(!round.needs_you.some(item => /AI connections/.test(item)), 'a system without AI connections yet is not a failure');
    refuse = { status: 401, body: { ok: false } };
    crm.db.prepare('UPDATE subscriptions SET mcp_status = NULL WHERE id = ?').run(sub);
    round = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.ok(round.needs_you.includes('Connected Customer LLC: the subscription report for AI connections failed. The system refused the key: run the usage-key command on the server again.'));
    const before = sent.length;
    assert.deepEqual(await tick(), { sent: 0 }, 'a failed report waits an hour before the next try');
    clock += 61 * 60 * 1000;
    await tick();
    assert.equal(sent.length, before + 1);
    refuse = null;
    clock = Date.parse('2026-11-24T06:00:00Z');   // December invoiced (due 8 December) and never paid
    await crm.login();   // the session does not outlast the clock's jumps
    const december = (await crm.request('POST', `/api/customers/${sub}/invoice`, {})).data.id;
    const draft = (await crm.request('GET', `/api/invoices/${december}`)).data.invoice;
    await crm.request('POST', `/api/invoices/${december}/issue`, { version: draft.version });
    clock = Date.parse('2027-02-01T06:00:00Z');
    await crm.login();
    round = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.deepEqual(sent.at(-1).body, { status: 'active', valid_until: '2027-01-17' });
    assert.ok(round.needs_you.includes("Connected Customer LLC: AI connections are closed in their system (the report's last day, 2027-01-17, has passed). Check for an unpaid or missing invoice."),
      JSON.stringify(round.needs_you));
    assert.equal((await record()).mcp_state, 'closed');
  });
});
