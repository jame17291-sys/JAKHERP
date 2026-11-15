// The customer portal (my.jakh.net/portal): sign-in by emailed link, then the
// customer's own subscription, quotations (accept and sign online), invoices,
// receipts, agreements and support. Server-rendered pages, English or Arabic.
// Every query is limited to the signed-in customer's company.
import { createHash, randomBytes } from 'node:crypto';
import { all, get, insert, run, transaction } from './db.mjs';
import { businessSettings, iso, log, today } from './common.mjs';
import * as billing from './billing.mjs';
import * as docs from './documents.mjs';
import { IMPLEMENTATION_STAGES, SUBSCRIPTION_STATUSES, monthlyCents, quoteTotals } from './domain.mjs';
import { html, raw } from './html.mjs';
import { isEmail } from './mailer.mjs';
import * as store from './store.mjs';
import * as tickets from './tickets.mjs';
import * as attachments from './files.mjs';
import { HttpError } from './validate.mjs';
import { packName, packOf } from '../public/pricing.js';
import * as announcements from './announcements.mjs';

const LINK_MINUTES = 20;
const DOCUMENT_LINK_DAYS = 7;
const SESSION_IDLE_MS = 7 * 24 * 3600 * 1000;
const SESSION_MAX_MS = 30 * 24 * 3600 * 1000;
const MAX_FORM = 256 * 1024;
const sha256 = value => createHash('sha256').update(value).digest('hex');
const token = () => randomBytes(32).toString('base64url');

export const WORDS = {
  en: {
    dir: 'ltr', portal: 'Customer portal', home: 'Overview', quotes: 'Quotations', invoices: 'Invoices', documents: 'Documents', support: 'Support',
    subscription: 'Subscription', signOut: 'Sign out', other: 'العربية', signInTitle: 'Sign in to your JAKH portal',
    signInText: 'Enter the email address JAKH has for you. We will email you a sign-in link.', email: 'Email address', sendLink: 'Email me a sign-in link',
    linkSent: 'If this address has access, a sign-in link is on its way. It works once, for 20 minutes.', confirmTitle: 'Sign in', confirmText: 'Continue to your JAKH portal.',
    linkInvalid: 'This sign-in link has expired or was already used. Ask for a new one below.', welcome: name => `Welcome, ${name}`,
    yourSystem: 'Your JAKH ERP', users: 'Users', price: 'Price', perUser: 'per user', perMonth: 'per month', billing: 'Billing', status: 'Status', implementation: 'Implementation', renews: 'Current term ends',
    balance: 'Balance due', toDo: 'Waiting for you', nothing: 'Nothing is waiting for you.', acceptQuote: number => `Quotation ${number} to review`, payInvoice: number => `Invoice ${number} to pay`,
    open: 'Open', number: 'Number', date: 'Date', due: 'Due', total: 'Total', validUntil: 'Valid until', none: 'Nothing here yet.',
    statuses: { sent: 'Waiting for your answer', accepted: 'Accepted', declined: 'Declined', draft: 'Draft', paid: 'Paid', converted: 'Invoiced' }, unpaid: 'Unpaid', overdue: 'Overdue',
    accept: 'Accept this order', acceptText: (company, version) => `I accept this order${version ? ` and the JAKH Subscription Agreement (version ${version})` : ''} on behalf of ${company}, and I am authorised to do so.`,
    fullName: 'Your full name', jobTitle: 'Your job title', signHere: 'Sign here (optional)', clear: 'Clear', acceptButton: 'Accept and sign',
    decline: 'Decline', declineReason: 'Tell us why (optional)', declineButton: 'Decline this quotation', accepted: 'Thank you. The order is accepted; we will be in touch about the next steps.',
    declined: 'Thank you for letting us know.', expired: 'This quotation has expired. Ask us for a new one.', download: 'Download PDF', print: 'Print',
    agreement: 'JAKH Subscription Agreement', orders: 'Signed orders', statement: 'Statement of account', receipts: 'Payment receipts',
    newTicket: 'New request', attach: 'Attach files (optional: screenshots, PDF, Excel; up to 3, 5 MB each)', subject: 'Subject', topic: 'Topic', priority: 'Priority', message: 'Message', send: 'Send', reply: 'Reply', close: 'Close this ticket',
    ticketSent: 'Thank you. We have your message and will reply here.', notSent: 'Your message was not sent. Check it and the attachments (images, PDF, text, CSV, Excel or Word; up to 3 files, 5 MB each), then send it again.', closed: 'This ticket is closed.', you: 'You', jakh: 'JAKH',
    changeTitle: 'Change your subscription', addUsers: 'Add users', reduceUsers: 'Fewer users from the renewal', nonRenewal: 'Give notice not to renew',
    howMany: 'How many users in total?', fromDate: 'From', reason: 'Anything we should know', requestSent: 'Your request is with us. You can follow it under Support.',
    nonRenewalWarning: 'The subscription then ends at the end of the current term. Your final backup is handed to you as the agreement describes.',
    bankTitle: 'How to pay', reference: 'Please use the invoice number as the payment reference.', footer: 'Questions? Raise a request under Support.',
    team: 'Team', teamAdmin: 'Admin: can invite colleagues', teamMember: 'Member', teamRole: 'Access', inviteColleague: 'Invite a colleague',
    inviteText: 'They get an email with a sign-in link and see the same subscription, invoices, documents and support requests.', invite: 'Send the invitation',
    invited: 'The invitation is on its way.', notEmailed: 'Access was added, but the email could not be sent. Ask them to sign in with their address.', removed: 'Access removed.',
    removeAccess: 'Remove access', noAccess: 'no access', cannotInvite: 'This address cannot be invited here. Raise a request under Support and we will help.',
    lastSignIn: 'last signed in', never: 'not signed in yet', payCard: 'Pay by card', payCardText: amount => `Pay ${amount} now on Stripe's secure page. Card details never reach JAKH.`,
    paid: 'Thank you. Your card payment is being confirmed; the invoice shows as paid within a few minutes.', orTransfer: 'Or pay by bank transfer',
  },
  ar: {
    dir: 'rtl', portal: 'بوابة العملاء', home: 'نظرة عامة', quotes: 'عروض الأسعار', invoices: 'الفواتير', documents: 'المستندات', support: 'الدعم',
    subscription: 'الاشتراك', signOut: 'تسجيل الخروج', other: 'English', signInTitle: 'الدخول إلى بوابة JAKH',
    signInText: 'أدخل بريدك الإلكتروني المسجل لدى JAKH وسنرسل إليك رابط دخول.', email: 'البريد الإلكتروني', sendLink: 'أرسل لي رابط الدخول',
    linkSent: 'إذا كان لهذا البريد صلاحية الدخول فقد أُرسل إليه رابط دخول صالح لمرة واحدة خلال 20 دقيقة.', confirmTitle: 'الدخول', confirmText: 'المتابعة إلى بوابة JAKH.',
    linkInvalid: 'انتهت صلاحية رابط الدخول أو استُخدم من قبل. اطلب رابطاً جديداً أدناه.', welcome: name => `أهلاً ${name}`,
    yourSystem: 'نظام JAKH ERP الخاص بكم', users: 'المستخدمون', price: 'السعر', perUser: 'لكل مستخدم', perMonth: 'شهرياً', billing: 'الفوترة', status: 'الحالة', implementation: 'التنفيذ', renews: 'تنتهي المدة الحالية في',
    balance: 'الرصيد المستحق', toDo: 'بانتظاركم', nothing: 'لا يوجد ما ينتظركم.', acceptQuote: number => `عرض السعر ${number} للمراجعة`, payInvoice: number => `الفاتورة ${number} للسداد`,
    open: 'فتح', number: 'الرقم', date: 'التاريخ', due: 'الاستحقاق', total: 'الإجمالي', validUntil: 'صالح حتى', none: 'لا يوجد شيء بعد.',
    statuses: { sent: 'بانتظار ردكم', accepted: 'مقبول', declined: 'مرفوض', draft: 'مسودة', paid: 'مدفوعة', converted: 'صدرت فاتورتها' }, unpaid: 'غير مدفوعة', overdue: 'متأخرة',
    accept: 'قبول هذا الطلب', acceptText: (company, version) => `أوافق على هذا الطلب${version ? ` وعلى اتفاقية اشتراك JAKH (الإصدار ${version})` : ''} نيابةً عن ${company}، وأنا مخوَّل بذلك.`,
    fullName: 'الاسم الكامل', jobTitle: 'المسمى الوظيفي', signHere: 'وقِّع هنا (اختياري)', clear: 'مسح', acceptButton: 'قبول وتوقيع',
    decline: 'رفض', declineReason: 'سبب الرفض (اختياري)', declineButton: 'رفض عرض السعر', accepted: 'شكراً لكم. تم قبول الطلب وسنتواصل معكم بشأن الخطوات التالية.',
    declined: 'شكراً لإبلاغنا.', expired: 'انتهت صلاحية عرض السعر هذا. اطلبوا منا عرضاً جديداً.', download: 'تنزيل PDF', print: 'طباعة',
    agreement: 'اتفاقية اشتراك JAKH', orders: 'الطلبات الموقعة', statement: 'كشف الحساب', receipts: 'إيصالات الدفع',
    newTicket: 'طلب جديد', attach: 'إرفاق ملفات (اختياري: صور شاشة أو PDF أو Excel، حتى 3 ملفات بحجم 5 ميغابايت لكل منها)', subject: 'الموضوع', topic: 'النوع', priority: 'الأولوية', message: 'الرسالة', send: 'إرسال', reply: 'رد', close: 'إغلاق التذكرة',
    ticketSent: 'شكراً لكم. وصلتنا رسالتكم وسنرد هنا.', notSent: 'لم تُرسل رسالتكم. يرجى مراجعتها ومراجعة المرفقات (صور أو PDF أو نص أو CSV أو Excel أو Word، حتى 3 ملفات بحجم 5 ميغابايت لكل منها) ثم الإرسال مرة أخرى.', closed: 'هذه التذكرة مغلقة.', you: 'أنتم', jakh: 'JAKH',
    changeTitle: 'تعديل الاشتراك', addUsers: 'إضافة مستخدمين', reduceUsers: 'تقليل المستخدمين من التجديد', nonRenewal: 'إشعار بعدم التجديد',
    howMany: 'كم عدد المستخدمين الإجمالي؟', fromDate: 'اعتباراً من', reason: 'ملاحظات', requestSent: 'وصلنا طلبكم ويمكنكم متابعته في قسم الدعم.',
    nonRenewalWarning: 'ينتهي الاشتراك عندها بنهاية المدة الحالية، وتُسلَّم إليكم النسخة الاحتياطية النهائية كما تنص الاتفاقية.',
    bankTitle: 'طريقة الدفع', reference: 'يرجى استخدام رقم الفاتورة مرجعاً للتحويل.', footer: 'لأي استفسار، قدّموا طلباً في قسم الدعم.',
    team: 'الفريق', teamAdmin: 'مسؤول: يمكنه دعوة الزملاء', teamMember: 'عضو', teamRole: 'الصلاحية', inviteColleague: 'دعوة زميل',
    inviteText: 'يصله بريد إلكتروني برابط دخول، ويرى الاشتراك والفواتير والمستندات وطلبات الدعم نفسها.', invite: 'إرسال الدعوة',
    invited: 'تم إرسال الدعوة.', notEmailed: 'أُضيفت الصلاحية لكن تعذّر إرسال البريد. اطلبوا منه الدخول باستخدام بريده الإلكتروني.', removed: 'أُلغيت الصلاحية.',
    removeAccess: 'إلغاء الصلاحية', noAccess: 'بلا صلاحية', cannotInvite: 'لا يمكن دعوة هذا العنوان هنا. قدّموا طلباً في قسم الدعم وسنساعدكم.',
    lastSignIn: 'آخر دخول', never: 'لم يدخل بعد', payCard: 'الدفع بالبطاقة', payCardText: amount => `ادفعوا ${amount} الآن عبر صفحة Stripe الآمنة. لا تصل بيانات البطاقة إلى JAKH.`,
    paid: 'شكراً لكم. يجري تأكيد الدفع بالبطاقة، وستظهر الفاتورة مدفوعة خلال دقائق.', orTransfer: 'أو الدفع بالتحويل المصرفي',
  },
};
const AR_CATEGORIES = { question: 'استفسار', problem: 'مشكلة في النظام', request: 'طلب', billing: 'الفوترة', access: 'الدخول والمستخدمون', subscription: 'تعديل الاشتراك' };
const AR_PRIORITIES = { normal: 'عادية', high: 'عالية', urgent: 'عاجلة: العمل متوقف' };
const AR_TICKET = { new: 'جديدة', open: 'قيد المعالجة', waiting: 'بانتظار ردكم', resolved: 'تم الحل', closed: 'مغلقة' };

/** The portal account of a company contact (created when first needed; email from the contact).
 *  Only a deliberate invitation turns removed access back on: emailing a document passes
 *  { reactivate: false } and gets null for a removed account. */
export function ensurePortalUser(db, contactId, at, { reactivate = true } = {}) {
  const contact = get(db, 'SELECT * FROM contacts WHERE id = ?', contactId);
  if (!contact?.company_id || !isEmail(contact.email || '')) return null;
  const existing = get(db, 'SELECT * FROM portal_users WHERE contact_id = ?', contactId);
  if (existing) {
    const moved = existing.company_id !== contact.company_id;
    if ((!existing.active || moved) && !reactivate) return null;
    if (existing.email.toLowerCase() !== contact.email.toLowerCase() || !existing.active || moved) {
      run(db, 'UPDATE portal_users SET email = ?, name = ?, company_id = ?, active = 1 WHERE id = ?', contact.email, contact.name, contact.company_id, existing.id);
    }
    return get(db, 'SELECT * FROM portal_users WHERE id = ?', existing.id);
  }
  if (get(db, 'SELECT id FROM portal_users WHERE email = ?', contact.email)) return null;   // that address belongs to another contact's account
  const id = insert(db, 'portal_users', { company_id: contact.company_id, contact_id: contact.id, email: contact.email, name: contact.name,
    language: contact.language || 'en', active: 1, invited_at: at, created_at: at });
  return get(db, 'SELECT * FROM portal_users WHERE id = ?', id);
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
    const row = get(db, `SELECT portal_sessions.*, portal_users.id AS user_id, portal_users.name, portal_users.email, portal_users.language, portal_users.company_id, portal_users.role,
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

  function page(res, status, { lang, title, body, user = null, active = '' }) {
    const words = WORDS[lang];
    const nav = [['home', '/portal/', words.home], ['subscription', '/portal/subscription', words.subscription], ['quotes', '/portal/quotes', words.quotes],
      ['invoices', '/portal/invoices', words.invoices], ['documents', '/portal/documents', words.documents], ['support', '/portal/support', words.support],
      ...(user?.role === 'admin' ? [['team', '/portal/team', words.team]] : [])];
    const notices = user ? announcements.current(db, new Date(now()).toISOString()) : [];
    const css = files.get('/portal/portal.css')?.etag.slice(1, 11) || '';
    const js = files.get('/portal/portal.js')?.etag.slice(1, 11) || '';
    const text = `<!doctype html><html lang="${lang}" dir="${words.dir}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">`
      + `<meta name="robots" content="noindex, nofollow"><title>${String(html`${title}`)} · JAKH</title><link rel="icon" href="/icon.svg" type="image/svg+xml">`
      + `<link rel="stylesheet" href="/portal/portal.css?v=${css}"><script src="/portal/portal.js?v=${js}" defer></script></head><body>`
      + String(html`<header class="top"><a class="brand" href="/portal/"><span class="mark">J</span><span>JAKH <b>${words.portal}</b></span></a>
        ${user ? html`<span class="company"><bdi>${user.company_name}</bdi></span>` : ''}
        <a class="lang" href="/portal/lang/${lang === 'ar' ? 'en' : 'ar'}">${words.other}</a>
        ${user ? html`<form method="post" action="/portal/sign-out"><input type="hidden" name="csrf" value="${user.csrf}"><button class="link">${words.signOut}</button></form>` : ''}</header>
        ${user ? html`<nav class="nav">${nav.map(([key, href, text]) => html`<a href="${href}" ${key === active ? raw('aria-current="page"') : ''}>${text}</a>`)}</nav>` : ''}
        <main class="main">${notices.map(item => {
          const arabic = lang === 'ar' && item.title_ar;
          return html`<div class="announce announce-${item.level}" role="status"><strong>${arabic ? item.title_ar : item.title_en}</strong><p class="pre">${arabic ? item.body_ar : item.body_en}</p></div>`;
        })}${body}</main><footer class="foot">${businessSettings(db).legal_name}${user ? html` · ${words.footer}` : ''}</footer>`)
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

  // ---- Pages ------------------------------------------------------------------------------

  const money = (cents, currency) => html`<span dir="ltr" class="nowrap">${docs.money(cents, currency)}</span>`;
  // The user pack (as on the website) when the saved price is one; older prices show the rate alone.
  const priceFact = (sub, words, lang) => {
    const pack = packOf(sub.users, sub.price_cents, sub.currency);
    return html`<dt>${words.price}</dt><dd>${pack ? `${packName(pack, lang)} · ` : ''}${money(sub.price_cents, sub.currency)} ${words.perUser}</dd>`;
  };
  const day = (date, lang) => docs.docDate(date, docs.WORDS[lang]);
  const csrfField = user => html`<input type="hidden" name="csrf" value="${user.csrf}">`;

  function signInPage(res, lang, message = '', status = 200) {
    const words = WORDS[lang];
    page(res, status, { lang, title: words.signInTitle, body: html`<section class="card narrow"><h1>${words.signInTitle}</h1>
      ${message ? html`<p class="notice">${message}</p>` : html`<p>${words.signInText}</p>`}
      <form method="post" action="/portal/sign-in" class="stack"><label>${words.email}<input type="email" name="email" required autocomplete="email" dir="ltr"></label>
        <button class="button primary">${words.sendLink}</button></form></section>` });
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
      return { ...invoice, balance_cents: invoice.kind === 'invoice' ? Math.max(0, invoice.amount_cents - paid - credited) : 0,
        overdue: invoice.kind === 'invoice' && invoice.status === 'sent' && invoice.due_date && invoice.due_date < today(ctx) };
    });
  }

  function home(res, user, lang) {
    const words = WORDS[lang];
    const subs = all(db, "SELECT * FROM subscriptions WHERE company_id = ? AND status IN ('onboarding', 'active', 'paused') ORDER BY id", user.company_id);
    const waiting = [
      ...companyQuotes(user).filter(quote => quote.status === 'sent' && !quote.expired).map(quote => [words.acceptQuote(quote.number), `/portal/quotes/${quote.id}`]),
      ...companyInvoices(user).filter(invoice => invoice.kind === 'invoice' && invoice.status === 'sent').map(invoice => [words.payInvoice(invoice.number), `/portal/invoices/${invoice.id}`]),
    ];
    const balance = companyInvoices(user).filter(invoice => invoice.kind === 'invoice').reduce((total, invoice) => total + invoice.balance_cents, 0);
    page(res, 200, { lang, user, active: 'home', title: words.home, body: html`<h1>${words.welcome(user.name.split(' ')[0])}</h1>
      <div class="grid">${subs.map(sub => html`<section class="card"><h2>${words.yourSystem}</h2>
        ${sub.system_address ? html`<p><a class="button primary" href="https://${sub.system_address}" rel="noopener">${sub.system_address}</a></p>` : ''}
        <dl class="facts"><dt>${words.users}</dt><dd>${sub.users}</dd>${priceFact(sub, words, lang)}<dt>${words.perMonth}</dt><dd>${money(monthlyCents(sub.users, sub.price_cents), sub.currency)}</dd>
          <dt>${words.status}</dt><dd>${lang === 'ar' ? { onboarding: 'قيد التجهيز', active: 'فعّال', paused: 'متوقف مؤقتاً' }[sub.status] : SUBSCRIPTION_STATUSES[sub.status]}</dd>
          <dt>${words.implementation}</dt><dd>${lang === 'ar' ? { kickoff: 'الانطلاق', configuration: 'الإعداد', migration: 'ترحيل البيانات', training: 'التدريب', golive: 'التشغيل', complete: 'مكتمل' }[sub.implementation_stage] : IMPLEMENTATION_STAGES[sub.implementation_stage]}</dd>
          ${sub.term_end ? html`<dt>${words.renews}</dt><dd>${day(sub.term_end, lang)}</dd>` : ''}</dl></section>`)}
        <section class="card"><h2>${words.toDo}</h2>${waiting.length ? html`<ul class="list">${waiting.map(([text, href]) => html`<li><a href="${href}">${text}</a></li>`)}</ul>` : html`<p class="muted">${words.nothing}</p>`}
          <dl class="facts"><dt>${words.balance}</dt><dd>${money(balance, subs[0]?.currency || 'USD')}</dd></dl></section></div>` });
  }

  function quoteList(res, user, lang) {
    const words = WORDS[lang];
    const quotes = companyQuotes(user);
    page(res, 200, { lang, user, active: 'quotes', title: words.quotes, body: html`<h1>${words.quotes}</h1>${quotes.length ? html`<table class="table"><thead><tr><th>${words.number}</th><th>${words.date}</th><th>${words.validUntil}</th><th class="num">${words.total}</th><th>${words.status}</th></tr></thead>
      <tbody>${quotes.map(quote => html`<tr><td><a href="/portal/quotes/${quote.id}" dir="ltr">${quote.number}</a></td><td>${day(quote.issue_date, lang)}</td><td>${day(quote.valid_until, lang)}</td>
        <td class="num">${money(quote.totals.total_cents, quote.currency)}</td><td>${quote.expired ? words.expired.split('.')[0] : words.statuses[quote.status]}</td></tr>`)}</tbody></table>` : html`<p class="muted">${words.none}</p>`}` });
  }

  function documentBlock(type, id, words) {
    return html`<div class="doc-actions">${renderPdf ? html`<a class="button" href="/portal/documents/${type}/${id}/pdf" target="_blank" rel="noopener">${words.download}</a>` : ''}
      <button class="button" data-print>${words.print}</button></div><div class="doc"><iframe src="/portal/documents/${type}/${id}" title="${type}"></iframe></div>`;
  }

  function quotePage(res, user, lang, id, done = '') {
    const words = WORDS[lang];
    const quote = companyQuotes(user).find(item => item.id === id);
    if (!quote) return notFound(res, lang, user);
    const agreement = quote.agreement_version;
    const canAnswer = quote.status === 'sent' && !quote.expired;
    page(res, 200, { lang, user, active: 'quotes', title: quote.number, body: html`<h1 dir="ltr">${quote.number}</h1>
      ${done === 'accepted' ? html`<p class="notice good">${words.accepted}</p>` : done === 'declined' ? html`<p class="notice">${words.declined}</p>` : ''}
      ${quote.expired ? html`<p class="notice">${words.expired}</p>` : ''}
      ${documentBlock('quote', quote.id, words)}
      ${canAnswer ? html`<div class="grid"><form class="card stack" method="post" action="/portal/quotes/${quote.id}/accept">${csrfField(user)}
          <h2>${words.accept}</h2>
          <label>${words.fullName}<input name="name" required minlength="2" maxlength="100" value="${user.name}"></label>
          <label>${words.jobTitle}<input name="title" maxlength="100"></label>
          <div class="sign"><span>${words.signHere}</span><canvas data-signature width="560" height="160"></canvas><input type="hidden" name="signature"><button type="button" class="link" data-clear>${words.clear}</button></div>
          <label class="check"><input type="checkbox" name="agree" value="yes" required> <span>${words.acceptText(user.company_name, agreement)}</span></label>
          ${agreement && get(db, "SELECT id FROM legal_documents WHERE key = 'subscription_agreement' AND status = 'published'") ? html`<p><a href="/portal/documents/agreement/current" target="_blank" rel="noopener">${words.agreement}</a></p>` : ''}
          <button class="button primary">${words.acceptButton}</button></form>
        <form class="card stack" method="post" action="/portal/quotes/${quote.id}/decline">${csrfField(user)}<h2>${words.decline}</h2>
          <label>${words.declineReason}<textarea name="reason" rows="4" maxlength="2000"></textarea></label><button class="button">${words.declineButton}</button></form></div>` : ''}` });
  }

  function invoiceList(res, user, lang) {
    const words = WORDS[lang];
    const invoices = companyInvoices(user);
    const receipts = all(db, 'SELECT * FROM payments WHERE company_id = ? ORDER BY date DESC, id DESC', user.company_id);
    const kindName = invoice => (lang === 'ar' ? { invoice: 'فاتورة', proforma: 'فاتورة مبدئية', credit_note: 'إشعار دائن' } : { invoice: 'Invoice', proforma: 'Proforma', credit_note: 'Credit note' })[invoice.kind];
    page(res, 200, { lang, user, active: 'invoices', title: words.invoices, body: html`<h1>${words.invoices}</h1>
      ${invoices.length ? html`<table class="table"><thead><tr><th>${words.number}</th><th></th><th>${words.date}</th><th>${words.due}</th><th class="num">${words.total}</th><th class="num">${words.balance}</th><th>${words.status}</th></tr></thead>
        <tbody>${invoices.map(invoice => html`<tr><td><a href="/portal/invoices/${invoice.id}" dir="ltr">${invoice.number}</a></td><td>${kindName(invoice)}</td><td>${day(invoice.issue_date, lang)}</td>
          <td>${invoice.kind === 'invoice' ? day(invoice.due_date, lang) : ''}</td><td class="num">${money(invoice.amount_cents, invoice.currency)}</td>
          <td class="num">${invoice.kind === 'invoice' ? money(invoice.balance_cents, invoice.currency) : ''}</td>
          <td>${invoice.kind !== 'invoice' ? '' : invoice.status === 'paid' ? words.statuses.paid : invoice.overdue ? words.overdue : words.unpaid}</td></tr>`)}</tbody></table>` : html`<p class="muted">${words.none}</p>`}
      ${receipts.length ? html`<h2>${words.receipts}</h2><table class="table"><tbody>${receipts.map(receipt => html`<tr><td><a href="/portal/payments/${receipt.id}" dir="ltr">${receipt.number}</a></td>
        <td>${day(receipt.date, lang)}</td><td class="num">${money(receipt.amount_cents, receipt.currency)}</td></tr>`)}</tbody></table>` : ''}` });
  }

  function invoicePage(res, user, lang, id, paid = false) {
    const words = WORDS[lang];
    const invoice = companyInvoices(user).find(item => item.id === id);
    if (!invoice) return notFound(res, lang, user);
    const settings = businessSettings(db);
    const card = stripe && invoice.kind === 'invoice' && invoice.status === 'sent' && invoice.balance_cents > 0;
    page(res, 200, { lang, user, active: 'invoices', title: invoice.number, body: html`<h1 dir="ltr">${invoice.number}</h1>
      ${paid ? html`<p class="notice good">${words.paid}</p>` : ''}
      ${card && !paid ? html`<section class="card"><h2>${words.payCard}</h2><p>${words.payCardText(docs.money(invoice.balance_cents, invoice.currency))}</p>
        <p><a class="button primary" href="/portal/invoices/${invoice.id}/pay">${words.payCard}</a></p></section>` : ''}
      ${invoice.kind !== 'credit_note' && invoice.status === 'sent' && settings.bank_iban ? html`<section class="card"><h2>${card ? words.orTransfer : words.bankTitle}</h2>
        <dl class="facts">${[['Bank', settings.bank_name], ['Account', settings.bank_account_name], ['IBAN', settings.bank_iban], ['SWIFT', settings.bank_swift]].filter(([, value]) => value)
          .map(([term, value]) => html`<dt>${term}</dt><dd dir="ltr">${value}</dd>`)}</dl><p class="muted">${words.reference}</p></section>` : ''}
      ${documentBlock('invoice', invoice.id, words)}` });
  }

  function receiptPage(res, user, lang, id) {
    const words = WORDS[lang];
    const payment = get(db, 'SELECT * FROM payments WHERE id = ? AND company_id = ?', id, user.company_id);
    if (!payment) return notFound(res, lang, user);
    page(res, 200, { lang, user, active: 'invoices', title: payment.number, body: html`<h1 dir="ltr">${payment.number}</h1>${documentBlock('receipt', payment.id, words)}` });
  }

  function documentsPage(res, user, lang) {
    const words = WORDS[lang];
    const agreement = get(db, "SELECT * FROM legal_documents WHERE key = 'subscription_agreement' AND status = 'published' ORDER BY version DESC LIMIT 1");
    const orders = companyQuotes(user).filter(quote => quote.status === 'accepted');
    page(res, 200, { lang, user, active: 'documents', title: words.documents, body: html`<h1>${words.documents}</h1><div class="grid">
      <section class="card"><h2>${words.agreement}</h2>${agreement ? html`<p><a href="/portal/documents/agreement/current" target="_blank" rel="noopener">${agreement.title}, ${agreement.version}</a></p>` : html`<p class="muted">${words.none}</p>`}</section>
      <section class="card"><h2>${words.orders}</h2>${orders.length ? html`<ul class="list">${orders.map(quote => html`<li><a href="/portal/quotes/${quote.id}" dir="ltr">${quote.number}</a> · ${day(quote.decided_at, lang)}</li>`)}</ul>` : html`<p class="muted">${words.none}</p>`}</section>
      <section class="card"><h2>${words.statement}</h2><p><a href="/portal/documents/statement/${user.company_id}" target="_blank" rel="noopener">${words.statement}</a></p></section></div>` });
  }

  function subscriptionPage(res, user, lang, done = '') {
    const words = WORDS[lang];
    const subs = all(db, "SELECT * FROM subscriptions WHERE company_id = ? AND status IN ('onboarding', 'active', 'paused') ORDER BY id", user.company_id);
    page(res, 200, { lang, user, active: 'subscription', title: words.subscription, body: html`<h1>${words.subscription}</h1>
      ${done ? html`<p class="notice good">${words.requestSent}</p>` : ''}
      ${subs.length ? subs.map(sub => html`<section class="card"><dl class="facts"><dt>${words.users}</dt><dd>${sub.users}</dd>
        ${priceFact(sub, words, lang)}<dt>${words.perMonth}</dt><dd>${money(monthlyCents(sub.users, sub.price_cents), sub.currency)}</dd>
        <dt>${words.billing}</dt><dd>${lang === 'ar' ? { monthly: 'شهرياً', quarterly: 'كل ثلاثة أشهر', annual: 'سنوياً' }[sub.billing_cycle] : sub.billing_cycle}</dd>
        ${sub.term_end ? html`<dt>${words.renews}</dt><dd>${day(sub.term_end, lang)}</dd>` : ''}</dl></section>
      <form class="card stack" method="post" action="/portal/subscription/${sub.id}/request">${csrfField(user)}<h2>${words.changeTitle}</h2>
        <label class="check"><input type="radio" name="kind" value="add_users" checked> <span>${words.addUsers}</span></label>
        <label class="check"><input type="radio" name="kind" value="reduce_users"> <span>${words.reduceUsers}</span></label>
        <label class="check"><input type="radio" name="kind" value="non_renewal"> <span>${words.nonRenewal}</span></label>
        <p class="muted small">${words.nonRenewalWarning}</p>
        <label>${words.howMany}<input type="number" name="users" min="1" max="100000" inputmode="numeric"></label>
        <label>${words.fromDate}<input type="date" name="from"></label>
        <label>${words.reason}<textarea name="message" rows="3" maxlength="2000"></textarea></label>
        <button class="button primary">${words.send}</button></form>`) : html`<p class="muted">${words.none}</p>`}` });
  }

  /** The reason a customer's message was refused, in their language. */
  const refusal = (lang, error) => (lang === 'en' && error instanceof HttpError && error.status === 400 ? `${WORDS.en.notSent} ${error.message}` : WORDS[lang].notSent);

  function supportPage(res, user, lang, done = '', failed = null) {
    const words = WORDS[lang];
    const list = tickets.listTickets(ctxOf(), { status: 'all', companyId: user.company_id });
    const categories = lang === 'ar' ? AR_CATEGORIES : tickets.TICKET_CATEGORIES;
    const priorities = lang === 'ar' ? AR_PRIORITIES : tickets.TICKET_PRIORITIES;
    const kept = failed?.values || {};
    page(res, failed ? 400 : 200, { lang, user, active: 'support', title: words.support, body: html`<h1>${words.support}</h1>
      ${done ? html`<p class="notice good">${words.ticketSent}</p>` : ''}
      ${failed ? html`<p class="notice" role="alert">${failed.message}</p>` : ''}
      <div class="grid"><form class="card stack" method="post" action="/portal/support">${csrfField(user)}<h2>${words.newTicket}</h2>
        <label>${words.subject}<input name="subject" required maxlength="160" value="${kept.subject || ''}"></label>
        <label>${words.topic}<select name="category">${Object.entries(categories).filter(([key]) => key !== 'subscription').map(([key, text]) => html`<option value="${key}">${text}</option>`)}</select></label>
        <label>${words.priority}<select name="priority">${Object.entries(priorities).map(([key, text]) => html`<option value="${key}">${text}</option>`)}</select></label>
        <label>${words.message}<textarea name="body" rows="6" required maxlength="10000">${kept.body || ''}</textarea></label>
        <label>${words.attach}<input type="file" data-files multiple accept="${attachments.ACCEPT}"><input type="hidden" name="files_json"></label>
        <button class="button primary">${words.send}</button></form>
      <section class="card"><h2>${words.support}</h2>${list.length ? html`<ul class="list">${list.map(ticket => html`<li><a href="/portal/support/${ticket.id}"><bdi>${ticket.subject}</bdi></a>
        <span class="muted small"> · <span dir="ltr">${ticket.number}</span> · ${lang === 'ar' ? AR_TICKET[ticket.status] : tickets.TICKET_STATUSES[ticket.status]}</span></li>`)}</ul>` : html`<p class="muted">${words.none}</p>`}</section></div>` });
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
    page(res, failed ? 400 : 200, { lang, user, active: 'support', title: ticket.subject, body: html`<h1><bdi>${ticket.subject}</bdi></h1>
      ${failed ? html`<p class="notice" role="alert">${failed.message}</p>` : ''}
      <p class="muted"><span dir="ltr">${ticket.number}</span> · ${lang === 'ar' ? AR_TICKET[ticket.status] : tickets.TICKET_STATUSES[ticket.status]}</p>
      <ol class="thread">${messages.map(message => html`<li class="msg ${message.author}"><p class="who">${message.author === 'customer' ? message.customer_name || words.you : message.author === 'staff' ? `${message.staff_name || ''} · ${words.jakh}` : ''}
        <time>${new Date(message.created_at).toISOString().slice(0, 16).replace('T', ' ')} UTC</time></p><div class="pre" dir="auto">${message.body}</div>
        ${message.files?.length ? html`<p class="files">${message.files.map(file => html`<a href="/portal/files/${file.id}" download>${file.name}</a>`)}</p>` : ''}</li>`)}</ol>
      ${ticket.status === 'closed' ? html`<p class="notice">${words.closed}</p>` : html`<form class="card stack" method="post" action="/portal/support/${ticket.id}">${csrfField(user)}
        <label>${words.reply}<textarea name="body" rows="4" required maxlength="10000">${failed?.values?.body || ''}</textarea></label>
        <label>${words.attach}<input type="file" data-files multiple accept="${attachments.ACCEPT}"><input type="hidden" name="files_json"></label><div class="row"><button class="button primary">${words.send}</button>
        <button class="button" name="close" value="yes" formnovalidate>${words.close}</button></div></form>`}` });
  }

  function teamPage(res, user, lang, notice = '', status = 200) {
    const words = WORDS[lang];
    const people = all(db, 'SELECT id, name, email, role, active, last_login_at FROM portal_users WHERE company_id = ? ORDER BY active DESC, name COLLATE NOCASE', user.company_id);
    page(res, status, { lang, user, active: 'team', title: words.team, body: html`<h1>${words.team}</h1>
      ${notice ? html`<p class="notice" role="status">${notice}</p>` : ''}
      <div class="grid"><section class="card"><h2>${words.team}</h2><ul class="list">${people.map(person => html`<li><bdi>${person.name}</bdi>
        <span class="muted small"><span dir="ltr">${person.email}</span> · ${person.role === 'admin' ? words.teamAdmin : words.teamMember} · ${person.active
          ? (person.last_login_at ? `${words.lastSignIn} ${day(person.last_login_at.slice(0, 10), lang)}` : words.never) : words.noAccess}</span>
        ${person.id !== user.user_id && person.active ? html`<form method="post" action="/portal/team/${person.id}/remove" class="inline">${csrfField(user)}<button class="link">${words.removeAccess}</button></form>` : ''}</li>`)}</ul></section>
      <form class="card stack" method="post" action="/portal/team">${csrfField(user)}<h2>${words.inviteColleague}</h2><p class="muted">${words.inviteText}</p>
        <label>${words.fullName}<input name="name" required minlength="2" maxlength="100"></label>
        <label>${words.email}<input type="email" name="email" required maxlength="254" dir="ltr"></label>
        <label>${words.teamRole}<select name="role"><option value="member">${words.teamMember}</option><option value="admin">${words.teamAdmin}</option></select></label>
        <button class="button primary">${words.invite}</button></form></div>` });
  }

  async function inviteColleague(res, user, lang, values) {
    const words = WORDS[lang];
    const name = String(values.name || '').replace(/[\u0000-\u001f]/g, ' ').trim();
    const email = String(values.email || '').trim();
    if (limited(`invite:${user.user_id}`, 10)) return teamPage(res, user, lang, words.cannotInvite, 429);
    if (name.length < 2 || name.length > 100 || !isEmail(email)) return teamPage(res, user, lang, words.cannotInvite, 400);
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
        return get(db, 'SELECT * FROM portal_users WHERE id = ?', portalUser.id);
      });
    } catch {
      return teamPage(res, user, lang, words.cannotInvite, 400);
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
    return teamPage(res, user, lang, emailed ? words.invited : words.notEmailed);
  }

  function removeColleague(res, user, lang, id) {
    const person = get(db, 'SELECT * FROM portal_users WHERE id = ? AND company_id = ?', id, user.company_id);
    if (!person || person.id === user.user_id) return notFound(res, lang, user);
    transaction(db, () => {
      run(db, 'UPDATE portal_users SET active = 0 WHERE id = ?', id);
      run(db, 'DELETE FROM portal_sessions WHERE portal_user_id = ?', id);
      run(db, 'DELETE FROM portal_tokens WHERE portal_user_id = ?', id);
      log(ctxOf(), 'system', `${user.name} removed portal access for ${person.name}.`, { company_id: user.company_id, contact_id: person.contact_id });
    });
    return teamPage(res, user, lang, WORDS[lang].removed);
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

  function notFound(res, lang, user) {
    page(res, 404, { lang, user, title: '404', body: html`<section class="card narrow"><h1>404</h1><p><a href="/portal/">${WORDS[lang].home}</a></p></section>` });
  }

  // ---- Actions ---------------------------------------------------------------------------------

  function ownerAlert(subject, text) {
    if (!mailer || !isEmail(env.CRM_NOTIFY_TO || '')) return;
    Promise.resolve(mailer({ to: env.CRM_NOTIFY_TO, subject, text, fromName: 'JAKH CRM' })).catch(() => console.warn(JSON.stringify({ event: 'crm_owner_alert_failure' })));
  }

  async function signIn(req, res, lang) {
    const values = await form(req);
    const email = String(values.email || '').trim();
    const ip = clientIp(req);
    if (limited(`ip:${ip}`, 10) || limited(`email:${email.toLowerCase()}`, 3)) return signInPage(res, lang, WORDS[lang].linkSent);
    const user = isEmail(email) ? get(db, 'SELECT * FROM portal_users WHERE email = ? AND active = 1', email) : null;
    if (user && mailer) {
      const link = issueLink(user.id);
      const words = WORDS[user.language] || WORDS.en;
      // Not awaited: the answer must take as long for an address without access as for one with it.
      Promise.resolve().then(() => mailer({ to: user.email, subject: words.signInTitle, fromName: businessSettings(db).legal_name, replyTo: businessSettings(db).business_email || undefined,
        text: `${words.confirmText}\n\n${link}\n\n${words.linkSent}` })).catch(() => console.warn(JSON.stringify({ event: 'crm_portal_link_failure' })));
    }
    return signInPage(res, lang, WORDS[lang].linkSent);   // the same answer whether or not the address has access
  }

  function confirmPage(res, lang, value) {
    const words = WORDS[lang];
    const row = typeof value === 'string' && value.length <= 100 ? get(db, 'SELECT * FROM portal_tokens WHERE token_hash = ?', sha256(value)) : null;
    if (!row || row.used_at || row.expires_at < now()) return signInPage(res, lang, words.linkInvalid, 400);
    page(res, 200, { lang, title: words.confirmTitle, body: html`<section class="card narrow"><h1>${words.confirmTitle}</h1><p>${words.confirmText}</p>
      <form method="post" action="/portal/auth"><input type="hidden" name="t" value="${value}"><button class="button primary">${words.confirmTitle}</button></form></section>` });
  }

  async function confirm(req, res, lang) {
    const values = await form(req);
    const hash = sha256(String(values.t || ''));
    const result = transaction(db, () => {
      const row = get(db, 'SELECT * FROM portal_tokens WHERE token_hash = ?', hash);
      if (!row || row.used_at || row.expires_at < now()) return null;
      run(db, 'UPDATE portal_tokens SET used_at = ? WHERE token_hash = ?', now(), hash);
      const user = get(db, 'SELECT * FROM portal_users WHERE id = ? AND active = 1', row.portal_user_id);
      if (!user) return null;
      const value = token();
      run(db, 'DELETE FROM portal_sessions WHERE expires_at <= ?', now());
      insert(db, 'portal_sessions', { token_hash: sha256(value), portal_user_id: user.id, csrf: token(), created_at: now(), seen_at: now(), expires_at: now() + SESSION_MAX_MS });
      run(db, 'UPDATE portal_users SET last_login_at = ? WHERE id = ?', iso(ctxOf()), user.id);
      return { value, next: row.next_path && row.next_path.startsWith('/portal/') ? row.next_path : '/portal/' };
    });
    if (!result) return signInPage(res, lang, WORDS[lang].linkInvalid, 400);
    redirect(res, result.next, { 'Set-Cookie': `${cookieName}=${result.value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${SESSION_MAX_MS / 1000}${secure ? '; Secure' : ''}` });
  }

  async function acceptQuote(req, res, user, id, values) {
    const quote = companyQuotes(user).find(item => item.id === id);
    if (!quote || quote.status !== 'sent' || quote.expired) return redirect(res, `/portal/quotes/${id}`);
    const name = String(values.name || '').trim();
    const title = String(values.title || '').trim();
    if (values.agree !== 'yes' || name.length < 2 || name.length > 100 || title.length > 100 || /[\u0000-\u001f]/.test(name + title)) return redirect(res, `/portal/quotes/${id}`);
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
    });
    ownerAlert(`Quotation ${quote.number} accepted`, `${name}${title ? ` (${title})` : ''} of ${user.company_name} accepted quotation ${quote.number} online.\n\nOpen the CRM to mark the deal won and send the first invoice.`);
    return redirect(res, `/portal/quotes/${id}?done=accepted`);
  }

  async function declineQuote(req, res, user, id, values) {
    const quote = companyQuotes(user).find(item => item.id === id);
    if (!quote || quote.status !== 'sent') return redirect(res, `/portal/quotes/${id}`);
    const reason = String(values.reason || '').replace(/\r\n?/g, '\n').trim().slice(0, 2000) || null;
    const ctx = ctxOf();
    transaction(db, () => {
      run(db, "UPDATE quotes SET status = 'declined', decided_at = ?, decline_reason = ?, updated_at = ?, version = version + 1 WHERE id = ? AND status = 'sent'", iso(ctx), reason, iso(ctx), id);
      log(ctx, 'system', `Quotation ${quote.number} declined online by ${user.name}.${reason ? `\n\n${reason}` : ''}`, { company_id: quote.company_id, deal_id: quote.deal_id });
    });
    ownerAlert(`Quotation ${quote.number} declined`, `${user.name} of ${user.company_name} declined quotation ${quote.number}.${reason ? `\n\n${reason}` : ''}`);
    return redirect(res, `/portal/quotes/${id}?done=declined`);
  }

  async function newTicket(req, res, user, values, lang) {
    try {
      const { number } = tickets.createTicket(ctxOf(), { companyId: user.company_id, portalUserId: user.user_id, subject: values.subject, category: values.category,
        priority: values.priority, body: values.body, files: attachments.acceptFiles(values.files_json) });
      ownerAlert(`Support ${number}: ${String(values.subject).slice(0, 80)}`, `${user.name} of ${user.company_name} (${values.priority}):\n\n${values.body}`);
    } catch (error) {
      return supportPage(res, user, lang, '', { message: refusal(lang, error), values });
    }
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

  async function subscriptionRequest(req, res, user, id, values) {
    const sub = get(db, 'SELECT * FROM subscriptions WHERE id = ? AND company_id = ?', id, user.company_id);
    if (!sub || !Object.hasOwn(tickets.REQUEST_KINDS, values.kind)) return redirect(res, '/portal/subscription');
    const users = Number(values.users);
    const request = { kind: values.kind, subscription_id: sub.id, current_users: sub.users, users: Number.isInteger(users) && users > 0 ? users : null,
      from: /^\d{4}-\d{2}-\d{2}$/.test(values.from || '') ? values.from : null };
    const message = String(values.message || '').trim().slice(0, 2000);
    const subject = `${tickets.REQUEST_KINDS[values.kind]}${request.users ? `: ${request.users} users` : ''}`;
    const body = [`${tickets.REQUEST_KINDS[values.kind]}.`, request.users ? `Users in total: ${request.users} (now ${sub.users}).` : '', request.from ? `From: ${request.from}.` : '', message]
      .filter(Boolean).join('\n');
    const ctx = ctxOf();
    const { number } = tickets.createTicket(ctx, { companyId: user.company_id, portalUserId: user.user_id, subject, category: 'subscription', priority: 'normal', body, request });
    if (values.kind === 'non_renewal') {
      run(db, 'UPDATE subscriptions SET non_renewal_at = ?, auto_renew = 0, updated_at = ?, version = version + 1 WHERE id = ?', iso(ctx), iso(ctx), sub.id);
      log(ctx, 'system', `Notice of non-renewal given in the portal by ${user.name} (${number}).`, { company_id: user.company_id, subscription_id: sub.id });
    }
    ownerAlert(`${subject} (${user.company_name})`, `${user.name} asked through the portal (${number}):\n\n${body}`);
    return redirect(res, '/portal/subscription?done=1');
  }

  function documentResponse(res, user, type, rawId, pdf) {
    const ctx = ctxOf();
    let id = Number(rawId);
    let allowed = false;
    if (type === 'quote') allowed = Boolean(get(db, "SELECT id FROM quotes WHERE id = ? AND company_id = ? AND status IN ('sent', 'accepted', 'declined')", id, user.company_id));
    else if (type === 'invoice') allowed = Boolean(get(db, "SELECT id FROM invoices WHERE id = ? AND company_id = ? AND status != 'draft'", id, user.company_id));
    else if (type === 'receipt') allowed = Boolean(get(db, 'SELECT id FROM payments WHERE id = ? AND company_id = ?', id, user.company_id));
    else if (type === 'statement') allowed = id === user.company_id;
    else if (type === 'agreement' && rawId === 'current') {
      id = get(db, "SELECT id FROM legal_documents WHERE key = 'subscription_agreement' AND status = 'published' ORDER BY version DESC LIMIT 1")?.id;
      allowed = Boolean(id);
    }
    if (!allowed) return send(res, 404, 'Not found', { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
    return { ctx, id };
  }

  // ---- Router ---------------------------------------------------------------------------------

  return {
    issueLink,
    origin,
    async handle(req, res, url, outbox) {
      const path = url.pathname;
      const user = session(req);
      const lang = language(req, user);
      if (path === '/portal/portal.css' || path === '/portal/portal.js') return null;   // static files
      if (path.startsWith('/portal/lang/')) {
        const code = path.slice('/portal/lang/'.length);
        if (!['en', 'ar'].includes(code)) return notFound(res, lang, user);
        return redirect(res, '/portal/', { 'Set-Cookie': `jakh_portal_lang=${code}; Path=/; SameSite=Lax; Max-Age=31536000${secure ? '; Secure' : ''}` });
      }
      if (req.method === 'POST' && !sameOrigin(req, origin)) return send(res, 403, 'Forbidden', { 'Content-Type': 'text/plain; charset=utf-8' });
      if (path === '/portal/auth') return req.method === 'POST' ? confirm(req, res, lang) : confirmPage(res, lang, url.searchParams.get('t'));
      if (path === '/portal/sign-in' && req.method === 'POST') return signIn(req, res, lang);
      if (!user) return path === '/portal/' || path === '/portal' ? signInPage(res, lang) : redirect(res, '/portal/');
      let values = null;
      if (req.method === 'POST') {
        values = await form(req, path.startsWith('/portal/support') ? 24 * 1024 * 1024 : MAX_FORM).catch(() => null);
        if (!values || values.csrf !== user.csrf) return send(res, 403, 'Your session changed. Go back and try again.', { 'Content-Type': 'text/plain; charset=utf-8' });
      }
      const match = (pattern) => pattern.exec(path);
      let found;
      if (req.method === 'GET') {
        if (path === '/portal/' || path === '/portal') return home(res, user, lang);
        if (path === '/portal/quotes') return quoteList(res, user, lang);
        if ((found = match(/^\/portal\/quotes\/(\d+)$/))) return quotePage(res, user, lang, Number(found[1]), url.searchParams.get('done') || '');
        if (path === '/portal/invoices') return invoiceList(res, user, lang);
        if ((found = match(/^\/portal\/invoices\/(\d+)$/))) return invoicePage(res, user, lang, Number(found[1]), url.searchParams.get('paid') === '1');
        if ((found = match(/^\/portal\/invoices\/(\d+)\/pay$/))) return await payByCard(req, res, user, lang, Number(found[1]));
        if (path === '/portal/team' && user.role === 'admin') return teamPage(res, user, lang);
        if ((found = match(/^\/portal\/payments\/(\d+)$/))) return receiptPage(res, user, lang, Number(found[1]));
        if (path === '/portal/documents') return documentsPage(res, user, lang);
        if (path === '/portal/subscription') return subscriptionPage(res, user, lang, url.searchParams.get('done') || '');
        if (path === '/portal/support') return supportPage(res, user, lang, url.searchParams.get('done') || '');
        if ((found = match(/^\/portal\/support\/(\d+)$/))) return ticketPage(res, user, lang, Number(found[1]));
        if ((found = match(/^\/portal\/files\/(\d+)$/))) {
          const file = attachments.fileWithTicket(db, Number(found[1]));
          return attachments.download(send, res, file && file.company_id === user.company_id && !file.internal ? file : null);
        }
        if ((found = match(/^\/portal\/documents\/(quote|invoice|receipt|statement|agreement)\/(\d+|current)(\/pdf)?$/))) {
          const allowed = documentResponse(res, user, found[1], found[2], Boolean(found[3]));
          if (!allowed) return undefined;
          if (found[3]) {
            const { pdf, filename } = await outbox.pdfFor(allowed.ctx, found[1], allowed.id, renderPdf);
            return send(res, 200, pdf, { 'Content-Type': 'application/pdf', 'Content-Disposition': `inline; filename="${filename.replace(/["\\\r\n]/g, '')}"`, 'Cache-Control': 'no-store' });
          }
          return send(res, 200, outbox.documentFor(allowed.ctx, found[1], allowed.id).page('url'), {
            'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Frame-Options': 'SAMEORIGIN',
            'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'" });
        }
        return notFound(res, lang, user);
      }
      if (req.method === 'POST') {
        if (path === '/portal/sign-out') {
          run(db, 'DELETE FROM portal_sessions WHERE token_hash = ?', user.token_hash);
          return redirect(res, '/portal/', { 'Set-Cookie': `${cookieName}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0${secure ? '; Secure' : ''}` });
        }
        if ((found = match(/^\/portal\/quotes\/(\d+)\/accept$/))) return acceptQuote(req, res, user, Number(found[1]), values);
        if ((found = match(/^\/portal\/quotes\/(\d+)\/decline$/))) return declineQuote(req, res, user, Number(found[1]), values);
        if (path === '/portal/support') return newTicket(req, res, user, values, lang);
        if (path === '/portal/team' && user.role === 'admin') return inviteColleague(res, user, lang, values);
        if ((found = match(/^\/portal\/team\/(\d+)\/remove$/)) && user.role === 'admin') return removeColleague(res, user, lang, Number(found[1]));
        if ((found = match(/^\/portal\/support\/(\d+)$/))) return replyTicket(req, res, user, Number(found[1]), values, lang);
        if ((found = match(/^\/portal\/subscription\/(\d+)\/request$/))) return subscriptionRequest(req, res, user, Number(found[1]), values);
      }
      return notFound(res, lang, user);
    },
  };
}
