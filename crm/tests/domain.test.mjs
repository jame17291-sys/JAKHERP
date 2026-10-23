import assert from 'node:assert/strict';
import { test } from 'node:test';
import { replyDueAt, dubaiDate, toUsdCents } from '../server/domain.mjs';
import { cleanSubmission } from '../server/intake.mjs';
import { validateEnquiry } from '../../website/server/enquiries.mjs';
import { submission } from './helpers.mjs';

// 23 October 2026 is a Friday. UAE time is UTC+4.
test('a reply is due one working day later; the UAE weekend is Saturday and Sunday', () => {
  assert.equal(replyDueAt('2026-10-22T06:00:00.000Z'), '2026-10-23T06:00:00.000Z', 'Thursday → Friday');
  assert.equal(replyDueAt('2026-10-23T06:00:00.000Z'), '2026-10-26T06:00:00.000Z', 'Friday → Monday');
  assert.equal(replyDueAt('2026-10-24T06:00:00.000Z'), '2026-10-26T06:00:00.000Z', 'Saturday → Monday');
  assert.equal(replyDueAt('2026-10-25T06:00:00.000Z'), '2026-10-26T06:00:00.000Z', 'Sunday → Monday');
  assert.equal(replyDueAt('2026-10-23T21:30:00.000Z'), '2026-10-25T21:30:00.000Z', 'Saturday 01:30 UAE → Monday 01:30 UAE');
});

test('dates are UAE dates', () => {
  assert.equal(dubaiDate(Date.parse('2026-10-23T20:30:00Z')), '2026-10-24');
  assert.equal(dubaiDate(Date.parse('2026-10-23T19:59:00Z')), '2026-10-23');
});

test('AED converts to USD at 3.6725', () => {
  assert.equal(toUsdCents(36725, 'AED'), 10000);
  assert.equal(toUsdCents(700, 'USD'), 700);
});

test('everything the website accepts, JAKH CRM accepts too', () => {
  const samples = [
    submission(), submission({ type: 'contact', contactTopic: 'support', role: '', companySize: '' }),
    submission({ type: 'resource', company: '', phone: '' }), submission({ language: 'ar', name: 'نموذج', message: 'رسالة نموذجية للاختبار فقط.' }),
  ];
  for (const sample of samples) {
    const { submissionId, ...form } = sample;
    const website = validateEnquiry({ ...form, website: '' });
    assert.ok(website, 'the website accepts the sample');
    const crm = cleanSubmission({ ...website, submissionId });
    assert.ok(crm, `JAKH CRM accepts ${sample.type}`);
    assert.equal(crm.email, website.email);
    assert.equal(crm.message, website.message);
  }
  assert.equal(cleanSubmission({ ...submission(), submissionId: undefined }), null, 'the submission ID is required');
});

test('quotation totals: per month, per billing period, one-off, first term and tax', async () => {
  const { quoteTotals } = await import('../server/domain.mjs');
  const totals = quoteTotals({ billing_cycle: 'annual', term_months: 12, tax_bp: 500 }, [
    { frequency: 'monthly', quantity: 40, unit_cents: 700, discount_bp: 0 },
    { frequency: 'once', quantity: 1, unit_cents: 800000, discount_bp: 2500 },
  ]);
  assert.equal(totals.monthly_cents, 28000);
  assert.equal(totals.per_period_cents, 28000 * 12);
  assert.equal(totals.once_cents, 600000);
  assert.equal(totals.subtotal_cents, 28000 * 12 + 600000);
  assert.equal(totals.tax_cents, Math.round((28000 * 12 + 600000) * 0.05));
  assert.equal(totals.total_cents, totals.subtotal_cents + totals.tax_cents);
});
