// JAKH CRM: website enquiry → deal → demo → proposal → customer → billing.
import {
  addDays, ago, api, centsToInput, confirmDialog, dayChip, dayState, fmtDate, fmtDateTime, fmtLongToday, html, icon, inputToCents, isoToUaeInput,
  money, openForm, plural, raw, replyChip, session, toast, todayUae, uaeInputToIso, workday,
} from './ui.js';
import { PACK_CURRENCY, PACK_MAX_USERS, PACK_RATES, USER_PACKS, listRate, packName, packOf, packTerms } from './pricing.js';

const state = { user: null, meta: null, settings: null, version: '', services: {}, team: [] };
const isAdmin = () => state.user?.role === 'admin';
const app = document.getElementById('app');
let current = null;
let keepScroll = false;
let renderToken = 0;

// ---- Labels ----------------------------------------------------------------------
const label = (group, key) => (state.meta[group] && state.meta[group][key]) || key || '';
const stageLabel = id => state.meta.stages.find(stage => stage.id === id)?.label || id;
const openStages = () => state.meta.stages.filter(stage => stage.open);
const choices = group => Object.entries(state.meta[group]);

// ---- Software prices: the website's user packs (pricing.js) -----------------------------------------
// New deals, customers and quotation lines take the pack price for their users. Saved records keep
// their price; their forms say what the pack would be.
const packSummary = currency => {
  const price = dollars => money(Math.round(dollars * 100 * PACK_RATES[currency]), currency, { exact: currency !== PACK_CURRENCY });
  return USER_PACKS.map(pack => (pack.price === null ? `${pack.name[0]} ${price(pack.rate)} per user`
    : `${pack.name[0]} from ${pack.users} users, ${price(pack.rate)} per user`)).join(' · ');
};
function packHint(users, currency, priceCents, auto) {
  if (!Object.hasOwn(PACK_RATES, currency)) return 'User packs are priced in US dollars and dirhams. Enter the agreed price per user.';
  const price = cents => money(cents, currency, { exact: currency !== PACK_CURRENCY });
  const terms = packTerms(users, currency);
  if (!terms) return `Without users: the list price, ${price(listRate(currency))} per user. Packs a month: ${packSummary(currency)}.`;
  if (terms.contact) return `More than ${PACK_MAX_USERS} users is priced on request. Enter the agreed price per user.`;
  const bigger = terms.users > users ? ` ${users} users cost less as this pack of ${terms.users}${auto ? ', so its users are filled in' : ''}.` : '';
  const saved = !auto && !(terms.users === users && terms.price_cents === priceCents) ? ' The saved price stays unless you change it.' : '';
  return `${packName(terms.pack)}: ${terms.users} users at ${price(terms.price_cents)} per user, ${price(terms.monthly_cents)} a month.${bigger}${saved}`;
}
const priceField = ({ name = 'price_cents', label = 'Price per user per month', users = null, currency = PACK_CURRENCY, price = null, auto = false, required = true } = {}) =>
  ({ name, label, type: 'money', required, help: packHint(users, currency, price, auto) });
/** Keeps a form's price in step with its users: new records take the pack, saved ones get the hint. */
function packPricing(name, data, form, { auto, users = 'users', price = 'price_cents', currency = 'currency' }) {
  const field = form.elements[price];
  if (!field) return;
  if (name === price) field.dataset.touched = '1';
  if (![users, price, currency].includes(name)) return;
  const count = data[users] ?? null;
  const code = data[currency] || state.settings.default_currency;
  if (auto && !field.dataset.touched && name !== price) {
    const terms = packTerms(count, code);
    if (terms && !terms.contact) {
      form.elements[users].value = terms.users;
      field.value = centsToInput(terms.price_cents);
    } else field.value = count === null ? centsToInput(listRate(code)) : '';
  }
  const help = form.querySelector(`[data-field="${price}"] .help`);
  if (help) help.textContent = packHint(count, code, data[price] ?? null, auto);
}
/** Changing users: a customer on the website's packs moves with them (the server does the same); an agreed price stays. */
const onPacks = sub => Boolean(packOf(sub.users, sub.price_cents, sub.currency)) || sub.price_cents === listRate(sub.currency);
function usersHint(sub, users) {
  const exact = cents => money(cents, sub.currency, { exact: true });
  const terms = packTerms(users, sub.currency);
  const now = `Now ${exact(sub.users * sub.price_cents)} a month.`;
  if (terms?.contact) return `More than ${PACK_MAX_USERS} users is priced on request: enter the agreed price per user. ${now}`;
  if (!terms) return now;
  const pack = `${packName(terms.pack)}, ${terms.users} users at ${exact(terms.price_cents)}, ${exact(terms.monthly_cents)} a month`;
  if (onPacks(sub)) return `As on the website: ${pack}${terms.users > users ? ` (${users} users would cost more)` : ''}. ${now}`;
  const total = users * sub.price_cents;
  return `The agreed price stays ${exact(sub.price_cents)} per user, ${exact(total)} a month, unless you enter another. The website's price for ${users}: ${pack}.${total > terms.monthly_cents ? ' The agreed price is higher than that.' : ''} ${now}`;
}
const packLabel = (users, priceCents, currency) => {
  const pack = packOf(users, priceCents, currency);
  return pack ? html` · ${packName(pack)}` : '';
};
const firstName = name => String(name || '').trim().split(/\s+/)[0];
const usd = cents => money(cents, 'USD');
function badge(text, tone = '') {
  return html`<span class="badge ${tone ? `badge-${tone}` : ''}">${text}</span>`;
}
const STAGE_TONE = { new: 'blue', qualified: 'blue', demo: 'teal', proposal: 'teal', negotiation: 'amber', won: 'green', lost: 'grey' };
const ENQUIRY_TONE = { new: 'amber', replied: 'blue', converted: 'green', not_fit: 'grey', spam: 'grey' };
const SUB_TONE = { onboarding: 'amber', active: 'green', paused: 'grey', cancelled: 'grey' };
const INVOICE_TONE = { draft: 'grey', sent: 'blue', paid: 'green', void: 'grey' };
const QUOTE_TONE = { draft: 'grey', sent: 'blue', accepted: 'green', declined: 'grey' };
const stageBadge = stage => badge(stageLabel(stage), STAGE_TONE[stage]);
const enquiryKind = item => (item.origin === 'email' ? 'Email' : label('enquiryKinds', item.kind));
const enquiryBadge = status => badge(label('enquiryStatuses', status), ENQUIRY_TONE[status]);
const subBadge = status => badge(label('subscriptionStatuses', status), SUB_TONE[status]);
const quoteBadge = quote => (quote.expired ? badge('Expired', 'red') : badge(label('quoteStatuses', quote.status), QUOTE_TONE[quote.status]));
const invoiceBadge = invoice => (invoice.overdue ? badge('Overdue', 'red') : badge(label('invoiceStatuses', invoice.status), INVOICE_TONE[invoice.status]));
const perMonth = (cents, currency = 'USD') => (cents ? html`${money(cents, currency)}<span class="per">/mo</span>` : html`<span class="muted">—</span>`);

function waLink(phone) {
  if (!phone) return '';
  let digits = phone.replace(/[٠-٩]/g, d => String(d.charCodeAt(0) - 0x660)).replace(/[۰-۹]/g, d => String(d.charCodeAt(0) - 0x6f0)).replace(/\D/g, '');
  if (digits.startsWith('00')) digits = digits.slice(2);
  else if (digits.startsWith('0')) digits = `971${digits.slice(1)}`;
  return digits.length >= 9 && digits.length <= 15 ? `https://wa.me/${digits}` : '';
}
function contactLinks(person) {
  const whatsapp = waLink(person.phone);
  return html`<div class="contact-links">
    ${person.email ? html`<a class="link-chip" href="mailto:${person.email}">${raw(icon('mail'))}<span>${person.email}</span></a>` : ''}
    ${person.phone ? html`<a class="link-chip" href="tel:${person.phone.replace(/\s/g, '')}">${raw(icon('phone'))}<span dir="ltr">${person.phone}</span></a>` : ''}
    ${whatsapp ? html`<a class="link-chip" href="${whatsapp}" target="_blank" rel="noopener noreferrer">${raw(icon('chat'))}<span>WhatsApp</span></a>` : ''}
  </div>`;
}
function empty(title, text, action = '') {
  return html`<div class="empty"><h3>${title}</h3><p>${text}</p>${action}</div>`;
}
function details(rows) {
  return html`<dl class="details">${rows.filter(([, value]) => value !== null && value !== undefined && value !== '' && value !== false)
    .map(([term, value]) => html`<div><dt>${term}</dt><dd>${value}</dd></div>`)}</dl>`;
}

// ---- Timeline and activity composer -------------------------------------------------
function timeline(activities, { showDeal = false } = {}) {
  if (!activities.length) return html`<p class="muted small">No history yet.</p>`;
  return html`<ol class="timeline">${activities.map(item => html`<li class="t-item t-${item.kind}">
    <div class="t-head">
      <span class="t-kind">${label('activityKinds', item.kind)}</span>
      <time datetime="${item.occurred_at}">${fmtDateTime(item.occurred_at)}</time>
      ${showDeal && item.deal_title ? html`<a class="t-deal" href="#/deals/${item.deal_id}">${item.deal_title}</a>` : ''}
      ${state.meta.loggedActivityKinds.includes(item.kind) ? html`<button class="icon-button t-delete" data-action="delete-activity" data-id="${item.id}" aria-label="Remove this entry">${raw(icon('x'))}</button>` : ''}
    </div>
    <div class="t-body" dir="auto">${item.body}</div>
  </li>`)}</ol>`;
}
function composer(link, id, placeholder = 'What happened? Call notes, an email summary, a meeting outcome…') {
  const kinds = state.meta.loggedActivityKinds;
  return html`<form class="composer" data-form="activity" data-link="${link}" data-id="${id}">
    <fieldset class="segmented" aria-label="Type">
      ${kinds.map((kind, index) => html`<label><input type="radio" name="kind" value="${kind}" ${index === 0 ? raw('checked') : ''}><span>${label('activityKinds', kind)}</span></label>`)}
    </fieldset>
    <label class="sr-only" for="composer-body">Details</label>
    <textarea id="composer-body" name="body" rows="3" maxlength="7000" required dir="auto" placeholder="${placeholder}"></textarea>
    <div class="composer-foot">
      <label class="inline-field"><span>When</span><input type="datetime-local" name="occurred_at" value="${isoToUaeInput(new Date().toISOString())}"></label>
      <button class="button button-primary" type="submit">Add to history</button>
    </div>
  </form>`;
}

// ---- Shell ------------------------------------------------------------------------------
const NAV = [
  ['today', 'Today', 'today'], ['enquiries', 'Enquiries', 'inbox'], ['pipeline', 'Pipeline', 'pipeline'], ['quotes', 'Quotations', 'quote'], ['companies', 'Companies', 'companies'],
  ['customers', 'Customers', 'customers'], ['billing', 'Billing', 'billing'], ['support', 'Support', 'chat'], ['documents', 'Documents', 'folder'], ['reports', 'Reports', 'chart'], ['settings', 'Settings', 'settings'],
];
const TABS = ['today', 'enquiries', 'pipeline', 'customers'];

function renderShell() {
  app.innerHTML = String(html`<div class="shell">
    <aside class="sidebar" id="sidebar">
      <a class="brand" href="#/today"><span class="brand-mark" aria-hidden="true">J</span><span>JAKH <b>CRM</b></span></a>
      <nav class="nav" aria-label="Main">${NAV.map(([id, text, glyph]) => html`<a href="#/${id}" data-nav="${id}">${raw(icon(glyph))}<span>${text}</span>${id === 'enquiries' ? raw('<span class="nav-count" data-badge hidden></span>') : ''}</a>`)}<a href="https://demo.jakh.net/jakh/help/training">${raw(icon('chat'))}<span>ERP Training Library</span></a></nav>
      <div class="side-foot"><span class="who" title="${state.user.email}">${state.user.name}</span>
        <button class="button button-quiet" data-action="sign-out">${raw(icon('logout'))}<span>Sign out</span></button></div>
    </aside>
    <div class="scrim" data-action="close-drawer" hidden></div>
    <div class="main">
      <header class="topbar">
        <button class="icon-button only-mobile" data-action="open-drawer" aria-label="Menu">${raw(icon('menu'))}</button>
        <h1 id="page-title">JAKH CRM</h1>
        <div class="search" role="search">
          ${raw(icon('search'))}
          <input id="search" type="search" placeholder="Search people, companies, deals" autocomplete="off" aria-label="Search" aria-controls="search-results">
          <kbd class="only-desktop">/</kbd>
          <div class="search-results" id="search-results" role="listbox" hidden></div>
        </div>
        <div class="menu-wrap">
          <button class="button button-primary" data-action="toggle-new" aria-haspopup="menu" aria-expanded="false">${raw(icon('plus'))}<span class="only-desktop">New</span></button>
          <div class="menu" role="menu" hidden>
            <button role="menuitem" data-action="new-deal">Deal</button>
            <button role="menuitem" data-action="new-quote">Quotation</button>
            <button role="menuitem" data-action="new-company">Company</button>
            <button role="menuitem" data-action="new-invoice">Invoice</button>
          </div>
        </div>
      </header>
      <main id="view" tabindex="-1"></main>
    </div>
    <nav class="tabbar" aria-label="Quick">
      ${TABS.map(id => { const [, text, glyph] = NAV.find(item => item[0] === id); return html`<a href="#/${id}" data-nav="${id}">${raw(icon(glyph))}<span>${text}</span>${id === 'enquiries' ? raw('<span class="nav-count" data-badge hidden></span>') : ''}</a>`; })}
      <button data-action="open-drawer">${raw(icon('more'))}<span>More</span></button>
    </nav>
  </div>`);
  setupSearch();
}

function setActive(section) {
  document.querySelectorAll('[data-nav]').forEach(link => {
    if (link.dataset.nav === section) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
}
function setTitle(title) {
  document.getElementById('page-title').textContent = title;
  document.title = `${title} · JAKH CRM`;
}
function openDrawer() {
  document.getElementById('sidebar').classList.add('open');
  document.querySelector('.scrim').hidden = false;
}
function closeDrawer() {
  document.getElementById('sidebar')?.classList.remove('open');
  const scrim = document.querySelector('.scrim');
  if (scrim) scrim.hidden = true;
}
async function refreshBadge() {
  try {
    const { counts } = await api('GET', '/api/enquiries?status=new');
    document.querySelectorAll('[data-badge]').forEach(item => {
      item.textContent = counts.new || '';
      item.hidden = !counts.new;
    });
  } catch { /* the page itself reports errors */ }
}

// ---- Search -----------------------------------------------------------------------------
const SEARCH_LINKS = { company: id => `#/companies/${id}`, deal: id => `#/deals/${id}`, enquiry: id => `#/enquiries/${id}`, quote: id => `#/quotes/${id}`, invoice: () => '#/billing?status=all' };
const SEARCH_TYPES = { company: 'Company', contact: 'Contact', deal: 'Deal', enquiry: 'Enquiry', quote: 'Quotation', invoice: 'Invoice' };
function setupSearch() {
  const input = document.getElementById('search');
  const box = document.getElementById('search-results');
  let timer;
  let results = [];
  const hide = () => { box.hidden = true; };
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const q = input.value.trim();
      if (q.length < 2) return hide();
      try {
        results = (await api('GET', `/api/search?q=${encodeURIComponent(q)}`)).results;
      } catch { return hide(); }
      box.innerHTML = String(results.length ? html`${results.map((item, index) => html`<a role="option" class="result" href="${item.type === 'contact' ? (item.company_id ? `#/companies/${item.company_id}` : '#/companies') : SEARCH_LINKS[item.type](item.id)}" data-index="${index}">
        <span class="result-type">${SEARCH_TYPES[item.type]}</span><span class="result-title" dir="auto">${item.title}</span>${item.detail ? html`<span class="result-detail" dir="auto">${item.detail}</span>` : ''}</a>`)}`
        : html`<p class="result-none">Nothing found for “${q}”.</p>`);
      box.hidden = false;
    }, 180);
  });
  input.addEventListener('keydown', event => {
    if (event.key === 'Escape') { input.value = ''; hide(); input.blur(); }
    if (event.key === 'Enter') { const first = box.querySelector('a.result'); if (first) { location.hash = first.getAttribute('href'); input.value = ''; hide(); } }
    if (event.key === 'ArrowDown') { event.preventDefault(); box.querySelector('a.result')?.focus(); }
  });
  box.addEventListener('click', event => { if (event.target.closest('a')) { input.value = ''; hide(); } });
  document.addEventListener('click', event => { if (!event.target.closest('.search')) hide(); });
}
document.addEventListener('keydown', event => {
  if (event.key === '/' && !event.target.closest('input, textarea, select, [contenteditable]') && !document.querySelector('dialog[open]')) {
    event.preventDefault();
    document.getElementById('search')?.focus();
  }
});

// ---- Router -------------------------------------------------------------------------------
const ROUTES = [
  [/^\/today$/, 'today', viewToday],
  [/^\/enquiries(?:\/(\d+))?$/, 'enquiries', viewEnquiries],
  [/^\/pipeline$/, 'pipeline', viewPipeline],
  [/^\/deals\/(\d+)$/, 'pipeline', viewDeal],
  [/^\/quotes$/, 'quotes', viewQuotes],
  [/^\/quotes\/(\d+)$/, 'quotes', viewQuote],
  [/^\/companies$/, 'companies', viewCompanies],
  [/^\/companies\/(\d+)$/, 'companies', viewCompany],
  [/^\/customers$/, 'customers', viewCustomers],
  [/^\/customers\/(\d+)$/, 'customers', viewCustomer],
  [/^\/billing$/, 'billing', viewBilling],
  [/^\/invoices\/(\d+)$/, 'billing', viewInvoice],
  [/^\/payments\/(\d+)$/, 'billing', viewPayment],
  [/^\/support$/, 'support', viewSupport],
  [/^\/support\/(\d+)$/, 'support', viewTicket],
  [/^\/announcements$/, 'support', viewAnnouncements],
  [/^\/documents$/, 'documents', viewLibrary],
  [/^\/reports$/, 'reports', viewReports],
  [/^\/settings$/, 'settings', viewSettings],
];
async function route() {
  const [path, search = ''] = (location.hash.replace(/^#/, '') || '/today').split('?');
  const welcome = /^\/welcome\/([A-Za-z0-9_-]{20,100})$/.exec(path);
  if (welcome) return showWelcome(welcome[1]);
  if (!state.user) return;
  const found = ROUTES.find(([pattern]) => pattern.test(path));
  if (!found) { location.replace('#/today'); return; }
  const [pattern, section, view] = found;
  const match = path.match(pattern);
  setActive(section);
  closeDrawer();
  document.querySelector('.menu')?.setAttribute('hidden', '');
  const token = ++renderToken;
  const main = document.getElementById('view');
  main.setAttribute('aria-busy', 'true');
  try {
    const result = await view({ id: match[1] ? Number(match[1]) : null, params: new URLSearchParams(search) });
    if (token !== renderToken) return;
    setTitle(result.title);
    main.innerHTML = String(result.body);
    result.after?.(main);
    if (!keepScroll) { window.scrollTo(0, 0); main.focus({ preventScroll: true }); }
  } catch (error) {
    if (token !== renderToken || error.status === 401) return;
    setTitle('Not available');
    main.innerHTML = String(empty('This page could not be opened', error.message, html`<a class="button" href="#/today">Go to Today</a>`));
  } finally {
    main.removeAttribute('aria-busy');
  }
  refreshBadge();
}
async function rerender() {
  keepScroll = true;
  try { await route(); } finally { keepScroll = false; }
}
function go(hash) {
  if (location.hash === hash) rerender(); else location.hash = hash;
}
function withParams(base, params, changes) {
  const next = new URLSearchParams(params);
  for (const [key, value] of Object.entries(changes)) { if (value) next.set(key, value); else next.delete(key); }
  const text = next.toString();
  return `${base}${text ? `?${text}` : ''}`;
}

// ---- Today -------------------------------------------------------------------------------
function kpi(href, title, value, detail, tone = '') {
  return html`<a class="kpi ${tone ? `kpi-${tone}` : ''}" href="${href}"><span class="kpi-label">${title}</span><strong class="kpi-value">${value}</strong><span class="kpi-detail">${detail}</span></a>`;
}
const FOLLOW_LINKS = { deal: id => `#/deals/${id}`, customer: id => `#/customers/${id}`, enquiry: id => `#/enquiries/${id}` };

async function viewToday() {
  const s = await api('GET', '/api/summary');
  const hour = new Date(Date.now() + 4 * 3600e3).getUTCHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const openCount = s.pipeline.reduce((total, row) => total + row.count, 0);
  const openMonthly = s.pipeline.reduce((total, row) => total + row.monthly_usd_cents, 0);
  const widest = Math.max(1, ...s.pipeline.map(row => row.count));
  const groups = [['overdue', 'Overdue'], ['today', 'Today'], ['soon', 'This week']]
    .map(([key, title]) => [title, s.followUps.filter(item => (dayState(item.date) || 'soon') === key)]).filter(([, items]) => items.length);
  const body = html`
    <section class="hello">
      <div><h2>${greeting}, ${firstName(state.user.name)}</h2><p class="muted">${fmtLongToday()} · UAE time</p></div>
      <button class="button button-primary" data-action="new-deal">${raw(icon('plus'))}<span>New deal</span></button>
    </section>
    <div class="kpis">
      ${kpi('#/enquiries?status=new', 'Replies due', s.enquiries.new.length, s.enquiries.overdue ? `${s.enquiries.overdue} overdue` : s.enquiries.new.length ? 'All within one working day' : 'Nothing waiting', s.enquiries.overdue ? 'bad' : '')}
      ${kpi('#/pipeline', 'Open pipeline', html`${usd(openMonthly)}<span class="per">/mo</span>`, plural(openCount, 'open deal'))}
      ${kpi('#/customers', 'Customers', s.customers.count, s.customers.count ? html`${usd(s.customers.monthly_usd_cents)}/mo · ${plural(s.customers.users, 'user')}` : 'Won deals become customers')}
      ${kpi('#/billing', 'Outstanding', usd(s.billing.outstanding_usd_cents), s.billing.overdue ? `${usd(s.billing.overdue_usd_cents)} overdue` : 'Nothing overdue', s.billing.overdue ? 'bad' : '')}
    </div>
    <div class="cards">
      <section class="card">
        <header class="card-head"><h3>Reply to these enquiries</h3><a href="#/enquiries">All enquiries</a></header>
        ${s.enquiries.new.length ? html`<div class="items">${s.enquiries.new.map(item => html`<a class="item" href="#/enquiries/${item.id}">
          <span class="item-main"><strong dir="auto">${item.name}</strong><span class="muted" dir="auto">${item.company || item.email} · ${enquiryKind(item)}</span></span>
          ${replyChip({ ...item, status: 'new' })}</a>`)}</div>`
          : empty('No new enquiries', 'Demo requests, contact messages and checklist requests from jakh.net arrive here.')}
      </section>
      <section class="card">
        <header class="card-head"><h3>Follow-ups</h3><a href="#/pipeline?view=list">Pipeline list</a></header>
        ${groups.length ? groups.map(([title, items]) => html`<h4 class="group-title">${title}</h4><div class="items">${items.map(item => html`<a class="item" href="${FOLLOW_LINKS[item.type](item.id)}">
          <span class="item-main"><strong dir="auto">${item.step}</strong><span class="muted" dir="auto">${item.type === 'deal' ? `${item.title} · ${item.company}` : item.type === 'customer' ? `Customer · ${item.title}` : `Enquiry · ${item.title}${item.company ? `, ${item.company}` : ''}`}</span></span>
          ${dayChip(item.date)}</a>`)}</div>`)
          : empty('Nothing due this week', 'Give every open deal a next step and a date, and it will show here when it is due.')}
      </section>
      <section class="card">
        <header class="card-head"><h3>Demos coming up</h3></header>
        ${s.demos.length ? html`<div class="items">${s.demos.map(item => html`<a class="item" href="#/deals/${item.id}">
          <span class="item-main"><strong dir="auto">${item.company}</strong><span class="muted" dir="auto">${item.title}</span></span>
          <span class="chip chip-soon">${raw(icon('calendar', 'icon icon-sm'))} ${fmtDateTime(item.demo_at)}</span></a>`)}</div>`
          : empty('No demos booked', 'Set a demo time on a deal and it appears here for the coming week.')}
      </section>
      <section class="card">
        <header class="card-head"><h3>Pipeline</h3><a href="#/pipeline">Board</a></header>
        <div class="bars">${s.pipeline.map(row => html`<a class="bar-row" href="#/pipeline">
          <span class="bar-label">${stageLabel(row.stage)}</span>
          <span class="bar-track"><span class="bar-fill" data-width="${Math.round((row.count / widest) * 100)}"></span></span>
          <span class="bar-count">${row.count}</span><span class="bar-value">${row.monthly_usd_cents ? html`${usd(row.monthly_usd_cents)}<span class="per">/mo</span>` : ''}</span></a>`)}</div>
        <p class="footnote">Monthly value = users × price per user. AED amounts are added at the 3.6725 peg.</p>
      </section>
      ${s.renewals.length ? html`<section class="card">
        <header class="card-head"><h3>Renewals in the next 60 days</h3></header>
        <div class="items">${s.renewals.map(item => html`<a class="item" href="#/customers/${item.id}">
          <span class="item-main"><strong dir="auto">${item.company}</strong><span class="muted">${item.non_renewal_at ? 'Not renewing: notice given' : item.auto_renew ? 'Renews automatically' : 'Does not renew automatically'} · notice by ${fmtDate(item.notice_deadline)}</span></span>
          ${dayChip(item.term_end)}</a>`)}</div>
      </section>` : ''}
      ${s.over_contract.length ? html`<section class="card">
        <header class="card-head"><h3>More users than contracted</h3></header>
        <div class="items">${s.over_contract.map(item => html`<a class="item" href="#/customers/${item.id}">
          <span class="item-main"><strong dir="auto">${item.company}</strong><span class="muted">${item.active_users} active, ${item.users} contracted</span></span>${badge(`+${item.active_users - item.users}`, 'red')}</a>`)}</div>
      </section>` : ''}
      ${s.support.length ? html`<section class="card">
        <header class="card-head"><h3>Support waiting on you</h3><a href="#/support">All tickets</a></header>
        <div class="items">${s.support.map(ticket => html`<a class="item" href="#/support/${ticket.id}">
          <span class="item-main"><strong dir="auto">${ticket.subject}</strong><span class="muted" dir="auto">${ticket.company} · ${ticket.number}</span></span>
          ${ticket.priority === 'normal' ? badge(TICKET_STATUS[ticket.status], TICKET_TONE[ticket.status]) : badge(TICKET_PRIORITY[ticket.priority], ticket.priority === 'urgent' ? 'red' : 'amber')}</a>`)}</div>
      </section>` : ''}
      ${s.quotes.length ? html`<section class="card">
        <header class="card-head"><h3>Quotations awaiting an answer</h3><a href="#/quotes?status=sent">All sent</a></header>
        <div class="items">${s.quotes.map(quote => html`<a class="item" href="#/quotes/${quote.id}">
          <span class="item-main"><strong dir="auto">${quote.company_name}</strong><span class="muted">${quote.number} · ${money(quote.total_cents, quote.currency)}</span></span>
          ${validChip(quote)}</a>`)}</div>
      </section>` : ''}
      ${s.withoutNextStep.length ? html`<section class="card">
        <header class="card-head"><h3>Deals without a next step</h3></header>
        <div class="items">${s.withoutNextStep.map(item => html`<a class="item" href="#/deals/${item.id}">
          <span class="item-main"><strong dir="auto">${item.company}</strong><span class="muted" dir="auto">${item.title}</span></span>${stageBadge(item.stage)}</a>`)}</div>
      </section>` : ''}
      <section class="card">
        <header class="card-head"><h3>Last 90 days</h3></header>
        <div class="funnel">
          <div><strong>${s.last90.enquiries}</strong><span>Enquiries</span></div>
          <div><strong>${s.last90.converted}</strong><span>Became deals</span></div>
          <div><strong>${s.last90.won}</strong><span>Won</span></div>
          <div><strong>${s.last90.lost}</strong><span>Lost</span></div>
        </div>
      </section>
    </div>`;
  return { title: 'Today', body, after: setBars };
}
function setBars(root) {
  root.querySelectorAll('[data-width]').forEach(item => { item.style.width = `${item.dataset.width}%`; });
}

// ---- Enquiries ----------------------------------------------------------------------------
const ENQUIRY_FILTERS = [['open', 'Open'], ['new', 'New'], ['replied', 'Replied'], ['converted', 'Converted'], ['not_fit', 'Not a fit'], ['spam', 'Spam'], ['all', 'All']];

async function viewEnquiries({ id, params }) {
  const status = params.get('status') || 'open';
  const kind = params.get('kind') || '';
  const q = params.get('q') || '';
  const [list, detail] = await Promise.all([
    api('GET', `/api/enquiries?${new URLSearchParams({ status, kind, q })}`),
    id ? api('GET', `/api/enquiries/${id}`) : null,
  ]);
  current = detail;
  const keep = params.toString() ? `?${params}` : '';
  const counts = list.counts;
  const countFor = key => key === 'open' ? (counts.new || 0) + (counts.replied || 0) : key === 'all' ? Object.values(counts).reduce((a, b) => a + b, 0) : counts[key] || 0;
  const body = html`<div class="split ${id ? 'has-detail' : ''}">
    <section class="list-pane" aria-label="Enquiries">
      <div class="filters">
        <div class="chips">${ENQUIRY_FILTERS.map(([key, text]) => html`<a class="filter ${status === key ? 'on' : ''}" href="${withParams('#/enquiries', params, { status: key === 'open' ? '' : key })}">${text} <span>${countFor(key)}</span></a>`)}</div>
        <div class="chips" aria-label="Enquiry type">
          ${[['', 'All forms · الكل'], ['sales', 'Sales · المبيعات'], ['partner', 'Partner applications · طلبات الشراكة']].map(([value, text]) =>
            html`<a class="filter ${kind === value ? 'on' : ''}" href="${withParams('#/enquiries', params, { kind: value, status: '', q: '' })}">${text}</a>`)}
        </div>
        <form class="filter-row" data-form="enquiry-filter">
          <input type="search" name="q" value="${q}" placeholder="Name, email or company" aria-label="Search enquiries">
          <select name="kind" aria-label="Form"><option value="">All forms</option><option value="sales" ${kind === 'sales' ? raw('selected') : ''}>Sales · المبيعات</option>${choices('enquiryKinds').map(([key, text]) => html`<option value="${key}" ${kind === key ? raw('selected') : ''}>${text}</option>`)}</select>
        </form>
      </div>
      ${list.enquiries.length ? html`<div class="rows">${list.enquiries.map(item => html`<a class="row ${item.id === id ? 'active' : ''}" href="#/enquiries/${item.id}${keep}">
        <span class="row-top"><strong dir="auto">${item.name}</strong><time datetime="${item.received_at}">${ago(item.received_at)}</time></span>
        <span class="row-sub" dir="auto">${item.company || item.email}</span>
        <span class="row-preview" dir="auto">${item.preview}</span>
        <span class="row-tags">${badge(enquiryKind(item), item.kind === 'demo' ? 'teal' : '')}${item.status === 'new' ? replyChip(item) : enquiryBadge(item.status)}</span>
      </a>`)}</div>` : empty(status === 'open' ? 'No open enquiries' : 'Nothing here', status === 'open' ? 'New website enquiries will appear here as soon as a visitor sends a form.' : 'Try another filter.')}
    </section>
    <section class="detail-pane">${detail ? enquiryDetail(detail, keep) : html`<div class="placeholder">${raw(icon('inbox', 'icon icon-xl'))}<p>Choose an enquiry to read it and reply.</p></div>`}</section>
  </div>`;
  return { title: detail ? detail.enquiry.name : 'Enquiries', body };
}

function replyMail(enquiry) {
  const name = firstName(enquiry.name);
  const arabic = enquiry.language === 'ar';
  if (enquiry.kind === 'partner') {
    const subject = arabic ? 'طلب الانضمام إلى برنامج شركاء JAKH' : 'Your JAKH partner application';
    const text = arabic ? `مرحباً ${name}،\n\nشكراً لاهتمامك بالانضمام إلى برنامج شركاء JAKH للإحالة.\n\n`
      : `Hello ${name},\n\nThank you for applying to the JAKH referral partner programme.\n\n`;
    return `mailto:${enquiry.email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text)}`;
  }
  const subject = arabic ? 'رسالتك إلى JAKH' : enquiry.kind === 'demo' ? 'Your JAKH ERP demo' : enquiry.kind === 'resource' ? 'Your JAKH checklist' : enquiry.kind === 'referral' ? 'JAKH ERP for your company' : 'Your message to JAKH';
  const text = arabic ? `مرحباً ${name}،\n\nشكراً لتواصلك مع JAKH.\n\n` : enquiry.kind === 'referral'
    ? `Hello ${name},\n\nOne of our partners suggested we get in touch about JAKH ERP for your company. Would a 30-minute demo be useful? Which of these times suits you?\n\n- \n- \n\n`
    : enquiry.kind === 'demo'
    ? `Hello ${name},\n\nThank you for asking for a JAKH ERP demo. The demo takes about ${state.settings.demo_minutes || 45} minutes. ${state.settings.booking_url
      ? `You can pick a time that suits you here: ${state.settings.booking_url}\n\nOr reply with a time that works for you.\n\n`
      : 'Which of these times suits you?\n\n- \n- \n\n'}`
    : `Hello ${name},\n\nThank you for contacting JAKH.\n\n`;
  return `mailto:${enquiry.email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text)}`;
}

function enquiryDetail(detail, keep) {
  const e = detail.enquiry;
  const open = e.status !== 'converted';
  return html`<article class="record">
    <a class="back only-mobile" href="#/enquiries${keep}">${raw(icon('back'))} Enquiries</a>
    <header class="record-head">
      <div><h2 dir="auto">${e.name}</h2><p class="muted" dir="auto">${e.company || 'No company given'}</p></div>
      <div class="tags">${badge(enquiryKind(e), e.kind === 'demo' ? 'teal' : '')}${enquiryBadge(e.status)}${replyChip(e)}</div>
    </header>
    <div class="actions">
      <a class="button button-primary" href="${replyMail(e)}">${raw(icon('mail'))}<span>Reply by email</span></a>
      ${e.status === 'new' ? html`<button class="button" data-action="enquiry-status" data-status="replied">${raw(icon('check'))}<span>Mark replied</span></button>` : ''}
      ${open ? html`<button class="button" data-action="enquiry-convert">Make it a deal</button>` : ''}
      ${detail.deal ? html`<a class="button" href="#/deals/${detail.deal.id}">Open deal · ${stageLabel(detail.deal.stage)}</a>` : ''}
      ${open && e.status !== 'not_fit' ? html`<button class="button button-quiet" data-action="enquiry-status" data-status="not_fit">Not a fit</button>` : ''}
      ${open && e.status !== 'spam' ? html`<button class="button button-quiet" data-action="enquiry-status" data-status="spam">Spam</button>` : ''}
      ${open && ['not_fit', 'spam'].includes(e.status) ? html`<button class="button button-quiet" data-action="enquiry-status" data-status="new">Back to new</button>` : ''}
    </div>
    ${contactLinks(e)}
    <section class="message" lang="${e.language}" dir="auto">${e.message}</section>
    ${details([
      ['Received', html`${fmtDateTime(e.received_at)} <span class="muted">(${ago(e.received_at)})</span>`],
      ['Replied', e.replied_at ? fmtDateTime(e.replied_at) : null],
      ['Role', e.role ? label('roles', e.role) : null], ['Company size', e.company_size ? label('companySizes', e.company_size) : null],
      ['Topic', e.contact_topic ? label('contactTopics', e.contact_topic) : null], ['Language', label('languages', e.language)],
      ['Known contact', detail.contact ? html`<a href="#/companies/${detail.contact.company_id}">${detail.contact.name}${detail.contact.company_name ? ` · ${detail.contact.company_name}` : ''}</a>` : null],
      ['Earlier enquiries', detail.earlier.length ? html`${detail.earlier.map(item => html`<a class="inline-link" href="#/enquiries/${item.id}">${fmtDate(item.received_at.slice(0, 10))} · ${label('enquiryKinds', item.kind)}</a>`)}` : null],
    ])}
    <form class="card form-inline" data-form="enquiry-notes">
      <div class="field"><label for="enquiry-follow">Follow up on</label><input type="date" id="enquiry-follow" name="follow_up_date" value="${e.follow_up_date || ''}"></div>
      <div class="field wide"><label for="enquiry-notes">Internal notes</label><textarea id="enquiry-notes" name="notes" rows="3" maxlength="5000" dir="auto">${e.notes || ''}</textarea></div>
      <div><button class="button" type="submit">Save notes</button></div>
    </form>
    <section class="card"><header class="card-head"><h3>History</h3></header>
      ${composer('enquiry_id', e.id, 'Log the reply you sent, a call or a WhatsApp message…')}
      ${timeline(detail.activities)}
    </section>
  </article>`;
}

async function convertEnquiry() {
  const { enquiry: e, companies: suggested } = current;
  const { companies } = await api('GET', '/api/options');
  const match = suggested.find(company => company.name.toLowerCase() === (e.company || '').toLowerCase());
  const demo = e.kind === 'demo';
  openForm({
    title: 'Make this enquiry a deal',
    intro: 'Creates the company (or uses an existing one), the contact and a deal in the pipeline. The enquiry message is kept in the deal history.',
    values: {
      company_id: match?.id || '', company_name: e.company || '', company_size: e.company_size, contact_name: e.name, contact_email: e.email,
      contact_phone: e.phone, contact_role: e.role, deal_title: `${e.company || e.name} — JAKH ERP`, deal_stage: demo ? 'demo' : 'qualified',
      deal_next_step: demo ? 'Confirm the 45-minute demo time' : 'Reply and qualify: users, current system, timeline', deal_next_step_date: workday(1),
      deal_owner_id: state.user.id, deal_price_cents: listRate(state.settings.default_currency),
    },
    fields: [
      { section: 'Company', name: 'company_id', label: 'Company', type: 'select', numeric: true, blank: 'Create a new company', options: companies.map(item => [item.id, item.name]), wide: true },
      { name: 'company_name', label: 'New company name', max: 160, help: 'Used when “Create a new company” is chosen.' },
      { name: 'company_segment', label: 'Type of contractor', type: 'select', options: state.meta.segments },
      { name: 'company_emirate', label: 'Emirate', type: 'select', options: state.meta.emirates },
      { name: 'company_size', label: 'Company size', type: 'select', options: state.meta.companySizes },
      { section: 'Contact', name: 'contact_name', label: 'Name', required: true, max: 120 },
      { name: 'contact_title', label: 'Job title', max: 120 },
      { name: 'contact_email', label: 'Email', type: 'email' },
      { name: 'contact_phone', label: 'Phone', type: 'tel' },
      { name: 'contact_role', label: 'Role', type: 'select', options: state.meta.roles },
      { section: 'Deal', name: 'deal_title', label: 'Deal name', required: true, max: 160, wide: true },
      { name: 'deal_stage', label: 'Stage', type: 'select', required: true, options: openStages().map(stage => [stage.id, stage.label]) },
      salesPersonField('deal_owner_id'),
      { name: 'deal_users', label: 'Users (estimate)', type: 'number', min: 1, max: 100000 },
      priceField({ name: 'deal_price_cents', currency: state.settings.default_currency, auto: true, required: false }),
      { name: 'deal_demo_at', label: 'Demo (UAE time)', type: 'datetime' },
      { name: 'deal_expected_close', label: 'Expected close', type: 'date' },
      { name: 'deal_next_step', label: 'Next step', type: 'textarea', rows: 2, max: 2000 },
      { name: 'deal_next_step_date', label: 'Next step date', type: 'date' },
    ],
    onChange: (name, data, form) => packPricing(name, { ...data, currency: state.settings.default_currency }, form, { auto: true, users: 'deal_users', price: 'deal_price_cents' }),
    submitLabel: 'Create deal',
    onSubmit: async values => {
      const pick = prefix => Object.fromEntries(Object.entries(values).filter(([key]) => key.startsWith(`${prefix}_`)).map(([key, value]) => [key.slice(prefix.length + 1), value]));
      const company = pick('company');
      delete company.id;
      const result = await api('POST', `/api/enquiries/${e.id}/convert`, {
        version: e.version, company_id: values.company_id, company: values.company_id ? undefined : company, contact: { ...pick('contact'), language: e.language }, deal: pick('deal'),
      });
      toast('Deal created.');
      go(`#/deals/${result.dealId}`);
    },
  });
}

// ---- Pipeline --------------------------------------------------------------------------------
function dealCard(deal) {
  return html`<a class="deal-card" href="#/deals/${deal.id}" draggable="true" data-id="${deal.id}" data-version="${deal.version}" data-stage="${deal.stage}">
    <strong dir="auto">${deal.company_name}</strong>
    <span class="muted small" dir="auto">${deal.title}</span>
    <span class="deal-money">${deal.users ? html`${plural(deal.users, 'user')} · ${perMonth(deal.monthly_cents, deal.currency)}` : html`<span class="muted">Users not set</span>`}</span>
    <span class="deal-tags">${deal.demo_at && deal.stage === 'demo' ? html`<span class="chip chip-soon">${raw(icon('calendar', 'icon icon-sm'))} ${fmtDateTime(deal.demo_at)}</span>` : ''}${dayChip(deal.next_step_date, { empty: 'No next step' })}</span>
  </a>`;
}

async function viewPipeline({ params }) {
  const mode = params.get('view') === 'list' ? 'list' : 'board';
  const stage = mode === 'list' ? params.get('stage') || 'open' : 'open';
  const q = params.get('q') || '';
  const source = params.get('source') || '';
  const owner = params.get('owner') || '';
  const { deals, closed } = await api('GET', `/api/deals?${new URLSearchParams({ stage, q, source, owner })}`);
  const monthly = deals.filter(deal => state.meta.stages.find(item => item.id === deal.stage)?.open)
    .reduce((total, deal) => total + Math.round(deal.monthly_cents / state.meta.currencies[deal.currency]), 0);
  const toolbar = html`<div class="toolbar">
    <div class="segmented-links" role="tablist">
      <a href="${withParams('#/pipeline', params, { view: '', stage: '' })}" class="${mode === 'board' ? 'on' : ''}">Board</a>
      <a href="${withParams('#/pipeline', params, { view: 'list' })}" class="${mode === 'list' ? 'on' : ''}">List</a>
    </div>
    <form class="filter-row" data-form="pipeline-filter">
      <input type="search" name="q" value="${q}" placeholder="Deal, company or contact" aria-label="Search deals">
      <select name="source" aria-label="Source"><option value="">All sources</option>${choices('sources').map(([key, text]) => html`<option value="${key}" ${source === key ? raw('selected') : ''}>${text}</option>`)}</select>
      ${state.team.length > 1 ? html`<select name="owner" aria-label="Sales Person"><option value="">Everyone's deals</option><option value="me" ${owner === 'me' ? raw('selected') : ''}>My deals</option>
        ${state.team.filter(person => person.id !== state.user.id).map(person => html`<option value="${person.id}" ${owner === String(person.id) ? raw('selected') : ''}>${person.name}</option>`)}</select>` : ''}
      ${mode === 'list' ? html`<select name="stage" aria-label="Stage">
        ${[['open', 'Open deals'], ...state.meta.stages.map(item => [item.id, item.label]), ['all', 'All deals']].map(([key, text]) => html`<option value="${key}" ${stage === key ? raw('selected') : ''}>${text}</option>`)}</select>` : ''}
    </form>
    <p class="toolbar-total">${plural(deals.length, 'deal')}${monthly ? html` · ${usd(monthly)}<span class="per">/mo</span> · ${usd(monthly * 12)}<span class="per">/yr</span>` : ''}</p>
    <button class="button button-primary" data-action="new-deal">${raw(icon('plus'))}<span>New deal</span></button>
  </div>`;
  if (mode === 'list') {
    return {
      title: 'Pipeline', body: html`${toolbar}${deals.length ? html`<div class="table-wrap"><table class="table">
        <thead><tr><th>Company</th><th>Deal</th><th>Stage</th><th>Sales Person</th><th class="num">Users</th><th class="num">Monthly</th><th>Next step</th><th>Expected close</th></tr></thead>
        <tbody>${deals.map(deal => html`<tr data-href="#/deals/${deal.id}">
          <td><a href="#/deals/${deal.id}" dir="auto"><strong>${deal.company_name}</strong></a></td><td dir="auto">${deal.title}</td><td>${stageBadge(deal.stage)}</td>
          <td dir="auto">${deal.owner_name || '—'}</td><td class="num">${deal.users ?? '—'}</td><td class="num">${perMonth(deal.monthly_cents, deal.currency)}</td>
          <td>${deal.next_step ? html`<span class="clip" dir="auto">${deal.next_step}</span> ${dayChip(deal.next_step_date)}` : html`<span class="muted">—</span>`}</td>
          <td>${deal.expected_close ? fmtDate(deal.expected_close) : html`<span class="muted">—</span>`}</td></tr>`)}</tbody></table></div>`
        : empty('No deals', 'Create a deal, or make one from a website enquiry.')}`,
    };
  }
  const body = html`${toolbar}
    <div class="board" aria-label="Pipeline board">${openStages().map(column => {
      const items = deals.filter(deal => deal.stage === column.id);
      const value = items.reduce((total, deal) => total + Math.round(deal.monthly_cents / state.meta.currencies[deal.currency]), 0);
      return html`<section class="column" data-drop="${column.id}" aria-label="${column.label}">
        <header class="column-head"><h3>${column.label}</h3><span class="count">${items.length}</span>${value ? html`<span class="column-value">${usd(value)}<span class="per">/mo</span></span>` : ''}</header>
        <div class="column-body">${items.length ? items.map(dealCard) : html`<p class="column-empty">Drag a deal here</p>`}</div>
      </section>`;
    })}</div>
    <p class="closed-links"><a href="#/pipeline?view=list&stage=won">Won (${closed.won || 0})</a> · <a href="#/pipeline?view=list&stage=lost">Lost (${closed.lost || 0})</a></p>`;
  return { title: 'Pipeline', body, after: setupBoard };
}

function setupBoard(root) {
  let dragged = null;
  root.querySelectorAll('.deal-card').forEach(card => {
    card.addEventListener('dragstart', event => { dragged = card; card.classList.add('dragging'); event.dataTransfer.effectAllowed = 'move'; event.dataTransfer.setData('text/plain', card.dataset.id); });
    card.addEventListener('dragend', () => { card.classList.remove('dragging'); root.querySelectorAll('.drop-target').forEach(item => item.classList.remove('drop-target')); });
  });
  root.querySelectorAll('[data-drop]').forEach(column => {
    column.addEventListener('dragover', event => { if (dragged) { event.preventDefault(); column.classList.add('drop-target'); } });
    column.addEventListener('dragleave', event => { if (!column.contains(event.relatedTarget)) column.classList.remove('drop-target'); });
    column.addEventListener('drop', async event => {
      event.preventDefault();
      column.classList.remove('drop-target');
      if (!dragged || dragged.dataset.stage === column.dataset.drop) return;
      const card = dragged;
      dragged = null;
      column.querySelector('.column-body').prepend(card);
      try {
        await api('PATCH', `/api/deals/${card.dataset.id}`, { version: Number(card.dataset.version), stage: column.dataset.drop });
        toast(`Moved to ${stageLabel(column.dataset.drop)}.`);
      } catch (error) { toast(error.message, 'error'); }
      rerender();
    });
  });
}

// ---- Deal -------------------------------------------------------------------------------------
async function viewDeal({ id }) {
  const d = await api('GET', `/api/deals/${id}`);
  current = d;
  const deal = d.deal;
  const isOpen = openStages().some(stage => stage.id === deal.stage);
  const step = deal.next_step;
  const body = html`<article class="record">
    <a class="back" href="#/pipeline">${raw(icon('back'))} Pipeline</a>
    <header class="record-head">
      <div><h2 dir="auto">${deal.title}</h2><p><a href="#/companies/${d.company.id}" dir="auto">${d.company.name}</a></p></div>
      <div class="tags">${stageBadge(deal.stage)}${deal.monthly_cents ? html`<span class="big-money">${perMonth(deal.monthly_cents, deal.currency)}</span>` : ''}</div>
    </header>
    <div class="actions">
      <button class="button" data-action="deal-edit">Edit</button>
      ${isOpen ? html`<button class="button button-success" data-action="deal-won">${raw(icon('check'))}<span>Won</span></button><button class="button button-quiet" data-action="deal-lost">Lost</button>` : ''}
      ${deal.stage === 'lost' ? html`<button class="button" data-action="deal-reopen">Reopen</button>` : ''}
      ${d.subscription ? html`<a class="button button-primary" href="#/customers/${d.subscription.id}">Open customer · ${label('implementationStages', d.subscription.implementation_stage)}</a>` : ''}
      ${isOpen ? html`<button class="button" data-action="quote-new" data-deal="${deal.id}">${raw(icon('quote'))}<span>New quotation</span></button>` : ''}
    </div>
    ${isOpen ? html`<ol class="stepper" aria-label="Stage">${openStages().map(stage => html`<li><button class="${stage.id === deal.stage ? 'on' : ''}" data-action="deal-stage" data-stage="${stage.id}" ${stage.id === deal.stage ? raw('aria-current="step"') : ''}>${stage.label}</button></li>`)}</ol>`
      : deal.stage === 'lost' ? html`<p class="notice">Lost ${fmtDate(deal.closed_at?.slice(0, 10))}: ${label('lostReasons', deal.lost_reason)}.</p>` : html`<p class="notice notice-good">Won ${fmtDate(deal.closed_at?.slice(0, 10))}.</p>`}
    <div class="record-grid">
      <div class="record-main">
        ${isOpen ? html`<section class="card next-step ${step ? `next-${dayState(deal.next_step_date) || 'later'}` : 'next-missing'}">
          <header class="card-head"><h3>Next step</h3>${step ? dayChip(deal.next_step_date, { empty: 'No date' }) : ''}</header>
          ${step ? html`<p class="step-text" dir="auto">${step}</p><div class="row-actions"><button class="button button-primary" data-action="deal-step-done">${raw(icon('check'))}<span>Done — what's next?</span></button><button class="button button-quiet" data-action="deal-step-edit">Change</button></div>`
            : html`<p class="muted">No next step yet. An open deal needs one, with a date.</p><button class="button button-primary" data-action="deal-step-edit">Set the next step</button>`}
        </section>` : ''}
        ${d.quotes.length ? html`<section class="card"><header class="card-head"><h3>Quotations</h3></header>${quoteItems(d.quotes)}</section>` : ''}
        <section class="card"><header class="card-head"><h3>History</h3></header>${composer('deal_id', deal.id)}${timeline(d.activities)}</section>
      </div>
      <aside class="record-side">
        <section class="card"><header class="card-head"><h3>Deal</h3></header>${details([
          ['Users', deal.users ?? 'Not set'], ['Price per user', html`${money(deal.price_cents, deal.currency, { exact: true })}<span class="per">/mo</span>${packLabel(deal.users, deal.price_cents, deal.currency)}`],
          ['Monthly', deal.monthly_cents ? money(deal.monthly_cents, deal.currency) : null], ['Yearly', deal.monthly_cents ? money(deal.monthly_cents * 12, deal.currency) : null],
          ['Implementation fee', deal.implementation_cents !== null ? money(deal.implementation_cents, deal.currency) : null],
          ['Demo', deal.demo_at ? fmtDateTime(deal.demo_at) : null], ['Expected close', deal.expected_close ? fmtDate(deal.expected_close) : null],
          ['Sales Person', d.owner?.name || 'Unassigned'], ['Source', label('sources', deal.source)], ['In this stage since', fmtDate(deal.stage_changed_at.slice(0, 10))], ['Created', fmtDate(deal.created_at.slice(0, 10))],
        ])}<p class="footnote">Google Cloud hosting is billed by Google directly and is not part of this price.</p></section>
        ${deal.demo_at && isOpen ? html`<section class="card"><header class="card-head"><h3>Demo</h3>${Date.parse(deal.demo_at) < Date.now() ? badge('Past', 'grey') : ''}</header>
          <p><strong>${fmtDateTime(deal.demo_at)}</strong>${deal.demo_minutes ? html`<span class="muted"> · ${deal.demo_minutes} min</span>` : ''}</p>
          ${deal.demo_invited_for ? (deal.demo_invited_for === deal.demo_at ? html`<p class="muted small">Calendar invitation sent ${ago(deal.demo_invited_at)}.</p>`
            : html`<p class="notice">The time changed after the invitation was sent. Send the update so their calendar moves too.</p>`) : ''}
          <div class="row-actions">${Date.parse(deal.demo_at) > Date.now() ? html`<button class="button ${deal.demo_invited_for === deal.demo_at ? '' : 'button-primary'}" data-action="demo-invite">${raw(icon('calendar'))}<span>${deal.demo_invited_for ? 'Send updated invitation' : 'Send calendar invitation'}</span></button>` : ''}
            <a class="button button-quiet" href="/api/deals/${deal.id}/demo.ics" download>Add to my calendar</a></div></section>` : ''}
        ${demoAccessCard(d)}
        <section class="card"><header class="card-head"><h3>Contact</h3>${d.contact ? '' : html`<a href="#/companies/${d.company.id}">Add on company</a>`}</header>
          ${d.contact ? html`<p><strong dir="auto">${d.contact.name}</strong>${d.contact.title ? html`<br><span class="muted" dir="auto">${d.contact.title}</span>` : ''}</p>${contactLinks(d.contact)}` : html`<p class="muted small">No main contact.</p>`}
        </section>
        ${d.enquiries.length ? html`<section class="card"><header class="card-head"><h3>Website enquiry</h3></header>${d.enquiries.map(item => html`<a class="quote" href="#/enquiries/${item.id}">
          <span class="muted small">${label('enquiryKinds', item.kind)} · ${fmtDateTime(item.received_at)}</span><span class="clip-3" dir="auto">${item.message}</span></a>`)}</section>` : ''}
        ${deal.notes ? html`<section class="card"><header class="card-head"><h3>Notes</h3></header><p class="pre" dir="auto">${deal.notes}</p></section>` : ''}
      </aside>
    </div>
  </article>`;
  return { title: d.company.name, body };
}

function demoAccessCard(d) {
  const account = d.demo_access?.[0];
  const active = account?.status === 'active' && Date.parse(account.expires_at) > Date.now();
  return html`<section class="card"><header class="card-head"><h3>Demo account</h3>${account ? (active ? badge('Active', 'green') : badge('Ended', 'grey')) : ''}</header>
    ${account ? html`<p><strong dir="auto">${account.name}</strong><br><span class="muted small">${account.email}</span></p>
      <p class="small">${active ? html`Until ${fmtDateTime(account.expires_at)} · ${account.last_login_at ? `signed in ${ago(account.last_login_at)}` : 'not signed in yet'}`
        : html`Ended ${fmtDateTime(account.ended_at || account.expires_at)}${account.last_login_at ? ` · last signed in ${ago(account.last_login_at)}` : ' · never signed in'}`}</p>
      <div class="row-actions">${active ? html`<button class="button" data-action="demo-extend" data-id="${account.id}">Extend</button>
        <button class="button button-quiet" data-action="demo-grant" data-again="1">New password</button>
        <button class="button button-quiet" data-action="demo-revoke" data-id="${account.id}">End access</button>`
        : html`<button class="button button-primary" data-action="demo-grant" data-again="1">Give access again</button>`}</div>`
      : html`<p class="muted small">After the qualification meeting, give the lead their own account on demo.jakh.net: they sign in with their email, and you pass on the password. It ends by itself after ${plural(state.settings.demo_access_days || 3, 'day')}.</p>
        ${state.settings.demo_access_configured ? html`<button class="button button-primary" data-action="demo-grant">Give demo access</button>`
          : html`<p class="notice">Not connected yet: the demo key is set on the server once (runbook, demo accounts).</p>`}`}
  </section>`;
}

const DEMO_MESSAGE = {
  en: (first, login, password, until) => `Hello ${first},\n\nHere is your JAKH ERP demo account:\nSign in: https://demo.jakh.net/web/login\nEmail: ${login}\nPassword: ${password}\nAvailable until: ${until} (UAE time)\n\nIt holds sample data only. Other demo visitors can see what you enter and everything is reset every night, so please don't enter real business information.`,
  ar: (first, login, password, until) => `مرحباً ${first}،\n\nهذا حسابكم التجريبي في JAKH ERP:\nالدخول: https://demo.jakh.net/web/login\nالبريد الإلكتروني: ${login}\nكلمة المرور: ${password}\nمتاح حتى: ${until} (بتوقيت الإمارات)\n\nيحتوي على بيانات نموذجية فقط. يمكن لزوار العرض التجريبي الآخرين رؤية ما تُدخلونه، ويُعاد ضبط كل شيء كل ليلة، لذا يرجى عدم إدخال معلومات عمل حقيقية.`,
};

function showDemoCredentials(result, name, language) {
  const message = (DEMO_MESSAGE[language] || DEMO_MESSAGE.en)(firstName(name) || name, result.login, result.password, fmtDateTime(result.expires_at));
  const dialog = openForm({
    title: 'Demo account ready',
    intro: 'The password is shown only now. Pass this message to the lead yourself (WhatsApp, email or in person).',
    fields: [{ name: 'message', label: 'Message for the lead', type: 'textarea', rows: 11, wide: true }],
    values: { message },
    submitLabel: 'Done',
    onSubmit: async () => {},
  });
  const copy = document.createElement('button');
  copy.type = 'button';
  copy.className = 'button';
  copy.textContent = 'Copy message';
  copy.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(dialog.querySelector('[name=message]').value); toast('Copied.'); } catch { dialog.querySelector('[name=message]').select(); }
  });
  dialog.querySelector('.modal-foot').prepend(copy);
}

function salesPersonField(name = 'owner_id', assignedPerson = null) {
  const options = state.team.map(person => [person.id, person.name]);
  if (assignedPerson && !state.team.some(person => person.id === assignedPerson.id)) {
    options.push([assignedPerson.id, `${assignedPerson.name} (unavailable)`]);
  }
  return { name, label: 'Sales Person', type: 'select', numeric: true, blank: 'Unassigned', options };
}

const dealFields = ({ deal, owner }) => [
  { name: 'title', label: 'Deal name', required: true, max: 160, wide: true },
  { name: 'contact_id', label: 'Main contact', type: 'select', numeric: true, options: current.contacts.map(item => [item.id, item.name]) },
  salesPersonField('owner_id', owner),
  { name: 'source', label: 'Source', type: 'select', required: true, options: state.meta.sources },
  ...(openStages().some(stage => stage.id === deal.stage) ? [
    { name: 'users', label: 'Users', type: 'number', min: 1, max: 100000 },
    priceField({ users: deal.users, currency: deal.currency, price: deal.price_cents }),
    { name: 'currency', label: 'Currency', type: 'select', required: true, options: Object.keys(state.meta.currencies).map(code => [code, code]) },
  ] : []),
  { name: 'implementation_cents', label: 'Implementation fee (one-off)', type: 'money', help: 'Leave empty until agreed.' },
  { name: 'demo_at', label: 'Demo (UAE time)', type: 'datetime' },
  { name: 'expected_close', label: 'Expected close', type: 'date' },
  { name: 'notes', label: 'Notes', type: 'textarea', rows: 5, max: 20000 },
];

// ---- Companies -------------------------------------------------------------------------------
async function viewCompanies({ params }) {
  const q = params.get('q') || '';
  const archived = params.get('archived') === '1';
  const { companies } = await api('GET', `/api/companies?${new URLSearchParams({ q, archived: archived ? '1' : '' })}`);
  const body = html`<div class="toolbar">
      <form class="filter-row" data-form="companies-filter"><input type="search" name="q" value="${q}" placeholder="Company, contact or email" aria-label="Search companies"></form>
      <a class="filter ${archived ? 'on' : ''}" href="${withParams('#/companies', params, { archived: archived ? '' : '1' })}">${archived ? 'Showing archived' : 'Show archived'}</a>
      <p class="toolbar-total">${plural(companies.length, 'company', 'companies')}</p>
      ${['admin', 'sales'].includes(state.user.role) ? html`<button class="button" data-action="import">Import CSV</button>` : ''}
      <button class="button button-primary" data-action="new-company">${raw(icon('plus'))}<span>New company</span></button>
    </div>
    ${companies.length ? html`<div class="table-wrap"><table class="table">
      <thead><tr><th>Company</th><th>Type</th><th>Emirate</th><th class="num">Contacts</th><th class="num">Open deals</th><th>Customer</th><th>Last contact</th></tr></thead>
      <tbody>${companies.map(item => html`<tr data-href="#/companies/${item.id}">
        <td><a href="#/companies/${item.id}" dir="auto"><strong>${item.name}</strong></a></td><td>${item.segment ? label('segments', item.segment) : html`<span class="muted">—</span>`}</td>
        <td>${item.emirate ? label('emirates', item.emirate) : html`<span class="muted">—</span>`}</td><td class="num">${item.contacts}</td><td class="num">${item.open_deals || html`<span class="muted">0</span>`}</td>
        <td>${item.customer_status ? subBadge(item.customer_status) : html`<span class="muted">—</span>`}</td><td>${item.last_contact ? ago(item.last_contact) : html`<span class="muted">—</span>`}</td></tr>`)}</tbody>
    </table></div>` : empty(q ? 'No companies match' : 'No companies yet', q ? 'Try another search.' : 'Companies are created when you make a deal from an enquiry, or with New company.')}`;
  return { title: 'Companies', body };
}

async function viewCompany({ id }) {
  const c = await api('GET', `/api/companies/${id}`);
  current = c;
  const company = c.company;
  const body = html`<article class="record">
    <a class="back" href="#/companies">${raw(icon('back'))} Companies</a>
    <header class="record-head">
      <div><h2 dir="auto">${company.name}</h2><p class="muted">${[company.segment && label('segments', company.segment), company.emirate && label('emirates', company.emirate), company.size && `${label('companySizes', company.size)} people`].filter(Boolean).join(' · ') || 'Add the type, emirate and size with Edit'}</p></div>
      <div class="tags">${company.archived ? badge('Archived', 'grey') : ''}${c.subscriptions[0] ? subBadge(c.subscriptions[0].status) : ''}</div>
    </header>
    <div class="actions">
      <button class="button" data-action="company-edit">Edit</button>
      <button class="button" data-action="contact-new">Add contact</button>
      <button class="button button-primary" data-action="new-deal" data-company="${company.id}">${raw(icon('plus'))}<span>New deal</span></button>
      <button class="button" data-action="quote-new" data-company="${company.id}">${raw(icon('quote'))}<span>New quotation</span></button>
      <button class="button" data-action="statement-open">Statement</button>
      <button class="button" data-action="statement-email">Email statement</button>
      <button class="button" data-action="payment-new" data-company="${company.id}">Record payment</button>
      ${c.subscriptions.length ? '' : html`<button class="button" data-action="customer-new">Add as customer</button>`}
      ${c.subscriptions.length ? html`<button class="button" data-action="new-invoice" data-company="${company.id}">New invoice</button>` : ''}
      <button class="button button-quiet" data-action="company-archive">${company.archived ? 'Restore' : 'Archive'}</button>
    </div>
    <div class="record-grid">
      <div class="record-main">
        <section class="card"><header class="card-head"><h3>Deals</h3></header>${c.deals.length ? html`<div class="items">${c.deals.map(deal => html`<a class="item" href="#/deals/${deal.id}">
          <span class="item-main"><strong dir="auto">${deal.title}</strong><span class="muted">${deal.users ? html`${plural(deal.users, 'user')} · ${perMonth(deal.monthly_cents, deal.currency)}` : 'Users not set'}</span></span>${stageBadge(deal.stage)}</a>`)}</div>` : html`<p class="muted small">No deals yet.</p>`}</section>
        ${c.subscriptions.length ? html`<section class="card"><header class="card-head"><h3>Customer</h3></header><div class="items">${c.subscriptions.map(sub => html`<a class="item" href="#/customers/${sub.id}">
          <span class="item-main"><strong>${plural(sub.users, 'user')} · ${perMonth(sub.monthly_cents, sub.currency)}</strong><span class="muted">${label('implementationStages', sub.implementation_stage)}${sub.system_address ? ` · ${sub.system_address}` : ''}</span></span>${subBadge(sub.status)}</a>`)}</div></section>` : ''}
        ${c.quotes.length ? html`<section class="card"><header class="card-head"><h3>Quotations</h3><a href="#/quotes?status=all">All quotations</a></header>${quoteItems(c.quotes)}</section>` : ''}
        ${c.invoices.length ? html`<section class="card"><header class="card-head"><h3>Invoices</h3><a href="#/billing?status=all">Billing</a></header>${invoiceTable(c.invoices, { company: false })}</section>` : ''}
        ${c.payments.length ? html`<section class="card"><header class="card-head"><h3>Payments</h3></header>${paymentTable(c.payments)}</section>` : ''}
        ${c.enquiries.length ? html`<section class="card"><header class="card-head"><h3>Website enquiries</h3></header><div class="items">${c.enquiries.map(item => html`<a class="item" href="#/enquiries/${item.id}">
          <span class="item-main"><strong dir="auto">${item.name}</strong><span class="muted">${label('enquiryKinds', item.kind)} · ${fmtDateTime(item.received_at)}</span></span>${enquiryBadge(item.status)}</a>`)}</div></section>` : ''}
        <section class="card"><header class="card-head"><h3>History</h3></header>${composer('company_id', company.id)}${timeline(c.activities, { showDeal: true })}</section>
      </div>
      <aside class="record-side">
        <section class="card"><header class="card-head"><h3>Contacts</h3><button class="link-button" data-action="contact-new">Add</button></header>
          ${c.contacts.length ? c.contacts.map(person => html`<div class="person">
            <div class="person-head"><strong dir="auto">${person.name}</strong>
              <span class="person-actions"><button class="link-button" data-action="contact-edit" data-id="${person.id}">Edit</button><button class="link-button danger" data-action="contact-delete" data-id="${person.id}">Remove</button></span></div>
            ${person.email ? html`<p class="small">${person.portal_active ? html`${badge(person.portal_main ? 'Portal: main contact' : person.portal_role === 'admin' ? 'Portal: admin' : 'Portal: member', 'teal')} <span class="muted">${person.portal_last_login ? `signed in ${ago(person.portal_last_login)}` : 'invited, not signed in yet'}${person.portal_named ? ' · support contact' : ''}</span>
              <button class="link-button" data-action="portal-invite" data-id="${person.id}">Send a new link</button>
              ${person.portal_main ? '' : html`<button class="link-button" data-action="portal-role" data-role="${person.portal_role === 'admin' ? 'member' : 'admin'}" data-id="${person.id}">${person.portal_role === 'admin' ? 'Make a member' : 'Make an admin'}</button>
                <button class="link-button" data-action="portal-role" data-role="main" data-id="${person.id}">Make the main contact</button>`}
              ${person.portal_two_step ? html`<button class="link-button" data-action="portal-role" data-role="reset_two_step" data-id="${person.id}">Reset two-step sign-in</button>` : ''}
              <button class="link-button danger" data-action="portal-revoke" data-id="${person.id}">Remove access</button>`
              : html`<button class="link-button" data-action="portal-invite" data-id="${person.id}">Invite to the customer portal</button>`}</p>` : ''}
            ${person.title || person.role ? html`<p class="muted small" dir="auto">${[person.title, person.role && label('roles', person.role)].filter(Boolean).join(' · ')}</p>` : ''}
            ${contactLinks(person)}</div>`) : html`<p class="muted small">No contacts yet.</p>`}
          ${c.contacts.some(person => person.portal_active) && !c.contacts.some(person => person.portal_active && person.portal_main) ? html`<p class="notice">Nobody is the main contact in the portal. Make one person the main contact, so that someone there can accept quotations and manage access.</p>` : ''}
        </section>
        <section class="card"><header class="card-head"><h3>Shared in the portal</h3>${isAdmin() ? html`<button class="link-button" data-action="shared-new">Add</button>` : ''}</header>
          ${c.shared.length ? html`<div class="items">${c.shared.map(item => html`<div class="item"><span class="item-main"><a href="/api/customer-documents/${item.id}" download dir="auto"><strong>${item.title}</strong></a>
            <span class="muted">${state.meta.customerDocumentKinds[item.kind]} · ${fmtDate(item.created_at.slice(0, 10))} · ${fileSize(item.size)}</span></span>${isAdmin() ? html`<button class="link-button danger" data-action="shared-delete" data-id="${item.id}">Remove</button>` : ''}</div>`)}</div>`
            : html`<p class="muted small">The signed proposal or contract belongs here: the customer then finds it under Documents.</p>`}</section>
        <section class="card"><header class="card-head"><h3>Details</h3></header>${details([
          ['Website', company.website ? html`<a href="https://${company.website}" target="_blank" rel="noopener noreferrer">${company.website}</a>` : null],
          ['Phone', company.phone ? html`<a href="tel:${company.phone.replace(/\s/g, '')}" dir="ltr">${company.phone}</a>` : null],
          ['Billing address', company.address ? html`<span class="pre" dir="auto">${company.address}</span>` : null],
          ['TRN', company.trn || null], ['VAT', label('vatTreatments', company.vat_treatment)],
          ...c.balances.filter(row => row.balance_cents || row.held_cents).map(row => [`Balance (${row.currency})`, html`${money(row.balance_cents, row.currency, { exact: true })}${row.held_cents ? html` <span class="muted">(${money(row.held_cents, row.currency, { exact: true })} held as credit)</span>` : ''}`]),
          ['Added', fmtDate(company.created_at.slice(0, 10))],
        ])}${company.notes ? html`<p class="pre" dir="auto">${company.notes}</p>` : ''}</section>
      </aside>
    </div>
  </article>`;
  return { title: company.name, body };
}

const companyFields = () => [
  { name: 'name', label: 'Company name', required: true, max: 160, wide: true },
  { name: 'segment', label: 'Type of contractor', type: 'select', options: state.meta.segments },
  { name: 'size', label: 'Company size', type: 'select', options: state.meta.companySizes },
  { name: 'emirate', label: 'Emirate', type: 'select', options: state.meta.emirates },
  { name: 'website', label: 'Website', placeholder: 'example.ae' },
  { name: 'phone', label: 'Phone', type: 'tel' },
  { name: 'address', label: 'Billing address', type: 'textarea', rows: 2, max: 500, help: 'Printed on invoices; a tax invoice needs it.' },
  { name: 'trn', label: 'Customer TRN', max: 20, help: 'If the customer is VAT-registered in the UAE.' },
  { name: 'vat_treatment', label: 'VAT', type: 'select', required: true, options: state.meta.vatTreatments },
  { name: 'notes', label: 'Notes', type: 'textarea', rows: 4, max: 20000 },
];
const contactFields = () => [
  { name: 'name', label: 'Name', required: true, max: 120 },
  { name: 'title', label: 'Job title', max: 120 },
  { name: 'role', label: 'Role', type: 'select', options: state.meta.roles },
  { name: 'language', label: 'Prefers', type: 'select', options: state.meta.languages },
  { name: 'email', label: 'Email', type: 'email' },
  { name: 'phone', label: 'Phone', type: 'tel' },
  { name: 'notes', label: 'Notes', type: 'textarea', rows: 3, max: 5000 },
];

// ---- Customers -----------------------------------------------------------------------------------
const SUB_FILTERS = [['current', 'Current'], ['onboarding', 'Onboarding'], ['active', 'Active'], ['paused', 'Paused'], ['cancelled', 'Cancelled'], ['all', 'All']];

async function viewCustomers({ params }) {
  const status = params.get('status') || 'current';
  const { subscriptions } = await api('GET', `/api/customers?status=${encodeURIComponent(status)}`);
  const billed = subscriptions.filter(sub => ['onboarding', 'active'].includes(sub.status));
  const monthly = billed.reduce((total, sub) => total + Math.round(sub.monthly_cents / state.meta.currencies[sub.currency]), 0);
  const body = html`<div class="kpis kpis-small">
      ${kpi('#/customers', 'Customers', billed.length, `${billed.filter(sub => sub.status === 'onboarding').length} onboarding`)}
      ${kpi('#/customers', 'Users', billed.reduce((total, sub) => total + sub.users, 0), 'on current subscriptions')}
      ${kpi('#/customers', 'Monthly recurring', usd(monthly), 'AED at the 3.6725 peg')}
      ${kpi('#/customers', 'Yearly recurring', usd(monthly * 12), 'monthly × 12')}
    </div>
    <div class="toolbar"><div class="chips">${SUB_FILTERS.map(([key, text]) => html`<a class="filter ${status === key ? 'on' : ''}" href="#/customers${key === 'current' ? '' : `?status=${key}`}">${text}</a>`)}</div>
      <button class="button" data-action="customer-new-any">${raw(icon('plus'))}<span>Add customer</span></button></div>
    ${subscriptions.length ? html`<div class="table-wrap"><table class="table">
      <thead><tr><th>Customer</th><th>Status</th><th>Implementation</th><th class="num">Users</th><th class="num">Monthly</th><th>System</th><th>Term ends</th><th>Next step</th><th class="num">Outstanding</th></tr></thead>
      <tbody>${subscriptions.map(sub => html`<tr data-href="#/customers/${sub.id}">
        <td><a href="#/customers/${sub.id}" dir="auto"><strong>${sub.company_name}</strong></a></td><td>${subBadge(sub.status)}</td><td>${label('implementationStages', sub.implementation_stage)}</td>
        <td class="num">${sub.users}</td><td class="num">${perMonth(sub.monthly_cents, sub.currency)}</td>
        <td>${sub.system_address ? html`<a href="https://${sub.system_address}" target="_blank" rel="noopener noreferrer">${sub.system_address}</a>` : html`<span class="muted">—</span>`}</td>
        <td>${sub.term_end ? html`${fmtDate(sub.term_end)}${sub.non_renewal_at ? html` ${badge('Ending', 'amber')}` : ''}` : html`<span class="muted">${sub.status === 'onboarding' ? 'Not active yet' : '—'}</span>`}</td><td>${dayChip(sub.next_step_date)}</td>
        <td class="num">${sub.outstanding_cents ? money(sub.outstanding_cents, sub.currency) : html`<span class="muted">—</span>`}</td></tr>`)}</tbody>
    </table></div>` : empty('No customers here', 'When you mark a deal as won, the customer and its subscription appear here.')}`;
  return { title: 'Customers', body };
}

// What the customer's system last answered to the subscription report (its AI connections follow it).
function aiConnections(sub) {
  if (!sub.usage_connected) return 'Needs automatic counts (the same key)';
  if (sub.mcp_error) return html`<span class="danger-text">${sub.mcp_error}</span>`;
  if (!sub.mcp_state) return 'Reported within ten minutes';
  if (sub.mcp_state === 'unavailable') return 'Not in their system yet (it needs the JAKH release with AI connections)';
  if (sub.mcp_state === 'open') return `Open until ${fmtDate(sub.mcp_valid_until)}`;
  return sub.mcp_status === 'active' ? `Closed: the last day, ${fmtDate(sub.mcp_valid_until)}, has passed` : 'Closed (the subscription is not active)';
}

/** The website promises the cheaper pack total, so a price above it is pointed out. */
function abovePack(sub) {
  const terms = packTerms(sub.users, sub.currency);
  return terms && !terms.contact && sub.users * sub.price_cents > terms.monthly_cents ? html`<p class="notice">${money(sub.users * sub.price_cents, sub.currency, { exact: true })} a month is more than the website's price for ${sub.users} users: ${packName(terms.pack)}, ${money(terms.monthly_cents, sub.currency, { exact: true })}.</p>` : '';
}
const hoursOf = minutes => Math.round((minutes / 60) * 100) / 100;
function lifecycleCards(c) {
  const sub = c.subscription;
  const life = c.lifecycle;
  const tick = ok => (ok ? html`<span class="tick ok">${raw(icon('check', 'icon icon-sm'))}</span>` : html`<span class="tick">–</span>`);
  const checklist = (phase, items) => {
    const groups = [...new Set(items.map(item => item.group))];
    const done = items.filter(item => item.done).length;
    return html`<section class="card"><header class="card-head"><h3>${phase === 'onboarding' ? 'Onboarding' : 'Offboarding'}</h3><span class="muted small">${done} of ${items.length} done</span></header>
      <div class="progress"><span class="bar-fill" data-width="${Math.round((done / items.length) * 100)}"></span></div>
      ${groups.map(group => html`<h4 class="group-title">${group}</h4><ol class="checklist">${items.filter(item => item.group === group).map(item => html`<li class="${item.done ? 'done' : ''}">
        <button class="check-button" data-action="task-toggle" data-phase="${phase}" data-key="${item.key}" data-done="${item.done ? '1' : ''}" ${item.automatic ? raw('disabled') : ''}
          aria-label="${item.done ? 'Mark not done' : 'Mark done'}">${item.done ? raw(icon('check', 'icon icon-sm')) : ''}</button>
        <div><p class="step-title">${item.title}${item.automatic ? html` <span class="muted small">(from the records)</span>` : ''}</p>
          ${item.help ? html`<p class="muted small">${item.help}</p>` : ''}
          ${item.commands ? html`<pre class="cmd">${item.commands.join('\n')}</pre><button class="link-button" data-action="copy-commands" data-phase="${phase}" data-key="${item.key}">Copy commands</button>` : ''}
          ${item.record ? html`<button class="link-button" data-action="tenant-record">Show the record for deploy/tenants/${life.tenant}.json</button>` : ''}
          ${item.done_at ? html`<p class="muted small">Done ${fmtDate(item.done_at.slice(0, 10))}${item.note ? ` · ${item.note}` : ''}</p>` : ''}</div></li>`)}</ol>`)}</section>`;
  };
  return html`
    ${sub.status === 'onboarding' || sub.status === 'paused' ? html`<section class="card activation"><header class="card-head"><h3>Activate the subscription</h3></header>
      <ul class="plain">${[['Order accepted', life.checks.order], ['First invoice paid', life.checks.payment]].map(([text, ok]) => html`<li>${tick(ok)} ${text}</li>`)}</ul>
      <p class="muted small">Activation starts the commercial term. It requires an accepted order and a fully paid first invoice linked to this subscription. It does not provision an ERP database.</p>
      <button class="button button-primary" data-action="customer-activate" ${life.checks.order && life.checks.payment ? '' : raw('disabled')}>Activate</button>
      ${isAdmin() ? html`<button class="button" data-action="customer-activate-exception">Approve activation exception</button>` : ''}</section>` : ''}
    <section class="card"><header class="card-head"><h3>Term and renewal</h3>${life.renewal_due ? badge('Renewal due soon', 'amber') : ''}</header>${details([
      ['Term', sub.term_end ? `${sub.term_months} months` : 'Starts at activation'], ['Started', sub.start_date ? fmtDate(sub.start_date) : null],
      ['Current term ends', sub.term_end ? fmtDate(sub.term_end) : null], ['Notice deadline', life.notice_deadline ? fmtDate(life.notice_deadline) : null],
      ['Renews automatically', sub.non_renewal_at ? 'No: notice of non-renewal given' : sub.auto_renew ? 'Yes' : 'No'],
      ['Notice given', sub.non_renewal_at ? `${fmtDateTime(sub.non_renewal_at)}${sub.notice_by ? ` by ${sub.notice_by}, in the portal` : ''}` : null],
      ['Price from the renewal', sub.next_price_cents !== null ? html`${money(sub.next_price_cents, sub.currency, { exact: true })} per user` : null],
      ['Renewal email', sub.renewal_mailed_for && sub.renewal_mailed_for === sub.term_end ? 'Sent to the customer' : null]])}
      <div class="row-actions">
        ${sub.term_end && !sub.non_renewal_at ? html`<button class="button" data-action="customer-renew">Renew for another ${sub.term_months} months</button>` : ''}
        ${sub.status === 'active' && sub.term_end && sub.auto_renew && !sub.non_renewal_at ? html`<button class="button button-quiet" data-action="customer-price">${sub.next_price_cents !== null ? 'Change or withdraw the new price' : 'New price from the renewal'}</button>` : ''}
        ${!sub.non_renewal_at ? html`<button class="button button-quiet" data-action="customer-autorenew">${sub.auto_renew ? 'Turn auto-renewal off' : 'Turn auto-renewal on'}</button>
          <button class="button button-quiet" data-action="customer-notice">Record notice of non-renewal</button>`
          : html`<button class="button button-quiet" data-action="customer-withdraw">Withdraw the notice</button>`}
        ${sub.status !== 'cancelled' && sub.non_renewal_at ? html`<button class="button button-quiet danger" data-action="customer-end">End the subscription</button>` : ''}
      </div></section>
    <section class="card"><header class="card-head"><h3>Users</h3>${life.over_contract ? badge('Over contract', 'red') : ''}</header>${details([
      ['Contracted', sub.users], ['Last count', life.latest_usage ? `${life.latest_usage.active_users} active on ${fmtDate(life.latest_usage.date)}${life.latest_usage.source === 'automatic' ? ' (automatic)' : ''}` : 'Not recorded yet'],
      ['Automatic count', sub.usage_connected ? (sub.usage_error ? html`<span class="danger-text">${sub.usage_error}</span>` : sub.usage_checked_at ? `Daily; last checked ${ago(sub.usage_checked_at)}` : 'Connected; not checked yet') : 'Not connected'],
      ['AI connections', aiConnections(sub)]])}
      ${abovePack(sub)}${life.over_contract ? html`<p class="notice">${life.latest_usage.active_users - sub.users} more active users than contracted. Change the users to invoice them pro rata, or agree it with the customer.</p>` : ''}
      <div class="row-actions"><button class="button" data-action="customer-usage">Record the user count</button><button class="button button-primary" data-action="customer-users">Change users</button></div>
      <div class="row-actions">${sub.usage_connected ? html`<button class="button button-quiet" data-action="usage-check">Check now</button><button class="button button-quiet" data-action="usage-connect">New key</button>
        <button class="button button-quiet" data-action="usage-disconnect">Disconnect</button>` : html`<button class="button button-quiet" data-action="usage-connect">Connect automatic counts</button>`}</div>
      <p class="muted small">Automatic counts ask the customer's JAKH ERP once a day how many people can sign in (no names). Or count them yourself in their system (Settings → Users).
        With the same key, their system's AI connections are told the subscription state: open while it is Active and paid, closed when it is paused or ended (within ten minutes of a change, and daily).</p></section>
    <section class="card"><header class="card-head"><h3>Milestones</h3><span class="row-buttons">${c.milestones.length ? '' : html`<button class="link-button" data-action="milestones-standard">Add the standard six</button>`}<button class="link-button" data-action="milestone-new">Add one</button></span></header>
      ${c.milestones.length ? html`<div class="items">${c.milestones.map(item => html`<div class="item"><span class="item-main"><strong dir="auto">${item.title_en}</strong>
        <span class="muted">${[item.due_date && `planned ${fmtDate(item.due_date)}`, item.status === 'accepted' && `accepted ${fmtDate(item.accepted_at.slice(0, 10))} by ${item.accepted_by}${item.accepted_ip ? ' in the portal' : ''}`, item.answer_by && `the customer answers by ${fmtDate(item.answer_by)}`].filter(Boolean).join(' · ')}</span></span>
        <span class="row-tags">${badge(state.meta.milestoneStatuses[item.status], { planned: 'grey', in_progress: 'blue', ready: 'amber', accepted: 'green' }[item.status])}</span>
        ${item.accepted_ip ? '' : html`<span class="row-buttons"><button class="link-button" data-action="milestone-edit" data-id="${item.id}">Change</button>${item.status === 'accepted' ? '' : html`<button class="link-button danger" data-action="milestone-delete" data-id="${item.id}">Remove</button>`}</span>`}</div>`)}</div>`
        : html`<p class="muted small">The customer sees these under Project, with their dates, and accepts each one there when you mark it ready.</p>`}</section>
    <section class="card"><header class="card-head"><h3>Yearly maintenance</h3>${c.maintenance ? html`<button class="link-button" data-action="hours-new">Record hours</button>` : ''}</header>
      ${c.maintenance ? html`<p>${hoursOf(c.maintenance.used)} of ${hoursOf(c.maintenance.total)} hours used, ${hoursOf(c.maintenance.left)} left <span class="muted">(${fmtDate(c.maintenance.from)} to ${fmtDate(c.maintenance.to)})</span></p>
        ${c.maintenance.entries.length ? html`<div class="items">${c.maintenance.entries.map(row => html`<div class="item"><span class="item-main"><strong dir="auto">${row.description}</strong><span class="muted">${fmtDate(row.date)} · ${plural(hoursOf(row.minutes), 'hour')}</span></span>
          <button class="link-button danger" data-action="hours-delete" data-id="${row.id}">Remove</button></div>`)}</div>` : ''}` : html`<p class="muted small">No maintenance hours on this subscription. Set the hours a year with Edit; the customer then sees what is used and left.</p>`}</section>
    <section class="card"><header class="card-head"><h3>Monthly service notes</h3><button class="link-button" data-action="note-new">Write a note</button></header>
      ${c.notes.length ? html`<div class="items">${c.notes.map(item => html`<div class="item"><span class="item-main"><strong>${monthLabel(item.month, true)}</strong><span class="muted" dir="auto">${[item.availability, item.hosting_cost].filter(Boolean).join(' · ')}</span></span>
        <button class="link-button" data-action="note-edit" data-id="${item.id}">Change</button></div>`)}</div>` : html`<p class="muted small">Due within the first 5 working days of each month: availability, backups, storage and hosting cost. Hours and support requests are added by themselves.</p>`}</section>
    ${checklist('onboarding', life.tasks.onboarding)}
    ${sub.non_renewal_at || sub.status === 'cancelled' ? checklist('offboarding', life.tasks.offboarding) : ''}`;
}

async function viewCustomer({ id }) {
  const c = await api('GET', `/api/customers/${id}`);
  current = c;
  const sub = c.subscription;
  const stages = Object.entries(state.meta.implementationStages);
  const body = html`<article class="record">
    <a class="back" href="#/customers">${raw(icon('back'))} Customers</a>
    <header class="record-head">
      <div><h2 dir="auto"><a href="#/companies/${c.company.id}">${c.company.name}</a></h2><p class="muted">${plural(sub.users, 'user')} · ${label('billingCycles', sub.billing_cycle)} billing${sub.start_date ? ` · since ${fmtDate(sub.start_date)}` : ''}</p></div>
      <div class="tags">${subBadge(sub.status)}<span class="big-money">${perMonth(sub.monthly_cents, sub.currency)}</span></div>
    </header>
    <div class="actions">
      <button class="button" data-action="customer-edit">Edit</button>
      <button class="button button-primary" data-action="customer-invoice">Invoice the next period${sub.billed_until ? '' : ''}</button>
      <button class="button" data-action="new-invoice" data-company="${c.company.id}">Other invoice</button>
      ${sub.system_address ? html`<a class="button" href="https://${sub.system_address}" target="_blank" rel="noopener noreferrer">${raw(icon('link'))}<span>${sub.system_address}</span></a>` : ''}
    </div>
    <ol class="stepper" aria-label="Implementation">${stages.map(([key, text]) => html`<li><button class="${key === sub.implementation_stage ? 'on' : ''}" data-action="impl-stage" data-stage="${key}" ${key === sub.implementation_stage ? raw('aria-current="step"') : ''}>${text}</button></li>`)}</ol>
    <div class="record-grid">
      <div class="record-main">
        <section class="card next-step ${sub.next_step ? `next-${dayState(sub.next_step_date) || 'later'}` : 'next-missing'}">
          <header class="card-head"><h3>Next step</h3>${sub.next_step ? dayChip(sub.next_step_date, { empty: 'No date' }) : ''}</header>
          ${sub.next_step ? html`<p class="step-text" dir="auto">${sub.next_step}</p><div class="row-actions"><button class="button button-primary" data-action="customer-step-done">${raw(icon('check'))}<span>Done — what's next?</span></button><button class="button button-quiet" data-action="customer-step-edit">Change</button></div>`
            : html`<p class="muted">No next step. Kick-off, data migration, training and go-live each need one.</p><button class="button button-primary" data-action="customer-step-edit">Set the next step</button>`}
        </section>
        ${lifecycleCards(c)}
        <section class="card"><header class="card-head"><h3>Invoices</h3></header>${c.invoices.length ? invoiceTable(c.invoices, { company: false }) : html`<p class="muted small">No invoices yet.</p>`}</section>
        <section class="card"><header class="card-head"><h3>History</h3></header>${composer('subscription_id', sub.id)}${timeline(c.activities)}</section>
      </div>
      <aside class="record-side">
        <section class="card"><header class="card-head"><h3>Subscription</h3></header>${details([
          ['Users', sub.users], ['Price per user', html`${money(sub.price_cents, sub.currency, { exact: true })}<span class="per">/mo</span>${packLabel(sub.users, sub.price_cents, sub.currency)}`],
          ['Monthly', money(sub.monthly_cents, sub.currency)], ['Yearly', money(sub.monthly_cents * 12, sub.currency)],
          ['Billing', label('billingCycles', sub.billing_cycle)], ['Per invoice', money(sub.monthly_cents * state.meta.cycleMonths[sub.billing_cycle], sub.currency)],
          ['Started', sub.start_date ? fmtDate(sub.start_date) : null], ['Invoiced up to', sub.billed_until ? fmtDate(sub.billed_until) : 'Nothing invoiced yet'],
          ['Go-live target', sub.go_live_target ? fmtDate(sub.go_live_target) : null],
          ['Won deal', c.deal ? html`<a href="#/deals/${c.deal.id}" dir="auto">${c.deal.title}</a>` : null],
        ])}${sub.notes ? html`<p class="pre" dir="auto">${sub.notes}</p>` : ''}</section>
        <section class="card"><header class="card-head"><h3>Contacts</h3><a href="#/companies/${c.company.id}">Company</a></header>
          ${c.contacts.length ? c.contacts.map(person => html`<div class="person"><strong dir="auto">${person.name}</strong>${person.title ? html`<p class="muted small" dir="auto">${person.title}</p>` : ''}${contactLinks(person)}</div>`) : html`<p class="muted small">No contacts.</p>`}
        </section>
      </aside>
    </div>
  </article>`;
  return { title: c.company.name, body, after: setBars };
}

const subscriptionFields = ({ withStatus = true, values = {}, auto = false } = {}) => [
  ...(withStatus ? [{ name: 'status', label: 'Status', type: 'select', required: true, options: Object.entries(state.meta.subscriptionStatuses).filter(([key]) => key !== 'active' || current?.subscription?.status === 'active') }] : []),
  { name: 'implementation_stage', label: 'Implementation', type: 'select', required: true, options: state.meta.implementationStages },
  { name: 'users', label: 'Users', type: 'number', required: true, min: 1, max: 100000 },
  priceField({ users: values.users ?? null, currency: values.currency || state.settings.default_currency, price: values.price_cents ?? null, auto }),
  { name: 'currency', label: 'Currency', type: 'select', required: true, options: Object.keys(state.meta.currencies).map(code => [code, code]) },
  { name: 'billing_cycle', label: 'Billing', type: 'select', required: true, options: state.meta.billingCycles },
  { name: 'start_date', label: 'Subscription start', type: 'date' },
  { name: 'go_live_target', label: 'Go-live target', type: 'date' },
  { name: 'amc_hours', label: 'Maintenance hours a year', type: 'number', min: 0, max: 2000, help: 'Empty: none. The customer sees the hours used and left.' },
  { name: 'system_address', label: 'System address', placeholder: 'customer.jakh.net', wide: true },
  { name: 'notes', label: 'Notes', type: 'textarea', rows: 3, max: 20000 },
];

// ---- Documents: preview, print, PDF, email -------------------------------------------------------
function documentFrame(type, id) {
  return html`<div class="doc-frame"><iframe src="/api/documents/${type}/${id}?at=${Date.now()}" title="Document preview" data-doc="${type}"></iframe></div>`;
}
function fitFrames(root) {
  root.querySelectorAll('.doc-frame iframe').forEach(frame => frame.addEventListener('load', () => {
    try { frame.style.height = `${frame.contentDocument.documentElement.scrollHeight + 8}px`; } catch { /* the page keeps its default height */ }
  }));
}
function documentButtons(type, id) {
  return html`${state.services.pdf ? html`<a class="button" href="/api/documents/${type}/${id}/pdf" target="_blank" rel="noopener">${raw(icon('download'))}<span>PDF</span></a>` : ''}
    <button class="button" data-action="doc-print">${raw(icon('print'))}<span>Print${state.services.pdf ? '' : ' or save PDF'}</span></button>`;
}
const EMAIL_TEXT = {
  en: {
    hello: name => (name ? `Dear ${name},` : 'Hello,'), regards: 'Kind regards,',
    quote: d => [`JAKH ERP quotation ${d.number}`, `Please find attached our quotation ${d.number} for JAKH ERP${d.valid ? `, valid until ${d.valid}` : ''}.\n\nTo accept it, sign the acceptance section and send it back to us. If you have any questions, reply to this email.`],
    invoice: d => [`${d.title}${d.number ? ` ${d.number}` : ''} from ${d.legal}`, `Please find attached ${d.title.toLowerCase()}${d.number ? ` ${d.number}` : ''} for ${d.amount}${d.due ? `, due on ${d.due}` : ''}.${d.bank ? ' Our bank details are on the document.' : ''}`],
    receipt: d => [`Payment receipt ${d.number}`, `Thank you for your payment of ${d.amount}, received on ${d.date}. Your receipt ${d.number} is attached.`],
    statement: d => [`Statement of account, ${d.date}`, `Please find attached your statement of account as of ${d.date}. The balance is ${d.amount}.`],
  },
  ar: {
    hello: name => (name ? `مرحباً ${name}،` : 'مرحباً،'), regards: 'مع خالص التحية،',
    quote: d => [`عرض سعر JAKH ERP رقم ${d.number}`, `مرفق عرض السعر رقم ${d.number} لنظام JAKH ERP${d.valid ? `، وهو صالح حتى ${d.valid}` : ''}.\n\nللموافقة عليه يرجى توقيع قسم القبول وإعادته إلينا، ويسعدنا الرد على أي استفسار.`],
    invoice: d => [`${d.title}${d.number ? ` ${d.number}` : ''} من ${d.legal}`, `مرفق ${d.title}${d.number ? ` رقم ${d.number}` : ''} بمبلغ ${d.amount}${d.due ? `، تستحق في ${d.due}` : ''}.${d.bank ? ' بيانات الحساب المصرفي مذكورة في المستند.' : ''}`],
    receipt: d => [`إيصال دفع ${d.number}`, `شكراً لكم على دفعتكم بمبلغ ${d.amount} المستلمة بتاريخ ${d.date}. مرفق الإيصال رقم ${d.number}.`],
    statement: d => [`كشف حساب بتاريخ ${d.date}`, `مرفق كشف حسابكم بتاريخ ${d.date}، والرصيد ${d.amount}.`],
  },
};
const AR_KIND = { invoice: 'الفاتورة', proforma: 'الفاتورة المبدئية', credit_note: 'الإشعار الدائن' };
const langDate = (date, language) => (date ? new Intl.DateTimeFormat(language === 'ar' ? 'ar-AE' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC', numberingSystem: 'latn' })
  .format(new Date(`${String(date).slice(0, 10)}T00:00:00Z`)) : '');
function composeEmail({ type, id, language = 'en', contacts = [], contact = null, facts }) {
  const words = EMAIL_TEXT[language] || EMAIL_TEXT.en;
  const [subject, body] = words[type](facts);
  const to = contact?.email || contacts.find(item => item.email)?.email || '';
  const name = firstName(contact?.name || contacts.find(item => item.email === to)?.name || '');
  const others = contacts.filter(item => item.email && item.email !== to).map(item => `${item.name} <${item.email}>`);
  openForm({
    title: 'Send by email',
    intro: state.services.pdf ? `The document goes as a PDF attachment. Replies go to ${state.settings.business_email || 'the public email in Settings'}.`
      : 'There is no PDF service here, so the document goes in the email itself.',
    values: { to, subject, message: `${words.hello(name)}\n\n${body}\n\n${words.regards}\n${state.user.name}\n${state.settings.legal_name}` },
    fields: [
      { name: 'to', label: 'To', type: 'email', required: true, help: others.length ? `Other contacts: ${others.join(', ')}` : '' },
      { name: 'cc', label: 'Copy to', placeholder: 'Optional; separate addresses with commas', help: 'They get the document without the link that signs in to the portal.' },
      { name: 'subject', label: 'Subject', required: true, max: 200, wide: true },
      { name: 'message', label: 'Message', type: 'textarea', rows: 9, required: true, max: 10000 },
    ],
    submitLabel: 'Send',
    onSubmit: async values => {
      const result = await api('POST', '/api/emails', { type, id, ...values });
      toast(`Sent to ${result.to}${result.attachment ? ` with ${result.attachment}` : ''}.${result.copies_failed ? ' The copies were not accepted by the mail service.' : ''}`);
      rerender();
    },
  });
}
function emailList(emails) {
  return emails?.length ? html`<section class="card"><header class="card-head"><h3>Emails</h3></header><div class="items">${emails.map(item => html`<div class="item">
    <span class="item-main"><strong dir="auto">${item.subject}</strong><span class="muted">${item.to_address} · ${fmtDateTime(item.created_at)}</span></span>
    ${badge(item.status === 'sent' ? 'Sent' : 'Failed', item.status === 'sent' ? 'green' : 'red')}</div>`)}</div></section>` : '';
}

// ---- Billing ------------------------------------------------------------------------------------
const BILLING_TABS = [['invoice', 'Invoices'], ['proforma', 'Proformas'], ['credit_note', 'Credit notes'], ['payments', 'Payments'], ['vat', 'VAT report']];
function quarterOf(date) {
  const [year, month] = date.split('-').map(Number);
  const first = Math.floor((month - 1) / 3) * 3 + 1;
  const last = new Date(Date.UTC(year, first + 2, 0)).toISOString().slice(0, 10);
  return [`${year}-${String(first).padStart(2, '0')}-01`, last];
}
async function vatTab(params) {
  const [from, to] = params.get('from') && params.get('to') ? [params.get('from'), params.get('to')] : quarterOf(todayUae());
  const report = await api('GET', `/api/reports/vat?${new URLSearchParams({ from, to })}`);
  const aed = fils => money(fils, 'AED', { exact: true });
  return html`<form class="filter-row" data-form="vat-filter"><label class="inline-field"><span>From</span><input type="date" name="from" value="${from}"></label>
      <label class="inline-field"><span>To</span><input type="date" name="to" value="${to}"></label><button class="button" type="submit">Show</button>
      <a class="button" href="/api/reports/vat.csv?${new URLSearchParams({ from, to })}" download>${raw(icon('download'))}<span>CSV for your accountant</span></a></form>
    <div class="kpis kpis-small">${kpi('#/billing?tab=vat', 'Output VAT', aed(report.totals.vat_aed_fils), 'issued invoices less credit notes')}
      ${kpi('#/billing?tab=vat', 'Standard-rated supplies', aed(report.totals.standard_rated_net_aed_fils), 'net, at 5%')}
      ${kpi('#/billing?tab=vat', 'Zero-rated or no VAT', aed(report.totals.zero_rated_net_aed_fils), 'net')}
      ${report.totals.other_rated_net_aed_fils ? kpi('#/billing?tab=vat', 'At another rate', aed(report.totals.other_rated_net_aed_fils), 'net, check the rate on these lines') : ''}
      ${kpi('#/billing?tab=vat', 'Documents', report.rows.length, `${fmtDate(from)} – ${fmtDate(to)}`)}</div>
    ${report.rows.length ? html`<div class="table-wrap"><table class="table"><thead><tr><th>Number</th><th>Date</th><th>Customer</th><th>TRN</th><th class="num">Net</th><th class="num">VAT</th><th class="num">Net (AED)</th><th class="num">of it at 5% (AED)</th><th class="num">VAT (AED)</th></tr></thead>
      <tbody>${report.rows.map(row => html`<tr data-href="#/invoices/${row.id}"><td class="nowrap"><strong>${row.number}</strong></td><td class="nowrap">${fmtDate(row.issue_date)}</td><td dir="auto">${row.company}</td>
        <td dir="ltr">${row.customer_trn || ''}</td><td class="num">${money(row.net_cents, row.currency, { exact: true })}</td><td class="num">${money(row.vat_cents, row.currency, { exact: true })}</td>
        <td class="num">${aed(row.net_aed_fils)}</td><td class="num">${aed(row.standard_rated_net_aed_fils)}</td><td class="num">${aed(row.vat_aed_fils)}</td></tr>`)}</tbody></table></div>` : empty('No issued invoices in this period', 'Choose another period.')}
    <p class="footnote">USD amounts are converted to AED at 3.6725. This summary is for your accountant to check and file; it is not a VAT return.</p>`;
}
const INVOICE_FILTERS = [['open', 'Unpaid'], ['overdue', 'Overdue'], ['draft', 'Drafts'], ['paid', 'Paid'], ['all', 'All']];
function invoiceState(invoice) {
  if (invoice.status === 'draft') return badge('Draft', 'grey');
  if (invoice.kind === 'proforma') return invoice.status === 'converted' ? badge('Invoiced', 'green') : badge('Issued', 'blue');
  if (invoice.kind === 'credit_note') return badge('Issued', 'blue');
  if (invoice.status === 'paid') return badge('Paid', 'green');
  if (invoice.overdue) return badge('Overdue', 'red');
  return invoice.paid_cents ? badge('Partly paid', 'amber') : badge('Unpaid', 'blue');
}
const invoiceNumber = invoice => (invoice.status === 'draft' ? html`<span class="muted">Draft</span>` : invoice.number);
function invoiceTable(invoices, { company = true } = {}) {
  return html`<div class="table-wrap"><table class="table">
    <thead><tr><th>Number</th>${company ? html`<th>Customer</th>` : ''}<th>Type</th><th>Date</th><th>Due</th><th class="num">Total</th><th class="num">Balance</th><th>Status</th></tr></thead>
    <tbody>${invoices.map(invoice => html`<tr data-href="#/invoices/${invoice.id}">
      <td class="nowrap"><a href="#/invoices/${invoice.id}"><strong>${invoiceNumber(invoice)}</strong></a></td>${company ? html`<td dir="auto">${invoice.company_name}</td>` : ''}
      <td>${label('invoiceKinds', invoice.kind)}</td><td class="nowrap">${fmtDate(invoice.issue_date)}</td><td class="nowrap">${invoice.due_date && invoice.kind === 'invoice' ? fmtDate(invoice.due_date) : html`<span class="muted">—</span>`}</td>
      <td class="num">${money(invoice.amount_cents, invoice.currency, { exact: true })}</td>
      <td class="num">${invoice.kind === 'invoice' && invoice.status !== 'draft' ? money(invoice.balance_cents ?? invoice.amount_cents, invoice.currency, { exact: true }) : html`<span class="muted">—</span>`}</td>
      <td>${invoiceState(invoice)}</td></tr>`)}</tbody></table></div>`;
}
function paymentTable(payments) {
  return html`<div class="table-wrap"><table class="table"><thead><tr><th>Receipt</th><th>Customer</th><th>Date</th><th>Method</th><th>Reference</th><th class="num">Amount</th><th class="num">Unapplied</th></tr></thead>
    <tbody>${payments.map(payment => html`<tr data-href="#/payments/${payment.id}"><td class="nowrap"><a href="#/payments/${payment.id}"><strong>${payment.number}</strong></a></td>
      <td dir="auto">${payment.company_name || ''}</td><td class="nowrap">${fmtDate(payment.date)}</td><td>${label('paymentMethods', payment.method)}</td><td dir="ltr">${payment.reference || ''}</td>
      <td class="num">${money(payment.amount_cents, payment.currency, { exact: true })}</td>
      <td class="num">${payment.allocated_cents !== undefined && payment.amount_cents > payment.allocated_cents ? money(payment.amount_cents - payment.allocated_cents, payment.currency, { exact: true }) : html`<span class="muted">—</span>`}</td></tr>`)}</tbody></table></div>`;
}

async function viewBilling({ params }) {
  const tab = params.get('tab') || 'invoice';
  const status = params.get('status') || (tab === 'invoice' ? 'open' : 'all');
  const [list, s] = await Promise.all([
    tab === 'payments' ? api('GET', '/api/payments') : tab === 'vat' ? vatTab(params) : api('GET', `/api/invoices?${new URLSearchParams({ status, kind: tab })}`), api('GET', '/api/summary')]);
  const body = html`<div class="kpis kpis-small">
      ${kpi('#/billing', 'Unpaid', usd(s.billing.outstanding_usd_cents), 'issued invoices, balance due')}
      ${kpi('#/billing?status=overdue', 'Overdue', usd(s.billing.overdue_usd_cents), plural(s.billing.overdue, 'invoice'), s.billing.overdue ? 'bad' : '')}
      ${kpi('#/billing?status=draft', 'Drafts', s.billing.drafts, 'not issued yet')}
      ${kpi('#/customers', 'Monthly recurring', usd(s.customers.monthly_usd_cents), plural(s.customers.count, 'customer'))}
    </div>
    <div class="toolbar"><div class="segmented-links">${BILLING_TABS.map(([key, text]) => html`<a class="${tab === key ? 'on' : ''}" href="#/billing${key === 'invoice' ? '' : `?tab=${key}`}">${text}</a>`)}</div>
      ${tab === 'invoice' ? html`<div class="chips">${INVOICE_FILTERS.map(([key, text]) => html`<a class="filter ${status === key ? 'on' : ''}" href="#/billing${key === 'open' ? '' : `?status=${key}`}">${text}</a>`)}</div>` : ''}
      <span class="push"></span>
      <button class="button" data-action="payment-new">Record payment</button>
      <button class="button button-primary" data-action="new-invoice">${raw(icon('plus'))}<span>New invoice</span></button></div>
    ${tab === 'vat' ? list : tab === 'payments' ? (list.payments.length ? paymentTable(list.payments) : empty('No payments yet', 'Record a payment when a bank transfer arrives; the receipt is made for you.'))
      : list.invoices.length ? invoiceTable(list.invoices) : empty('Nothing here', tab === 'invoice' ? 'Make an invoice from an accepted quotation, from a customer subscription, or with New invoice.' : 'None yet.')}
    ${s.billing && !state.settings.vat_charged ? html`<p class="footnote">VAT is not charged: there is no TRN in Settings → VAT and invoicing. Once JAKH Enterprises is registered, enter the TRN and new documents become tax invoices at 5%.</p>` : ''}`;
  return { title: 'Billing', body };
}

async function viewInvoice({ id }) {
  const d = await api('GET', `/api/invoices/${id}`);
  current = d;
  const { invoice } = d;
  const draft = invoice.status === 'draft';
  const kindName = d.taxRegistered && invoice.kind !== 'proforma' ? (invoice.kind === 'credit_note' ? 'Tax credit note' : 'Tax invoice') : label('invoiceKinds', invoice.kind);
  const body = html`<div class="quote-page">
    <div class="record">
      <a class="back" href="#/billing${invoice.kind === 'invoice' ? '' : `?tab=${invoice.kind}`}">${raw(icon('back'))} Billing</a>
      <header class="record-head">
        <div><h2>${draft ? `Draft ${kindName.toLowerCase()}` : `${kindName} ${invoice.number}`}</h2><p><a href="#/companies/${d.company.id}" dir="auto">${d.company.name}</a>${d.subscription ? html` · <a href="#/customers/${d.subscription.id}">Subscription</a>` : ''}${d.quote ? html` · <a href="#/quotes/${d.quote.id}">${d.quote.number}</a>` : ''}</p></div>
        <div class="tags">${invoiceState({ ...invoice, paid_cents: d.paid_cents })}<span class="big-money">${money(d.totals.total_cents, invoice.currency, { exact: true })}</span></div>
      </header>
      <div class="actions">
        ${draft ? html`<button class="button" data-action="invoice-edit">Edit details</button><button class="button" data-action="invoice-line-add">${raw(icon('plus'))}<span>Add line</span></button>
          <button class="button button-primary" data-action="doc-email" data-type="invoice">${raw(icon('mail'))}<span>Issue and email</span></button>
          <button class="button" data-action="invoice-issue">Issue without email</button>` : html`<button class="button button-primary" data-action="doc-email" data-type="invoice">${raw(icon('mail'))}<span>Email</span></button>`}
        ${documentButtons('invoice', invoice.id)}
        ${invoice.kind === 'invoice' && invoice.status === 'sent' ? html`<button class="button button-success" data-action="payment-new" data-invoice="${invoice.id}">Record payment</button>` : ''}
        ${invoice.kind === 'proforma' && invoice.status === 'sent' ? html`<button class="button button-success" data-action="invoice-convert">Make the invoice</button>` : ''}
        ${invoice.kind === 'invoice' && ['sent', 'paid'].includes(invoice.status) ? html`<button class="button button-quiet" data-action="invoice-credit">Credit note</button>` : ''}
        ${draft ? html`<button class="button button-quiet" data-action="invoice-delete">Delete draft</button>` : ''}
      </div>
      ${draft ? html`<p class="muted small">A draft has no number yet. Issuing gives it the next number and freezes it; corrections after that are credit notes.</p>` : ''}
      ${invoice.kind === 'invoice' && invoice.status !== 'draft' ? details([['Total', money(d.totals.total_cents, invoice.currency, { exact: true })],
        ['Paid', d.paid_cents ? money(d.paid_cents, invoice.currency, { exact: true }) : null], ['Credited', d.credited_cents ? money(d.credited_cents, invoice.currency, { exact: true }) : null],
        ['Balance due', money(d.balance_cents, invoice.currency, { exact: true })], ['Due', invoice.due_date ? fmtDate(invoice.due_date) : null]]) : ''}
      ${draft ? html`<section class="card"><header class="card-head"><h3>Lines</h3></header><div class="table-wrap"><table class="table">
        <thead><tr><th>Description</th><th class="num">Qty</th><th class="num">Unit price</th><th class="num">Discount</th><th class="num">VAT</th><th class="num">Total</th><th></th></tr></thead>
        <tbody>${d.lines.map(line => html`<tr><td dir="auto">${line.description}</td><td class="num">${line.quantity}</td><td class="num">${money(line.unit_cents, invoice.currency, { exact: true })}</td>
          <td class="num">${line.discount_bp ? `${line.discount_bp / 100}%` : '—'}</td><td class="num">${line.tax_bp ? `${line.tax_bp / 100}%` : '—'}</td><td class="num">${money(line.total_cents, invoice.currency, { exact: true })}</td>
          <td class="row-buttons"><button class="link-button" data-action="invoice-line-edit" data-id="${line.id}">Edit</button><button class="link-button danger" data-action="invoice-line-delete" data-id="${line.id}">Remove</button></td></tr>`)}
        ${d.lines.length ? '' : html`<tr><td colspan="7" class="muted">No lines yet.</td></tr>`}</tbody></table></div></section>` : ''}
      ${d.payments.length ? html`<section class="card"><header class="card-head"><h3>Payments</h3></header><div class="items">${d.payments.map(item => html`<a class="item" href="#/payments/${item.id}">
        <span class="item-main"><strong>${item.number}</strong><span class="muted">${fmtDate(item.date)}</span></span>${money(item.amount_cents, invoice.currency, { exact: true })}</a>`)}</div></section>` : ''}
      ${d.derived.length || d.source ? html`<section class="card"><header class="card-head"><h3>Related documents</h3></header><div class="items">
        ${d.source ? html`<a class="item" href="#/invoices/${d.source.id}"><span class="item-main"><strong>${d.source.number}</strong><span class="muted">${label('invoiceKinds', d.source.kind)}</span></span></a>` : ''}
        ${d.derived.map(item => html`<a class="item" href="#/invoices/${item.id}"><span class="item-main"><strong>${item.status === 'draft' ? 'Draft' : item.number}</strong><span class="muted">${label('invoiceKinds', item.kind)}</span></span>${money(item.amount_cents, invoice.currency, { exact: true })}</a>`)}</div></section>` : ''}
      ${emailList(d.emails)}
    </div>
    ${documentFrame('invoice', invoice.id)}
  </div>`;
  return { title: draft ? 'Draft invoice' : invoice.number, body, after: fitFrames };
}

async function viewPayment({ id }) {
  const d = await api('GET', `/api/payments/${id}`);
  current = d;
  const { payment } = d;
  const held = payment.amount_cents - d.allocations.reduce((total, item) => total + item.amount_cents, 0);
  const body = html`<div class="quote-page"><div class="record">
      <a class="back" href="#/billing?tab=payments">${raw(icon('back'))} Payments</a>
      <header class="record-head"><div><h2>Receipt ${payment.number}</h2><p><a href="#/companies/${d.company.id}" dir="auto">${d.company.name}</a> · ${fmtDate(payment.date)} · ${label('paymentMethods', payment.method)}${payment.reference ? ` · ${payment.reference}` : ''}</p></div>
        <div class="tags"><span class="big-money">${money(payment.amount_cents, payment.currency, { exact: true })}</span></div></header>
      <div class="actions"><button class="button button-primary" data-action="doc-email" data-type="receipt">${raw(icon('mail'))}<span>Email the receipt</span></button>
        ${documentButtons('receipt', payment.id)}<button class="button button-quiet" data-action="payment-delete">Remove payment</button></div>
      ${d.allocations.length ? html`<section class="card"><header class="card-head"><h3>Applied to</h3></header><div class="items">${d.allocations.map(item => html`<a class="item" href="#/invoices/${item.invoice_id}">
        <span class="item-main"><strong>${item.number}</strong><span class="muted">Balance now ${money(item.balance_cents, payment.currency, { exact: true })}</span></span>${money(item.amount_cents, payment.currency, { exact: true })}</a>`)}</div></section>`
        : ''}
      ${held > 0 ? html`<p class="notice">${money(held, payment.currency, { exact: true })} of it is not applied to an invoice: it is held as credit, and the customer sees it as such.
        <button class="link-button" data-action="payment-apply">Apply it to the oldest open invoices</button></p>` : ''}
      ${emailList(d.emails)}
    </div>${documentFrame('receipt', payment.id)}</div>`;
  return { title: `Receipt ${payment.number}`, body, after: fitFrames };
}

const invoiceHeaderFields = d => [
  { name: 'contact_id', label: 'For the attention of', type: 'select', numeric: true, options: d.contacts.map(item => [item.id, item.name]) },
  { name: 'language', label: 'Document language', type: 'select', required: true, options: state.meta.languages },
  { name: 'issue_date', label: 'Date', type: 'date', required: true },
  { name: 'due_date', label: 'Due date', type: 'date' },
  { name: 'period_start', label: 'Service from', type: 'date' },
  { name: 'period_end', label: 'Service to', type: 'date' },
  { name: 'currency', label: 'Currency', type: 'select', required: true, options: Object.keys(state.meta.currencies).map(code => [code, code]) },
  { name: 'notes', label: 'Internal notes (not printed)', type: 'textarea', rows: 2, max: 5000 },
];
function invoiceLineForm(d, line = null) {
  openForm({
    title: line ? 'Edit line' : 'Add a line',
    values: line || { quantity: 1, discount_bp: 0, tax_bp: state.settings.vat_charged ? state.settings.vat_rate_bp : 0 },
    fields: [
      { name: 'description', label: 'Description', required: true, max: 200, wide: true },
      { name: 'quantity', label: 'Quantity', type: 'number', required: true, min: 1, max: 100000 },
      { name: 'unit_cents', label: `Unit price (${d.invoice.currency})`, type: 'money', required: true },
      { name: 'discount_bp', label: 'Discount (%)', type: 'money' },
      { name: 'tax_bp', label: 'VAT (%)', type: 'money', help: state.settings.vat_charged ? 'UAE standard rate 5%; 0 for a zero-rated supply.' : 'No VAT is charged until your TRN is in Settings.' },
    ],
    submitLabel: line ? 'Save line' : 'Add line',
    onSubmit: async values => {
      const body = { ...values, discount_bp: values.discount_bp ?? 0, tax_bp: values.tax_bp ?? 0, version: d.invoice.version };
      if (line) await api('PATCH', `/api/invoices/${d.invoice.id}/lines/${line.id}`, body);
      else await api('POST', `/api/invoices/${d.invoice.id}/lines`, body);
      rerender();
    },
  });
}

async function newInvoice({ companyId = null } = {}) {
  const { companies, subscriptions } = await api('GET', '/api/options');
  openForm({
    title: 'New invoice', intro: 'A draft to complete on the next page. From a quotation or a subscription the lines are filled in for you (use the button there).',
    values: { kind: 'invoice', company_id: companyId, quantity: 1, language: 'en' },
    fields: [
      { name: 'kind', label: 'Type', type: 'select', required: true, options: [['invoice', 'Invoice'], ['proforma', 'Proforma invoice']] },
      { name: 'company_id', label: 'Customer', type: 'select', numeric: true, required: true, blank: 'Choose…', options: companies.map(item => [item.id, item.name]) },
      { name: 'subscription_id', label: 'Subscription (optional)', type: 'select', numeric: true, blank: 'None', options: subscriptions.map(sub => [sub.id, `${companies.find(item => item.id === sub.company_id)?.name || 'Customer'} · ${sub.users} users`]), wide: true },
      { name: 'language', label: 'Document language', type: 'select', required: true, options: state.meta.languages },
      { name: 'description', label: 'First line', required: true, max: 200, wide: true },
      { name: 'quantity', label: 'Quantity', type: 'number', required: true, min: 1, max: 100000 },
      { name: 'unit_cents', label: 'Unit price', type: 'money', required: true },
    ],
    submitLabel: 'Create draft',
    onSubmit: async values => {
      const { description, quantity, unit_cents: unit, ...header } = values;
      const result = await api('POST', '/api/invoices', { ...header, lines: [{ description, quantity, unit_cents: unit, tax_bp: state.settings.vat_charged ? state.settings.vat_rate_bp : 0 }] });
      go(`#/invoices/${result.id}`);
    },
  });
}

async function paymentForm({ invoiceId = null, companyId = null } = {}) {
  const invoice = invoiceId ? (await api('GET', `/api/invoices/${invoiceId}`)) : null;
  const { companies, subscriptions } = await api('GET', '/api/options');
  const currencyOf = id => subscriptions.findLast(sub => sub.company_id === id)?.currency || state.settings.default_currency;
  openForm({
    title: 'Record a payment',
    onChange: (name, data, form) => { if (name === 'company_id' && data.company_id) form.elements.currency.value = currencyOf(data.company_id); },
    intro: invoice ? `Applied to ${invoice.invoice.number}; anything above its balance is held as credit.` : 'Applied to the customer’s oldest unpaid invoices in the same currency.',
    values: { company_id: invoice?.company.id ?? companyId, amount_cents: invoice?.balance_cents ?? null, currency: invoice?.invoice.currency ?? currencyOf(companyId),
      date: todayUae(), method: 'bank_transfer', language: invoice?.invoice.language ?? 'en', email_receipt: Boolean(state.services.email) },
    fields: [
      ...(invoice ? [] : [{ name: 'company_id', label: 'Customer', type: 'select', numeric: true, required: true, blank: 'Choose…', options: companies.map(item => [item.id, item.name]), wide: true }]),
      { name: 'amount_cents', label: 'Amount received', type: 'money', required: true },
      { name: 'currency', label: 'Currency', type: 'select', required: true, options: Object.keys(state.meta.currencies).map(code => [code, code]) },
      { name: 'date', label: 'Date received', type: 'date', required: true },
      { name: 'method', label: 'Method', type: 'select', required: true, options: state.meta.paymentMethods },
      { name: 'reference', label: 'Bank reference', max: 80 },
      { name: 'language', label: 'Receipt language', type: 'select', required: true, options: state.meta.languages },
      { name: 'notes', label: 'Internal notes', type: 'textarea', rows: 2, max: 2000 },
      ...(state.services.email ? [{ name: 'email_receipt', label: 'Email the receipt to the customer now', type: 'checkbox', wide: true }] : []),
    ],
    submitLabel: 'Record payment',
    onSubmit: async values => {
      const body = { ...values, company_id: values.company_id ?? invoice.company.id };
      if (invoice) body.allocations = [{ invoice_id: invoice.invoice.id, amount_cents: Math.min(values.amount_cents, invoice.balance_cents) }];
      const result = await api('POST', '/api/payments', body);
      toast(!result.receipt ? 'Payment recorded. The receipt is ready.' : result.receipt.sent ? `Payment recorded. The receipt went to ${result.receipt.to}.` : `Payment recorded. The receipt was not emailed: ${result.receipt.reason}`);
      go(`#/payments/${result.id}`);
    },
  });
}

// ---- Quotations -----------------------------------------------------------------------------------
const QUOTE_FILTERS = [['open', 'Open'], ['draft', 'Drafts'], ['sent', 'Sent'], ['accepted', 'Accepted'], ['declined', 'Declined'], ['all', 'All']];
function validChip(quote) {
  if (!quote.valid_until) return '';
  if (quote.expired) return html`<span class="chip chip-overdue">Expired ${fmtDate(quote.valid_until, { short: true })}</span>`;
  const state = dayState(quote.valid_until);
  return html`<span class="chip ${state === 'today' || state === 'soon' ? 'chip-today' : 'chip-soon'}">Valid until ${fmtDate(quote.valid_until, { short: true })}</span>`;
}
function quoteItems(quotes) {
  return html`<div class="items">${quotes.map(quote => html`<a class="item" href="#/quotes/${quote.id}">
    <span class="item-main"><strong>${quote.number}</strong><span class="muted">${fmtDate(quote.issue_date)} · ${money(quote.total_cents, quote.currency)} for ${quote.term_months} months</span></span>
    ${quoteBadge(quote)}</a>`)}</div>`;
}

async function viewQuotes({ params }) {
  const status = params.get('status') || 'open';
  const { quotes } = await api('GET', `/api/quotes?status=${encodeURIComponent(status)}`);
  const body = html`<div class="toolbar"><div class="chips">${QUOTE_FILTERS.map(([key, text]) => html`<a class="filter ${status === key ? 'on' : ''}" href="#/quotes${key === 'open' ? '' : `?status=${key}`}">${text}</a>`)}</div>
      <button class="button button-primary" data-action="new-quote">${raw(icon('plus'))}<span>New quotation</span></button></div>
    ${quotes.length ? html`<div class="table-wrap"><table class="table">
      <thead><tr><th>Number</th><th>Customer</th><th>Deal</th><th>Date</th><th>Valid until</th><th class="num">Monthly</th><th class="num">First term</th><th>Status</th></tr></thead>
      <tbody>${quotes.map(quote => html`<tr data-href="#/quotes/${quote.id}">
        <td class="nowrap"><a href="#/quotes/${quote.id}"><strong>${quote.number}</strong></a></td><td dir="auto">${quote.company_name}</td>
        <td dir="auto">${quote.deal_title || html`<span class="muted">—</span>`}</td><td class="nowrap">${fmtDate(quote.issue_date)}</td>
        <td class="nowrap">${quote.valid_until ? fmtDate(quote.valid_until) : html`<span class="muted">—</span>`}</td>
        <td class="num">${perMonth(quote.monthly_cents, quote.currency)}</td><td class="num">${money(quote.total_cents, quote.currency)} <span class="muted small">/ ${quote.term_months} mo</span></td>
        <td>${quoteBadge(quote)}</td></tr>`)}</tbody></table></div>`
      : empty('No quotations here', 'Make a quotation from a deal (New quotation on the deal) or with New quotation above.')}`;
  return { title: 'Quotations', body };
}

async function viewQuote({ id }) {
  const d = await api('GET', `/api/quotes/${id}`);
  current = d;
  const { quote, deal } = d;
  const draft = quote.status === 'draft';
  const dealOpen = deal && openStages().some(stage => stage.id === deal.stage);
  const noAgreement = state.settings.contract_basis === 'agreement' && !d.order_agreement;
  const body = html`<div class="quote-page">
    <div class="record">
      <a class="back" href="#/quotes">${raw(icon('back'))} Quotations</a>
      <header class="record-head">
        <div><h2>${quote.number}</h2><p><a href="#/companies/${d.company.id}" dir="auto">${d.company.name}</a>${deal ? html` · <a href="#/deals/${deal.id}" dir="auto">${deal.title}</a>` : ''}</p></div>
        <div class="tags">${quoteBadge(quote)}${badge(quote.language === 'ar' ? 'Arabic' : 'English')}<span class="big-money">${money(d.totals.total_cents, quote.currency)}<span class="per"> / ${quote.term_months} mo</span></span></div>
      </header>
      <div class="actions">
        ${draft ? html`<button class="button" data-action="quote-edit">Edit details</button><button class="button" data-action="quote-line-add">${raw(icon('plus'))}<span>Add line</span></button>` : ''}
        ${['draft', 'sent'].includes(quote.status) ? html`<button class="button button-primary" data-action="doc-email" data-type="quote">${raw(icon('mail'))}<span>${draft ? 'Send by email' : 'Email again'}</span></button>` : ''}
        ${documentButtons('quote', quote.id)}
        ${quote.status === 'sent' ? html`<button class="button button-success" data-action="quote-status" data-status="accepted">${raw(icon('check'))}<span>Accepted</span></button>
          <button class="button" data-action="quote-status" data-status="declined">Declined</button>` : ''}
        ${quote.status === 'accepted' && dealOpen ? html`<button class="button button-primary" data-action="quote-win">Mark the deal won</button>` : ''}
        ${['sent', 'accepted'].includes(quote.status) ? html`<button class="button" data-action="quote-invoice" data-kind="proforma">Proforma invoice</button><button class="button" data-action="quote-invoice" data-kind="invoice">Invoice</button>` : ''}
        <button class="button button-quiet" data-action="quote-duplicate">Duplicate</button>
        ${draft ? html`<button class="button button-quiet" data-action="quote-status" data-status="sent">Mark sent without email</button>` : ''}
        ${quote.status === 'sent' ? html`<button class="button button-quiet" data-action="quote-status" data-status="draft">Back to draft</button>` : ''}
        ${quote.status === 'declined' || (quote.status === 'accepted' && !quote.accepted_sha256) ? html`<button class="button button-quiet" data-action="quote-status" data-status="sent">Undo: back to sent</button>` : ''}
        ${draft ? html`<button class="button button-quiet" data-action="quote-delete">Delete draft</button>` : ''}
      </div>
      ${noAgreement && draft ? html`<p class="notice">No subscription agreement is published, so this quotation will not refer to one. Publish it in Settings → Agreement, or choose there that orders belong to the signed proposal, before you send this.</p>` : ''}
      ${quote.expired ? html`<p class="notice">This quotation expired on ${fmtDate(quote.valid_until)}. Duplicate it to send a new one.</p>` : ''}
      ${draft ? html`<section class="card"><header class="card-head"><h3>Lines</h3></header><div class="table-wrap"><table class="table">
        <thead><tr><th>Description</th><th>Charged</th><th class="num">Qty</th><th class="num">Unit price</th><th class="num">Discount</th><th class="num">Amount</th><th></th></tr></thead>
        <tbody>${d.lines.map(line => html`<tr><td dir="auto">${line.description}</td><td>${label('lineFrequencies', line.frequency)}</td><td class="num">${line.quantity}</td>
          <td class="num">${money(line.unit_cents, quote.currency, { exact: true })}</td><td class="num">${line.discount_bp ? `${line.discount_bp / 100}%` : '—'}</td>
          <td class="num">${money(line.amount_cents, quote.currency, { exact: true })}</td>
          <td class="row-buttons"><button class="link-button" data-action="quote-line-edit" data-id="${line.id}">Edit</button><button class="link-button danger" data-action="quote-line-delete" data-id="${line.id}">Remove</button></td></tr>`)}
        ${d.lines.length ? '' : html`<tr><td colspan="7" class="muted">No lines yet.</td></tr>`}</tbody></table></div></section>`
        : html`<p class="muted small">${quote.sent_at ? `Sent ${fmtDateTime(quote.sent_at)}${quote.agreement_version ? `, under agreement version ${quote.agreement_version}` : ''}. ` : ''}${quote.decided_at ? `${label('quoteStatuses', quote.status)} ${fmtDateTime(quote.decided_at)}. ` : ''}A sent quotation is not changed; Duplicate makes a new version.</p>`}
      <section class="card"><header class="card-head"><h3>Implementation scope (Annex A)</h3>
        ${draft ? html`<span class="row-buttons"><button class="link-button" data-action="quote-scope">${d.scope ? 'Edit' : 'Add'}</button>${d.scope ? html`<button class="link-button danger" data-action="quote-scope-remove">Remove</button>` : ''}</span>` : ''}</header>
        ${d.scope ? html`<dl class="details">${state.meta.scopeSections.filter(section => d.scope[section.key]).map(section => html`<div><dt>${section.en}</dt><dd class="pre clip-3" dir="auto">${d.scope[section.key]}</dd></div>`)}</dl>`
          : html`<p class="muted small">${d.lines.some(line => line.frequency === 'once') ? 'This quotation has one-off services but no written scope. Add one so the customer accepts what is included.' : 'Add one when the quotation includes implementation, migration or training.'}</p>`}</section>
      ${d.invoices.length ? html`<section class="card"><header class="card-head"><h3>Invoices from this quotation</h3></header><div class="items">${d.invoices.map(item => html`<a class="item" href="#/invoices/${item.id}">
        <span class="item-main"><strong>${item.status === 'draft' ? 'Draft' : item.number}</strong><span class="muted">${label('invoiceKinds', item.kind)}</span></span>${money(item.amount_cents, item.currency, { exact: true })}</a>`)}</div></section>` : ''}
      ${quote.notes ? html`<p class="pre small"><strong>Internal notes:</strong> ${quote.notes}</p>` : ''}
      ${emailList(d.emails)}
    </div>
    ${documentFrame('quote', quote.id)}
  </div>`;
  return { title: `${quote.number} · ${d.company.name}`, body, after: fitFrames };
}

const quoteFields = d => [
  { name: 'contact_id', label: 'For the attention of', type: 'select', numeric: true, options: d.contacts.map(item => [item.id, item.name]) },
  { name: 'language', label: 'Document language', type: 'select', required: true, options: state.meta.languages },
  { name: 'issue_date', label: 'Date', type: 'date', required: true },
  { name: 'valid_until', label: 'Valid until', type: 'date' },
  { name: 'billing_cycle', label: 'Billing', type: 'select', required: true, options: state.meta.billingCycles },
  { name: 'term_months', label: 'Totals cover the first', type: 'select', numeric: true, required: true, options: state.meta.termMonths },
  { name: 'currency', label: 'Currency', type: 'select', required: true, options: Object.keys(state.meta.currencies).map(code => [code, code]) },
  { name: 'tax_bp', label: 'Tax rate (%)', type: 'money', required: true, help: '0 leaves tax off the document.' },
  { name: 'tax_label', label: 'Tax name', max: 30, placeholder: 'VAT' },
  { name: 'intro', label: 'Introduction', type: 'textarea', rows: 2, max: 2000 },
  { name: 'terms', label: 'Terms', type: 'textarea', rows: 5, max: 4000 },
  { name: 'notes', label: 'Internal notes (not printed)', type: 'textarea', rows: 2, max: 5000 },
];
function lineForm(d, line = null) {
  const templates = Object.entries(state.meta.lineTemplates);
  openForm({
    title: line ? 'Edit line' : 'Add a line',
    values: line || { template: '', frequency: 'once', quantity: 1, discount_bp: 0 },
    fields: [
      ...(line ? [] : [{ name: 'template', label: 'Start from', type: 'select', blank: 'Blank line', options: templates.map(([key, item]) => [key, item.label]), wide: true }]),
      { name: 'description', label: 'Description', required: true, max: 200, wide: true },
      { name: 'frequency', label: 'Charged', type: 'select', required: true, options: state.meta.lineFrequencies },
      { name: 'quantity', label: 'Quantity (users for the subscription)', type: 'number', required: true, min: 1, max: 100000 },
      { name: 'unit_cents', label: `Unit price (${d.quote.currency})`, type: 'money', required: true,
        help: line ? '' : `A new subscription line takes the user pack for its users, as on the website: ${packSummary()} a month.` },
      { name: 'discount_bp', label: 'Discount (%)', type: 'money' },
    ],
    onChange: (name, data, form) => {
      if (['unit_cents', 'description'].includes(name)) form.elements[name].dataset.touched = '1';
      if (name === 'template' && data.template) {
        const template = state.meta.lineTemplates[data.template];
        form.elements.description.value = template[d.quote.language] || template.en;
        form.elements.frequency.value = template.frequency;
      }
      // A new subscription line is priced as the website's user pack for its quantity (users).
      if (line || data.template !== 'subscription' || !['template', 'quantity'].includes(name) || form.elements.unit_cents.dataset.touched) return;
      const terms = packTerms(data.quantity, d.quote.currency);
      const text = state.meta.lineTemplates.subscription[d.quote.language] || state.meta.lineTemplates.subscription.en;
      const pack = terms && !terms.contact ? terms : null;
      if (pack) form.elements.quantity.value = pack.users;
      form.elements.unit_cents.value = pack ? centsToInput(pack.price_cents) : '';
      if (!form.elements.description.dataset.touched) form.elements.description.value = pack ? `${packName(pack.pack, d.quote.language)}: ${text}` : text;
    },
    submitLabel: line ? 'Save line' : 'Add line',
    onSubmit: async values => {
      const { template: _template, ...fields } = values;
      const body = { ...fields, discount_bp: fields.discount_bp ?? 0, version: d.quote.version };
      if (body.discount_bp > 10000) throw Object.assign(new Error('A discount is at most 100%.'), { field: 'discount_bp' });
      if (line) await api('PATCH', `/api/quotes/${d.quote.id}/lines/${line.id}`, body);
      else await api('POST', `/api/quotes/${d.quote.id}/lines`, body);
      rerender();
    },
  });
}

async function newQuote({ companyId = null } = {}) {
  const [{ companies }, { deals }] = await Promise.all([api('GET', '/api/options'), api('GET', '/api/deals?stage=open')]);
  openForm({
    title: 'New quotation',
    intro: 'From a deal, the users, price and any implementation fee are filled in. You can change every line afterwards.',
    values: { company_id: companyId, language: 'en' },
    fields: [
      { name: 'deal_id', label: 'Deal', type: 'select', numeric: true, blank: 'No deal', options: deals.filter(deal => !companyId || deal.company_id === companyId).map(deal => [deal.id, `${deal.company_name} · ${deal.title}`]), wide: true },
      { name: 'company_id', label: 'Company (when there is no deal)', type: 'select', numeric: true, blank: 'Choose…', options: companies.map(item => [item.id, item.name]), wide: true },
      { name: 'language', label: 'Document language', type: 'select', required: true, options: state.meta.languages },
    ],
    submitLabel: 'Create draft',
    onSubmit: async values => {
      const result = await api('POST', '/api/quotes', values.deal_id ? { deal_id: values.deal_id, language: values.language } : { company_id: values.company_id, language: values.language });
      go(`#/quotes/${result.id}`);
    },
  });
}

// ---- Support (tickets from the customer portal) -------------------------------------------------
const TICKET_TONE = { new: 'amber', open: 'blue', waiting: 'grey', resolved: 'green', closed: 'grey' };
const TICKET_STATUS = { new: 'New', open: 'In progress', waiting: 'Waiting for the customer', resolved: 'Resolved', closed: 'Closed' };
const TICKET_PRIORITY = { normal: 'Normal', high: 'High', urgent: 'Urgent' };
const SUPPORT_FILTERS = [['open', 'Open'], ['new', 'New'], ['waiting', 'Waiting for customer'], ['resolved', 'Resolved'], ['closed', 'Closed'], ['all', 'All']];

async function viewSupport({ params }) {
  const status = params.get('status') || 'open';
  const assignee = params.get('assignee') || '';
  const { tickets } = await api('GET', `/api/tickets?${new URLSearchParams({ status, assignee })}`);
  const body = html`<div class="toolbar"><div class="chips">${SUPPORT_FILTERS.map(([key, text]) => html`<a class="filter ${status === key ? 'on' : ''}" href="${withParams('#/support', params, { status: key === 'open' ? '' : key })}">${text}</a>`)}</div>
      ${state.team.length > 1 ? html`<div class="chips">${[['', 'Everyone'], ['me', 'Mine'], ['none', 'Not assigned']].map(([key, text]) => html`<a class="filter ${assignee === key ? 'on' : ''}" href="${withParams('#/support', params, { assignee: key })}">${text}</a>`)}</div>` : ''}
      <a class="button push-end" href="#/announcements">Announcements</a></div>
    ${tickets.length ? html`<div class="table-wrap"><table class="table"><thead><tr><th>Ticket</th><th>Customer</th><th>Subject</th><th>Priority</th><th>Status</th>${state.team.length > 1 ? html`<th>Assigned</th>` : ''}<th>Last message</th></tr></thead>
      <tbody>${tickets.map(ticket => html`<tr data-href="#/support/${ticket.id}"><td class="nowrap"><a href="#/support/${ticket.id}"><strong>${ticket.number}</strong></a></td>
        <td dir="auto">${ticket.company_name}</td><td dir="auto">${ticket.subject}</td>
        <td>${ticket.priority === 'normal' ? html`<span class="muted">Normal</span>` : badge(TICKET_PRIORITY[ticket.priority], ticket.priority === 'urgent' ? 'red' : 'amber')}</td>
        <td>${badge(TICKET_STATUS[ticket.status], TICKET_TONE[ticket.status])}</td>
        ${state.team.length > 1 ? html`<td class="nowrap">${ticket.assignee_name || html`<span class="muted">—</span>`}</td>` : ''}
        <td class="nowrap">${ticket.last_message_at ? html`${ago(ticket.last_message_at)} <span class="muted small">${ticket.last_author === 'customer' ? '· customer' : ticket.last_author === 'staff' ? '· JAKH' : ''}</span>` : ''}</td></tr>`)}</tbody></table></div>`
      : empty('No tickets here', 'Customers raise requests from the portal; they appear here, newest and most urgent first.')}`;
  return { title: 'Support', body };
}

const announcementFields = [
  { name: 'level', label: 'Kind', type: 'select', required: true, options: () => Object.entries(state.meta.announcementLevels) },
  { name: 'starts_at', label: 'Shown from (UAE time)', type: 'datetime', required: true },
  { name: 'ends_at', label: 'Shown until (UAE time)', type: 'datetime', help: 'Leave empty to keep it until you remove it.' },
  { name: 'title_en', label: 'Title (English)', required: true, max: 160, wide: true, section: 'English' },
  { name: 'body_en', label: 'Text (English)', type: 'textarea', required: true, rows: 4, max: 3000 },
  { name: 'title_ar', label: 'Title (Arabic)', max: 160, wide: true, section: 'Arabic (optional; Arabic readers see English without it)' },
  { name: 'body_ar', label: 'Text (Arabic)', type: 'textarea', rows: 4, max: 3000 },
];
const withOptions = fields => fields.map(field => (typeof field.options === 'function' ? { ...field, options: field.options() } : field));

async function viewAnnouncements() {
  const [{ announcements }, { guides }] = await Promise.all([api('GET', '/api/announcements'), api('GET', '/api/announcements/guides')]);
  current = { announcements, guides };
  const now = new Date().toISOString();
  const stateOf = item => (item.current ? badge('Showing now', 'green') : item.starts_at > now ? badge('Scheduled', 'blue') : badge('Ended', 'grey'));
  const body = html`<a class="back" href="#/support">${raw(icon('back'))} Support</a>
    <div class="toolbar"><p class="muted report-note">Shown at the top of every page of the customer portal while current. Use them for planned maintenance, a service problem, or news.</p>
      <button class="button button-primary" data-action="announcement-new">${raw(icon('plus'))}<span>New announcement</span></button></div>
    ${announcements.length ? html`<div class="items card">${announcements.map(item => html`<div class="item">
      <span class="item-main"><strong dir="auto">${item.title_en}</strong>
        <span class="muted">${state.meta.announcementLevels[item.level]} · ${fmtDateTime(item.starts_at)}${item.ends_at ? ` to ${fmtDateTime(item.ends_at)}` : ''}${item.title_ar ? ' · English and Arabic' : ''}${item.emailed_at ? ` · emailed to ${plural(item.emailed_count, 'person', 'people')} ${ago(item.emailed_at)}` : ''}</span></span>
      <span class="row-tags">${stateOf(item)}</span>
      <span class="row-buttons">${!item.emailed_at && state.services.email && (item.current || item.starts_at > now) ? html`<button class="link-button" data-action="announcement-email" data-id="${item.id}">Email all customers</button>` : ''}
        <button class="link-button" data-action="announcement-edit" data-id="${item.id}">Change</button><button class="link-button" data-action="announcement-delete" data-id="${item.id}">Remove</button></span></div>`)}</div>`
      : empty('No announcements', 'Nothing is shown to customers at the moment.')}
    <section class="card"><header class="card-head"><h3>Guides and videos</h3><button class="link-button" data-action="guide-new">Add</button></header>
      ${guides.length ? html`<div class="items">${guides.map(item => html`<div class="item"><span class="item-main"><strong dir="auto">${item.title_en}</strong><span class="muted" dir="ltr">${item.url}</span></span>
        <span class="row-buttons"><button class="link-button" data-action="guide-edit" data-id="${item.id}">Change</button><button class="link-button danger" data-action="guide-delete" data-id="${item.id}">Remove</button></span></div>`)}</div>`
        : html`<p class="muted small">Links to guides or training videos. Every customer finds them in the portal under Support and Documents.</p>`}</section>`;
  return { title: 'Announcements', body };
}

async function viewTicket({ id }) {
  const d = await api('GET', `/api/tickets/${id}`);
  current = d;
  const { ticket, messages } = d;
  const request = ticket.request;
  const body = html`<article class="record">
    <a class="back" href="#/support">${raw(icon('back'))} Support</a>
    <header class="record-head"><div><h2 dir="auto">${ticket.subject}</h2><p><a href="#/companies/${ticket.company_id}" dir="auto">${ticket.company_name}</a> · ${ticket.number}${ticket.raised_by ? ` · ${ticket.raised_by}` : ''}</p></div>
      <div class="tags">${badge(TICKET_STATUS[ticket.status], TICKET_TONE[ticket.status])}${ticket.priority !== 'normal' ? badge(TICKET_PRIORITY[ticket.priority], ticket.priority === 'urgent' ? 'red' : 'amber') : ''}</div></header>
    <div class="actions">
      ${state.team.length > 1 ? html`<button class="button" data-action="ticket-assign">${ticket.assignee_name ? `Assigned: ${ticket.assignee_name}` : 'Assign'}</button>` : ''}
      ${['new', 'waiting'].includes(ticket.status) ? html`<button class="button" data-action="ticket-status" data-status="open">Mark in progress</button>` : ''}
      ${ticket.status !== 'resolved' && ticket.status !== 'closed' ? html`<button class="button button-success" data-action="ticket-status" data-status="resolved">${raw(icon('check'))}<span>Resolved</span></button>` : ''}
      ${ticket.status !== 'closed' ? html`<button class="button button-quiet" data-action="ticket-status" data-status="closed">Close</button>` : html`<button class="button" data-action="ticket-status" data-status="open">Reopen</button>`}
      ${request?.subscription_id ? html`<a class="button" href="#/customers/${request.subscription_id}">Open the subscription</a>` : ''}
      ${request && ['add_users', 'reduce_users'].includes(request.kind) ? html`<button class="button button-primary" data-action="quote-new" data-company="${ticket.company_id}">Amendment quotation</button>` : ''}
    </div>
    ${request ? html`<p class="notice">${{ add_users: 'Request to add users', reduce_users: 'Request for fewer users from the renewal', non_renewal: 'Notice of non-renewal: auto-renewal is now off for this subscription' }[request.kind]}${request.users ? `: ${request.users} users in total (now ${request.current_users})` : ''}${request.from ? `, from ${fmtDate(request.from)}` : ''}.</p>` : ''}
    <ol class="thread">${messages.map(message => html`<li class="msg msg-${message.author} ${message.internal ? 'msg-internal' : ''}">
      <p class="who"><strong>${message.author === 'customer' ? message.customer_name || 'Customer' : message.author === 'staff' ? `${message.staff_name || 'JAKH'}${message.internal ? ' · internal note' : ''}` : 'Update'}</strong>
        <time datetime="${message.created_at}">${fmtDateTime(message.created_at)}</time></p><div class="pre" dir="auto">${message.body}</div>
      ${message.files?.length ? html`<p class="files">${message.files.map(file => html`<a href="/api/files/${file.id}" download>${raw(icon('download'))}<span>${file.name}</span> <span class="muted">${Math.max(1, Math.round(file.size / 1024))} KB</span></a>`)}</p>` : ''}</li>`)}</ol>
    ${ticket.status !== 'closed' ? html`<form class="card composer" data-form="ticket-reply">
      <label class="sr-only" for="reply-body">Reply</label><textarea id="reply-body" name="body" rows="4" required maxlength="10000" dir="auto" placeholder="Reply to the customer (they get an email with a link back to this ticket)…"></textarea>
      <div class="composer-foot"><label class="inline-field"><input type="checkbox" name="internal"> <span>Internal note: the customer does not see it</span></label>
        <label class="inline-field"><span>Attach</span> <input type="file" name="files" multiple accept="${FILE_ACCEPT}"></label>
        <button class="button button-primary" type="submit">Send</button></div></form>` : ''}
  </article>`;
  return { title: ticket.number, body };
}

// ---- Documents --------------------------------------------------------------------------------
const FILE_ACCEPT = '.png,.jpg,.jpeg,.heic,.heif,.pdf,.txt,.csv,.xlsx,.docx';
const FILE_TYPES = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', heic: 'image/heic', heif: 'image/heif', pdf: 'application/pdf', txt: 'text/plain', csv: 'text/csv',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' };
const fileSize = bytes => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);
const asBase64 = (blob, name) => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
  reader.onerror = () => reject(new Error(`${name} could not be read.`));
  reader.readAsDataURL(blob);
});
/** Sends the file in parts (the gateway takes requests up to 1 MB) and gives the upload to save with the document. */
async function uploadFile(file) {
  const problem = message => Object.assign(new Error(message), { field: 'file' });
  if (!file.size) throw problem('This file is empty.');
  if (file.size > 5 * 1024 * 1024) throw problem('Files must be under 5 MB.');
  const type = FILE_TYPES[file.name.split('.').at(-1).toLowerCase()] || file.type;   // some computers call a CSV an Excel file
  const { upload, part_bytes: size } = await api('POST', '/api/library/uploads', { name: file.name, type, size: file.size });
  for (let index = 0; index * size < file.size; index += 1) {
    await api('POST', '/api/library/uploads/part', { upload, index, data: await asBase64(file.slice(index * size, (index + 1) * size), file.name) });
  }
  return upload;
}
const libraryFields = () => [
  { name: 'title', label: 'Title', required: true, max: 160, wide: true },
  { name: 'access', label: 'Who can open it', type: 'select', required: true, wide: true, options: Object.entries(state.meta.libraryAccess) },
  { name: 'note', label: 'Note', type: 'textarea', rows: 3, max: 1000 },
];
const libraryFileField = { name: 'file', label: 'File', type: 'file', required: true, wide: true, accept: FILE_ACCEPT, help: 'PDF, Word, Excel, CSV, text or an image, up to 5 MB.' };

async function viewLibrary() {
  const { documents } = await api('GET', '/api/library');
  current = { documents };
  const link = file => html`<a href="/api/library/files/${file.id}" download>${raw(icon('download'))}<span dir="auto">${file.name}</span></a>`;
  const about = file => `${fileSize(file.size)} · ${fmtDateTime(file.created_at)}${file.added_by ? ` · ${file.added_by}` : ''}`;
  const body = html`<div class="toolbar"><p class="muted report-note">JAKH’s own documents. Customers never see this page.</p>
      ${isAdmin() ? html`<button class="button button-primary" data-action="library-new">${raw(icon('plus'))}<span>Add a document</span></button>` : ''}</div>
    ${documents.length ? html`<div class="library card">${documents.map(item => {
      const [newest, ...earlier] = item.files;
      return html`<section class="library-item">
      <div class="library-head"><h3 dir="auto">${item.title}</h3>${isAdmin() ? badge(state.meta.libraryAccess[item.access], item.access === 'admin' ? 'amber' : 'blue') : ''}</div>
      ${item.note ? html`<p class="pre" dir="auto">${item.note}</p>` : ''}
      <p class="library-file">${link(newest)}<span class="muted">${about(newest)}</span></p>
      ${earlier.length ? html`<details class="table-view"><summary>${plural(earlier.length, 'earlier version')}</summary>${earlier.map(file => html`<p class="library-file">${link(file)}<span class="muted">${about(file)}</span></p>`)}</details>` : ''}
      ${isAdmin() ? html`<p class="library-actions"><button class="link-button" data-action="library-version" data-id="${item.id}">Add a new version</button>
        <button class="link-button" data-action="library-edit" data-id="${item.id}">Change</button><button class="link-button" data-action="library-delete" data-id="${item.id}">Delete</button></p>` : ''}</section>`;
    })}</div>`
      : empty('No documents yet', isAdmin() ? 'Keep proposals, price notes and other internal files here, with every version.' : 'An admin adds documents here and chooses who can open them.')}`;
  return { title: 'Documents', body };
}

// ---- Reports -------------------------------------------------------------------------------------
// Charts follow one spec: columns at most 24px wide with a 4px rounded end, square at the
// baseline, hairline grid, compact ticks, a tooltip per column and the same numbers in a table.
const compactUsd = cents => {
  const dollars = cents / 100;
  const size = Math.abs(dollars);
  if (size >= 1_000_000) return `$${(dollars / 1_000_000).toFixed(size >= 10_000_000 ? 0 : 1)}M`;
  if (size >= 1000) return `$${(dollars / 1000).toFixed(size >= 10_000 ? 0 : 1)}K`;
  return `$${Math.round(dollars)}`;
};
const monthLabel = (month, withYear = false) => new Intl.DateTimeFormat('en-GB', { month: 'short', ...(withYear ? { year: 'numeric' } : {}), timeZone: 'UTC' })
  .format(new Date(`${month}-01T00:00:00Z`));
const percent = value => (value === null || value === undefined ? '—' : `${Math.round(value * 100)}%`);
/** Four equal steps of a round size (1, 2, 2.5 or 5 times a power of ten) that reach the largest value. */
function niceScale(value) {
  const rough = Math.max(value, 100) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map(factor => factor * power).find(candidate => candidate >= rough);
  return { max: step * 4, ticks: [0, 1, 2, 3, 4].map(index => index * step) };
}
function column(x, width, base, top) {
  const height = base - top;
  if (height <= 0) return '';
  const r = Math.min(4, height, width / 2);
  return `M${x},${base}V${top + r}Q${x},${top} ${x + r},${top}H${x + width - r}Q${x + width},${top} ${x + width},${top + r}V${base}Z`;
}

/** A column chart for one or two series over months; `id` keys the tooltip data. */
function columnChart(id, months, series, { label } = {}) {
  const W = 720; const H = 240; const left = 48; const right = 8; const top = 16; const bottom = 28;
  const { max, ticks } = niceScale(Math.max(0, ...series.flatMap(item => item.values)));
  const y = value => top + (H - top - bottom) * (1 - Math.max(0, value) / max);
  const slot = (W - left - right) / months.length;
  const bar = Math.min(24, (slot - 12) / series.length - 2);
  const group = bar * series.length + 2 * (series.length - 1);
  chartData.set(id, { months, series });
  const last = series.length === 1 ? series[0].values.at(-1) : null;
  return html`<figure class="viz" data-chart="${id}">
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}">
      ${ticks.map(value => html`<line class="viz-grid" x1="${left}" x2="${W - right}" y1="${y(value)}" y2="${y(value)}"></line>
        <text class="viz-tick" x="${left - 8}" y="${y(value) + 4}" text-anchor="end">${compactUsd(value)}</text>`)}
      ${months.map((month, index) => {
        const x0 = left + slot * index + (slot - group) / 2;
        return html`<g>${series.map((item, s) => html`<path d="${column(x0 + s * (bar + 2), bar, y(0), y(item.values[index]))}" class="key-${item.key}"></path>`)}
          <rect class="viz-hit" x="${left + slot * index}" y="${top}" width="${slot}" height="${H - top - bottom}" data-i="${index}" tabindex="0"
            aria-label="${monthLabel(month, true)}: ${series.map(item => `${item.label} ${compactUsd(item.values[index])}`).join(', ')}"></rect>
          <text class="viz-tick viz-x ${(months.length - 1 - index) % 2 ? 'alt' : ''}" x="${left + slot * index + slot / 2}" y="${H - 8}" text-anchor="middle">${monthLabel(month, month.endsWith('-01') || index === 0)}</text></g>`;
      })}
      ${last ? html`<text class="viz-value" x="${left + slot * (months.length - 1) + slot / 2}" y="${y(last) - 6}" text-anchor="middle">${compactUsd(last)}</text>` : ''}
    </svg>
    ${series.length > 1 ? html`<figcaption class="viz-legend">${series.map(item => html`<span><i class="key-${item.key}"></i>${item.label}</span>`)}</figcaption>` : ''}
    <div class="viz-tip" role="tooltip" hidden></div>
  </figure>`;
}
const chartData = new Map();

/** Hover and keyboard focus show every series for that month; text goes in with textContent. */
function wireCharts(root, extra = {}) {
  for (const figure of root.querySelectorAll('[data-chart]')) {
    const data = chartData.get(figure.dataset.chart);
    const tip = figure.querySelector('.viz-tip');
    const show = target => {
      const index = Number(target.dataset.i);
      tip.replaceChildren();
      const head = document.createElement('p');
      head.className = 'viz-tip-head';
      head.textContent = monthLabel(data.months[index], true);
      tip.append(head);
      const rows = [...data.series.map(item => [item.label, compactUsd(item.values[index]), item.key]), ...(extra[figure.dataset.chart]?.(index) || [])];
      for (const [name, value, key] of rows) {
        const row = document.createElement('p');
        const strong = document.createElement('strong');
        strong.textContent = value;
        const swatch = document.createElement('i');
        swatch.className = key ? `key-${key}` : 'none';
        row.append(swatch, strong, ` ${name}`);
        tip.append(row);
      }
      const box = target.getBoundingClientRect();
      const frame = figure.getBoundingClientRect();
      tip.hidden = false;
      // Beside the column, on the side with more room, so the tooltip never hides what it describes.
      const centre = box.left - frame.left + box.width / 2;
      const x = Math.min(Math.max(centre > frame.width / 2 ? centre - tip.offsetWidth - 18 : centre + 18, 0), frame.width - tip.offsetWidth);
      tip.style.transform = `translate(${x}px, 0)`;
      figure.querySelectorAll('.viz-hit.on').forEach(item => item.classList.remove('on'));
      target.classList.add('on');
    };
    const hide = () => { tip.hidden = true; figure.querySelectorAll('.viz-hit.on').forEach(item => item.classList.remove('on')); };
    figure.addEventListener('pointerover', event => { if (event.target.matches('.viz-hit')) show(event.target); });
    figure.addEventListener('focusin', event => { if (event.target.matches('.viz-hit')) show(event.target); });
    figure.addEventListener('pointerleave', hide);
    figure.addEventListener('focusout', hide);
  }
}

async function viewReports() {
  const r = await api('GET', '/api/reports');
  const months = r.movement.map(row => row.month);
  const rec = r.recurring;
  const signed = cents => (cents > 0 ? `+${usd(cents)}` : cents < 0 ? `−${usd(-cents)}` : '—');
  const body = html`<div class="toolbar"><p class="muted report-note">The last 12 months, in US dollars (AED at 3.6725). Recurring revenue counts customers in onboarding and active.</p>
      <a class="button" href="/api/reports/mrr.csv" download>${raw(icon('download'))}<span>Revenue movement (CSV)</span></a></div>
    <section class="kpis">
      ${kpi('#/customers', 'Monthly recurring revenue', usd(rec.mrr_cents), `${usd(rec.arr_cents)} a year`)}
      ${kpi('#/customers', 'Customers', String(rec.customers), `${plural(rec.users, 'user')}${rec.average_per_customer_cents ? ` · ${usd(rec.average_per_customer_cents)} each a month` : ''}`)}
      ${kpi('#/reports', 'Growth in 12 months', rec.growth === null ? '—' : `${rec.growth >= 0 ? '+' : '−'}${Math.abs(Math.round(rec.growth * 100))}%`, rec.twelve_months_ago_cents ? `from ${usd(rec.twelve_months_ago_cents)} a month` : 'no revenue 12 months ago')}
      ${kpi('#/reports', 'Net revenue retention', percent(rec.net_revenue_retention), 'what last year’s customers pay now')}
    </section>
    <div class="report-grid">
      <section class="card wide">
        <header class="card-head"><h3>Monthly recurring revenue</h3></header>
        ${columnChart('mrr', months, [{ label: 'Recurring revenue', key: 'blue', values: r.movement.map(row => row.mrr_cents) }], { label: 'Monthly recurring revenue by month' })}
        <details class="table-view"><summary>How it moved, month by month</summary>
          <div class="table-wrap"><table class="table numbers"><thead><tr><th>Month</th><th>New</th><th>More</th><th>Less</th><th>Ended</th><th>Net</th><th>End of month</th></tr></thead>
          <tbody>${[...r.movement].reverse().map(row => html`<tr><td>${monthLabel(row.month, true)}</td><td>${signed(row.new_cents)}</td><td>${signed(row.expansion_cents)}</td>
            <td>${signed(row.contraction_cents)}</td><td>${signed(row.churn_cents)}</td><td><strong>${signed(row.net_cents)}</strong></td><td>${usd(row.mrr_cents)}</td></tr>`)}</tbody></table></div>
          <p class="muted small">More and less: users added or removed, price changes and pauses. Ended: subscriptions that ended.</p></details>
      </section>
      <section class="card">
        <header class="card-head"><h3>Pipeline forecast</h3><a href="#/pipeline">Pipeline</a></header>
        <div class="table-wrap"><table class="table numbers"><thead><tr><th>Expected close</th><th>Deals</th><th>Monthly value</th><th>Weighted</th></tr></thead>
          <tbody>${r.forecast.map((row, index) => html`<tr><td>${monthLabel(row.month, true)}${index === 0 ? html`<span class="muted small"> (and late)</span>` : ''}</td><td>${row.deals || '—'}</td>
            <td>${row.mrr_cents ? usd(row.mrr_cents) : '—'}</td><td><strong>${row.weighted_cents ? usd(row.weighted_cents) : '—'}</strong></td></tr>`)}</tbody></table></div>
        <p class="muted small">Weighted by stage: ${r.by_stage.map(row => `${row.label} ${Math.round(row.probability * 100)}%`).join(', ')}.${r.undated_open ? ` ${plural(r.undated_open, 'open deal')} without an expected close date ${r.undated_open === 1 ? 'is' : 'are'} not counted.` : ''}</p>
      </section>
      <section class="card">
        <header class="card-head"><h3>Selling, last 12 months</h3></header>
        ${details([['Win rate', `${percent(r.sales.win_rate)}${r.sales.won + r.sales.lost ? ` (${r.sales.won} won, ${r.sales.lost} lost)` : ''}`],
          ['Typical time to win', r.sales.median_days_to_close === null ? '—' : plural(r.sales.median_days_to_close, 'day')],
          ['Average new customer', r.sales.average_won_mrr_cents ? html`${usd(r.sales.average_won_mrr_cents)}<span class="per">/mo</span>` : '—'],
          ['Why deals were lost', r.sales.lost_reasons.length ? r.sales.lost_reasons.map(row => `${row.label} ${row.count}`).join(', ') : '—']])}
        <h4 class="subhead">Website and email enquiries</h4>
        ${r.enquiries.total ? html`<div class="table-wrap"><table class="table numbers"><thead><tr><th>Form</th><th>Received</th><th>Became deals</th></tr></thead>
          <tbody>${r.enquiries.by_kind.map(row => html`<tr><td>${row.kind === 'email' ? 'Email' : label('enquiryKinds', row.kind)}</td><td>${row.total}</td><td>${row.converted} (${percent(row.converted / row.total)})</td></tr>`)}</tbody></table></div>`
          : html`<p class="muted">No enquiries in the last 12 months.</p>`}
      </section>
      <section class="card wide">
        <header class="card-head"><h3>Where customers come from</h3></header>
        ${r.sources.length ? html`<div class="table-wrap"><table class="table numbers"><thead><tr><th>Source</th><th>Deals</th><th>Open</th><th>Won</th><th>Win rate</th><th>Won, monthly</th></tr></thead>
          <tbody>${r.sources.map(row => html`<tr><td>${row.label}</td><td>${row.deals}</td><td>${row.open}</td><td>${row.won}</td><td>${percent(row.win_rate)}</td><td>${row.won_mrr_cents ? usd(row.won_mrr_cents) : '—'}</td></tr>`)}</tbody></table></div>
          <p class="muted small">Deals created in the last 12 months, by the source set on each deal.</p>` : html`<p class="muted">No deals in the last 12 months.</p>`}
      </section>
      <section class="card wide">
        <header class="card-head"><h3>Money in</h3><a href="#/billing">Billing</a></header>
        ${columnChart('cash', months, [{ label: 'Invoiced', key: 'blue', values: r.cash.map(row => row.invoiced_cents) },
          { label: 'Received', key: 'orange', values: r.cash.map(row => row.received_cents) }], { label: 'Invoiced and received by month' })}
        <details class="table-view"><summary>Month by month</summary>
          <div class="table-wrap"><table class="table numbers"><thead><tr><th>Month</th><th>Invoiced</th><th>Received</th></tr></thead>
          <tbody>${[...r.cash].reverse().map(row => html`<tr><td>${monthLabel(row.month, true)}</td><td>${usd(row.invoiced_cents)}</td><td>${usd(row.received_cents)}</td></tr>`)}</tbody></table></div>
          <p class="muted small">Invoiced: issued invoices less credit notes, by issue date. Received: payments recorded, by payment date.</p></details>
        <h4 class="subhead">Owed to you, by how late</h4>
        <div class="table-wrap"><table class="table numbers"><thead><tr><th>Due</th><th>Invoices</th><th>Balance</th></tr></thead>
          <tbody>${r.aging.map(row => html`<tr class="${row.key !== 'current' && row.cents ? 'late' : ''}"><td>${row.label}</td><td>${row.invoices || '—'}</td><td>${row.cents ? usd(row.cents) : '—'}</td></tr>`)}</tbody></table></div>
      </section>
    </div>`;
  const byMonth = r.movement;
  return {
    title: 'Reports', body,
    after: main => wireCharts(main, { mrr: index => [['new', signed(byMonth[index].new_cents)], ['more', signed(byMonth[index].expansion_cents)],
      ['less', signed(byMonth[index].contraction_cents)], ['ended', signed(byMonth[index].churn_cents)]] }),
  };
}

// ---- Settings ------------------------------------------------------------------------------------
function teamCard({ users }) {
  return html`<section class="card">
    <header class="card-head"><h3>Team</h3><button type="button" class="link-button" data-action="user-invite">Invite someone</button></header>
    <div class="items">${users.map(user => html`<div class="item">
      <span class="item-main"><strong>${user.name}${user.id === state.user.id ? ' (you)' : ''}</strong>
        <span class="muted">${user.email} · ${state.meta.teamRoles[user.role]}${!user.active ? ' · no access' : user.invited ? (user.invite_expired ? ' · invitation expired' : ' · invited, no password yet')
          : user.seen_at ? ` · active ${ago(new Date(user.seen_at).toISOString())}` : ''}${user.two_factor ? ' · two-step sign-in' : ''}</span></span>
      <span class="row-buttons">${user.invited && user.active ? html`<button type="button" class="link-button" data-action="user-resend" data-id="${user.id}">Send the invitation again</button>` : ''}
        <button type="button" class="link-button" data-action="user-edit" data-id="${user.id}">Change</button></span></div>`)}</div>
    <p class="muted small">Admins can do everything. Sales: enquiries, deals, quotations, companies and onboarding. Finance: invoices, payments, customers and companies. Support: tickets, announcements and portal access. Everyone can read everything except exports.</p>
  </section>`;
}

async function viewSettings() {
  const admin = isAdmin();
  const [settings, account, legal, automation, inbound, users] = await Promise.all([api('GET', '/api/settings'), api('GET', '/api/account'),
    admin ? api('GET', '/api/legal') : { documents: [] }, admin ? api('GET', '/api/automation') : { runs: [] }, admin ? api('GET', '/api/inbound') : { emails: [] },
    admin ? api('GET', '/api/users') : { users: [] }]);
  const privacyLog = admin ? await api('GET', '/api/privacy') : { log: [] };
  state.settings = settings;
  const missing = [
    !settings.bank_iban && 'Bank details (VAT and invoicing): customers cannot pay by transfer without them.',
    !settings.support_phone && 'A phone for urgent requests (below).',
    !settings.business_address && 'Your business address (Letterhead).',
    settings.contract_basis === 'agreement' && !settings.agreement_published && 'The contract of an order (Agreement): publish the subscription agreement, or choose the signed proposal.',
  ].filter(Boolean);
  const body = html`<div class="settings">
    ${admin ? html`${teamCard(users)}
    <section class="card"><header class="card-head"><h3>Website enquiries</h3></header>
      ${settings.intake_configured ? html`<p class="notice notice-good">Connected. Forms on jakh.net are saved here${settings.last_enquiry_at ? html`; the last one arrived ${ago(settings.last_enquiry_at)}` : ''}.</p>`
        : html`<p class="notice">Not connected yet: the website's intake key has not been set on this server. Until it is, website forms are delivered by email instead.</p>`}
      <p class="muted small">Replies are due within one working day (UAE weekend: Saturday and Sunday; UAE public holidays as announced by MoHRE are skipped).</p>
    </section>
    <form class="card form-grid" data-form="settings">
      <header class="card-head wide"><h3>Business defaults</h3></header>
      <div class="field"><label for="s-name">Business name</label><input id="s-name" name="business_name" value="${settings.business_name}" maxlength="80" required></div>
      <div class="field"><label for="s-prefix">Invoice number prefix</label><input id="s-prefix" name="invoice_prefix" value="${settings.invoice_prefix}" maxlength="12" required></div>
      <div class="field"><label for="s-currency">Currency</label><select id="s-currency" name="default_currency">${Object.keys(state.meta.currencies).map(code => html`<option ${code === settings.default_currency ? raw('selected') : ''}>${code}</option>`)}</select></div>
      <div class="wide"><h4>Software prices: the website's user packs</h4>
        <div class="table-wrap"><table class="table"><thead><tr><th>Pack</th><th class="num">Users</th><th class="num">Per month</th><th class="num">Per user</th></tr></thead>
          <tbody>${USER_PACKS.map(pack => html`<tr><td>${packName(pack)}</td><td class="num">${pack.price === null ? `Up to ${pack.users}` : pack.users}</td>
            <td class="num">${pack.price === null ? '' : usd(pack.price * 100)}</td><td class="num">${usd(pack.rate * 100)}</td></tr>`)}</tbody></table></div>
        <p class="help">Every app is in every pack. Extra users cost the pack's per-user rate, and the cheaper pack total applies. More than ${PACK_MAX_USERS} users is priced on request: enter the agreed price.
          Google Cloud hosting is separate and paid to Google. New deals, quotations and customers start from the pack for their users; existing ones keep their saved prices. Packs follow the website's US dollar prices; in dirhams they are the same prices at 3.6725 to the dollar.</p></div>
      <div class="wide"><button class="button button-primary" type="submit">Save defaults</button></div>
    </form>
    <form class="card form-grid quote-settings" data-form="quote-settings">
      <header class="card-head wide"><h3>Letterhead and quotations</h3></header>
      <p class="help wide">Printed at the top of every document. Empty fields are left off. Use a public business email: customers see it and their replies go to it.</p>
      <div class="field wide"><label for="q-legal">Legal name</label><input id="q-legal" name="legal_name" value="${settings.legal_name}" maxlength="120" required></div>
      <div class="field wide"><label for="q-address">Address</label><textarea id="q-address" name="business_address" rows="2" maxlength="500" dir="auto">${settings.business_address}</textarea></div>
      <div class="field"><label for="q-email">Email</label><input id="q-email" type="email" name="business_email" value="${settings.business_email}"></div>
      <div class="field"><label for="q-phone">Phone</label><input id="q-phone" type="tel" name="business_phone" value="${settings.business_phone}"></div>
      <div class="field"><label for="q-web">Website</label><input id="q-web" name="business_website" value="${settings.business_website}"></div>
      <div class="field"><label for="q-valid">Valid for (days)</label><input id="q-valid" type="number" name="quote_validity_days" min="1" max="365" value="${settings.quote_validity_days}" required></div>
      <div class="field"><label for="q-taxname">Tax name on quotations</label><input id="q-taxname" name="quote_tax_label" value="${settings.quote_tax_label}" maxlength="30"></div>
      <div class="field wide"><label for="q-terms-en">Terms (English)</label><textarea id="q-terms-en" name="quote_terms_en" rows="5" maxlength="4000">${settings.quote_terms_en}</textarea></div>
      <div class="field wide"><label for="q-terms-ar">Terms (Arabic)</label><textarea id="q-terms-ar" name="quote_terms_ar" rows="5" maxlength="4000" dir="rtl" lang="ar">${settings.quote_terms_ar}</textarea></div>
      <p class="help wide">New quotations copy these; quotations already made keep their own. {payment_terms_days}, {notice_days} and {agreement_version} are filled in on the document.</p>
      <div class="wide"><button class="button button-primary" type="submit">Save letterhead and quotations</button></div>
    </form>
    <form class="card form-grid" data-form="billing-settings">
      <header class="card-head wide"><h3>VAT and invoicing</h3></header>
      ${settings.vat_charged ? html`<p class="notice notice-good wide">VAT is charged at ${settings.vat_rate_bp / 100}% and invoices are tax invoices with your TRN.</p>`
        : html`<p class="notice wide">No TRN yet, so no VAT is charged and invoices are plain invoices. Enter the TRN once JAKH Enterprises is registered.</p>`}
      <div class="field"><label for="b-trn">TRN (tax registration number)</label><input id="b-trn" name="tax_number" value="${settings.tax_number}" maxlength="40" dir="ltr" inputmode="numeric"></div>
      <div class="field"><label for="b-vat">VAT rate (%)</label><input id="b-vat" name="vat_rate" inputmode="decimal" value="${centsToInput(settings.vat_rate_bp)}" required><p class="help">The UAE standard rate is 5%.</p></div>
      <div class="field"><label for="b-days">Invoices due after (days)</label><input id="b-days" type="number" name="payment_terms_days" min="0" max="120" value="${settings.payment_terms_days}" required></div>
      <div class="field"><label for="b-bank">Bank</label><input id="b-bank" name="bank_name" value="${settings.bank_name}" maxlength="80"></div>
      <div class="field"><label for="b-account">Account name</label><input id="b-account" name="bank_account_name" value="${settings.bank_account_name}" maxlength="120"></div>
      <div class="field"><label for="b-iban">IBAN</label><input id="b-iban" name="bank_iban" value="${settings.bank_iban}" maxlength="40" dir="ltr"></div>
      <div class="field"><label for="b-swift">SWIFT/BIC</label><input id="b-swift" name="bank_swift" value="${settings.bank_swift}" maxlength="20" dir="ltr"></div>
      <p class="help wide">Tax invoices show both parties' details and TRNs, VAT per line and, for USD invoices, the totals in AED at 3.6725. Have your accountant check one before you rely on it. The UAE has announced mandatory e-invoicing through accredited providers, phased in from 2026 to 2027 by company size; these PDFs are not e-invoices.</p>
      <div class="wide"><button class="button button-primary" type="submit">Save VAT and invoicing</button></div>
    </form>
    <form class="card form-grid" data-form="portal-settings">
      <header class="card-head wide"><h3>Customer portal</h3>${missing.length ? badge(`${missing.length} missing`, 'amber') : badge('Ready', 'green')}</header>
      ${missing.length ? html`<div class="notice wide"><p>Before the first customer signs in:</p><ul class="plain">${missing.map(text => html`<li>${text}</li>`)}</ul></div>` : ''}
      <p class="help wide">Customers read this on their Support page. Empty fields are left off.</p>
      <div class="field"><label for="ps-phone">Phone for urgent requests</label><input id="ps-phone" type="tel" name="support_phone" value="${settings.support_phone}" maxlength="40" dir="ltr"></div>
      <div class="field"><label for="ps-named">Support contacts per customer</label><input id="ps-named" type="number" name="named_contacts" min="1" max="50" value="${settings.named_contacts}" required><p class="help">Who may send support requests. The customer's admins choose them.</p></div>
      <div class="field wide"><label for="ps-hours-en">Support hours (English)</label><textarea id="ps-hours-en" name="support_hours_en" rows="2" maxlength="500">${settings.support_hours_en}</textarea></div>
      <div class="field wide"><label for="ps-hours-ar">Support hours (Arabic)</label><textarea id="ps-hours-ar" name="support_hours_ar" rows="2" maxlength="500" dir="rtl" lang="ar">${settings.support_hours_ar}</textarea></div>
      <div class="field wide"><label for="ps-times-en">How soon we answer (English)</label><textarea id="ps-times-en" name="support_times_en" rows="5" maxlength="1000">${settings.support_times_en}</textarea></div>
      <div class="field wide"><label for="ps-times-ar">How soon we answer (Arabic)</label><textarea id="ps-times-ar" name="support_times_ar" rows="5" maxlength="1000" dir="rtl" lang="ar">${settings.support_times_ar}</textarea></div>
      <div class="wide"><button class="button button-primary" type="submit">Save the portal settings</button></div>
    </form>
    <form class="card form-grid" data-form="automation-settings">
      <header class="card-head wide"><h3>Automation</h3><button type="button" class="link-button" data-action="automation-run">Run the daily round now</button></header>
      <p class="help wide">Every morning after 07:00 UAE time: auto-renewing terms that ended are renewed, next-period invoices for active subscriptions (not after the term of one that does not renew), and payment reminders 3 days before the due date, on it, 7 and 14 days late, then the notice before suspension. Customers hear of a renewal 30 days before their last day to say no, and that it happened. You get an email with what happened and what needs you.</p>
      <div class="field wide"><label for="au-mode">Subscription invoices</label><select id="au-mode" name="auto_invoice">${Object.entries(state.meta.autoInvoice).map(([key, text]) => html`<option value="${key}" ${settings.auto_invoice === key ? raw('selected') : ''}>${text}</option>`)}</select></div>
      <div class="field"><label for="au-days">Days before the period starts</label><input id="au-days" type="number" name="auto_invoice_days" min="0" max="31" value="${settings.auto_invoice_days}" required></div>
      <div class="field"><label for="au-rem">Payment reminders</label><select id="au-rem" name="reminders_enabled"><option value="1" ${settings.reminders_enabled ? raw('selected') : ''}>On</option><option value="0" ${settings.reminders_enabled ? '' : raw('selected')}>Off</option></select></div>
      ${automation.runs.length ? html`<div class="wide items">${automation.runs.slice(0, 5).map(run => html`<div class="item"><span class="item-main"><strong>${fmtDate(run.day)}</strong>
        <span class="muted">${run.result.renewed ? `${run.result.renewed} renewed · ` : ''}${run.result.invoices_drafted} drafted · ${run.result.invoices_sent} emailed · ${run.result.reminders} reminders · ${run.result.suspension_notices} suspension notices${run.result.needs_you.length ? ` · ${run.result.needs_you.length} need you` : ''}</span></span></div>`)}</div>` : html`<p class="muted small wide">Not run yet.</p>`}
      <div class="wide"><button class="button button-primary" type="submit">Save automation</button></div>
    </form>
    <form class="card form-grid" data-form="inbound-settings">
      <header class="card-head wide"><h3>Replies by email</h3>${settings.inbound_configured && settings.inbound_address ? badge('On', 'green') : badge('Not set up', 'amber')}</header>
      <p class="help wide">Customers can answer a support reply straight from their email. Mail to the support address goes to Brevo, which passes it to JAKH CRM: with the ticket number in the subject it is added to that ticket; from a portal user it opens a new ticket; from another contact it goes into the company's history; from anyone else it becomes an enquiry. Setting it up (DNS and Brevo) is in the runbook.</p>
      <div class="field"><label for="in-address">Support address</label><input id="in-address" type="email" name="inbound_address" value="${settings.inbound_address}" maxlength="254" placeholder="support@reply.jakh.net"></div>
      <div class="field"><label>Webhook key</label><p class="static">${settings.inbound_configured ? 'Set on the server' : html`Not set: <code>node bin/crm.mjs set-inbound-key</code> on the server`}</p></div>
      ${inbound.emails.length ? html`<div class="wide items">${inbound.emails.slice(0, 6).map(row => html`<div class="item"><span class="item-main"><strong dir="auto">${row.subject}</strong>
        <span class="muted">${row.from_address} · ${fmtDateTime(row.received_at)} · ${{ ticket_reply: 'added to the ticket', ticket_note: 'internal note on the ticket', new_ticket: 'new ticket', history: 'company history', enquiry: 'new enquiry', ignored: 'ignored (automatic or no sender)' }[row.outcome] || row.outcome}</span></span>
        ${row.ticket_id ? html`<a href="#/support/${row.ticket_id}">Open</a>` : row.enquiry_id ? html`<a href="#/enquiries/${row.enquiry_id}">Open</a>` : row.company_id ? html`<a href="#/companies/${row.company_id}">Open</a>` : ''}</div>`)}</div>`
        : html`<p class="muted small wide">No email received yet.</p>`}
      <div class="wide"><button class="button button-primary" type="submit">Save</button></div>
    </form>
    <form class="card form-grid" data-form="demo-settings">
      <header class="card-head wide"><h3>Demos</h3></header>
      <p class="help wide">Used when you send a calendar invitation from a deal, and in replies to website demo requests.</p>
      <div class="field wide"><label for="dm-link">Video meeting link</label><input id="dm-link" type="url" name="meeting_link" value="${settings.meeting_link}" maxlength="500" placeholder="https://meet.google.com/…"><p class="help">Your usual Google Meet, Teams or Zoom room. You can change it per invitation.</p></div>
      <div class="field"><label for="dm-minutes">Demo length (minutes)</label><input id="dm-minutes" type="number" name="demo_minutes" min="15" max="240" step="15" value="${settings.demo_minutes}" required></div>
      <div class="field"><label for="dm-days">Demo accounts last (days)</label><input id="dm-days" type="number" name="demo_access_days" min="1" max="14" value="${settings.demo_access_days}" required>
        <p class="help">${settings.demo_access_configured ? 'Connected to demo.jakh.net.' : 'Not connected yet: the demo key is set on the server.'}</p></div>
      <div class="field wide"><label for="dm-booking">Booking page</label><input id="dm-booking" type="url" name="booking_url" value="${settings.booking_url}" maxlength="500" placeholder="https://calendar.app.google/…"><p class="help">Optional: a page where people pick a time themselves (Google Calendar appointment schedule, Microsoft Bookings, Calendly). Replies to demo requests offer it.</p></div>
      <div class="wide"><button class="button button-primary" type="submit">Save</button></div>
    </form>
    <form class="card form-grid" data-form="agreement-settings">
      <header class="card-head wide"><h3>Agreement</h3></header>
      <div class="wide items">${legal.documents.map(doc => html`<div class="item">
        <span class="item-main"><strong>${doc.title}, version ${doc.version}</strong><span class="muted">${doc.status === 'published' ? `Published ${fmtDate(doc.published_at.slice(0, 10))}` : 'Draft for legal review: not published'}</span></span>
        <span class="row-buttons"><button type="button" class="link-button" data-action="legal-view" data-id="${doc.id}">Read</button>
          ${doc.status === 'draft' ? html`<button type="button" class="link-button" data-action="legal-edit" data-id="${doc.id}">Edit</button><button type="button" class="link-button" data-action="legal-publish" data-id="${doc.id}">Publish</button>`
            : html`<button type="button" class="link-button" data-action="legal-version" data-id="${doc.id}">New version</button>`}</span></div>`)}</div>
      <p class="help wide">The standard agreement quotations refer to once it is published. It is a starting draft written for JAKH; a UAE lawyer should review it before you publish it.</p>
      <div class="field wide"><label for="a-basis">An accepted quotation is an order under</label><select id="a-basis" name="contract_basis">${Object.entries(state.meta.contractBases).map(([key, text]) => html`<option value="${key}" ${settings.contract_basis === key ? raw('selected') : ''}>${text}</option>`)}</select>
        <p class="help">One contract per customer. Ask the lawyer which of the two it is. An agreement counts only once it is published; quotations already sent keep their terms.</p></div>
      <div class="field"><label for="a-notice">Notice before renewal (days)</label><input id="a-notice" type="number" name="notice_days" min="1" max="180" value="${settings.notice_days}" required></div>
      <div class="field"><label for="a-suspend">Overdue days before suspension</label><input id="a-suspend" type="number" name="suspension_days" min="1" max="180" value="${settings.suspension_days}" required></div>
      <div class="field"><label for="a-export">Days to collect the final backup</label><input id="a-export" type="number" name="export_days" min="7" max="180" value="${settings.export_days}" required></div>
      <div class="field"><label for="a-law">Governing law</label><input id="a-law" name="jurisdiction" value="${settings.jurisdiction}" maxlength="120" required></div>
      <div class="field wide"><label for="a-courts">Courts</label><input id="a-courts" name="courts" value="${settings.courts}" maxlength="120" required><p class="help">For example "Dubai, United Arab Emirates". Left as a placeholder until the licence emirate is chosen.</p></div>
      <div class="wide"><button class="button button-primary" type="submit">Save agreement settings</button></div>
    </form>
    <section class="card"><header class="card-head"><h3>Your data</h3></header>
      <p>Download everything for safekeeping: a complete backup (all records and history, JSON) or spreadsheets (CSV, opens in Excel).</p>
      <div class="actions"><a class="button button-primary" href="/api/export/backup.json" download>${raw(icon('download'))}<span>Complete backup</span></a>
        ${['enquiries', 'companies', 'contacts', 'deals', 'quotes', 'subscriptions', 'invoices', 'activities'].map(table => html`<a class="button" href="/api/export/${table}.csv" download>${table === 'subscriptions' ? 'Customers' : table[0].toUpperCase() + table.slice(1)}</a>`)}</div>
      <p class="muted small">Backups contain personal data from enquiries. Keep them somewhere private.</p>
    </section>
    <form class="card form-grid" data-form="privacy-settings">
      <header class="card-head wide"><h3>Personal data requests</h3><button type="button" class="link-button" data-action="privacy-clean">Clean up now</button></header>
      <p class="help wide">When someone asks what you hold about them, or asks you to erase it (UAE PDPL and most customers' own laws): find them by email, download their data, or erase it. Invoices, quotations, signed acceptances and payments are kept, as the law requires; they name the company, not the person.</p>
      <div class="wide actions"><button type="button" class="button" data-action="privacy-find">Find a person by email</button></div>
      <div class="field"><label for="pr-days">Delete spam enquiries after (days)</label><input id="pr-days" type="number" name="spam_retention_days" min="7" max="3650" value="${settings.spam_retention_days}" required>
        <p class="help">Checked every morning, with ignored automatic emails and expired sign-in links.</p></div>
      ${privacyLog.log.length ? html`<div class="wide items">${privacyLog.log.slice(0, 5).map(row => html`<div class="item"><span class="item-main"><strong>${row.action === 'erase' ? 'Erased' : 'Exported'}</strong>
        <span class="muted">${fmtDateTime(row.created_at)}${row.user_name ? ` · ${row.user_name}` : ''} · ${Object.entries(row.counts).filter(([, n]) => n).map(([key, n]) => `${n} ${key.replace(/_/g, ' ')}`).join(', ') || 'nothing found'}</span></span></div>`)}</div>` : ''}
      <div class="wide"><button class="button button-primary" type="submit">Save</button></div>
    </form>
` : ''}
    <form class="card form-grid" data-form="password" autocomplete="on">
      <header class="card-head wide"><h3>Account</h3></header>
      <p class="wide">Signed in as <strong>${state.user.email}</strong> · ${plural(account.sessions, 'signed-in device')}</p>
      <input type="email" name="username" value="${state.user.email}" autocomplete="username" hidden>
      <div class="field"><label for="p-current">Current password</label><input id="p-current" type="password" name="current" autocomplete="current-password" required></div>
      <div class="field"><label for="p-new">New password</label><input id="p-new" type="password" name="password" autocomplete="new-password" minlength="12" required><p class="help">At least 12 characters.</p></div>
      <div class="wide actions"><button class="button button-primary" type="submit">Change password</button><button class="button button-quiet" type="button" data-action="sign-out-all">Sign out on every device</button></div>
    </form>
    <section class="card">
      <header class="card-head"><h3>Two-step sign-in</h3>${account.two_factor.enabled ? badge('On', 'green') : badge('Off', 'amber')}</header>
      ${account.two_factor.enabled
        ? html`<p>Each sign-in asks for your password and a 6-digit code from your authenticator app. ${plural(account.two_factor.recovery_left, 'recovery code')} left for when your phone is not at hand.</p>
          <div class="actions"><button class="button" type="button" data-action="2fa-recovery">New recovery codes</button><button class="button button-quiet" type="button" data-action="2fa-disable">Turn off</button></div>`
        : html`<p>Turn this on so a stolen password is not enough to open JAKH CRM, which holds your customers, contracts and invoices. Each sign-in will also ask for a 6-digit code from an authenticator app on your phone (Google or Microsoft Authenticator, 1Password, Apple Passwords and others).</p>
          <div class="actions"><button class="button button-primary" type="button" data-action="2fa-setup">Turn on two-step sign-in</button></div>`}
    </section>
    <section class="card"><header class="card-head"><h3>On this server</h3></header>${details([
      ['Signed in as', `${state.user.name} · ${state.meta.teamRoles[state.user.role] || state.user.role}`],
      ['Email to customers', state.services.email ? 'Connected (Brevo)' : 'Not connected'], ['PDF documents', state.services.pdf ? 'Connected (sandboxed renderer)' : 'Not connected: Print is used instead'],
      ['Card payments', state.services.cards ? `Connected (Stripe${state.services.cards === 'test' ? ', test mode' : ''})` : 'Not set up: customers pay by bank transfer'],
      ['Version', state.version]])}</section>
  </div>`;
  return { title: 'Settings', body };
}

// ---- New-record dialogs ------------------------------------------------------------------------
async function newDeal(companyId = null) {
  const { companies, subscriptions } = await api('GET', '/api/options');
  const currency = subscriptions.findLast(sub => sub.company_id === companyId)?.currency || state.settings.default_currency;
  openForm({
    title: 'New deal',
    values: { company_id: companyId, stage: 'new', source: 'outbound', owner_id: state.user.id, price_cents: listRate(currency), currency, next_step_date: workday(1),
      title: companyId ? `${companies.find(item => item.id === companyId)?.name} — JAKH ERP` : '' },
    fields: [
      { name: 'company_id', label: 'Company', type: 'select', numeric: true, blank: 'Create a new company', options: companies.map(item => [item.id, item.name]), wide: true },
      { name: 'company_name', label: 'New company name', max: 160, help: 'Used when “Create a new company” is chosen.' },
      { name: 'title', label: 'Deal name', required: true, max: 160 },
      { name: 'stage', label: 'Stage', type: 'select', required: true, options: openStages().map(stage => [stage.id, stage.label]) },
      { name: 'source', label: 'Source', type: 'select', required: true, options: state.meta.sources },
      salesPersonField(),
      { name: 'users', label: 'Users (estimate)', type: 'number', min: 1, max: 100000 },
      priceField({ currency, auto: true }),
      { name: 'currency', label: 'Currency', type: 'select', required: true, options: Object.keys(state.meta.currencies).map(code => [code, code]) },
      { name: 'expected_close', label: 'Expected close', type: 'date' },
      { name: 'next_step', label: 'Next step', type: 'textarea', rows: 2, max: 2000 },
      { name: 'next_step_date', label: 'Next step date', type: 'date' },
    ],
    onChange: (name, data, form) => {
      if (['company_id', 'company_name'].includes(name) && !form.elements.title.dataset.touched) {
        const company = data.company_id ? companies.find(item => item.id === data.company_id)?.name : data.company_name;
        if (company) form.elements.title.value = `${company} — JAKH ERP`;
      }
      if (name === 'title') form.elements.title.dataset.touched = '1';
      packPricing(name, data, form, { auto: true });
    },
    submitLabel: 'Create deal',
    onSubmit: async values => {
      const { company_name: name, ...deal } = values;
      const result = await api('POST', '/api/deals', { ...deal, company: deal.company_id ? undefined : { name } });
      toast('Deal created.');
      go(`#/deals/${result.id}`);
    },
  });
}

function newCompany() {
  openForm({
    title: 'New company', fields: companyFields(), submitLabel: 'Add company',
    onSubmit: async values => {
      const result = await api('POST', '/api/companies', values);
      toast('Company added.');
      go(`#/companies/${result.id}`);
    },
  });
}

async function newCustomer(companyId) {
  const { companies } = await api('GET', '/api/options');
  openForm({
    title: 'Add a customer subscription',
    intro: 'For a customer who did not come through a deal here. Won deals create their subscription themselves.',
    values: { company_id: companyId, status: 'onboarding', implementation_stage: 'kickoff', billing_cycle: 'monthly', price_cents: null, currency: state.settings.default_currency, start_date: todayUae() },
    fields: [{ name: 'company_id', label: 'Company', type: 'select', numeric: true, required: true, blank: 'Choose…', options: companies.map(item => [item.id, item.name]), wide: true }, ...subscriptionFields({ auto: true })],
    onChange: (name, data, form) => packPricing(name, data, form, { auto: true }),
    submitLabel: 'Add customer',
    onSubmit: async values => {
      const result = await api('POST', '/api/customers', values);
      toast('Customer added.');
      go(`#/customers/${result.id}`);
    },
  });
}

function wonForm(deal, overrides = {}, lead = '') {
  const values = { users: deal.users, price_cents: deal.price_cents, currency: deal.currency, billing_cycle: 'monthly', start_date: todayUae(), go_live_target: addDays(todayUae(), 90),
    implementation_stage: 'kickoff', next_step: 'Kick-off meeting: scope, data to migrate, users and roles', next_step_date: workday(3), ...overrides };
  openForm({
    title: 'Deal won', intro: `${lead}This starts the customer subscription and its implementation. You can change everything later.`,
    values,
    onChange: (name, data, form) => packPricing(name, data, form, { auto: false }),
    fields: [...subscriptionFields({ withStatus: false, values }).filter(field => field.name !== 'notes'),
      { name: 'next_step', label: 'First step', type: 'textarea', rows: 2, max: 2000 }, { name: 'next_step_date', label: 'Date', type: 'date' }],
    submitLabel: 'Mark won',
    onSubmit: async values => {
      const result = await api('POST', `/api/deals/${deal.id}/won`, { ...values, version: deal.version });
      toast('Won. The customer is set up.');
      go(`#/customers/${result.subscriptionId}`);
    },
  });
}

function stepForm({ title, done, record, path, method }) {
  openForm({
    title, intro: done ? html`Done: “${record.next_step}”. It moves to the history. What happens next?` : '',
    values: done ? { next_step_date: workday(2) } : { next_step: record.next_step, next_step_date: record.next_step_date },
    fields: [
      { name: 'next_step', label: done ? 'Next step' : 'Step', type: 'textarea', rows: 3, max: 2000, required: !done },
      { name: 'next_step_date', label: 'Date', type: 'date' },
    ],
    submitLabel: done ? 'Save' : 'Save step',
    onSubmit: async values => {
      await api(method, path, { ...values, version: record.version });
      toast(done ? 'Step completed.' : 'Next step saved.');
      rerender();
    },
  });
}

const milestoneFields = () => [
  { name: 'title_en', label: 'Title (English)', required: true, max: 120, wide: true },
  { name: 'title_ar', label: 'Title (Arabic)', max: 120, wide: true },
  { name: 'due_date', label: 'Planned for', type: 'date' },
  { name: 'status', label: 'Status', type: 'select', required: true, options: state.meta.milestoneStatuses },
  { name: 'accepted_by', label: 'Accepted by', max: 120, wide: true, help: 'Only when the customer accepted it in writing outside the portal.' },
];
const guideFields = [
  { name: 'title_en', label: 'Title (English)', required: true, max: 160, wide: true },
  { name: 'title_ar', label: 'Title (Arabic)', max: 160, wide: true },
  { name: 'url', label: 'Address', required: true, max: 500, wide: true, placeholder: 'https://…', help: 'A page or video customers may open.' },
];
const lastMonth = () => new Date(Date.parse(`${todayUae().slice(0, 7)}-01T00:00:00Z`) - 86400000).toISOString().slice(0, 7);
function noteForm({ values, replace = false }) {
  const months = Array.from({ length: 12 }, (_, index) => { const [year, month] = todayUae().split('-').map(Number); return new Date(Date.UTC(year, month - 1 - index, 1)).toISOString().slice(0, 7); });
  openForm({
    title: replace ? 'Change the service note' : 'Monthly service note', values, submitLabel: 'Share with the customer',
    intro: 'Lines left empty are left out. The maintenance hours and the support requests of the month are added by themselves.',
    fields: [
      { name: 'month', label: 'Month', type: 'select', required: true, options: (replace ? [values.month] : months).map(month => [month, monthLabel(month, true)]) },
      { name: 'availability', label: 'Availability', max: 200, placeholder: '99.9%' },
      { name: 'backups', label: 'Backups', max: 200, placeholder: '30 of 30 daily backups done' },
      { name: 'restore_test', label: 'Restore test', max: 200 },
      { name: 'storage', label: 'Storage used', max: 200 },
      { name: 'hosting_cost', label: 'Hosting cost', max: 200 },
      { name: 'note', label: 'Notes', type: 'textarea', rows: 4, max: 4000 },
      ...(state.services.email ? [{ name: 'email', label: 'Tell their admins by email', type: 'checkbox', wide: true }] : []),
    ],
    onSubmit: async data => { await api('POST', `/api/customers/${current.subscription.id}/notes`, { ...data, replace }); toast('Shared in the portal.'); rerender(); },
  });
}

// ---- Actions (clicks) ----------------------------------------------------------------------------
const actions = {
  reload: () => location.reload(),
  'open-drawer': openDrawer,
  'close-drawer': closeDrawer,
  'toggle-new': button => {
    const menu = button.parentElement.querySelector('.menu');
    menu.hidden = !menu.hidden;
    button.setAttribute('aria-expanded', String(!menu.hidden));
  },
  'new-deal': button => newDeal(button.dataset.company ? Number(button.dataset.company) : null),
  'new-company': newCompany,
  'new-invoice': button => newInvoice({ companyId: button.dataset.company ? Number(button.dataset.company) : null }),
  'payment-new': button => paymentForm({ invoiceId: button.dataset.invoice ? Number(button.dataset.invoice) : null, companyId: button.dataset.company ? Number(button.dataset.company) : null }),
  'payment-apply': async () => {
    const result = await api('POST', `/api/payments/${current.payment.id}/apply`, {});
    toast(`Applied to ${result.applied.join(', ')}.`);
    rerender();
  },
  'invoice-edit': () => openForm({
    title: 'Invoice details', fields: invoiceHeaderFields(current), values: current.invoice,
    onSubmit: async values => { await api('PATCH', `/api/invoices/${current.invoice.id}`, { ...values, version: current.invoice.version }); rerender(); },
  }),
  'invoice-line-add': () => invoiceLineForm(current),
  'invoice-line-edit': button => invoiceLineForm(current, current.lines.find(line => line.id === Number(button.dataset.id))),
  'invoice-line-delete': async button => {
    await api('DELETE', `/api/invoices/${current.invoice.id}/lines/${button.dataset.id}`, { version: current.invoice.version });
    rerender();
  },
  'invoice-issue': async () => {
    if (!(await confirmDialog({ title: 'Issue this document?', message: 'It gets the next number and can no longer be changed. Corrections are made with a credit note.', confirmLabel: 'Issue' }))) return;
    await api('POST', `/api/invoices/${current.invoice.id}/issue`, { version: current.invoice.version });
    toast('Issued.');
    rerender();
  },
  'invoice-convert': async () => {
    const result = await api('POST', `/api/invoices/${current.invoice.id}/convert`, {});
    toast('Invoice drafted from the proforma.');
    go(`#/invoices/${result.id}`);
  },
  'invoice-credit': async () => {
    if (!(await confirmDialog({ title: 'Make a credit note?', message: 'A draft credit note for the whole invoice is made. Remove or reduce lines for a partial credit, then issue it.', confirmLabel: 'Make the draft' }))) return;
    const result = await api('POST', `/api/invoices/${current.invoice.id}/credit`, {});
    go(`#/invoices/${result.id}`);
  },
  'invoice-delete': async () => {
    if (!(await confirmDialog({ title: 'Delete this draft?', message: 'It has no number yet, so nothing is lost from the numbering.', confirmLabel: 'Delete', danger: true }))) return;
    await api('DELETE', `/api/invoices/${current.invoice.id}`, {});
    go('#/billing');
  },
  'payment-delete': async () => {
    if (!(await confirmDialog({ title: `Remove payment ${current.payment.number}?`, message: 'Use this only for a payment recorded by mistake. The invoices it paid become unpaid again. If the receipt was sent, tell the customer.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/payments/${current.payment.id}`, {});
    go('#/billing?tab=payments');
  },
  'customer-invoice': async () => {
    const result = await api('POST', `/api/customers/${current.subscription.id}/invoice`, {});
    toast('Invoice drafted for the next billing period.');
    go(`#/invoices/${result.id}`);
  },
  'quote-invoice': async button => {
    const result = await api('POST', `/api/quotes/${current.quote.id}/invoice`, { kind: button.dataset.kind });
    toast(`${button.dataset.kind === 'proforma' ? 'Proforma invoice' : 'Invoice'} drafted.`);
    go(`#/invoices/${result.id}`);
  },
  'doc-print': () => {
    const frame = document.querySelector('.doc-frame iframe');
    if (frame?.contentWindow) frame.contentWindow.print();
  },
  'statement-open': () => window.open(`/api/documents/statement/${current.company.id}`, '_blank', 'noopener'),
  'statement-email': async () => {
    const d = await api('GET', `/api/companies/${current.company.id}/statement`);
    // One balance per currency: amounts in two currencies are never added up.
    const balances = d.sections.map(part => money(part.rows.at(-1)?.balance_cents || 0, part.currency, { exact: true, code: true }));
    composeEmail({ type: 'statement', id: current.company.id, language: d.language, contacts: d.contacts,
      facts: { date: langDate(d.today, d.language), amount: balances.join(d.language === 'ar' ? ' و' : ' and ') || money(0, d.currency, { exact: true, code: true }) } });
  },
  'doc-email': button => {
    const type = button.dataset.type;
    if (type === 'quote') {
      return composeEmail({ type, id: current.quote.id, language: current.quote.language, contacts: current.contacts.map(item => ({ ...item, email: item.email })), contact: current.contact,
        facts: { number: current.quote.number, valid: langDate(current.quote.valid_until, current.quote.language) } });
    }
    if (type === 'invoice') {
      const { invoice } = current;
      const english = current.taxRegistered && invoice.kind !== 'proforma' ? (invoice.kind === 'credit_note' ? 'Tax credit note' : 'Tax invoice') : label('invoiceKinds', invoice.kind);
      return composeEmail({ type, id: invoice.id, language: invoice.language, contacts: current.contacts, contact: current.contact,
        facts: { title: invoice.language === 'ar' ? AR_KIND[invoice.kind] : english, number: invoice.status === 'draft' ? '' : invoice.number, amount: money(current.totals.total_cents, invoice.currency, { exact: true, code: true }),
          due: invoice.kind === 'invoice' ? langDate(invoice.due_date, invoice.language) : '', bank: Boolean(state.settings.bank_iban), legal: state.settings.legal_name } });
    }
    if (type === 'receipt') {
      const { payment } = current;
      return composeEmail({ type, id: payment.id, language: payment.language, contacts: current.contacts,
        facts: { number: payment.number, amount: money(payment.amount_cents, payment.currency, { exact: true, code: true }), date: langDate(payment.date, payment.language) } });
    }
    return null;
  },
  'legal-view': button => window.open(`/api/documents/agreement/${button.dataset.id}`, '_blank', 'noopener'),
  'legal-edit': async button => {
    const { document } = await api('GET', `/api/legal/${button.dataset.id}`);
    openForm({
      title: `${document.title}, version ${document.version} (draft)`,
      intro: 'Placeholders in braces, such as {legal_name}, {payment_terms_days}, {notice_days}, {jurisdiction} and {courts}, are filled from Settings when the document is shown.',
      values: document, fields: [{ name: 'title', label: 'Title', required: true, max: 120, wide: true }, { name: 'body', label: 'Text', type: 'textarea', rows: 18, required: true, max: 60000 }],
      onSubmit: async values => { await api('PATCH', `/api/legal/${document.id}`, values); toast('Draft saved.'); rerender(); },
    });
  },
  'legal-publish': async button => {
    if (!(await confirmDialog({ title: 'Publish this version?', message: 'Have it reviewed by a UAE lawyer first. Once published it is never changed; quotations sent from now on refer to it. Later changes are a new version.', confirmLabel: 'Publish' }))) return;
    await api('POST', `/api/legal/${button.dataset.id}/publish`, {});
    toast('Published.');
    rerender();
  },
  'legal-version': async button => {
    await api('POST', `/api/legal/${button.dataset.id}/version`, {});
    toast('A new draft version was made.');
    rerender();
  },
  'sign-out': async () => { await api('POST', '/api/logout').catch(() => {}); showLogin('You are signed out.'); },
  'user-invite': () => openForm({
    title: 'Invite someone to JAKH CRM',
    intro: 'They get an email to choose their own password. You can change their role or remove access at any time.',
    fields: [{ name: 'name', label: 'Name', required: true, max: 100 }, { name: 'email', label: 'Email', type: 'email', required: true },
      { name: 'role', label: 'Role', type: 'select', required: true, options: Object.entries(state.meta.teamRoles) }],
    values: { role: 'sales' },
    submitLabel: 'Send the invitation',
    onSubmit: async data => {
      const result = await api('POST', '/api/users', data);
      rerender();
      if (result.link) setTimeout(() => showLink(result.link), 0); else toast('Invitation sent.');
    },
  }),
  'user-resend': async button => {
    const result = await api('POST', `/api/users/${button.dataset.id}/invite`, {});
    if (result.link) showLink(result.link); else toast('Invitation sent again.');
    rerender();
  },
  'user-edit': async button => {
    const { users } = await api('GET', '/api/users');
    const user = users.find(item => item.id === Number(button.dataset.id));
    openForm({
      title: user.name,
      intro: 'A change of role or access signs them out, so it applies at once.',
      fields: [{ name: 'name', label: 'Name', required: true, max: 100, wide: true },
        { name: 'role', label: 'Role', type: 'select', required: true, options: Object.entries(state.meta.teamRoles) },
        { name: 'active', label: 'Can sign in', type: 'checkbox' }],
      values: { name: user.name, role: user.role, active: user.active },
      onSubmit: async data => {
        await api('PATCH', `/api/users/${user.id}`, data);
        toast('Saved.');
        rerender();
      },
    });
  },
  '2fa-setup': async () => {
    const { secret, uri } = await api('POST', '/api/2fa/setup', {});
    openForm({
      title: 'Turn on two-step sign-in',
      intro: html`In your authenticator app, add an account by entering this key (time-based, 6 digits): <code class="secret">${secret}</code>
        On the phone with the app, you can <a href="${uri}">open the key in the app</a> instead. Then type the code the app shows.`,
      fields: [{ name: 'code', label: 'Code from the app', required: true, max: 10, autocomplete: 'one-time-code' }],
      submitLabel: 'Turn on',
      onSubmit: async data => {
        const { recovery_codes: codes } = await api('POST', '/api/2fa/enable', { code: data.code });
        rerender();
        setTimeout(() => showRecoveryCodes(codes), 0);
      },
    });
  },
  '2fa-recovery': () => openForm({
    title: 'New recovery codes',
    intro: 'The old recovery codes stop working.',
    fields: [{ name: 'password', label: 'Your password', type: 'password', required: true, autocomplete: 'current-password' }],
    submitLabel: 'Make new codes',
    onSubmit: async data => {
      const { recovery_codes: codes } = await api('POST', '/api/2fa/recovery', { password: data.password });
      rerender();
      setTimeout(() => showRecoveryCodes(codes), 0);
    },
  }),
  '2fa-disable': () => openForm({
    title: 'Turn off two-step sign-in?',
    intro: 'Signing in will need only your password again.',
    fields: [{ name: 'password', label: 'Your password', type: 'password', required: true, autocomplete: 'current-password' },
      { name: 'code', label: 'Code from the app', required: true, max: 10, autocomplete: 'one-time-code' }],
    submitLabel: 'Turn off',
    danger: true,
    onSubmit: async data => {
      await api('POST', '/api/2fa/disable', data);
      toast('Two-step sign-in is off.');
      rerender();
    },
  }),
  'sign-out-all': async () => {
    if (!(await confirmDialog({ title: 'Sign out on every device?', message: 'Every browser and phone signed in to JAKH CRM, this one included, will need the password again.', confirmLabel: 'Sign out everywhere' }))) return;
    await api('POST', '/api/logout-all').catch(() => {});
    showLogin('You are signed out on every device.');
  },
  'delete-activity': async button => {
    if (!(await confirmDialog({ title: 'Remove this history entry?', message: 'This cannot be undone.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/activities/${button.dataset.id}`);
    rerender();
  },
  'enquiry-status': async button => {
    await api('PATCH', `/api/enquiries/${current.enquiry.id}`, { version: current.enquiry.version, status: button.dataset.status });
    toast(`Marked ${label('enquiryStatuses', button.dataset.status).toLowerCase()}.`);
    rerender();
  },
  'enquiry-convert': convertEnquiry,
  'deal-stage': async button => {
    if (button.dataset.stage === current.deal.stage) return;
    await api('PATCH', `/api/deals/${current.deal.id}`, { version: current.deal.version, stage: button.dataset.stage });
    toast(`Moved to ${stageLabel(button.dataset.stage)}.`);
    rerender();
  },
  'deal-edit': () => openForm({
    title: 'Edit deal', fields: dealFields(current), values: current.deal,
    onChange: (name, data, form) => packPricing(name, data, form, { auto: false }),
    onSubmit: async values => { await api('PATCH', `/api/deals/${current.deal.id}`, { ...values, version: current.deal.version }); toast('Deal saved.'); rerender(); },
  }),
  'deal-step-done': () => stepForm({ title: 'Next step done', done: true, record: current.deal, method: 'POST', path: `/api/deals/${current.deal.id}/step` }),
  'demo-invite': () => {
    const deal = current.deal;
    const people = current.contacts.filter(item => item.email);
    const person = people.find(item => item.id === deal.contact_id) || people[0];
    const when = fmtDateTime(deal.demo_at);
    const text = (language, name) => (language === 'ar'
      ? { subject: `دعوة: عرض JAKH ERP، ${when}`, message: `مرحباً ${name}،

يسعدنا تأكيد موعد عرض JAKH ERP في ${when} (بتوقيت الإمارات). ستجدون الدعوة مرفقة لإضافتها إلى التقويم.${state.settings.meeting_link ? `

رابط الاجتماع: ${state.settings.meeting_link}` : ''}

مع خالص التحية،
${state.settings.legal_name}` }
      : { subject: `Invitation: JAKH ERP demo, ${when}`, message: `Hello ${name},

This confirms your JAKH ERP demo on ${when} (UAE time). The calendar invitation is attached; accepting it adds the demo to your calendar.${state.settings.meeting_link ? `

Join here: ${state.settings.meeting_link}` : ''}

Kind regards,
${state.settings.legal_name}` });
    const start = text(person?.language, firstName(person?.name) || '');
    openForm({
      title: deal.demo_invited_for ? 'Send the updated invitation' : 'Send a calendar invitation',
      intro: deal.demo_invited_for ? 'Their calendar moves the demo to the new time; no second meeting is added.' : 'An email with a calendar invitation (.ics) they can accept in Outlook, Google or Apple Calendar.',
      fields: [
        people.length ? { name: 'to', label: 'To', type: 'select', required: true, options: people.map(item => [item.email, `${item.name} <${item.email}>`]) } : { name: 'to', label: 'To', type: 'email', required: true },
        { name: 'minutes', label: 'Length (minutes)', type: 'number', required: true, min: 15, max: 240, step: 15 },
        { name: 'location', label: 'Where', help: 'A video link (https://…) or an address.', max: 300 },
        { name: 'subject', label: 'Subject', required: true, max: 200, wide: true },
        { name: 'message', label: 'Message', type: 'textarea', required: true, rows: 8, max: 5000 },
      ],
      values: { to: person?.email || '', minutes: deal.demo_minutes || state.settings.demo_minutes || 45, location: state.settings.meeting_link || '', ...start },
      submitLabel: 'Send',
      onChange: (name, data, form) => {
        if (name !== 'to') return;
        const chosen = people.find(item => item.email === data.to);
        const next = text(chosen?.language, firstName(chosen?.name) || '');
        form.elements.subject.value = next.subject;
        form.elements.message.value = next.message;
      },
      onSubmit: async data => {
        await api('POST', `/api/deals/${deal.id}/invite`, data);
        toast('Invitation sent.');
        rerender();
      },
    });
  },
  'demo-grant': button => {
    const deal = current.deal;
    const account = current.demo_access?.[0];
    const person = current.contact && current.contact.email ? current.contact : current.contacts.find(item => item.email);
    const again = button.dataset.again === '1' && account;
    openForm({
      title: again ? 'A new password for the demo' : 'Give demo access',
      intro: again ? 'The current password stops working. The lead keeps the same sign-in email.' : 'The lead signs in at demo.jakh.net with this email. You get the password once, to pass on yourself.',
      fields: [{ name: 'email', label: 'Lead\u2019s email (their sign-in)', type: 'email', required: true },
        { name: 'name', label: 'Lead\u2019s name', required: true, max: 100 },
        { name: 'language', label: 'Language', type: 'select', required: true, options: [['en', 'English'], ['ar', 'Arabic']] },
        { name: 'days', label: 'Days', type: 'number', required: true, min: 1, max: 14 }],
      values: { email: again ? account.email : person?.email || '', name: again ? account.name : person?.name || '', language: (again ? account.language : person?.language) || 'en',
        days: state.settings.demo_access_days || 3 },
      submitLabel: again ? 'Make a new password' : 'Give access',
      onSubmit: async data => {
        const result = await api('POST', `/api/deals/${deal.id}/demo`, data);
        rerender();
        setTimeout(() => showDemoCredentials(result, data.name, data.language), 0);
      },
    });
  },
  'demo-extend': button => openForm({
    title: 'Extend the demo account', intro: 'Counted from today or from the current end, whichever is later (at most 14 days ahead).',
    fields: [{ name: 'days', label: 'Days', type: 'number', required: true, min: 1, max: 14 }], values: { days: state.settings.demo_access_days || 3 },
    onSubmit: async data => { const result = await api('POST', `/api/demo/${button.dataset.id}/extend`, data); toast(`Extended until ${fmtDateTime(result.expires_at)}.`); rerender(); },
  }),
  'demo-revoke': async button => {
    if (!(await confirmDialog({ title: 'End this demo account now?', message: 'The lead is signed out at once and cannot sign in again unless you give access again.', confirmLabel: 'End access', danger: true }))) return;
    await api('POST', `/api/demo/${button.dataset.id}/revoke`, {});
    toast('Demo access ended.');
    rerender();
  },
  'deal-step-edit': () => stepForm({ title: 'Next step', done: false, record: current.deal, method: 'PATCH', path: `/api/deals/${current.deal.id}` }),
  'deal-won': () => wonForm(current.deal),
  'quote-win': async () => {
    const { deal } = await api('GET', `/api/deals/${current.deal.id}`);
    const line = current.lines.find(item => item.frequency === 'monthly');
    wonForm(deal, line ? { users: line.quantity, price_cents: Math.round(line.unit_cents * (10000 - line.discount_bp) / 10000),
      currency: current.quote.currency, billing_cycle: current.quote.billing_cycle } : {}, `Quotation ${current.quote.number} was accepted. `);
  },
  'deal-lost': () => openForm({
    title: 'Deal lost', fields: [{ name: 'lost_reason', label: 'Reason', type: 'select', required: true, blank: 'Choose…', options: state.meta.lostReasons }, { name: 'note', label: 'What happened', type: 'textarea', rows: 3, max: 2000 }],
    submitLabel: 'Mark lost', danger: true,
    onSubmit: async values => { await api('POST', `/api/deals/${current.deal.id}/lost`, { ...values, version: current.deal.version }); toast('Marked lost.'); rerender(); },
  }),
  'deal-reopen': () => openForm({
    title: 'Reopen deal', values: { stage: 'qualified' }, fields: [{ name: 'stage', label: 'Stage', type: 'select', required: true, options: openStages().map(stage => [stage.id, stage.label]) }],
    submitLabel: 'Reopen', onSubmit: async values => { await api('POST', `/api/deals/${current.deal.id}/reopen`, { ...values, version: current.deal.version }); rerender(); },
  }),
  'company-edit': () => openForm({
    title: 'Edit company', fields: companyFields(), values: current.company,
    onSubmit: async values => { await api('PATCH', `/api/companies/${current.company.id}`, { ...values, version: current.company.version }); toast('Company saved.'); rerender(); },
  }),
  'company-archive': async () => {
    const archive = !current.company.archived;
    if (archive && !(await confirmDialog({ title: 'Archive this company?', message: 'It leaves the company list. Its deals, customers and history stay, and you can restore it from “Show archived”.', confirmLabel: 'Archive' }))) return;
    await api('PATCH', `/api/companies/${current.company.id}`, { archived: archive, version: current.company.version });
    rerender();
  },
  'contact-new': () => openForm({
    title: 'Add contact', fields: contactFields(), submitLabel: 'Add contact',
    onSubmit: async values => { await api('POST', '/api/contacts', { ...values, company_id: current.company.id }); toast('Contact added.'); rerender(); },
  }),
  'contact-edit': button => {
    const person = current.contacts.find(item => item.id === Number(button.dataset.id));
    openForm({ title: 'Edit contact', fields: contactFields(), values: person,
      onSubmit: async values => { await api('PATCH', `/api/contacts/${person.id}`, { ...values, version: person.version }); toast('Contact saved.'); rerender(); } });
  },
  'contact-delete': async button => {
    const person = current.contacts.find(item => item.id === Number(button.dataset.id));
    if (!(await confirmDialog({ title: `Remove ${person.name}?`, message: 'The contact is removed from this company. History entries stay.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/contacts/${person.id}`);
    rerender();
  },
  'customer-new': () => newCustomer(current.company.id),
  'customer-new-any': () => newCustomer(null),
  'customer-edit': () => openForm({
    title: 'Edit customer subscription', fields: subscriptionFields({ values: current.subscription }), values: current.subscription,
    onChange: (name, data, form) => packPricing(name, data, form, { auto: false }),
    onSubmit: async values => { await api('PATCH', `/api/customers/${current.subscription.id}`, { ...values, version: current.subscription.version }); toast('Saved.'); rerender(); },
  }),
  'impl-stage': async button => {
    if (button.dataset.stage === current.subscription.implementation_stage) return;
    await api('PATCH', `/api/customers/${current.subscription.id}`, { version: current.subscription.version, implementation_stage: button.dataset.stage });
    toast(`Implementation: ${label('implementationStages', button.dataset.stage)}.`);
    rerender();
  },
  'customer-step-done': () => stepForm({ title: 'Next step done', done: true, record: current.subscription, method: 'POST', path: `/api/customers/${current.subscription.id}/step` }),
  'customer-step-edit': () => stepForm({ title: 'Next step', done: false, record: current.subscription, method: 'PATCH', path: `/api/customers/${current.subscription.id}` }),
  'customer-activate': () => openForm({
    title: 'Activate the subscription', values: { start_date: current.subscription.start_date || todayUae(), term_months: current.subscription.term_months || 12 },
    fields: [{ name: 'start_date', label: 'Start date', type: 'date', required: true }, { name: 'term_months', label: 'First term', type: 'select', numeric: true, required: true, options: state.meta.termMonths }],
    submitLabel: 'Activate',
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/activate`, { ...values, version: current.subscription.version }); toast('Active.'); rerender(); },
  }),
  'customer-activate-exception': () => openForm({
    title: 'Approve activation exception',
    intro: 'Admin approval bypasses missing commercial conditions. Explain why service may begin; your identity, missing conditions and reason are retained in the activation history. This does not provision an ERP database.',
    values: { start_date: current.subscription.start_date || todayUae(), term_months: current.subscription.term_months || 12 },
    fields: [{ name: 'start_date', label: 'Start date', type: 'date', required: true },
      { name: 'term_months', label: 'First term (months)', type: 'number', min: 1, max: 60, required: true },
      { name: 'override_reason', label: 'Exception reason', type: 'textarea', required: true, max: 2000 }],
    submitLabel: 'Approve exception and activate',
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/activate`, { ...values, override: true, version: current.subscription.version }); toast('Exception recorded; subscription active.'); rerender(); },
  }),
  'customer-renew': async () => {
    if (!(await confirmDialog({ title: 'Renew the subscription?', message: `The term is extended by ${current.subscription.term_months} months${current.subscription.next_price_cents !== null ? `, at the new price of ${money(current.subscription.next_price_cents, current.subscription.currency, { exact: true })} per user` : ''}. Invoice the new periods as usual.`, confirmLabel: 'Renew' }))) return;
    const result = await api('POST', `/api/customers/${current.subscription.id}/renew`, { version: current.subscription.version });
    toast(`Renewed to ${fmtDate(result.term_end)}.`);
    rerender();
  },
  'customer-price': () => openForm({
    title: 'New price from the renewal',
    intro: `The price stays as it is until the term ends on ${fmtDate(current.subscription.term_end)}. The customer's admins get an email now, and can still give notice until ${fmtDate(current.lifecycle.notice_deadline)}. Leave the field empty to withdraw a price already announced.`,
    values: { price_cents: current.subscription.next_price_cents }, submitLabel: 'Save and tell the customer',
    fields: [{ name: 'price_cents', label: `Price per user per month (${current.subscription.currency})`, type: 'money', help: `Now ${money(current.subscription.price_cents, current.subscription.currency, { exact: true })}.` }],
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/price`, { ...values, version: current.subscription.version }); toast(values.price_cents === null ? 'The new price is withdrawn. Tell the customer if they had the email.' : 'Saved. The customer is told by email.'); rerender(); },
  }),
  'milestones-standard': () => openForm({
    title: 'Add the standard milestones', intro: 'Kick-off and design, set-up, trial load, training and testing, go-live, and the end of close support, dated from the kick-off as in the proposal (weeks 2, 3, 4, 7, 8 and 12). You can change each one.',
    values: { kickoff: todayUae() }, fields: [{ name: 'kickoff', label: 'Kick-off date', type: 'date', required: true }], submitLabel: 'Add them',
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/milestones/standard`, values); toast('Milestones added.'); rerender(); },
  }),
  'milestone-new': () => openForm({
    title: 'Add a milestone', fields: milestoneFields().filter(field => !['status', 'accepted_by'].includes(field.name)), submitLabel: 'Add',
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/milestones`, values); rerender(); },
  }),
  'milestone-edit': button => {
    const item = current.milestones.find(row => row.id === Number(button.dataset.id));
    openForm({ title: 'Change the milestone', intro: 'When you choose “Ready for the customer to accept”, their admins get an email and accept it in the portal, or send open points.', fields: milestoneFields(), values: item,
      onSubmit: async values => { await api('PATCH', `/api/customers/milestones/${item.id}`, { ...values, version: item.version }); toast(values.status === 'ready' && item.status !== 'ready' ? 'Saved. The customer is told by email.' : 'Saved.'); rerender(); } });
  },
  'milestone-delete': async button => {
    if (!(await confirmDialog({ title: 'Remove this milestone?', message: 'The customer no longer sees it.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/customers/milestones/${button.dataset.id}`);
    rerender();
  },
  'hours-new': () => openForm({
    title: 'Record maintenance hours', intro: 'The customer sees the date, the work and the hours.', values: { date: todayUae() },
    fields: [{ name: 'date', label: 'Date', type: 'date', required: true }, { name: 'minutes', label: 'Hours', type: 'select', numeric: true, required: true, options: Array.from({ length: 32 }, (_, index) => [(index + 1) * 30, String((index + 1) / 2)]) },
      { name: 'description', label: 'Work done', required: true, max: 200, wide: true }],
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/hours`, values); rerender(); },
  }),
  'hours-delete': async button => {
    if (!(await confirmDialog({ title: 'Remove this entry?', message: 'Its hours are free again and the customer no longer sees it.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/customers/hours/${button.dataset.id}`);
    rerender();
  },
  'note-new': () => noteForm({ values: { month: lastMonth(), email: Boolean(state.services.email) } }),
  'note-edit': button => noteForm({ values: { ...current.notes.find(row => row.id === Number(button.dataset.id)), email: false }, replace: true }),
  'shared-new': () => openForm({
    title: 'Share a document with this customer', intro: 'Everyone of this customer who can sign in to the portal can open it. Customers never see your own Documents page.', values: { kind: 'contract', email: Boolean(state.services.email) },
    fields: [libraryFileField, { name: 'title', label: 'Title', required: true, max: 160, wide: true, placeholder: 'Signed proposal' }, { name: 'kind', label: 'Kind', type: 'select', required: true, options: state.meta.customerDocumentKinds },
      ...(state.services.email ? [{ name: 'email', label: 'Tell their admins by email', type: 'checkbox', wide: true }] : [])],
    submitLabel: 'Share',
    onSubmit: async ({ file, ...data }) => { await api('POST', '/api/customer-documents', { ...data, company_id: current.company.id, upload: await uploadFile(file) }); toast('Shared in the portal.'); rerender(); },
  }),
  'shared-delete': async button => {
    if (!(await confirmDialog({ title: 'Stop sharing this document?', message: 'Its file is deleted here and the customer can no longer open it.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/customer-documents/${button.dataset.id}`);
    rerender();
  },
  'guide-new': () => openForm({ title: 'Add a guide or video', fields: guideFields, submitLabel: 'Add',
    onSubmit: async data => { await api('POST', '/api/announcements/guides', data); rerender(); } }),
  'guide-edit': button => {
    const item = current.guides.find(row => row.id === Number(button.dataset.id));
    openForm({ title: 'Change the guide', fields: guideFields, values: item, onSubmit: async data => { await api('PATCH', `/api/announcements/guides/${item.id}`, { ...data, version: item.version }); rerender(); } });
  },
  'guide-delete': async button => {
    if (!(await confirmDialog({ title: 'Remove this guide?', message: 'Customers no longer see it.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/announcements/guides/${button.dataset.id}`);
    rerender();
  },
  'customer-autorenew': async () => {
    await api('POST', `/api/customers/${current.subscription.id}/renewal`, { version: current.subscription.version, auto_renew: !current.subscription.auto_renew });
    rerender();
  },
  'customer-notice': async () => {
    if (!(await confirmDialog({ title: 'Record notice of non-renewal?', message: 'Use this when the customer told you in writing outside the portal. Auto-renewal turns off and the offboarding checklist appears.', confirmLabel: 'Record notice' }))) return;
    await api('POST', `/api/customers/${current.subscription.id}/renewal`, { version: current.subscription.version, give_notice: true });
    rerender();
  },
  'customer-withdraw': async () => {
    await api('POST', `/api/customers/${current.subscription.id}/renewal`, { version: current.subscription.version, withdraw_notice: true });
    rerender();
  },
  'customer-end': async () => {
    if (!(await confirmDialog({ title: 'End the subscription?', message: 'Do this when offboarding is complete. The customer and its history stay in the CRM.', confirmLabel: 'End', danger: true }))) return;
    await api('POST', `/api/customers/${current.subscription.id}/end`, { version: current.subscription.version });
    rerender();
  },
  'customer-users': () => openForm({
    title: 'Change users', intro: 'An increase within a period that is already invoiced gets a pro rata invoice draft for the rest of that period. Customers reduce users from the next renewal, so make that change on its first day.',
    values: { users: current.subscription.users, effective_date: todayUae() },
    fields: [{ name: 'users', label: 'Users in total', type: 'number', required: true, min: 1, max: 100000, help: usersHint(current.subscription, current.subscription.users) },
      { name: 'effective_date', label: 'From', type: 'date', required: true },
      { name: 'price_cents', label: `Agreed price per user per month (${current.subscription.currency})`, type: 'money', help: 'Leave empty for the price shown above.' }],
    onChange: (name, data, form) => { if (name === 'users') form.querySelector('[data-field="users"] .help').textContent = usersHint(current.subscription, data.users); },
    submitLabel: 'Change',
    onSubmit: async values => {
      const result = await api('POST', `/api/customers/${current.subscription.id}/users`, { ...values, version: current.subscription.version });
      const also = `${result.price_withdrawn ? ' The price announced for the renewal is withdrawn: announce it again if it still applies.' : ''}${result.stale_drafts.length ? ' An invoice draft still has the earlier users: delete it and make it again.' : ''}`;
      if (result.invoiceId) { toast(`Users changed; a pro rata invoice is drafted.${also}`); go(`#/invoices/${result.invoiceId}`); } else { toast(`Users changed.${also}`); rerender(); }
    },
  }),
  import: () => {
    const kinds = [['companies', 'Companies'], ['contacts', 'Contacts (and their companies)'], ['leads', 'Leads: a company, contact and open deal per row']];
    const dialog = openForm({
      title: 'Import from a spreadsheet',
      intro: html`Save the sheet as CSV (Excel: File → Save as → CSV UTF-8). The first row names the columns; they are matched loosely, so most exports work as they are.
        Templates: ${kinds.map(([kind, text], index) => html`${index ? ', ' : ''}<a href="/api/import/template/${kind}.csv" download>${text.split(' ')[0].replace(':', '')}</a>`)}.
        You see what would happen before anything is saved.`,
      fields: [{ name: 'kind', label: 'The file contains', type: 'select', required: true, options: kinds },
        { name: 'file', label: 'CSV file', type: 'file', required: true, wide: true }],
      values: { kind: 'leads' },
      submitLabel: 'Check the file',
      onSubmit: async data => {
        const file = dialog.querySelector('input[name=file]').files[0];
        if (!file) throw new Error('Choose the CSV file.');
        if (file.size > 2 * 1024 * 1024) throw new Error('The file is larger than 2 MB. Split it into smaller files.');
        const csv = await file.text();
        const preview = await api('POST', '/api/import/preview', { kind: data.kind, csv });
        setTimeout(() => importResult(data.kind, csv, preview), 0);
      },
    });
    dialog.querySelector('input[name=file]').setAttribute('accept', '.csv,text/csv');
  },
  'privacy-clean': async () => {
    const done = await api('POST', '/api/privacy/clean-up', {});
    toast(`Removed ${plural(done.spam_enquiries, 'spam enquiry', 'spam enquiries')}, ${plural(done.ignored_emails, 'ignored email')} and ${plural(done.expired_links + done.expired_sessions, 'expired link or session', 'expired links and sessions')}.`);
  },
  'privacy-find': () => openForm({
    title: 'Find a person', intro: 'Everything held under this email address.',
    fields: [{ name: 'email', label: 'Email', type: 'email', required: true }],
    submitLabel: 'Find',
    onSubmit: async data => {
      const found = await api('POST', '/api/privacy/find', data);
      setTimeout(() => privacyResult(found), 0);
    },
  }),
  'usage-connect': async () => {
    const sub = current.subscription;
    if (sub.usage_connected && !(await confirmDialog({ title: 'Make a new key?', message: 'The current key stops working until the new one is set on the server.', confirmLabel: 'New key' }))) return;
    const { key, command } = await api('POST', `/api/customers/${sub.id}/usage/connect`, {});
    rerender();
    setTimeout(() => openForm({ title: 'Set the key on the server',
      intro: html`On the server that runs ${current.company.name}'s system (Cloud Shell, then the VM), run the command below and paste this key at its hidden prompt. It is shown only now.
        <code class="secret">${key}</code><code class="secret">${command}</code>Then use <strong>Check now</strong>. Until their system runs the JAKH release with user counts, the check says so.`,
      fields: [], submitLabel: 'Done', onSubmit: async () => {} }), 0);
  },
  'usage-check': async () => {
    const result = await api('POST', `/api/customers/${current.subscription.id}/usage/check`, {});
    await api('POST', `/api/customers/${current.subscription.id}/usage/report`, {}).catch(() => null);
    toast(result.ok ? `${plural(result.users, 'user')} can sign in (contract: ${result.contracted}).` : result.problem, result.ok ? 'ok' : 'error');
    rerender();
  },
  'usage-disconnect': async () => {
    if (!(await confirmDialog({ title: 'Disconnect automatic counts?', message: 'Daily counts and subscription reports stop. Counts already recorded stay; AI connections in their system close after the last reported day.', confirmLabel: 'Disconnect' }))) return;
    await api('POST', `/api/customers/${current.subscription.id}/usage/disconnect`, {});
    rerender();
  },
  'customer-usage': () => openForm({
    title: 'Record the user count', values: { date: todayUae() },
    fields: [{ name: 'active_users', label: 'Active users in their system', type: 'number', required: true, min: 0, max: 100000 }, { name: 'date', label: 'Counted on', type: 'date', required: true }, { name: 'note', label: 'Note', max: 200 }],
    onSubmit: async values => { await api('POST', `/api/customers/${current.subscription.id}/usage`, values); rerender(); },
  }),
  'task-toggle': async button => {
    await api('POST', `/api/customers/${current.subscription.id}/task`, { phase: button.dataset.phase, key: button.dataset.key, done: !button.dataset.done });
    rerender();
  },
  'copy-commands': async button => {
    const item = current.lifecycle.tasks[button.dataset.phase].find(entry => entry.key === button.dataset.key);
    try { await navigator.clipboard.writeText(item.commands.join('\n')); toast('Commands copied. Run them on the server named in the step.'); } catch { toast('Select the commands and copy them.', 'error'); }
  },
  'tenant-record': () => openForm({
    title: `deploy/tenants/${current.lifecycle.tenant}.json`,
    intro: "A draft record for the customer's own server, from deploy/CUSTOMER-SERVER-RUNBOOK.md. Fill in the placeholders in <…>, then give it to Claude to validate, commit and push before running tenant.py.",
    values: { record: JSON.stringify(current.lifecycle.record, null, 1) },
    fields: [{ name: 'record', label: 'Record', type: 'textarea', rows: 18, max: 20000 }], submitLabel: 'Copy',
    onSubmit: async values => { await navigator.clipboard.writeText(values.record); toast('Record copied.'); },
  }),
  'automation-run': async () => {
    const result = await api('POST', '/api/automation/run', {});
    toast(`Done: ${result.renewed ? `${result.renewed} renewed, ` : ''}${result.invoices_drafted} drafted, ${result.invoices_sent} emailed, ${result.reminders} reminders${result.needs_you.length ? `; ${result.needs_you.length} need you` : ''}.`);
    rerender();
  },
  'quote-scope': () => {
    const d = current;
    const language = d.quote.language;
    const values = Object.fromEntries(state.meta.scopeSections.map(section => [section.key, d.scope?.[section.key] ?? (d.scope ? '' : section[`default_${language}`] || '')]));
    openForm({
      title: 'Implementation scope (Annex A)',
      intro: 'Printed after the terms and accepted with the order. Write what is included, so both sides know what done means. Empty sections are left out.',
      values, fields: state.meta.scopeSections.map(section => ({ name: section.key, label: section[language] || section.en, type: 'textarea', rows: 3, max: 4000 })),
      submitLabel: 'Save scope',
      onSubmit: async data => { await api('PATCH', `/api/quotes/${d.quote.id}`, { version: d.quote.version, scope: data }); rerender(); },
    });
  },
  'quote-scope-remove': async () => {
    if (!(await confirmDialog({ title: 'Remove the implementation scope?', message: 'Annex A is taken off this quotation.', confirmLabel: 'Remove', danger: true }))) return;
    await api('PATCH', `/api/quotes/${current.quote.id}`, { version: current.quote.version, scope: null });
    rerender();
  },
  'portal-invite': async button => {
    const person = current.contacts.find(item => item.id === Number(button.dataset.id));
    const result = await api('POST', `/api/contacts/${person.id}/portal`, { action: 'invite' });
    toast(`Portal invitation sent to ${result.email}.`);
    rerender();
  },
  'portal-revoke': async button => {
    const person = current.contacts.find(item => item.id === Number(button.dataset.id));
    if (!(await confirmDialog({ title: `Remove ${person.name}'s portal access?`, message: 'They are signed out everywhere and their links stop working. You can invite them again later.', confirmLabel: 'Remove access', danger: true }))) return;
    const result = await api('POST', `/api/contacts/${person.id}/portal`, { action: 'revoke' });
    toast(result.needs_main ? 'Access removed. Choose a new main contact for this customer.' : 'Access removed.');
    rerender();
  },
  'portal-role': async button => {
    const person = current.contacts.find(item => item.id === Number(button.dataset.id));
    const ask = { admin: [`Make ${person.name} an admin?`, 'Admins accept quotations, give notice, change the company details and manage who has access. They get an email about it.', 'Make an admin'],
      member: [`Make ${person.name} a member?`, 'Members see everything and send support requests, and cannot sign for the company. They get an email about it.', 'Make a member'],
      main: [`Make ${person.name} the main contact?`, 'The main contact is always an admin, and nobody on the customer’s side can remove them.', 'Make the main contact'],
      reset_two_step: [`Reset two-step sign-in for ${person.name}?`, 'Do this only after you have checked that it is really them, for example by calling the number you have. They are signed out, and their next sign-in needs only the emailed link.', 'Reset'] }[button.dataset.role];
    if (!(await confirmDialog({ title: ask[0], message: ask[1], confirmLabel: ask[2] }))) return;
    await api('POST', `/api/contacts/${person.id}/portal`, { action: button.dataset.role });
    rerender();
  },
  'announcement-new': () => openForm({
    title: 'New announcement', fields: withOptions(announcementFields), values: { level: 'maintenance', starts_at: new Date().toISOString() },
    submitLabel: 'Publish',
    onSubmit: async data => { await api('POST', '/api/announcements', data); toast('Published in the portal.'); rerender(); },
  }),
  'announcement-edit': button => {
    const item = current.announcements.find(row => row.id === Number(button.dataset.id));
    openForm({ title: 'Change the announcement', fields: withOptions(announcementFields), values: item,
      onSubmit: async data => { await api('PATCH', `/api/announcements/${item.id}`, { ...data, version: item.version }); toast('Saved.'); rerender(); } });
  },
  'announcement-delete': async button => {
    if (!(await confirmDialog({ title: 'Remove this announcement?', message: 'It disappears from the portal at once.', confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/announcements/${button.dataset.id}`);
    rerender();
  },
  'announcement-email': async button => {
    if (!(await confirmDialog({ title: 'Email this to every customer?', message: 'Everyone with portal access gets it once, in Arabic when they chose Arabic and the Arabic text is filled in. This cannot be undone.', confirmLabel: 'Send to everyone' }))) return;
    const result = await api('POST', `/api/announcements/${button.dataset.id}/email`, {});
    toast(`Sent to ${plural(result.sent, 'person', 'people')}${result.sent < result.of ? ` (${result.of - result.sent} failed)` : ''}.`);
    rerender();
  },
  'library-new': () => openForm({
    title: 'Add a document', fields: [libraryFileField, ...libraryFields()], values: { access: 'admin' }, submitLabel: 'Add',
    onSubmit: async ({ file, ...data }) => { await api('POST', '/api/library', { ...data, upload: await uploadFile(file) }); toast('Document added.'); rerender(); },
  }),
  'library-version': button => {
    const item = current.documents.find(row => row.id === Number(button.dataset.id));
    openForm({ title: 'Add a new version', intro: `${item.title}: the earlier versions stay available.`, fields: [libraryFileField], submitLabel: 'Add',
      onSubmit: async ({ file }) => { await api('POST', `/api/library/${item.id}/files`, { upload: await uploadFile(file) }); toast('New version added.'); rerender(); } });
  },
  'library-edit': button => {
    const item = current.documents.find(row => row.id === Number(button.dataset.id));
    openForm({ title: 'Change the document', fields: libraryFields(), values: item,
      onSubmit: async data => { await api('PATCH', `/api/library/${item.id}`, { ...data, version: item.version }); toast('Saved.'); rerender(); } });
  },
  'library-delete': async button => {
    const item = current.documents.find(row => row.id === Number(button.dataset.id));
    if (!(await confirmDialog({ title: 'Delete this document?', message: `“${item.title}” and ${item.files.length > 1 ? `all ${item.files.length} versions of its file` : 'its file'} are deleted. This cannot be undone.`, confirmLabel: 'Delete', danger: true }))) return;
    await api('DELETE', `/api/library/${item.id}`);
    toast('Document deleted.');
    rerender();
  },
  'ticket-assign': () => openForm({
    title: 'Assign this ticket',
    intro: 'They get an email with a link to it.',
    fields: [{ name: 'assignee_id', label: 'Assigned to', type: 'select', numeric: true, blank: 'Nobody', options: state.team.map(person => [person.id, person.name]) }],
    values: { assignee_id: current.ticket.assignee_id },
    onSubmit: async data => {
      await api('PATCH', `/api/tickets/${current.ticket.id}`, { version: current.ticket.version, assignee_id: data.assignee_id ?? null });
      rerender();
    },
  }),
  'ticket-status': async button => {
    await api('PATCH', `/api/tickets/${current.ticket.id}`, { version: current.ticket.version, status: button.dataset.status });
    rerender();
  },
  'new-quote': () => newQuote(),
  'quote-new': async button => {
    if (button.dataset.company) return newQuote({ companyId: Number(button.dataset.company) });
    const result = await api('POST', '/api/quotes', { deal_id: Number(button.dataset.deal) });
    toast('Draft quotation created.');
    go(`#/quotes/${result.id}`);
  },
  'quote-edit': () => {
    const d = current;
    openForm({
      title: `Quotation ${d.quote.number}`, fields: quoteFields(d), values: d.quote,
      onChange: (name, data, form) => {
        if (name !== 'language') return;
        const other = data.language === 'ar' ? 'en' : 'ar';
        if (form.elements.intro.value.trim() === state.meta.quoteIntro[other]) form.elements.intro.value = state.meta.quoteIntro[data.language];
        if (form.elements.terms.value.trim() === (state.settings[`quote_terms_${other}`] || '').trim()) form.elements.terms.value = state.settings[`quote_terms_${data.language}`] || '';
      },
      onSubmit: async values => { await api('PATCH', `/api/quotes/${d.quote.id}`, { ...values, version: d.quote.version }); rerender(); },
    });
  },
  'quote-line-add': () => lineForm(current),
  'quote-line-edit': button => lineForm(current, current.lines.find(line => line.id === Number(button.dataset.id))),
  'quote-line-delete': async button => {
    if (!(await confirmDialog({ title: 'Remove this line?', message: current.lines.find(line => line.id === Number(button.dataset.id))?.description, confirmLabel: 'Remove', danger: true }))) return;
    await api('DELETE', `/api/quotes/${current.quote.id}/lines/${button.dataset.id}`, { version: current.quote.version });
    rerender();
  },
  'quote-status': async button => {
    const status = button.dataset.status;
    if (status === 'sent' && current.quote.status === 'draft' && !(await confirmDialog({ title: 'Mark as sent?',
      message: 'Send the PDF yourself (Print or save PDF, then email it). After this the quotation is not changed; its deal moves to Proposal.', confirmLabel: 'Mark as sent' }))) return;
    await api('POST', `/api/quotes/${current.quote.id}/status`, { version: current.quote.version, status });
    toast(`Quotation ${label('quoteStatuses', status).toLowerCase()}.`);
    rerender();
  },
  'quote-duplicate': async () => {
    const result = await api('POST', `/api/quotes/${current.quote.id}/duplicate`, {});
    toast('A new draft was made from this quotation.');
    go(`#/quotes/${result.id}`);
  },
  'quote-delete': async () => {
    if (!(await confirmDialog({ title: `Delete draft ${current.quote.number}?`, message: 'The draft and its lines are removed. This cannot be undone.', confirmLabel: 'Delete', danger: true }))) return;
    await api('DELETE', `/api/quotes/${current.quote.id}`, {});
    toast('Draft deleted.');
    go('#/quotes');
  },
};

document.addEventListener('click', async event => {
  const button = event.target.closest('[data-action]');
  if (!button) {
    const row = event.target.closest('tr[data-href]');
    if (row && !event.target.closest('a, button')) location.hash = row.dataset.href;
    if (!event.target.closest('.menu-wrap')) document.querySelector('.menu')?.setAttribute('hidden', '');
    return;
  }
  const action = actions[button.dataset.action];
  if (!action) return;
  event.preventDefault();
  if (button.closest('.menu')) button.closest('.menu').hidden = true;
  try {
    await action(button, event);
  } catch (error) {
    toast(error.message, 'error');
    if (error.status === 409) rerender();
  }
});

// ---- Forms on the page ---------------------------------------------------------------------------
const forms = {
  'enquiry-filter': form => go(withParams('#/enquiries', new URLSearchParams(location.hash.split('?')[1] || ''), { q: form.elements.q.value.trim(), kind: form.elements.kind.value })),
  'pipeline-filter': form => go(withParams('#/pipeline', new URLSearchParams(location.hash.split('?')[1] || ''), {
    q: form.elements.q.value.trim(), source: form.elements.source.value, owner: form.elements.owner?.value || '', stage: form.elements.stage?.value === 'open' ? '' : form.elements.stage?.value || '' })),
  'vat-filter': form => go(`#/billing?tab=vat&from=${form.elements.from.value}&to=${form.elements.to.value}`),
  'companies-filter': form => go(withParams('#/companies', new URLSearchParams(location.hash.split('?')[1] || ''), { q: form.elements.q.value.trim() })),
  'enquiry-notes': async form => {
    await api('PATCH', `/api/enquiries/${current.enquiry.id}`, { version: current.enquiry.version, follow_up_date: form.elements.follow_up_date.value || null, notes: form.elements.notes.value });
    toast('Saved.');
    rerender();
  },
  'ticket-reply': async form => {
    const body = form.elements.body.value.trim();
    if (!body) return;
    const chosen = [...form.elements.files.files];
    if (chosen.length > 3 || chosen.some(file => file.size > 5 * 1024 * 1024)) throw new Error('Attach at most 3 files of up to 5 MB each.');
    const files = await Promise.all(chosen.map(async file => ({ name: file.name, type: file.type, data: await asBase64(file, file.name) })));
    await api('POST', `/api/tickets/${current.ticket.id}/reply`, { body, internal: form.elements.internal.checked, files });
    toast(form.elements.internal.checked ? 'Note added.' : 'Reply sent.');
    rerender();
  },
  activity: async form => {
    const body = form.elements.body.value.trim();
    if (!body) { form.elements.body.focus(); return; }
    await api('POST', '/api/activities', { kind: form.elements.kind.value, body, occurred_at: uaeInputToIso(form.elements.occurred_at.value), [form.dataset.link]: Number(form.dataset.id) });
    toast('Added to history.');
    rerender();
  },
  settings: async form => {
    state.settings = await api('PATCH', '/api/settings', { business_name: form.elements.business_name.value, invoice_prefix: form.elements.invoice_prefix.value,
      default_currency: form.elements.default_currency.value });
    toast('Defaults saved.');
  },
  'quote-settings': async form => {
    const text = name => form.elements[name].value.trim() || null;
    state.settings = await api('PATCH', '/api/settings', {
      legal_name: form.elements.legal_name.value, business_address: text('business_address'),
      business_email: text('business_email'), business_phone: text('business_phone'), business_website: text('business_website'),
      quote_validity_days: Number(form.elements.quote_validity_days.value), quote_tax_label: text('quote_tax_label'),
      quote_terms_en: text('quote_terms_en'), quote_terms_ar: text('quote_terms_ar'),
    });
    toast('Letterhead and quotation details saved.');
  },
  'privacy-settings': async form => {
    state.settings = await api('PATCH', '/api/settings', { spam_retention_days: Number(form.elements.spam_retention_days.value) });
    toast('Saved.');
  },
  'inbound-settings': async form => {
    state.settings = await api('PATCH', '/api/settings', { inbound_address: form.elements.inbound_address.value.trim() || null });
    toast('Saved.');
    rerender();
  },
  'demo-settings': async form => {
    state.settings = await api('PATCH', '/api/settings', { meeting_link: form.elements.meeting_link.value.trim() || null, demo_minutes: Number(form.elements.demo_minutes.value),
      booking_url: form.elements.booking_url.value.trim() || null, demo_access_days: Number(form.elements.demo_access_days.value) });
    toast('Saved.');
  },
  'portal-settings': async form => {
    const text = name => form.elements[name].value.trim() || null;
    state.settings = await api('PATCH', '/api/settings', { support_phone: text('support_phone'), named_contacts: Number(form.elements.named_contacts.value), support_hours_en: text('support_hours_en'), support_hours_ar: text('support_hours_ar'),
      support_times_en: text('support_times_en'), support_times_ar: text('support_times_ar') });
    toast('Portal settings saved.');
    rerender();
  },
  'automation-settings': async form => {
    state.settings = await api('PATCH', '/api/settings', { auto_invoice: form.elements.auto_invoice.value, auto_invoice_days: Number(form.elements.auto_invoice_days.value),
      reminders_enabled: form.elements.reminders_enabled.value });
    toast('Automation saved.');
  },
  'billing-settings': async form => {
    const vat = inputToCents(form.elements.vat_rate.value);
    if (!Number.isInteger(vat) || vat > 10000) throw new Error('Enter a VAT rate such as 5.');
    const text = name => form.elements[name].value.trim() || null;
    state.settings = await api('PATCH', '/api/settings', { tax_number: text('tax_number'), vat_rate_bp: vat, payment_terms_days: Number(form.elements.payment_terms_days.value),
      bank_name: text('bank_name'), bank_account_name: text('bank_account_name'), bank_iban: text('bank_iban'), bank_swift: text('bank_swift') });
    toast('VAT and invoicing saved.');
    rerender();
  },
  'agreement-settings': async form => {
    state.settings = await api('PATCH', '/api/settings', { notice_days: Number(form.elements.notice_days.value), suspension_days: Number(form.elements.suspension_days.value),
      export_days: Number(form.elements.export_days.value), jurisdiction: form.elements.jurisdiction.value, courts: form.elements.courts.value, contract_basis: form.elements.contract_basis.value });
    toast('Agreement settings saved.');
    rerender();
  },
  password: async form => {
    await api('POST', '/api/password', { current: form.elements.current.value, password: form.elements.password.value });
    showLogin('Password changed. Sign in with the new password.');
  },
};
document.addEventListener('submit', async event => {
  const form = event.target.closest('form[data-form]');
  if (!form) return;
  event.preventDefault();
  const submit = form.querySelector('[type=submit]');
  if (submit) submit.disabled = true;
  try {
    await forms[form.dataset.form](form);
  } catch (error) {
    toast(error.message, 'error');
    if (error.status === 409) rerender();
  } finally {
    if (submit) submit.disabled = false;
  }
});
document.addEventListener('change', event => {
  const form = event.target.closest('form[data-form$="-filter"]');
  if (form && event.target.tagName === 'SELECT') form.requestSubmit();
});

// ---- Sign-in -------------------------------------------------------------------------------------
const PRIVACY_LABELS = { enquiries: ['enquiry', 'enquiries'], contacts: ['contact', 'contacts'], portal_accounts: ['portal account', 'portal accounts'],
  support_messages: ['support message', 'support messages'], emails_sent_to_them: ['email sent to them', 'emails sent to them'], emails_from_them: ['email from them', 'emails from them'],
  demo_accounts: ['demo account', 'demo accounts'], portal_history: ['line of portal history', 'lines of portal history'] };

function privacyResult(found) {
  const held = Object.entries(found.counts).filter(([, n]) => n);
  const dialog = openForm({
    title: found.email,
    intro: held.length ? `Held: ${held.map(([key, n]) => plural(n, ...(PRIVACY_LABELS[key] || [key]))).join(', ')}.` : 'Nothing is held under this address.',
    fields: held.length ? [{ name: 'confirm', label: 'To erase, type the address again', type: 'email', help: 'Erasing cannot be undone. Download their data first if they asked for it.' }] : [],
    submitLabel: held.length ? 'Erase their personal data' : 'Close',
    danger: Boolean(held.length),
    onSubmit: async data => {
      if (!held.length) return;
      await api('POST', '/api/privacy/erase', { email: found.email, confirm: data.confirm || '' });
      toast('Personal data erased.');
      rerender();
    },
  });
  if (held.length) {
    const download = document.createElement('button');
    download.type = 'button';
    download.className = 'button';
    download.textContent = 'Download their data (JSON)';
    download.addEventListener('click', async () => {
      const data = await api('POST', '/api/privacy/export', { email: found.email });
      const link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }));
      link.download = `personal-data-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    dialog.querySelector('.modal-foot').prepend(download);
  }
}

function importSummary(result) {
  return html`<span class="import-summary">${plural(result.rows, 'row')}: <strong>${result.created} ${result.preview ? 'to add' : 'added'}</strong>, ${result.duplicates} already here, ${result.errors} with problems.</span>
    ${result.columns_ignored.length ? html`<span class="muted small">Columns not used: ${result.columns_ignored.join(', ')}.</span>` : ''}
    ${result.problems.length ? html`<span class="import-problems">${result.problems.map(row => html`<span>Row ${row.line}: ${row.message}</span>`)}</span>` : ''}`;
}

function importResult(kind, csv, preview) {
  openForm({
    title: preview.created ? 'Ready to import' : 'Nothing to import',
    intro: importSummary(preview),
    fields: [],
    submitLabel: preview.created ? `Import ${plural(preview.created, 'row')}` : 'Close',
    onSubmit: async () => {
      if (!preview.created) return;
      const done = await api('POST', '/api/import', { kind, csv });
      toast(`${plural(done.created, 'row')} imported${done.errors ? `, ${done.errors} skipped` : ''}.`);
      rerender();
    },
  });
}

/** When email is not set up, the admin passes the invitation link on privately. */
function showLink(link) {
  openForm({ title: 'Send this link yourself', intro: html`Email is not set up on this server, so no invitation was sent. Send this link privately; it works once, within 3 days: <code class="secret">${link}</code>`,
    fields: [], submitLabel: 'Done', onSubmit: async () => {} });
}

function showRecoveryCodes(codes) {
  openForm({
    title: 'Save your recovery codes',
    intro: html`Each code signs you in once if your phone is lost or replaced. Keep them somewhere private, such as your password manager. They are not shown again.
      <span class="recovery-codes">${codes.map(code => html`<code>${code}</code>`)}</span>`,
    fields: [],
    submitLabel: 'I have saved them',
    onSubmit: async () => {},
  });
}

/** An invited teammate chooses a password; the token stays in the address's #fragment, never in server logs. */
function showWelcome(token) {
  document.title = 'Welcome · JAKH CRM';
  app.innerHTML = String(html`<main class="login">
    <form class="login-card" id="welcome" novalidate>
      <div class="brand brand-login"><span class="brand-mark" aria-hidden="true">J</span><span>JAKH <b>CRM</b></span></div>
      <h1>Choose your password</h1>
      <p class="muted">You were invited to JAKH CRM. Choose a password of at least 12 characters; you sign in with it and your email.</p>
      <div class="field"><label for="w-password">New password</label><input id="w-password" type="password" name="password" autocomplete="new-password" minlength="12" required></div>
      <div class="field"><label for="w-again">Type it again</label><input id="w-again" type="password" name="again" autocomplete="new-password" minlength="12" required></div>
      <p class="form-error" role="alert" hidden></p>
      <button class="button button-primary button-block" type="submit">Set my password</button>
    </form>
  </main>`);
  const form = document.getElementById('welcome');
  form.elements.password.focus();
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const error = form.querySelector('.form-error');
    error.hidden = true;
    if (form.elements.password.value !== form.elements.again.value) { error.textContent = 'The two passwords are different.'; error.hidden = false; return; }
    try {
      const { email } = await api('POST', '/api/invite/accept', { token, password: form.elements.password.value });
      history.replaceState(null, '', '/');
      showLogin('Your password is set. Sign in now.', email);
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
    }
  });
}

function showLogin(message = '', email = '') {
  state.user = null;
  session.csrf = '';
  document.title = 'Sign in · JAKH CRM';
  app.innerHTML = String(html`<main class="login">
    <form class="login-card" id="login" novalidate>
      <div class="brand brand-login"><span class="brand-mark" aria-hidden="true">J</span><span>JAKH <b>CRM</b></span></div>
      <h1>Sign in</h1>
      ${message ? html`<p class="notice">${message}</p>` : ''}
      <div class="field"><label for="login-email">Email</label><input id="login-email" type="email" name="email" autocomplete="username" required></div>
      <div class="field"><label for="login-password">Password</label><input id="login-password" type="password" name="password" autocomplete="current-password" required></div>
      <div class="field" data-code hidden><label for="login-code">Code from your authenticator app</label><input id="login-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="20">
        <p class="help">Lost your phone? Enter one of your recovery codes instead.</p></div>
      <p class="form-error" role="alert" hidden></p>
      <button class="button button-primary button-block" type="submit">Sign in</button>
    </form>
  </main>`);
  const form = document.getElementById('login');
  form.elements.email.value = email;
  (email ? form.elements.password : form.elements.email).focus();
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const error = form.querySelector('.form-error');
    error.hidden = true;
    const button = form.querySelector('button');
    button.disabled = true;
    try {
      await api('POST', '/api/login', { email: form.elements.email.value.trim(), password: form.elements.password.value, code: form.elements.code.value.trim() });
      await start();
    } catch (failure) {
      error.textContent = failure.message;
      button.disabled = false;
      const asked = failure.data?.two_factor && !form.elements.code.value.trim();
      error.hidden = Boolean(asked);   // the first time, the code field itself is the message
      if (failure.data?.two_factor) {
        form.querySelector('[data-code]').hidden = false;
        form.elements.code.select();
      } else {
        form.elements.password.select();
      }
    }
  });
}

async function start() {
  const welcome = /^#\/welcome\/([A-Za-z0-9_-]{20,100})$/.exec(location.hash);
  if (welcome) return showWelcome(welcome[1]);
  try {
    const data = await api('GET', '/api/session');
    Object.assign(state, { user: data.user, meta: data.meta, settings: data.settings, version: data.version, services: data.services || {}, team: data.team || [] });
    session.csrf = data.csrf;
    renderShell();
    await route();
  } catch (error) {
    if (error.status === 401) showLogin();
    else app.innerHTML = String(html`<main class="login"><div class="login-card"><h1>JAKH CRM is not available</h1><p>${error.message}</p><button class="button" data-action="reload">Try again</button></div></main>`);
  }
}

window.addEventListener('hashchange', route);
window.addEventListener('crm:signed-out', () => { if (state.user) showLogin('Your session has ended. Please sign in again.'); });
start();
