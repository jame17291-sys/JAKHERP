import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { restoreAll } from '../server/backup.mjs';
import { openDatabase } from '../server/db.mjs';
import { startCrm, submission } from './helpers.mjs';

describe('signing in', () => {
  let crm;
  before(async () => { crm = await startCrm(); });
  after(() => crm.stop());

  test('everything but the page and the intake needs a session', async () => {
    assert.equal((await crm.request('GET', '/api/session')).status, 401);
    assert.equal((await crm.request('GET', '/api/summary')).status, 401);
    assert.equal((await crm.request('GET', '/api/export/backup.json')).status, 401);
    const page = await crm.request('GET', '/');
    assert.equal(page.status, 200);
    assert.match(page.headers.get('content-security-policy'), /script-src 'self'/);
    assert.equal(page.headers.get('x-frame-options'), 'DENY');
    assert.equal(page.headers.get('x-robots-tag'), 'noindex, nofollow');
  });

  test('wrong passwords are refused and then rate limited', async () => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      assert.equal((await crm.request('POST', '/api/login', { email: 'nobody@example.com', password: 'not the password' })).status, 401);
    }
    assert.equal((await crm.request('POST', '/api/login', { email: 'nobody@example.com', password: 'not the password' })).status, 429);
  });

  test('a login from another site is refused', async () => {
    const result = await crm.request('POST', '/api/login', { email: 'owner@example.com', password: 'x' }, { headers: { Origin: 'https://attacker.example' } });
    assert.equal(result.status, 403);
  });

  test('a session cookie is HttpOnly and SameSite, and unsafe calls need the CSRF token', async () => {
    const result = await crm.login();
    assert.equal(result.status, 200);
    assert.match(result.headers.get('set-cookie'), /HttpOnly; SameSite=Lax/);
    const session = await crm.request('GET', '/api/session');
    assert.equal(session.data.user.email, 'owner@example.com');
    const csrf = crm.jar.csrf;
    crm.jar.csrf = '';
    assert.equal((await crm.request('POST', '/api/companies', { name: 'No Token LLC' })).status, 403);
    crm.jar.csrf = 'wrong';
    assert.equal((await crm.request('POST', '/api/companies', { name: 'No Token LLC' })).status, 403);
    crm.jar.csrf = csrf;
    assert.equal((await crm.request('POST', '/api/companies', { name: 'With Token LLC' })).status, 200);
  });

  test('signing out ends the session', async () => {
    await crm.request('POST', '/api/logout', {});
    assert.equal((await crm.request('GET', '/api/session')).status, 401);
  });

  test('static files: only the app, no directory tricks', async () => {
    assert.equal((await crm.request('GET', '/app.js')).status, 200);
    assert.equal((await crm.request('GET', '/index.html')).status, 404);
    assert.equal((await crm.request('GET', '/../server/app.mjs')).status, 404);
    assert.equal((await crm.request('GET', '/%2e%2e/server/app.mjs')).status, 404);
    assert.equal((await crm.request('GET', '/healthz')).status, 200);
  });

  test('the page asks for versioned assets, so an update is never half cached', async () => {
    const page = (await crm.request('GET', '/')).data;
    assert.match(page, /href="\/app\.css\?v=[\w-]{10}"/);
    assert.match(page, /src="\/app\.js\?v=[\w-]{10}"/);
    assert.match((await crm.request('GET', '/app.js?v=anything')).data, /from '\.\/ui\.js\?v=[\w-]{10}'/);
  });
});

describe('website intake (same request the website sends to JAKH ERP)', () => {
  let crm;
  const sent = [];
  before(async () => { crm = await startCrm({ notify: async (enquiry, due) => { sent.push({ enquiry, due }); return true; } }); });
  after(() => crm.stop());

  test('needs the bearer key', async () => {
    assert.equal((await crm.intake(submission(), '')).status, 401);
    assert.equal((await crm.intake(submission(), 'a-wrong-key-that-is-long-enough-to-check-000')).status, 401);
  });

  test('stores one enquiry per submission ID and notifies once', async () => {
    const payload = submission();
    const first = await crm.intake(payload);
    assert.deepEqual(first, { status: 200, data: { ok: true, id: first.data.id } });
    const again = await crm.intake(payload);
    assert.equal(again.data.id, first.data.id);
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.equal(sent.length, 1);
    assert.match(sent[0].due, /\(UAE\)$/);
  });

  test('re-validates every field', async () => {
    for (const bad of [{ type: 'job' }, { name: 'X' }, { email: 'not-an-email' }, { message: 'short' }, { company: '' }, { role: 'ceo' },
      { companySize: '7' }, { language: 'fr' }, { submissionId: 'short' }, { name: 'Line\nbreak' }]) {
      assert.equal((await crm.intake(submission(bad))).status, 400, JSON.stringify(bad));
    }
    assert.equal((await crm.intake('{not json')).status, 400);
    assert.equal((await crm.intake(submission({ type: 'resource', company: '' }))).status, 200);
  });

  test('files website-flagged spam in the Spam list with the reasons and no alert email', async () => {
    const before = sent.length;
    const flagged = await crm.intake(submission({ spamReasons: ['too-fast', 'spam-words', 'made-up'] }));
    assert.equal(flagged.status, 200);
    const unknownOnly = await crm.intake(submission({ spamReasons: ['made-up'] }));
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.equal(sent.length, before + 1, 'Only the enquiry with no known spam reason is notified');
    const spam = crm.db.prepare('SELECT status, notes FROM enquiries WHERE id = ?').get(flagged.data.id);
    assert.equal(spam.status, 'spam');
    assert.equal(spam.notes, 'Filed as likely spam by the website: sent seconds after the form opened; typical spam wording. Move it back to New if it is real.');
    assert.equal(crm.db.prepare('SELECT status FROM enquiries WHERE id = ?').get(unknownOnly.data.id).status, 'new');
  });

  test('partner programme: applications without a company and partner referrals (3 December 2026)', async () => {
    const application = await crm.intake(submission({ type: 'partner', company: '', message: 'Application to join the JAKH referral partner programme.' }));
    assert.equal(application.status, 200);
    assert.equal((await crm.intake(submission({ type: 'referral', company: '' }))).status, 400, 'a referral names the client company');
    const referral = await crm.intake(submission({ type: 'referral', company: 'Referred Contracting LLC', email: 'referred@example.com',
      message: 'Referral registered by partner: Synthetic Partner <partner@example.com>' }));
    assert.equal(referral.status, 200);
    await crm.login();
    const sales = (await crm.request('GET', '/api/enquiries?kind=sales')).data;
    assert.ok(sales.enquiries.some(row => row.id === referral.data.id));
    assert.ok(sales.enquiries.every(row => row.kind !== 'partner'));
    const partners = (await crm.request('GET', '/api/enquiries?kind=partner')).data;
    assert.ok(partners.enquiries.some(row => row.id === application.data.id));
    assert.equal(partners.counts.new, partners.enquiries.filter(row => row.status === 'new').length);
    const listed = (await crm.request('GET', '/api/enquiries?kind=referral')).data;
    const rows = listed.enquiries || listed.items || listed;
    assert.ok(JSON.stringify(rows).includes('Referred Contracting LLC'));
    const enquiry = (await crm.request('GET', `/api/enquiries/${referral.data.id}`)).data.enquiry;
    const converted = await crm.request('POST', `/api/enquiries/${referral.data.id}/convert`, {
      version: enquiry.version, company: { name: 'Referred Contracting LLC' }, contact: { name: 'Synthetic Visitor', email: 'referred@example.com' },
      deal: { title: 'Referred — JAKH ERP', stage: 'new', users: 25, next_step: 'Call', next_step_date: '2030-01-02' },
    });
    assert.equal(converted.status, 200, JSON.stringify(converted.data));
    const deal = (await crm.request('GET', `/api/deals/${converted.data.dealId}`)).data;
    assert.equal(deal.deal.source, 'partner', 'a partner referral becomes a deal with the Partner source');
    assert.ok(deal.activities.some(item => item.body.includes('Synthetic Partner')), 'the partner stays in the deal history');
  });

  test('refuses more than 8 KiB', async () => {
    assert.equal((await crm.intake(JSON.stringify({ ...submission(), padding: 'x'.repeat(9000) }))).status, 413);
  });
});

describe('selling: enquiry → deal → customer → invoice', () => {
  let crm;
  before(async () => { crm = await startCrm(); await crm.login(); });
  after(() => crm.stop());

  test('the whole flow', async () => {
    const { data: { id: enquiryId } } = await crm.intake(submission({ company: 'Flow Contracting LLC', email: 'flow@example.com' }));
    let enquiry = (await crm.request('GET', `/api/enquiries/${enquiryId}`)).data.enquiry;
    assert.equal(enquiry.status, 'new');
    assert.ok(enquiry.reply_due_at > enquiry.received_at);

    const replied = await crm.request('PATCH', `/api/enquiries/${enquiryId}`, { version: enquiry.version, status: 'replied' });
    assert.equal(replied.data.enquiry.status, 'replied');
    assert.ok(replied.data.enquiry.replied_at);
    assert.equal((await crm.request('PATCH', `/api/enquiries/${enquiryId}`, { version: enquiry.version, status: 'spam' })).status, 409, 'a stale version is refused');
    enquiry = replied.data.enquiry;

    const missing = await crm.request('POST', `/api/enquiries/${enquiryId}/convert`, { version: enquiry.version, company: { name: '' }, contact: {}, deal: {} });
    assert.equal(missing.status, 400);
    assert.equal(missing.data.field, 'company_name');

    const salesPerson = (await crm.request('GET', '/api/session')).data.user;
    const conversion = {
      version: enquiry.version, company: { name: 'Flow Contracting LLC', emirate: 'dubai' }, contact: { name: 'Synthetic Visitor', email: 'flow@example.com' },
      deal: { title: 'Flow — JAKH ERP', stage: 'demo', users: 20, next_step: 'Run the demo', next_step_date: '2030-01-02', owner_id: salesPerson.id },
    };
    const wrongPerson = await crm.request('POST', `/api/enquiries/${enquiryId}/convert`, {
      ...conversion, deal: { ...conversion.deal, owner_id: 999999 },
    });
    assert.equal(wrongPerson.status, 400);
    assert.equal(wrongPerson.data.field, 'deal_owner_id');
    assert.equal((await crm.request('GET', '/api/companies?q=Flow')).data.companies.length, 0);

    const converted = await crm.request('POST', `/api/enquiries/${enquiryId}/convert`, conversion);
    assert.equal(converted.status, 200, JSON.stringify(converted.data));
    const dealId = converted.data.dealId;
    let deal = (await crm.request('GET', `/api/deals/${dealId}`)).data;
    assert.equal(deal.deal.stage, 'demo');
    assert.equal(deal.deal.source, 'website_demo');
    assert.deepEqual(deal.owner, { id: salesPerson.id, name: salesPerson.name });
    assert.equal(deal.deal.price_cents, 1200, '20 users: the Starter pack rate, as on the website');
    assert.equal(deal.deal.monthly_cents, 24000);
    assert.equal(deal.contact.email, 'flow@example.com');
    assert.ok(deal.activities.some(item => item.body.includes('synthetic demo request')), 'the enquiry message is in the deal history');
    assert.equal((await crm.request('GET', `/api/enquiries/${enquiryId}`)).data.enquiry.status, 'converted');

    const moved = await crm.request('PATCH', `/api/deals/${dealId}`, { version: deal.deal.version, stage: 'proposal' });
    assert.equal(moved.status, 200);
    assert.equal((await crm.request('PATCH', `/api/deals/${dealId}`, { version: deal.deal.version, stage: 'negotiation' })).status, 409);
    assert.equal((await crm.request('PATCH', `/api/deals/${dealId}`, { version: deal.deal.version + 1, stage: 'won' })).status, 400, 'won only through the won action');

    deal = (await crm.request('GET', `/api/deals/${dealId}`)).data;
    const stepped = await crm.request('POST', `/api/deals/${dealId}/step`, { version: deal.deal.version, next_step: 'Send the proposal', next_step_date: '2030-01-05' });
    assert.equal(stepped.status, 200);
    deal = (await crm.request('GET', `/api/deals/${dealId}`)).data;
    assert.equal(deal.deal.next_step, 'Send the proposal');
    assert.ok(deal.activities.some(item => item.kind === 'step' && item.body.startsWith('Run the demo') && item.body.includes('Planned: 2030-01-02')));

    const won = await crm.request('POST', `/api/deals/${dealId}/won`, { version: deal.deal.version, users: 22, system_address: 'flow.jakh.net' });
    assert.equal(won.status, 200, JSON.stringify(won.data));
    const customer = (await crm.request('GET', `/api/customers/${won.data.subscriptionId}`)).data;
    assert.equal(customer.subscription.status, 'onboarding');
    assert.equal(customer.subscription.monthly_cents, 22 * 1200, 'won with more users: the deal\'s saved price per user is kept, never repriced silently');
    assert.equal((await crm.request('GET', `/api/deals/${dealId}`)).data.deal.stage, 'won');

    const summary = (await crm.request('GET', '/api/summary')).data;
    assert.equal(summary.customers.count, 1);
    assert.equal(summary.customers.monthly_usd_cents, 26400);
    assert.equal(summary.customers.annual_usd_cents, 26400 * 12);

    const invoice = await crm.request('POST', '/api/invoices', { company_id: customer.company.id, subscription_id: customer.subscription.id, description: 'Subscription',
      issue_date: '2026-01-01', due_date: '2026-01-15', amount_cents: 22000, currency: 'USD' });
    assert.equal(invoice.status, 200, JSON.stringify(invoice.data));
    let draft = (await crm.request('GET', `/api/invoices/${invoice.data.id}`)).data;
    assert.equal(draft.invoice.status, 'draft');
    assert.equal(draft.totals.total_cents, 22000);
    const issued = await crm.request('POST', `/api/invoices/${invoice.data.id}/issue`, { version: draft.invoice.version });
    assert.equal(issued.status, 200, JSON.stringify(issued.data));
    assert.match(issued.data.invoice.number, /^JAKH-INV-\d{4}-0001$/);
    const { invoices } = (await crm.request('GET', '/api/invoices?status=overdue')).data;
    assert.equal(invoices.length, 1);
    assert.equal((await crm.request('PATCH', `/api/invoices/${invoice.data.id}`, { version: issued.data.invoice.version, notes: 'x' })).status, 400, 'an issued invoice is not changed');
    const payment = await crm.request('POST', '/api/payments', { company_id: customer.company.id, amount_cents: 22000, currency: 'USD', reference: 'TT-1' });
    assert.equal(payment.status, 200, JSON.stringify(payment.data));
    assert.equal((await crm.request('GET', `/api/invoices/${invoice.data.id}`)).data.invoice.status, 'paid', 'the payment went to the open invoice');
    assert.equal((await crm.request('GET', '/api/summary')).data.billing.outstanding_usd_cents, 0);
  });

  test('AED amounts are added at the peg', async () => {
    const { data: { id } } = await crm.request('POST', '/api/deals', { company: { name: 'Dirham Builders' }, title: 'Dirham deal', stage: 'qualified', source: 'referral',
      users: 10, price_cents: 2571, currency: 'AED' });
    const summary = (await crm.request('GET', '/api/summary')).data;
    assert.equal(summary.pipeline.find(row => row.stage === 'qualified').monthly_usd_cents, Math.round(25710 / 3.6725));
    assert.ok(id);
  });

  test('a lost deal can be reopened', async () => {
    const { data: { id } } = await crm.request('POST', '/api/deals', { company: { name: 'Lost Then Found LLC' }, title: 'Second try', stage: 'new', source: 'event' });
    let deal = (await crm.request('GET', `/api/deals/${id}`)).data.deal;
    assert.equal((await crm.request('POST', `/api/deals/${id}/lost`, { version: deal.version })).status, 400, 'a reason is required');
    assert.equal((await crm.request('POST', `/api/deals/${id}/lost`, { version: deal.version, lost_reason: 'timing' })).status, 200);
    deal = (await crm.request('GET', `/api/deals/${id}`)).data.deal;
    assert.equal(deal.stage, 'lost');
    assert.equal((await crm.request('POST', `/api/deals/${id}/reopen`, { version: deal.version, stage: 'qualified' })).status, 200);
  });

  test('history: notes can be logged and removed, automatic lines cannot', async () => {
    const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'History Co' });
    assert.equal((await crm.request('POST', '/api/activities', { kind: 'call', body: 'Called about pricing.', company_id: companyId })).status, 200);
    assert.equal((await crm.request('POST', '/api/activities', { kind: 'system', body: 'Forged.', company_id: companyId })).status, 400);
    const activities = (await crm.request('GET', `/api/companies/${companyId}`)).data.activities;
    const call = activities.find(item => item.kind === 'call');
    const system = activities.find(item => item.kind === 'system');
    assert.equal((await crm.request('DELETE', `/api/activities/${system.id}`)).status, 400);
    assert.equal((await crm.request('DELETE', `/api/activities/${call.id}`)).status, 200);
  });

  test('duplicate company names are refused', async () => {
    const result = await crm.request('POST', '/api/companies', { name: 'history co' });
    assert.equal(result.status, 400);
    assert.equal(result.data.field, 'name');
  });

  test('search finds companies, contacts, deals and enquiries', async () => {
    const { results } = (await crm.request('GET', '/api/search?q=flow')).data;
    assert.deepEqual([...new Set(results.map(item => item.type))].sort(), ['company', 'contact', 'deal', 'enquiry']);
    assert.deepEqual((await crm.request('GET', '/api/search?q=%25')).data.results, [], 'LIKE wildcards are literal');
  });

  test('exports: complete backup without secrets, CSV safe for spreadsheets, restore', async () => {
    await crm.request('POST', '/api/companies', { name: '=HYPERLINK("http://example.com")' });
    const backup = await crm.request('GET', '/api/export/backup.json');
    assert.equal(backup.status, 200);
    assert.match(backup.headers.get('content-disposition'), /attachment; filename="jakh-crm-backup-/);
    const text = JSON.stringify(backup.data);
    assert.doesNotMatch(text, /password_hash|scrypt\$|intake_key_sha256/);
    assert.ok(backup.data.tables.deals.length >= 3);

    const csv = await crm.request('GET', '/api/export/companies.csv');
    assert.equal(csv.status, 200);
    assert.match(csv.data, /"'=HYPERLINK\(""http:\/\/example.com""\)"/);
    assert.equal((await crm.request('GET', '/api/export/users.csv')).status, 404);

    const target = openDatabase(':memory:');
    const counts = restoreAll(target, backup.data);
    assert.equal(counts.deals, backup.data.tables.deals.length);
    assert.throws(() => restoreAll(target, backup.data), /empty/);
    target.close();
  });
});

describe('quotations for the JAKH ERP subscription', () => {
  let crm;
  let dealId;
  before(async () => {
    crm = await startCrm();
    await crm.login();
    const { data } = await crm.request('POST', '/api/deals', { company: { name: 'Quote Contracting LLC', emirate: 'dubai' }, title: 'Quote deal', stage: 'demo',
      source: 'website_demo', users: 25, implementation_cents: 500000 });
    dealId = data.id;
  });
  after(() => crm.stop());

  test('a quotation from a deal starts with its users, price and implementation fee', async () => {
    const created = await crm.request('POST', '/api/quotes', { deal_id: dealId });
    assert.equal(created.status, 200, JSON.stringify(created.data));
    const { quote, lines, totals, letterhead } = (await crm.request('GET', `/api/quotes/${created.data.id}`)).data;
    assert.match(quote.number, /^JAKH-Q-\d{4}-0001$/);
    assert.equal(quote.status, 'draft');
    assert.equal(quote.language, 'en');
    assert.match(quote.terms, /JAKH Subscription Agreement \(version \{agreement_version\}\)/);
    assert.doesNotMatch(quote.terms, /Google Cloud|three months/);
    assert.deepEqual(lines.map(line => [line.frequency, line.quantity, line.unit_cents]), [['monthly', 25, 1000], ['once', 1, 500000]]);
    assert.equal(totals.monthly_cents, 25000);
    assert.equal(totals.total_cents, 25000 * 12 + 500000);
    assert.equal(letterhead.legal_name, 'JAKH Enterprises');
    assert.equal(letterhead.business_email, '', 'no email is printed until the owner sets one');
  });

  test('edits, lines, tax and discount; only a draft changes', async () => {
    const { data: { id } } = await crm.request('POST', '/api/quotes', { deal_id: dealId });
    let d = (await crm.request('GET', `/api/quotes/${id}`)).data;
    d = (await crm.request('PATCH', `/api/quotes/${id}`, { version: d.quote.version, billing_cycle: 'quarterly', tax_bp: 500, tax_label: 'VAT' })).data;
    assert.equal(d.totals.per_period_cents, 25000 * 3);
    assert.equal(d.totals.tax_cents, Math.round((25000 * 12 + 500000) * 0.05));
    const implementation = d.lines.find(line => line.frequency === 'once');
    d = (await crm.request('PATCH', `/api/quotes/${id}/lines/${implementation.id}`, { version: d.quote.version, discount_bp: 1000 })).data;
    assert.equal(d.lines.find(line => line.id === implementation.id).amount_cents, 450000);
    assert.equal((await crm.request('POST', `/api/quotes/${id}/lines`, { version: d.quote.version - 1, description: 'Stale', frequency: 'once', quantity: 1, unit_cents: 1 })).status, 409);
    d = (await crm.request('POST', `/api/quotes/${id}/lines`, { version: d.quote.version, description: 'Training', frequency: 'once', quantity: 2, unit_cents: 75000 })).data;
    assert.equal(d.lines.length, 3);
    d = (await crm.request('DELETE', `/api/quotes/${id}/lines/${d.lines[2].id}`, { version: d.quote.version })).data;
    assert.equal(d.lines.length, 2);
    assert.equal((await crm.request('PATCH', `/api/quotes/${id}`, { version: d.quote.version, valid_until: '2000-01-01' })).data.field, 'valid_until');

    const sent = await crm.request('POST', `/api/quotes/${id}/status`, { version: d.quote.version, status: 'sent' });
    assert.equal(sent.status, 200);
    assert.ok(sent.data.quote.sent_at);
    assert.equal((await crm.request('GET', `/api/deals/${dealId}`)).data.deal.stage, 'proposal', 'sending moves the deal to Proposal');
    d = sent.data;
    assert.equal((await crm.request('PATCH', `/api/quotes/${id}`, { version: d.quote.version, tax_bp: 0 })).status, 400);
    assert.equal((await crm.request('POST', `/api/quotes/${id}/lines`, { version: d.quote.version, description: 'Late', frequency: 'once', quantity: 1, unit_cents: 1 })).status, 400);
    d = (await crm.request('PATCH', `/api/quotes/${id}`, { version: d.quote.version, notes: 'Asked for the annual option.' })).data;
    assert.equal(d.quote.notes, 'Asked for the annual option.', 'internal notes can always change');
    assert.equal((await crm.request('DELETE', `/api/quotes/${id}`, {})).status, 400, 'a sent quotation is kept');
    const accepted = await crm.request('POST', `/api/quotes/${id}/status`, { version: d.quote.version, status: 'accepted' });
    assert.ok(accepted.data.quote.decided_at);
    assert.equal((await crm.request('POST', `/api/quotes/${id}/status`, { version: accepted.data.quote.version, status: 'draft' })).status, 400);

    const copy = await crm.request('POST', `/api/quotes/${id}/duplicate`, {});
    const duplicate = (await crm.request('GET', `/api/quotes/${copy.data.id}`)).data;
    assert.equal(duplicate.quote.status, 'draft');
    assert.notEqual(duplicate.quote.number, d.quote.number);
    assert.equal(duplicate.totals.total_cents, accepted.data.totals.total_cents);
    assert.equal((await crm.request('DELETE', `/api/quotes/${copy.data.id}`, {})).status, 200);
  });

  test('an Arabic quotation uses Arabic wording, and switching language swaps the standard lines', async () => {
    const { data: { id } } = await crm.request('POST', '/api/quotes', { deal_id: dealId, language: 'ar' });
    let d = (await crm.request('GET', `/api/quotes/${id}`)).data;
    assert.match(d.quote.intro, /JAKH ERP/);
    assert.match(d.quote.terms, /اتفاقية اشتراك JAKH/);
    assert.doesNotMatch(d.terms, /اتفاقية اشتراك JAKH/, 'no agreement is published, so the order refers to none');
    assert.match(d.terms, /\n5\. هذا العرض صالح/, 'and the terms are numbered without a gap');
    assert.equal(d.lines[0].description, 'باقة الفريق: اشتراك JAKH ERP، جميع التطبيقات (لكل مستخدم شهرياً)', '25 users at $10: the Team pack, named in Arabic');
    d = (await crm.request('PATCH', `/api/quotes/${id}`, { version: d.quote.version, language: 'en' })).data;
    assert.equal(d.lines[0].description, 'Team pack: JAKH ERP subscription, all apps (per user, per month)');
    assert.match(d.lines[1].description, /^Implementation/);
  });

  test('a quotation for a company without a deal, and the follow-up list', async () => {
    const { data: { id: companyId } } = await crm.request('POST', '/api/companies', { name: 'No Deal Builders' });
    assert.equal((await crm.request('POST', '/api/quotes', {})).data.field, 'company_id');
    const { data: { id } } = await crm.request('POST', '/api/quotes', { company_id: companyId });
    let d = (await crm.request('GET', `/api/quotes/${id}`)).data;
    assert.equal(d.deal, null);
    assert.equal(d.lines.length, 1);
    d = (await crm.request('PATCH', `/api/quotes/${id}`, { version: d.quote.version, issue_date: '2026-01-01', valid_until: '2026-01-15' })).data;
    await crm.request('POST', `/api/quotes/${id}/status`, { version: d.quote.version, status: 'sent' });
    const summary = (await crm.request('GET', '/api/summary')).data;
    const listed = summary.quotes.find(quote => quote.id === id);
    assert.ok(listed && listed.expired, 'a sent quotation past its date is flagged');
    assert.ok((await crm.request('GET', '/api/search?q=JAKH-Q')).data.results.some(item => item.type === 'quote'));
  });

  test('letterhead settings, exports and restore include quotations', async () => {
    const cleared = await crm.request('PATCH', '/api/settings', { legal_name: 'JAKH Enterprises', business_email: 'hello@example.com', tax_number: null });
    assert.equal(cleared.status, 200, JSON.stringify(cleared.data));
    assert.equal(cleared.data.tax_number, '');
    assert.equal(cleared.data.vat_charged, false);
    const before = await crm.request('POST', '/api/quotes', { deal_id: dealId });
    assert.equal((await crm.request('GET', `/api/quotes/${before.data.id}`)).data.quote.tax_bp, 0, 'no VAT without a TRN');
    const saved = await crm.request('PATCH', '/api/settings', { tax_number: '100000000000003' });
    assert.equal(saved.data.vat_charged, true);
    assert.equal(saved.data.vat_rate_bp, 500, 'the UAE standard rate');
    const { data: { id } } = await crm.request('POST', '/api/quotes', { deal_id: dealId });
    assert.equal((await crm.request('GET', `/api/quotes/${id}`)).data.quote.tax_bp, 500, 'with a TRN new quotations charge 5% VAT');
    const backup = (await crm.request('GET', '/api/export/backup.json')).data;
    assert.ok(backup.tables.quotes.length >= 4 && backup.tables.quote_lines.length >= 4);
    assert.equal((await crm.request('GET', '/api/export/quote_lines.csv')).status, 200);
    const target = openDatabase(':memory:');
    assert.equal(restoreAll(target, backup).quotes, backup.tables.quotes.length);
    target.close();
  });
});
