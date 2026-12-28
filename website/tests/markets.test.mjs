import test from 'node:test';
import assert from 'node:assert/strict';
import { firstTouch } from '../src/attribution.mjs';
import { entryNote, validateEnquiry, spamReasons } from '../server/enquiries.mjs';

test('tab attribution expires and drops private parameters and external paths', () => {
  const browser = { location: new URL('https://jakh.net/ar/egypt/?utm_campaign=مصر&email=x&utm_medium=user@example.org'),
    document: { referrer: 'https://www.google.com/search?q=private' }, sessionStorage: new Map() };
  browser.sessionStorage.getItem = browser.sessionStorage.get;
  browser.sessionStorage.setItem = browser.sessionStorage.set;
  const entry = firstTouch(browser, 1);
  assert.deepEqual(entry, { landing: '/ar/egypt/', referrer: 'www.google.com', campaign: 'مصر' });
  browser.location = new URL('https://jakh.net/ar/demo/');
  browser.document.referrer = 'https://jakh.net/ar/egypt/';
  assert.deepEqual(firstTouch(browser, 5), entry);
  assert.equal(firstTouch(browser, 1800001).landing, '/ar/demo/');
  assert.equal(entryNote({ landing: '/en/?token=private' }), '');
  assert.equal(entryNote({ landing: '/en/', source: 'a\nb', referrer: 'evil.org/path' }), '\n\nWebsite visit (unverified) · Landing /en/');
  assert.equal(firstTouch({}), undefined);
});

for (const language of ['ar','en']) test('partner qualification and reversible spam flags ' + language, () => {
  const data = { language, name: 'Test Partner', email: 'test@example.org', type: 'partner',
    message: 'Country: Ghana\nApplication to join', market: 'egypt' };
  assert.match(validateEnquiry(data).message, /^Referral market: Egypt\nCountry: Ghana/);
  for (const market of ['', null, 'unknown', ['egypt']]) assert.equal(validateEnquiry({ ...data, market }), null);
  const link = ' https://example.org';
  assert.deepEqual(spamReasons({ ...data, message: (language === 'ar' ? 'خدمات السيو' : 'SEO services') + link }, 17000), ['spam-words', 'promotion-link']);
  assert.deepEqual(spamReasons({ ...data, message: (language === 'ar' ? 'مشروعنا' : 'Our project') + link }, 17000), []);
});
