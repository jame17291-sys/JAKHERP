// HTTP layer: static app, JSON API behind a session, and the website's intake.
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { isIP } from 'node:net';
import * as auth from './auth.mjs';
import { CSV_TABLES, csv, exportAll } from './backup.mjs';
import { get, settings, transaction } from './db.mjs';
import { meta, replyDueAt } from './domain.mjs';
import { MAX_INTAKE_BYTES, cleanSubmission, storeEnquiry } from './intake.mjs';
import * as billing from './billing.mjs';
import * as outbox from './outbox.mjs';
import * as store from './store.mjs';
import { HttpError } from './validate.mjs';

export const VERSION = '3.0.0';
const MAX_API_BYTES = 256 * 1024;
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.txt': 'text/plain; charset=utf-8',
  '.json': 'application/manifest+json', '.png': 'image/png',
};
const SECURITY_HEADERS = {
  'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'same-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=()',
  'Cross-Origin-Opener-Policy': 'same-origin',
  'Cross-Origin-Resource-Policy': 'same-origin',
  'X-Robots-Tag': 'noindex, nofollow',
};

function loadStatic(directory) {
  const files = new Map();
  const walk = (folder, prefix) => {
    for (const name of readdirSync(folder)) {
      const path = join(folder, name);
      if (statSync(path).isDirectory()) walk(path, `${prefix}${name}/`);
      else if (TYPES[extname(name)]) {
        const body = readFileSync(path);
        files.set(`/${prefix}${name}`, { body, type: TYPES[extname(name)], etag: `"${createHash('sha256').update(body).digest('base64url').slice(0, 27)}"` });
      }
    }
  };
  walk(directory, '');
  // Each release's page asks for its own asset versions (?v=hash), so a browser
  // never mixes a cached stylesheet or module with a newer page.
  const versioned = (text, names) => names.reduce((out, name) => out.replaceAll(`/${name}"`, `/${name}?v=${files.get(`/${name}`)?.etag.slice(1, 11)}"`)
    .replaceAll(`'./${name}'`, `'./${name}?v=${files.get(`/${name}`)?.etag.slice(1, 11)}'`), text);
  for (const [path, names] of [['/app.js', ['ui.js']], ['/index.html', ['app.css', 'app.js']]]) {
    const file = files.get(path);
    if (!file) continue;
    const body = Buffer.from(versioned(file.body.toString('utf8'), names));
    files.set(path, { ...file, body, etag: `"${createHash('sha256').update(body).digest('base64url').slice(0, 27)}"` });
  }
  return files;
}

function send(res, status, body, headers = {}) {
  res.writeHead(status, { ...SECURITY_HEADERS, ...headers });
  res.end(body);
}

function json(res, status, payload, headers = {}) {
  send(res, status, JSON.stringify(payload), { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers });
}

function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    const declared = Number(req.headers['content-length']);
    if (Number.isFinite(declared) && declared > limit) return reject(new HttpError(413, 'The request is too large.'));
    let size = 0;
    let failed = false;
    const chunks = [];
    req.on('data', chunk => {
      if (failed) return;
      size += chunk.length;
      if (size > limit) {
        failed = true;
        chunks.length = 0;
        reject(new HttpError(413, 'The request is too large.'));
        return;
      }
      chunks.push(chunk);
    });
    req.once('end', () => failed || resolve(Buffer.concat(chunks)));
    req.once('error', () => reject(new HttpError(400, 'The request could not be read.')));
  });
}

function parseJson(buffer) {
  if (!buffer.length) return {};
  try {
    return JSON.parse(buffer.toString('utf8'));
  } catch {
    throw new HttpError(400, 'The request is not valid JSON.');
  }
}

function cookies(req) {
  const result = {};
  for (const part of (req.headers.cookie || '').split(';')) {
    const index = part.indexOf('=');
    if (index > 0) result[part.slice(0, index).trim()] = part.slice(index + 1).trim();
  }
  return result;
}

function compile(pattern) {
  const names = [];
  const source = pattern.replace(/:(\w+)/g, (_, name) => {
    names.push(name);
    return ['table', 'type'].includes(name) ? '([a-z_]+)' : '([1-9][0-9]{0,15})';
  });
  return { regex: new RegExp(`^${source}$`), names };
}

const DOCUMENT_CSP = "default-src 'none'; style-src 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'";

export function createApp({ db, env = process.env, now = Date.now, notify = null, mailer = null, renderPdf = null, publicDir }) {
  const origin = env.PUBLIC_ORIGIN || '';
  if (origin && !/^https?:\/\/[a-z0-9.-]+(?::\d+)?$/.test(origin)) throw new Error('PUBLIC_ORIGIN must be an origin such as https://ops.jakh.net');
  const secure = origin.startsWith('https://');
  const cookieName = secure ? '__Host-jakh_crm' : 'jakh_crm_dev';
  const trustedProxy = env.TRUST_PROXY_IP || '';
  if (trustedProxy && !isIP(trustedProxy)) throw new Error('TRUST_PROXY_IP must be one IP address');
  const limiter = auth.createLimiter();
  const files = publicDir ? loadStatic(publicDir) : new Map();

  function clientIp(req) {
    const remote = req.socket.remoteAddress || 'unknown';
    const forwarded = req.headers['x-real-ip'];
    const fromProxy = trustedProxy && (remote === trustedProxy || remote === `::ffff:${trustedProxy}`);
    return fromProxy && typeof forwarded === 'string' && isIP(forwarded) ? forwarded : remote;
  }

  function sameOrigin(req) {
    if (req.headers['sec-fetch-site'] === 'cross-site') return false;
    const presented = req.headers.origin;
    if (!presented) return req.headers['sec-fetch-site'] === 'same-origin';
    return origin ? presented === origin : presented === `http://${req.headers.host}`;
  }

  function cookie(value, maxAgeSeconds) {
    return `${cookieName}=${value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAgeSeconds}${secure ? '; Secure' : ''}`;
  }

  const routes = [];
  const route = (method, pattern, handler, { open = false } = {}) => routes.push({ method, ...compile(pattern), handler, open });
  const id = params => Number(params.id);

  route('POST', '/api/login', ({ body, req, res }) => {
    const result = auth.login(db, limiter, { email: body.email, password: body.password, ip: clientIp(req) }, now());
    res.setHeader('Set-Cookie', cookie(result.token, Math.floor(auth.SESSION_MAX_MS / 1000)));
    return { user: result.user, csrf: result.csrf };
  }, { open: true });
  route('GET', '/api/session', ({ session }) => ({ user: session.user, csrf: session.csrf, version: VERSION, meta: meta(), settings: store.publicSettings({ db }),
    services: { email: Boolean(mailer), pdf: Boolean(renderPdf) } }));
  route('POST', '/api/logout', ({ session, res }) => {
    auth.logout(db, session.tokenHash);
    res.setHeader('Set-Cookie', cookie('', 0));
    return { ok: true };
  });
  route('POST', '/api/logout-all', ({ session, res }) => {
    auth.logoutEverywhere(db, session.user.id);
    res.setHeader('Set-Cookie', cookie('', 0));
    return { ok: true };
  });
  route('POST', '/api/password', ({ session, body, res }) => {
    const user = get(db, 'SELECT password_hash FROM users WHERE id = ?', session.user.id);
    if (typeof body.current !== 'string' || !auth.verifyPassword(body.current, user.password_hash)) throw new HttpError(400, 'Your current password is not right.');
    auth.setPassword(db, session.user.id, body.password, now());
    res.setHeader('Set-Cookie', cookie('', 0));
    return { ok: true };
  });
  route('GET', '/api/account', ({ session }) => ({ sessions: auth.sessionCount(db, session.user.id, now()) }));

  route('GET', '/api/summary', ({ ctx }) => store.summary(ctx));
  route('GET', '/api/search', ({ ctx, url }) => store.search(ctx, url.searchParams.get('q')));
  route('GET', '/api/options', ({ ctx }) => store.companyOptions(ctx));

  route('GET', '/api/enquiries', ({ ctx, url }) => store.listEnquiries(ctx, Object.fromEntries(url.searchParams)));
  route('GET', '/api/enquiries/:id', ({ ctx, params }) => store.getEnquiry(ctx, id(params)));
  route('PATCH', '/api/enquiries/:id', ({ ctx, params, body }) => store.updateEnquiry(ctx, id(params), body));
  route('POST', '/api/enquiries/:id/convert', ({ ctx, params, body }) => store.convertEnquiry(ctx, id(params), body));

  route('GET', '/api/companies', ({ ctx, url }) => ({ companies: store.listCompanies(ctx, { q: url.searchParams.get('q') || '', archived: url.searchParams.get('archived') === '1' }) }));
  route('POST', '/api/companies', ({ ctx, body }) => store.createCompany(ctx, body));
  route('GET', '/api/companies/:id', ({ ctx, params }) => store.getCompany(ctx, id(params)));
  route('PATCH', '/api/companies/:id', ({ ctx, params, body }) => store.updateCompany(ctx, id(params), body));
  route('POST', '/api/contacts', ({ ctx, body }) => store.createContact(ctx, body));
  route('PATCH', '/api/contacts/:id', ({ ctx, params, body }) => store.updateContact(ctx, id(params), body));
  route('DELETE', '/api/contacts/:id', ({ ctx, params }) => store.deleteContact(ctx, id(params)));

  route('GET', '/api/deals', ({ ctx, url }) => store.listDeals(ctx, Object.fromEntries(url.searchParams)));
  route('POST', '/api/deals', ({ ctx, body }) => store.createDeal(ctx, body));
  route('GET', '/api/deals/:id', ({ ctx, params }) => store.getDeal(ctx, id(params)));
  route('PATCH', '/api/deals/:id', ({ ctx, params, body }) => store.updateDeal(ctx, id(params), body));
  route('POST', '/api/deals/:id/step', ({ ctx, params, body }) => store.completeDealStep(ctx, id(params), body));
  route('POST', '/api/deals/:id/won', ({ ctx, params, body }) => store.winDeal(ctx, id(params), body));
  route('POST', '/api/deals/:id/lost', ({ ctx, params, body }) => store.loseDeal(ctx, id(params), body));
  route('POST', '/api/deals/:id/reopen', ({ ctx, params, body }) => store.reopenDeal(ctx, id(params), body));

  route('GET', '/api/customers', ({ ctx, url }) => ({ subscriptions: store.listSubscriptions(ctx, { status: url.searchParams.get('status') || 'current' }) }));
  route('POST', '/api/customers', ({ ctx, body }) => store.createSubscription(ctx, body));
  route('GET', '/api/customers/:id', ({ ctx, params }) => store.getSubscription(ctx, id(params)));
  route('PATCH', '/api/customers/:id', ({ ctx, params, body }) => store.updateSubscription(ctx, id(params), body));
  route('POST', '/api/customers/:id/step', ({ ctx, params, body }) => store.completeSubscriptionStep(ctx, id(params), body));

  route('GET', '/api/invoices', ({ ctx, url }) => billing.listInvoices(ctx, { status: url.searchParams.get('status') || 'open', kind: url.searchParams.get('kind') || '' }));
  route('POST', '/api/invoices', ({ ctx, body }) => billing.createInvoice(ctx, body));
  route('GET', '/api/invoices/:id', ({ ctx, params }) => billing.getInvoice(ctx, id(params)));
  route('PATCH', '/api/invoices/:id', ({ ctx, params, body }) => billing.updateInvoice(ctx, id(params), body));
  route('DELETE', '/api/invoices/:id', ({ ctx, params }) => billing.deleteDraftInvoice(ctx, id(params)));
  route('POST', '/api/invoices/:id/issue', ({ ctx, params, body }) => billing.issueInvoice(ctx, id(params), body));
  route('POST', '/api/invoices/:id/credit', ({ ctx, params }) => billing.creditNoteFor(ctx, id(params)));
  route('POST', '/api/invoices/:id/convert', ({ ctx, params }) => billing.convertProforma(ctx, id(params)));
  route('POST', '/api/invoices/:id/lines', ({ ctx, params, body }) => billing.addInvoiceLine(ctx, id(params), body));
  route('PATCH', '/api/invoices/:id/lines/:line', ({ ctx, params, body }) => billing.updateInvoiceLine(ctx, id(params), Number(params.line), body));
  route('DELETE', '/api/invoices/:id/lines/:line', ({ ctx, params, body }) => billing.deleteInvoiceLine(ctx, id(params), Number(params.line), body));
  route('POST', '/api/quotes/:id/invoice', ({ ctx, params, body }) => billing.invoiceFromQuote(ctx, id(params), body));
  route('POST', '/api/customers/:id/invoice', ({ ctx, params }) => billing.invoiceFromSubscription(ctx, id(params)));
  route('GET', '/api/payments', ({ ctx }) => billing.listPayments(ctx));
  route('POST', '/api/payments', ({ ctx, body }) => billing.recordPayment(ctx, body));
  route('GET', '/api/payments/:id', ({ ctx, params }) => billing.getPayment(ctx, id(params)));
  route('DELETE', '/api/payments/:id', ({ ctx, params }) => billing.deletePayment(ctx, id(params)));
  route('GET', '/api/companies/:id/statement', ({ ctx, params, url }) => billing.statement(ctx, id(params), { currency: url.searchParams.get('currency') || undefined }));
  route('POST', '/api/emails', ({ ctx, body }) => outbox.sendDocument(ctx, body, { mailer, renderPdf }));
  route('GET', '/api/documents/:type/:id', ({ ctx, params, res }) => {
    res.raw = { body: outbox.documentFor(ctx, params.type, id(params)).page('url'), type: 'text/html; charset=utf-8',
      headers: { 'Content-Security-Policy': DOCUMENT_CSP, 'X-Frame-Options': 'SAMEORIGIN' } };
  });
  route('GET', '/api/documents/:type/:id/pdf', async ({ ctx, params, res }) => {
    const { pdf, filename } = await outbox.pdfFor(ctx, params.type, id(params), renderPdf);
    res.raw = { body: pdf, type: 'application/pdf', name: filename, inline: true };
  });
  route('GET', '/api/legal', ({ ctx }) => store.listLegal(ctx));
  route('GET', '/api/legal/:id', ({ ctx, params }) => store.getLegal(ctx, id(params)));
  route('PATCH', '/api/legal/:id', ({ ctx, params, body }) => store.updateLegal(ctx, id(params), body));
  route('POST', '/api/legal/:id/publish', ({ ctx, params }) => store.publishLegal(ctx, id(params)));
  route('POST', '/api/legal/:id/version', ({ ctx, params }) => store.newLegalVersion(ctx, id(params)));

  route('GET', '/api/quotes', ({ ctx, url }) => store.listQuotes(ctx, { status: url.searchParams.get('status') || 'open' }));
  route('POST', '/api/quotes', ({ ctx, body }) => store.createQuote(ctx, body));
  route('GET', '/api/quotes/:id', ({ ctx, params }) => store.getQuote(ctx, id(params)));
  route('PATCH', '/api/quotes/:id', ({ ctx, params, body }) => store.updateQuote(ctx, id(params), body));
  route('DELETE', '/api/quotes/:id', ({ ctx, params }) => store.deleteQuote(ctx, id(params)));
  route('POST', '/api/quotes/:id/status', ({ ctx, params, body }) => store.setQuoteStatus(ctx, id(params), body));
  route('POST', '/api/quotes/:id/duplicate', ({ ctx, params }) => store.duplicateQuote(ctx, id(params)));
  route('POST', '/api/quotes/:id/lines', ({ ctx, params, body }) => store.addQuoteLine(ctx, id(params), body));
  route('PATCH', '/api/quotes/:id/lines/:line', ({ ctx, params, body }) => store.updateQuoteLine(ctx, id(params), Number(params.line), body));
  route('DELETE', '/api/quotes/:id/lines/:line', ({ ctx, params, body }) => store.deleteQuoteLine(ctx, id(params), Number(params.line), body));

  route('POST', '/api/activities', ({ ctx, body }) => store.addActivity(ctx, body));
  route('DELETE', '/api/activities/:id', ({ ctx, params }) => store.deleteActivity(ctx, id(params)));

  route('GET', '/api/settings', ({ ctx }) => store.publicSettings(ctx));
  route('PATCH', '/api/settings', ({ ctx, body }) => store.updateSettings(ctx, body));
  route('GET', '/api/export/backup.json', ({ res }) => {
    const stamp = new Date(now()).toISOString().slice(0, 16).replace(/[:T]/g, '-');
    res.raw = { body: JSON.stringify(exportAll(db, now()), null, 1), type: 'application/json; charset=utf-8', name: `jakh-crm-backup-${stamp}.json` };
  });
  route('GET', '/api/export/:table.csv', ({ params, res }) => {
    const table = params.table;
    if (!CSV_TABLES.includes(table)) throw new HttpError(404, 'There is no such export.');
    res.raw = { body: csv(db, table), type: 'text/csv; charset=utf-8', name: `jakh-crm-${table}-${new Date(now()).toISOString().slice(0, 10)}.csv` };
  });

  async function intake(req, res) {
    if (req.method !== 'POST') return json(res, 405, { ok: false }, { Allow: 'POST' });
    const authorization = req.headers.authorization || '';
    const expected = settings(db).intake_key_sha256 || '';
    if (!authorization.startsWith('Bearer ') || !auth.intakeKeyMatches(expected, authorization.slice(7))) return json(res, 401, { ok: false });
    let values;
    try {
      values = cleanSubmission(parseJson(await readBody(req, MAX_INTAKE_BYTES)));
    } catch (error) {
      return json(res, error.status === 413 ? 413 : 400, { ok: false });
    }
    if (!values) return json(res, 400, { ok: false });
    const result = transaction(db, () => storeEnquiry(db, values, now()));
    if (result.created && notify) {
      const enquiry = get(db, 'SELECT * FROM enquiries WHERE id = ?', result.id);
      const due = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Dubai', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
        .format(new Date(replyDueAt(enquiry.received_at)));
      Promise.resolve(notify(enquiry, `${due} (UAE)`)).catch(() => console.warn(JSON.stringify({ event: 'crm_notify_failure' })));
    }
    return json(res, 200, { ok: true, id: result.id });
  }

  async function api(req, res, url) {
    const match = routes.map(entry => ({ entry, found: entry.regex.exec(url.pathname) })).filter(item => item.found);
    if (!match.length) return json(res, 404, { message: 'Not found.' });
    const hit = match.find(item => item.entry.method === req.method);
    if (!hit) return json(res, 405, { message: 'Method not allowed.' }, { Allow: [...new Set(match.map(item => item.entry.method))].join(', ') });
    const { entry, found } = hit;
    const params = Object.fromEntries(entry.names.map((name, index) => [name, found[index + 1]]));
    const unsafe = req.method !== 'GET';
    if (unsafe) {
      if (!sameOrigin(req)) return json(res, 403, { message: 'Open JAKH CRM from its own address and try again.' });
      if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(req.headers['content-type'] || '') && req.method !== 'DELETE') {
        return json(res, 415, { message: 'Send JSON.' });
      }
    }
    let session = null;
    if (!entry.open) {
      session = auth.session(db, cookies(req)[cookieName], now());
      if (!session) return json(res, 401, { message: 'Please sign in.' });
      if (unsafe && req.headers['x-csrf-token'] !== session.csrf) return json(res, 403, { message: 'Your session changed. Reload the page and try again.' });
    }
    const body = unsafe ? parseJson(await readBody(req, MAX_API_BYTES)) : {};
    const ctx = { db, now: now(), user: session?.user };
    const result = await entry.handler({ ctx, params, body, url, req, res, session });
    if (res.raw) {
      const disposition = res.raw.name ? { 'Content-Disposition': `${res.raw.inline ? 'inline' : 'attachment'}; filename="${res.raw.name.replace(/["\\\r\n]/g, '')}"` } : {};
      return send(res, 200, res.raw.body, { 'Content-Type': res.raw.type, 'Cache-Control': 'no-store', ...disposition, ...(res.raw.headers || {}) });
    }
    return json(res, 200, result ?? { ok: true });
  }

  function staticFile(req, res, url) {
    if (!['GET', 'HEAD'].includes(req.method)) return send(res, 405, '', { Allow: 'GET, HEAD' });
    const file = files.get(url.pathname === '/' ? '/index.html' : url.pathname);
    if (!file || url.pathname === '/index.html') return send(res, 404, 'Not found', { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
    const headers = { 'Content-Type': file.type, ETag: file.etag, 'Cache-Control': url.pathname === '/' ? 'no-store' : 'no-cache' };
    if (req.headers['if-none-match'] === file.etag) return send(res, 304, '', headers);
    return send(res, 200, req.method === 'HEAD' ? '' : file.body, headers);
  }

  return async function handle(req, res) {
    let url;
    try {
      url = new URL(req.url || '/', 'http://crm.invalid');
    } catch {
      return send(res, 400, 'Bad request');
    }
    try {
      if (url.pathname === '/jakh-intake/enquiry') return await intake(req, res);
      if (url.pathname === '/healthz') return send(res, 200, 'ok', { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
      if (url.pathname.startsWith('/api/')) return await api(req, res, url);
      return staticFile(req, res, url);
    } catch (error) {
      if (error instanceof HttpError) return json(res, error.status, { message: error.message, ...error.extra });
      console.warn(JSON.stringify({ event: 'crm_error', name: error?.name, message: String(error?.message || '').slice(0, 200) }));
      if (!res.headersSent) return json(res, 500, { message: 'Something went wrong. Reload the page and check your last change.' });
      res.end();
    }
  };
}
