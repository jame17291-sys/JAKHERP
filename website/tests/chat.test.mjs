// Website assistant (owner, 3 December 2026): answer formatting, links, the privacy notice and the knowledge.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { pageById, pageFile } from '../scripts/site-routes.mjs';
import { relevantKnowledge } from '../server/chat.mjs';
import { pageText } from '../scripts/build-chat-knowledge.mjs';
import { answerBlocks, inlineParts, safeChatHref } from '../src/chat-format.mjs';

test('answer links go only to real pages of this site or the demo ERP', () => {
  assert.equal(safeChatHref('/en/pricing/', 'en'), '/en/pricing/');
  assert.equal(safeChatHref('/en/pricing', 'en'), '/en/pricing/');
  assert.equal(safeChatHref('https://jakh.net/en/partners/agreement/', 'en'), '/en/partners/agreement/');
  assert.equal(safeChatHref('/en/partners/', 'ar'), '/ar/partners/', 'an Arabic answer links the Arabic page');
  assert.equal(safeChatHref('https://demo.jakh.net/web/login', 'en'), 'https://demo.jakh.net/web/login');
  for (const href of ['/en/no-such-page/', 'https://evil.example/en/pricing/', 'javascript:alert(1)', '//evil.example/x', 'http://demo.jakh.net/']) {
    assert.equal(safeChatHref(href, 'en'), null, href);
  }
});

test('answers keep bold and safe links; anything else stays plain text', () => {
  assert.deepEqual(inlineParts('See **Pricing** at [Pricing](/en/pricing/) or [this](https://evil.example/).', 'en'), [
    { text: 'See ' }, { bold: 'Pricing' }, { text: ' at ' }, { link: 'Pricing', href: '/en/pricing/' }, { text: ' or ' }, { text: 'this' }, { text: '.' },
  ]);
  assert.deepEqual(inlineParts('<img src=x onerror=alert(1)>', 'en'), [{ text: '<img src=x onerror=alert(1)>' }]);
  assert.deepEqual(answerBlocks('First line\ncontinues.\n\n- one\n- two\n1. a\n## Heading'), [
    { text: 'First line continues.' }, { list: true, ordered: false, items: ['one', 'two', 'a'] }, { text: 'Heading' },
  ]);
});

test('the privacy notice explains the assistant in English and Arabic', async () => {
  const en = await readFile(new URL(`../dist/client/${pageFile(pageById('en.privacy'))}`, import.meta.url), 'utf8');
  const ar = await readFile(new URL(`../dist/client/${pageFile(pageById('ar.privacy'))}`, import.meta.url), 'utf8');
  assert.match(en, /The website assistant \(chat\)/);
  assert.match(en, /sent to Cloudflare Workers AI/);
  assert.match(en, /stay in your browser: nothing is sent/);
  assert.match(en, /JAKH does not save chat conversations/);
  assert.match(en, /Last updated: 30 December 2026/);
  assert.match(ar, /مساعد الموقع \(المحادثة\)/);
  assert.match(ar, /آخر تحديث: 30 ديسمبر 2026/);
});

test('the built knowledge covers every English page and approved FAQ answers, and stays private', async () => {
  const knowledge = await readFile(new URL('../dist/chat/knowledge.txt', import.meta.url), 'utf8');
  for (const path of ['/en/', '/en/pricing/', '/en/partners/', '/en/partners/agreement/', '/en/people-payroll/']) assert.ok(knowledge.includes(`=== PAGE ${path} ===`), path);
  assert.match(knowledge, /Introduce a contractor\. Earn 20% commission on their subscription\./);
  assert.match(knowledge, /^PUBLIC_WEBSITE_FAQ_ONLY_V1/);
  assert.match(knowledge, /=== FAQ partners\/commission ===/);
  assert.match(knowledge, /=== PAGE \/ar\/platform\/ ===/);
  assert.match(knowledge, /=== FAQ workflow-supply\/partial-receipt ===/);
  assert.doesNotMatch(knowledge, /board\.board|mail\.activity|"reviewed_on"/);
  assert.doesNotMatch(knowledge, /## JAKH ERP handbook/);
  assert.doesNotMatch(knowledge, new RegExp(['o', 'doo'].join(''), 'i'));
  assert.doesNotMatch(knowledge, /@gmail\.com|ERPJAKH/i, 'no private mailbox');
  await assert.rejects(readFile(new URL('../dist/client/chat/knowledge.txt', import.meta.url)), 'the knowledge is not a public file');
  assert.equal(pageText('<main><h2>Title</h2><p>One &amp; two</p><a href="/en/x/">X</a><script>bad()</script></main>'), '## Title\nOne & two X (/en/x/)');
});

test('bilingual functional questions retrieve the corresponding handbook summary first', async () => {
  const knowledge = await readFile(new URL('../dist/chat/knowledge.txt', import.meta.url), 'utf8');
  for (const [question, reference] of [
    ['How do I record a partial delivery in stores?', 'workflow-supply/partial-receipt'],
    ['كيف أسجل استلام جزئي في المخزن؟', 'workflow-supply/partial-receipt'],
    ['Where do I check VAT before posting an invoice?', 'workflow-finance/invoice'],
    ['أين أراجع ضريبة القيمة المضافة قبل ترحيل فاتورة المورد؟', 'workflow-finance/invoice'],
  ]) assert.ok(relevantKnowledge(knowledge, question).startsWith('=== FAQ ' + reference + ' ==='), question);
});
