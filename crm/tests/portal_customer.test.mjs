// What a customer meets from the first sign-in to leaving: who may do what, money in the right currency and with
// the right balance, the contract an order belongs to, every email, the project, support, and the small things
// (times, languages, phones) that make the portal usable. All data is synthetic; every email is caught.
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { join } from 'node:path';
import { exportAll, restoreAll } from '../server/backup.mjs';
import { openDatabase, setSetting } from '../server/db.mjs';
import { sha256 } from '../server/auth.mjs';
import { WORDS } from '../server/portal.mjs';
import { codeAt } from '../server/totp.mjs';
import { startCrm } from './helpers.mjs';

const START = Date.parse('2027-01-04T07:30:00Z');   // a Monday, 11:30 in the UAE
const OWNER = 'owner-alerts@example.com';
const settle = () => new Promise(resolve => setTimeout(resolve, 30));
const visible = page => page.replace(/^[\s\S]*<main[^>]*>/, '').replace(/<\/main>[\s\S]*$/, '').replace(/<select[\s\S]*?<\/select>/g, ' ').replace(/<[^>]+>/g, ' ')
  .replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();

async function startPortal(options = {}) {
  const mail = [];
  const clock = { now: START };
  const crm = await startCrm({ now: () => clock.now, mailer: async message => { if (options.refuse?.(message)) throw new Error('refused'); mail.push(message); return true; },
    renderPdf: async page => Buffer.from(`%PDF-1.7 synthetic ${page.length}`), ...options, env: { CRM_NOTIFY_TO: OWNER, CRM_MAIL_FROM: 'notifications@example.com', ...options.env } });
  await crm.login();
  const api = async (method, path, body) => {
    const result = await crm.request(method, path, body);
    assert.ok(result.status < 300, `${method} ${path}: ${result.status} ${JSON.stringify(result.data)}`);
    return result.data;
  };
  await api('PATCH', '/api/settings', { business_email: 'hello@example.com' });
  const linkIn = message => /\/portal\/auth\?t=([A-Za-z0-9_-]+)/.exec(message?.text || '')?.[1];
  const sentTo = address => mail.filter(item => item.to === address);
  function client() {
    const jar = {};
    const call = async (method, path, form) => {
      const response = await fetch(crm.base + path, { method, redirect: 'manual',
        headers: { Origin: crm.base, Cookie: Object.entries(jar).map(pair => pair.join('=')).join('; '), ...(form ? { 'Content-Type': 'application/x-www-form-urlencoded' } : {}) },
        body: form ? new URLSearchParams(form).toString() : undefined });
      for (const cookie of response.headers.getSetCookie()) {
        const [pair, ...rest] = cookie.split(';');
        if (rest.some(item => item.trim() === 'Max-Age=0')) delete jar[pair.split('=')[0]];
        else jar[pair.split('=')[0]] = pair.slice(pair.indexOf('=') + 1);
      }
      const text = await response.text();
      return { status: response.status, text, visible: visible(text), location: response.headers.get('location'), headers: response.headers };
    };
    const csrf = async () => /name="csrf" value="([^"]+)"/.exec((await call('GET', '/portal/account')).text)?.[1];
    const post = async (path, form = {}) => call('POST', path, { csrf: await csrf(), ...form });
    return { call, get: path => call('GET', path), post, csrf, jar };
  }
  /** Invites the contact and signs in with the link they get. */
  async function signIn(contactId, email) {
    await api('POST', `/api/contacts/${contactId}/portal`, { action: 'invite' });
    const person = client();
    assert.equal((await person.call('POST', '/portal/auth', { t: linkIn(sentTo(email).at(-1)) })).status, 303);
    return person;
  }
  const user = email => crm.db.prepare('SELECT * FROM portal_users WHERE email = ?').get(email);
  return { crm, api, mail, clock, linkIn, sentTo, client, signIn, user };
}

async function customer(t, { name = 'Rights LLC', users = 10, currency = 'AED', active = true, term = 12 } = {}) {
  const deal = (await t.api('POST', '/api/deals', { company: { name }, title: name, stage: 'proposal', source: 'referral', users, currency })).id;
  const d = await t.api('GET', `/api/deals/${deal}`);
  const subscription = (await t.api('POST', `/api/deals/${deal}/won`, { version: d.deal.version, users })).subscriptionId;
  if (active) {
    const { subscription: sub } = await t.api('GET', `/api/customers/${subscription}`);
    await t.api('POST', `/api/customers/${subscription}/activate`, { version: sub.version, start_date: '2027-01-01', term_months: term, override: true, override_reason: 'Synthetic customer of the portal tests.' });
  }
  const contact = async (person, email, more = {}) => (await t.api('POST', '/api/contacts', { company_id: d.company.id, name: person, email, ...more })).id;
  return { company: d.company.id, deal, subscription, contact };
}

describe('who may do what', () => {
  let t;
  let c;
  let owner;
  let clerk;
  const ids = {};
  before(async () => {
    t = await startPortal();
    c = await customer(t);
    ids.owner = await c.contact('Olga Owner', 'olga@example.com');
    ids.clerk = await c.contact('Carl Clerk', 'carl@example.com');
    owner = await t.signIn(ids.owner, 'olga@example.com');
  });
  after(() => t.crm.stop());

  test('1: a person in copy gets the document, never the link that signs in as the customer', async () => {
    const invoice = (await t.api('POST', '/api/invoices', { company_id: c.company, currency: 'AED', description: 'First payment', amount_cents: 500000 })).id;
    await t.api('POST', '/api/emails', { type: 'invoice', id: invoice, to: 'carl@example.com', cc: 'outsider@example.com, second@example.com', subject: 'Invoice', message: 'Hello' });
    const [main, copy] = t.mail.slice(-2);
    assert.ok(t.linkIn(main));
    assert.deepEqual([main.to, main.cc], ['carl@example.com', []]);
    assert.deepEqual([copy.to, copy.cc], ['outsider@example.com', ['second@example.com']]);
    assert.doesNotMatch(`${copy.text}${copy.html}`, /portal\/auth/);
    clerk = t.client();
    await clerk.call('POST', '/portal/auth', { t: t.linkIn(main) });
  });

  test('2: the first person is the main contact and admin; someone who was only emailed is a member', async () => {
    assert.deepEqual([t.user('olga@example.com').role, t.user('olga@example.com').main_contact], ['admin', 1]);
    assert.deepEqual([t.user('carl@example.com').role, t.user('carl@example.com').main_contact], ['member', 0]);
    const page = await clerk.get('/portal/');
    assert.doesNotMatch(page.text, /href="\/portal\/team"/);
    assert.equal((await clerk.get('/portal/team')).status, 404);
  });

  test('2: a member cannot sign, give notice, change users or the company; the page says who can', async () => {
    const quote = (await t.api('POST', '/api/quotes', { company_id: c.company })).id;
    const d = await t.api('GET', `/api/quotes/${quote}`);
    await t.api('POST', `/api/quotes/${quote}/status`, { version: d.quote.version, status: 'sent' });
    const page = await clerk.get(`/portal/quotes/${quote}`);
    assert.match(page.visible, /Only an admin of your company can do this: Olga Owner/);
    assert.doesNotMatch(page.text, /action="\/portal\/quotes\/\d+\/accept"/);
    for (const [path, form] of [[`/portal/quotes/${quote}/accept`, { name: 'Carl Clerk', agree: 'yes' }], [`/portal/quotes/${quote}/decline`, {}], [`/portal/subscription/${c.subscription}/notice`, { confirm: 'yes' }],
      [`/portal/subscription/${c.subscription}/request`, { kind: 'add_users', users: '20' }], ['/portal/account/company', { address: 'Elsewhere' }]]) {
      assert.equal((await clerk.post(path, form)).status, 403, path);
    }
    assert.equal((await clerk.post(`/portal/team/${t.user('olga@example.com').id}/remove`)).status, 404);
    assert.equal((await t.api('GET', `/api/quotes/${quote}`)).quote.status, 'sent');
    assert.equal((await t.api('GET', `/api/customers/${c.subscription}`)).subscription.non_renewal_at, null);
    ids.quote = quote;
  });

  test('2: the person a quotation is addressed to may sign it, even as a member', async () => {
    const quote = (await t.api('POST', '/api/quotes', { company_id: c.company })).id;
    await t.api('PATCH', `/api/quotes/${quote}`, { version: 1, contact_id: ids.clerk });
    const d = await t.api('GET', `/api/quotes/${quote}`);
    await t.api('POST', `/api/quotes/${quote}/status`, { version: d.quote.version, status: 'sent' });
    assert.equal((await clerk.post(`/portal/quotes/${quote}/accept`, { name: 'Carl Clerk', agree: 'yes' })).status, 303);
    assert.equal((await t.api('GET', `/api/quotes/${quote}`)).quote.status, 'accepted');
  });

  test('2 and 10: nobody at the customer can remove the main contact; removing anyone else tells both', async () => {
    const team = id => `/portal/team/${id}`;
    await owner.post(`${team(t.user('carl@example.com').id)}/admin`);
    await settle();
    assert.match(t.sentTo('carl@example.com').at(-1).text, /You are now an admin/);
    const refused = await clerk.post(`${team(t.user('olga@example.com').id)}/remove`);
    assert.equal(refused.status, 403);
    assert.match(refused.visible, /The main contact can only be changed by JAKH/);
    assert.equal(t.user('olga@example.com').active, 1);

    await owner.post('/portal/team', { name: 'Dina Deputy', email: 'dina@example.com', role: 'admin' });
    const before = t.mail.length;
    assert.match((await clerk.post(`${team(t.user('dina@example.com').id)}/remove`)).visible, /Access removed/);
    await settle();
    assert.match(t.sentTo('dina@example.com').at(-1).subject, /access to the JAKH portal has ended/);
    assert.match(t.sentTo('olga@example.com').at(-1).subject, /Portal access removed: Dina Deputy/, 'the main contact hears it when somebody else did it');
    assert.equal(t.mail.length, before + 2);
  });

  test('25: admins read who did what, in UAE time', async () => {
    const page = (await owner.get('/portal/team')).visible;
    assert.match(page, /What happened/);
    assert.match(page, /4 Jan 2027, 11:30 Carl Clerk removed the access of Dina Deputy/);
    assert.match(page, /Carl Clerk accepted quotation/);
    assert.match(page, /Olga Owner invited Dina Deputy/);
    assert.match(page, /JAKH invited Olga Owner/);
  });

  test('26: at most three support contacts, and only they send requests', async () => {
    for (const [name, email] of [['Three Third', 'third@example.com'], ['Four Fourth', 'fourth@example.com']]) await owner.post('/portal/team', { name, email, role: 'member' });
    assert.deepEqual(['olga', 'carl', 'third', 'fourth'].map(key => t.user(`${key}@example.com`).named_contact), [1, 1, 1, 0]);
    assert.match((await owner.post(`/portal/team/${t.user('fourth@example.com').id}/name`)).visible, /already has 3 support contacts/);
    const fourth = t.client();
    await fourth.call('POST', '/portal/auth', { t: t.linkIn(t.sentTo('fourth@example.com').at(-1)) });
    const page = await fourth.get('/portal/support');
    assert.match(page.visible, /sent by your company's support contacts: Olga Owner, Carl Clerk, Three Third/);
    const count = () => t.crm.db.prepare('SELECT count(*) AS n FROM tickets').get().n;
    const before = count();
    assert.equal((await fourth.post('/portal/support', { subject: 'Help', category: 'question', priority: 'normal', body: 'Please' })).status, 400);
    assert.equal(count(), before);
    await owner.post(`/portal/team/${t.user('third@example.com').id}/unname`);
    await owner.post(`/portal/team/${t.user('fourth@example.com').id}/name`);
    assert.equal((await fourth.post('/portal/support', { subject: 'Help', category: 'question', priority: 'normal', body: 'Please' })).status, 303);
  });

  test('24: signing out everywhere ends every device and every emailed link of that person', async () => {
    await t.api('POST', `/api/contacts/${ids.clerk}/portal`, { action: 'invite' });
    const second = t.client();
    await second.call('POST', '/portal/auth', { t: t.linkIn(t.sentTo('carl@example.com').at(-1)) });
    assert.match((await clerk.get('/portal/account')).visible, /signed in on 2 devices/);
    await t.api('POST', `/api/contacts/${ids.clerk}/portal`, { action: 'invite' });
    const pending = t.linkIn(t.sentTo('carl@example.com').at(-1));
    const out = await clerk.post('/portal/account/sign-out-all');
    assert.equal(out.status, 303);
    assert.match((await clerk.get(out.location)).visible, /signed out on every device/);
    assert.equal((await second.get('/portal/')).visible.startsWith('Sign in'), true);
    assert.equal((await t.client().call('POST', '/portal/auth', { t: pending })).status, 400);
    assert.match((await owner.get('/portal/')).visible, /Welcome, Olga/, 'nobody else is signed out');
  });

  test('32: the second sign-in step: a code is needed, each works once, recovery codes too, JAKH can reset it', async () => {
    const start = await owner.post('/portal/account/two-step', { action: 'start' });
    const secret = /<code class="key"[^>]*>([^<]+)</.exec(start.text)[1].replace(/\s/g, '');
    const code = () => codeAt(secret, Math.floor(t.clock.now / 30000));
    assert.equal((await owner.post('/portal/account/two-step', { action: 'confirm', code: '000000' })).status, 400);
    const on = await owner.post('/portal/account/two-step', { action: 'confirm', code: code() });
    const recovery = [...on.text.matchAll(/<li><code>([^<]+)</g)].map(match => match[1]);
    assert.ok(recovery.length >= 8);
    const link = async () => { await t.api('POST', `/api/contacts/${ids.owner}/portal`, { action: 'invite' }); return t.linkIn(t.sentTo('olga@example.com').at(-1)); };
    const value = await link();
    const device = t.client();
    assert.match((await device.get(`/portal/auth?t=${value}`)).visible, /6-digit code/);
    assert.equal((await device.call('POST', '/portal/auth', { t: value })).status, 400, 'the link alone is not enough');
    assert.equal((await device.call('POST', '/portal/auth', { t: value, code: code() })).status, 400, 'the code that turned it on was used already');
    t.clock.now += 60000;
    assert.equal((await device.call('POST', '/portal/auth', { t: value, code: code() })).status, 303, 'the link still works after a wrong code');
    const other = await link();
    assert.equal((await t.client().call('POST', '/portal/auth', { t: other, code: recovery[0] })).status, 303);
    const third = await link();
    assert.equal((await t.client().call('POST', '/portal/auth', { t: third, code: recovery[0] })).status, 400, 'a recovery code works once');
    const pass = await t.api('POST', `/api/contacts/${ids.owner}/portal`, { action: 'reset_two_step' });
    assert.equal(pass.portal, 'reset_two_step');
    assert.equal((await owner.get('/portal/team')).status, 303, 'and everyone signed in as them is out');
    owner = await t.signIn(ids.owner, 'olga@example.com');
    const backup = JSON.stringify(await t.api('GET', '/api/export/backup.json'));
    assert.doesNotMatch(backup, new RegExp(secret));
  });

  test('the backup restores, also when someone was invited again by a newer colleague', async () => {
    t.crm.db.prepare("UPDATE portal_users SET invited_by = (SELECT max(id) FROM portal_users) WHERE email = 'carl@example.com'").run();
    const backup = JSON.parse(JSON.stringify(exportAll(t.crm.db, t.clock.now)));
    const empty = openDatabase(join(t.crm.folder, 'restored.sqlite'));
    const counts = restoreAll(empty, backup);
    assert.ok(counts.portal_events > 5 && counts.portal_users >= 5);
    assert.deepEqual(exportAll(empty, t.clock.now).tables.portal_users, backup.tables.portal_users);
    assert.equal(empty.prepare('PRAGMA foreign_key_check').all().length, 0);
    empty.close();
  });

  test('2: JAKH chooses another main contact; removing the last one is pointed out', async () => {
    await t.api('POST', `/api/contacts/${ids.clerk}/portal`, { action: 'main' });
    assert.deepEqual([t.user('carl@example.com').main_contact, t.user('carl@example.com').role, t.user('olga@example.com').main_contact], [1, 'admin', 0]);
    assert.equal((await t.crm.request('POST', `/api/contacts/${ids.clerk}/portal`, { action: 'member' })).status, 400);
    assert.equal((await t.api('POST', `/api/contacts/${ids.clerk}/portal`, { action: 'revoke' })).needs_main, true);
    assert.equal(t.user('carl@example.com').main_contact, 0);
    await settle();
    assert.match(t.sentTo('carl@example.com').at(-1).subject, /access to the JAKH portal has ended/);
    const { contacts } = await t.api('GET', `/api/companies/${c.company}`);
    assert.equal(contacts.find(person => person.id === ids.owner).portal_role, 'admin');
    assert.equal(JSON.stringify(contacts).includes('totp_secret'), false);
  });

  test('a new address in ops ends the access of the old one, and its role with it', async () => {
    const { contacts } = await t.api('GET', `/api/companies/${c.company}`);
    await t.api('PATCH', `/api/contacts/${ids.owner}`, { version: contacts.find(person => person.id === ids.owner).version, email: 'olga.new@example.com' });
    const row = t.user('olga@example.com');
    assert.deepEqual([row.active, row.main_contact, row.named_contact], [0, 0, 0]);
    assert.match((await owner.get('/portal/')).visible, /Sign in to your JAKH portal/);
  });
});

describe('money', () => {
  let t;
  let c;
  let owner;
  const invoice = {};
  before(async () => {
    t = await startPortal();
    c = await customer(t, { name: 'Money LLC' });
    owner = await t.signIn(await c.contact('Mona Money', 'mona@example.com'), 'mona@example.com');
  });
  after(() => t.crm.stop());
  const issue = async (currency, amount, extra = {}) => {
    const { id } = await t.api('POST', '/api/invoices', { company_id: c.company, currency, description: 'Work', amount_cents: amount, ...extra });
    const d = await t.api('GET', `/api/invoices/${id}`);
    await t.api('POST', `/api/invoices/${id}/issue`, { version: d.invoice.version });
    return id;
  };

  test('3: prices are in dirhams at the pack rate, and two currencies are never added up', async () => {
    assert.match((await owner.get('/portal/')).visible, /AED 44\.07 per user/);
    assert.match((await owner.get('/portal/')).visible, /Balance due AED 0/, 'even an empty balance is in the customer’s currency');
    invoice.aed = await issue('AED', 1000000);
    invoice.usd = await issue('USD', 25000);
    const page = (await owner.get('/portal/')).visible;
    assert.match(page, /Balance due AED 10,000\.00 Balance due USD 250\.00/);
    const statement = visible(`<main>${(await owner.get(`/portal/documents/statement/${c.company}`)).text.replace(/<style[\s\S]*?<\/style>/g, '')}</main>`);
    assert.match(statement, /AED/);
    assert.match(statement, /USD/);
    assert.match(statement, /250\.00/);
  });

  test('3: a new quotation, invoice or deal for a customer starts in that customer’s currency', async () => {
    const quote = await t.api('GET', `/api/quotes/${(await t.api('POST', '/api/quotes', { company_id: c.company })).id}`);
    assert.deepEqual([quote.quote.currency, quote.lines[0].unit_cents], ['AED', 4407]);
    const draft = (await t.api('POST', '/api/invoices', { company_id: c.company, description: 'Training', amount_cents: 1000 })).id;
    assert.equal((await t.api('GET', `/api/invoices/${draft}`)).invoice.currency, 'AED');
    await t.api('DELETE', `/api/invoices/${draft}`);
    const prospect = (await t.api('POST', '/api/deals', { company: { name: 'Prospect LLC' }, title: 'P', stage: 'proposal', source: 'referral', users: 5, currency: 'AED' })).id;
    const early = (await t.api('POST', '/api/quotes', { company_id: (await t.api('GET', `/api/deals/${prospect}`)).company.id })).id;
    assert.equal((await t.api('GET', `/api/quotes/${early}`)).quote.currency, 'AED', 'before they are a customer, the currency of their deal');
    const deal = (await t.api('POST', '/api/deals', { company_id: c.company, title: 'More users', stage: 'proposal', source: 'referral', users: 20 })).id;
    assert.equal((await t.api('GET', `/api/deals/${deal}`)).deal.currency, 'AED');
  });

  test('4: a payment on account counts in the balance, is shown as held, and can be applied', async () => {
    const payment = await t.api('POST', '/api/payments', { company_id: c.company, amount_cents: 400000, currency: 'AED', date: '2027-01-04', method: 'bank_transfer', allocations: [] });
    let page = (await owner.get('/portal/invoices')).visible;
    assert.match(page, /Balance due AED 6,000\.00/);
    assert.match(page, /AED 4,000\.00 of your payments is held on your account/);
    assert.match((await owner.get(`/portal/invoices/${invoice.aed}`)).visible, /held on your account/);
    const applied = await t.api('POST', `/api/payments/${payment.id}/apply`, {});
    assert.equal(applied.applied.length, 1);
    page = (await owner.get('/portal/invoices')).visible;
    assert.match(page, /Balance due AED 6,000\.00/, 'the same balance');
    assert.doesNotMatch(page, /held on your account/);
    assert.equal((await t.crm.request('POST', `/api/payments/${payment.id}/apply`, {})).status, 400);
  });

  test('4: an invoice that was credited says so, not that it was paid', async () => {
    const credit = (await t.api('POST', `/api/invoices/${invoice.usd}/credit`, {})).id;
    const d = await t.api('GET', `/api/invoices/${credit}`);
    await t.api('POST', `/api/invoices/${credit}/issue`, { version: d.invoice.version });
    assert.match((await owner.get(`/portal/invoices/${invoice.usd}`)).visible, /Invoice · Credited/);
    assert.match((await owner.get('/portal/invoices')).visible, /Credit note/);
  });

  test('5: bank details are promised only when they exist, and their labels follow the language', async () => {
    assert.match((await owner.get(`/portal/invoices/${invoice.aed}`)).visible, /JAKH will send you the payment details/);
    const html = (await owner.get(`/portal/documents/invoice/${invoice.aed}`)).text;
    assert.doesNotMatch(html, />Bank</);
    await t.api('PATCH', '/api/settings', { bank_name: 'Synthetic Bank', bank_account_name: 'JAKH', bank_iban: 'AE000000000000000000000' });
    assert.match((await owner.get(`/portal/invoices/${invoice.aed}`)).visible, /IBAN AE0000/);
    invoice.paid = await issue('AED', 100);
    assert.match((await owner.get(`/portal/documents/invoice/${invoice.paid}`)).text, /AE000000000000000000000/, 'printed on every invoice issued from then on');
    await t.api('POST', '/api/payments', { company_id: c.company, amount_cents: 100, currency: 'AED', date: '2027-01-04', method: 'bank_transfer', allocations: [{ invoice_id: invoice.paid, amount_cents: 100 }] });
    await owner.get('/portal/lang/ar?next=/portal/invoices');
    assert.match((await owner.get(`/portal/invoices/${invoice.aed}`)).visible, /البنك Synthetic Bank/);
    await owner.get('/portal/lang/en');
  });

  test('6: proformas wait for the customer too, and what is overdue comes first and is marked', async () => {
    await issue('AED', 300000, { kind: 'proforma' });
    t.clock.now += 20 * 86400000;
    await t.crm.login();
    owner = await t.signIn(t.user('mona@example.com').contact_id, 'mona@example.com');
    await issue('AED', 200000);
    const page = await owner.get('/portal/');
    const list = /Waiting for you(.*?)Balance due/.exec(page.visible)[1];
    assert.match(list, /^ Invoice \S+ to pay AED 6,000\.00 Overdue /);
    assert.match(list, /Proforma invoice \S+ to pay AED 3,000\.00/);
    assert.match((await owner.get('/portal/invoices')).visible, /Proforma [^A]*AED 3,000\.00 To pay/);
  });

  test('10: a payment sends its receipt when asked, to the person of the invoice or the main contact', async () => {
    const result = await t.api('POST', '/api/payments', { company_id: c.company, amount_cents: 100000, currency: 'AED', date: '2027-01-24', method: 'bank_transfer', email_receipt: true });
    assert.deepEqual(result.receipt, { sent: true, to: 'mona@example.com' });
    const message = t.sentTo('mona@example.com').at(-1);
    assert.match(message.subject, /Payment receipt/);
    assert.equal(message.attachments.length, 1);
    const quiet = t.mail.length;
    await t.api('POST', '/api/payments', { company_id: c.company, amount_cents: 1000, currency: 'AED', date: '2027-01-24', method: 'bank_transfer' });
    assert.equal(t.mail.length, quiet, 'nothing is sent unless it was asked for');
  });
});

describe('the order and its contract', () => {
  let t;
  let c;
  let owner;
  before(async () => {
    t = await startPortal();
    c = await customer(t, { name: 'Contract LLC' });
    owner = await t.signIn(await c.contact('Cora Contract', 'cora@example.com'), 'cora@example.com');
  });
  after(() => t.crm.stop());
  const send = async () => {
    const { id } = await t.api('POST', '/api/quotes', { company_id: c.company });
    const d = await t.api('GET', `/api/quotes/${id}`);
    await t.api('POST', `/api/quotes/${id}/status`, { version: d.quote.version, status: 'sent' });
    return id;
  };

  test('7: an unpublished agreement is never part of an order, in the document or in the tick box', async () => {
    const id = await send();
    const page = await owner.get(`/portal/quotes/${id}`);
    assert.doesNotMatch(page.visible, /Subscription Agreement/);
    assert.doesNotMatch((await owner.get(`/portal/documents/quote/${id}`)).text, /Subscription Agreement/);
    assert.doesNotMatch((await owner.get('/portal/documents')).visible, /Subscription Agreement/);
  });

  test('7: under the signed proposal the order says so; a published agreement is named and readable', async () => {
    await t.api('PATCH', '/api/settings', { contract_basis: 'proposal' });
    const first = await send();
    assert.match((await owner.get(`/portal/documents/quote/${first}`)).text, /order under the proposal that both parties signed/);
    await t.api('PATCH', '/api/settings', { contract_basis: 'agreement' });
    const { documents } = await t.api('GET', '/api/legal');
    await t.api('POST', `/api/legal/${documents[0].id}/publish`, {});
    const second = await send();
    const page = await owner.get(`/portal/quotes/${second}`);
    assert.match(page.visible, /and the JAKH Subscription Agreement \(version 1\) on behalf of Contract LLC/);
    assert.equal((await owner.get(`/portal/documents/agreement/${documents[0].id}`)).status, 200);
    assert.match((await owner.get(`/portal/documents/quote/${first}`)).text, /order under the proposal/, 'what was sent does not change');
  });

  test('10 and 18: a refused acceptance says why and keeps what was typed; a good one is emailed with the signed copy', async () => {
    const id = await send();
    for (const [form, reason] of [[{ name: 'C', agree: 'yes', title: 'Director' }, /Enter your full name/], [{ name: 'Cora Contract', title: 'Director' }, /Tick the box to accept the order/]]) {
      const page = await owner.post(`/portal/quotes/${id}/accept`, form);
      assert.equal(page.status, 400);
      assert.match(page.visible, /The order is not accepted yet/);
      assert.match(page.visible, reason);
      assert.match(page.text, /name="title"[^>]*value="Director"/);
    }
    const before = t.mail.length;
    const done = await owner.post(`/portal/quotes/${id}/accept`, { name: 'Cora Contract', title: 'Director', agree: 'yes' });
    assert.match((await owner.get(done.location)).visible, /The order is accepted/);
    await settle();
    const message = t.mail.slice(before).find(item => item.to === 'cora@example.com');
    assert.match(message.subject, /Your signed order/);
    assert.match(message.text, /Your signed copy is attached/);
    assert.equal(message.attachments.length, 1);
    await owner.post(`/portal/quotes/${id}/accept`, { name: 'Cora Contract', title: 'Director', agree: 'yes' });
    await settle();
    assert.equal(t.mail.filter(item => item.to === 'cora@example.com' && /signed order/.test(item.subject)).length, 1, 'pressing twice signs once');
  });

  test('8: the signed contract is shared with one customer and with nobody else', async () => {
    const content = Buffer.from('%PDF-1.7 the signed proposal, synthetic');
    const { upload } = await t.api('POST', '/api/library/uploads', { name: 'Signed proposal.pdf', type: 'application/pdf', size: content.length });
    await t.api('POST', '/api/library/uploads/part', { upload, index: 0, data: content.toString('base64') });
    const { id } = await t.api('POST', '/api/customer-documents', { company_id: c.company, kind: 'contract', title: 'Signed proposal', upload, email: true });
    await settle();
    assert.match(t.sentTo('cora@example.com').at(-1).subject, /New in your portal: Signed proposal/);
    assert.match((await owner.get('/portal/documents')).visible, /Signed proposal Signed contract · 4 January 2027/);
    const file = await owner.get(`/portal/shared/${id}`);
    assert.equal(file.text, content.toString());
    assert.match(file.headers.get('content-disposition'), /^attachment/);

    const other = await customer(t, { name: 'Other LLC' });
    const stranger = await t.signIn(await other.contact('Sam Stranger', 'sam@example.com'), 'sam@example.com');
    assert.equal((await stranger.get(`/portal/shared/${id}`)).status, 404);
    assert.equal((await t.client().get(`/portal/shared/${id}`)).status, 303);
    await t.api('DELETE', `/api/customer-documents/${id}`);
    assert.equal((await owner.get(`/portal/shared/${id}`)).status, 404);
  });
});

describe('the project, the hours and the monthly note', () => {
  let t;
  let c;
  let owner;
  let member;
  let stranger;
  before(async () => {
    t = await startPortal();
    c = await customer(t, { name: 'Project LLC', active: false });
    owner = await t.signIn(await c.contact('Pia Project', 'pia@example.com'), 'pia@example.com');
    member = await t.signIn(await c.contact('Max Member', 'max@example.com', { language: 'ar' }), 'max@example.com');
    const other = await customer(t, { name: 'Another LLC' });
    stranger = await t.signIn(await other.contact('Sue Stranger', 'sue@example.com'), 'sue@example.com');
  });
  after(() => t.crm.stop());

  test('14: go-live date, the six milestones with dates, and the acceptance of each', async () => {
    assert.match((await owner.get('/portal/project')).visible, /The dates are agreed at the kick-off/);
    await t.api('POST', `/api/customers/${c.subscription}/milestones/standard`, { kickoff: '2027-01-04' });
    let data = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.deepEqual(data.milestones.map(item => item.due_date), ['2027-01-17', '2027-01-24', '2027-01-31', '2027-02-21', '2027-02-28', '2027-03-28']);
    const page = (await owner.get('/portal/project')).visible;
    assert.match(page, /Planned go-live 28 February 2027/);
    assert.match(page, /M1\. Kick-off and design 17 January 2027 Planned/);
    const [first] = data.milestones;
    await t.api('PATCH', `/api/customers/milestones/${first.id}`, { version: first.version, status: 'ready' });
    await settle();
    assert.match(t.sentTo('pia@example.com').at(-1).text, /M1\. Kick-off and design is ready\. Please accept it in the portal, or write what is still missing, by 11 January 2027/);
    assert.match((await owner.get('/portal/')).visible, /M1\. Kick-off and design: ready for your acceptance Please answer by 11 January 2027/);

    assert.equal((await member.post(`/portal/project/${first.id}`, { answer: 'accept', agree: 'yes' })).status, 403);
    assert.equal((await stranger.post(`/portal/project/${first.id}`, { answer: 'accept', agree: 'yes' })).status, 404, "another customer's milestone does not exist for them");
    assert.equal((await owner.post(`/portal/project/${first.id}`, { answer: 'open' })).status, 400);
    await owner.post(`/portal/project/${first.id}`, { answer: 'open', points: 'The cost codes are missing.' });
    data = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.equal(data.milestones[0].status, 'in_progress');
    assert.match((await owner.get('/portal/support')).visible, /M1\. Kick-off and design: Something is still missing/);

    await t.api('PATCH', `/api/customers/milestones/${first.id}`, { version: data.milestones[0].version, status: 'ready' });
    assert.equal((await owner.post(`/portal/project/${first.id}`, { answer: 'accept' })).status, 400, 'the tick is needed');
    await owner.post(`/portal/project/${first.id}`, { answer: 'accept', agree: 'yes' });
    assert.match((await owner.get('/portal/project')).visible, /Accepted on 4 January 2027 by Pia Project/);
    await settle();
    assert.ok(t.sentTo(OWNER).some(item => /M1\. Kick-off and design accepted/.test(item.subject)));
    data = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.equal((await t.crm.request('PATCH', `/api/customers/milestones/${first.id}`, { version: data.milestones[0].version, status: 'planned' })).status, 400, 'what the customer accepted stays');
  });

  test('19: an admin changes the billing details; a TRN has 15 digits', async () => {
    assert.match((await owner.post('/portal/account/company', { address: 'Office 1, Dubai', trn: '123', phone: '' })).visible, /15 digits/);
    assert.match((await owner.post('/portal/account/company', { address: 'Office 1, Dubai', trn: '100-000-000-000-003', phone: '+971 4 000 0000' })).visible, /Saved/);
    const { company } = await t.api('GET', `/api/companies/${c.company}`);
    assert.deepEqual([company.address, company.trn], ['Office 1, Dubai', '100000000000003']);
    await settle();
    assert.match(t.sentTo(OWNER).at(-1).subject, /Company details changed: Project LLC/);
  });

  test('20: maintenance hours used and left, in half hours, and the monthly note with its figures', async () => {
    let data = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.equal(data.maintenance, null);
    assert.doesNotMatch((await owner.get('/portal/subscription')).visible, /Maintenance hours/);
    await t.api('PATCH', `/api/customers/${c.subscription}`, { version: data.subscription.version, amc_hours: 16 });
    assert.equal((await t.crm.request('POST', `/api/customers/${c.subscription}/hours`, { date: '2027-01-04', minutes: 45, description: 'x' })).status, 400);
    await t.api('POST', `/api/customers/${c.subscription}/hours`, { date: '2027-01-04', minutes: 90, description: 'New column on the certificate' });
    assert.match((await owner.get('/portal/subscription')).visible, /1\.5 of 16 hours used this year, 14\.5 left.*New column on the certificate 1\.5/);
    const { id } = await t.api('POST', `/api/customers/${c.subscription}/notes`, { month: '2027-01', availability: '99.9%', backups: '4 of 4 done', hosting_cost: 'AED 100', email: true });
    await settle();
    assert.match(t.sentTo('pia@example.com').at(-1).subject, /Service note, January 2027/);
    assert.match((await owner.get(`/portal/service-notes/${id}`)).visible, /Availability 99\.9% .*1\.5 used this month, 14\.5 left this year.*1 opened, 0 resolved/);
    assert.equal((await stranger.get(`/portal/service-notes/${id}`)).status, 404);
    data = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.equal(data.notes.length, 1);
  });

  test('29 and 30: guides are in the portal, and the users in use beside the users paid for', async () => {
    assert.equal((await t.crm.request('POST', '/api/announcements/guides', { title_en: 'x', url: 'javascript:alert(1)' })).status, 400);
    await t.api('POST', '/api/announcements/guides', { title_en: 'Your first project', title_ar: 'مشروعكم الأول', url: 'https://jakh.net/en/guides/' });
    assert.match((await owner.get('/portal/support')).text, /href="https:\/\/jakh\.net\/en\/guides\/"/);
    assert.match((await member.get('/portal/documents')).visible, /مشروعكم الأول/);
    await t.api('POST', `/api/customers/${c.subscription}/usage`, { date: '2027-01-04', active_users: 7 });
    assert.match((await owner.get('/portal/')).visible, /Users in use 7 of 10, counted 4 January 2027/);
  });
});

describe('renewal and leaving', () => {
  let t;
  let c;
  let owner;
  before(async () => {
    t = await startPortal();
    c = await customer(t, { name: 'Leaving LLC' });
    owner = await t.signIn(await c.contact('Lena Leaving', 'lena@example.com'), 'lena@example.com');
  });
  after(() => t.crm.stop());
  const at = async date => { t.clock.now = Date.parse(`${date}T06:00:00Z`); await t.crm.login(); return t.api('POST', '/api/automation/run', {}); };

  test('21: a new price is announced before the notice deadline and applies from the next term', async () => {
    let { subscription: sub } = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.equal(sub.term_end, '2027-12-31');
    await t.api('POST', `/api/customers/${c.subscription}/price`, { version: sub.version, price_cents: 5000 });
    await settle();
    const message = t.sentTo('lena@example.com').at(-1);
    assert.match(message.subject, /price from 1 January 2028/);
    assert.match(message.text, /AED\s50\.00 per user per month \(now AED\s44\.07\)[\s\S]*by 1 December 2027/);
    assert.match((await owner.get('/portal/subscription')).visible, /renews by itself after 31 December 2027, at AED 50\.00 per user per month\. .*tell us by 1 December 2027/);
    sub = (await t.api('GET', `/api/customers/${c.subscription}`)).subscription;
    assert.equal(sub.price_cents, 4407);
  });

  test('21: one warning 30 days before the last day to say no, and word of the renewal itself', async () => {
    assert.equal((await at('2027-10-31')).renewals_announced, 0);
    assert.equal((await at('2027-11-02')).renewals_announced, 1);
    assert.equal((await at('2027-11-03')).renewals_announced, 0, 'once per term');
    const message = t.sentTo('lena@example.com').findLast(item => /renews after/.test(item.subject));
    assert.match(message.text, /ends on 31 December 2027\. It then renews by itself for 12 months, for 10 users at AED\s50\.00/);
    assert.match(message.text, /by 1 December 2027/);
    const late = (await t.api('GET', `/api/customers/${c.subscription}`)).subscription;
    t.clock.now = Date.parse('2027-12-05T06:00:00Z');
    await t.crm.login();
    assert.equal((await t.crm.request('POST', `/api/customers/${c.subscription}/price`, { version: late.version, price_cents: 6000 })).status, 400, 'too late to tell them');
    assert.equal((await at('2028-01-01')).renewed, 1);
    const { subscription: sub } = await t.api('GET', `/api/customers/${c.subscription}`);
    assert.deepEqual([sub.term_end, sub.price_cents, sub.next_price_cents], ['2028-12-31', 5000, null]);
    assert.ok(t.sentTo('lena@example.com').some(item => /subscription is renewed/.test(item.subject)));
  });

  test('9 and 22: notice: what it means, one tick, one confirmation by email, shown from then on', async () => {
    owner = await t.signIn(t.user('lena@example.com').contact_id, 'lena@example.com');
    const path = `/portal/subscription/${c.subscription}/notice`;
    assert.match((await owner.get(path)).visible, /the subscription ends on 31 December 2028.*Within 30 days we hand you that backup/);
    const before = t.mail.length;
    assert.equal((await owner.post(path, {})).status, 400);
    await settle();
    assert.equal(t.mail.length, before);
    await owner.post(path, { confirm: 'yes', message: 'We close this branch.' });
    await owner.post(path, { confirm: 'yes' });
    await settle();
    const notices = t.sentTo('lena@example.com').filter(item => /We have your notice not to renew/.test(item.subject));
    assert.equal(notices.length, 1);
    assert.match(notices[0].text, /The subscription ends on 31 December 2028/);
    for (const page of ['/portal/', '/portal/subscription']) assert.match((await owner.get(page)).visible, /Notice not to renew was given on 1 January 2028 by Lena Leaving\. The subscription ends on 31 December 2028/);
    assert.doesNotMatch((await owner.get('/portal/subscription')).text, /subscription\/\d+\/notice/);
  });

  test('22: paused and ended are explained', async () => {
    let { subscription: sub } = await t.api('GET', `/api/customers/${c.subscription}`);
    await t.api('PATCH', `/api/customers/${c.subscription}`, { version: sub.version, status: 'paused' });
    assert.match((await owner.get('/portal/')).visible, /Your service is paused Your data is kept/);
    t.crm.db.prepare("UPDATE subscriptions SET status = 'cancelled', ended_at = '2028-01-01T00:00:00.000Z' WHERE id = ?").run(c.subscription);
    assert.match((await owner.get('/portal/')).visible, /Your subscription has ended It ended on 1 January 2028\. We hand you the final backup within 30 days/);
    assert.match((await owner.get('/portal/subscription')).visible, /Your subscription has ended/);
  });
});

describe('support, alerts and the small things', () => {
  let t;
  let c;
  let owner;
  let colleague;
  const refused = { on: false };
  before(async () => {
    t = await startPortal({ refuse: message => refused.on && message.from === 'alerts@example.com' });
    c = await customer(t, { name: 'Support LLC' });
    owner = await t.signIn(await c.contact('Sara Support', 'sara@example.com'), 'sara@example.com');
    colleague = await t.signIn(await c.contact('Kim Colleague', 'kim@example.com', { language: 'ar' }), 'kim@example.com');
  });
  after(() => t.crm.stop());
  const newest = () => t.crm.db.prepare('SELECT * FROM tickets ORDER BY id DESC LIMIT 1').get();

  test('10 and 11: a request is acknowledged to the customer; the alert comes from its own sender', async () => {
    const before = t.mail.length;
    await owner.post('/portal/support', { subject: 'Cannot print', category: 'problem', priority: 'urgent', body: 'Nothing happens.' });
    await settle();
    const sent = t.mail.slice(before);
    const alert = sent.find(item => item.to === OWNER);
    assert.equal(alert.from, 'alerts@example.com');
    assert.match(alert.subject, /^URGENT support/);
    const copy = sent.find(item => item.to === 'sara@example.com');
    assert.match(copy.subject, new RegExp(`We have your request ${newest().number}`));
    assert.equal(copy.from, undefined);
  });

  test('11: if the mail service refuses that sender, the alert still arrives from the usual one', async () => {
    refused.on = true;
    await owner.post('/portal/support', { subject: 'Second', category: 'question', priority: 'normal', body: 'Hello.' });
    await settle();
    refused.on = false;
    const alert = t.sentTo(OWNER).at(-1);
    assert.match(alert.subject, /Second/);
    assert.equal(alert.from, undefined);
  });

  test('10 and 23: answers and the end of a request reach everyone who follows it, each with their own link', async () => {
    const ticket = newest();
    await colleague.post(`/portal/support/${ticket.id}`, { body: 'Same here.' });
    await settle();
    let before = t.mail.length;
    await t.api('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Fixed now.' });
    await settle();
    const answers = t.mail.slice(before);
    assert.deepEqual(answers.map(item => item.to).sort(), ['kim@example.com', 'sara@example.com']);
    assert.notEqual(t.linkIn(answers[0]), t.linkIn(answers[1]));
    assert.match(answers.find(item => item.to === 'kim@example.com').text, /مرحباً Kim/);
    before = t.mail.length;
    await t.api('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Only for us.', internal: true });
    await settle();
    assert.equal(t.mail.length, before, 'an internal note is not sent');
    await t.api('PATCH', `/api/tickets/${ticket.id}`, { version: newest().version, status: 'resolved' });
    await settle();
    assert.equal(t.mail.slice(before).filter(item => /Resolved|تم حل/.test(item.subject)).length, 2);
    before = t.mail.length;
    await t.api('PATCH', `/api/tickets/${ticket.id}`, { version: newest().version, status: 'closed' });
    await settle();
    assert.equal(t.mail.length, before, 'closing what was resolved needs no second email');
  });

  test('10: an emailed request is acknowledged too', async () => {
    setSetting(t.crm.db, 'inbound_key_sha256', sha256('k'.repeat(43)));
    await t.api('PATCH', '/api/settings', { inbound_address: 'support@example.com' });
    const response = await fetch(`${t.crm.base}/jakh-inbound/brevo`, { method: 'POST', headers: { Authorization: `Bearer ${'k'.repeat(43)}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: [{ MessageId: '<one@example.com>', Subject: 'By email', From: { Address: 'sara@example.com', Name: 'Sara' }, To: [{ Address: 'support@example.com' }], RawTextBody: 'Please help.' }] }) });
    assert.equal(response.status, 200);
    await settle();
    assert.equal(newest().subject, 'By email');
    assert.match(t.sentTo('sara@example.com').at(-1).subject, new RegExp(newest().number));
  });

  test('12: support hours, answer times and the urgent phone are on the page, once JAKH has set them', async () => {
    let page = (await owner.get('/portal/support')).visible;
    assert.match(page, /When and how we help Support hours Monday to Friday/);
    assert.match(page, /Urgent: first answer within 2 support hours/);
    assert.doesNotMatch(page, /also call/);
    await t.api('PATCH', '/api/settings', { support_phone: '+971 50 000 0000' });
    page = await owner.get('/portal/support');
    assert.match(page.visible, /For an urgent request, also call \+971 50 000 0000/);
    assert.match(page.text, /href="tel:\+971500000000"/);
    assert.match((await colleague.get('/portal/support')).visible, /ساعات الدعم/);
  });

  test('13: an iPhone photo is taken; a refused file keeps the message, topic and priority', async () => {
    const heic = Buffer.concat([Buffer.from([0, 0, 0, 24]), Buffer.from('ftypheic'), Buffer.alloc(40)]).toString('base64');
    const sent = await owner.post('/portal/support', { subject: 'Photo', category: 'problem', priority: 'high', body: 'See the photo.', files_json: JSON.stringify([{ name: 'IMG_1.HEIC', type: '', data: heic }]) });
    assert.equal(sent.status, 303);
    assert.match((await owner.get(`/portal/support/${newest().id}`)).visible, /IMG_1\.HEIC/);
    const four = JSON.stringify(Array.from({ length: 4 }, (_, index) => ({ name: `${index}.txt`, type: 'text/plain', data: 'YQ==' })));
    const page = await owner.post('/portal/support', { subject: 'Four files', category: 'request', priority: 'high', body: 'Kept text', files_json: four });
    assert.equal(page.status, 400);
    assert.match(page.visible, /at most 3 files/);
    assert.match(page.text, /value="Four files"/);
    assert.match(page.text, /<option value="request" selected>/);
    assert.match(page.text, /<option value="high" selected>/);
    assert.match(page.text, /Kept text<\/textarea>/);
  });

  test('16: in Arabic the whole page is Arabic: the request, its status lines, the statement', async () => {
    await owner.post(`/portal/subscription/${c.subscription}/request`, { kind: 'add_users', users: '15', from: '2027-02-01', message: 'ok' });
    const ticket = newest();
    await t.api('PATCH', `/api/tickets/${ticket.id}`, { version: ticket.version, status: 'open' });
    const page = (await colleague.get(`/portal/support/${ticket.id}`)).visible;
    assert.match(page, /إضافة مستخدمين: 15/);
    assert.match(page, /الحالة: /);
    assert.doesNotMatch(page, /Add users|Status:|Users in total/);
    assert.match((await colleague.get(`/portal/documents/statement/${c.company}`)).text, /dir="rtl"/);
    assert.match((await owner.get(`/portal/documents/statement/${c.company}`)).text, /dir="ltr"/);
  });

  test('16: both languages have every sentence', () => {
    const keys = (value, path = '') => Object.entries(value).flatMap(([key, item]) => (item && typeof item === 'object' && !Array.isArray(item) ? keys(item, `${path}${key}.`) : [`${path}${key}:${typeof item}`])).sort();
    assert.deepEqual(keys(WORDS.ar), keys(WORDS.en));
  });

  test('17: times are UAE times and say so', async () => {
    const ticket = newest();
    const page = (await owner.get(`/portal/support/${ticket.id}`)).visible;
    assert.match(page, /4 Jan 2027, 11:30/);
    assert.match(page, /Times are UAE time/);
  });

  test('18: a request for users needs a number that makes sense; a wrong address is explained', async () => {
    const count = () => t.crm.db.prepare('SELECT count(*) AS n FROM tickets').get().n;
    const before = count();
    for (const [form, text] of [[{ kind: 'add_users', users: '' }, /more than the 10 users/], [{ kind: 'add_users', users: '10' }, /more than the 10 users/], [{ kind: 'reduce_users', users: '500' }, /from 1 to 9/], [{ kind: 'add_users', users: '12', from: 'soon' }, /Check the date/]]) {
      const page = await owner.post(`/portal/subscription/${c.subscription}/request`, form);
      assert.equal(page.status, 400);
      assert.match(page.visible, text);
    }
    assert.equal(count(), before);
    const page = await owner.post('/portal/team', { name: 'New Person', email: 'not-an-address', role: 'member' });
    assert.match(page.visible, /It should look like name@company\.com/);
    assert.match(page.text, /value="New Person"/);
    assert.match(page.visible, /Your colleague's full name/);
  });

  test('27: failures are pages in the customer’s words', async () => {
    const old = await owner.call('POST', '/portal/support', { csrf: 'old', subject: 'a', body: 'b' });
    assert.equal(old.status, 403);
    assert.match(old.visible, /open for too long, so nothing was saved/);
    for (let index = 0; index < 3; index += 1) await t.client().call('POST', '/portal/sign-in', { email: 'kim@example.com' });
    const fourth = await t.client().call('POST', '/portal/sign-in', { email: 'kim@example.com' });
    assert.equal(fourth.status, 429);
    assert.match(fourth.visible, /asked for several links/);
    const unknown = await (async () => { let page; for (let index = 0; index < 4; index += 1) page = await t.client().call('POST', '/portal/sign-in', { email: 'nobody@example.com' }); return page; })();
    assert.equal(unknown.visible, fourth.visible, 'and it does not tell who has access');
  });

  test('27: a page opened while signed out comes back after signing in, and never leads elsewhere', async () => {
    const guest = t.client();
    const first = await guest.get('/portal/support?status=open');
    assert.equal(first.location, `/portal/?next=${encodeURIComponent('/portal/support?status=open')}`);
    assert.match((await guest.get(first.location)).text, /name="next" value="\/portal\/support\?status=open"/);
    await guest.call('POST', '/portal/sign-in', { email: 'sara@example.com', next: '/portal/support?status=open' });
    await settle();
    assert.equal((await guest.call('POST', '/portal/auth', { t: t.linkIn(t.sentTo('sara@example.com').at(-1)) })).location, '/portal/support?status=open');
    for (const next of ['https://evil.example/', '//evil.example', '/portal//evil.example', '/portal/../api', '/portal/auth?t=x', '/portal/sign-out', 'javascript:alert(1)']) {
      assert.equal((await guest.get(`/portal/lang/en?next=${encodeURIComponent(next)}`)).location, '/portal/', next);
    }
  });

  test('28, 33 and 34: privacy link, skip link, named menu, no empty headings, kind empty and missing pages', async () => {
    for (const path of ['/portal/', '/portal/subscription', '/portal/quotes', '/portal/invoices', '/portal/documents', '/portal/support', '/portal/team', '/portal/account']) {
      const { text } = await owner.get(path);
      assert.match(text, /href="https:\/\/jakh\.net\/en\/privacy\/"/, path);
      assert.match(text, /<a class="skip" href="#content">/, path);
      assert.match(text, /<nav class="nav" aria-label="/, path);
      assert.doesNotMatch(text, /<th[^>]*>\s*<\/th>/, path);
      assert.doesNotMatch(text, /undefined|\[object|NaN/, path);
      const levels = [...text.matchAll(/<h([1-4])/g)].map(match => Number(match[1]));
      assert.equal(levels[0], 1, path);
      levels.slice(1).forEach((level, index) => assert.ok(level <= levels[index] + 1, `${path}: heading levels do not jump`));
      const arabic = (await colleague.get(path)).text;
      assert.match(arabic, /dir="rtl"/);
      assert.match(arabic, /jakh\.net\/ar\/privacy/);
      assert.doesNotMatch(arabic, /undefined|\[object|NaN/, path);
    }
    assert.match((await owner.get('/portal/quotes')).visible, /No quotations yet\. When JAKH sends you one/);
    const missing = await owner.get('/portal/invoices/99999');
    assert.equal(missing.status, 404);
    assert.match(missing.visible, /We cannot find this page The link may be old/);
  });

  test('34: switching the language stays on the page', async () => {
    const page = await owner.get('/portal/support?q=photo');
    const href = /class="lang"[^>]*href="([^"]+)"/.exec(page.text)[1];
    assert.equal((await owner.get(href)).location, '/portal/support?q=photo');
    await owner.get('/portal/lang/en');
  });

  test('31: requests are found by number or subject, and by what is open', async () => {
    const all = (await owner.get('/portal/support')).visible;
    assert.match(all, /Cannot print/);
    const found = await owner.get('/portal/support?q=photo');
    assert.match(found.visible, /Photo/);
    assert.doesNotMatch(found.visible, /Cannot print/);
    assert.match((await owner.get('/portal/support?q=%3Cscript%3E')).visible, /Nothing matches/);
    assert.doesNotMatch((await owner.get('/portal/support?q=%3Cscript%3E')).text, /value="<script>/);
    assert.doesNotMatch((await owner.get('/portal/support?status=open')).visible, /Second/, 'the closed one is left out');
  });
});

describe('the portal’s files', async () => {
  const { readFileSync } = await import('node:fs');
  const read = name => readFileSync(new URL(`../public/portal/${name}`, import.meta.url), 'utf8');
  test('13: a file too many, too large or unreadable is refused with a message, and Send waits for the rest', () => {
    const script = read('portal.js');
    assert.match(script, /files\.length > MAX_FILES\) return refuse/);
    assert.match(script, /file\.size > MAX_BYTES\)\) return refuse/);
    assert.match(script, /button\.disabled = on/);
    assert.doesNotMatch(script, /\.slice\(0, 3\)/);
  });
  test('15: on a phone every page of the menu shows and tables become cards', () => {
    const phone = read('portal.css').split('@media (max-width: 600px)')[1];
    assert.match(phone, /\.nav \{[^}]*flex-wrap: wrap/);
    assert.match(phone, /content: attr\(data-label\)/);
  });
});
