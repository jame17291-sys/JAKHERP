// Website R23 (owner, 15 December 2026): "Company name JAKH enterprises"; reference hosting requirements;
// since 17 December 2026 the customer pays Google and JAKH runs the server (owner: "amend to this recommendation"); titles target what buyers search ("JAKH" is a made-up word nobody searches); demos are 45 minutes.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { ROUTES } from '../scripts/site-routes.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const read = route => readFile(join(dist, route.path.slice(1), 'index.html'), 'utf8');
const data = html => JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1])['@graph'];

test('every page names JAKH Enterprises as the organisation and in the footer, without inventing details', async () => {
  for (const route of ROUTES) {
    const html = await read(route);
    const org = data(html).find(item => item['@type'] === 'Organization');
    assert.equal(org.name, 'JAKH Enterprises', route.path);
    assert.deepEqual(org.alternateName, ['JAKH', 'JAKH ERP']);
    for (const field of ['legalName', 'address', 'telephone', 'email', 'taxID', 'founder', 'foundingDate']) assert.ok(!(field in org), field);
    assert.match(html, /© 2026 JAKH Enterprises\./, route.path);
  }
});

test('pricing lists the hosting requirements and the JAKH-run server model in both languages', async () => {
  for (const locale of ['en', 'ar']) {
    const html = await read(ROUTES.find(route => route.locale === locale && route.kind === 'pricing'));
    const section = html.match(/<section class="container hosting-explanation" id="hosting">[\s\S]*?<\/section>/)[0];
    assert.equal(section.match(/<dt>/g).length, 8);
    for (const word of locale === 'en' ? ['Server', 'Storage', 'Speed', 'Location', 'Backups', 'Cost'] : ['الخادم', 'التخزين', 'السرعة', 'الموقع', 'النسخ الاحتياطية', 'التكلفة'])
      assert.ok(section.includes(`<dt>${word}</dt>`), word);
    assert.match(section, locale === 'en' ? /You pay Google\. JAKH runs your server\./ : /تدفع لـ Google، وتشغّل JAKH خادم شركتك\./);
    assert.match(section, locale === 'en' ? /Access to the server itself stays with JAKH/ : /يبقى الدخول إلى الخادم نفسه لدى JAKH/);
    assert.match(section, locale === 'en' ? /Your data stays yours/ : /بياناتك ملك لك/);
    // The starting size (owner, 29 December 2026), the same as in deploy/CUSTOMER-SERVER-RUNBOOK.md.
    for (const size of ['4 vCPU', '16 GB', '100 GB']) assert.ok(section.includes(size), `${locale}: ${size}`);
    assert.doesNotMatch(section, /2 vCPU|\b8 GB|\b50 GB/, locale);
  }
});

test('no page says the customer holds the server or that JAKH installs on the customer\'s own server', async () => {
  for (const route of ROUTES) {
    const html = await read(route);
    assert.doesNotMatch(html, /owns the server|holds the (?:hosting|server) account|in your own account|install JAKH on your server|Your server, your bill|another provider is reviewed/, route.path);
    assert.doesNotMatch(html, /وتملك الخادم|تملك شركتك حساب (?:الاستضافة|الخادم)|الاستضافة في حساب شركتك|نثبّت JAKH على خادمك|خادمك وفاتورتك|أي مزوّد آخر/, route.path);
    if (route.kind !== 'privacy') assert.doesNotMatch(html, /Google Cloud hosting|استضافة Google Cloud/, route.path);
  }
});

test('titles lead with buyer search terms, stay short and demos are 45 minutes', async () => {
  const byId = Object.fromEntries(ROUTES.map(route => [route.id, route]));
  assert.match(byId['en.home'].title, /^Construction ERP for UAE & Saudi Arabia/);
  assert.match(byId['ar.home'].title, /^برنامج مقاولات للإمارات والسعودية \|/);
  assert.match(byId['en.workflow.cost-control-finance-reporting'].title, /^Construction Accounting/);
  assert.match(byId['ar.workflow.cost-control-finance-reporting'].title, /^برنامج محاسبة مقاولات/);
  for (const route of ROUTES) {
    const html = await read(route);
    const title = html.match(/<title>([^<]*)<\/title>/)[1].replace(/&amp;/g, '&');
    if (route.locale === 'en') assert.ok(title.length <= 63, `${route.path} ${title.length}`);
    assert.ok(route.description.length <= 171, route.path);
    assert.doesNotMatch(html, /30-minute|30 minutes|30-Minute|30 دقيقة/, route.path);
  }
});
