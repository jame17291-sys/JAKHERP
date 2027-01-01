// User packs (owner decision, 15 November 2026): OPS prices new deals, quotations and customers
// exactly as the website does (website/scripts/commercial-offer.mjs). Saved prices never change.
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { after, before, describe, test } from 'node:test';
import { setSetting } from '../server/db.mjs';
import * as ops from '../public/pricing.js';
import { startCrm, submission } from './helpers.mjs';

const WEBSITE = new URL('../../website/scripts/commercial-offer.mjs', import.meta.url);
const website = () => {
  assert.ok(existsSync(WEBSITE), 'website/scripts/commercial-offer.mjs must sit beside crm/: OPS prices are checked against it');
  return import(WEBSITE.href);
};

describe('OPS and the website price the same user packs', () => {
  test('the pack table and the list rate are the website\'s', async () => {
    const site = await website();
    assert.deepEqual(ops.USER_PACKS, site.USER_PACKS);
    assert.equal(ops.PACK_MAX_USERS, site.PACK_MAX_USERS);
    assert.equal(ops.LIST_RATE_USD, site.SOFTWARE_PRICE_USD);
    assert.equal(Math.min(...ops.USER_PACKS.map(pack => pack.rate)), site.LOWEST_PACK_RATE_USD);
  });

  test('every number of users gets the same pack, total and per-user figure', async () => {
    const site = await website();
    for (let users = -2; users <= 400; users += 1) assert.deepEqual(ops.packQuote(users), site.packQuote(users), `${users} users`);
    for (const odd of [1.5, Number.NaN, '10', null, undefined, Infinity, 2 ** 53]) assert.deepEqual(ops.packQuote(odd), site.packQuote(odd), String(odd));
    for (let users = 1; users <= 400; users += 1) {
      const terms = ops.packTerms(users);
      assert.equal(terms && !terms.contact ? terms.monthly_cents / 100 : null, site.monthlySoftwareEstimate(users), `${users} users a month`);
    }
  });

  test('as OPS records it, users × price per user is exactly the website\'s total', () => {
    for (let users = 1; users <= ops.PACK_MAX_USERS; users += 1) {
      const quote = ops.packQuote(users);
      const terms = ops.packTerms(users);
      assert.ok(terms && !terms.contact, `${users} users`);
      assert.equal(terms.users * terms.price_cents, quote.total * 100, `${users} users`);
      assert.equal(terms.monthly_cents, quote.total * 100);
      assert.ok(terms.users >= users);
      assert.equal(terms.price_cents, quote.pack.rate * 100);
      assert.equal(ops.packOf(terms.users, terms.price_cents, 'USD'), quote.pack, 'the recorded users are the same pack again');
    }
    const shape = users => { const terms = ops.packTerms(users); return [terms.pack.id, terms.users, terms.price_cents, terms.monthly_cents]; };
    assert.deepEqual(shape(1), ['starter', 1, 1200, 1200]);
    assert.deepEqual(shape(10), ['starter', 10, 1200, 12000]);
    assert.deepEqual(shape(20), ['starter', 20, 1200, 24000]);
    assert.deepEqual(shape(22), ['team', 25, 1000, 25000], '22 users cost less as the 25-user Team pack');
    assert.deepEqual(shape(40), ['team', 40, 1000, 40000]);
    assert.deepEqual(shape(80), ['company', 100, 800, 80000], 'a tie goes to the bigger pack');
    assert.deepEqual(shape(120), ['company', 120, 800, 96000]);
    assert.deepEqual(shape(187), ['company', 187, 800, 149600]);
    assert.deepEqual(shape(188), ['group', 250, 600, 150000]);
    assert.deepEqual(shape(250), ['group', 250, 600, 150000]);
    assert.deepEqual(ops.packTerms(251), { contact: true }, 'more than 250 users: priced on request');
    assert.equal(ops.packTerms(0), null);
    assert.equal(ops.packOf(20, 1000, 'USD'), null, 'the old flat $10 for 20 users is not a pack');
    assert.equal(ops.packOf(25, 1000, 'AED'), null, 'packs are in US dollars');
    assert.equal(ops.packName(ops.USER_PACKS[1]), 'Team pack');
    assert.equal(ops.packName(ops.USER_PACKS[1], 'ar'), 'باقة الفريق');
  });

  test('the browser loads the same module, versioned like the other assets', async () => {
    const crm = await startCrm();
    try {
      const app = await (await fetch(`${crm.base}/app.js`)).text();
      assert.match(app, /from '\.\/pricing\.js\?v=[A-Za-z0-9_-]{10}'/);
      const served = await fetch(`${crm.base}/pricing.js`);
      assert.equal(served.status, 200);
      assert.equal(await served.text(), readFileSync(new URL('../public/pricing.js', import.meta.url), 'utf8'));
    } finally {
      await crm.stop();
    }
  });
});

describe('new records start from the pack; saved prices stay', () => {
  let crm;
  const mail = [];
  before(async () => {
    crm = await startCrm({ mailer: async message => { mail.push(message); return true; } });
    await crm.login();
    // A database from before the packs keeps its saved flat default; it no longer prices anything.
    setSetting(crm.db, 'default_price_cents', '1000');
  });
  after(() => crm.stop());

  const deal = async body => crm.request('POST', '/api/deals', { stage: 'qualified', source: 'referral', ...body });
  const dealRecord = async id => (await crm.request('GET', `/api/deals/${id}`)).data.deal;

  test('deals: the pack for their users, the list rate without users, and a manual price above 250', async () => {
    const team = await deal({ company: { name: 'Pack Team LLC' }, title: 'Twenty-two users', users: 22 });
    assert.equal(team.status, 200, JSON.stringify(team.data));
    let row = await dealRecord(team.data.id);
    assert.deepEqual([row.users, row.price_cents, row.currency, row.monthly_cents], [25, 1000, 'USD', 25000], 'the 25-user Team pack, $250 a month');

    row = await dealRecord((await deal({ company: { name: 'Pack Unknown LLC' }, title: 'Users not known yet' })).data.id);
    assert.deepEqual([row.users, row.price_cents], [null, 1200], 'without users: the list rate');

    const large = await deal({ company: { name: 'Pack Large LLC' }, title: 'Three hundred users', users: 300 });
    assert.equal(large.status, 400);
    assert.equal(large.data.field, 'price_cents');
    assert.match(large.data.message, /priced on request/);
    row = await dealRecord((await deal({ company: { name: 'Pack Large LLC' }, title: 'Three hundred users', users: 300, price_cents: 550 })).data.id);
    assert.deepEqual([row.users, row.price_cents], [300, 550], 'the agreed price is entered by hand');

    row = await dealRecord((await deal({ company: { name: 'Pack Negotiated LLC' }, title: 'Negotiated', users: 22, price_cents: 900 })).data.id);
    assert.deepEqual([row.users, row.price_cents], [22, 900], 'a given price and users are kept as they are');

    row = await dealRecord((await deal({ company: { name: 'Pack Dirham LLC' }, title: 'In dirhams', users: 10, currency: 'AED' })).data.id);
    assert.deepEqual([row.users, row.price_cents, row.currency], [10, 4407, 'AED'], 'the same pack in dirhams, at 3.6725 to the dollar');
    assert.equal(ops.packOf(25, 3673, 'AED'), ops.USER_PACKS[1], 'and it is still recognised as that pack');
  });

  test('a converted enquiry and a new customer take the pack too', async () => {
    const received = await crm.intake(submission({ name: 'Pack Visitor', email: 'pack.visitor@example.com', company: 'Pack Enquiry LLC' }));
    assert.equal(received.status, 200);
    const listed = (await crm.request('GET', '/api/enquiries')).data.enquiries.find(item => item.email === 'pack.visitor@example.com');
    const enquiry = (await crm.request('GET', `/api/enquiries/${listed.id}`)).data.enquiry;
    const over = await crm.request('POST', `/api/enquiries/${enquiry.id}/convert`, { version: enquiry.version, company: { name: 'Pack Enquiry LLC' }, contact: {}, deal: { users: 400 } });
    assert.equal(over.data.field, 'deal_price_cents');
    const converted = await crm.request('POST', `/api/enquiries/${enquiry.id}/convert`, { version: enquiry.version, company: { name: 'Pack Enquiry LLC' }, contact: {}, deal: { users: 80 } });
    assert.equal(converted.status, 200, JSON.stringify(converted.data));
    const row = await dealRecord(converted.data.dealId);
    assert.deepEqual([row.users, row.price_cents, row.monthly_cents], [100, 800, 80000], '80 users: the Company pack of 100 at $8');

    const company = (await crm.request('POST', '/api/companies', { name: 'Pack Customer LLC' })).data.id;
    const created = await crm.request('POST', '/api/customers', { company_id: company, users: 30 });
    assert.equal(created.status, 200, JSON.stringify(created.data));
    const sub = (await crm.request('GET', `/api/customers/${created.data.id}`)).data.subscription;
    assert.deepEqual([sub.users, sub.price_cents, sub.monthly_cents], [30, 1000, 30000]);
  });

  test('quotations name the pack in English and Arabic; a negotiated line is not called a pack', async () => {
    const company = (await crm.request('POST', '/api/companies', { name: 'Pack Quote LLC' })).data.id;
    let quote = (await crm.request('GET', `/api/quotes/${(await crm.request('POST', '/api/quotes', { company_id: company })).data.id}`)).data;
    assert.deepEqual([quote.lines[0].quantity, quote.lines[0].unit_cents, quote.lines[0].description],
      [1, 1200, 'Starter pack: JAKH ERP subscription, all apps (per user, per month)'], 'without a deal: one user at the Starter rate');

    const id = (await deal({ company_id: company, title: 'Pack quote deal', users: 100 })).data.id;
    quote = (await crm.request('GET', `/api/quotes/${(await crm.request('POST', '/api/quotes', { deal_id: id, language: 'ar' })).data.id}`)).data;
    assert.deepEqual([quote.lines[0].quantity, quote.lines[0].unit_cents, quote.lines[0].description],
      [100, 800, 'باقة الشركة: اشتراك JAKH ERP، جميع التطبيقات (لكل مستخدم شهرياً)']);
    assert.equal(quote.totals.monthly_cents, 80000);

    const negotiated = (await deal({ company_id: company, title: 'Negotiated quote', users: 30, price_cents: 950 })).data.id;
    quote = (await crm.request('GET', `/api/quotes/${(await crm.request('POST', '/api/quotes', { deal_id: negotiated })).data.id}`)).data;
    assert.equal(quote.lines[0].description, 'JAKH ERP subscription, all apps (per user, per month)');
  });

  test('invoices and the portal name the pack; a subscription at the old flat price keeps it, unnamed', async () => {
    const company = (await crm.request('POST', '/api/companies', { name: 'Pack Portal LLC' })).data.id;
    const contact = (await crm.request('POST', '/api/contacts', { company_id: company, name: 'Pack Person', email: 'pack.person@example.com', language: 'ar' })).data.id;
    const pack = (await crm.request('POST', '/api/customers', { company_id: company, users: 30, start_date: '2026-12-01' })).data.id;
    const drafted = (await crm.request('POST', `/api/customers/${pack}/invoice`, {})).data.id;
    let line = (await crm.request('GET', `/api/invoices/${drafted}`)).data.lines[0];
    assert.match(line.description, /^باقة الفريق: اشتراك JAKH ERP، جميع التطبيقات: /);
    assert.deepEqual([line.quantity, line.unit_cents], [30, 1000]);

    const older = (await crm.request('POST', '/api/companies', { name: 'Flat Price Customer LLC' })).data.id;
    const flat = (await crm.request('POST', '/api/customers', { company_id: older, users: 20, price_cents: 1000, start_date: '2026-12-01' })).data.id;
    line = (await crm.request('GET', `/api/invoices/${(await crm.request('POST', `/api/customers/${flat}/invoice`, {})).data.id}`)).data.lines[0];
    assert.match(line.description, /^JAKH ERP subscription, all apps: /, 'the flat $10 is not presented as a pack');
    assert.deepEqual([line.quantity, line.unit_cents], [20, 1000]);
    const kept = (await crm.request('GET', `/api/customers/${flat}`)).data.subscription;
    assert.deepEqual([kept.users, kept.price_cents], [20, 1000]);
    assert.equal(crm.db.prepare("SELECT value FROM settings WHERE key = 'default_price_cents'").get().value, '1000', 'the old setting is left as it was');

    assert.equal((await crm.request('POST', `/api/contacts/${contact}/portal`, { action: 'invite' })).status, 200);
    const token = /\/portal\/auth\?t=([A-Za-z0-9_-]+)/.exec(mail.at(-1).text)[1];
    const signed = await fetch(`${crm.base}/portal/auth`, { method: 'POST', redirect: 'manual', body: new URLSearchParams({ t: token }),
      headers: { Origin: crm.base, 'Content-Type': 'application/x-www-form-urlencoded' } });
    const cookie = signed.headers.get('set-cookie').split(';')[0];
    const page = async lang => (await fetch(`${crm.base}/portal/subscription`, { headers: { Cookie: `${cookie}; jakh_portal_lang=${lang}` } })).text();
    assert.match(await page('en'), /<dt>Price<\/dt><dd>Team pack · <span dir="ltr" class="nowrap">USD\s10\.00<\/span> per user<\/dd>/);
    assert.match(await page('ar'), /<dt>السعر<\/dt><dd>باقة الفريق · <span dir="ltr" class="nowrap">USD\s10\.00<\/span> لكل مستخدم<\/dd>/);
  });
});
