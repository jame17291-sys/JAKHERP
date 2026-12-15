// Local development only: fills crm-dev.sqlite with clearly fictional records so
// every screen has something to show. Never run against a real database.
// Sign in at http://127.0.0.1:8766 with the account below.
import { createHash, randomBytes } from 'node:crypto';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createUser } from '../server/auth.mjs';
import { get, insert, openDatabase } from '../server/db.mjs';
import { storeEnquiry } from '../server/intake.mjs';
import { ensurePortalUser } from '../server/portal.mjs';
import * as billing from '../server/billing.mjs';
import * as store from '../server/store.mjs';

export const DEV_ACCOUNT = { email: 'owner@example.com', name: 'Sample Owner', password: 'jakh-crm-local-dev' };
const path = process.env.CRM_DB || fileURLToPath(new URL('../crm-dev.sqlite', import.meta.url));
if (process.env.CRM_DB && !/dev|test|tmp|scratch/i.test(path)) throw new Error('dev-seed only writes a development database.');
const fresh = !existsSync(path);
const db = openDatabase(path);
if (!fresh && get(db, 'SELECT count(*) AS n FROM users').n) {
  console.log(JSON.stringify({ seeded: false, reason: 'already seeded', db: path }));
  process.exit(0);
}

const DAY = 24 * 60 * 60 * 1000;
const now = Date.now();
const userId = createUser(db, DEV_ACCOUNT, now);
const ctx = { db, now, user: { id: userId } };
const at = (days, hour = 10) => new Date(Math.floor((now - days * DAY) / DAY) * DAY + (hour - 4) * 3600 * 1000).toISOString();
const date = days => new Date(now + days * DAY + 4 * 3600 * 1000).toISOString().slice(0, 10);

const enquiries = [
  { kind: 'demo', name: 'Sample Person One', email: 'one@example.com', company: 'Sample Contracting LLC', phone: '+971 50 000 0001', role: 'director', companySize: '51-200',
    message: 'Sample demo request (fictional). We run about 12 projects and want to see BOQ, certificates and subcontract payments together.', hours: 3 },
  { kind: 'contact', name: 'Sample Person Two', email: 'two@example.com', company: 'Example MEP Works', contactTopic: 'implementation', companySize: '11-50',
    message: 'Sample contact message (fictional). How long does implementation take, and can you move our data from spreadsheets?', hours: 30 },
  { kind: 'resource', name: 'Sample Person Three', email: 'three@example.com', company: '', message: 'Sample checklist request (fictional) from the website.', hours: 50 },
  { kind: 'demo', name: 'نموذج شخص', email: 'arabic@example.com', company: 'شركة نموذجية للمقاولات', language: 'ar', phone: '050 000 0004', role: 'owner', companySize: '201-500',
    message: 'طلب عرض توضيحي نموذجي (بيانات خيالية). نريد رؤية الفوترة المرحلية والمحتجزات.', hours: 6 },
];
for (const [index, item] of enquiries.entries()) {
  const { hours, ...rest } = item;
  storeEnquiry(db, {
    submission_id: `sample-submission-000${index}`, kind: rest.kind, name: rest.name, email: rest.email, company: rest.company || null, message: rest.message,
    phone: rest.phone || null, role: rest.role || null, company_size: rest.companySize || null, contact_topic: rest.contactTopic || null, language: rest.language || 'en',
  }, now, { receivedAt: new Date(now - hours * 3600 * 1000).toISOString() });
}

const deals = [
  ['Demo Fit-Out Studio', 'fitout', 'dubai', 'qualified', 25, 'Send the implementation outline', 0],
  ['Illustrative Civil Co.', 'civil', 'abu_dhabi', 'demo', 60, 'Run the 45-minute demo', 2],
  ['Placeholder Builders', 'general', 'sharjah', 'proposal', 40, 'Follow up on the proposal', -1],
  ['Fictional Facades LLC', 'specialist', 'dubai', 'negotiation', 18, 'Agree the go-live month', 5],
  ['Sample Interiors Group', 'fitout', 'ajman', 'new', null, null, null],
];
const dealIds = {};
for (const [name, segment, emirate, stage, users, step, days] of deals) {
  const { id: companyId } = store.createCompany(ctx, { name, segment, emirate, size: '51-200' });
  store.createContact(ctx, { company_id: companyId, name: `Contact at ${name}`, title: 'Commercial manager', email: `${name.split(' ')[0].toLowerCase()}@example.com`, phone: '+971 4 000 0000' });
  const { id } = store.createDeal(ctx, { company_id: companyId, title: `${name} — JAKH ERP`, stage, source: 'referral', users, next_step: step, next_step_date: days === null ? null : date(days),
    demo_at: stage === 'demo' ? new Date(now + 2 * DAY).toISOString() : null, expected_close: date(30) });
  store.addActivity({ ...ctx, now: now - DAY }, { kind: 'call', body: `Sample call note for ${name} (fictional).`, deal_id: id, occurred_at: at(1) });
  dealIds[name] = id;
}

// Sample quotations: one sent in English, one Arabic draft with an implementation line.
const { id: sentQuote } = store.createQuote(ctx, { deal_id: dealIds['Placeholder Builders'] });
let quote = store.getQuote(ctx, sentQuote);
quote = store.addQuoteLine(ctx, sentQuote, { version: quote.quote.version, description: 'Implementation (one-off)', frequency: 'once', quantity: 1, unit_cents: 750000, discount_bp: 1000 });
quote = store.updateQuote(ctx, sentQuote, { version: quote.quote.version, billing_cycle: 'quarterly', tax_bp: 500, tax_label: 'VAT' });
store.setQuoteStatus(ctx, sentQuote, { version: quote.quote.version, status: 'sent' });
const { id: arabicQuote } = store.createQuote(ctx, { deal_id: dealIds['Illustrative Civil Co.'], language: 'ar' });
quote = store.getQuote(ctx, arabicQuote);
store.addQuoteLine(ctx, arabicQuote, { version: quote.quote.version, description: 'التنفيذ (لمرة واحدة)', frequency: 'once', quantity: 1, unit_cents: 1200000 });

const { id: wonCompany } = store.createCompany(ctx, { name: 'Example Projects Contracting', segment: 'general', emirate: 'dubai', size: '201-500' });
const { id: wonDeal } = store.createDeal(ctx, { company_id: wonCompany, title: 'Example Projects Contracting — JAKH ERP', stage: 'negotiation', source: 'website_demo', users: 35 });
const { subscriptionId } = store.winDeal(ctx, wonDeal, { version: 1, users: 35, start_date: date(-20), go_live_target: date(70), system_address: 'example-projects.jakh.net',
  next_step: 'Data migration workshop', next_step_date: date(1) });
store.updateCompany(ctx, wonCompany, { version: store.getCompany(ctx, wonCompany).company.version, address: 'Office 100, Sample Business Bay Tower\nDubai, United Arab Emirates' });
const { id: firstInvoice } = billing.invoiceFromSubscription({ ...ctx, now: now - 20 * DAY }, subscriptionId);
billing.issueInvoice({ ...ctx, now: now - 20 * DAY }, firstInvoice, { version: billing.getInvoice(ctx, firstInvoice).invoice.version });
billing.recordPayment({ ...ctx, now: now - 5 * DAY }, { company_id: wonCompany, amount_cents: 10000, currency: 'USD', date: date(-5), reference: 'SAMPLE-TT-001' });
billing.createInvoice(ctx, { company_id: wonCompany, subscription_id: subscriptionId, kind: 'proforma', currency: 'USD',
  lines: [{ description: 'Implementation, first instalment (sample)', quantity: 1, unit_cents: 500000 }] });

// A portal account for one fictional contact, and a one-time local sign-in link to try the portal.
const portalUser = ensurePortalUser(db, get(db, "SELECT id FROM contacts WHERE email = 'placeholder@example.com'").id, new Date(now).toISOString());
const portalToken = randomBytes(24).toString('base64url');
insert(db, 'portal_tokens', { token_hash: createHash('sha256').update(portalToken).digest('hex'), portal_user_id: portalUser.id, next_path: '/portal/', expires_at: now + 7 * DAY, created_at: now });

db.close();
console.log(JSON.stringify({ seeded: true, db: path, sign_in: DEV_ACCOUNT.email, portal_link: `http://localhost:8766/portal/auth?t=${portalToken}` }));
