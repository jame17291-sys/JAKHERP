import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { test } from 'node:test';
import { createChatMiddleware, DEFAULT_MODEL, relevantKnowledge, validateConversation } from './chat.mjs';
const KNOWLEDGE = 'PUBLIC_WEBSITE_FAQ_ONLY_V1\n=== PAGE /en/pricing/ ===\nPricing is public.\n=== FAQ partners/commission ===\nCommission عمولة: 20% of first-year subscription fees actually received, excluding VAT.\n';
const ENV = { CHAT_AI_ENABLED: 'true', CLOUDFLARE_WORKERS_FREE: 'true', CLOUDFLARE_ACCOUNT_ID: 'a'.repeat(32), CLOUDFLARE_AI_TOKEN: 'test-' + 'x'.repeat(30) };
const question = (content = 'How do I get started?', extra = {}) => ({ messages: [{ role: 'user', content }], language: 'en', page: '/en/partners/', ...extra });
async function site(t, options = {}) {
  const requests = [];
  const middleware = createChatMiddleware({ env: ENV, knowledge: KNOWLEDGE, allowedOrigins: ['http://site.test'],
    fetchApi: async (url, request) => { requests.push({ url, body: JSON.parse(request.body) }); return Response.json({ choices: [{ message: { content: 'Book a guided demo. [Demo](/en/demo/)' } }] }); }, ...options });
  const server = createServer((req, res) => middleware(req, res, () => { res.writeHead(404); res.end(); }));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  const base = `http://127.0.0.1:${server.address().port}`;
  return { base, requests, ask: (body = question(), origin = 'http://site.test') => fetch(`${base}/api/chat`, { method: 'POST', headers: { origin, 'content-type': 'application/json' }, body: JSON.stringify(body) }) };
}
test('only verified Free configuration with public context enables AI; old keys cannot enable it', async t => {
  for (const options of [{ env: {} }, { env: { ANTHROPIC_API_KEY: 'x'.repeat(40) } }, { env: { ...ENV, CLOUDFLARE_WORKERS_FREE: 'false' } }, { env: { ...ENV, CHAT_AI_ENABLED: 'false' } }, { knowledge: 'Private handbook' }]) {
    const { base, ask, requests } = await site(t, options);
    assert.deepEqual(await (await fetch(`${base}/api/chat`)).json(), { available: false });
    assert.equal((await ask()).status, 503); assert.equal(requests.length, 0);
  }
});
test('requests use only Cloudflare, a fixed model and bounded public excerpts', async t => {
  const { base, ask, requests } = await site(t);
  assert.deepEqual(await (await fetch(`${base}/api/chat`)).json(), { available: true });
  const res = await ask(); assert.equal(res.status, 200);
  const lines = (await res.text()).trim().split('\n').map(JSON.parse);
  assert.match(lines[0].text, /guided demo/); assert.equal(lines.at(-1).type, 'done');
  assert.equal(requests.length, 1); const sent = requests[0];
  assert.equal(sent.url, `https://api.cloudflare.com/client/v4/accounts/${ENV.CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions`);
  assert.equal(sent.body.model, DEFAULT_MODEL); assert.equal(sent.body.max_tokens, 384);
  assert.match(sent.body.messages[0].content, /Public excerpts/); assert.equal(sent.body.stream, false);
});
test('quota pauses requests until reset with no retries or paid fallback', async t => {
  let calls = 0;
  const { ask } = await site(t, { fetchApi: async () => { calls++; return new Response('', { status: 429 }); } });
  assert.equal((await ask()).status, 429); assert.equal((await ask()).status, 429); assert.equal(calls, 1);
});
test('provider errors fail safely without leaking details', async t => {
  for (const fetchApi of [async () => new Response('', { status: 500 }), async () => { throw new Error('secret error'); }, async () => Response.json({})]) {
    const { ask } = await site(t, { fetchApi }); const res = await ask(); assert.equal(res.status, 503); assert.doesNotMatch(await res.text(), /secret error/);
  }
});
test('origin, input sizes, roles, per-visitor and daily limits guard usage', async t => {
  const { ask, requests } = await site(t, { env: { ...ENV, CHAT_DAILY_LIMIT: '2' } });
  assert.equal((await ask(question(), 'https://elsewhere.example')).status, 403);
  for (const bad of [{ messages: [] }, question('x'.repeat(1001)), question('ok', { language: 'fr' }), question('ok', { page: 'https://evil.example/' })]) assert.equal((await ask(bad)).status, 400);
  assert.equal((await ask()).status, 200); assert.equal((await ask()).status, 200); assert.equal((await ask()).status, 429); assert.equal(requests.length, 2);
  const limited = await site(t); for (let i=0;i<20;i++) assert.equal((await limited.ask()).status,200);
  assert.equal((await limited.ask()).status,429);
});
test('Arabic retrieval finds approved commission wording and stays bounded', () => {
  assert.match(relevantKnowledge(KNOWLEDGE, 'كيف تحتسب عمولة'), /20%/);
  assert.ok(relevantKnowledge(KNOWLEDGE.repeat(100), 'commission').length <= 6000);
  assert.equal(validateConversation(question()).messages[0].role, 'user');
  assert.equal(validateConversation({ messages: [{ role: 'assistant', content: 'Hi' }] }).error,'invalid');
});

test('commission calculations stay on approved copy, including monetary claims from the model', async t => {
  let calls = 0;
  const { ask } = await site(t, { fetchApi: async () => {
    calls++;
    return Response.json({ choices: [{ message: { content: 'The commission is $600 on $2,700.' } }] });
  } });
  for (const [prompt, language] of [
    ['How is referral commission calculated after a discount?', 'en'],
    ['كيف أحسب العمولة بعد الخصم؟', 'ar'],
  ]) {
    const response = await ask(question(prompt, { language }));
    assert.match(await response.text(), new RegExp('/' + language + '/partners/'));
  }
  assert.equal(calls, 0);
  const reply = await (await ask(question('How much do I get?'))).text();
  assert.equal(calls, 1);
  assert.match(reply, /partner agreement/i);
  assert.doesNotMatch(reply, /600|2,700/);
});

test('demo and commission take their approved routes in English and Arabic', async t => {
  const { ask, requests } = await site(t);
  for (const [language, demo, commission] of [
    ['en', 'Can I book a guided demo that covers job costing and subscription pricing?', 'How much is my referral commission with 15% off a subscription?'],
    ['ar', 'هل أستطيع حجز عرض توضيحي يغطي تكاليف المشاريع وأسعار الاشتراك؟', 'كيف أحسب عمولة الإحالة بعد خصم 15% من الاشتراك؟'],
  ]) {
    const demoReply = await (await ask(question(demo, { language }))).text();
    assert.ok(demoReply.includes('/' + language + '/demo/'));
    assert.doesNotMatch(demoReply, /pricing\//);
    const commissionReply = await (await ask(question(commission, { language }))).text();
    assert.ok(commissionReply.includes('/' + language + '/partners/agreement/'));
    assert.match(commissionReply, /20%/);
    assert.doesNotMatch(commissionReply, /15%/);
  }
  assert.equal(requests.length, 0);
});

test('ERP finance terms and a pricing link in a generated reply preserve the functional guidance', async t => {
  const { ask } = await site(t, { fetchApi: async (_url, request) => {
    const input = JSON.parse(request.body).messages.at(-1).content;
    const content = input.includes('Site language: ar')
      ? 'راجع ضريبة القيمة المضافة ودفتر اليومية قبل ترحيل الفاتورة.'
      : 'Review the VAT and journal before posting. [Pricing](/en/pricing/)';
    return Response.json({ choices: [{ message: { content } }] });
  } });
  const en = await (await ask(question('Where do I check VAT on an invoice?'))).text();
  assert.match(en, /VAT and journal before posting/);
  const ar = await (await ask(question('أين أراجع ضريبة القيمة المضافة على الفاتورة؟', { language: 'ar' }))).text();
  assert.match(ar, /دفتر اليومية/);
});
