import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { LOWEST_PACK_RATE_USD, PACK_MAX_USERS, SOFTWARE_PRICE_USD, USER_PACKS, monthlySoftwareEstimate, packQuote } from '../scripts/commercial-offer.mjs';
import { ROUTES, pageFile } from '../scripts/site-routes.mjs';

test('user packs (owner, 15 November 2026: $12, $10, $8, $6) bill the cheapest pack and refuse invalid counts', () => {
  assert.equal(SOFTWARE_PRICE_USD, 12);
  assert.equal(LOWEST_PACK_RATE_USD, 6);
  assert.equal(PACK_MAX_USERS, 250);
  assert.deepEqual(USER_PACKS.map(pack => [pack.users, pack.price, pack.rate]), [[10,null,12],[25,250,10],[100,800,8],[250,1500,6]]);
  for (const [users, amount, pack] of [[1,12,'starter'],[10,120,'starter'],[20,240,'starter'],[21,250,'team'],[25,250,'team'],[30,300,'team'],
    [60,600,'team'],[79,790,'team'],[80,800,'company'],[100,800,'company'],[150,1200,'company'],[187,1496,'company'],[188,1500,'group'],[250,1500,'group']]) {
    assert.equal(monthlySoftwareEstimate(users), amount);
    assert.equal(packQuote(users).pack.id, pack);
  }
  // Adding a user never lowers the monthly bill.
  let previous = 0;
  for (let users = 1; users <= PACK_MAX_USERS; users++) {
    const total = monthlySoftwareEstimate(users);
    assert.ok(total >= previous, `${users} users`);
    previous = total;
  }
  assert.deepEqual(packQuote(251), { contact: true });
  assert.equal(monthlySoftwareEstimate(251), null);
  for (const users of [0,-1,1.5,NaN,Infinity,'10',Number.MAX_SAFE_INTEGER]) assert.equal(monthlySoftwareEstimate(users), null);
});

test('built pricing, terms and intake agree with the subscription and hosting model', async () => {
  for (const locale of ['en','ar']) {
    const read = key => readFile(new URL(`../dist/client/${locale}/${key}/index.html`, import.meta.url), 'utf8');
    const pricing = await read('pricing');
    assert.ok(pricing.includes('id="pricing-users"'));
    assert.ok(pricing.includes(locale==='en'?'All apps included':'جميع التطبيقات مشمولة'));
    assert.ok(pricing.includes(locale==='en'?'Google bills your company directly for the server, and JAKH runs it.':'تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله.'));
    assert.ok(pricing.includes('id="hosting"'));
    const terms = await read('terms');
    assert.ok(!terms.includes('do not establish a fixed price, a per-user billing model'));
    assert.ok(!terms.includes('لا تنشئ الأوصاف المنشورة سعرًا ثابتًا أو نموذج تسعير لكل مستخدم'));
    const demo = await read('demo');
    const form = demo.match(/<form\b[\s\S]*?<\/form>/)[0];
    assert.equal((form.match(/<input\b[^>]*\brequired=""/g)||[]).length,3);
    assert.ok(!/<textarea[^>]*\brequired/.test(form));
    // R14 (owner, 15 November 2026): optional country and company size help qualify the call;
    // role stays off the form, and only name, work email and company are required.
    // R37 (owner's choice, 29 December 2026): an optional phone or WhatsApp number and a preferred day.
    const phone=form.match(/<input\b[^>]*id="enquiry-phone"[^>]*>/)[0];
    for(const part of ['name="phone"','type="tel"','maxLength="40"'])assert.ok(phone.includes(part),phone);
    assert.equal((form.match(/<select id="enquiry-day"[\s\S]*?<\/select>/)[0].match(/<option/g)).length,7);
    assert.ok(!form.includes('enquiry-role'));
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
