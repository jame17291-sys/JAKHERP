// The free ready answers of "Ask JAKH" (owner, 3 December 2026): every topic in English and Arabic, every link a real
// page, prices from the price list, nothing the owner has ruled out, and a type-ahead that finds the right answer.
import assert from 'node:assert/strict';
import test from 'node:test';
import { WORKFLOW_SEARCH_CASES, WORKFLOW_SEARCH_VARIANTS } from './workflow-search-cases.mjs';
import { FAQ_TOPICS, searchFaq } from '../src/chat-faq.js';
import { answerBlocks, inlineParts } from '../src/chat-format.mjs';
import { readFileSync } from 'node:fs';
import { USER_PACKS } from '../scripts/commercial-offer.mjs';

const all = FAQ_TOPICS.flatMap(topic => topic.questions.map(item => ({ topic, item })));
const LINK = /\[([^\]]+)\]\(([^)\s]+)\)/g;

test('every topic and answer is in English and Arabic, with unique ids', () => {
  assert.ok(FAQ_TOPICS.length >= 8);
  assert.equal(new Set(FAQ_TOPICS.map(topic => topic.id)).size, FAQ_TOPICS.length);
  for (const topic of FAQ_TOPICS) {
    assert.equal(topic.title.length, 2);
    assert.match(topic.title[1], /[؀-ۿ]/, topic.id);
    assert.equal(new Set(topic.questions.map(item => item.id)).size, topic.questions.length, topic.id);
    for (const item of topic.questions) {
      const name = `${topic.id}/${item.id}`;
      assert.match(item.q[1], /[؀-ۿ]/, name); assert.match(item.a[1], /[؀-ۿ]/, name);
      assert.doesNotMatch(item.a[0], /[؀-ۿ]/, name);
      // Same links, in the same order, in both languages.
      assert.deepEqual([...item.a[1].matchAll(LINK)].map(match => match[2]), [...item.a[0].matchAll(LINK)].map(match => match[2]), name);
      assert.ok(item.k.length > 10, name);
    }
  }
});

test('every link in a ready answer is a real page, kept in both languages', () => {
  for (const { topic, item } of all) for (const [at, locale] of [[0, 'en'], [1, 'ar']]) {
    const links = [...item.a[at].matchAll(LINK)];
    assert.ok(links.length > 0, `${topic.id}/${item.id} links to a page`);
    for (const block of answerBlocks(item.a[at])) for (const text of block.list ? block.items : [block.text]) {
      for (const part of inlineParts(text, locale)) if (part.link) assert.ok(part.href?.startsWith(`/${locale}/`), `${topic.id}/${item.id}: ${part.href}`);
    }
    // A link that is not a real page would show as plain text: count that none were dropped.
    const kept = answerBlocks(item.a[at]).flatMap(block => block.list ? block.items : [block.text]).flatMap(text => inlineParts(text, locale)).filter(part => part.href);
    assert.equal(kept.length, links.length, `${topic.id}/${item.id} (${locale})`);
  }
});

test('prices come from the price list', () => {
  const cost = all.find(({ item }) => item.id === 'cost').item;
  for (const pack of USER_PACKS.filter(item => item.price)) {
    assert.ok(cost.a[0].includes(`$${pack.price.toLocaleString('en-US')} a month`), pack.id);
    assert.ok(cost.a[1].includes(`${pack.price.toLocaleString('en-US')} دولار شهرياً`), pack.id);
  }
});

test('commission FAQ shows the approved terms in both languages', () => {
  const { item } = all.find(({ topic, item }) => topic.id === 'partners' && item.id === 'commission');
  assert.match(item.a[0], /20% of first-year subscription fees JAKH actually receives.*after discounts and excluding VAT/);
  assert.match(item.a[1], /20% من رسوم اشتراك السنة الأولى.*بعد الخصومات ودون ضريبة القيمة المضافة/);
  for (const answer of item.a) {
    assert.match(answer, /partners\/agreement\//);
    assert.doesNotMatch(answer, /\$/);
  }
});

test('no platform name, private contact details or people details', () => {
  const platform = new RegExp(['o', 'doo'].join(''), 'i');
  for (const { topic, item } of all) for (const text of [...item.q, ...item.a, item.k, ...topic.title]) {
    assert.doesNotMatch(text, platform);
    assert.doesNotMatch(text, /@|gmail|whatsapp\.com|\+971|\+966/i);
  }
});

test('typing finds the matching ready answer, in English and Arabic', () => {
  const top = query => searchFaq(query)[0]?.item.id;
  const cases = {
    'how much does it cost': 'cost', 'pric': 'cost', 'كم السعر': 'cost',
    'payroll wps': 'payroll', 'الرواتب': 'payroll', 'annual leave': 'leave',
    'retention': 'certificates', 'المستخلصات': 'certificates',
    'zatca': 'saudi', 'السعودية': 'saudi', 'arabic': 'arabic',
    'book a demo': 'demo', 'import from excel': 'excel', 'how long to go live': 'implementation',
    'referral partner': 'how', 'commission': 'commission', 'resell': 'resell', 'عمولة': 'commission',
    'plant maintenance': 'plant', 'chatgpt': 'ai', 'hosting': 'hosting', 'consultant portal': 'portals',
  };
  for (const [query, id] of Object.entries(cases)) assert.equal(top(query), id, query);
  assert.deepEqual(searchFaq(''), []);
  assert.deepEqual(searchFaq('the of and'), []);
  assert.ok(searchFaq('anything').length <= 3);
});

// Articles added to the ERP on 29 December 2026. The public site describes them once that ERP version is live:
// add their answers to src/chat-faq.js with the next website release after it, and empty this list.
const NOT_YET_PUBLIC = ['correspondence', 'health-check', 'payroll', 'people-care', 'project-stock', 'receiving-quality'];

test('public workflow summaries cover the maintained handbook and show up in search', () => {
  const handbook = JSON.parse(readFileSync(new URL('../../addons/jakh_core/data/documentation/handbook.json', import.meta.url), 'utf8'));
  assert.deepEqual(all.filter(({ topic }) => topic.id.startsWith('workflow-')).map(({ item }) => item.source).sort(),
    handbook.articles.map(article => article.key).filter(key => !NOT_YET_PUBLIC.includes(key)).sort());
  for (const key of NOT_YET_PUBLIC) assert.ok(handbook.articles.some(article => article.key === key), key);
  for (const [query, id] of [
    ['book a demo about subscription pricing', 'demo'], ['أريد عرض توضيحي عن أسعار الاشتراك', 'demo'],
    ['calculate commission after discount', 'commission'], ['احسب العمولة بعد الخصم', 'commission'],
    ['record a partial stock receipt', 'partial-receipt'], ['كيف أسجل استلام جزئي في المخزن', 'partial-receipt'],
    ['import a Primavera P6 schedule', 'schedule-import'], ['استيراد جدول زمني من بريمافيرا', 'schedule-import'],
  ]) assert.equal(searchFaq(query)[0]?.item.id, id, query);
});

test('P6 file and format searches put the schedule answer ahead of broader integration results', () => {
  for (const query of [
    'What should I validate in a Primavera P6 XER file before importing it?',
    'كيف أراجع ملف XER من Primavera P6 قبل الاستيراد؟',
    'How do I check a P6 file before import?',
    'كيف أراجع ملف P6 قبل الاستيراد؟',
    'كيف أراجع ملف XER قبل استيراده؟',
  ]) assert.equal(searchFaq(query)[0]?.item.id, 'schedule-import', query);
  for (const query of [
    'How should I validate an external P6 integration event?',
    'ماذا أراجع قبل استيراد حدث من تكامل P6؟',
  ]) assert.equal(searchFaq(query)[0]?.item.id, 'integration', query);
});

test('specific procurement and certificate workflows outrank general answers in English and Arabic', () => {
  for (const [id, queries] of [
    ['partial-receipt', ['What should I check before validating a partial goods receipt from a purchase order?',
      'كيف أراجع استلام البضاعة قبل اعتمادها على أمر الشراء؟', 'استلام المواد في المستودع على أمر الشراء']],
    ['requisition', ['What should I check before submitting a purchase requisition for project materials?',
      'ماذا أراجع قبل اعتماد طلب شراء لمواد المشروع؟', 'أين أسجل طلب المواد قبل الموافقة عليه؟']],
    ['payment-certificate', ['What should I check before submitting an interim payment certificate for project work?',
      'What should I review before preparing an IPC for a contractor project?', 'ماذا أراجع قبل اعتماد مستخلص دفع مرحلي؟',
      'كيف أجهز مستخلصًا مرحليًا قبل الموافقة؟']],
    ['subcontract-service', ['How do I prepare a subcontractor payment certificate?', 'كيف أعد مستخلص دفع لمقاول الباطن؟']],
    ['procurement', ['How do procurement and stores work?', 'كيف تعمل المشتريات والمخازن؟']],
    ['certificates', ['How do certificates, variations and retention work?', 'كيف تعمل المستخلصات والتغييرات والمحتجزات؟']],
  ]) {
    for (const query of queries) assert.equal(searchFaq(query)[0]?.item.id, id, query);
  }
});

test('every ERP workflow comes first for its English and Arabic title and a visitor paraphrase', () => {
  const workflows = all.filter(({ topic }) => topic.id.startsWith('workflow-')).map(({ item }) => item);
  assert.deepEqual(WORKFLOW_SEARCH_CASES.map(([id]) => id).sort(), workflows.map(({ id }) => id).sort());
  for (const [id, ...paraphrases] of WORKFLOW_SEARCH_CASES) {
    const { q } = workflows.find(item => item.id === id);
    for (const query of [...q, ...paraphrases]) assert.equal(searchFaq(query)[0]?.item.id, id, query);
  }
});

test('all ERP workflows come first for alternative wording and common typos in both languages', () => {
  assert.deepEqual(WORKFLOW_SEARCH_VARIANTS.map(([id]) => id).sort(), WORKFLOW_SEARCH_CASES.map(([id]) => id).sort());
  for (const [id, ...queries] of WORKFLOW_SEARCH_VARIANTS) {
    assert.equal(queries.length, 4, id);
    for (const query of queries) assert.equal(searchFaq(query)[0]?.item.id, id, query);
  }
  assert.deepEqual(searchFaq('xzqz'), []);
  assert.equal(searchFaq('What do I check before posting an invoice in my active company?')[0]?.item.id, 'invoice');
});
