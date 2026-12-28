// Referral partner programme (owner, 3 December 2026): pages, forms, commission rules and intake.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { pageById, pageFile } from '../scripts/site-routes.mjs';
import { validateEnquiry } from '../server/enquiries.mjs';
import { PARTNER_AGREEMENT_VERSION, preparePartnerMessage, prepareReferralMessage } from '../src/enquiry-client.mjs';

const built = async id => readFile(new URL(`../dist/client/${pageFile(pageById(id))}`, import.meta.url), 'utf8');
const base = { name: 'Sample Person', email: 'person@example.com', language: 'en', website: '' };

test('partner pages exist in English and Arabic and pair with each other', () => {
  for (const key of ['partners', 'partner-agreement']) {
    assert.ok(pageById(`en.${key}`) && pageById(`ar.${key}`), key);
  }
  assert.equal(pageById('en.partner-agreement').path, '/en/partners/agreement/');
});

test('the built partner page states the owner rules and links the agreement', async () => {
  const en = await built('en.partners');
  for (const text of ['20%', 'Excluding VAT', 'after any discount', 'subscription fees actually received', 'First year only', 'Renewals and later years are not included',
    'Implementation, set-up', 'fully paid its first year', 'Bank and transfer charges are on the partner’s side', '/en/partners/agreement/',
    'Apply to become a partner', 'Register a referral']) assert.ok(en.includes(text), text);
  const ar = await built('ar.partners');
  for (const text of ['20%', 'دون ضريبة القيمة المضافة', 'السنة الأولى فقط', 'يتحمّل الشريك رسوم البنك', '/ar/partners/agreement/']) assert.ok(ar.includes(text), text);
});

test('the worked example comes from the published Team pack: 12 months of $250 and 20% of it', async () => {
  const en = await built('en.partners');
  assert.ok(en.includes('$3,000') && en.includes('$600'));
});

test('the agreement shows its version and the same rules in both languages', async () => {
  const en = await built('en.partner-agreement'), ar = await built('ar.partner-agreement');
  assert.ok(en.includes(PARTNER_AGREEMENT_VERSION.label[0]) && ar.includes(PARTNER_AGREEMENT_VERSION.label[1]));
  for (const text of ['first 12 months', 'actually received by JAKH', 'first eligible registration accepted by JAKH', 'excluding VAT', 'within 30 days', 'six months', 'laws of the United Arab Emirates']) assert.ok(en.includes(text), text);
  assert.equal((en.match(/<h2>/g) || []).length, (ar.match(/<h2>/g) || []).length);
});

test('no recipient address or owner contact appears on the partner pages', async () => {
  for (const id of ['en.partners', 'ar.partners', 'en.partner-agreement', 'ar.partner-agreement']) {
    const html = await built(id);
    assert.ok(!/mailto:|@gmail\.com|@yahoo\./i.test(html), id);
  }
});

test('the server accepts a partner application without a company and a referral with one', () => {
  const partner = validateEnquiry({ ...base, type: 'partner', market: 'egypt', company: '', message: preparePartnerMessage({ joiningAs: 'individual', country: 'Algeria' }) });
  assert.equal(partner?.type, 'partner');
  assert.equal(validateEnquiry({ ...base, type: 'referral', company: '', message: prepareReferralMessage({ partnerName: 'P', partnerEmail: 'p@example.com' }) }), null);
  const referral = validateEnquiry({ ...base, type: 'referral', company: 'Example Contracting', message: prepareReferralMessage({ partnerName: 'Partner Name', partnerEmail: 'partner@example.com', users: '25' }) });
  assert.equal(referral?.company, 'Example Contracting');
});

test('form messages carry the partner, the agreement version and the client permission', () => {
  const application = preparePartnerMessage({ joiningAs: 'company', country: 'Algeria', about: 'I know contractors.' });
  assert.match(application, /Joining as: A company/);
  assert.match(application, /Country: Algeria/);
  assert.match(application, new RegExp(`version ${PARTNER_AGREEMENT_VERSION.number.replace('.', '\\.')}`));
  assert.match(application, /I know contractors\.$/);
  const referral = prepareReferralMessage({ partnerName: ' Partner Name ', partnerEmail: 'partner@example.com', country: '', users: '40' });
  assert.match(referral, /^Referral registered by partner: Partner Name <partner@example\.com>/);
  assert.match(referral, /Expected users: 40/);
  assert.doesNotMatch(referral, /Client country/);
  assert.match(referral, /agreed to be contacted/);
});
