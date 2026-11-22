import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { LOWEST_PACK_RATE_USD, PACK_MAX_USERS, SOFTWARE_PRICE_USD, USER_PACKS, monthlySoftwareEstimate, packQuote } from '../scripts/commercial-offer.mjs';
import { ROUTES, pageFile, redirectFor } from '../scripts/site-routes.mjs';

// Not shown on the website since 22 November 2026; kept because OPS mirrors these packs.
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

// Owner, 22 November 2026: "hide pricing from the website fully, not to be mentioned anywhere".
// scripts/commercial-offer.mjs stays only as the reference OPS (crm/) checks its packs against; no
// page, download, metadata or structured data may show a price, a pack or a link to a pricing page.
const PRICE_WORDS = /\/pricing\/|pricing and hosting|see pricing|\$\s?\d|US\$|per user|user packs?|"offers"|"price":|priceCurrency|lowPrice|highPrice|دولار|باقات المستخدمين|باقة|الأسعار والاستضافة|أسعار JAKH|ما سعر JAKH/i;

test('no price, pack or pricing link appears on any built page, download or metadata', async () => {
  const hit = (text, where) => { const m = text.match(PRICE_WORDS); assert.equal(m, null, m && `${where}: …${text.slice(Math.max(0, m.index - 60), m.index + 60)}…`); };
  assert.equal(ROUTES.some(route => /pricing/.test(route.id + route.path + route.kind)), false);
  for (const route of ROUTES) {
    hit(`${route.title} ${route.description}`, route.id);
    hit(await readFile(new URL(`../dist/client/${pageFile(route)}`, import.meta.url), 'utf8'), route.path);
  }
  for (const file of ['sitemap.xml', 'robots.txt', 'downloads/jakh-cost-report-en.html', 'downloads/jakh-cost-report-ar.html', 'downloads/jakh-valuation-checklist-en.html', 'downloads/jakh-valuation-checklist-ar.html']) {
    hit(await readFile(new URL(`../dist/client/${file}`, import.meta.url), 'utf8'), file);
  }
  // Old bookmarks and search results land on the demo request page.
  for (const locale of ['en', 'ar']) for (const from of [`/${locale}/pricing`, `/${locale}/pricing/`, `/${locale}/pricing/index.html`]) assert.equal(redirectFor(from), `/${locale}/demo/`);
});

test('built terms and intake keep the agreed form and hosting wording', async () => {
  for (const locale of ['en','ar']) {
    const read = key => readFile(new URL(`../dist/client/${locale}/${key}/index.html`, import.meta.url), 'utf8');
    const terms = await read('terms');
    assert.ok(terms.includes('Google Cloud'));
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
