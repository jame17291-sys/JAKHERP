// HTTP layer: static app, JSON API behind a session, and the website's intake.
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { extname, join } from 'node:path';
import { isIP } from 'node:net';
import * as auth from './auth.mjs';
import { CSV_TABLES, csv, exportAll } from './backup.mjs';
import { get, settings, transaction } from './db.mjs';
import { meta, replyDueAt } from './domain.mjs';
import { MAX_INTAKE_BYTES, cleanSubmission, spamNote, storeEnquiry } from './intake.mjs';
import * as billing from './billing.mjs';
import * as outbox from './outbox.mjs';
import { INVITE_TEXT, createPortal, endAccess, ensurePortalUser, recordEvent } from './portal.mjs';
import { alertOwner } from './mailer.mjs';
import { log } from './common.mjs';
import * as documents from './documents.mjs';
import * as service from './service.mjs';
import * as automation from './automation.mjs';
import * as attachments from './files.mjs';
import * as calendar from './calendar.mjs';
import * as announcements from './announcements.mjs';
import { createStripe, handleEvent } from './stripe.mjs';
import * as team from './team.mjs';
import * as importer from './importer.mjs';
import * as privacy from './privacy.mjs';
import * as usage from './usage.mjs';
import * as demo from './demo.mjs';
import { createInbound } from './inbound.mjs';
import * as reports from './reports.mjs';
import * as library from './library.mjs';
import * as lifecycle from './lifecycle.mjs';
import * as tickets from './tickets.mjs';
import * as store from './store.mjs';
import { HttpError } from './validate.mjs';

export const VERSION = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version;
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
  for (const [path, names] of [['/app.js', ['ui.js', 'pricing.js']], ['/index.html', ['app.css', 'app.js']]]) {
    const file = files.get(path);
    if (!file) continue;
    const body = Buffer.from(versioned(file.body.toString('utf8'), names));
    files.set(path, { ...file, body, etag: `"${createHash('sha256').update(body).digest('base64url').slice(0, 27)}"` });
  }
  return files;
}

function send(res, status, body, headers = {}) {
  const all = { ...SECURITY_HEADERS, ...headers };
  // Pages leave the server as written. Cloudflare otherwise adds its analytics script to every
  // proxied HTML page of the zone (the policy above blocks it, with a console error); no-transform
  // stops that. Scripts, styles and JSON stay compressible at the edge.
  if (/^text\/html\b/i.test(all['Content-Type'] || '') && !/\bno-transform\b/.test(all['Cache-Control'] || '')) {
    all['Cache-Control'] = `${all['Cache-Control'] || 'no-store'}, no-transform`;
  }
  res.writeHead(status, all);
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

export function createApp({ db, env = process.env, now = Date.now, notify = null, mailer = null, renderPdf = null, publicDir, fetchImpl = fetch }) {
  const origin = env.PUBLIC_ORIGIN || '';
  if (origin && !/^https?:\/\/[a-z0-9.-]+(?::\d+)?$/.test(origin)) throw new Error('PUBLIC_ORIGIN must be an origin such as https://ops.jakh.net');
  const secure = origin.startsWith('https://');
  const cookieName = secure ? '__Host-jakh_crm' : 'jakh_crm_dev';
  const trustedProxy = env.TRUST_PROXY_IP || '';
  if (trustedProxy && !isIP(trustedProxy)) throw new Error('TRUST_PROXY_IP must be one IP address');
  const limiter = auth.createLimiter();
  const uploads = library.createUploads();
  const files = publicDir ? loadStatic(publicDir) : new Map();
  const portalOrigin = env.PORTAL_ORIGIN || '';
  if (portalOrigin && !/^https?:\/\/[a-z0-9.-]+(?::\d+)?$/.test(portalOrigin)) throw new Error('PORTAL_ORIGIN must be an origin such as https://my.jakh.net');
  const portalHost = portalOrigin ? new URL(portalOrigin).host : '';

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

  function portalSameOrigin(req, wanted) {
    if (req.headers['sec-fetch-site'] === 'cross-site') return false;
    const presented = req.headers.origin;
    if (!presented) return req.headers['sec-fetch-site'] === 'same-origin';
    return wanted ? presented === wanted : presented === `http://${req.headers.host}`;
  }
  const stripe = createStripe(env, { fetchImpl });
  const portal = createPortal({ db, env, now, mailer, renderPdf, files, stripe,
    helpers: { send, readBody, cookies, clientIp, sameOrigin: portalSameOrigin } });
  const inbound = createInbound({ db, env, now, mailer, fetchImpl, portal });

  function cookie(value, maxAgeSeconds) {
    return `${cookieName}=${value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAgeSeconds}${secure ? '; Secure' : ''}`;
  }

  const routes = [];
  const route = (method, pattern, handler, { open = false, limit = MAX_API_BYTES } = {}) => routes.push({ method, ...compile(pattern), handler, open, limit });
  const id = params => Number(params.id);

  route('POST', '/api/login', ({ body, req, res }) => {
    const result = auth.login(db, limiter, { email: body.email, password: body.password, code: body.code, ip: clientIp(req) }, now());
    res.setHeader('Set-Cookie', cookie(result.token, Math.floor(auth.SESSION_MAX_MS / 1000)));
    return { user: result.user, csrf: result.csrf };
  }, { open: true });
  route('GET', '/api/session', ({ session }) => ({ user: session.user, csrf: session.csrf, version: VERSION, meta: { ...meta(), teamRoles: team.ROLE_NAMES, announcementLevels: announcements.LEVELS, libraryAccess: library.LIBRARY_ACCESS,
    milestoneStatuses: service.MILESTONE_STATUSES, customerDocumentKinds: service.DOCUMENT_KINDS },
    settings: store.publicSettings({ db }), team: team.userOptions(db),
    services: { email: Boolean(mailer), pdf: Boolean(renderPdf), portal: portalOrigin || '/portal/', cards: stripe ? stripe.mode : null } }));
  route('POST', '/api/invite/accept', ({ body }) => team.acceptInvite(db, body, now()), { open: true });
  route('GET', '/api/users', () => ({ users: team.listUsers(db, now()), roles: team.ROLES }));
  // Links in emails use the public address; on a development machine without one, the address in use.
  const linkOrigin = req => origin || `http://${req.headers.host}`;
  route('POST', '/api/users', ({ ctx, body, req }) => team.inviteUser(ctx, body, { mailer, origin: linkOrigin(req) }));
  route('PATCH', '/api/users/:id', ({ ctx, params, body }) => team.updateUser(ctx, id(params), body));
  route('POST', '/api/users/:id/invite', ({ ctx, params, req }) => team.resendInvite(ctx, id(params), { mailer, origin: linkOrigin(req) }));
  route('GET', '/api/announcements', ({ ctx }) => ({ announcements: announcements.listAnnouncements(ctx) }));
  route('POST', '/api/announcements', ({ ctx, body }) => announcements.createAnnouncement(ctx, body));
  route('PATCH', '/api/announcements/:id', ({ ctx, params, body }) => announcements.updateAnnouncement(ctx, id(params), body));
  route('DELETE', '/api/announcements/:id', ({ ctx, params }) => announcements.deleteAnnouncement(ctx, id(params)));
  route('POST', '/api/announcements/:id/email', ({ ctx, params }) => announcements.emailAnnouncement(ctx, id(params), { mailer, portalOrigin }));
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
  route('GET', '/api/account', ({ session }) => ({ sessions: auth.sessionCount(db, session.user.id, now()), two_factor: auth.twoFactorStatus(db, session.user.id) }));
  route('POST', '/api/2fa/setup', ({ session }) => auth.startTwoFactor(db, session.user));
  route('POST', '/api/2fa/enable', ({ session, body }) => auth.enableTwoFactor(db, session.user.id, body.code, now()));
  route('POST', '/api/2fa/disable', ({ session, body }) => auth.disableTwoFactor(db, session.user.id, body.password, body.code, now()));
  route('POST', '/api/2fa/recovery', ({ session, body }) => auth.newRecovery(db, session.user.id, body.password));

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
  route('PATCH', '/api/deals/:id', ({ ctx, params, body }) => {
    const before = get(db, 'SELECT owner_id, title FROM deals WHERE id = ?', id(params));
    const result = store.updateDeal(ctx, id(params), body);
    const after = get(db, 'SELECT owner_id FROM deals WHERE id = ?', id(params));
    if (before && after.owner_id !== before.owner_id) team.notifyAssignment(ctx, { mailer, origin }, after.owner_id, `Deal assigned to you: ${before.title}`, `/deals/${id(params)}`);
    return result;
  });
  route('POST', '/api/deals/:id/step', ({ ctx, params, body }) => store.completeDealStep(ctx, id(params), body));
  route('POST', '/api/deals/:id/won', ({ ctx, params, body }) => store.winDeal(ctx, id(params), body));
  route('POST', '/api/deals/:id/lost', ({ ctx, params, body }) => store.loseDeal(ctx, id(params), body));
  route('POST', '/api/deals/:id/reopen', ({ ctx, params, body }) => store.reopenDeal(ctx, id(params), body));

  route('GET', '/api/customers', ({ ctx, url }) => ({ subscriptions: store.listSubscriptions(ctx, { status: url.searchParams.get('status') || 'current' }) }));
  route('POST', '/api/customers', ({ ctx, body }) => store.createSubscription(ctx, body));
  route('GET', '/api/customers/:id', ({ ctx, params }) => store.getSubscription(ctx, id(params)));
  route('PATCH', '/api/customers/:id', ({ ctx, params, body }) => store.updateSubscription(ctx, id(params), body));
  route('POST', '/api/customers/:id/step', ({ ctx, params, body }) => store.completeSubscriptionStep(ctx, id(params), body));
  route('POST', '/api/customers/:id/activate', ({ ctx, params, body }) => lifecycle.activate(ctx, id(params), body));
  route('POST', '/api/customers/:id/renew', ({ ctx, params, body }) => lifecycle.renew(ctx, id(params), body));
  route('POST', '/api/customers/:id/renewal', ({ ctx, params, body }) => lifecycle.setRenewal(ctx, id(params), body));
  route('POST', '/api/customers/:id/end', ({ ctx, params, body }) => lifecycle.end(ctx, id(params), body));
  route('POST', '/api/customers/:id/users', ({ ctx, params, body }) => lifecycle.changeUsers(ctx, id(params), body));
  route('POST', '/api/customers/:id/usage', ({ ctx, params, body }) => lifecycle.recordUsage(ctx, id(params), body));
  route('POST', '/api/customers/:id/task', ({ ctx, params, body }) => lifecycle.setTask(ctx, id(params), body));
  route('POST', '/api/customers/:id/usage/connect', ({ ctx, params }) => usage.connectUsage(ctx, id(params)));
  route('POST', '/api/customers/:id/usage/disconnect', ({ ctx, params }) => usage.disconnectUsage(ctx, id(params)));
  route('POST', '/api/customers/:id/usage/check', ({ ctx, params }) => usage.checkUsage(ctx, id(params), fetchImpl));
  route('POST', '/api/customers/:id/usage/report', ({ ctx, params }) => usage.reportSubscription(ctx, id(params), fetchImpl));
  // What the customer follows in the portal: milestones, maintenance hours, service notes, a new price, documents and guides.
  const dated = (date, language) => documents.docDate(date, documents.WORDS[language]);
  route('POST', '/api/customers/:id/milestones/standard', ({ ctx, params, body }) => service.addStandardMilestones(ctx, id(params), body));
  route('POST', '/api/customers/:id/milestones', ({ ctx, params, body }) => service.addMilestone(ctx, id(params), body));
  route('PATCH', '/api/customers/milestones/:id', ({ ctx, params, body }) => {
    const result = service.updateMilestone(ctx, id(params), body);
    if (result.became === 'ready') {
      const row = service.milestones(ctx, get(db, 'SELECT subscription_id FROM milestones WHERE id = ?', result.id).subscription_id).find(item => item.id === result.id);
      portal.mail.toAdmins(result.company_id, 'milestone', language => ({ title: language === 'ar' && row.title_ar ? row.title_ar : row.title_en, by: dated(row.answer_by, language) }), { path: '/portal/project' }).catch(() => {});
    }
    return { id: result.id };
  });
  route('DELETE', '/api/customers/milestones/:id', ({ ctx, params }) => service.deleteMilestone(ctx, id(params)));
  route('POST', '/api/customers/:id/hours', ({ ctx, params, body }) => service.addHours(ctx, id(params), body));
  route('DELETE', '/api/customers/hours/:id', ({ ctx, params }) => service.deleteHours(ctx, id(params)));
  route('POST', '/api/customers/:id/notes', ({ ctx, params, body }) => {
    const result = service.saveNote(ctx, id(params), body);
    const month = language => new Intl.DateTimeFormat(documents.WORDS[language].locale, { month: 'long', year: 'numeric', timeZone: 'UTC', numberingSystem: 'latn' }).format(new Date(`${body.month}-01T00:00:00Z`));
    if (body.email === true) portal.mail.toAdmins(result.company_id, 'note', language => ({ month: month(language) }), { path: `/portal/service-notes/${result.id}` }).catch(() => {});
    return { id: result.id };
  });
  route('POST', '/api/customers/:id/price', ({ ctx, params, body }) => {
    const { facts, ...result } = lifecycle.announcePrice(ctx, id(params), body);
    if (facts) {
      portal.mail.toAdmins(facts.company_id, 'price', language => ({ from: dated(facts.from, language), by: dated(facts.by, language), price: documents.money(facts.price_cents, facts.currency), now: documents.money(facts.now_cents, facts.currency) }),
        { path: '/portal/subscription' }).catch(() => {});
    }
    return result;
  });
  route('POST', '/api/customer-documents', ({ ctx, body }) => {
    const result = service.shareDocument(ctx, uploads, body);
    if (body.email === true) portal.mail.toAdmins(result.company_id, 'document', { title: result.title }, { path: '/portal/documents' }).catch(() => {});
    return { id: result.id };
  });
  route('GET', '/api/customer-documents/:id', ({ ctx, params, res }) => {
    attachments.download(send, res, service.sharedFile(ctx, id(params)));
    res.done = true;
  });
  route('DELETE', '/api/customer-documents/:id', ({ ctx, params }) => service.unshareDocument(ctx, id(params)));
  route('GET', '/api/announcements/guides', ({ ctx }) => ({ guides: service.guides(ctx) }));
  route('POST', '/api/announcements/guides', ({ ctx, body }) => service.saveGuide(ctx, null, body));
  route('PATCH', '/api/announcements/guides/:id', ({ ctx, params, body }) => service.saveGuide(ctx, id(params), body));
  route('DELETE', '/api/announcements/guides/:id', ({ ctx, params }) => service.deleteGuide(ctx, id(params)));
  route('POST', '/api/import/preview', ({ ctx, body }) => importer.runImport(ctx, { kind: body.kind, csv: body.csv, dryRun: true }), { limit: 3 * 1024 * 1024 });
  route('POST', '/api/import', ({ ctx, body }) => importer.runImport(ctx, { kind: body.kind, csv: body.csv, dryRun: false }), { limit: 3 * 1024 * 1024 });
  route('GET', '/api/import/template/:table.csv', ({ params, res }) => {
    res.raw = { body: importer.template(params.table), type: 'text/csv; charset=utf-8', name: `jakh-crm-${params.table}-template.csv` };
  });
  // Addresses travel in the request body, never in a URL (and so never in a log).
  route('GET', '/api/privacy', ({ ctx }) => ({ log: privacy.privacyLog(ctx) }));
  route('POST', '/api/privacy/find', ({ ctx, body }) => privacy.findPerson(ctx, body.email));
  route('POST', '/api/privacy/export', ({ ctx, body }) => privacy.exportPerson(ctx, body.email));
  route('POST', '/api/privacy/erase', ({ ctx, body }) => privacy.erasePerson(ctx, body));
  route('POST', '/api/privacy/clean-up', ({ ctx }) => privacy.retentionCleanUp(ctx));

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
  route('POST', '/api/payments', async ({ ctx, body }) => {
    const result = billing.recordPayment(ctx, body);
    return body.email_receipt === true ? { ...result, receipt: await outbox.emailReceipt(ctx, result.id, { mailer, renderPdf, portal }) } : result;
  });
  route('POST', '/api/payments/:id/apply', ({ ctx, params }) => billing.applyPayment(ctx, id(params)));
  route('GET', '/api/payments/:id', ({ ctx, params }) => billing.getPayment(ctx, id(params)));
  route('DELETE', '/api/payments/:id', ({ ctx, params }) => billing.deletePayment(ctx, id(params)));
  route('GET', '/api/companies/:id/statement', ({ ctx, params, url }) => billing.statement(ctx, id(params), { currency: url.searchParams.get('currency') || undefined }));
  route('POST', '/api/emails', ({ ctx, body }) => outbox.sendDocument(ctx, body, { mailer, renderPdf, portal }));
  // A customer's people in the portal: access, who may sign, the main contact, and a lost second sign-in step.
  route('POST', '/api/contacts/:id/portal', async ({ ctx, params, body }) => {
    const contact = get(db, 'SELECT * FROM contacts WHERE id = ?', id(params));
    if (!contact) throw new HttpError(404, 'This contact no longer exists.');
    const account = get(db, 'SELECT * FROM portal_users WHERE contact_id = ?', contact.id);
    const at = new Date(now()).toISOString();
    const event = (kind, name) => recordEvent(db, { companyId: account?.company_id ?? contact.company_id, actor: 'JAKH', kind, detail: name, at });
    const companyName = () => get(db, 'SELECT name FROM companies WHERE id = ?', account.company_id).name;
    if (body.action === 'revoke') {
      if (account) {
        transaction(db, () => {
          endAccess(db, account.id);
          if (account.active) event('removed', account.name);
        });
        if (account.active) portal.mail.send(account, 'removed', { company: companyName(), who: '' }).catch(() => {});
      }
      const main = account && get(db, 'SELECT id FROM portal_users WHERE company_id = ? AND active = 1 AND main_contact = 1', account.company_id);
      return { portal: 'revoked', needs_main: Boolean(account && !main && get(db, 'SELECT id FROM portal_users WHERE company_id = ? AND active = 1', account.company_id)) };
    }
    if (['admin', 'member', 'main', 'reset_two_step'].includes(body.action)) {
      if (!account?.active) throw new HttpError(400, 'This person has no portal access. Invite them first.');
      if (body.action === 'member' && account.main_contact) throw new HttpError(400, 'The main contact stays an admin. Make someone else the main contact first.');
      transaction(db, () => {
        if (body.action === 'reset_two_step') {
          db.prepare('UPDATE portal_users SET totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL, recovery_hashes = NULL WHERE id = ?').run(account.id);
          db.prepare('DELETE FROM portal_sessions WHERE portal_user_id = ?').run(account.id);
          db.prepare('DELETE FROM portal_tokens WHERE portal_user_id = ?').run(account.id);
          event('two_step_off', null);
        } else {
          if (body.action === 'main') {
            db.prepare('UPDATE portal_users SET main_contact = 0 WHERE company_id = ?').run(account.company_id);
            db.prepare("UPDATE portal_users SET main_contact = 1, all_tickets = 1, role = 'admin' WHERE id = ?").run(account.id);
          } else db.prepare('UPDATE portal_users SET role = ? WHERE id = ?').run(body.action, account.id);
          event('role', account.name);
        }
        log(ctx, 'system', { admin: `${account.name} is now a portal admin: they can accept quotations and give notice.`, member: `${account.name} is now a portal member: they see everything and cannot sign.`,
          main: `${account.name} is now the main contact in the portal.`, reset_two_step: `Second sign-in step of ${account.name} reset; they are signed out.` }[body.action], { company_id: account.company_id, contact_id: contact.id });
      });
      const role = body.action === 'member' ? 'member' : 'admin';
      if (body.action !== 'reset_two_step' && role !== account.role) portal.mail.send(account, 'role', { who: store.businessSettings(db).legal_name, company: companyName(), role }).catch(() => {});
      return { portal: body.action };
    }
    if (!mailer) throw new HttpError(503, 'Email is not set up on this server, so the invitation cannot be sent.');
    const user = ensurePortalUser(db, contact.id, at);
    if (!user) throw new HttpError(400, 'The contact needs a company and an email address that no other contact uses.');
    const words = INVITE_TEXT[user.language] || INVITE_TEXT.en;
    const company = get(db, 'SELECT name FROM companies WHERE id = ?', user.company_id).name;
    const settings = store.businessSettings(db);
    await mailer({ to: user.email, subject: words.subject, fromName: settings.legal_name, replyTo: settings.business_email || undefined,
      text: words.text(user.name, portal.issueLink(user.id, '/portal/', { days: 7 }), company) });
    db.prepare('UPDATE portal_users SET invited_at = ? WHERE id = ?').run(at, user.id);
    if (!account?.active) recordEvent(db, { companyId: user.company_id, actor: 'JAKH', kind: 'invited', detail: user.name, at });
    return { portal: 'invited', email: user.email, role: user.role };
  });
  route('GET', '/api/tickets', ({ ctx, url }) => ({ tickets: tickets.listTickets(ctx, { status: url.searchParams.get('status') || 'open', assignee: url.searchParams.get('assignee') || '' }) }));
  route('GET', '/api/tickets/:id', ({ ctx, params }) => tickets.getTicket(ctx, id(params)));
  route('PATCH', '/api/tickets/:id', ({ ctx, params, body }) => {
    const before = get(db, 'SELECT assignee_id, number, subject, status FROM tickets WHERE id = ?', id(params));
    const result = tickets.updateTicket(ctx, id(params), body);
    const after = get(db, 'SELECT assignee_id, status FROM tickets WHERE id = ?', id(params));
    // The customer hears when their request ends; closing one that was resolved already needs no second email.
    if (after.status !== before.status && (after.status === 'resolved' || (after.status === 'closed' && before.status !== 'resolved'))) portal.mail.onRequest(id(params), after.status).catch(() => {});
    if (before && after.assignee_id !== before.assignee_id) team.notifyAssignment(ctx, { mailer, origin }, after.assignee_id, `Ticket ${before.number} assigned to you: ${before.subject}`, `/support/${id(params)}`);
    return result;
  });
  route('GET', '/api/files/:id', ({ params, res }) => {
    attachments.download(send, res, attachments.fileWithTicket(db, id(params)));
    res.done = true;
  });
  route('GET', '/api/library', ({ ctx }) => ({ documents: library.listLibrary(ctx) }));
  route('POST', '/api/library', ({ ctx, body }) => library.createLibraryDocument(ctx, uploads, body));
  route('POST', '/api/library/uploads', ({ ctx, body }) => uploads.start(ctx, body));
  route('POST', '/api/library/uploads/part', ({ ctx, body }) => uploads.part(ctx, body), { limit: 1024 * 1024 });
  route('GET', '/api/library/files/:id', ({ ctx, params, res }) => {
    attachments.download(send, res, library.libraryFile(ctx, id(params)));
    res.done = true;
  });
  route('PATCH', '/api/library/:id', ({ ctx, params, body }) => library.updateLibraryDocument(ctx, id(params), body));
  route('DELETE', '/api/library/:id', ({ ctx, params }) => library.deleteLibraryDocument(ctx, id(params)));
  route('POST', '/api/library/:id/files', ({ ctx, params, body }) => library.addLibraryVersion(ctx, uploads, id(params), body));
  route('POST', '/api/tickets/:id/reply', async ({ ctx, params, body }) => {
    tickets.addMessage(ctx, id(params), { author: 'staff', body: body.body, internal: body.internal === true, status: body.status || null, files: attachments.acceptFiles(body.files) });
    const data = tickets.getTicket(ctx, id(params));
    // Everyone who follows the request gets the answer, each with a link of their own.
    if (body.internal !== true) portal.mail.onRequest(id(params), 'answer', { body: body.body, files: data.messages.at(-1).files.map(file => file.name).join(', ') }).catch(() => {});
    return data;
  }, { limit: 24 * 1024 * 1024 });
  route('GET', '/api/documents/:type/:id', ({ ctx, params, res }) => {
    res.raw = { body: outbox.documentFor(ctx, params.type, id(params)).page('url'), type: 'text/html; charset=utf-8',
      headers: { 'Content-Security-Policy': DOCUMENT_CSP, 'X-Frame-Options': 'SAMEORIGIN' } };
  });
  route('GET', '/api/documents/:type/:id/pdf', async ({ ctx, params, res }) => {
    const { pdf, filename } = await outbox.pdfFor(ctx, params.type, id(params), renderPdf);
    res.raw = { body: pdf, type: 'application/pdf', name: filename, inline: true };
  });
  route('GET', '/api/reports', ({ ctx }) => reports.businessReport(ctx));
  route('GET', '/api/reports/mrr.csv', ({ ctx, res }) => {
    res.raw = { body: reports.movementCsv(ctx), type: 'text/csv; charset=utf-8', name: `jakh-mrr-${new Date(now()).toISOString().slice(0, 10)}.csv` };
  });
  route('GET', '/api/inbound', () => ({ emails: inbound.recent() }));
  route('POST', '/api/deals/:id/invite', async ({ ctx, params, body }) => {
    await calendar.sendDemoInvite(ctx, id(params), body, { mailer });
    return store.getDeal(ctx, id(params));
  });
  route('POST', '/api/deals/:id/demo', ({ ctx, params, body }) => demo.grantDemo(ctx, id(params), body, fetchImpl));
  route('POST', '/api/demo/:id/extend', ({ ctx, params, body }) => demo.extendDemo(ctx, id(params), body, fetchImpl));
  route('POST', '/api/demo/:id/revoke', ({ ctx, params }) => demo.revokeDemo(ctx, id(params), fetchImpl));
  route('POST', '/api/demo/sync', ({ ctx }) => demo.syncDemo(ctx, fetchImpl));
  route('GET', '/api/deals/:id/demo.ics', ({ ctx, params, res }) => {
    res.raw = { body: calendar.demoFile(ctx, id(params)), type: 'text/calendar; charset=utf-8', name: `jakh-demo-${id(params)}.ics` };
  });
  route('GET', '/api/reports/vat', ({ ctx, url }) => billing.vatReport(ctx, Object.fromEntries(url.searchParams)));
  route('GET', '/api/reports/vat.csv', ({ ctx, url, res }) => {
    const report = billing.vatReport(ctx, Object.fromEntries(url.searchParams));
    res.raw = { body: billing.vatCsv(report), type: 'text/csv; charset=utf-8', name: `jakh-vat-${report.from}-${report.to}.csv` };
  });
  route('GET', '/api/automation', ({ ctx }) => ({ runs: automation.lastRuns(ctx) }));
  route('POST', '/api/automation/run', async ({ ctx }) => automation.runDaily(ctx, { mailer, renderPdf, portal, env, fetchImpl }));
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

  /** Stripe's signed webhook: only a valid signature on this exact body is acted on. */
  async function stripeWebhook(req, res) {
    if (req.method !== 'POST') return json(res, 405, { ok: false }, { Allow: 'POST' });
    if (!stripe) return json(res, 404, { ok: false });
    let raw;
    try {
      raw = await readBody(req, 1024 * 1024);
    } catch (error) {
      return json(res, error.status === 413 ? 413 : 400, { ok: false });
    }
    const event = stripe.verify(raw, req.headers['stripe-signature'], now());
    if (!event) return json(res, 400, { ok: false });
    const ctx = { db, now: now(), user: null };
    const outcome = transaction(db, () => handleEvent(ctx, event));
    if (outcome?.recorded) {
      // After the answer to Stripe: a slow email must not make it send the event again.
      setImmediate(async () => {
        const receipt = await outbox.emailReceipt(ctx, outcome.recorded, { mailer, renderPdf, portal });
        await alertOwner(mailer, env, { subject: `Card payment received for ${outcome.invoice}`,
          text: `${(outcome.amount / 100).toFixed(2)} ${outcome.currency} was paid by card for invoice ${outcome.invoice}. It is recorded in Billing; Stripe's fee is not deducted there.\n\n${receipt.sent ? `The receipt was emailed to ${receipt.to}.` : `The receipt was not emailed: ${receipt.reason}`}` });
      });
    }
    return json(res, 200, { ok: true });
  }

  /** Brevo inbound parsing: the key as a bearer token or as the Basic password. */
  async function inboundMail(req, res) {
    if (req.method !== 'POST') return json(res, 405, { ok: false }, { Allow: 'POST' });
    const authorization = req.headers.authorization || '';
    const presented = authorization.startsWith('Bearer ') ? authorization.slice(7)
      : authorization.startsWith('Basic ') ? Buffer.from(authorization.slice(6), 'base64').toString('utf8').split(':').slice(1).join(':') : '';
    if (!auth.intakeKeyMatches(settings(db).inbound_key_sha256 || '', presented)) return json(res, 401, { ok: false });
    let payload;
    try {
      payload = parseJson(await readBody(req, 4 * 1024 * 1024));
    } catch (error) {
      return json(res, error.status === 413 ? 413 : 400, { ok: false });
    }
    return json(res, 200, { ok: true, ...(await inbound.receive(payload)) });
  }

  async function intake(req, res) {
    if (req.method !== 'POST') return json(res, 405, { ok: false }, { Allow: 'POST' });
    const authorization = req.headers.authorization || '';
    const expected = settings(db).intake_key_sha256 || '';
    if (!authorization.startsWith('Bearer ') || !auth.intakeKeyMatches(expected, authorization.slice(7))) return json(res, 401, { ok: false });
    let values, spam;
    try {
      const payload = parseJson(await readBody(req, MAX_INTAKE_BYTES));
      values = cleanSubmission(payload);
      spam = spamNote(payload);
    } catch (error) {
      return json(res, error.status === 413 ? 413 : 400, { ok: false });
    }
    if (!values) return json(res, 400, { ok: false });
    const result = transaction(db, () => storeEnquiry(db, values, now(), spam ? { status: 'spam', notes: spam } : {}));
    // Likely spam waits in the Spam list without a new-enquiry email.
    if (result.created && notify && !spam) {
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
    const body = unsafe ? parseJson(await readBody(req, entry.limit)) : {};
    if (session && !(unsafe ? team.canWrite(session.user.role, req.method, url.pathname, body) : team.canRead(session.user.role, url.pathname))) {
      return json(res, 403, { message: `${team.ROLE_NAMES[session.user.role] || 'This'} accounts cannot do this. Ask an admin.` });
    }
    const ctx = { db, now: now(), user: session?.user };
    const result = await entry.handler({ ctx, params, body, url, req, res, session });
    if (res.done) return undefined;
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

  async function handle(req, res) {
    let url;
    try {
      url = new URL(req.url || '/', 'http://crm.invalid');
    } catch {
      return send(res, 400, 'Bad request');
    }
    try {
      const onPortalHost = portalHost && req.headers.host === portalHost;
      if (onPortalHost || (!portalHost && url.pathname.startsWith('/portal'))) {
        if (onPortalHost && url.pathname === '/') return send(res, 302, '', { Location: '/portal/', 'Cache-Control': 'no-store' });
        if (url.pathname.startsWith('/portal')) {
          const handled = await portal.handle(req, res, url, outbox);
          if (handled !== null) return handled;
          return staticFile(req, res, url);
        }
        if (url.pathname.startsWith('/fonts/') || url.pathname === '/icon.svg') return staticFile(req, res, url);
        return send(res, 404, 'Not found', { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
      }
      if (portalHost && url.pathname.startsWith('/portal')) return send(res, 404, 'Not found', { 'Content-Type': 'text/plain; charset=utf-8' });
      if (url.pathname === '/jakh-intake/enquiry') return await intake(req, res);
      if (url.pathname === '/jakh-inbound/brevo') return await inboundMail(req, res);
      if (url.pathname === '/jakh-payments/stripe') return await stripeWebhook(req, res);
      if (url.pathname === '/healthz') {
        db.prepare('SELECT 1').get();   // the database answers, or this is a 500 and the container is unhealthy
        return send(res, 200, 'ok', { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
      }
      if (url.pathname.startsWith('/api/')) return await api(req, res, url);
      return staticFile(req, res, url);
    } catch (error) {
      if (error instanceof HttpError) return json(res, error.status, { message: error.message, ...error.extra });
      console.warn(JSON.stringify({ event: 'crm_error', name: error?.name, message: String(error?.message || '').slice(0, 200) }));
      if (!res.headersSent) return json(res, 500, { message: 'Something went wrong. Reload the page and check your last change.' });
      res.end();
    }
  }
  handle.runDaily = () => automation.runDaily({ db, now: now(), user: null }, { mailer, renderPdf, portal, env, fetchImpl });
  handle.reportSubscriptions = () => usage.reportChangedSubscriptions({ db, now: now(), user: null }, fetchImpl);
  return handle;
}
