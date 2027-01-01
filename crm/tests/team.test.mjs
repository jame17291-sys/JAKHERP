import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { after, before, describe, test } from 'node:test';
import { startCrm } from './helpers.mjs';

const NEW_PASSWORD = ['synthetic', 'team', 'login', '1'].join('-');   // built, so no password-shaped literal
const mail = [];
const mailer = async message => { mail.push(message); return true; };
const lastTo = address => mail.findLast(message => message.to === address);

/** A second browser: its own cookie and CSRF token. */
function staffClient(base) {
  const jar = { cookie: '', csrf: '' };
  async function request(method, path, body) {
    const response = await fetch(base + path, { method, headers: { Origin: base, ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...(jar.cookie ? { Cookie: jar.cookie } : {}), ...(jar.csrf && method !== 'GET' ? { 'X-CSRF-Token': jar.csrf } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
    const cookie = response.headers.get('set-cookie');
    if (cookie) jar.cookie = cookie.split(';')[0];
    const text = await response.text();
    let data = null;
    try { data = JSON.parse(text); } catch { data = text; }
    return { status: response.status, data };
  }
  async function login(email, password = NEW_PASSWORD) {
    const result = await request('POST', '/api/login', { email, password });
    jar.csrf = result.data?.csrf || '';
    return result;
  }
  return { request, login, jar };
}

function portalClient(base) {
  const jar = { cookie: '' };
  async function call(method, path, form) {
    const response = await fetch(base + path, { method, redirect: 'manual', headers: { Origin: base, ...(form ? { 'Content-Type': 'application/x-www-form-urlencoded' } : {}),
      ...(jar.cookie ? { Cookie: jar.cookie } : {}) }, body: form ? new URLSearchParams(form).toString() : undefined });
    const cookie = response.headers.get('set-cookie');
    if (cookie && cookie.startsWith('jakh_portal_dev=')) jar.cookie = cookie.split(';')[0];
    return { status: response.status, text: await response.text(), headers: response.headers };
  }
  const csrf = async () => /name="csrf" value="([^"]+)"/.exec((await call('GET', '/portal/support')).text)?.[1];
  async function signInWith(text) {
    const value = /\/portal\/auth\?t=([A-Za-z0-9_-]+)/.exec(text)[1];
    return call('POST', '/portal/auth', { t: value });
  }
  return { call, csrf, signInWith, jar };
}

const welcomeToken = text => /#\/welcome\/([A-Za-z0-9_-]+)/.exec(text)?.[1];

describe('the JAKH team: invitations, roles, assignment', () => {
  let crm;
  const people = {};
  before(async () => {
    crm = await startCrm({ mailer });
    await crm.login();
  });
  after(() => crm.stop());

  test('an invitation sets a password once; until then there is no way in', async () => {
    const invited = await crm.request('POST', '/api/users', { name: 'Sara Sales', email: 'sales@example.com', role: 'sales' });
    assert.equal(invited.status, 200, JSON.stringify(invited.data));
    assert.equal(invited.data.emailed, true);
    const token = welcomeToken(lastTo('sales@example.com').text);
    assert.ok(token, 'the link carries the token in the #fragment');
    const sales = staffClient(crm.base);
    assert.equal((await sales.login('sales@example.com', '!')).status, 401);
    assert.equal((await sales.request('POST', '/api/invite/accept', { token, password: 'short' })).status, 400);
    assert.equal((await sales.request('POST', '/api/invite/accept', { token, password: NEW_PASSWORD })).status, 200);
    assert.equal((await sales.request('POST', '/api/invite/accept', { token, password: NEW_PASSWORD })).status, 400, 'the link works once');
    assert.equal((await sales.login('sales@example.com')).status, 200);
    assert.equal((await sales.request('GET', '/api/session')).data.user.role, 'sales');
    people.sales = sales;
    for (const [role, email] of [['finance', 'finance@example.com'], ['support', 'support@example.com']]) {
      await crm.request('POST', '/api/users', { name: `${role} person`, email, role });
      const client = staffClient(crm.base);
      await client.request('POST', '/api/invite/accept', { token: welcomeToken(lastTo(email).text), password: NEW_PASSWORD });
      await client.login(email);
      people[role] = client;
    }
  });

  test("the team's roles and a contact's role are separate lists; names can be changed", async () => {
    const meta = (await crm.request('GET', '/api/session')).data.meta;
    assert.ok(Object.hasOwn(meta.roles, 'director'), "contacts keep the website's roles");
    assert.ok(!Object.hasOwn(meta.roles, 'admin'), 'and not the team roles');
    assert.deepEqual(Object.keys(meta.teamRoles), ['admin', 'sales', 'finance', 'support']);
    const me = (await crm.request('GET', '/api/session')).data.user;
    assert.equal((await crm.request('PATCH', `/api/users/${me.id}`, { name: 'Renamed Owner' })).status, 200);
    assert.equal((await crm.request('GET', '/api/users')).data.users.find(user => user.id === me.id).name, 'Renamed Owner');
  });

  test('each role changes only its own area; everyone reads; exports and the team are for admins', async () => {
    const { sales, finance, support } = people;
    const deal = await sales.request('POST', '/api/deals', { company: { name: 'Roles Customer LLC' }, title: 'Roles deal', stage: 'proposal', source: 'referral', users: 10 });
    assert.equal(deal.status, 200);
    const company = (await sales.request('GET', `/api/deals/${deal.data.id}`)).data.company.id;
    assert.equal((await sales.request('PATCH', '/api/settings', { business_name: 'Nope' })).status, 403);
    assert.equal((await sales.request('GET', '/api/export/backup.json')).status, 403);
    assert.equal((await sales.request('POST', '/api/users', { name: 'X', email: 'x@example.com', role: 'admin' })).status, 403);
    assert.equal((await sales.request('POST', '/api/invoices', { company_id: company, amount_cents: 1000, description: 'X' })).status, 403);
    assert.equal((await sales.request('GET', '/api/invoices')).status, 200, 'reading is open to everyone');
    const invoice = await finance.request('POST', '/api/invoices', { company_id: company, amount_cents: 1000, description: 'Synthetic' });
    assert.equal(invoice.status, 200);
    assert.equal((await finance.request('POST', '/api/deals', { company_id: company, title: 'No', stage: 'new', source: 'other' })).status, 403);
    assert.equal((await support.request('POST', '/api/quotes', { deal_id: deal.data.id })).status, 403);
    assert.equal((await support.request('POST', '/api/2fa/setup', {})).status, 200, 'everyone manages their own sign-in');
    const denied = await sales.request('POST', `/api/quotes/1/invoice`, {});
    assert.equal(denied.status, 403, 'invoicing a quotation is for finance');
    assert.match(denied.data.message, /Sales accounts cannot do this/);
  });

  test('deals belong to whoever made them; reassigning tells the new owner', async () => {
    const mine = (await people.sales.request('GET', '/api/deals?owner=me')).data.deals;
    assert.equal(mine.length, 1);
    const deal = (await crm.request('GET', `/api/deals/${mine[0].id}`)).data.deal;
    const salesId = (await people.sales.request('GET', '/api/session')).data.user.id;
    assert.equal(deal.owner_id, salesId);
    const team = (await crm.request('GET', '/api/session')).data.team;
    const finance = team.find(person => person.role === 'finance');
    await crm.request('PATCH', `/api/deals/${deal.id}`, { version: deal.version, owner_id: finance.id });
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.match(lastTo('finance@example.com').subject, /Deal assigned to you: Roles deal/);
    assert.equal((await people.sales.request('GET', '/api/deals?owner=me')).data.deals.length, 0);
  });

  test('tickets can be assigned; the note is internal', async () => {
    const company = (await crm.request('POST', '/api/companies', { name: 'Ticket Assign LLC' })).data.id;
    crm.db.prepare("INSERT INTO tickets (number, company_id, subject, category, priority, status, created_at, updated_at, version) VALUES ('JAKH-T-2026-0900', ?, 'Assign me', 'question', 'normal', 'new', '2026-10-23T00:00:00Z', '2026-10-23T00:00:00Z', 1)").run(company);
    const ticket = (await crm.request('GET', '/api/tickets')).data.tickets.find(row => row.subject === 'Assign me');
    const support = (await crm.request('GET', '/api/session')).data.team.find(person => person.role === 'support');
    assert.equal((await crm.request('PATCH', `/api/tickets/${ticket.id}`, { version: ticket.version, assignee_id: support.id })).status, 200);
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.match(lastTo('support@example.com').subject, /JAKH-T-2026-0900 assigned to you/);
    assert.equal((await people.support.request('GET', '/api/tickets?assignee=me')).data.tickets.length, 1);
    const thread = (await crm.request('GET', `/api/tickets/${ticket.id}`)).data;
    assert.equal(thread.messages.at(-1).internal, 1);
    assert.match(thread.messages.at(-1).body, /Assigned to support person/);
  });

  test('history notes can be removed only by their author or an admin', async () => {
    const company = (await crm.request('POST', '/api/companies', { name: 'Notes Co LLC' })).data.id;
    await crm.request('POST', '/api/activities', { kind: 'note', body: 'Admin note', company_id: company });
    const note = crm.db.prepare("SELECT id FROM activities WHERE body = 'Admin note'").get().id;
    assert.equal((await people.sales.request('DELETE', `/api/activities/${note}`)).status, 403);
    await people.sales.request('POST', '/api/activities', { kind: 'call', body: 'Sales call', company_id: company });
    const own = crm.db.prepare("SELECT id FROM activities WHERE body = 'Sales call'").get().id;
    assert.equal((await people.sales.request('DELETE', `/api/activities/${own}`)).status, 200);
    assert.equal((await crm.request('DELETE', `/api/activities/${note}`)).status, 200);
  });

  test('admins cannot lock themselves out; removing access signs the person out at once', async () => {
    const me = (await crm.request('GET', '/api/session')).data.user;
    assert.equal((await crm.request('PATCH', `/api/users/${me.id}`, { role: 'sales' })).status, 400);
    const sales = (await crm.request('GET', '/api/users')).data.users.find(user => user.email === 'sales@example.com');
    assert.equal((await crm.request('PATCH', `/api/users/${sales.id}`, { active: false })).status, 200);
    assert.equal((await people.sales.request('GET', '/api/session')).status, 401);
    assert.equal((await people.sales.login('sales@example.com')).status, 401);
  });

  test('without email, the admin gets the link to pass on', async () => {
    const quiet = await startCrm();
    await quiet.login();
    const invited = await quiet.request('POST', '/api/users', { name: 'No Mail', email: 'nomail@example.com', role: 'support' });
    assert.equal(invited.data.emailed, false);
    assert.match(invited.data.link, /#\/welcome\/[A-Za-z0-9_-]{20,}$/);
    await quiet.stop();
  });
});

describe('customers manage their own portal team, see announcements, pay by card', () => {
  let crm;
  let admin;
  let company;
  const stripeCalls = [];
  const fetchImpl = async (url, options) => {
    stripeCalls.push({ url, body: String(options.body) });
    return new Response(JSON.stringify({ id: 'cs_test_1', url: 'https://checkout.stripe.com/c/pay/cs_test_1' }), { status: 200 });
  };
  // Synthetic values in Stripe's formats, built here so no secret-shaped literal is in the source.
  const SECRET = ['whsec', 'EXAMPLE'.repeat(3)].join('_');
  const KEY = ['sk', 'test', 'EXAMPLE'.repeat(3)].join('_');
  const sign = (payload, at = Math.floor(Date.now() / 1000)) => `t=${at},v1=${createHmac('sha256', SECRET).update(`${at}.${payload}`).digest('hex')}`;
  before(async () => {
    crm = await startCrm({ mailer, fetchImpl, env: { STRIPE_SECRET_KEY: KEY, STRIPE_WEBHOOK_SECRET: SECRET, CRM_NOTIFY_TO: 'owner-alerts@example.com' } });
    await crm.login();
    await crm.request('PATCH', '/api/settings', { business_email: 'hello@example.com' });
    company = (await crm.request('POST', '/api/companies', { name: 'Portal Team LLC' })).data.id;
    const contact = (await crm.request('POST', '/api/contacts', { company_id: company, name: 'Amal Admin', email: 'amal@example.com' })).data.id;
    await crm.request('POST', '/api/contacts', { company_id: (await crm.request('POST', '/api/companies', { name: 'Other Co LLC' })).data.id, name: 'Other Person', email: 'other@example.com' });
    await crm.request('POST', `/api/contacts/${contact}/portal`, { action: 'invite' });
    admin = portalClient(crm.base);
    await admin.signInWith(lastTo('amal@example.com').text);
  });
  after(() => crm.stop());

  test('a customer admin invites a colleague; members do not manage the team; removal signs them out', async () => {
    assert.match((await admin.call('GET', '/portal/')).text, /href="\/portal\/team"/);
    let csrf = await admin.csrf();
    const refused = await admin.call('POST', '/portal/team', { csrf, name: 'Other Person', email: 'other@example.com', role: 'member' });
    assert.equal(refused.status, 400, 'a contact of another company cannot be pulled in');
    csrf = await admin.csrf();
    const invited = await admin.call('POST', '/portal/team', { csrf, name: 'Mona Member', email: 'mona@example.com', role: 'member' });
    assert.equal(invited.status, 200);
    assert.match(invited.text, /invitation is on its way/);
    const mona = crm.db.prepare('SELECT * FROM portal_users WHERE email = ?').get('mona@example.com');
    assert.equal(mona.role, 'member');
    assert.equal(mona.company_id, company);
    const member = portalClient(crm.base);
    await member.signInWith(lastTo('mona@example.com').text);
    const home = (await member.call('GET', '/portal/')).text;
    assert.match(home, /Portal Team LLC/);
    assert.doesNotMatch(home, /href="\/portal\/team"/);
    assert.equal((await member.call('GET', '/portal/team')).status, 404);
    csrf = await admin.csrf();
    await admin.call('POST', `/portal/team/${mona.id}/remove`, { csrf });
    assert.equal((await member.call('GET', '/portal/')).text.includes('Portal Team LLC'), false, 'the removed colleague is signed out');
  });

  test('announcements show in the portal while current, in the reader\'s language, and can be emailed once', async () => {
    const start = new Date(Date.now() - 60000).toISOString();
    const made = await crm.request('POST', '/api/announcements', { level: 'maintenance', title_en: 'Planned maintenance Saturday', body_en: 'Short break 02:00-02:30 UAE.',
      title_ar: 'صيانة مجدولة يوم السبت', body_ar: 'توقف قصير.', starts_at: start });
    assert.equal(made.status, 200, JSON.stringify(made.data));
    await crm.request('POST', '/api/announcements', { level: 'info', title_en: 'Old news', body_en: 'Gone.', starts_at: '2026-01-01T00:00:00.000Z', ends_at: '2026-01-02T00:00:00.000Z' });
    const page = (await admin.call('GET', '/portal/invoices')).text;
    assert.match(page, /announce-maintenance[\s\S]*Planned maintenance Saturday/);
    assert.doesNotMatch(page, /Old news/);
    await admin.call('GET', '/portal/lang/ar');
    admin.jar.cookie += '; jakh_portal_lang=ar';
    assert.match((await admin.call('GET', '/portal/')).text, /صيانة مجدولة يوم السبت/);
    admin.jar.cookie = admin.jar.cookie.replace('; jakh_portal_lang=ar', '');
    const before = mail.length;
    const emailed = await crm.request('POST', `/api/announcements/${made.data.id}/email`, {});
    assert.equal(emailed.data.sent, 1, 'only people with access (the removed colleague is not emailed)');
    assert.equal(mail.length, before + 1);
    assert.equal((await crm.request('POST', `/api/announcements/${made.data.id}/email`, {})).status, 400);
  });

  test('card payment: Stripe Checkout for the balance, a signed webhook records it once', async () => {
    const draft = (await crm.request('POST', '/api/invoices', { company_id: company, amount_cents: 12345, description: 'Synthetic subscription', currency: 'USD' })).data.id;
    const version = (await crm.request('GET', `/api/invoices/${draft}`)).data.invoice.version;
    assert.equal((await crm.request('POST', `/api/invoices/${draft}/issue`, { version })).status, 200);
    assert.match((await admin.call('GET', `/portal/invoices/${draft}`)).text, new RegExp(`/portal/invoices/${draft}/pay`));
    const pay = await admin.call('GET', `/portal/invoices/${draft}/pay`);
    assert.equal(pay.status, 303);
    assert.equal(pay.headers.get('location'), 'https://checkout.stripe.com/c/pay/cs_test_1');
    const form = new URLSearchParams(stripeCalls.at(-1).body);
    assert.equal(form.get('line_items[0][price_data][unit_amount]'), '12345');
    assert.equal(form.get('line_items[0][price_data][currency]'), 'usd');
    assert.equal(form.get('metadata[invoice_id]'), String(draft));

    const event = { id: 'evt_test_1', type: 'checkout.session.completed', data: { object: { id: 'cs_test_1', payment_status: 'paid', amount_total: 12345, currency: 'usd',
      payment_intent: 'pi_test_1', metadata: { invoice_id: String(draft) } } } };
    const body = JSON.stringify(event);
    const post = (payload, signature) => fetch(`${crm.base}/jakh-payments/stripe`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Stripe-Signature': signature }, body: payload });
    assert.equal((await post(body, 't=1,v1=00')).status, 400);
    assert.equal((await post(body, sign(body, Math.floor(Date.now() / 1000) - 3600))).status, 400, 'an old signature is refused');
    assert.equal((await post(body.replace('12345', '99999'), sign(body))).status, 400, 'a changed body is refused');
    assert.equal((await post(body, sign(body))).status, 200);
    assert.equal((await post(body, sign(body))).status, 200);
    const again = JSON.stringify({ ...event, id: 'evt_test_2' });
    assert.equal((await post(again, sign(again))).status, 200);
    const payments = (await crm.request('GET', '/api/payments')).data.payments.filter(row => row.method === 'card');
    assert.equal(payments.length, 1, 'recorded once');
    assert.equal((await crm.request('GET', `/api/invoices/${draft}`)).data.invoice.status, 'paid');
    assert.match((await admin.call('GET', `/portal/invoices/${draft}?paid=1`)).text, /being confirmed/);
    await new Promise(resolve => setTimeout(resolve, 50));
    assert.equal(mail.filter(item => /Payment receipt/.test(item.subject)).length, 1, 'the customer gets one receipt');
    assert.equal(mail.filter(item => /Card payment received/.test(item.subject)).length, 1, 'and JAKH one alert');
  });

  test('without Stripe keys there is no card option and no webhook', async () => {
    const plain = await startCrm();
    assert.equal((await fetch(`${plain.base}/jakh-payments/stripe`, { method: 'POST', body: '{}' })).status, 404);
    await plain.login();
    assert.equal((await plain.request('GET', '/api/session')).data.services.cards, null);
    await plain.stop();
  });
});
