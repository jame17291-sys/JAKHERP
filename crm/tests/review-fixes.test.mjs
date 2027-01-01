// Regressions for the OPS review of 15 November 2026 (handover/ops-review-2026-11-15).
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { readFileSync } from 'node:fs';
import { createAnnouncement, emailAnnouncement } from '../server/announcements.mjs';
import { runDaily } from '../server/automation.mjs';
import { vatCsv } from '../server/billing.mjs';
import { UAE_HOLIDAYS, addMonths, periodEnd, replyDueAt } from '../server/domain.mjs';
import { subscriptionReport } from '../server/usage.mjs';
import { PASSWORD, startCrm } from './helpers.mjs';

const mail = [];
const mailer = async message => { mail.push(message); return true; };
const contactVersion = (crm, id) => crm.db.prepare('SELECT version FROM contacts WHERE id = ?').get(id).version;
const account = (crm, contactId) => crm.db.prepare('SELECT * FROM portal_users WHERE contact_id = ?').get(contactId);

describe('portal access follows the staff decision and the contact', () => {
  let crm;
  let company;
  before(async () => {
    crm = await startCrm({ mailer });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
    company = (await crm.request('POST', '/api/companies', { name: 'Access Review LLC' })).data.id;
  });
  after(() => crm.stop());

  async function invitedContact(email) {
    const id = (await crm.request('POST', '/api/contacts', { company_id: company, name: 'Former Colleague', email })).data.id;
    assert.equal((await crm.request('POST', `/api/contacts/${id}/portal`, { action: 'invite' })).status, 200);
    assert.equal(account(crm, id).active, 1);
    return id;
  }

  test('removed access stays removed when a document is emailed to that contact', async () => {
    const id = await invitedContact('former@example.com');
    assert.equal((await crm.request('POST', `/api/contacts/${id}/portal`, { action: 'revoke' })).status, 200);
    const sent = await crm.request('POST', '/api/emails', { type: 'statement', id: company, to: 'former@example.com', subject: 'Statement', message: 'Your statement.' });
    assert.equal(sent.status, 200, JSON.stringify(sent.data));
    assert.equal(mail.at(-1).to, 'former@example.com', 'the document itself is still sent');
    assert.doesNotMatch(mail.at(-1).text, /\/portal\/auth\?t=/, 'but with no sign-in link');
    assert.equal(account(crm, id).active, 0, 'and the account stays off');
    assert.equal((await crm.request('POST', `/api/contacts/${id}/portal`, { action: 'invite' })).status, 200);
    assert.equal(account(crm, id).active, 1, 'a deliberate invitation turns it back on');
  });

  test('moving a contact to another company, or changing the address, ends portal access', async () => {
    const id = await invitedContact('mover@example.com');
    const user = account(crm, id);
    crm.db.prepare('INSERT INTO portal_sessions (token_hash, portal_user_id, csrf, created_at, seen_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)')
      .run('a'.repeat(64), user.id, 'csrf', Date.now(), Date.now(), Date.now() + 3600_000);
    const other = (await crm.request('POST', '/api/companies', { name: 'New Employer LLC' })).data.id;
    assert.equal((await crm.request('PATCH', `/api/contacts/${id}`, { version: contactVersion(crm, id), company_id: other })).status, 200);
    assert.deepEqual([account(crm, id).active, account(crm, id).company_id], [0, other], 'off, and no longer tied to the old company');
    assert.equal(crm.db.prepare('SELECT count(*) AS n FROM portal_sessions WHERE portal_user_id = ?').get(user.id).n, 0, 'signed out');
    assert.equal((await crm.request('POST', `/api/contacts/${id}/portal`, { action: 'invite' })).status, 200);
    assert.deepEqual([account(crm, id).active, account(crm, id).company_id], [1, other], 'invited again: the new company');
    assert.equal((await crm.request('PATCH', `/api/contacts/${id}`, { version: contactVersion(crm, id), email: 'mover.new@example.com' })).status, 200);
    assert.equal(account(crm, id).active, 0, 'a new address needs a new invitation');
    assert.equal((await crm.request('PATCH', `/api/contacts/${id}`, { version: contactVersion(crm, id), phone: '+971 50 000 0001' })).status, 200);
    assert.equal(account(crm, id).active, 0, 'other edits change nothing');
  });
});

describe('records that must not change behind the customer', () => {
  let crm;
  let company;
  before(async () => {
    crm = await startCrm();
    await crm.login();
    company = (await crm.request('POST', '/api/companies', { name: 'Integrity Review LLC' })).data.id;
  });
  after(() => crm.stop());

  test('a quotation the customer accepted online cannot be reopened; Duplicate drops the signature', async () => {
    const id = (await crm.request('POST', '/api/quotes', { company_id: company })).data.id;
    let d = (await crm.request('GET', `/api/quotes/${id}`)).data;
    d = (await crm.request('POST', `/api/quotes/${id}/lines`, { version: d.quote.version, description: 'Subscription', frequency: 'monthly', quantity: 10, unit_cents: 1000 })).data;
    d = (await crm.request('POST', `/api/quotes/${id}/status`, { version: d.quote.version, status: 'sent' })).data;
    // What the portal stores when the customer accepts (portal.mjs).
    crm.db.prepare(`UPDATE quotes SET status = 'accepted', decided_at = ?, accepted_name = 'Customer Signer', accepted_sha256 = ?, accepted_signature = 'data:image/png;base64,AAAA',
      accepted_user_agent = 'test', version = version + 1 WHERE id = ?`).run(new Date().toISOString(), 'f'.repeat(64), id);
    d = (await crm.request('GET', `/api/quotes/${id}`)).data;
    const reopen = await crm.request('POST', `/api/quotes/${id}/status`, { version: d.quote.version, status: 'sent' });
    assert.equal(reopen.status, 400);
    assert.match(reopen.data.message, /accepted this quotation online/);
    const copy = (await crm.request('POST', `/api/quotes/${id}/duplicate`, {})).data.id;
    const row = crm.db.prepare('SELECT status, accepted_name, accepted_sha256, accepted_signature, accepted_user_agent FROM quotes WHERE id = ?').get(copy);
    assert.deepEqual({ ...row }, { status: 'draft', accepted_name: null, accepted_sha256: null, accepted_signature: null, accepted_user_agent: null });
  });

  test('one payment cannot be applied twice to the same invoice', async () => {
    const { data: { id } } = await crm.request('POST', '/api/invoices', { company_id: company, description: 'Item', amount_cents: 10000, currency: 'USD' });
    const draft = (await crm.request('GET', `/api/invoices/${id}`)).data;
    assert.equal((await crm.request('POST', `/api/invoices/${id}/issue`, { version: draft.invoice.version })).status, 200);
    const twice = await crm.request('POST', '/api/payments', { company_id: company, amount_cents: 20000, currency: 'USD',
      allocations: [{ invoice_id: id, amount_cents: 10000 }, { invoice_id: id, amount_cents: 10000 }] });
    assert.equal(twice.status, 400);
    assert.equal(twice.data.field, 'allocations');
    assert.equal(crm.db.prepare('SELECT count(*) AS n FROM payments').get().n, 0, 'nothing recorded');
  });

  test("a new system address never receives the previous system's key", async () => {
    const deal = (await crm.request('POST', '/api/deals', { company_id: company, title: 'Usage deal', stage: 'negotiation', source: 'referral', users: 5 })).data.id;
    const d = (await crm.request('GET', `/api/deals/${deal}`)).data;
    const sub = (await crm.request('POST', `/api/deals/${deal}/won`, { version: d.deal.version, users: 5, system_address: 'first.example.com' })).data.subscriptionId;
    assert.equal((await crm.request('POST', `/api/customers/${sub}/usage/connect`, {})).status, 200);
    const keyOf = () => crm.db.prepare('SELECT usage_key FROM subscriptions WHERE id = ?').get(sub).usage_key;
    assert.ok(keyOf());
    const version = () => crm.db.prepare('SELECT version FROM subscriptions WHERE id = ?').get(sub).version;
    assert.equal((await crm.request('PATCH', `/api/customers/${sub}`, { version: version(), users: 6 })).status, 200);
    assert.ok(keyOf(), 'other edits keep the connection');
    assert.equal((await crm.request('PATCH', `/api/customers/${sub}`, { version: version(), system_address: 'second.example.com' })).status, 200);
    assert.equal(keyOf(), null, 'disconnected: connect again for the new address');
  });
});

describe('sign-in limit and exports', () => {
  test('spaces around the address do not give fresh attempts', async () => {
    const crm = await startCrm();
    try {
      for (let attempt = 0; attempt < 5; attempt += 1) {
        assert.equal((await crm.request('POST', '/api/login', { email: 'owner@example.com', password: 'not the password!' }, { headers: { 'X-Real-IP': `198.51.100.${attempt}` } })).status, 401);
      }
      for (const variant of [' owner@example.com', 'owner@example.com ', '\towner@example.com']) {
        assert.equal((await crm.request('POST', '/api/login', { email: variant, password: PASSWORD })).status, 429, JSON.stringify(variant));
      }
    } finally {
      await crm.stop();
    }
  });

  test('the VAT CSV neutralises formulas but keeps negative amounts as numbers', () => {
    const text = vatCsv({ rows: [{ number: 'JAKH-CN-2026-0001', kind: 'credit_note', issue_date: '2026-11-15', company: '=HYPERLINK("http://x.example","y")', customer_trn: '+123',
      currency: 'USD', net_cents: -1250, vat_cents: -63, total_cents: -1313, net_aed_fils: -4591, vat_aed_fils: -231,
      standard_rated_net_aed_fils: -4591, zero_rated_net_aed_fils: 0, other_rated_net_aed_fils: 0 }] });
    const row = text.trim().split('\r\n')[1];
    assert.match(row, /,"'=HYPERLINK\(""http:\/\/x\.example"",""y""\)",'\+123,USD,-12\.50,-0\.63,-13\.13,-45\.91,-2\.31,-45\.91,0\.00,0\.00$/);
  });
});

describe('document emails', () => {
  test('dollar signs in the message are text, not replacement patterns', async () => {
    const sentMail = [];
    const crm = await startCrm({ mailer: async message => { sentMail.push(message); return true; } });
    try {
      await crm.login();
      await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
      const company = (await crm.request('POST', '/api/companies', { name: 'Dollar Sign LLC' })).data.id;
      const message = "Totals: $& and $' stay as typed.";
      assert.equal((await crm.request('POST', '/api/emails', { type: 'statement', id: company, to: 'accounts@example.com', subject: 'Statement', message })).status, 200);
      const html = sentMail.at(-1).html;
      assert.ok(html.includes('Totals: $&amp; and $&#39; stay as typed.') || html.includes("Totals: $&amp; and $' stay as typed."), html.slice(0, 400));
      assert.equal(html.split('<div class="page">').length, 2, 'the document appears once');
    } finally {
      await crm.stop();
    }
  });
});

describe('owner decisions of 15 November 2026: calendar and periods', () => {
  test('a reply is due one UAE working day later: weekends and announced public holidays are skipped', () => {
    assert.equal(replyDueAt('2026-11-13T06:00:00Z'), '2026-11-16T06:00:00.000Z', 'Friday 10:00 → Monday 10:00');
    assert.equal(replyDueAt('2026-12-01T06:00:00Z'), '2026-12-04T06:00:00.000Z', 'Tuesday before National Day (2–3 Dec) → Friday');
    assert.equal(replyDueAt('2027-03-01T06:00:00Z'), '2027-03-02T06:00:00.000Z', 'beyond the reviewed list only the weekend counts');
  });

  test('the holiday list is the reviewed one in scripts/uae_calendar.py', () => {
    const python = readFileSync(new URL('../../scripts/uae_calendar.py', import.meta.url), 'utf8');
    const pad = value => String(value).padStart(2, '0');
    const listed = [...python.matchAll(/\(date\((\d{4}), (\d+), (\d+)\), date\((\d{4}), (\d+), (\d+)\),/g)]
      .map(m => [`${m[1]}-${pad(m[2])}-${pad(m[3])}`, `${m[4]}-${pad(m[5])}-${pad(m[6])}`]);
    assert.ok(listed.length >= 15);
    assert.deepEqual(UAE_HOLIDAYS, listed);
  });

  test('monthly periods keep the day of the month instead of running into the next month', () => {
    assert.equal(periodEnd('2026-01-15', 1), '2026-02-14', 'ordinary days are unchanged');
    assert.equal(periodEnd('2026-01-31', 1), '2026-02-27', 'not 2 March');
    assert.equal(periodEnd('2026-02-28', 1, 31), '2026-03-30', 'back on the 31st after February');
    assert.equal(periodEnd('2026-08-31', 6), '2027-02-27');
    assert.equal(periodEnd('2026-01-31', 12), '2027-01-30');
    assert.equal(addMonths('2028-02-29', 12), '2029-02-28');
  });
});

describe('owner decisions of 15 November 2026: invoices and renewals', () => {
  let crm;
  let clock = Date.parse('2026-11-02T06:00:00Z');
  const login = async () => crm.login();
  before(async () => { crm = await startCrm({ now: () => clock }); await login(); });
  after(() => crm.stop());

  test('an untouched draft is dated the day it is issued; a date chosen on the draft is kept and numbers in its year', async () => {
    const company = (await crm.request('POST', '/api/companies', { name: 'Dated Invoices LLC' })).data.id;
    const late = (await crm.request('POST', '/api/invoices', { company_id: company, description: 'Item', amount_cents: 1000, currency: 'USD' })).data.id;
    const chosen = (await crm.request('POST', '/api/invoices', { company_id: company, description: 'Issued earlier elsewhere', amount_cents: 1000, currency: 'USD',
      issue_date: '2025-12-28', due_date: '2026-01-11' })).data.id;
    let draft = (await crm.request('GET', `/api/invoices/${late}`)).data.invoice;
    assert.deepEqual([draft.issue_date, draft.due_date], ['2026-11-02', '2026-11-16']);
    clock = Date.parse('2026-11-12T06:00:00Z');
    await login();
    const issued = (await crm.request('POST', `/api/invoices/${late}/issue`, { version: draft.version })).data.invoice;
    assert.deepEqual([issued.issue_date, issued.due_date], ['2026-11-12', '2026-11-26'], 'dated on issue, the 14-day term kept');
    assert.match(issued.number, /^JAKH-INV-2026-\d{4}$/);
    draft = (await crm.request('GET', `/api/invoices/${chosen}`)).data.invoice;
    const kept = (await crm.request('POST', `/api/invoices/${chosen}/issue`, { version: draft.version })).data.invoice;
    assert.deepEqual([kept.issue_date, kept.due_date, kept.number], ['2025-12-28', '2026-01-11', 'JAKH-INV-2025-0001']);
  });

  async function activeSubscription(name, { autoRenew }) {
    const deal = (await crm.request('POST', '/api/deals', { company: { name }, title: name, stage: 'proposal', source: 'referral', users: 10 })).data.id;
    const d = (await crm.request('GET', `/api/deals/${deal}`)).data;
    const id = (await crm.request('POST', `/api/deals/${deal}/won`, { version: d.deal.version, users: 10 })).data.subscriptionId;
    let sub = (await crm.request('GET', `/api/customers/${id}`)).data.subscription;
    assert.equal((await crm.request('POST', `/api/customers/${id}/activate`, { version: sub.version, start_date: '2025-12-01', term_months: 12, override: true,
      override_reason: 'Synthetic renewal fixture for the review regressions.' })).status, 200);
    sub = (await crm.request('GET', `/api/customers/${id}`)).data.subscription;
    if (!autoRenew) assert.equal((await crm.request('POST', `/api/customers/${id}/renewal`, { version: sub.version, auto_renew: false })).status, 200);
    crm.db.prepare("UPDATE subscriptions SET billed_until = '2026-11-30' WHERE id = ?").run(id);
    return id;
  }
  const row = id => crm.db.prepare('SELECT * FROM subscriptions WHERE id = ?').get(id);
  const drafts = id => crm.db.prepare("SELECT period_start, period_end FROM invoices WHERE subscription_id = ? AND kind = 'invoice'").all(id).map(item => ({ ...item }));

  test('a term that does not renew is not invoiced beyond its end; an auto-renewing one renews and is invoiced', async () => {
    clock = Date.parse('2026-11-28T06:00:00Z');
    await login();
    const ending = await activeSubscription('Ending Term LLC', { autoRenew: false });
    const renewing = await activeSubscription('Renewing Term LLC', { autoRenew: true });
    assert.equal(row(ending).term_end, '2026-11-30');
    const ctx = { db: crm.db, now: clock, user: null };
    const deps = { mailer: null, renderPdf: null, portal: null, env: {}, fetchImpl: async () => { throw new Error('offline'); } };
    let result = await runDaily(ctx, deps);
    assert.deepEqual(drafts(ending), [], 'no invoice for December: the term ends 30 November');
    assert.deepEqual(drafts(renewing), [{ period_start: '2026-12-01', period_end: '2026-12-31' }]);
    assert.equal(subscriptionReport(ctx, row(ending)).valid_until <= '2026-11-30', true, 'AI connections stay open only to the last day of the term');

    clock = Date.parse('2026-12-02T06:00:00Z');
    result = await runDaily({ ...ctx, now: clock }, deps);
    assert.equal(result.renewed, 1);
    assert.equal(row(renewing).term_end, '2027-11-30', 'renewed for a further term, as the agreement says');
    assert.equal(row(ending).term_end, '2026-11-30');
    assert.ok(result.needs_you.some(line => line.startsWith('Ending Term LLC: the term ended on 2026-11-30')));
  });

  test('two daily rounds never run at once', async () => {
    const ctx = { db: crm.db, now: clock, user: null };
    const deps = { mailer: null, renderPdf: null, portal: null, env: {}, fetchImpl: async () => { throw new Error('offline'); } };
    const first = runDaily(ctx, deps);
    await assert.rejects(runDaily(ctx, deps), error => error.status === 409);
    await first;
    await runDaily(ctx, deps);   // and the next one runs normally
  });

  test('an announcement is emailed once even when sent twice at the same moment', async () => {
    const ctx = { db: crm.db, now: clock, user: null };
    const { id } = createAnnouncement(ctx, { level: 'info', title_en: 'Planned work', body_en: 'Synthetic announcement for the review regressions.' });
    let sent = 0;
    const mailer = async () => { sent += 1; await new Promise(resolve => setTimeout(resolve, 20)); return true; };
    const company = (await crm.request('POST', '/api/companies', { name: 'Announcement Reader LLC' })).data.id;
    crm.db.prepare("INSERT INTO portal_users (company_id, email, name, active, created_at) VALUES (?, 'reader@example.com', 'Reader', 1, ?)").run(company, new Date(clock).toISOString());
    const results = await Promise.allSettled([emailAnnouncement(ctx, id, { mailer }), emailAnnouncement(ctx, id, { mailer })]);
    assert.deepEqual(results.map(item => item.status).sort(), ['fulfilled', 'rejected']);
    assert.equal(sent, 1);
  });
});

describe('owner decisions of 15 November 2026: portal sign-in', () => {
  test('the sign-in answer does not wait for the email, so it takes as long for every address', async () => {
    let hang = false;
    const crm = await startCrm({ mailer: async () => (hang ? new Promise(() => {}) : true) });
    try {
      await crm.login();
      await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
      const company = (await crm.request('POST', '/api/companies', { name: 'Timing LLC' })).data.id;
      const contact = (await crm.request('POST', '/api/contacts', { company_id: company, name: 'Known Person', email: 'known@example.com' })).data.id;
      assert.equal((await crm.request('POST', `/api/contacts/${contact}/portal`, { action: 'invite' })).status, 200);
      hang = true;   // the mail service now never answers
      const response = await fetch(`${crm.base}/portal/sign-in`, { method: 'POST', redirect: 'manual', signal: AbortSignal.timeout(3000),
        headers: { Origin: crm.base, 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ email: 'known@example.com' }).toString() });
      assert.equal(response.status, 200);
    } finally {
      await crm.stop();
    }
  });
});
