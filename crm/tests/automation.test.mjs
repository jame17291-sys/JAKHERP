import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { reminderKind } from '../server/automation.mjs';
import { startCrm } from './helpers.mjs';

test('which reminder an invoice is due for', () => {
  const kinds = [-5, -3, -1, 0, 6, 7, 13, 14, 29, 30, 60].map(late => reminderKind(new Date(Date.UTC(2026, 9, 1) - late * 86400000).toISOString().slice(0, 10), '2026-10-01', 30));
  assert.deepEqual(kinds, [null, 'before', 'before', 'due', 'due', 'late_7', 'late_7', 'late_14', 'late_14', 'suspension', 'suspension']);
});

describe('the daily round', () => {
  let crm;
  let clock = Date.parse('2026-11-25T06:00:00Z');
  const mail = [];
  let subId;
  let companyId;
  before(async () => {
    crm = await startCrm({ now: () => clock, env: { CRM_NOTIFY_TO: 'owner-alerts@example.com' },
      mailer: async message => { mail.push(message); return true; }, renderPdf: async () => Buffer.from('%PDF-1.7 synthetic') });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
    const deal = (await crm.request('POST', '/api/deals', { company: { name: 'Round Contracting LLC' }, title: 'Round', stage: 'proposal', source: 'referral', users: 10 })).data.id;
    const d = (await crm.request('GET', `/api/deals/${deal}`)).data;
    companyId = d.company.id;
    await crm.request('POST', '/api/contacts', { company_id: companyId, name: 'Accounts Round', email: 'accounts@round.example' });
    subId = (await crm.request('POST', `/api/deals/${deal}/won`, { version: d.deal.version, users: 10 })).data.subscriptionId;
    const sub = (await crm.request('GET', `/api/customers/${subId}`)).data.subscription;
    await crm.request('POST', `/api/customers/${subId}/activate`, { version: sub.version, start_date: '2026-12-01', term_months: 12, override: true, override_reason: 'Synthetic renewal automation fixture with approved deferred payment.' });
  });
  after(() => crm.stop());

  test('drafts the next period a week ahead, once', async () => {
    const first = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.equal(first.invoices_drafted, 1);
    const again = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.equal(again.invoices_drafted, 0, 'not twice for the same period');
    const { invoices } = (await crm.request('GET', '/api/invoices?status=draft')).data;
    assert.equal(invoices[0].period_start, '2026-12-01');
  });

  test('in send mode it issues and emails the invoice with its PDF', async () => {
    await crm.request('PATCH', '/api/settings', { auto_invoice: 'send' });
    const { invoices } = (await crm.request('GET', '/api/invoices?status=draft')).data;
    await crm.request('DELETE', `/api/invoices/${invoices[0].id}`, {});
    const unpayable = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.equal(unpayable.invoices_sent, 0, 'without bank details the customer could not pay it, so it stays a draft');
    assert.ok(unpayable.needs_you.some(item => /no bank details/.test(item)));
    await crm.request('DELETE', `/api/invoices/${(await crm.request('GET', '/api/invoices?status=draft')).data.invoices[0].id}`, {});
    await crm.request('PATCH', '/api/settings', { bank_name: 'Synthetic Bank', bank_iban: 'AE00 SYNTHETIC' });
    const result = (await crm.request('POST', '/api/automation/run', {})).data;
    assert.equal(result.invoices_sent, 1);
    const sent = mail.find(item => item.to === 'accounts@round.example');
    assert.match(sent.subject, /^Invoice JAKH-INV-\d{4}-0001 from JAKH Enterprises$/);
    assert.equal(sent.attachments.length, 1);
    assert.ok(mail.some(item => item.to === 'owner-alerts@example.com' && /daily round/.test(item.subject)), 'the owner gets the summary');
  });

  test('reminders go once each, then the notice before suspension, then the owner decides', async () => {
    const invoice = (await crm.request('GET', '/api/invoices?status=open')).data.invoices[0];
    assert.equal(invoice.due_date, '2026-12-09');
    const run = async date => {
      clock = Date.parse(`${date}T06:00:00Z`);
      await crm.login();   // the clock jumps past the 7-day idle limit of a session
      return (await crm.request('POST', '/api/automation/run', {})).data;
    };
    assert.equal((await run('2026-12-07')).reminders, 1, '2 days before');
    assert.equal((await run('2026-12-07')).reminders, 0, 'not twice');
    assert.match(mail.at(-2).subject, /Reminder: invoice .* is due on 9 December 2026/);
    assert.equal((await run('2026-12-10')).reminders, 1);
    assert.equal((await run('2026-12-17')).reminders, 1, '8 days late');
    assert.equal((await run('2026-12-24')).reminders, 1, '15 days late');
    const notice = await run('2027-01-09');
    assert.equal(notice.suspension_notices, 1);
    assert.ok(mail.some(item => /notice before suspension/.test(item.subject) && /our written notice/.test(item.text) && !/section 5\.3/.test(item.text)), 'no clause of an agreement nobody published');
    assert.ok((await crm.request('GET', `/api/customers/${subId}`)).data.subscription.suspension_notice_at);
    const later = await run('2027-01-19');
    assert.ok(later.needs_you.some(item => /Decide whether to suspend/.test(item)));
    const pay = await crm.request('POST', '/api/payments', { company_id: companyId, amount_cents: invoice.amount_cents, currency: 'USD', date: '2027-01-19' });
    assert.equal(pay.status, 200);
    const before = mail.length;
    await run('2027-01-25');
    assert.ok(mail.slice(before).every(item => !item.subject.includes(invoice.number)), 'nothing more about the paid invoice');
  });
});

describe('implementation scope and VAT report', () => {
  let crm;
  before(async () => { crm = await startCrm(); await crm.login(); });
  after(() => crm.stop());

  test('Annex A is printed with the quotation and only while it is a draft can it change', async () => {
    const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'Scope Co' });
    const { data: { id } } = await crm.request('POST', '/api/quotes', { company_id: companyId });
    let q = (await crm.request('GET', `/api/quotes/${id}`)).data.quote;
    assert.equal((await crm.request('PATCH', `/api/quotes/${id}`, { version: q.version, scope: ['x'] })).status, 400);
    const saved = await crm.request('PATCH', `/api/quotes/${id}`, { version: q.version, scope: { modules: 'Projects, BOQ, certificates', migration: '', unknown: 'ignored' } });
    assert.deepEqual(saved.data.scope, { modules: 'Projects, BOQ, certificates' });
    const page = (await crm.request('GET', `/api/documents/quote/${id}`)).data;
    assert.match(page, /Annex A: Implementation scope[\s\S]*Modules and processes in scope[\s\S]*Projects, BOQ, certificates[\s\S]*class="signs"/);
    q = saved.data.quote;
    q = (await crm.request('POST', `/api/quotes/${id}/status`, { version: q.version, status: 'sent' })).data.quote;
    assert.equal((await crm.request('PATCH', `/api/quotes/${id}`, { version: q.version, scope: null })).status, 400);
  });

  test('output VAT for a quarter: credit notes reduce it, USD in AED at 3.6725', async () => {
    await crm.request('PATCH', '/api/settings', { tax_number: '100000000000003' });
    const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'VAT Co', address: 'Dubai' });
    const make = async () => {
      const { data: { id } } = await crm.request('POST', '/api/invoices', { company_id: companyId, issue_date: '2026-11-10', currency: 'USD', lines: [{ description: 'Subscription', quantity: 10, unit_cents: 700, tax_bp: 500 }] });
      const d = (await crm.request('GET', `/api/invoices/${id}`)).data;
      return (await crm.request('POST', `/api/invoices/${id}/issue`, { version: d.invoice.version })).data;
    };
    const invoice = await make();
    const credit = await crm.request('POST', `/api/invoices/${invoice.invoice.id}/credit`, {});
    let note = (await crm.request('GET', `/api/invoices/${credit.data.id}`)).data;
    note = (await crm.request('PATCH', `/api/invoices/${credit.data.id}/lines/${note.lines[0].id}`, { version: note.invoice.version, quantity: 2 })).data;
    await crm.request('PATCH', `/api/invoices/${credit.data.id}`, { version: note.invoice.version, issue_date: '2026-11-12' });
    note = (await crm.request('GET', `/api/invoices/${credit.data.id}`)).data;
    await crm.request('POST', `/api/invoices/${credit.data.id}/issue`, { version: note.invoice.version });
    const report = (await crm.request('GET', '/api/reports/vat?from=2026-10-01&to=2026-12-31')).data;
    assert.equal(report.rows.length, 2);
    assert.equal(report.totals.vat_aed_fils, Math.round(350 * 3.6725) - Math.round(70 * 3.6725));
    const csv = await crm.request('GET', '/api/reports/vat.csv?from=2026-10-01&to=2026-12-31');
    assert.match(csv.data, /^number,type,issue_date/, 'fetch drops the byte-order mark; the body itself starts with it');
    assert.equal((await crm.request('GET', '/api/reports/vat?from=2026-12-31&to=2026-10-01')).status, 400);
  });

  test('VAT report: an invoice with lines at different rates is split between them', async () => {
    const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'Mixed Rates Co', address: 'Dubai' });
    const issue = async (id, extra = {}) => {
      const d = (await crm.request('GET', `/api/invoices/${id}`)).data;
      const saved = Object.keys(extra).length ? (await crm.request('PATCH', `/api/invoices/${id}`, { version: d.invoice.version, ...extra })).data : d;
      assert.equal((await crm.request('POST', `/api/invoices/${id}/issue`, { version: saved.invoice.version })).status, 200);
    };
    const make = async (issue_date, currency, lines) => {
      const { data: { id } } = await crm.request('POST', '/api/invoices', { company_id: companyId, issue_date, currency, lines: lines.map(([unit_cents, tax_bp, discount_bp = 0]) => ({ description: 'Line', quantity: 1, unit_cents, tax_bp, discount_bp })) });
      await issue(id);
      return id;
    };
    const report = async () => (await crm.request('GET', '/api/reports/vat?from=2027-01-01&to=2027-03-31')).data;
    const split = totals => [totals.net_aed_fils, totals.standard_rated_net_aed_fils, totals.zero_rated_net_aed_fils, totals.other_rated_net_aed_fils, totals.vat_aed_fils];
    const mixed = await make('2027-01-05', 'AED', [[100000, 500], [50000, 0], [20000, 500, 5000]]);
    assert.deepEqual(split((await report()).totals), [160000, 110000, 50000, 0, 5500]);
    await issue((await crm.request('POST', `/api/invoices/${mixed}/credit`, {})).data.id, { issue_date: '2027-01-06' });
    assert.deepEqual(split((await report()).totals), [0, 0, 0, 0, 0], 'its credit note takes back each part');
    await make('2027-01-07', 'USD', [[333, 500], [333, 0], [333, 1000]]);
    const last = await report();
    const { totals } = last;
    assert.equal(totals.standard_rated_net_aed_fils, 1223);
    assert.equal(totals.other_rated_net_aed_fils, 1223, 'another rate is shown, not lost');
    assert.equal(totals.standard_rated_net_aed_fils + totals.zero_rated_net_aed_fils + totals.other_rated_net_aed_fils, totals.net_aed_fils);
    const csv = (await crm.request('GET', '/api/reports/vat.csv?from=2027-01-01&to=2027-03-31')).data;
    assert.match(csv, /1600\.00,55\.00,1100\.00,500\.00,0\.00/);
  });
});
