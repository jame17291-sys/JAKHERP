// The free ready answers of "Ask JAKH" (owner, 3 December 2026): every topic in English and Arabic, every link a real
// page, prices from the price list, nothing the owner has ruled out, and a type-ahead that finds the right answer.
import assert from 'node:assert/strict';
import test from 'node:test';
import { FAQ_TOPICS, searchFaq } from '../src/chat-faq.js';
import { answerBlocks, inlineParts } from '../src/chat-format.mjs';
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
  const team = USER_PACKS.find(item => item.id === 'team');
  const commission = all.find(({ item }) => item.id === 'commission').item;
  assert.ok(commission.a[0].includes(`$${(team.price * 12 * 0.2).toLocaleString('en-US')}`));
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
