// Website R23 (owner, 15 December 2026): "Company name JAKH enterprises"; hosting is the customer's, with reference
// requirements; titles target what buyers search ("JAKH" is a made-up word nobody searches); demos are 45 minutes.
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

test('pricing lists the customer-managed hosting requirements in both languages', async () => {
  for (const locale of ['en', 'ar']) {
    const html = await read(ROUTES.find(route => route.locale === locale && route.kind === 'pricing'));
    const section = html.match(/<section class="container hosting-explanation" id="hosting">[\s\S]*?<\/section>/)[0];
    assert.equal(section.match(/<dt>/g).length, 8);
    for (const word of locale === 'en' ? ['Server', 'Storage', 'Speed', 'Location', 'Backups', 'Cost'] : ['الخادم', 'التخزين', 'السرعة', 'الموقع', 'النسخ الاحتياطية', 'التكلفة'])
      assert.ok(section.includes(`<dt>${word}</dt>`), word);
    assert.match(section, locale === 'en' ? /owns the server and its data/ : /وتملك الخادم وبياناته/);
  }
});

test('no page says Google Cloud hosting is paid to Google, except the privacy note on where this website runs', async () => {
  for (const route of ROUTES) {
    const html = await read(route);
    assert.doesNotMatch(html, /paid directly to Google|paid to Google|تُدفع مباشرة إلى Google|مباشرة إلى Google/, route.path);
    if (route.kind !== 'privacy') assert.doesNotMatch(html, /Google Cloud hosting|استضافة Google Cloud/, route.path);
  }
});

test('titles lead with buyer search terms, stay short and demos are 45 minutes', async () => {
  const byId = Object.fromEntries(ROUTES.map(route => [route.id, route]));
  assert.match(byId['en.home'].title, /^Construction ERP Software for UAE & Saudi Contractors/);
  assert.match(byId['ar.home'].title, /^برنامج مقاولات ومحاسبة/);
  assert.match(byId['en.workflow.cost-control-finance-reporting'].title, /^Construction Accounting/);
  assert.match(byId['ar.workflow.cost-control-finance-reporting'].title, /^برنامج محاسبة مقاولات/);
  for (const route of ROUTES) {
    const html = await read(route);
    const title = html.match(/<title>([^<]*)<\/title>/)[1].replace(/&amp;/g, '&');
    if (route.locale === 'en') assert.ok(title.length <= 62, `${route.path} ${title.length}`);
    assert.ok(route.description.length <= 171, route.path);
    assert.doesNotMatch(html, /30-minute|30 minutes|30-Minute|30 دقيقة/, route.path);
  }
});
