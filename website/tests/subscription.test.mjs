import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { SOFTWARE_PRICE_USD, monthlySoftwareEstimate } from '../scripts/commercial-offer.mjs';
import { ROUTES, pageFile } from '../scripts/site-routes.mjs';

test('software estimates use the confirmed user price and refuse invalid counts', () => {
  assert.equal(SOFTWARE_PRICE_USD, 10);
  for (const [users, amount] of [[1,10],[10,100],[25,250],[50,500]]) assert.equal(monthlySoftwareEstimate(users), amount);
  for (const users of [0,-1,1.5,NaN,Infinity,'10',Number.MAX_SAFE_INTEGER]) assert.equal(monthlySoftwareEstimate(users), null);
});

test('built pricing, terms and intake agree with the subscription and hosting model', async () => {
  for (const locale of ['en','ar']) {
    const read = key => readFile(new URL(`../dist/client/${locale}/${key}/index.html`, import.meta.url), 'utf8');
    const pricing = await read('pricing');
    assert.ok(pricing.includes('id="pricing-users"'));
    assert.ok(pricing.includes(locale==='en'?'All apps included':'جميع التطبيقات مشمولة'));
    assert.ok(pricing.includes(locale==='en'?'paid directly to Google':'مباشرة إلى Google'));
    const terms = await read('terms');
    assert.ok(!terms.includes('do not establish a fixed price, a per-user billing model'));
    assert.ok(!terms.includes('لا تنشئ الأوصاف المنشورة سعرًا ثابتًا أو نموذج تسعير لكل مستخدم'));
    const demo = await read('demo');
    const form = demo.match(/<form\b[\s\S]*?<\/form>/)[0];
    assert.equal((form.match(/<input\b[^>]*\brequired=""/g)||[]).length,3);
    assert.ok(!/<textarea[^>]*\brequired/.test(form));
    // R14 (owner, 15 November 2026): optional country and company size help qualify the call;
    // phone and role stay off the form, and only name, work email and company are required.
    assert.ok(!form.includes('enquiry-phone')&&!form.includes('enquiry-role'));
    assert.ok(form.includes('id="enquiry-country"')&&form.includes('id="enquiry-size"'));
    assert.ok(!/<select[^>]*\brequired/.test(form));
    const resources = await read('resources');
    assert.ok(resources.includes(`/downloads/jakh-valuation-checklist-${locale}.html`));
    assert.ok(!resources.includes('id="resource-email"'));
  }
  for (const route of ROUTES) {
    const body = await readFile(new URL(`../dist/client/${pageFile(route)}`,import.meta.url),'utf8');
    assert.ok(!body.includes('Annual support is 30% of the software licence value'), route.path);
    assert.ok(!body.includes('تبلغ رسوم الدعم السنوي 30% من قيمة ترخيص البرنامج'), route.path);
  }
});
