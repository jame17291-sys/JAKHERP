import assert from 'node:assert/strict';
import { request as httpRequest } from 'node:http';
import { after, before, describe, test } from 'node:test';
import { startCrm } from './helpers.mjs';

const mail = [];
const mailer = async message => { mail.push(message); return true; };
const lastLink = () => /\/portal\/auth\?t=([A-Za-z0-9_-]+)/.exec(mail.at(-1).text)?.[1];

function portalClient(base) {
  const jar = { cookie: '' };
  async function call(method, path, form) {
    const response = await fetch(base + path, {
      method, redirect: 'manual',
      headers: { Origin: base, ...(form ? { 'Content-Type': 'application/x-www-form-urlencoded' } : {}), ...(jar.cookie ? { Cookie: jar.cookie } : {}) },
      body: form ? new URLSearchParams(form).toString() : undefined,
    });
    const setCookie = response.headers.get('set-cookie');
    if (setCookie && setCookie.startsWith('jakh_portal_dev=')) jar.cookie = setCookie.split(';')[0];
    return { status: response.status, text: await response.text(), headers: response.headers };
  }
  const csrf = async () => /name="csrf" value="([^"]+)"/.exec((await call('GET', '/portal/support')).text)?.[1];
  return { call, csrf, jar };
}

describe('customer portal', () => {
  let crm;
  let portal;
  let mine;
  let theirs;
  before(async () => {
    crm = await startCrm({ mailer, env: { CRM_NOTIFY_TO: 'owner-alerts@example.com' } });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
    const deal = await crm.request('POST', '/api/deals', { company: { name: 'Portal Customer LLC' }, title: 'Portal deal', stage: 'proposal', source: 'referral', users: 12 });
    mine = { company: (await crm.request('GET', `/api/deals/${deal.data.id}`)).data.company.id, deal: deal.data.id };
    mine.contact = (await crm.request('POST', '/api/contacts', { company_id: mine.company, name: 'Portal Person', email: 'portal.person@example.com' })).data.id;
    theirs = { company: (await crm.request('POST', '/api/companies', { name: 'Someone Else LLC' })).data.id };
    portal = portalClient(crm.base);
  });
  after(() => crm.stop());

  test('an invitation link works once, after a confirmation click', async () => {
    const invite = await crm.request('POST', `/api/contacts/${mine.contact}/portal`, { action: 'invite' });
    assert.equal(invite.status, 200, JSON.stringify(invite.data));
    assert.equal(mail.at(-1).to, 'portal.person@example.com');
    const value = lastLink();
    assert.ok(value);
    const confirm = await portal.call('GET', `/portal/auth?t=${value}`);
    assert.equal(confirm.status, 200, 'opening the link (as a mail scanner would) does not sign in');
    assert.equal(portal.jar.cookie, '');
    const signed = await portal.call('POST', '/portal/auth', { t: value });
    assert.equal(signed.status, 303);
    assert.match(signed.headers.get('set-cookie'), /HttpOnly; SameSite=Lax/);
    assert.match((await portal.call('GET', '/portal/')).text, /Portal Customer LLC/);
    const again = portalClient(crm.base);
    assert.equal((await again.call('POST', '/portal/auth', { t: value })).status, 400, 'a used link does not work again');
  });

  test('asking for a link tells nothing about whether the address has access', async () => {
    const before = mail.length;
    const unknown = await portalClient(crm.base).call('POST', '/portal/sign-in', { email: 'nobody@example.com' });
    const known = await portalClient(crm.base).call('POST', '/portal/sign-in', { email: 'portal.person@example.com' });
    assert.equal(unknown.status, 200);
    assert.equal(known.status, 200);
    assert.equal(unknown.text.replace(/\s+/g, ' ').match(/<main.*<\/main>/)?.[0], known.text.replace(/\s+/g, ' ').match(/<main.*<\/main>/)?.[0]);
    assert.equal(mail.length, before + 1, 'only the known address got an email');
  });

  test('only this company, only sent documents, and only with the CSRF token from this site', async () => {
    const draft = (await crm.request('POST', '/api/quotes', { deal_id: mine.deal })).data.id;
    assert.equal((await portal.call('GET', `/portal/quotes/${draft}`)).status, 404, 'a draft is not shown');
    assert.equal((await portal.call('GET', `/portal/documents/quote/${draft}`)).status, 404);
    const other = (await crm.request('POST', '/api/quotes', { company_id: theirs.company })).data.id;
    let d = (await crm.request('GET', `/api/quotes/${other}`)).data.quote;
    await crm.request('POST', `/api/quotes/${other}/status`, { version: d.version, status: 'sent' });
    assert.equal((await portal.call('GET', `/portal/quotes/${other}`)).status, 404, "another company's quotation is not shown");
    assert.equal((await portal.call('GET', `/portal/documents/quote/${other}`)).status, 404);
    assert.equal((await portal.call('GET', `/portal/documents/statement/${theirs.company}`)).status, 404);
    assert.equal((await portal.call('GET', '/api/session')).status, 401, 'the portal session is not a staff session');

    d = (await crm.request('GET', `/api/quotes/${draft}`)).data.quote;
    await crm.request('POST', `/api/quotes/${draft}/status`, { version: d.version, status: 'sent' });
    assert.equal((await portal.call('POST', `/portal/quotes/${draft}/accept`, { name: 'X Y', agree: 'yes' })).status, 403, 'no CSRF token');
    const csrf = await portal.csrf();
    const crossSite = await fetch(`${crm.base}/portal/quotes/${draft}/accept`, { method: 'POST', headers: { Origin: 'https://attacker.example', Cookie: portal.jar.cookie,
      'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ csrf, name: 'X Y', agree: 'yes' }).toString(), redirect: 'manual' });
    assert.equal(crossSite.status, 403);
    mine.quote = draft;
  });

  test('accepting online records who, when, from where and exactly what', async () => {
    const page = await portal.call('GET', `/portal/quotes/${mine.quote}`);
    assert.match(page.text, /Accept and sign/);
    const csrf = await portal.csrf();
    const unticked = await portal.call('POST', `/portal/quotes/${mine.quote}/accept`, { csrf, name: 'Portal Person', title: 'Director' });
    assert.equal(unticked.status, 400);
    assert.match(unticked.text, /The order is not accepted yet\. Tick the box/, 'the customer is told why');
    assert.equal((await crm.request('GET', `/api/quotes/${mine.quote}`)).data.quote.status, 'sent', 'without ticking the box nothing is accepted');
    const signature = 'data:image/png;base64,' + Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(20)]).toString('base64');
    const done = await portal.call('POST', `/portal/quotes/${mine.quote}/accept`, { csrf, name: 'Portal Person', title: 'Director', agree: 'yes', signature });
    assert.equal(done.status, 303);
    const quote = (await crm.request('GET', `/api/quotes/${mine.quote}`)).data.quote;
    assert.equal(quote.status, 'accepted');
    assert.equal(quote.accepted_name, 'Portal Person');
    assert.match(quote.accepted_sha256, /^[0-9a-f]{64}$/);
    assert.ok(quote.accepted_ip);
    const documentPage = (await crm.request('GET', `/api/documents/quote/${mine.quote}`)).data;
    assert.match(documentPage, /Accepted electronically by Portal Person, Director/);
    assert.match(documentPage, /class="sigimg"/);
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.ok(mail.some(item => item.to === 'owner-alerts@example.com' && /accepted/.test(item.subject)), 'the owner is told');
    assert.ok(mail.some(item => item.to === 'portal.person@example.com' && /Your signed order/.test(item.subject)), 'and so is the customer');
  });

  test('support: a ticket, a reply by email, internal notes stay internal', async () => {
    let csrf = await portal.csrf();
    assert.equal((await portal.call('POST', '/portal/support', { csrf, subject: 'Cannot print a certificate', category: 'problem', priority: 'high', body: 'The PDF does not open.' })).status, 303);
    const { tickets } = (await crm.request('GET', '/api/tickets')).data;
    const ticket = tickets.find(item => item.subject === 'Cannot print a certificate');
    assert.equal(ticket.status, 'new');
    assert.equal(ticket.priority, 'high');
    await crm.request('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Internal: check the PDF service.', internal: true });
    await crm.request('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Thank you. Please try again now.' });
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.equal(mail.at(-1).to, 'portal.person@example.com');
    assert.match(mail.at(-1).text, /Please try again now[\s\S]*\/portal\/auth\?t=/);
    const page = (await portal.call('GET', `/portal/support/${ticket.id}`)).text;
    assert.match(page, /Please try again now/);
    assert.doesNotMatch(page, /check the PDF service/);
    assert.equal((await crm.request('GET', `/api/tickets/${ticket.id}`)).data.ticket.status, 'waiting');
    csrf = await portal.csrf();
    await portal.call('POST', `/portal/support/${ticket.id}`, { csrf, body: 'It works, thanks.' });
    assert.equal((await crm.request('GET', `/api/tickets/${ticket.id}`)).data.ticket.status, 'open', 'a customer reply reopens it');
  });

  test('support attachments: checked by content, only for this company, never internal ones, always downloaded', async () => {
    const png = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.from('synthetic image bytes')]);
    const file = (name, type, bytes) => ({ name, type, data: Buffer.from(bytes).toString('base64') });
    let csrf = await portal.csrf();
    const refused = await portal.call('POST', '/portal/support', { csrf, subject: 'Bad file', category: 'question', priority: 'normal', body: 'See attached.',
      files_json: JSON.stringify([file('page.html', 'text/html', '<script>alert(1)</script>')]) });
    assert.equal(refused.status, 400);
    assert.match(refused.text, /was not sent[\s\S]*attach images/, 'the customer is told why');
    assert.match(refused.text, /value="Bad file"/, 'and what they typed is kept');
    csrf = await portal.csrf();
    const disguised = await portal.call('POST', '/portal/support', { csrf, subject: 'Bad file', category: 'question', priority: 'normal', body: 'See attached.',
      files_json: JSON.stringify([file('shot.png', 'image/png', '<script>alert(1)</script>')]) });
    assert.equal(disguised.status, 400, 'a file that is not what its type says is refused');
    assert.match(disguised.text, /does not match its type/);
    csrf = await portal.csrf();
    const sent = await portal.call('POST', '/portal/support', { csrf, subject: 'Screenshot of the error', category: 'problem', priority: 'normal', body: 'See the screenshot.',
      files_json: JSON.stringify([file('error "1".png', 'image/png', png)]) });
    assert.equal(sent.status, 303);
    const ticket = (await crm.request('GET', '/api/tickets')).data.tickets.find(item => item.subject === 'Screenshot of the error');
    const thread = (await crm.request('GET', `/api/tickets/${ticket.id}`)).data;
    const [attached] = thread.messages[0].files;
    assert.equal(attached.type, 'image/png');
    assert.equal(attached.size, png.length);
    const staffCopy = await crm.request('GET', `/api/files/${attached.id}`, undefined, { raw: true });
    assert.equal(staffCopy.status, 200);
    assert.match(staffCopy.headers.get('content-disposition'), /^attachment; filename="error _1_.png"$/);
    assert.equal(staffCopy.headers.get('x-content-type-options'), 'nosniff');
    assert.deepEqual(Buffer.from(await staffCopy.arrayBuffer()), png);
    const customerCopy = await portal.call('GET', `/portal/files/${attached.id}`);
    assert.equal(customerCopy.status, 200);
    assert.match(customerCopy.headers.get('content-disposition'), /^attachment/);

    const pdf = file('notes.pdf', 'application/pdf', '%PDF-1.4 synthetic');
    await crm.request('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Internal: log from the server.', internal: true, files: [pdf] });
    await crm.request('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Here is the guide.', files: [file('guide.pdf', 'application/pdf', '%PDF-1.4 guide')] });
    const files = (await crm.request('GET', `/api/tickets/${ticket.id}`)).data.messages.flatMap(message => message.files);
    const internal = files.find(item => item.name === 'notes.pdf');
    const guide = files.find(item => item.name === 'guide.pdf');
    assert.equal((await portal.call('GET', `/portal/files/${internal.id}`)).status, 404, 'an internal note file is never shown to the customer');
    assert.equal((await portal.call('GET', `/portal/files/${guide.id}`)).status, 200);
    const page = (await portal.call('GET', `/portal/support/${ticket.id}`)).text;
    assert.match(page, /guide\.pdf/);
    assert.doesNotMatch(page, /notes\.pdf/);

    const other = (await crm.request('POST', '/api/tickets/0/reply', { body: 'x' })).status;
    assert.equal(other, 404);
    const many = await crm.request('POST', `/api/tickets/${ticket.id}/reply`, { body: 'Too many.', files: [pdf, pdf, pdf, pdf] });
    assert.equal(many.status, 400);
    const backup = (await crm.request('GET', '/api/export/backup.json')).data;
    assert.ok(backup.tables.files.length >= 3);
    assert.ok(backup.tables.files.every(row => !('content' in row)), 'the JSON backup lists files without their bytes');
  });

  test('a notice of non-renewal turns auto-renewal off and becomes a ticket', async () => {
    const deal = (await crm.request('GET', `/api/deals/${mine.deal}`)).data.deal;
    const won = await crm.request('POST', `/api/deals/${mine.deal}/won`, { version: deal.version, users: 12 });
    const csrf = await portal.csrf();
    assert.match((await portal.call('GET', '/portal/subscription')).text, /Give notice not to renew/);
    const path = `/portal/subscription/${won.data.subscriptionId}/notice`;
    assert.match((await portal.call('GET', path)).text, /What happens when the subscription ends/);
    await portal.call('POST', `/portal/subscription/${won.data.subscriptionId}/request`, { csrf, kind: 'non_renewal' });
    assert.equal((await portal.call('POST', path, { csrf })).status, 400, 'nothing happens without the tick');
    assert.equal((await crm.request('GET', `/api/customers/${won.data.subscriptionId}`)).data.subscription.non_renewal_at, null);
    await portal.call('POST', path, { csrf, confirm: 'yes', message: 'Moving to another system.' });
    await portal.call('POST', path, { csrf, confirm: 'yes' });
    assert.match((await portal.call('GET', '/portal/subscription')).text, /Notice not to renew was given on .* by Portal Person/);
    const sub = (await crm.request('GET', `/api/customers/${won.data.subscriptionId}`)).data.subscription;
    assert.equal(sub.auto_renew, 0);
    assert.ok(sub.non_renewal_at);
    const { tickets } = (await crm.request('GET', '/api/tickets')).data;
    assert.equal(tickets.filter(item => item.category === 'subscription' && item.subject.startsWith('Notice of non-renewal')).length, 1, 'one notice, one ticket');
  });

  test('a document emailed to a contact carries a sign-in link to it', async () => {
    const quote = (await crm.request('POST', '/api/quotes', { deal_id: mine.deal })).data.id;
    const sent = await crm.request('POST', '/api/emails', { type: 'quote', id: quote, to: 'portal.person@example.com', subject: 'Quotation', message: 'Attached.' });
    assert.equal(sent.status, 200, JSON.stringify(sent.data));
    assert.match(mail.at(-1).text, /View and accept it online:\n.*\/portal\/auth\?t=/);
    const outsider = await crm.request('POST', '/api/emails', { type: 'quote', id: quote, to: 'outsider@example.com', subject: 'Quotation', message: 'Attached.' });
    assert.equal(outsider.status, 200);
    assert.doesNotMatch(mail.at(-1).text, /portal\/auth/, 'an address that is not a contact gets no portal link');
  });

  test('portal accounts and tickets are in the complete backup; sessions and sign-in links are not', async () => {
    const backup = (await crm.request('GET', '/api/export/backup.json')).data;
    assert.ok(backup.tables.portal_users.length >= 1);
    assert.ok(backup.tables.tickets.length >= 1 && backup.tables.ticket_messages.length >= 1);
    assert.equal(backup.tables.portal_sessions, undefined);
    assert.equal(backup.tables.portal_tokens, undefined);
  });

  test('removing access signs the person out', async () => {
    await crm.request('POST', `/api/contacts/${mine.contact}/portal`, { action: 'revoke' });
    assert.equal((await portal.call('GET', '/portal/quotes')).status, 303, 'back to sign-in');
  });
});

describe('portal and staff addresses are kept apart', () => {
  let crm;
  before(async () => { crm = await startCrm({ env: { PORTAL_ORIGIN: 'http://portal.test' } }); });
  after(() => crm.stop());
  const get = (path, host) => new Promise((resolve, reject) => {
    const { port } = new URL(crm.base);
    httpRequest({ host: '127.0.0.1', port, path, headers: { Host: host } }, response => { response.resume(); resolve({ status: response.statusCode, location: response.headers.location }); })
      .on('error', reject).end();
  });

  test('the portal address serves only the portal, the staff address never the portal', async () => {
    assert.deepEqual(await get('/', 'portal.test'), { status: 302, location: '/portal/' });
    assert.equal((await get('/portal/', 'portal.test')).status, 200);
    assert.equal((await get('/api/session', 'portal.test')).status, 404);
    assert.equal((await get('/app.js', 'portal.test')).status, 404);
    assert.equal((await get('/jakh-intake/enquiry', 'portal.test')).status, 404);
    const staffHost = new URL(crm.base).host;
    assert.equal((await get('/portal/', staffHost)).status, 404);
    assert.equal((await get('/', staffHost)).status, 200);
  });
});
