// Regressions for the OPS review of 15 November 2026 (handover/ops-review-2026-11-15).
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { vatCsv } from '../server/billing.mjs';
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
      currency: 'USD', net_cents: -1250, vat_cents: -63, total_cents: -1313, net_aed_fils: -4591, vat_aed_fils: -231 }] });
    const row = text.trim().split('\r\n')[1];
    assert.match(row, /,"'=HYPERLINK\(""http:\/\/x\.example"",""y""\)",'\+123,USD,-12\.50,-0\.63,-13\.13,-45\.91,-2\.31$/);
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
