// A customer's price when its users change: the website promises the cheaper pack total at every size
// (website/scripts/commercial-offer.mjs), so a customer on the packs moves with them, up and down.
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { userTerms } from '../server/lifecycle.mjs';
import { PACK_RATES, packTerms } from '../public/pricing.js';
import { startCrm } from './helpers.mjs';

const BORDERS = [1, 9, 10, 11, 20, 21, 24, 25, 26, 79, 80, 99, 100, 101, 187, 188, 249, 250];

describe('the price after a change of users', () => {
  test('from every pack border to every other one, up and down, the total is the website\'s', async () => {
    const site = await import(new URL('../../website/scripts/commercial-offer.mjs', import.meta.url).href);
    for (const currency of Object.keys(PACK_RATES)) for (const from of BORDERS) for (let to = 1; to <= 250; to++) {
      const old = packTerms(from, currency);
      const next = userTerms({ users: old.users, price_cents: old.price_cents, currency }, to);
      assert.ok(next.users >= to, `${from} → ${to} ${currency}: everyone is covered`);
      const dollars = Math.min(...site.USER_PACKS.map(pack => pack.price === null ? to * pack.rate : Math.max(to, pack.users) * pack.rate));
      assert.ok(Math.abs(next.users * next.price_cents - dollars * 100 * PACK_RATES[currency]) <= next.users / 2, `${from} → ${to} ${currency}: ${next.users * next.price_cents}`);
    }
  });

  test('the reported case, above 250, and prices agreed with the customer', () => {
    const ten = { users: 10, price_cents: 1200, currency: 'USD' };
    const total = terms => terms.users * terms.price_cents;
    assert.equal(total(userTerms(ten, 25)), 25000, '$250, not $300');
    assert.equal(total(userTerms({ users: 10, price_cents: 4407, currency: 'AED' }, 25)) * 12, 1101900, 'AED 11,019 a year');
    assert.equal(userTerms(ten, 22).users, 25, '22 users cost less as 25');
    assert.throws(() => userTerms(ten, 251), /priced on request/);
    assert.deepEqual(userTerms(ten, 300, 500), { users: 300, price_cents: 500 }, 'an agreed price is taken as given');
    assert.deepEqual(userTerms({ users: 10, price_cents: 700, currency: 'USD' }, 25), { users: 25, price_cents: 700 });
    assert.deepEqual(userTerms({ users: 10, price_cents: 1200, currency: 'EUR' }, 25), { users: 25, price_cents: 1200 });
  });
});

describe('a change of users inside an invoiced month', () => {
  let crm;
  before(async () => { crm = await startCrm({ now: () => Date.parse('2026-11-01T08:00:00Z') }); await crm.login(); });
  after(() => crm.stop());

  const customer = async (users, price_cents, currency = 'USD') => {
    const deal = (await crm.request('POST', '/api/deals', { company: { name: `Change ${users} ${price_cents} ${Math.random()}` }, title: 'Change', stage: 'proposal', source: 'referral', users, currency, price_cents })).data.id;
    const { version } = (await crm.request('GET', `/api/deals/${deal}`)).data.deal;
    const id = (await crm.request('POST', `/api/deals/${deal}/won`, { version, users })).data.subscriptionId;
    crm.db.prepare("UPDATE subscriptions SET status = 'active', start_date = '2026-11-01', billing_cycle = 'monthly' WHERE id = ?").run(id);
    const invoice = (await crm.request('POST', `/api/customers/${id}/invoice`, {})).data.id;
    const draft = (await crm.request('GET', `/api/invoices/${invoice}`)).data.invoice;
    assert.equal((await crm.request('POST', `/api/invoices/${invoice}/issue`, { version: draft.version })).status, 200);
    return id;
  };
  const read = async id => (await crm.request('GET', `/api/customers/${id}`)).data.subscription;
  const change = async (id, users, effective_date, extra = {}) => {
    const result = await crm.request('POST', `/api/customers/${id}/users`, { version: (await read(id)).version, users, effective_date, ...extra });
    if (result.status !== 200) return { status: result.status };
    const lines = result.data.invoiceId ? (await crm.request('GET', `/api/invoices/${result.data.invoiceId}`)).data.lines : [];
    return { status: 200, ...result.data, billed: lines.reduce((sum, line) => sum + line.quantity * line.unit_cents, 0) };
  };
  const monthly = async id => { const s = await read(id); return s.users * s.price_cents; };

  test('growing across each border bills only the difference, for the days that are left', async () => {
    for (const [from, rate, to, total] of [[10, 1200, 25, 25000], [20, 1200, 21, 25000], [25, 1000, 26, 26000], [79, 1000, 80, 80000], [100, 800, 188, 150000], [187, 800, 250, 150000]]) {
      for (const [day, left] of [['2026-11-01', 30], ['2026-11-16', 15], ['2026-11-30', 1]]) {
        const id = await customer(from, rate);
        const result = await change(id, to, day);
        assert.equal(await monthly(id), total, `${from} → ${to}`);
        assert.ok(Math.abs(result.billed - (total - from * rate) * left / 30) <= 100, `${from} → ${to} from ${day}: ${result.billed}`);
      }
    }
  });

  test('shrinking bills nothing and credits nothing; growing back within the paid period is not billed twice', async () => {
    for (const [from, rate, to, total] of [[25, 1000, 20, 24000], [25, 1000, 10, 12000], [100, 800, 79, 79000], [250, 600, 187, 149600], [250, 600, 100, 80000]]) {
      const id = await customer(from, rate);
      assert.equal((await change(id, to, '2026-11-10')).invoiceId, null);
      assert.equal(await monthly(id), total, `${from} → ${to}`);
      assert.equal((await change(id, from, '2026-11-20')).invoiceId, null, `${to} → ${from} was paid for already`);
      assert.equal(await monthly(id), from * rate);
    }
  });

  test('a later date bills nothing now, and the next invoice has the new total', async () => {
    const id = await customer(10, 1200);
    assert.equal((await change(id, 25, '2026-12-01')).invoiceId, null);
    const next = (await crm.request('POST', `/api/customers/${id}/invoice`, {})).data.id;
    const { invoice, lines } = (await crm.request('GET', `/api/invoices/${next}`)).data;
    assert.equal(invoice.period_start, '2026-12-01');
    assert.equal(lines[0].quantity * lines[0].unit_cents, 25000);
  });

  test('a size already paid for is not a change, above 250 needs a price, an agreed price stays', async () => {
    const team = await customer(25, 1000);
    assert.equal((await change(team, 22, '2026-11-10')).status, 400);
    assert.equal((await change(team, 260, '2026-11-10')).status, 400);
    assert.equal((await change(team, 260, '2026-11-10', { price_cents: 550 })).status, 200);
    assert.equal(await monthly(team), 260 * 550);
    const agreed = await customer(10, 700);
    assert.equal((await change(agreed, 25, '2026-11-16')).billed, 15 * 350);
    assert.equal(await monthly(agreed), 25 * 700);
  });
});
