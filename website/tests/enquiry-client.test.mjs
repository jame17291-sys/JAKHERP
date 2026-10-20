import assert from 'node:assert/strict';
import test from 'node:test';
import { sendEnquiry, safeArticleLink, prepareDemoMessage } from '../src/enquiry-client.mjs';
import { validateEnquiry } from '../server/enquiries.mjs';

const payload = { name: 'Example Visitor', email: 'visitor@example.test', company: 'Example Contracting', message: 'Please show the connected tender workflow.', type: 'demo', website: '' };
test('client reports success only for the exact server acceptance outcome and uses same-origin POST', async () => {
  let call;
  const result = await sendEnquiry(payload, async (url, options) => {
    call = { url, options };return { status: 200, json: async () => ({ ok: true, message: 'Accepted' }) };
  });
  assert.deepEqual(result, { ok: true });assert.equal(call.url, '/api/enquiries');
  assert.equal(call.options.method, 'POST');assert.deepEqual(JSON.parse(call.options.body), payload);
  assert.equal(call.options.headers['Content-Type'], 'application/json');
  for (const [status, body, reason] of [[200, { ok: false }, 'delivery'], [201, { ok: true }, 'delivery'], [400, { ok: false }, 'invalid'], [413, { ok: false }, 'tooLong'], [429, { ok: false }, 'rate'], [503, { ok: false }, 'unavailable']]) {
    assert.deepEqual(await sendEnquiry(payload, async () => ({ status, json: async () => body })), { ok: false, reason });
  }
});
test('network or invalid response preserves an unsent outcome and never returns private server details', async () => {
  for (const fetcher of [async () => { throw new Error('private transport details'); }, async () => ({ status: 200, json: async () => { throw new Error('private response'); } })]) {
    assert.deepEqual(await sendEnquiry(payload, fetcher), { ok: false, reason: 'delivery' });
  }
});
test('article links accept HTTPS sources and reject executable protocols or embedded credentials', () => {
  assert.equal(safeArticleLink('https://www.rics.org/example'), 'https://www.rics.org/example');
  for (const url of ['javascript:alert(1)', 'data:text/html,example', 'http://example.test/', 'https://user:password@example.test/', '/local']) assert.equal(safeArticleLink(url), null);
});

test('a demo with only the three required fields satisfies the unchanged server contract', () => {
  const message = prepareDemoMessage('', '');
  assert.ok(validateEnquiry({ ...payload, message }));
  const withNote = prepareDemoMessage('Please focus on retention.', 'المستخلصات والتغييرات');
  assert.ok(withNote.includes('Please focus on retention.'));
  assert.ok(withNote.includes('المستخلصات والتغييرات'));
  assert.ok(validateEnquiry({ ...payload, message: withNote }));
  const longest = prepareDemoMessage('م'.repeat(2000), 'المستخلصات والتغييرات');
  assert.ok(validateEnquiry({ ...payload, message: longest }));
  assert.equal(validateEnquiry({ ...payload, type: 'contact', message: prepareDemoMessage('', '', true) }), null);
});


test('oversized Unicode requests are explained before any network transmission', async () => {
  let called = false;
  const result = await sendEnquiry({ ...payload, message: prepareDemoMessage('ﻣ'.repeat(2800), 'المستخلصات والتغييرات') }, async () => { called = true; });
  assert.deepEqual(result, { ok: false, reason: 'tooLong' });
  assert.equal(called, false);
  let sent;
  const accepted = await sendEnquiry({ ...payload, name: 'ﻣ'.repeat(100), company: 'ﻣ'.repeat(120), message: prepareDemoMessage('ﻣ'.repeat(2000), 'المستخلصات والتغييرات') }, async (_url, options) => { sent = options.body; return {status:200,json:async()=>({ok:true})}; });
  assert.deepEqual(accepted,{ok:true});
  assert.ok(new TextEncoder().encode(sent).byteLength<=8192);
});
