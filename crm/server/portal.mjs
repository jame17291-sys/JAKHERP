// The customer portal (my.jakh.net/portal): sign-in by emailed link, then the
// customer's own subscription, project, quotations (accept and sign online), invoices,
// receipts, documents and support. Server-rendered pages, English or Arabic.
// Every query is limited to the signed-in customer's company. Members read; only an
// admin of the customer (or the person a quotation is addressed to) commits the company.
import { createHash, randomBytes } from 'node:crypto';
import { all, get, insert, run, touch, transaction } from './db.mjs';
import { businessSettings, iso, log, today } from './common.mjs';
import * as billing from './billing.mjs';
import * as docs from './documents.mjs';
import { addDays, dubaiDate, monthlyCents, quoteTotals } from './domain.mjs';
import { html, raw } from './html.mjs';
import { alertOwner, isEmail } from './mailer.mjs';
import * as store from './store.mjs';
import * as tickets from './tickets.mjs';
import * as attachments from './files.mjs';
import * as service from './service.mjs';
import { createPortalMail } from './portal_mail.mjs';
import { newRecoveryCodes, newSecret, otpauthUri, useRecoveryCode, verifyCode } from './totp.mjs';
import { HttpError, rules as r } from './validate.mjs';
import { packName, packOf } from '../public/pricing.js';
import * as announcements from './announcements.mjs';
import { AR_CATEGORIES, AR_PRIORITIES, WORDS } from './portal_words.mjs';

export { WORDS };

const LINK_MINUTES = 20;
const SESSION_IDLE_MS = 7 * 24 * 3600 * 1000;
const SESSION_MAX_MS = 30 * 24 * 3600 * 1000;
const MAX_FORM = 256 * 1024;
const MAX_UPLOAD = 24 * 1024 * 1024;
const PRIVACY_PAGE = { en: 'https://jakh.net/en/privacy/', ar: 'https://jakh.net/ar/privacy/' };
const sha256 = value => createHash('sha256').update(value).digest('hex');
const token = () => randomBytes(32).toString('base64url');
const WEB_TEXT = { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' };

/** A page of the portal to return to, or the overview: never another site, a sign-in link or an action. */
function safeNext(value) {
  const path = String(value || '');
  return path.length <= 200 && /^\/portal\/(?!auth|lang|sign-)[A-Za-z0-9/_-]*(\?[A-Za-z0-9=&%+._-]*)?$/.test(path) && !path.includes('//') ? path : '/portal/';
}

export const namedLimit = db => Number(businessSettings(db).named_contacts) || 3;

/** The customer's history (who signed, invited, removed …), shown to its admins under Team. */
export function recordEvent(db, { companyId, portalUserId = null, actor, kind, detail = null, at }) {
  insert(db, 'portal_events', { company_id: companyId, portal_user_id: portalUserId, actor, kind, detail, created_at: at });
}

/** The portal account of a company contact (created when first needed; email from the contact).
 *  Only a deliberate invitation turns removed access back on: emailing a document passes
 *  { reactivate: false } and gets null for a removed account. The first person of a customer is its
 *  main contact and admin; everyone after that is a member until an admin or JAKH says otherwise. */
export function ensurePortalUser(db, contactId, at, { reactivate = true } = {}) {
  const contact = get(db, 'SELECT * FROM contacts WHERE id = ?', contactId);
  if (!contact?.company_id || !isEmail(contact.email || '')) return null;
  const existing = get(db, 'SELECT * FROM portal_users WHERE contact_id = ?', contactId);
  const standing = id => {
    const others = all(db, 'SELECT main_contact, named_contact FROM portal_users WHERE company_id = ? AND active = 1 AND id != ?', contact.company_id, id);
    const main = others.some(row => row.main_contact) ? 0 : 1;
    return { main_contact: main, all_tickets: main, role: main ? 'admin' : 'member', named_contact: others.filter(row => row.named_contact).length < namedLimit(db) ? 1 : 0 };
  };
  if (existing) {
    const moved = existing.company_id !== contact.company_id;
    if ((!existing.active || moved) && !reactivate) return null;
    if (!existing.active || moved) {
      const fresh = standing(existing.id);
      run(db, 'UPDATE portal_users SET company_id = ?, active = 1, main_contact = ?, all_tickets = ?, role = ?, named_contact = ? WHERE id = ?', contact.company_id,
        fresh.main_contact, fresh.all_tickets, fresh.role, fresh.named_contact, existing.id);
    }
    if (existing.email.toLowerCase() !== contact.email.toLowerCase() || !existing.active || moved) {
      run(db, 'UPDATE portal_users SET email = ?, name = ? WHERE id = ?', contact.email, contact.name, existing.id);
    }
    return get(db, 'SELECT * FROM portal_users WHERE id = ?', existing.id);
  }
  if (get(db, 'SELECT id FROM portal_users WHERE email = ?', contact.email)) return null;   // that address belongs to another contact's account
  const id = insert(db, 'portal_users', { company_id: contact.company_id, contact_id: contact.id, email: contact.email, name: contact.name,
    language: contact.language || 'en', active: 1, invited_at: at, created_at: at, ...standing(0) });
  return get(db, 'SELECT * FROM portal_users WHERE id = ?', id);
}

/** Ends a person's access at once: signed out, links dead, and no longer a contact for support. */
export function endAccess(db, id) {
  run(db, 'UPDATE portal_users SET active = 0, main_contact = 0, named_contact = 0, all_tickets = 0, totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL, recovery_hashes = NULL WHERE id = ?', id);
  run(db, 'DELETE FROM portal_sessions WHERE portal_user_id = ?', id);
  run(db, 'DELETE FROM portal_tokens WHERE portal_user_id = ?', id);
}

export const INVITE_TEXT = {
  en: { subject: 'Your JAKH customer portal', text: (name, link, company) => `Hello ${name},\n\nYou now have access to the JAKH customer portal for ${company}: your subscription, quotations, invoices, receipts, agreements and support requests in one place.\n\nSign in here (the link works once, within 7 days):\n${link}\n\nAfterwards, sign in any time at the portal address with your email.` },
  ar: { subject: 'بوابة عملاء JAKH', text: (name, link, company) => `مرحباً ${name}،\n\nأصبح بإمكانكم الدخول إلى بوابة عملاء JAKH الخاصة بـ ${company}: الاشتراك وعروض الأسعار والفواتير والإيصالات والاتفاقيات وطلبات الدعم في مكان واحد.\n\nادخلوا من هنا (الرابط صالح لمرة واحدة خلال 7 أيام):\n${link}\n\nوبعد ذلك يمكنكم الدخول في أي وقت من عنوان البوابة باستخدام بريدكم الإلكتروني.` },
};

export function createPortal({ db, env, now, mailer, renderPdf, files, helpers, stripe = null }) {
  const origin = env.PORTAL_ORIGIN || '';
  const secure = origin.startsWith('https://');
  const cookieName = secure ? '__Host-jakh_portal' : 'jakh_portal_dev';
  const { send, readBody, cookies, clientIp, sameOrigin } = helpers;
  const attempts = new Map();
  const ctxOf = () => ({ db, now: now(), user: null });
  const mail = createPortalMail({ db, now, mailer, issueLink });
  // Emails go out beside the answer: a slow or refused email never holds up or fails what was saved.
  const later = work => { Promise.resolve().then(work).catch(() => console.warn(JSON.stringify({ event: 'crm_portal_mail_failure' }))); };

  function limited(key, max) {
    const time = now();
    const list = (attempts.get(key) || []).filter(at => time - at < 15 * 60 * 1000);
    if (attempts.size > 20000) attempts.clear();
    list.push(time);
    attempts.set(key, list);
    return list.length > max;
  }

  function portalUrl(path) {
    return `${origin}${path}`;
  }

  /** A one-time sign-in link: 20 minutes when asked for, a week when it comes with a document. */
  function issueLink(portalUserId, nextPath = '/portal/', { days = 0 } = {}) {
    const value = token();
    const expires = now() + (days ? days * 24 * 3600 * 1000 : LINK_MINUTES * 60 * 1000);
    run(db, 'DELETE FROM portal_tokens WHERE expires_at < ?', now());
    insert(db, 'portal_tokens', { token_hash: sha256(value), portal_user_id: portalUserId, next_path: nextPath, expires_at: expires, created_at: now() });
    return portalUrl(`/portal/auth?t=${value}`);
  }

  function session(req) {
    const value = cookies(req)[cookieName];
    if (!value || value.length > 100) return null;
    const row = get(db, `SELECT portal_sessions.*, portal_users.id AS user_id, portal_users.name, portal_users.email, portal_users.language, portal_users.company_id, portal_users.contact_id, portal_users.role,
      portal_users.main_contact, portal_users.named_contact, portal_users.all_tickets, portal_users.totp_enabled,
      companies.name AS company_name FROM portal_sessions JOIN portal_users ON portal_users.id = portal_sessions.portal_user_id
      JOIN companies ON companies.id = portal_users.company_id WHERE token_hash = ? AND portal_users.active = 1`, sha256(value));
    if (!row || row.expires_at <= now() || row.seen_at <= now() - SESSION_IDLE_MS) return null;
    if (now() - row.seen_at > 60000) run(db, 'UPDATE portal_sessions SET seen_at = ? WHERE token_hash = ?', now(), row.token_hash);
    return row;
  }

  function language(req, user) {
    const chosen = cookies(req).jakh_portal_lang;
    return ['en', 'ar'].includes(chosen) ? chosen : user?.language === 'ar' ? 'ar' : 'en';
  }

  const isAdmin = user => user.role === 'admin';
  const adminNames = user => all(db, "SELECT name FROM portal_users WHERE company_id = ? AND active = 1 AND role = 'admin' ORDER BY main_contact DESC, id LIMIT 3", user.company_id).map(row => row.name).join(', ');
  const onlyAdmins = (user, lang) => html`<p class="notice">${WORDS[lang].onlyAdmins(adminNames(user))}</p>`;
  const event = (user, kind, detail = null) => recordEvent(db, { companyId: user.company_id, portalUserId: user.user_id, actor: user.name, kind, detail, at: iso(ctxOf()) });

  function page(res, status, { lang, title, body, user = null, active = '' }) {
    const words = WORDS[lang];
    const nav = [['home', '/portal/', words.home], ['subscription', '/portal/subscription', words.subscription],
      ...(user && hasProject(user) ? [['project', '/portal/project', words.project]] : []), ['quotes', '/portal/quotes', words.quotes],
      ['invoices', '/portal/invoices', words.invoices], ['documents', '/portal/documents', words.documents], ['support', '/portal/support', words.support],
      ...(user && isAdmin(user) ? [['team', '/portal/team', words.team]] : [])];
    const notices = user ? announcements.current(db, new Date(now()).toISOString()) : [];
    const css = files.get('/portal/portal.css')?.etag.slice(1, 11) || '';
    const js = files.get('/portal/portal.js')?.etag.slice(1, 11) || '';
    const other = lang === 'ar' ? 'en' : 'ar';
    const text = `<!doctype html><html lang="${lang}" dir="${words.dir}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">`
      + `<meta name="robots" content="noindex, nofollow"><title>${String(html`${title}`)} · JAKH</title><link rel="icon" href="/icon.svg" type="image/svg+xml">`
      + `<link rel="stylesheet" href="/portal/portal.css?v=${css}"><script src="/portal/portal.js?v=${js}" defer></script></head><body>`
      + String(html`<a class="skip" href="#content">${words.skip}</a><header class="top"><a class="brand" href="/portal/"><span class="mark" aria-hidden="true">J</span><span>JAKH <b>${words.portal}</b></span></a>
        ${user ? html`<span class="company"><bdi>${user.company_name}</bdi></span>` : ''}
        <span class="top-links"><a class="lang" lang="${other}" href="/portal/lang/${other}?next=${encodeURIComponent(res.portalPage || '/portal/')}">${words.other}</a>
        ${user ? html`<a href="/portal/account" ${active === 'account' ? raw('aria-current="page"') : ''}>${words.account}</a>
          <form method="post" action="/portal/sign-out"><input type="hidden" name="csrf" value="${user.csrf}"><button class="link">${words.signOut}</button></form>` : ''}</span></header>
        ${user ? html`<nav class="nav" aria-label="${words.menu}">${nav.map(([key, href, text]) => html`<a href="${href}" ${key === active ? raw('aria-current="page"') : ''}>${text}</a>`)}</nav>` : ''}
        <main class="main" id="content" tabindex="-1">${notices.map(item => {
          const arabic = lang === 'ar' && item.title_ar;
          return html`<div class="announce announce-${item.level}" role="status"><strong>${arabic ? item.title_ar : item.title_en}</strong><p class="pre">${arabic ? item.body_ar : item.body_en}</p></div>`;
        })}${body}</main><footer class="foot">${businessSettings(db).legal_name}${user ? html` · ${words.footer}` : ''} · <a href="${PRIVACY_PAGE[lang]}" rel="noopener">${words.privacy}</a></footer>`)
      + '</body></html>';
    send(res, status, text, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
  }

  function redirect(res, location, headers = {}) {
    send(res, 303, '', { Location: location, 'Cache-Control': 'no-store', ...headers });
  }

  async function form(req, limit = MAX_FORM) {
    const buffer = await readBody(req, limit);
    return Object.fromEntries(new URLSearchParams(buffer.toString('utf8')));
  }

  // ---- Pieces -----------------------------------------------------------------------------

  const money = (cents, currency) => html`<span dir="ltr" class="nowrap">${docs.money(cents, currency)}</span>`;
  // The user pack (as on the website) when the saved price is one; older prices show the rate alone.
  const priceFact = (sub, words, lang) => {
    const pack = packOf(sub.users, sub.price_cents, sub.currency);
    return html`<dt>${words.price}</dt><dd>${pack ? `${packName(pack, lang)} · ` : ''}${money(sub.price_cents, sub.currency)} ${words.perUser}</dd>`;
  };
  const day = (date, lang) => docs.docDate(date, docs.WORDS[lang]);
  /** A moment as its UAE day, or as its UAE day and time. */
  const dayOf = (at, lang) => (at ? day(dubaiDate(Date.parse(at)), lang) : '');
  const clocks = Object.fromEntries(['en', 'ar'].map(lang => [lang, new Intl.DateTimeFormat(docs.WORDS[lang].locale, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23', timeZone: 'Asia/Dubai', numberingSystem: 'latn' })]));
  const moment = (at, lang) => html`<time datetime="${at}">${clocks[lang].format(new Date(at))}</time>`;
  const monthName = (month, lang) => new Intl.DateTimeFormat(docs.WORDS[lang].locale, { month: 'long', year: 'numeric', timeZone: 'UTC', numberingSystem: 'latn' }).format(new Date(`${month}-01T00:00:00Z`));
  const csrfField = user => html`<input type="hidden" name="csrf" value="${user.csrf}">`;
  const good = text => (text ? html`<p class="notice good" role="status">${text}</p>` : '');
  const bad = text => (text ? html`<p class="notice" role="alert">${text}</p>` : '');
  /** rows: [[cell, { num, label }]…]; on a phone each row becomes a card that repeats the column names. */
  const table = (columns, rows) => html`<table class="table"><thead><tr>${columns.map(([text, num]) => html`<th scope="col" ${num ? raw('class="num"') : ''}>${text}</th>`)}</tr></thead>
    <tbody>${rows.map(cells => html`<tr>${cells.map((cell, index) => html`<td data-label="${columns[index][0]}" ${columns[index][1] ? raw('class="num"') : ''}>${cell}</td>`)}</tr>`)}</tbody></table>`;
  const titleOf = (row, lang) => (lang === 'ar' && row.title_ar ? row.title_ar : row.title_en);
  const noticeBy = sub => (sub.term_end ? addDays(sub.term_end, -Number(businessSettings(db).notice_days || 30)) : null);

  const currentSubs = user => all(db, "SELECT * FROM subscriptions WHERE company_id = ? AND status IN ('onboarding', 'active', 'paused') ORDER BY id", user.company_id);
  const hasProject = user => Boolean(get(db, `SELECT subscriptions.id FROM subscriptions WHERE company_id = ? AND status != 'cancelled'
    AND (status = 'onboarding' OR EXISTS (SELECT 1 FROM milestones WHERE subscription_id = subscriptions.id))`, user.company_id));

  function signInPage(res, lang, { message = '', status = 200, next = '/portal/' } = {}) {
    const words = WORDS[lang];
    page(res, status, { lang, title: words.signInTitle, body: html`<section class="card narrow"><h1>${words.signInTitle}</h1>
      ${message ? html`<p class="notice" role="status">${message}</p>` : html`<p>${words.signInText}</p>`}
      <form method="post" action="/portal/sign-in" class="stack"><input type="hidden" name="next" value="${next}"><label>${words.email}<input type="email" name="email" required autocomplete="email" dir="ltr"></label>
        <button class="button primary">${words.sendLink}</button></form></section>` });
  }

  /** Any refusal or failure as a page in the customer's language, never as raw text. */
  function problemPage(res, lang, user, status, text, backTo = '') {
    const words = WORDS[lang];
    page(res, status, { lang, user, title: words.errorTitle, body: html`<section class="card narrow"><h1>${words.errorTitle}</h1><p>${text}</p>
      <p><a class="button" href="${backTo || '/portal/'}">${backTo ? words.back : words.home}</a></p></section>` });
  }

  function notFound(res, lang, user) {
    const words = WORDS[lang];
    page(res, 404, { lang, user, title: words.notFoundTitle, body: html`<section class="card narrow"><h1>${words.notFoundTitle}</h1><p>${words.notFoundText}</p><p><a class="button" href="/portal/">${words.home}</a></p></section>` });
  }

  function companyQuotes(user) {
    return all(db, "SELECT * FROM quotes WHERE company_id = ? AND status IN ('sent', 'accepted', 'declined') ORDER BY issue_date DESC, id DESC", user.company_id)
      .map(quote => ({ ...quote, totals: quoteTotals(quote, all(db, 'SELECT * FROM quote_lines WHERE quote_id = ? ORDER BY position, id', quote.id)),
        expired: quote.status === 'sent' && quote.valid_until && quote.valid_until < today(ctxOf()) }));
  }

  function companyInvoices(user) {
    const ctx = ctxOf();
    return all(db, "SELECT * FROM invoices WHERE company_id = ? AND status != 'draft' ORDER BY issue_date DESC, id DESC", user.company_id).map(invoice => {
      const { paid_cents: paid, credited_cents: credited } = invoice.kind === 'invoice' ? billing.settled(ctx, invoice.id) : { paid_cents: 0, credited_cents: 0 };
      return { ...invoice, balance_cents: invoice.kind === 'invoice' ? Math.max(0, invoice.amount_cents - paid - credited) : 0, credited: paid === 0 && credited > 0,
        overdue: invoice.kind === 'invoice' && invoice.status === 'sent' && invoice.due_date && invoice.due_date < today(ctx) };
    });
  }

  function invoiceStatus(invoice, words) {
    if (invoice.kind === 'credit_note') return '';
    if (invoice.kind === 'proforma') return invoice.status === 'converted' ? words.statuses.converted : invoice.status === 'sent' ? words.toPay : '';
    if (invoice.status === 'void') return words.credited;
    if (invoice.status === 'paid') return invoice.credited ? words.credited : words.statuses.paid;
    return invoice.overdue ? html`<span class="tag red">${words.overdue}</span>` : words.unpaid;
  }

  /** The balance as on the statement, one line per currency: amounts in two currencies are never added. */
  function balanceFacts(user, words) {
    const balances = billing.accountBalances(ctxOf(), user.company_id).filter(row => row.balance_cents || row.held_cents);
    const shown = balances.length ? balances : [{ currency: currentSubs(user)[0]?.currency || businessSettings(db).default_currency, balance_cents: 0, held_cents: 0 }];
    return html`<dl class="facts">${shown.map(row => html`<dt>${row.balance_cents < 0 ? words.credit : words.balance}</dt><dd>${money(Math.abs(row.balance_cents), row.currency)}</dd>`)}</dl>
      ${shown.filter(row => row.held_cents > 0).map(row => html`<p class="muted small">${words.onAccount(docs.money(row.held_cents, row.currency))}</p>`)}`;
  }

  // ---- Overview ------------------------------------------------------------------------------

  function home(res, user, lang) {
    const words = WORDS[lang];
    const subs = currentSubs(user);
    const invoices = companyInvoices(user);
    const due = invoice => html` <span class="muted small">${money(invoice.balance_cents || invoice.amount_cents, invoice.currency)}${invoice.due_date && !invoice.overdue ? html` · ${words.dueOn(day(invoice.due_date, lang))}` : ''}</span>
      ${invoice.overdue ? html` <span class="tag red">${words.overdueTag}</span>` : ''}`;
    const open = invoices.filter(invoice => invoice.kind === 'invoice' && invoice.status === 'sent').sort((a, b) => String(a.due_date || '9').localeCompare(String(b.due_date || '9')));
    const waiting = [
      ...open.filter(invoice => invoice.overdue).map(invoice => [words.payInvoice(invoice.number), `/portal/invoices/${invoice.id}`, due(invoice)]),
      ...subs.flatMap(sub => service.milestones(ctxOf(), sub.id)).filter(item => item.status === 'ready').map(item => [words.milestoneToAccept(titleOf(item, lang)), '/portal/project', html` <span class="muted small">${words.answerBy(day(item.answer_by, lang))}</span>`]),
      ...companyQuotes(user).filter(quote => quote.status === 'sent' && !quote.expired).map(quote => [words.acceptQuote(quote.number), `/portal/quotes/${quote.id}`, '']),
      ...open.filter(invoice => !invoice.overdue).map(invoice => [words.payInvoice(invoice.number), `/portal/invoices/${invoice.id}`, due(invoice)]),
      ...invoices.filter(invoice => invoice.kind === 'proforma' && invoice.status === 'sent').map(invoice => [words.payProforma(invoice.number), `/portal/invoices/${invoice.id}`, due(invoice)]),
      ...tickets.listTickets(ctxOf(), { status: 'waiting', companyId: user.company_id }).map(ticket => [`${ticketSubject(ticket, words)} (${ticket.number})`, `/portal/support/${ticket.id}`, html` <span class="muted small">${words.ticketStatuses.waiting}</span>`]),
    ];
    page(res, 200, { lang, user, active: 'home', title: words.home, body: html`<h1>${words.welcome(user.name.split(' ')[0])}</h1>
      ${stateNotices(user, lang)}
      <div class="grid"><section class="card"><h2>${words.toDo}</h2>${waiting.length ? html`<ul class="list">${waiting.map(([text, href, extra]) => html`<li><a href="${href}"><bdi>${text}</bdi></a>${extra}</li>`)}</ul>` : html`<p class="muted">${words.nothing}</p>`}
        ${balanceFacts(user, words)}</section>
      ${subs.map(sub => html`<section class="card"><h2>${words.yourSystem}</h2>
        ${sub.system_address ? html`<p><a class="button primary" href="https://${sub.system_address}" rel="noopener">${sub.system_address}</a></p>` : ''}
        <dl class="facts"><dt>${words.users}</dt><dd>${sub.users}</dd>${usageFact(sub, words, lang)}${priceFact(sub, words, lang)}<dt>${words.perMonth}</dt><dd>${money(monthlyCents(sub.users, sub.price_cents), sub.currency)}</dd>
          <dt>${words.status}</dt><dd>${words.subStatuses[sub.status]}</dd>
          <dt>${words.implementation}</dt><dd>${hasProject(user) ? html`<a href="/portal/project">${words.stages[sub.implementation_stage]}</a>` : words.stages[sub.implementation_stage]}</dd>
          ${sub.go_live_target && sub.implementation_stage !== 'complete' ? html`<dt>${words.goLive}</dt><dd>${day(sub.go_live_target, lang)}</dd>` : ''}
          ${sub.term_end ? html`<dt>${words.renews}</dt><dd>${day(sub.term_end, lang)}</dd>` : ''}</dl></section>`)}</div>` });
  }

  const usageFact = (sub, words, lang) => {
    const last = get(db, 'SELECT date, active_users FROM usage_records WHERE subscription_id = ? ORDER BY date DESC, id DESC LIMIT 1', sub.id);
    return last ? html`<dt>${words.usersInUse}</dt><dd>${words.usersInUseText(last.active_users, sub.users, day(last.date, lang))}</dd>` : '';
  };

  /** Paused, leaving or ended: what it means and what happens with the data. */
  function stateNotices(user, lang) {
    const words = WORDS[lang];
    const subs = currentSubs(user);
    const days = Number(businessSettings(db).export_days) || 30;
    const ended = subs.length ? null : get(db, "SELECT * FROM subscriptions WHERE company_id = ? AND status = 'cancelled' ORDER BY ended_at DESC, id DESC LIMIT 1", user.company_id);
    const handed = ended && get(db, "SELECT id FROM subscription_tasks WHERE subscription_id = ? AND phase = 'offboarding' AND key = 'handover_confirmed' AND done_at IS NOT NULL", ended.id);
    return html`${subs.filter(sub => sub.status === 'paused').map(() => html`<section class="card state"><h2>${words.pausedTitle}</h2><p>${words.pausedText}</p></section>`)}
      ${subs.filter(sub => sub.non_renewal_at).map(sub => html`<section class="card state"><h2>${words.noticeTitle}</h2><p>${words.noticeGiven(dayOf(sub.non_renewal_at, lang), sub.notice_by)}
        ${sub.term_end && dubaiDate(Date.parse(sub.non_renewal_at)) <= noticeBy(sub) ? words.noticeEnds(day(sub.term_end, lang)) : sub.term_end ? words.noticeLate(day(noticeBy(sub), lang)) : ''} ${words.noticeUndo}</p>
        ${leavingList(words, days)}</section>`)}
      ${ended ? html`<section class="card state"><h2>${words.endedTitle}</h2><p>${ended.ended_at ? words.endedText(dayOf(ended.ended_at, lang)) : ''} ${handed ? words.backupDone : words.backupWaiting(days)} ${words.endedKeep}</p></section>` : ''}`;
  }
  const leavingList = (words, days) => html`<h3>${words.whatHappens}</h3><ol class="list">${words.leaving(days).map(text => html`<li>${text}</li>`)}</ol>`;

  // ---- Quotations --------------------------------------------------------------------------------

  function quoteList(res, user, lang) {
    const words = WORDS[lang];
    const quotes = companyQuotes(user);
    page(res, 200, { lang, user, active: 'quotes', title: words.quotes, body: html`<h1>${words.quotes}</h1>${quotes.length ? table([[words.number], [words.date], [words.validUntil], [words.total, 1], [words.status]],
      quotes.map(quote => [html`<a href="/portal/quotes/${quote.id}" dir="ltr">${quote.number}</a>`, day(quote.issue_date, lang), day(quote.valid_until, lang), money(quote.totals.total_cents, quote.currency),
        quote.expired ? words.expired.split('.')[0] : words.statuses[quote.status]])) : html`<p class="muted">${words.emptyQuotes}</p>`}` });
  }

  function documentBlock(type, id, words) {
    return html`<div class="doc-actions">${renderPdf ? html`<a class="button" href="/portal/documents/${type}/${id}/pdf" target="_blank" rel="noopener">${words.download}</a>` : ''}
      <button type="button" class="button" data-print>${words.print}</button></div><div class="doc"><iframe src="/portal/documents/${type}/${id}" title="${words.documents}"></iframe></div>`;
  }

  /** An admin signs for the company, and so does the person the quotation is addressed to. */
  const maySign = (user, quote) => isAdmin(user) || Boolean(quote.contact_id && quote.contact_id === user.contact_id);
  const publishedAgreement = version => (version ? get(db, "SELECT * FROM legal_documents WHERE key = 'subscription_agreement' AND status = 'published' AND version = ?", version) : null);

  function quotePage(res, user, lang, id, { done = '', failed = null, status = 200 } = {}) {
    const words = WORDS[lang];
    const quote = companyQuotes(user).find(item => item.id === id);
    if (!quote) return notFound(res, lang, user);
    const agreement = publishedAgreement(quote.agreement_version);
    const canAnswer = quote.status === 'sent' && !quote.expired;
    const kept = failed?.values || {};
    page(res, status, { lang, user, active: 'quotes', title: quote.number, body: html`<h1 dir="ltr">${quote.number}</h1>
      ${done === 'accepted' ? good(html`${words.accepted} ${mailer ? words.signedCopy : ''}`) : done === 'declined' ? html`<p class="notice" role="status">${words.declined}</p>` : ''}
      ${failed ? bad(`${words.notAccepted} ${failed.message}`) : ''}
      ${quote.expired ? html`<p class="notice">${words.expired}</p>` : ''}
      ${documentBlock('quote', quote.id, words)}
      ${canAnswer && !maySign(user, quote) ? onlyAdmins(user, lang) : ''}
      ${canAnswer && maySign(user, quote) ? html`<div class="grid"><form class="card stack" method="post" action="/portal/quotes/${quote.id}/accept">${csrfField(user)}
          <h2>${words.accept}</h2>
          <label>${words.fullName}<input name="name" required minlength="2" maxlength="100" autocomplete="name" value="${kept.name ?? user.name}"></label>
          <label>${words.jobTitle}<input name="title" maxlength="100" autocomplete="organization-title" value="${kept.title || ''}"></label>
          <div class="sign"><span>${words.signHere}</span><canvas data-signature width="560" height="160" aria-label="${words.signHere}"></canvas><input type="hidden" name="signature"><button type="button" class="link" data-clear>${words.clear}</button></div>
          <label class="check"><input type="checkbox" name="agree" value="yes" required> <span>${words.acceptText(user.company_name, agreement?.version)}</span></label>
          ${agreement ? html`<p><a href="/portal/documents/agreement/${agreement.id}" target="_blank" rel="noopener">${words.agreement}</a></p>` : ''}
          <button class="button primary">${words.acceptButton}</button></form>
        <form class="card stack" method="post" action="/portal/quotes/${quote.id}/decline">${csrfField(user)}<h2>${words.decline}</h2>
          <label>${words.declineReason}<textarea name="reason" rows="4" maxlength="2000"></textarea></label><button class="button">${words.declineButton}</button></form></div>` : ''}` });
  }

  // ---- Invoices and receipts ------------------------------------------------------------------------

  const like = text => String(text || '').trim().slice(0, 80).toLowerCase();
  function filterBar(action, words, { q, status }) {
    return html`<form class="filters" method="get" action="${action}" role="search"><label><span class="sr">${words.searchLabel}</span><input type="search" name="q" value="${q}" maxlength="80" placeholder="${words.searchLabel}"></label>
      <label><span class="sr">${words.filterStatus}</span><select name="status"><option value="">${words.all}</option><option value="open" ${status === 'open' ? raw('selected') : ''}>${words.openOnly}</option></select></label>
      <button class="button">${words.search}</button>${q || status ? html`<a href="${action}">${words.clearSearch}</a>` : ''}</form>`;
  }

  function invoiceList(res, user, lang, params) {
    const words = WORDS[lang];
    const invoices = companyInvoices(user);
    const receipts = all(db, 'SELECT * FROM payments WHERE company_id = ? ORDER BY date DESC, id DESC', user.company_id);
    const q = like(params.get('q'));
    const status = params.get('status') === 'open' ? 'open' : '';
    const shown = invoices.filter(invoice => (!q || `${invoice.number} ${invoice.description || ''}`.toLowerCase().includes(q)) && (!status || (invoice.status === 'sent' && invoice.kind !== 'credit_note')));
    page(res, 200, { lang, user, active: 'invoices', title: words.invoices, body: html`<h1>${words.invoices}</h1>
      ${invoices.length ? html`<section class="card">${balanceFacts(user, words)}</section>${invoices.length > 5 || q || status ? filterBar('/portal/invoices', words, { q, status }) : ''}
        ${shown.length ? table([[words.number], [words.type], [words.date], [words.due], [words.total, 1], [words.invoiceBalance, 1], [words.status]], shown.map(invoice => [
          html`<a href="/portal/invoices/${invoice.id}" dir="ltr">${invoice.number}</a>`, words.kinds[invoice.kind], day(invoice.issue_date, lang), invoice.kind !== 'credit_note' ? day(invoice.due_date, lang) : '',
          money(invoice.amount_cents, invoice.currency), invoice.kind === 'invoice' ? money(invoice.balance_cents, invoice.currency) : '', invoiceStatus(invoice, words)])) : html`<p class="muted">${words.noMatch}</p>`}` : html`<p class="muted">${words.emptyInvoices}</p>`}
      ${receipts.length ? html`<h2>${words.receipts}</h2>${table([[words.number], [words.date], [words.total, 1]], receipts.map(receipt => [
        html`<a href="/portal/payments/${receipt.id}" dir="ltr">${receipt.number}</a>`, day(receipt.date, lang), money(receipt.amount_cents, receipt.currency)]))}` : ''}` });
  }

  function invoicePage(res, user, lang, id, paid = false) {
    const words = WORDS[lang];
    const invoice = companyInvoices(user).find(item => item.id === id);
    if (!invoice) return notFound(res, lang, user);
    const settings = businessSettings(db);
    const open = invoice.kind !== 'credit_note' && invoice.status === 'sent';
    const card = stripe && invoice.kind === 'invoice' && open && invoice.balance_cents > 0;
    const held = invoice.kind === 'invoice' && open ? billing.accountBalances(ctxOf(), user.company_id).find(row => row.currency === invoice.currency)?.held_cents || 0 : 0;
    page(res, 200, { lang, user, active: 'invoices', title: invoice.number, body: html`<h1 dir="ltr">${invoice.number}</h1>
      <p class="muted">${words.kinds[invoice.kind]}${invoiceStatus(invoice, words) ? html` · ${invoiceStatus(invoice, words)}` : ''}${open && invoice.due_date ? html` · ${words.dueOn(day(invoice.due_date, lang))}` : ''}</p>
      ${paid ? good(words.paid) : ''}
      ${held > 0 ? html`<p class="notice">${words.onAccount(docs.money(held, invoice.currency))}</p>` : ''}
      ${card && !paid ? html`<section class="card"><h2>${words.payCard}</h2><p>${words.payCardText(docs.money(invoice.balance_cents, invoice.currency))}</p>
        <p><a class="button primary" href="/portal/invoices/${invoice.id}/pay">${words.payCard}</a></p></section>` : ''}
      ${open && settings.bank_iban ? html`<section class="card"><h2>${card ? words.orTransfer : words.bankTitle}</h2>
        <dl class="facts">${[['bank', settings.bank_name], ['account', settings.bank_account_name], ['iban', settings.bank_iban], ['swift', settings.bank_swift]].filter(([, value]) => value)
          .map(([term, value]) => html`<dt>${words.bankLabels[term]}</dt><dd dir="ltr">${value}</dd>`)}</dl><p class="muted">${words.reference}</p></section>`
        : open && !card ? html`<section class="card"><h2>${words.bankTitle}</h2><p>${words.noBank}</p></section>` : ''}
      ${documentBlock('invoice', invoice.id, words)}` });
  }

  function receiptPage(res, user, lang, id) {
    const words = WORDS[lang];
    const payment = get(db, 'SELECT * FROM payments WHERE id = ? AND company_id = ?', id, user.company_id);
    if (!payment) return notFound(res, lang, user);
    page(res, 200, { lang, user, active: 'invoices', title: payment.number, body: html`<h1 dir="ltr">${payment.number}</h1>${documentBlock('receipt', payment.id, words)}` });
  }

  // ---- Documents -----------------------------------------------------------------------------------

  function documentsPage(res, user, lang) {
    const words = WORDS[lang];
    const ctx = ctxOf();
    const orders = companyQuotes(user).filter(quote => quote.status === 'accepted');
    // Only an agreement this customer's orders refer to (or, before the first order, the one new orders will).
    const versions = [...new Set(orders.map(quote => quote.agreement_version).filter(Boolean))].map(publishedAgreement).filter(Boolean);
    const agreements = versions.length || orders.length ? versions : [store.orderAgreement(ctx)].filter(Boolean);
    const shared = service.customerDocuments(ctx, user.company_id);
    const notes = all(db, 'SELECT service_notes.id, service_notes.month FROM service_notes JOIN subscriptions ON subscriptions.id = service_notes.subscription_id WHERE subscriptions.company_id = ? ORDER BY service_notes.month DESC', user.company_id);
    const guides = service.guides(ctx);
    page(res, 200, { lang, user, active: 'documents', title: words.documents, body: html`<h1>${words.documents}</h1><div class="grid">
      <section class="card"><h2>${words.contract}</h2>${shared.length || agreements.length ? html`<ul class="list">${shared.map(item => html`<li><a href="/portal/shared/${item.id}"><bdi>${item.title}</bdi></a> <span class="muted small">${words.documentKinds[item.kind]} · ${dayOf(item.created_at, lang)}</span></li>`)}
        ${agreements.map(item => html`<li><a href="/portal/documents/agreement/${item.id}" target="_blank" rel="noopener">${words.agreement}, ${item.version}</a></li>`)}</ul>` : html`<p class="muted">${words.emptyDocuments}</p>`}</section>
      <section class="card"><h2>${words.orders}</h2>${orders.length ? html`<ul class="list">${orders.map(quote => html`<li><a href="/portal/quotes/${quote.id}" dir="ltr">${quote.number}</a> · ${dayOf(quote.decided_at, lang)}${quote.accepted_name ? html` · <bdi>${quote.accepted_name}</bdi>` : ''}</li>`)}</ul>` : html`<p class="muted">${words.none}</p>`}</section>
      <section class="card"><h2>${words.statement}</h2><p class="muted">${words.statementText}</p><p><a class="button" href="/portal/statement">${words.open}</a></p></section>
      ${notes.length ? html`<section class="card"><h2>${words.serviceNotes}</h2><ul class="list">${notes.map(note => html`<li><a href="/portal/service-notes/${note.id}">${monthName(note.month, lang)}</a></li>`)}</ul></section>` : ''}
      ${guides.length ? html`<section class="card"><h2>${words.guides}</h2><ul class="list">${guides.map(item => html`<li><a href="${item.url}" target="_blank" rel="noopener">${titleOf(item, lang)}</a></li>`)}</ul></section>` : ''}</div>
      <p class="muted small">${words.issuedIn}</p>` });
  }

  function statementPage(res, user, lang) {
    const words = WORDS[lang];
    page(res, 200, { lang, user, active: 'documents', title: words.statement, body: html`<p><a href="/portal/documents">${words.documents}</a></p><h1>${words.statement}</h1>${documentBlock('statement', user.company_id, words)}` });
  }

  function serviceNotePage(res, user, lang, id) {
    const words = WORDS[lang];
    const note = get(db, 'SELECT service_notes.* FROM service_notes JOIN subscriptions ON subscriptions.id = service_notes.subscription_id WHERE service_notes.id = ? AND subscriptions.company_id = ?', id, user.company_id);
    if (!note) return notFound(res, lang, user);
    const facts = service.noteFacts(ctxOf(), note);
    const rows = [...['availability', 'backups', 'restore_test', 'storage', 'hosting_cost'].map(key => [words.noteRows[key], note[key]]),
      [words.noteRows.hours, facts.hours ? words.noteHours(service.hoursText(facts.hours.used), service.hoursText(facts.hours.left)) : null], [words.noteRows.requests, words.noteRequests(facts.requests.opened, facts.requests.resolved)]];
    const title = words.serviceNote(monthName(note.month, lang));
    page(res, 200, { lang, user, active: 'documents', title, body: html`<p><a href="/portal/documents">${words.documents}</a></p><h1>${title}</h1>
      <section class="card"><dl class="facts">${rows.filter(([, value]) => value).map(([term, value]) => html`<dt>${term}</dt><dd><bdi>${value}</bdi></dd>`)}</dl>
      ${note.note ? html`<h2 class="gap">${words.noteRows.note}</h2><div class="pre" dir="auto">${note.note}</div>` : ''}</section>` });
  }

  // ---- Subscription ------------------------------------------------------------------------------------

  function subscriptionPage(res, user, lang, { done = '', failed = null, status = 200 } = {}) {
    const words = WORDS[lang];
    const subs = currentSubs(user);
    const admin = isAdmin(user);
    page(res, status, { lang, user, active: 'subscription', title: words.subscription, body: html`<h1>${words.subscription}</h1>
      ${done ? good(words.requestSent) : ''}${failed ? bad(`${words.requestFailed} ${failed.message}`) : ''}
      ${stateNotices(user, lang)}
      ${subs.length ? subs.map(sub => {
        const by = noticeBy(sub);
        const ahead = sub.next_price_cents !== null && sub.term_end ? docs.money(sub.next_price_cents, sub.currency) : '';
        const hours = service.maintenance(ctxOf(), sub);
        const kept = kind => (failed?.sub === sub.id && failed.values.kind === kind ? failed.values : {});
        return html`<section class="card"><dl class="facts"><dt>${words.status}</dt><dd>${words.subStatuses[sub.status]}</dd><dt>${words.users}</dt><dd>${sub.users}</dd>${usageFact(sub, words, lang)}
        ${priceFact(sub, words, lang)}<dt>${words.perMonth}</dt><dd>${money(monthlyCents(sub.users, sub.price_cents), sub.currency)}</dd>
        <dt>${words.billing}</dt><dd>${words.cycles[sub.billing_cycle]}</dd>
        ${sub.term_end ? html`<dt>${words.renews}</dt><dd>${day(sub.term_end, lang)}</dd>` : ''}</dl>
        ${sub.term_end && !sub.non_renewal_at ? html`<p>${sub.auto_renew ? words.renewsOn(day(sub.term_end, lang), ahead) : words.noRenewal(day(sub.term_end, lang))}
          ${sub.auto_renew ? (today(ctxOf()) <= by ? words.tellUsBy(day(by, lang)) : words.tellUsPassed(day(by, lang))) : ''}</p>` : ''}</section>
      ${hours ? html`<section class="card"><h2>${words.amcTitle}</h2><p>${words.amcText(service.hoursText(hours.used), service.hoursText(hours.total), service.hoursText(hours.left))}
          <span class="muted">${words.amcPeriod(day(hours.from, lang), day(hours.to, lang))}</span></p>
        ${hours.entries.length ? table([[words.date], [words.work], [words.hours, 1]], hours.entries.map(row => [day(row.date, lang), html`<bdi>${row.description}</bdi>`, service.hoursText(row.minutes)])) : html`<p class="muted">${words.noHours}</p>`}</section>` : ''}
      <h2>${words.changeTitle}</h2>${admin ? html`<div class="grid">
        <form class="card stack" method="post" action="/portal/subscription/${sub.id}/request">${csrfField(user)}<input type="hidden" name="kind" value="add_users"><h3>${words.addTitle}</h3>
          <label>${words.howMany}<input type="number" name="users" required min="${sub.users + 1}" max="100000" inputmode="numeric" value="${kept('add_users').users || ''}"></label>
          <label>${words.fromDate}<input type="date" name="from" value="${kept('add_users').from || ''}"></label>
          <label>${words.reason}<textarea name="message" rows="3" maxlength="2000">${kept('add_users').message || ''}</textarea></label>
          <button class="button primary">${words.send}</button></form>
        ${sub.users > 1 ? html`<form class="card stack" method="post" action="/portal/subscription/${sub.id}/request">${csrfField(user)}<input type="hidden" name="kind" value="reduce_users"><h3>${words.reduceTitle}</h3>
          ${by && today(ctxOf()) <= by ? html`<p class="muted small">${words.reduceBy(day(by, lang))}</p>` : ''}
          <label>${words.howMany}<input type="number" name="users" required min="1" max="${sub.users - 1}" inputmode="numeric" value="${kept('reduce_users').users || ''}"></label>
          <label>${words.reason}<textarea name="message" rows="3" maxlength="2000">${kept('reduce_users').message || ''}</textarea></label>
          <button class="button">${words.send}</button></form>` : ''}
        ${sub.non_renewal_at ? '' : html`<section class="card stack"><h3>${words.noticeTitle}</h3><p class="muted">${words.noticeText(sub.term_end ? day(sub.term_end, lang) : '')}</p>
          <p><a class="button" href="/portal/subscription/${sub.id}/notice">${words.noticeOpen}</a></p></section>`}</div>` : onlyAdmins(user, lang)}`;
      }) : html`<p class="muted">${words.none}</p>`}` });
  }

  /** The step between the button and the notice: what it means, then one tick. */
  function noticePage(res, user, lang, id, { failed = '', values = {}, status = 200 } = {}) {
    const words = WORDS[lang];
    const sub = currentSubs(user).find(item => item.id === id);
    if (!sub) return notFound(res, lang, user);
    if (sub.non_renewal_at) return redirect(res, '/portal/subscription');
    const by = noticeBy(sub);
    page(res, status, { lang, user, active: 'subscription', title: words.nonRenewal, body: html`<h1>${words.nonRenewal}</h1>${failed ? bad(failed) : ''}
      ${isAdmin(user) ? html`<form class="card stack" method="post" action="/portal/subscription/${sub.id}/notice">${csrfField(user)}
        <p>${by && today(ctxOf()) > by ? words.noticeLate(day(by, lang)) : words.noticeText(sub.term_end ? day(sub.term_end, lang) : '')}</p>
        ${leavingList(words, Number(businessSettings(db).export_days) || 30)}
        <label>${words.reason}<textarea name="message" rows="3" maxlength="2000">${values.message || ''}</textarea></label>
        <label class="check"><input type="checkbox" name="confirm" value="yes" required> <span>${words.noticeConfirm(user.company_name)}</span></label>
        <div class="row"><button class="button danger">${words.noticeSend}</button><a class="button" href="/portal/subscription">${words.back}</a></div></form>` : onlyAdmins(user, lang)}` });
  }

  // ---- Project ------------------------------------------------------------------------------------------

  function projectPage(res, user, lang, { done = '', failed = null, status = 200 } = {}) {
    const words = WORDS[lang];
    const subs = currentSubs(user);
    const stages = Object.keys(words.stages);
    page(res, status, { lang, user, active: 'project', title: words.project, body: html`<h1>${words.project}</h1>
      ${done === 'accepted' ? good(words.milestoneAccepted) : done === 'open' ? good(words.milestoneOpen) : ''}${failed ? bad(failed.message) : ''}
      ${subs.length ? subs.map(sub => {
        const items = service.milestones(ctxOf(), sub.id);
        return html`<section class="card"><dl class="facts"><dt>${words.implementation}</dt><dd>${words.stages[sub.implementation_stage]}</dd>
          ${sub.go_live_target ? html`<dt>${words.goLive}</dt><dd>${day(sub.go_live_target, lang)}</dd>` : ''}</dl>
          <ol class="steps">${stages.map((key, index) => html`<li class="${index < stages.indexOf(sub.implementation_stage) || sub.implementation_stage === 'complete' ? 'past' : ''}" ${key === sub.implementation_stage ? raw('aria-current="step"') : ''}>${words.stages[key]}</li>`)}</ol></section>
        ${items.filter(item => item.status === 'ready').map(item => html`<section class="card state"><h2>${words.acceptMilestone(titleOf(item, lang))}</h2><p>${words.answerBy(day(item.answer_by, lang))}</p>
          ${isAdmin(user) ? html`<div class="grid"><form class="stack" method="post" action="/portal/project/${item.id}">${csrfField(user)}<input type="hidden" name="answer" value="accept">
            <label class="check"><input type="checkbox" name="agree" value="yes" required> <span>${words.acceptMilestoneText(titleOf(item, lang), user.company_name)}</span></label>
            <button class="button primary">${words.acceptMilestoneButton}</button></form>
          <form class="stack" method="post" action="/portal/project/${item.id}">${csrfField(user)}<input type="hidden" name="answer" value="open">
            <label>${words.notYet}<textarea name="points" rows="4" required maxlength="5000">${failed?.id === item.id ? failed.points || '' : ''}</textarea></label><p class="muted small">${words.notYetText}</p>
            <button class="button">${words.notYetButton}</button></form></div>` : onlyAdmins(user, lang)}</section>`)}
        <section class="card"><h2>${words.milestones}</h2>${items.length ? table([[words.milestone], [words.planned], [words.status]], items.map(item => [html`<bdi>${titleOf(item, lang)}</bdi>`, day(item.due_date, lang),
          item.status === 'accepted' ? words.acceptedOn(dayOf(item.accepted_at, lang), item.accepted_by) : words.milestoneStatuses[item.status]])) : html`<p class="muted">${words.noMilestones}</p>`}</section>`;
      }) : html`<p class="muted">${words.none}</p>`}` });
  }

  // ---- Support --------------------------------------------------------------------------------------------

  /** The reason a customer's message was refused, in their language. */
  const refusal = (lang, error) => (lang === 'en' && error instanceof HttpError && error.status === 400 ? `${WORDS.en.notSent} ${error.message}` : WORDS[lang].notSent);
  const requestOf = ticket => (typeof ticket.request === 'string' ? JSON.parse(ticket.request) : ticket.request);
  /** A structured request (more users, notice) in the reader's language; anything else as it was written. */
  const ticketSubject = (ticket, words) => {
    const request = requestOf(ticket);
    return request?.kind && words.requestKinds[request.kind] ? `${words.requestKinds[request.kind]}${request.users ? `: ${request.users}` : ''}` : ticket.subject;
  };
  const requestBody = (request, words, lang) => [`${words.requestKinds[request.kind]}.`, request.users ? words.requestUsers(request.users, request.current_users) : '', request.from ? words.requestFrom(day(request.from, lang)) : '', request.message || '']
    .filter(Boolean).join('\n');
  const STATUS_KEYS = Object.fromEntries(Object.entries(tickets.TICKET_STATUSES).map(([key, text]) => [`Status: ${text}.`, key]));
  const supportContacts = user => all(db, 'SELECT id, name FROM portal_users WHERE company_id = ? AND active = 1 AND named_contact = 1 ORDER BY main_contact DESC, id', user.company_id);
  const mayAsk = user => Boolean(user.named_contact) || !supportContacts(user).length;

  function helpCard(words, lang) {
    const settings = businessSettings(db);
    const hours = settings[`support_hours_${lang}`];
    const times = settings[`support_times_${lang}`];
    const guides = service.guides(ctxOf());
    if (!hours && !times && !settings.support_phone && !guides.length) return '';
    return html`<section class="card"><h2>${words.reachTitle}</h2>${hours ? html`<h3>${words.hoursTitle}</h3><p class="pre">${hours}</p>` : ''}
      ${settings.support_phone ? html`<p><strong><a href="tel:${settings.support_phone.replace(/[^+0-9]/g, '')}">${words.urgentCall(settings.support_phone)}</a></strong></p>` : ''}
      ${times ? html`<h3>${words.answerTimes}</h3><p class="pre">${times}</p>` : ''}
      ${guides.length ? html`<h3>${words.guides}</h3><ul class="list">${guides.map(item => html`<li><a href="${item.url}" target="_blank" rel="noopener">${titleOf(item, lang)}</a></li>`)}</ul>` : ''}</section>`;
  }

  const attachField = words => html`<label>${words.attach}<input type="file" data-files multiple accept="${attachments.ACCEPT}" data-many="${words.attachErrors.many}" data-large="${words.attachErrors.large}" data-read="${words.attachErrors.read}" data-wait="${words.attachErrors.wait}">
    <input type="hidden" name="files_json"><span class="file-note" role="alert" hidden></span></label><noscript><p class="muted small">${words.needScript}</p></noscript>`;
  const selected = (value, key) => (value === key ? raw('selected') : '');

  function supportPage(res, user, lang, { done = '', failed = null, params = new URLSearchParams() } = {}) {
    const words = WORDS[lang];
    const list = tickets.listTickets(ctxOf(), { status: 'all', companyId: user.company_id });
    const q = like(params.get('q'));
    const status = params.get('status') === 'open' ? 'open' : '';
    const shown = list.filter(ticket => (!q || `${ticket.number} ${ticket.subject} ${ticketSubject(ticket, words)}`.toLowerCase().includes(q)) && (!status || tickets.OPEN_TICKET_STATUSES.includes(ticket.status)));
    const categories = lang === 'ar' ? AR_CATEGORIES : tickets.TICKET_CATEGORIES;
    const priorities = lang === 'ar' ? AR_PRIORITIES : tickets.TICKET_PRIORITIES;
    const kept = failed?.values || {};
    page(res, failed ? 400 : 200, { lang, user, active: 'support', title: words.support, body: html`<h1>${words.support}</h1>
      ${done ? good(words.ticketSent) : ''}
      ${failed ? bad(failed.message) : ''}
      <div class="grid">${mayAsk(user) ? html`<form class="card stack" method="post" action="/portal/support">${csrfField(user)}<h2>${words.newTicket}</h2>
        <label>${words.subject}<input name="subject" required maxlength="160" value="${kept.subject || ''}"></label>
        <label>${words.topic}<select name="category">${Object.entries(categories).filter(([key]) => key !== 'subscription').map(([key, text]) => html`<option value="${key}" ${selected(kept.category, key)}>${text}</option>`)}</select></label>
        <label>${words.priority}<select name="priority">${Object.entries(priorities).map(([key, text]) => html`<option value="${key}" ${selected(kept.priority, key)}>${text}</option>`)}</select></label>
        <label>${words.message}<textarea name="body" rows="6" required maxlength="10000">${kept.body || ''}</textarea></label>
        ${attachField(words)}
        <button class="button primary">${words.send}</button></form>` : html`<section class="card"><h2>${words.newTicket}</h2><p>${words.namedOnly(supportContacts(user).map(person => person.name).join(', '))}</p></section>`}
      <div><section class="card"><h2>${words.support}</h2>${list.length > 5 || q || status ? filterBar('/portal/support', words, { q, status }) : ''}${shown.length ? html`<ul class="list">${shown.map(ticket => html`<li><a href="/portal/support/${ticket.id}"><bdi>${ticketSubject(ticket, words)}</bdi></a>
        <span class="muted small"> · <span dir="ltr">${ticket.number}</span> · ${words.ticketStatuses[ticket.status]}</span></li>`)}</ul>` : html`<p class="muted">${list.length ? words.noMatch : words.emptyTickets}</p>`}</section>
      ${helpCard(words, lang)}</div></div>` });
  }

  function ticketPage(res, user, lang, id, failed = null) {
    const words = WORDS[lang];
    let data;
    try {
      data = tickets.getTicket(ctxOf(), id, { companyId: user.company_id, internal: false });
    } catch {
      return notFound(res, lang, user);
    }
    const { ticket, messages } = data;
    const subject = ticketSubject(ticket, words);
    const text = (message, index) => (message.author === 'system' && STATUS_KEYS[message.body] ? words.statusLine(words.ticketStatuses[STATUS_KEYS[message.body]])
      : index === 0 && ticket.request?.kind && words.requestKinds[ticket.request.kind] && Object.hasOwn(ticket.request, 'message') ? requestBody(ticket.request, words, lang) : message.body);
    page(res, failed ? 400 : 200, { lang, user, active: 'support', title: subject, body: html`<p><a href="/portal/support">${words.support}</a></p><h1><bdi>${subject}</bdi></h1>
      ${failed ? bad(failed.message) : ''}
      <p class="muted"><span dir="ltr">${ticket.number}</span> · ${words.ticketStatuses[ticket.status]} · ${words.timeNote}</p>
      <ol class="thread">${messages.map((message, index) => html`<li class="msg ${message.author}"><p class="who"><span>${message.author === 'customer' ? message.customer_name || words.you : message.author === 'staff' ? `${message.staff_name || ''} · ${words.jakh}` : ''}</span>
        ${moment(message.created_at, lang)}</p><div class="pre" dir="auto">${text(message, index)}</div>
        ${message.files?.length ? html`<p class="files">${message.files.map(file => html`<a href="/portal/files/${file.id}" download><bdi>${file.name}</bdi></a>`)}</p>` : ''}</li>`)}</ol>
      ${ticket.status === 'closed' ? html`<p class="notice">${words.closed}</p>` : html`<form class="card stack" method="post" action="/portal/support/${ticket.id}">${csrfField(user)}
        <label>${words.reply}<textarea name="body" rows="4" required maxlength="10000">${failed?.values?.body || ''}</textarea></label>
        ${attachField(words)}<div class="row"><button class="button primary">${words.send}</button>
        <button class="button" name="close" value="yes" formnovalidate>${words.close}</button></div>
        ${mailer ? html`<p class="muted small">${words.everyone} ${mail.followers(ticket.id).map(person => person.name).join(', ') || user.name}</p>` : ''}</form>`}` });
  }

  // ---- Team -----------------------------------------------------------------------------------------------

  function teamPage(res, user, lang, { notice = '', failed = '', values = {}, status = 200 } = {}) {
    const words = WORDS[lang];
    const people = all(db, 'SELECT id, name, email, role, active, last_login_at, main_contact, named_contact FROM portal_users WHERE company_id = ? ORDER BY active DESC, main_contact DESC, name COLLATE NOCASE', user.company_id);
    const events = all(db, 'SELECT actor, kind, detail, created_at FROM portal_events WHERE company_id = ? ORDER BY id DESC LIMIT 50', user.company_id);
    const act = (person, action, text) => html`<form method="post" action="/portal/team/${person.id}/${action}" class="inline">${csrfField(user)}<button class="link">${text}</button></form>`;
    page(res, status, { lang, user, active: 'team', title: words.team, body: html`<h1>${words.team}</h1>
      ${notice ? good(notice) : ''}${failed ? bad(failed) : ''}
      <div class="grid"><section class="card"><h2>${words.team}</h2><p class="muted small">${words.namedText(namedLimit(db))}</p><ul class="people">${people.map(person => html`<li><strong><bdi>${person.name}</bdi></strong>
        ${person.main_contact ? html`<span class="tag">${words.mainContact}</span>` : ''}${person.active && person.named_contact ? html`<span class="tag">${words.namedContact}</span>` : ''}
        <span class="muted small"><span dir="ltr">${person.email}</span> · ${person.active ? html`${person.role === 'admin' ? words.teamAdmin : words.teamMember} · ${person.last_login_at ? `${words.lastSignIn} ${dayOf(person.last_login_at, lang)}` : words.never}` : words.noAccess}</span>
        ${person.active ? html`<span class="acts">${act(person, person.named_contact ? 'unname' : 'name', person.named_contact ? words.dropNamed : words.makeNamed)}
          ${person.id !== user.user_id && !person.main_contact ? html`${act(person, person.role === 'admin' ? 'member' : 'admin', person.role === 'admin' ? words.makeMember : words.makeAdmin)} ${act(person, 'remove', words.removeAccess)}` : ''}</span>` : ''}</li>`)}</ul>
        <p class="muted small">${words.mainProtected}</p></section>
      <form class="card stack" method="post" action="/portal/team">${csrfField(user)}<h2>${words.inviteColleague}</h2><p class="muted">${words.inviteText}</p>
        <label>${words.colleagueName}<input name="name" required minlength="2" maxlength="100" value="${values.name || ''}"></label>
        <label>${words.email}<input type="email" name="email" required maxlength="254" dir="ltr" value="${values.email || ''}"></label>
        <label>${words.teamRole}<select name="role"><option value="member">${words.teamMember}</option><option value="admin" ${selected(values.role, 'admin')}>${words.teamAdmin}</option></select></label>
        <button class="button primary">${words.invite}</button></form></div>
      ${events.length ? html`<section class="card"><h2>${words.historyTitle}</h2><ul class="list history">${events.map(row => {
        const say = words.events[row.kind];
        return say ? html`<li>${moment(row.created_at, lang)} <bdi>${row.actor}</bdi> ${typeof say === 'function' ? say(row.detail) : say}</li>` : '';
      })}</ul><p class="muted small">${words.timeNote}</p></section>` : ''}` });
  }

  async function inviteColleague(res, user, lang, values) {
    const words = WORDS[lang];
    const name = String(values.name || '').replace(/[\u0000-\u001f]/g, ' ').trim();
    const email = String(values.email || '').trim();
    const refuse = (failed, status = 400) => teamPage(res, user, lang, { failed, status, values: { name, email, role: values.role } });
    if (name.length < 2 || name.length > 100) return refuse(words.nameError);
    if (!isEmail(email)) return refuse(words.emailError);
    if (limited(`invite:${user.user_id}`, 10)) return refuse(words.tooManyInvites, 429);
    if (get(db, 'SELECT id FROM portal_users WHERE email = ? AND company_id = ? AND active = 1', email, user.company_id)) return refuse(words.alreadyIn);
    let person;
    try {
      person = transaction(db, () => {
        const ctx = ctxOf();
        const elsewhere = get(db, 'SELECT company_id FROM contacts WHERE email = ? COLLATE NOCASE AND (company_id IS NULL OR company_id != ?)', email, user.company_id)
          || get(db, 'SELECT company_id FROM portal_users WHERE email = ? AND company_id != ?', email, user.company_id);
        if (elsewhere) throw new HttpError(400, 'elsewhere');
        const contactId = get(db, 'SELECT id FROM contacts WHERE email = ? COLLATE NOCASE AND company_id = ?', email, user.company_id)?.id
          || store.createContact(ctx, { company_id: user.company_id, name, email, language: lang }).id;
        const portalUser = ensurePortalUser(db, contactId, iso(ctx));
        if (!portalUser) throw new HttpError(400, 'unavailable');
        run(db, 'UPDATE portal_users SET role = ?, invited_by = ?, invited_at = ? WHERE id = ?', values.role === 'admin' ? 'admin' : 'member', user.user_id, iso(ctx), portalUser.id);
        log(ctx, 'system', `${user.name} gave ${name} <${email}> portal access.`, { company_id: user.company_id, contact_id: contactId });
        event(user, 'invited', name);
        return get(db, 'SELECT * FROM portal_users WHERE id = ?', portalUser.id);
      });
    } catch {
      return refuse(words.cannotInvite);
    }
    ownerAlert(`Portal access added at ${user.company_name}`, `${user.name} invited ${person.name} <${person.email}> to the customer portal.`);
    let emailed = false;
    if (mailer) {
      const text = INVITE_TEXT[person.language === 'ar' ? 'ar' : 'en'];
      try {
        await mailer({ to: person.email, subject: text.subject, fromName: businessSettings(db).legal_name, replyTo: businessSettings(db).business_email || undefined,
          text: text.text(person.name.split(' ')[0], issueLink(person.id, '/portal/', { days: 7 }), user.company_name) });
        emailed = true;
      } catch { /* told below */ }
    }
    return teamPage(res, user, lang, emailed ? { notice: words.invited } : { failed: words.notEmailed });
  }

  /** Access, role and support contacts. The main contact and one's own access are out of reach here. */
  function changeColleague(res, user, lang, id, action) {
    const words = WORDS[lang];
    const person = get(db, 'SELECT * FROM portal_users WHERE id = ? AND company_id = ? AND active = 1', id, user.company_id);
    if (!person) return notFound(res, lang, user);
    const naming = ['name', 'unname'].includes(action);
    if (!naming && person.id === user.user_id) return notFound(res, lang, user);
    if (!naming && person.main_contact) return teamPage(res, user, lang, { failed: words.mainProtected, status: 403 });
    if (action === 'name' && !person.named_contact && supportContacts(user).length >= namedLimit(db)) return teamPage(res, user, lang, { failed: words.namedFull(namedLimit(db)), status: 400 });
    transaction(db, () => {
      if (action === 'remove') {
        endAccess(db, id);
        log(ctxOf(), 'system', `${user.name} removed portal access for ${person.name}.`, { company_id: user.company_id, contact_id: person.contact_id });
        event(user, 'removed', person.name);
      } else if (naming) run(db, 'UPDATE portal_users SET named_contact = ? WHERE id = ?', action === 'name' ? 1 : 0, id);
      else if (person.role !== action) {
        run(db, 'UPDATE portal_users SET role = ? WHERE id = ?', action, id);
        log(ctxOf(), 'system', `${user.name} made ${person.name} ${action === 'admin' ? 'an admin' : 'a member'} of the portal.`, { company_id: user.company_id, contact_id: person.contact_id });
        event(user, 'role', person.name);
      }
    });
    if (action === 'remove') {
      const main = get(db, 'SELECT * FROM portal_users WHERE company_id = ? AND active = 1 AND main_contact = 1', user.company_id);
      const facts = { company: user.company_name, who: user.name, name: person.name, email: person.email };
      later(() => Promise.all([mail.send(person, 'removed', facts), main && main.id !== user.user_id ? mail.send(main, 'removed_copy', facts) : null]));
      return teamPage(res, user, lang, { notice: words.removed });
    }
    if (!naming && person.role !== action) later(() => mail.send(person, 'role', { who: user.name, company: user.company_name, role: action }));
    return teamPage(res, user, lang, { notice: words.saved });
  }

  // ---- Account ----------------------------------------------------------------------------------------------

  function accountPage(res, user, lang, { notice = '', failed = '', values = null, setup = null, codes = null, status = 200 } = {}) {
    const words = WORDS[lang];
    const contact = get(db, 'SELECT phone, title FROM contacts WHERE id = ?', user.contact_id) || {};
    const company = get(db, 'SELECT name, address, trn, phone FROM companies WHERE id = ?', user.company_id);
    const devices = get(db, 'SELECT count(*) AS n FROM portal_sessions WHERE portal_user_id = ? AND expires_at > ? AND seen_at > ?', user.user_id, now(), now() - SESSION_IDLE_MS).n;
    const shown = { ...company, ...(values || {}) };
    page(res, status, { lang, user, active: 'account', title: words.account, body: html`<h1>${words.account}</h1>${notice ? good(notice) : ''}${failed ? bad(failed) : ''}
      ${codes ? html`<section class="card state"><h2>${words.recoveryTitle}</h2><p>${words.recoveryText}</p><ul class="codes" dir="ltr">${codes.map(code => html`<li><code>${code}</code></li>`)}</ul></section>` : ''}
      <div class="grid"><form class="card stack" method="post" action="/portal/account/details">${csrfField(user)}<h2>${words.yourDetails}</h2>
        <label>${words.name}<input name="name" required minlength="2" maxlength="100" autocomplete="name" value="${user.name}"></label>
        <label>${words.jobTitle}<input name="title" maxlength="120" autocomplete="organization-title" value="${contact.title || ''}"></label>
        <label>${words.phone}<input type="tel" name="phone" maxlength="40" dir="ltr" autocomplete="tel" value="${contact.phone || ''}"></label>
        <label>${words.mailLanguage}<select name="language"><option value="en" lang="en" ${selected(user.language, 'en')}>English</option><option value="ar" lang="ar" ${selected(user.language, 'ar')}>العربية</option></select></label>
        <label class="check"><input type="checkbox" name="all_tickets" value="yes" ${user.all_tickets ? raw('checked') : ''}> <span>${words.allTickets}</span></label>
        <p class="muted small"><span dir="ltr">${user.email}</span>. ${words.emailFixed}</p><button class="button primary">${words.save}</button></form>
      <div><section class="card stack"><h2>${words.security}</h2><p>${words.sessions(devices)}</p><p class="muted small">${words.signOutAllText}</p>
        <form method="post" action="/portal/account/sign-out-all">${csrfField(user)}<button class="button">${words.signOutAll}</button></form>
        <h3>${words.twoStep}</h3>
        ${setup ? html`<p>${words.twoStepKey}</p><p><code class="key" dir="ltr">${setup.key}</code></p><p><a href="${setup.uri}">${words.twoStepLink}</a></p>
          <form class="stack" method="post" action="/portal/account/two-step">${csrfField(user)}<input type="hidden" name="action" value="confirm"><label>${words.codeLabel}<input name="code" required maxlength="20" inputmode="numeric" autocomplete="one-time-code" dir="ltr"></label><button class="button primary">${words.confirmCode}</button></form>`
          : user.totp_enabled ? html`<p>${words.twoStepOn}</p><form class="stack" method="post" action="/portal/account/two-step">${csrfField(user)}<input type="hidden" name="action" value="off"><label>${words.codeLabel}<input name="code" required maxlength="20" autocomplete="one-time-code" dir="ltr"></label><button class="button">${words.turnOff}</button></form>`
            : html`<p>${words.twoStepOff}</p><form method="post" action="/portal/account/two-step">${csrfField(user)}<input type="hidden" name="action" value="start"><button class="button">${words.turnOn}</button></form>`}</section>
      ${isAdmin(user) ? html`<form class="card stack" method="post" action="/portal/account/company">${csrfField(user)}<h2>${words.companyTitle}</h2><p class="muted small">${words.companyText}</p>
        <p>${words.companyName}: <strong><bdi>${company.name}</bdi></strong></p>
        <label>${words.address}<textarea name="address" rows="3" maxlength="500" dir="auto">${shown.address || ''}</textarea></label>
        <label>${words.trn}<input name="trn" maxlength="20" inputmode="numeric" dir="ltr" value="${shown.trn || ''}"></label>
        <label>${words.phone}<input type="tel" name="phone" maxlength="40" dir="ltr" value="${shown.phone || ''}"></label>
        <button class="button primary">${words.save}</button></form>`
        : html`<section class="card"><h2>${words.companyTitle}</h2><dl class="facts"><dt>${words.companyName}</dt><dd><bdi>${company.name}</bdi></dd>${company.address ? html`<dt>${words.address}</dt><dd class="pre"><bdi>${company.address}</bdi></dd>` : ''}${company.trn ? html`<dt>${words.trn}</dt><dd dir="ltr">${company.trn}</dd>` : ''}</dl></section>`}</div></div>` });
  }

  function saveDetails(req, res, user, lang, values) {
    const words = WORDS[lang];
    const ctx = ctxOf();
    try {
      const name = r.line(100, { required: true, min: 2 })(values.name, 'name', 'Name');
      const title = r.line(120)(values.title, 'title', 'Job title');
      const phone = r.phone()(values.phone, 'phone', 'Phone');
      const language = values.language === 'ar' ? 'ar' : 'en';
      transaction(db, () => {
        run(db, 'UPDATE portal_users SET name = ?, language = ?, all_tickets = ? WHERE id = ?', name, language, values.all_tickets === 'yes' ? 1 : 0, user.user_id);
        if (user.contact_id) touch(db, 'contacts', user.contact_id, { name, title, phone, language }, iso(ctx));
      });
    } catch {
      return accountPage(res, user, lang, { failed: words.detailError, status: 400 });
    }
    return accountPage(res, session(req), lang, { notice: words.saved });
  }

  function saveCompany(res, user, lang, values) {
    const words = WORDS[lang];
    if (!isAdmin(user)) return problemPage(res, lang, user, 403, words.onlyAdmins(adminNames(user)), '/portal/account');
    const ctx = ctxOf();
    const before = get(db, 'SELECT address, trn, phone FROM companies WHERE id = ?', user.company_id);
    let after;
    try {
      after = { address: r.text(500)(values.address, 'address', 'Address'), trn: r.line(20)(String(values.trn || '').replace(/[\s-]/g, ''), 'trn', 'TRN'), phone: r.phone()(values.phone, 'phone', 'Phone') };
    } catch {
      return accountPage(res, user, lang, { failed: words.detailError, values, status: 400 });
    }
    if (after.trn && after.trn !== before.trn && !/^\d{15}$/.test(after.trn)) return accountPage(res, user, lang, { failed: words.trnError, values, status: 400 });
    const changed = [['address', 'Billing address'], ['trn', 'TRN'], ['phone', 'Phone']].filter(([key]) => (before[key] || null) !== (after[key] || null));
    if (changed.length) {
      transaction(db, () => {
        touch(db, 'companies', user.company_id, after, iso(ctx));
        log(ctx, 'system', `${user.name} changed the company details in the portal: ${changed.map(([key, text]) => `${text}: ${before[key] || 'empty'} → ${after[key] || 'empty'}`).join('; ')}.`, { company_id: user.company_id });
        event(user, 'details');
      });
      ownerAlert(`Company details changed: ${user.company_name}`, `${user.name} changed in the portal: ${changed.map(([, text]) => text).join(', ')}. New invoices use the new details.`);
    }
    return accountPage(res, user, lang, { notice: words.saved });
  }

  /** A code from the app, or a recovery code (used up). */
  function codeMatches(userId, given) {
    const person = get(db, 'SELECT * FROM portal_users WHERE id = ?', userId);
    const code = String(given || '').trim();
    const step = person.totp_secret ? verifyCode(person.totp_secret, code, now(), person.totp_last_step) : null;
    if (step !== null) {
      run(db, 'UPDATE portal_users SET totp_last_step = ? WHERE id = ?', step, userId);
      return true;
    }
    const remaining = useRecoveryCode(JSON.parse(person.recovery_hashes || '[]'), code);
    if (!remaining) return false;
    run(db, 'UPDATE portal_users SET recovery_hashes = ? WHERE id = ?', JSON.stringify(remaining), userId);
    return true;
  }

  function twoStep(req, res, user, lang, values) {
    const words = WORDS[lang];
    const keyOf = secret => ({ key: secret.replace(/(.{4})/g, '$1 ').trim(), uri: otpauthUri(secret, user.email, 'JAKH portal') });
    if (values.action !== 'start' && limited(`code:${user.user_id}`, 8)) return accountPage(res, user, lang, { failed: words.codeWrong, status: 429 });
    if (values.action === 'start' && !user.totp_enabled) {
      const secret = newSecret();
      run(db, 'UPDATE portal_users SET totp_secret = ?, totp_last_step = NULL WHERE id = ?', secret, user.user_id);
      return accountPage(res, user, lang, { setup: keyOf(secret) });
    }
    if (values.action === 'confirm' && !user.totp_enabled) {
      const secret = get(db, 'SELECT totp_secret FROM portal_users WHERE id = ?', user.user_id).totp_secret;
      if (!secret) return redirect(res, '/portal/account');
      const step = verifyCode(secret, String(values.code || ''), now());
      if (step === null) return accountPage(res, user, lang, { failed: words.codeWrong, setup: keyOf(secret), status: 400 });
      const { codes, hashes } = newRecoveryCodes();
      run(db, 'UPDATE portal_users SET totp_enabled = 1, totp_last_step = ?, recovery_hashes = ? WHERE id = ?', step, JSON.stringify(hashes), user.user_id);
      event(user, 'two_step_on');
      return accountPage(res, session(req), lang, { notice: words.saved, codes });
    }
    if (values.action === 'off' && user.totp_enabled) {
      if (!codeMatches(user.user_id, values.code)) return accountPage(res, user, lang, { failed: words.codeWrong, status: 400 });
      run(db, 'UPDATE portal_users SET totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL, recovery_hashes = NULL WHERE id = ?', user.user_id);
      event(user, 'two_step_off');
      return accountPage(res, session(req), lang, { notice: words.saved });
    }
    return redirect(res, '/portal/account');
  }

  async function payByCard(req, res, user, lang, id) {
    const invoice = companyInvoices(user).find(item => item.id === id);
    if (!stripe || !invoice || invoice.kind !== 'invoice' || invoice.status !== 'sent' || invoice.balance_cents <= 0) return redirect(res, `/portal/invoices/${id}`);
    const base = origin || `http://${req.headers.host}`;
    const url = await stripe.checkout({ invoice, balanceCents: invoice.balance_cents, email: user.email,
      successUrl: `${base}/portal/invoices/${id}?paid=1`, cancelUrl: `${base}/portal/invoices/${id}` });
    log(ctxOf(), 'system', `${user.name} opened card payment for ${invoice.number}.`, { company_id: user.company_id });
    return send(res, 303, '', { Location: url, 'Cache-Control': 'no-store' });
  }

  // ---- Actions ---------------------------------------------------------------------------------

  function ownerAlert(subject, text) {
    alertOwner(mailer, env, { subject, text });
  }

  async function signIn(req, res, lang) {
    const values = await form(req);
    const email = String(values.email || '').trim();
    const next = safeNext(values.next);
    const ip = clientIp(req);
    // The limit counts every address alike, so this answer does not say whether the address has access.
    if (limited(`ip:${ip}`, 10) || limited(`email:${email.toLowerCase()}`, 3)) return signInPage(res, lang, { message: WORDS[lang].tooManyLinks, status: 429, next });
    const user = isEmail(email) ? get(db, 'SELECT * FROM portal_users WHERE email = ? AND active = 1', email) : null;
    if (user && mailer) {
      const link = issueLink(user.id, next);
      const words = WORDS[user.language] || WORDS.en;
      // Not awaited: the answer must take as long for an address without access as for one with it.
      Promise.resolve().then(() => mailer({ to: user.email, subject: words.signInTitle, fromName: businessSettings(db).legal_name, replyTo: businessSettings(db).business_email || undefined,
        text: `${words.confirmText}\n\n${link}\n\n${words.linkSent}` })).catch(() => console.warn(JSON.stringify({ event: 'crm_portal_link_failure' })));
    }
    return signInPage(res, lang, { message: WORDS[lang].linkSent, next });   // the same answer whether or not the address has access
  }

  const liveToken = value => {
    const row = typeof value === 'string' && value.length <= 100 ? get(db, `SELECT portal_tokens.*, portal_users.totp_enabled, portal_users.active FROM portal_tokens JOIN portal_users ON portal_users.id = portal_tokens.portal_user_id WHERE token_hash = ?`, sha256(value)) : null;
    return row && !row.used_at && row.expires_at >= now() && row.active ? row : null;
  };

  function confirmPage(res, lang, value, failed = '', status = 200) {
    const words = WORDS[lang];
    const row = liveToken(value);
    if (!row) return signInPage(res, lang, { message: words.linkInvalid, status: 400 });
    page(res, status, { lang, title: words.confirmTitle, body: html`<section class="card narrow"><h1>${row.totp_enabled ? words.codeTitle : words.confirmTitle}</h1>${failed ? bad(failed) : ''}<p>${row.totp_enabled ? words.codeText : words.confirmText}</p>
      <form class="stack" method="post" action="/portal/auth"><input type="hidden" name="t" value="${value}">${row.totp_enabled ? html`<label>${words.codeLabel}<input name="code" required maxlength="20" autocomplete="one-time-code" dir="ltr" autofocus></label>` : ''}
        <button class="button primary">${words.confirmTitle}</button></form>${row.totp_enabled ? html`<p class="muted small">${words.twoStepLost}</p>` : ''}</section>` });
  }

  async function confirm(req, res, lang) {
    const values = await form(req);
    const raw = String(values.t || '');
    const row = liveToken(raw);
    if (!row) return signInPage(res, lang, { message: WORDS[lang].linkInvalid, status: 400 });
    // The link is used up only once the code is right, so a mistyped code can be corrected.
    if (row.totp_enabled && (limited(`code:${row.portal_user_id}`, 8) || !codeMatches(row.portal_user_id, values.code))) return confirmPage(res, lang, raw, WORDS[lang].codeWrong, 400);
    const value = token();
    transaction(db, () => {
      run(db, 'UPDATE portal_tokens SET used_at = ? WHERE token_hash = ?', now(), row.token_hash);
      run(db, 'DELETE FROM portal_sessions WHERE expires_at <= ?', now());
      insert(db, 'portal_sessions', { token_hash: sha256(value), portal_user_id: row.portal_user_id, csrf: token(), created_at: now(), seen_at: now(), expires_at: now() + SESSION_MAX_MS });
      run(db, 'UPDATE portal_users SET last_login_at = ? WHERE id = ?', iso(ctxOf()), row.portal_user_id);
      const person = get(db, 'SELECT * FROM portal_users WHERE id = ?', row.portal_user_id);
      event({ company_id: person.company_id, user_id: person.id, name: person.name }, 'signed_in');
    });
    redirect(res, safeNext(row.next_path), { 'Set-Cookie': `${cookieName}=${value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${SESSION_MAX_MS / 1000}${secure ? '; Secure' : ''}` });
  }

  async function acceptQuote(req, res, user, lang, id, values, outbox) {
    const words = WORDS[lang];
    const quote = companyQuotes(user).find(item => item.id === id);
    if (!quote) return notFound(res, lang, user);
    const refuse = (message, status = 400) => quotePage(res, user, lang, id, { failed: { message, values }, status });
    if (quote.status === 'accepted') return redirect(res, `/portal/quotes/${id}`);
    if (quote.status !== 'sent' || quote.expired) return refuse(words.acceptErrors.gone);
    if (!maySign(user, quote)) return refuse(words.onlyAdmins(adminNames(user)), 403);
    const name = String(values.name || '').trim();
    const title = String(values.title || '').trim();
    if (name.length < 2 || name.length > 100 || /[\u0000-\u001f]/.test(name)) return refuse(words.acceptErrors.name);
    if (title.length > 100 || /[\u0000-\u001f]/.test(title)) return refuse(words.acceptErrors.title);
    if (values.agree !== 'yes') return refuse(words.acceptErrors.agree);
    let signature = null;
    if (values.signature) {
      const match = /^data:image\/png;base64,([A-Za-z0-9+/=]+)$/.exec(values.signature);
      const bytes = match ? Buffer.from(match[1], 'base64') : null;
      if (bytes && bytes.length < 150_000 && bytes.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) signature = values.signature;
    }
    const ctx = ctxOf();
    const shown = docs.quoteDocument({ ...store.getQuote(ctx, id), totals: quote.totals }, { fonts: 'none' });
    transaction(db, () => {
      run(db, `UPDATE quotes SET status = 'accepted', decided_at = ?, accepted_name = ?, accepted_title = ?, accepted_ip = ?, accepted_sha256 = ?, accepted_signature = ?,
        accepted_user_agent = ?, updated_at = ?, version = version + 1 WHERE id = ? AND status = 'sent'`, iso(ctx), name, title || null, clientIp(req), sha256(shown), signature,
      String(req.headers['user-agent'] || '').slice(0, 300), iso(ctx), id);
      log(ctx, 'system', `Quotation ${quote.number} accepted online by ${name}${title ? `, ${title}` : ''}.`, { company_id: quote.company_id, deal_id: quote.deal_id });
      event(user, 'accepted', quote.number);
    });
    ownerAlert(`Quotation ${quote.number} accepted`, `${name}${title ? ` (${title})` : ''} of ${user.company_name} accepted quotation ${quote.number} online.\n\nOpen the CRM to mark the deal won and send the first invoice.`);
    later(async () => {
      const attached = [];
      if (renderPdf && mailer) {
        try {
          const { pdf, filename } = await outbox.pdfFor(ctx, 'quote', id, renderPdf);
          attached.push({ name: filename, content: pdf });
        } catch { /* the email still goes, with the link to the signed order */ }
      }
      await mail.send(get(db, 'SELECT * FROM portal_users WHERE id = ?', user.user_id), 'signed', language => ({ number: quote.number, amount: docs.money(quote.totals.total_cents, quote.currency), date: day(today(ctx), language) }),
        { path: `/portal/quotes/${id}`, attachments: attached });
    });
    return redirect(res, `/portal/quotes/${id}?done=accepted`);
  }

  async function declineQuote(req, res, user, lang, id, values) {
    const quote = companyQuotes(user).find(item => item.id === id);
    if (!quote || quote.status !== 'sent') return redirect(res, `/portal/quotes/${id}`);
    if (!maySign(user, quote)) return problemPage(res, lang, user, 403, WORDS[lang].onlyAdmins(adminNames(user)), `/portal/quotes/${id}`);
    const reason = String(values.reason || '').replace(/\r\n?/g, '\n').trim().slice(0, 2000) || null;
    const ctx = ctxOf();
    transaction(db, () => {
      run(db, "UPDATE quotes SET status = 'declined', decided_at = ?, decline_reason = ?, updated_at = ?, version = version + 1 WHERE id = ? AND status = 'sent'", iso(ctx), reason, iso(ctx), id);
      log(ctx, 'system', `Quotation ${quote.number} declined online by ${user.name}.${reason ? `\n\n${reason}` : ''}`, { company_id: quote.company_id, deal_id: quote.deal_id });
      event(user, 'declined', quote.number);
    });
    ownerAlert(`Quotation ${quote.number} declined`, `${user.name} of ${user.company_name} declined quotation ${quote.number}.${reason ? `\n\n${reason}` : ''}`);
    return redirect(res, `/portal/quotes/${id}?done=declined`);
  }

  async function newTicket(req, res, user, values, lang) {
    if (!mayAsk(user)) return supportPage(res, user, lang, { failed: { message: WORDS[lang].namedOnly(supportContacts(user).map(person => person.name).join(', ')), values } });
    let created;
    try {
      created = tickets.createTicket(ctxOf(), { companyId: user.company_id, portalUserId: user.user_id, subject: values.subject, category: values.category,
        priority: values.priority, body: values.body, files: attachments.acceptFiles(values.files_json) });
    } catch (error) {
      return supportPage(res, user, lang, { failed: { message: refusal(lang, error), values } });
    }
    ownerAlert(`${values.priority === 'urgent' ? 'URGENT support' : 'Support'} ${created.number}: ${String(values.subject).slice(0, 80)}`, `${user.name} of ${user.company_name} (${values.priority}):\n\n${values.body}`);
    later(() => mail.requestReceived(created.id));
    return redirect(res, '/portal/support?done=1');
  }

  async function replyTicket(req, res, user, id, values, lang) {
    try {
      tickets.getTicket(ctxOf(), id, { companyId: user.company_id, internal: false });
    } catch {
      return notFound(res, lang, user);
    }
    try {
      if (values.close === 'yes') {
        const ticket = get(db, 'SELECT version FROM tickets WHERE id = ?', id);
        tickets.updateTicket(ctxOf(), id, { version: ticket.version, status: 'closed' });
      } else {
        tickets.addMessage(ctxOf(), id, { author: 'customer', body: values.body, portalUserId: user.user_id, files: attachments.acceptFiles(values.files_json) });
        const ticket = get(db, 'SELECT number, subject FROM tickets WHERE id = ?', id);
        ownerAlert(`Reply on ${ticket.number}: ${ticket.subject.slice(0, 80)}`, `${user.name} of ${user.company_name}:\n\n${values.body}`);
      }
    } catch (error) {
      return ticketPage(res, user, lang, id, { message: refusal(lang, error), values });
    }
    return redirect(res, `/portal/support/${id}`);
  }

  const cleanMessage = value => String(value || '').replace(/\r\n?/g, '\n').replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, ' ').trim().slice(0, 2000);

  /** The request as a ticket: its parts are kept, so each side reads it in its own language. */
  function requestTicket(user, sub, request) {
    const kind = tickets.REQUEST_KINDS[request.kind];
    const subject = `${kind}${request.users ? `: ${request.users} users` : ''}`;
    const body = [`${kind}.`, request.users ? `Users in total: ${request.users} (now ${sub.users}).` : '', request.from ? `From: ${request.from}.` : '', request.message].filter(Boolean).join('\n');
    return { subject, body, ...tickets.createTicket(ctxOf(), { companyId: user.company_id, portalUserId: user.user_id, subject, category: 'subscription', priority: 'normal', body,
      request: { ...request, subscription_id: sub.id, current_users: sub.users } }) };
  }

  async function subscriptionRequest(req, res, user, lang, id, values) {
    const words = WORDS[lang];
    const sub = currentSubs(user).find(item => item.id === id);
    if (!sub) return notFound(res, lang, user);
    if (values.kind === 'non_renewal') return noticePage(res, user, lang, id, { values });
    if (!['add_users', 'reduce_users'].includes(values.kind)) return redirect(res, '/portal/subscription');
    const refuse = (message, status = 400) => subscriptionPage(res, user, lang, { failed: { message, values, sub: sub.id }, status });
    if (!isAdmin(user)) return refuse(words.onlyAdmins(adminNames(user)), 403);
    const users = /^\d{1,6}$/.test(String(values.users || '').trim()) ? Number(values.users) : 0;
    if (values.kind === 'add_users' ? users <= sub.users || users > 100000 : users < 1 || users >= sub.users) return refuse(values.kind === 'add_users' ? words.addError(sub.users) : words.reduceError(sub.users));
    let from = null;
    try {
      from = values.kind === 'add_users' ? r.date()(values.from, 'from', 'From') : null;
    } catch {
      return refuse(words.dateError);
    }
    const created = transaction(db, () => {
      event(user, 'users', String(users));
      return requestTicket(user, sub, { kind: values.kind, users, from, message: cleanMessage(values.message) });
    });
    ownerAlert(`${created.subject} (${user.company_name})`, `${user.name} asked through the portal (${created.number}):\n\n${created.body}`);
    later(() => mail.requestReceived(created.id));
    return redirect(res, '/portal/subscription?done=1');
  }

  async function giveNotice(req, res, user, lang, id, values) {
    const words = WORDS[lang];
    const sub = currentSubs(user).find(item => item.id === id);
    if (!sub) return notFound(res, lang, user);
    if (sub.non_renewal_at) return redirect(res, '/portal/subscription');   // given already: one notice, one ticket
    if (!isAdmin(user)) return noticePage(res, user, lang, id, { status: 403 });
    if (values.confirm !== 'yes') return noticePage(res, user, lang, id, { failed: words.noticeCheck, values, status: 400 });
    const ctx = ctxOf();
    const by = noticeBy(sub);
    const late = by && today(ctx) > by ? by : null;
    const created = transaction(db, () => {
      const ticket = requestTicket(user, sub, { kind: 'non_renewal', users: null, from: null, message: cleanMessage(values.message) });
      touch(db, 'subscriptions', sub.id, { non_renewal_at: iso(ctx), notice_by: user.name, auto_renew: 0 }, iso(ctx));
      log(ctx, 'system', `Notice of non-renewal given in the portal by ${user.name} (${ticket.number})${late ? `, after the notice deadline of ${late}` : ''}.`, { company_id: user.company_id, subscription_id: sub.id });
      event(user, 'notice');
      return ticket;
    });
    ownerAlert(`${created.subject} (${user.company_name})`, `${user.name} gave notice through the portal (${created.number})${late ? `. The notice deadline for this term was ${late}: confirm in writing when it takes effect` : ''}.\n\n${created.body}`);
    later(() => mail.toAdmins(user.company_id, 'notice', language => ({ date: day(today(ctx), language), company: user.company_name, end: sub.term_end ? day(sub.term_end, language) : '', late: late ? day(late, language) : '',
      days: Number(businessSettings(db).export_days) || 30 }), { path: '/portal/subscription' }));
    return redirect(res, '/portal/subscription');
  }

  async function answerMilestone(req, res, user, lang, id, values) {
    const words = WORDS[lang];
    const row = get(db, 'SELECT milestones.*, subscriptions.company_id FROM milestones JOIN subscriptions ON subscriptions.id = milestones.subscription_id WHERE milestones.id = ? AND subscriptions.company_id = ?', id, user.company_id);
    if (!row) return notFound(res, lang, user);
    if (row.status !== 'ready') return redirect(res, '/portal/project');
    if (!isAdmin(user)) return projectPage(res, user, lang, { failed: { message: words.onlyAdmins(adminNames(user)) }, status: 403 });
    const ctx = ctxOf();
    const linked = { company_id: user.company_id, subscription_id: row.subscription_id };
    if (values.answer === 'accept') {
      if (values.agree !== 'yes') return projectPage(res, user, lang, { failed: { message: words.milestoneErrors.agree, id }, status: 400 });
      transaction(db, () => {
        touch(db, 'milestones', id, { status: 'accepted', accepted_at: iso(ctx), accepted_by: user.name, accepted_ip: clientIp(req) || '-' }, iso(ctx));
        log(ctx, 'system', `${row.title_en} accepted in the portal by ${user.name}.`, linked);
        event(user, 'milestone', row.title_en);
      });
      ownerAlert(`${row.title_en} accepted (${user.company_name})`, `${user.name} accepted ${row.title_en} in the portal. Send the invoice that belongs to it, if there is one.`);
      later(() => mail.toAdmins(user.company_id, 'milestone_accepted', language => ({ title: titleOf(row, language), who: user.name, date: day(today(ctx), language) }), { path: '/portal/project' }));
      return redirect(res, '/portal/project?done=accepted');
    }
    const points = cleanMessage(values.points);
    if (!points) return projectPage(res, user, lang, { failed: { message: words.milestoneErrors.points, id }, status: 400 });
    const created = transaction(db, () => {
      touch(db, 'milestones', id, { status: 'in_progress', ready_at: null }, iso(ctx));
      log(ctx, 'system', `${row.title_en}: ${user.name} sent open points.`, linked);
      event(user, 'milestone_open', row.title_en);
      return tickets.createTicket(ctx, { companyId: user.company_id, portalUserId: user.user_id, subject: `${titleOf(row, lang)}: ${words.notYet}`.slice(0, 160), category: 'request', priority: 'high', body: points });
    });
    ownerAlert(`${row.title_en}: open points from ${user.company_name}`, `${user.name} did not accept ${row.title_en} yet (${created.number}):\n\n${points}`);
    later(() => mail.requestReceived(created.id));
    return redirect(res, '/portal/project?done=open');
  }

  /** The record a document page may show this customer, or null. */
  function allowedDocument(user, type, rawId) {
    const id = Number(rawId);
    if (type === 'quote') return get(db, "SELECT id FROM quotes WHERE id = ? AND company_id = ? AND status IN ('sent', 'accepted', 'declined')", id, user.company_id)?.id ?? null;
    if (type === 'invoice') return get(db, "SELECT id FROM invoices WHERE id = ? AND company_id = ? AND status != 'draft'", id, user.company_id)?.id ?? null;
    if (type === 'receipt') return get(db, 'SELECT id FROM payments WHERE id = ? AND company_id = ?', id, user.company_id)?.id ?? null;
    if (type === 'statement') return id === user.company_id ? id : null;
    return get(db, "SELECT id FROM legal_documents WHERE id = ? AND key = 'subscription_agreement' AND status = 'published'", id)?.id ?? null;
  }

  async function documentResponse(res, user, lang, [, type, rawId, pdf], outbox) {
    const id = allowedDocument(user, type, rawId);
    if (!id) return notFound(res, lang, user);
    // The statement and the receipt are figures, so they follow the portal's language; orders and invoices stay as issued.
    const options = ['statement', 'receipt'].includes(type) ? { language: lang } : {};
    if (pdf) {
      try {
        const { pdf: bytes, filename } = await outbox.pdfFor(ctxOf(), type, id, renderPdf, options);
        return send(res, 200, bytes, { 'Content-Type': 'application/pdf', 'Content-Disposition': `inline; filename="${filename.replace(/[^\x20-\x7e]|["\\\r\n]/g, '_')}"; filename*=UTF-8''${encodeURIComponent(filename)}`, 'Cache-Control': 'no-store' });
      } catch {
        return problemPage(res, lang, user, 503, WORDS[lang].pdfFailed, type === 'statement' ? '/portal/statement' : type === 'agreement' ? '/portal/documents' : `/portal/${{ quote: 'quotes', invoice: 'invoices', receipt: 'payments' }[type]}/${id}`);
      }
    }
    return send(res, 200, outbox.documentFor(ctxOf(), type, id, options).page('url'), {
      'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Frame-Options': 'SAMEORIGIN',
      'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'" });
  }

  // ---- Router ---------------------------------------------------------------------------------

  async function route(req, res, url, outbox, user, lang) {
    const path = url.pathname;
    const words = WORDS[lang];
    if (path.startsWith('/portal/lang/')) {
      const code = path.slice('/portal/lang/'.length);
      if (!['en', 'ar'].includes(code)) return notFound(res, lang, user);
      return redirect(res, safeNext(url.searchParams.get('next')), { 'Set-Cookie': `jakh_portal_lang=${code}; Path=/; SameSite=Lax; Max-Age=31536000${secure ? '; Secure' : ''}` });
    }
    if (req.method === 'POST' && !sameOrigin(req, origin)) return send(res, 403, 'Forbidden', WEB_TEXT);
    if (path === '/portal/auth') return req.method === 'POST' ? confirm(req, res, lang) : confirmPage(res, lang, url.searchParams.get('t'));
    if (path === '/portal/sign-in' && req.method === 'POST') return signIn(req, res, lang);
    if (!user) {
      if (path === '/portal/' || path === '/portal') return signInPage(res, lang, { next: safeNext(url.searchParams.get('next')), message: url.searchParams.get('out') === '1' ? words.signedOutAll : '' });
      // A link to an invoice or a request still leads there after signing in.
      const next = req.method === 'GET' ? safeNext(path + url.search) : '/portal/';
      return redirect(res, next === '/portal/' ? '/portal/' : `/portal/?next=${encodeURIComponent(next)}`);
    }
    let values = null;
    if (req.method === 'POST') {
      try {
        values = await form(req, path.startsWith('/portal/support') ? MAX_UPLOAD : MAX_FORM);
      } catch (error) {
        return problemPage(res, lang, user, error.status === 413 ? 413 : 400, error.status === 413 ? words.tooLarge : words.sessionChanged, path.startsWith('/portal/support') ? '/portal/support' : '');
      }
      if (values.csrf !== user.csrf) return problemPage(res, lang, user, 403, words.sessionChanged, res.portalPage);
    }
    const match = pattern => pattern.exec(path);
    let found;
    if (req.method === 'GET') {
      if (path === '/portal/' || path === '/portal') return home(res, user, lang);
      if (path === '/portal/quotes') return quoteList(res, user, lang);
      if ((found = match(/^\/portal\/quotes\/(\d+)$/))) return quotePage(res, user, lang, Number(found[1]), { done: url.searchParams.get('done') || '' });
      if (path === '/portal/invoices') return invoiceList(res, user, lang, url.searchParams);
      if ((found = match(/^\/portal\/invoices\/(\d+)$/))) return invoicePage(res, user, lang, Number(found[1]), url.searchParams.get('paid') === '1');
      if ((found = match(/^\/portal\/invoices\/(\d+)\/pay$/))) return payByCard(req, res, user, lang, Number(found[1]));
      if (path === '/portal/team' && isAdmin(user)) return teamPage(res, user, lang);
      if ((found = match(/^\/portal\/payments\/(\d+)$/))) return receiptPage(res, user, lang, Number(found[1]));
      if (path === '/portal/documents') return documentsPage(res, user, lang);
      if (path === '/portal/statement') return statementPage(res, user, lang);
      if ((found = match(/^\/portal\/service-notes\/(\d+)$/))) return serviceNotePage(res, user, lang, Number(found[1]));
      if (path === '/portal/subscription') return subscriptionPage(res, user, lang, { done: url.searchParams.get('done') || '' });
      if ((found = match(/^\/portal\/subscription\/(\d+)\/notice$/))) return noticePage(res, user, lang, Number(found[1]));
      if (path === '/portal/project') return projectPage(res, user, lang, { done: url.searchParams.get('done') || '' });
      if (path === '/portal/account') return accountPage(res, user, lang);
      if (path === '/portal/support') return supportPage(res, user, lang, { done: url.searchParams.get('done') || '', params: url.searchParams });
      if ((found = match(/^\/portal\/support\/(\d+)$/))) return ticketPage(res, user, lang, Number(found[1]));
      if ((found = match(/^\/portal\/files\/(\d+)$/))) {
        const file = attachments.fileWithTicket(db, Number(found[1]));
        return file && file.company_id === user.company_id && !file.internal ? attachments.download(send, res, file) : notFound(res, lang, user);
      }
      if ((found = match(/^\/portal\/shared\/(\d+)$/))) {
        const file = service.sharedFile(ctxOf(), Number(found[1]), user.company_id);
        return file ? attachments.download(send, res, file) : notFound(res, lang, user);
      }
      if ((found = match(/^\/portal\/documents\/(quote|invoice|receipt|statement|agreement)\/(\d+)(\/pdf)?$/))) return documentResponse(res, user, lang, found, outbox);
      return notFound(res, lang, user);
    }
    if (req.method === 'POST') {
      if (path === '/portal/sign-out') {
        run(db, 'DELETE FROM portal_sessions WHERE token_hash = ?', user.token_hash);
        return redirect(res, '/portal/', { 'Set-Cookie': `${cookieName}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0${secure ? '; Secure' : ''}` });
      }
      if (path === '/portal/account/sign-out-all') {
        transaction(db, () => {
          run(db, 'DELETE FROM portal_sessions WHERE portal_user_id = ?', user.user_id);
          run(db, 'DELETE FROM portal_tokens WHERE portal_user_id = ?', user.user_id);
          event(user, 'signed_out');
        });
        return redirect(res, '/portal/?out=1', { 'Set-Cookie': `${cookieName}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0${secure ? '; Secure' : ''}` });
      }
      if (path === '/portal/account/details') return saveDetails(req, res, user, lang, values);
      if (path === '/portal/account/company') return saveCompany(res, user, lang, values);
      if (path === '/portal/account/two-step') return twoStep(req, res, user, lang, values);
      if ((found = match(/^\/portal\/quotes\/(\d+)\/accept$/))) return acceptQuote(req, res, user, lang, Number(found[1]), values, outbox);
      if ((found = match(/^\/portal\/quotes\/(\d+)\/decline$/))) return declineQuote(req, res, user, lang, Number(found[1]), values);
      if (path === '/portal/support') return newTicket(req, res, user, values, lang);
      if (path === '/portal/team' && isAdmin(user)) return inviteColleague(res, user, lang, values);
      if ((found = match(/^\/portal\/team\/(\d+)\/(remove|admin|member|name|unname)$/)) && isAdmin(user)) return changeColleague(res, user, lang, Number(found[1]), found[2]);
      if ((found = match(/^\/portal\/support\/(\d+)$/))) return replyTicket(req, res, user, Number(found[1]), values, lang);
      if ((found = match(/^\/portal\/subscription\/(\d+)\/request$/))) return subscriptionRequest(req, res, user, lang, Number(found[1]), values);
      if ((found = match(/^\/portal\/subscription\/(\d+)\/notice$/))) return giveNotice(req, res, user, lang, Number(found[1]), values);
      if ((found = match(/^\/portal\/project\/(\d+)$/))) return answerMilestone(req, res, user, lang, Number(found[1]), values);
    }
    return notFound(res, lang, user);
  }

  return {
    issueLink,
    origin,
    mail,
    async handle(req, res, url, outbox) {
      const path = url.pathname;
      if (path === '/portal/portal.css' || path === '/portal/portal.js') return null;   // static files
      const user = session(req);
      const lang = language(req, user);
      // Where the language switch and "go back" lead: this page, or the page a form was on.
      res.portalPage = req.method === 'GET' ? safeNext(path + url.search) : safeNext((/^\/portal\/(quotes|support)\/\d+/.exec(path) || /^\/portal\/[a-z-]+/.exec(path) || ['/portal/'])[0]);
      try {
        return await route(req, res, url, outbox, user, lang);
      } catch (error) {
        if (res.headersSent) throw error;
        // A card page Stripe refused, a full disk, a fault: a page the customer can read, and a line in the log for JAKH.
        if (!(error instanceof HttpError)) console.warn(JSON.stringify({ event: 'crm_portal_error', name: error?.name, message: String(error?.message || '').slice(0, 200) }));
        return problemPage(res, lang, user, error instanceof HttpError ? error.status : 500, lang === 'en' && error instanceof HttpError ? error.message : WORDS[lang].errorText);
      }
    },
  };
}
