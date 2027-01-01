import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { tenantName } from '../server/lifecycle.mjs';
import { startCrm } from './helpers.mjs';

describe('running a customer: activation, renewal, users, checklists', () => {
  let crm;
  let subId;
  before(async () => {
    crm = await startCrm();
    await crm.login();
    const deal = (await crm.request('POST', '/api/deals', { company: { name: 'Lifecycle Contracting LLC', emirate: 'dubai' }, title: 'Lifecycle', stage: 'proposal', source: 'referral', users: 20 })).data.id;
    const quote = (await crm.request('POST', '/api/quotes', { deal_id: deal })).data.id;
    let q = (await crm.request('GET', `/api/quotes/${quote}`)).data.quote;
    q = (await crm.request('PATCH', `/api/quotes/${quote}`, { version: q.version, term_months: 24 })).data.quote;
    q = (await crm.request('POST', `/api/quotes/${quote}/status`, { version: q.version, status: 'sent' })).data.quote;
    await crm.request('POST', `/api/quotes/${quote}/status`, { version: q.version, status: 'accepted' });
    const d = (await crm.request('GET', `/api/deals/${deal}`)).data.deal;
    subId = (await crm.request('POST', `/api/deals/${deal}/won`, { version: d.version, users: 20, quote_id: quote })).data.subscriptionId;
  });
  after(() => crm.stop());

  const sub = async () => (await crm.request('GET', `/api/customers/${subId}`)).data;

  test('a deal won from a quotation keeps it and its term; activation starts the term', async () => {
    let c = await sub();
    assert.equal(c.subscription.term_months, 24);
    assert.equal(c.lifecycle.checks.order, true, 'the accepted quotation counts');
    assert.equal(c.lifecycle.checks.payment, false);
    assert.equal(c.lifecycle.tasks.onboarding.find(item => item.key === 'order_signed').done, true);
    const first = (await crm.request('POST', '/api/invoices', { company_id: c.subscription.company_id, subscription_id: subId, description: 'Implementation kickoff', amount_cents: 10000, currency: 'USD' })).data.id;
    const draft = (await crm.request('GET', `/api/invoices/${first}`)).data.invoice;
    assert.equal((await crm.request('POST', `/api/invoices/${first}/issue`, { version: draft.version })).status, 200);
    assert.equal((await crm.request('POST', '/api/payments', { company_id: c.subscription.company_id, amount_cents: draft.amount_cents, currency: 'USD', allocations: [{invoice_id: first, amount_cents: draft.amount_cents}] })).status, 200);
    const active = await crm.request('POST', `/api/customers/${subId}/activate`, { version: c.subscription.version, start_date: '2026-11-01', term_months: 24 });
    assert.equal(active.status, 200, JSON.stringify(active.data));
    c = await sub();
    assert.equal(c.subscription.status, 'active');
    assert.equal(c.subscription.term_end, '2028-10-31');
    assert.equal(c.lifecycle.notice_deadline, '2028-10-01');
  });

  test('renewal, notice of non-renewal and withdrawing it', async () => {
    let c = await sub();
    const renewed = await crm.request('POST', `/api/customers/${subId}/renew`, { version: c.subscription.version });
    assert.equal(renewed.data.term_end, '2030-10-31');
    c = await sub();
    await crm.request('POST', `/api/customers/${subId}/renewal`, { version: c.subscription.version, give_notice: true });
    c = await sub();
    assert.equal(c.subscription.auto_renew, 0);
    assert.equal((await crm.request('POST', `/api/customers/${subId}/renew`, { version: c.subscription.version })).status, 400, 'no renewal after notice');
    assert.equal(c.lifecycle.tasks.offboarding.find(item => item.key === 'notice').done, true);
    await crm.request('POST', `/api/customers/${subId}/renewal`, { version: c.subscription.version, withdraw_notice: true });
    c = await sub();
    assert.equal(c.subscription.auto_renew, 1);
    assert.equal(c.subscription.non_renewal_at, null);
  });

  test('added users within an invoiced period get a pro rata invoice draft', async () => {
    let c = await sub();
    // Invoice November 2026 (1 Nov – 30 Nov), then add 5 users from 16 November: 15 of 30 days.
    const first = await crm.request('POST', `/api/customers/${subId}/invoice`, {});
    const draft = (await crm.request('GET', `/api/invoices/${first.data.id}`)).data;
    assert.equal(draft.invoice.period_start, '2026-11-01');
    assert.equal(draft.invoice.period_end, '2026-11-30');
    await crm.request('POST', `/api/invoices/${first.data.id}/issue`, { version: draft.invoice.version });
    c = await sub();
    assert.equal(c.subscription.billed_until, '2026-11-30');
    const changed = await crm.request('POST', `/api/customers/${subId}/users`, { version: c.subscription.version, users: 25, effective_date: '2026-11-16' });
    assert.equal(changed.status, 200, JSON.stringify(changed.data));
    const prorata = (await crm.request('GET', `/api/invoices/${changed.data.invoiceId}`)).data;
    assert.equal(changed.data.price_cents, 1000, '25 users are the Team pack: $250 a month, not 25 at $12');
    assert.equal(prorata.lines[0].quantity * prorata.lines[0].unit_cents, 500, '15 of 30 days of the difference between $240 and $250');
    assert.match(prorata.lines[0].description, /pro rata, 15 of 30 days/);
    c = await sub();
    assert.equal(c.subscription.users, 25);
    const fewer = await crm.request('POST', `/api/customers/${subId}/users`, { version: c.subscription.version, users: 20, effective_date: '2026-12-01' });
    assert.equal(fewer.data.invoiceId, null, 'a reduction makes no invoice');
  });

  test('a count above the contract is flagged on Today', async () => {
    await crm.request('POST', `/api/customers/${subId}/usage`, { active_users: 30, date: '2026-12-05' });
    const c = await sub();
    assert.equal(c.lifecycle.over_contract, true);
    const summary = (await crm.request('GET', '/api/summary')).data;
    assert.ok(summary.over_contract.some(item => item.id === subId && item.active_users === 30));
  });

  test('checklist steps, commands with the tenant name, and the draft record', async () => {
    let c = await sub();
    const name = c.lifecycle.tenant;
    assert.equal(name, 'lifecycle');
    const setup = c.lifecycle.tasks.onboarding.find(item => item.key === 'tenant_setup');
    assert.deepEqual(setup.commands.slice(0, 2), [`sudo python3 deploy/release/tenant.py --tenant ${name} plan`, `sudo python3 deploy/release/tenant.py --tenant ${name} create`]);
    assert.equal(c.lifecycle.record.hostname, 'lifecycle.jakh.net');
    assert.equal(c.lifecycle.record.website_enquiries, false);
    assert.equal((await crm.request('POST', `/api/customers/${subId}/task`, { phase: 'onboarding', key: 'gcp_project', done: true, note: 'Project jakh-lifecycle' })).status, 200);
    assert.equal((await crm.request('POST', `/api/customers/${subId}/task`, { phase: 'onboarding', key: 'nonsense', done: true })).status, 400);
    c = await sub();
    const step = c.lifecycle.tasks.onboarding.find(item => item.key === 'gcp_project');
    assert.equal(step.done, true);
    assert.equal(step.note, 'Project jakh-lifecycle');
  });
});

test('tenant names are short, lowercase and drop legal words', () => {
  assert.equal(tenantName('Example Projects Contracting LLC'), 'example-projects');
  assert.equal(tenantName('Al-Futtaim Engineering & Contracting Co.'), 'al-futtaim');
  assert.equal(tenantName('شركة'), 'customer');
  assert.equal(tenantName('My Contracting LLC'), 'my-erp', "never the portal's address");
  assert.equal(tenantName('CRM Group'), 'crm-erp');
  assert.equal(tenantName('Ops'), 'ops-erp');
  assert.match(tenantName('123 Builders'), /^[a-z][a-z0-9-]*$/);
});
