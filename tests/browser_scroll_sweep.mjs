#!/usr/bin/env node
// ERP-wide scroll sweep (R44, 18 November 2026; owner: "the scroll issue seem to be common, make sure it's not happening
// across any other pages in the ERP"). Not a frontend unit suite: run it against a LOCAL rehearsal server only.
//
//   node tests/browser_scroll_sweep.mjs --origin http://127.0.0.1:8988 --login <temporary admin> --password-file <600 file>
//        --out <folder> [--as admin|<designation code>|portal.<persona>] [--sizes desktop,phone] [--langs en_US,ar_001]
//        [--port 9450] [--limit N] [--only <text in the menu path>|<action ids>] [--checks scroll,align,look] [--icons <names file>]
//        [--side-panel-only]   (sizes may also be WIDTHxHEIGHT, e.g. --sizes 1100x800,1280x800)
//
// A throwaway headless Chrome (fresh profile) signs in with the temporary administrator; with --as <designation> it then
// switches through View as (the named colleague) and back at the end. Every menu that opens a window action (each of its
// view types, the form as a new record; a target="new" action opens as a dialog) or a client action is opened through the
// web client's own URL, in each size (desktop 1280x800, phone 390x844) and language (the account's own language is set,
// then put back). After the page settles, every scroll box of the content is scrolled to its end: FAIL when visible content
// still sits below the viewport, or when a large box hides more than a line of content without being able to scroll (the
// Documentation bug); at phone width also FAIL on horizontal page overflow. The sidebar and, for portal personas, their portal pages are checked the same way.
// Writes <out>/sweep-<as>.json (every page: PASS/FAIL/ERROR, size, language, reason) and a PNG for each failure.
// Figures in a straight line (owner, 18 November 2026: "numbers are floating instead of being in a straight line"): in every
// table of the page, the first text line of each cell of a row starts at the same height (within 10 px), and a column whose
// cells all hold figures shares one edge with its header: the end for amounts, the start for codes kept as text (R45:
// account codes start at the left in English and at the right in Arabic). A page that breaks either FAILs ("figures not
// in a straight line"); --checks scroll leaves this check out.
// What the page shows (--checks look): no vendor name ("Odoo", in Latin or Arabic letters; owner: no "Odoo" anywhere users
// can see), no element with the former icon class ("fa"), and, with --icons (one icon name per line: the engine's
// web/icons.py), every displayed icon drawn by a name the icon font carries (a name outside it shows stray letters).
// A page that breaks one FAILs ("shows ...").
// Console errors (uncaught exceptions, console.error, browser error log entries) seen while a page loads and is checked are
// recorded on that page ("console") and counted in the summary ("console_errors": pages with at least one).
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const argv = process.argv.slice(2);
const opt = (name, fallback) => { const i = argv.indexOf(`--${name}`); return i >= 0 ? argv[i + 1] : fallback; };
const origin = opt('origin');
if (!origin || !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)) throw new Error('--origin must be a local rehearsal server (http://127.0.0.1:<port>)');
const login = opt('login'), password = readFileSync(opt('password-file'), 'utf8').trim(), out = opt('out');
const as = opt('as', 'admin');
const SIZES = { desktop: [1280, 800], phone: [390, 844] };
const sizes = opt('sizes', 'desktop,phone').split(','), langs = opt('langs', 'en_US,ar_001').split(',');
// R45 (19 November 2026): a size may be WIDTHxHEIGHT (laptop widths between desktop and phone); --side-panel-only checks
// only the list of each register with a side panel (status panel), where the list must fit beside the panel (R45 fix 4).
for (const size of sizes) if (!SIZES[size] && /^\d+x\d+$/.test(size)) SIZES[size] = size.split('x').map(Number);
const SIDE_PANEL_ONLY = argv.includes('--side-panel-only');
const PORT = Number(opt('port', 9450)), LIMIT = Number(opt('limit', 0)), ONLY = opt('only', '');
const CHECKS = opt('checks', 'scroll,align,look').split(',');
const ICONS = opt('icons') ? readFileSync(opt('icons'), 'utf8').split('\n').map(name => name.trim()).filter(Boolean) : null;
const VIEW_TYPES = ['list', 'kanban', 'form', 'pivot', 'graph', 'calendar', 'activity', 'gantt', 'map', 'hierarchy', 'cohort'];
const sleep = ms => new Promise(r => setTimeout(r, ms));
mkdirSync(out, { recursive: true });

// A DevTools port already answering belongs to another browser (another sweep, a leftover of a stopped one): driving it
// would mix two runs. Refuse rather than attach to it.
try { await fetch(`http://127.0.0.1:${PORT}/json/version`); throw new Error(`DevTools port ${PORT} is already in use; choose another --port`); }
catch (error) { if (String(error).includes('already in use')) throw error; }
const profile = mkdtempSync(join(tmpdir(), 'r44-sweep-'));
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--user-data-dir=${profile}`,
  `--remote-debugging-port=${PORT}`, '--no-first-run', '--hide-scrollbars=false', 'about:blank'], { stdio: 'ignore' });
// A stopped sweep closes its browser too, so no headless Chrome is left holding the port.
for (const signal of ['SIGTERM', 'SIGINT', 'SIGHUP']) process.on(signal, () => { chrome.kill('SIGTERM'); process.exit(143); });

// In-page check: is the lowest content element reachable by scrolling, and no horizontal page overflow on a phone?
const CHECK = `(async (phone) => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const errorBox = document.querySelector('.o_error_dialog, .o_notification.bg-danger, .o_notification_manager .border-danger');
  // The engine's refusal to create, in English or Arabic ("لا يُسمح لك بإنشاء سجلات ..."): the same SKIP in both languages.
  const refused = errorBox && /not allowed to create|cannot create|create.*not allowed|لا يُ?سمح لك بإنشاء/i.test(errorBox.innerText);
  if (refused) return { result: 'SKIP', reason: 'this account may not create these records: no new form to check' };
  const dialog = [...document.querySelectorAll('.modal.show .modal-content')].pop();
  const root = dialog || document.querySelector('.o_action_manager > .o_action') || document.querySelector('.o_action_manager > *')
    || document.querySelector('#wrapwrap') || document.body;
  if (!root) return { result: 'ERROR', reason: 'no action content' };
  const skip = el => el.closest('.o_popover, .dropdown-menu, .o-overlay-container, .o_notification_manager, .tooltip, .visually-hidden, .o-tooltip, .o_kanban_ghost');
  const scrolls = el => { const st = getComputedStyle(el); return /(auto|scroll)/.test(st.overflowY) && el.scrollHeight > el.clientHeight + 1; };
  // 1. Scroll every scroll box of the content (and its ancestors, and the page) to its end, instantly; wait until still.
  const boxes = [...root.querySelectorAll('*')].filter(scrolls);
  for (let a = root; a; a = a.parentElement) if (scrolls(a)) boxes.push(a);
  for (let pass = 0; pass < 3; pass++) {
    for (const box of boxes) box.scrollTop = box.scrollHeight;
    (document.scrollingElement || document.documentElement).scrollTop = 1e7;
    await sleep(150);
  }
  // 2. After that, no visible part of any content may sit below the viewport (what is clipped by an ancestor counts only up
  //    to that ancestor's edge).
  const vh = window.innerHeight;
  let worst = null, worstBottom = -Infinity;
  for (const el of root.querySelectorAll('*')) {
    if (el.children.length && !['BUTTON', 'A', 'IMG', 'INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName)) continue;
    if (skip(el)) continue;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || st.position === 'fixed') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    let bottom = r.bottom, top = r.top;
    for (let a = el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      if (getComputedStyle(a).overflowY !== 'visible') { const ar = a.getBoundingClientRect(); bottom = Math.min(bottom, ar.bottom); top = Math.max(top, ar.top); }
    }
    if (bottom - top < 1) continue;   // entirely clipped away (another tab, a collapsed panel)
    if (bottom > worstBottom) { worstBottom = bottom; worst = el; }
  }
  const out = worst ? { tag: worst.tagName, text: (worst.innerText || worst.value || worst.alt || '').trim().slice(0, 50), bottom: Math.round(worstBottom), viewport: vh } : { viewport: vh };
  if (worst && worstBottom > vh + 2) return { ...out, result: 'FAIL', reason: 'content stays below the viewport with every scroll box at its end' };
  // 3. A large box that hides more than a line of its content but cannot scroll (the Documentation bug: the page was cut off).
  for (const a of [root, ...root.querySelectorAll('*'), root.parentElement].filter(Boolean)) {
    if (skip(a)) continue;
    const st = getComputedStyle(a);
    if (!['hidden', 'clip'].includes(st.overflowY)) continue;
    if (a.clientHeight < 200 || a.scrollHeight <= a.clientHeight + 24) continue;
    const ar = a.getBoundingClientRect();
    if (ar.height < 1 || ar.top >= vh) continue;
    return { ...out, result: 'FAIL', reason: 'content cut off inside a box that cannot scroll: ' + (a.className || a.tagName).toString().slice(0, 60) + ' (' + a.scrollHeight + 'px in ' + a.clientHeight + 'px)' };
  }
  if (phone) {
    const width = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
    if (width > window.innerWidth + 1) return { ...out, result: 'FAIL', reason: 'horizontal page overflow ' + width + 'px at ' + window.innerWidth + 'px' };
  }
  if (errorBox) return { ...out, result: 'ERROR', reason: 'error shown: ' + errorBox.innerText.slice(0, 120) };
  return { ...out, result: 'PASS', reason: worst ? '' : 'empty content' };
})`;

// In-page check: every table's rows start their cells on one line; all-figure columns share one right edge with the header.
const ALIGN = String.raw`(() => {
  const FIGURE_RE = /^[-−–(]?\s*(?:[A-Z]{3}|[$€£]|د\.إ\.?)?\s*[\d٠-٩][\d٠-٩.,  \s٬٫]*\s*(?:%|[A-Z]{3}|[$€£]|د\.إ\.?)?\)?$/;
  // Arabic amounts carry invisible direction marks around the currency ("‏0.00 د.إ.‏"): a figure all the same.
  const FIGURE = { test: text => FIGURE_RE.test(text.replace(/[\u200e\u200f\u061c\u202a-\u202e\u2066-\u2069]/g, '').trim()) };
  const lines = cell => { const range = document.createRange(); range.selectNodeContents(cell);
    return [...range.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5); };
  const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
  const issues = [];
  const name = (table, index) => { const th = table.querySelectorAll('thead th')[index]; return ((th && th.innerText) || '#' + index).trim().replace(/\s+/g, ' ').slice(0, 30); };
  for (const table of document.querySelectorAll('.o_action_manager table, .modal.show table, #wrapwrap table')) {
    // Screen-reader tables (a chart's data under .visually-hidden) are clipped to a pixel: never seen, so not measured.
    if (!visible(table) || table.closest('.o_popover, .dropdown-menu, .o-overlay-container, .visually-hidden, .sr-only')) continue;
    const rows = [...table.querySelectorAll(':scope > tbody > tr')].filter(visible).slice(0, 30);
    // 1. One line per row: the first text line of every cell with text starts at the same height.
    for (const row of rows) {
      const tops = [...row.children].filter(td => td.tagName === 'TD' && visible(td) && (td.innerText || '').trim())
        .map((td, index) => ({ td, rects: lines(td) })).filter(item => item.rects.length)
        .map(item => ({ td: item.td, top: Math.min(...item.rects.map(r => r.top)) }));
      if (tops.length < 2) continue;
      const highest = Math.min(...tops.map(t => t.top)), lowest = Math.max(...tops.map(t => t.top));
      if (lowest - highest > 10) {
        const low = tops.find(t => t.top === lowest).td, cells = [...row.children];
        issues.push('row cells start ' + Math.round(lowest - highest) + 'px apart ("' + name(table, cells.indexOf(low)) + '": ' + (low.innerText || '').trim().slice(0, 20) + ')');
        break;
      }
    }
    // 2. A column of figures shares an edge with its header. Columns are counted with merged cells, so a group
    // row (its name spanning three columns, then its totals) is read under the right headings.
    const columnsOf = row => { const at = []; let column = 0; for (const cell of row.children) { at[column] = cell; column += Math.max(1, cell.colSpan || 1); } return at; };
    const grid = rows.map(columnsOf);
    const width = Math.max(0, ...grid.map(at => at.length));
    for (let index = 0; index < width; index++) {
      const cells = grid.map(at => at[index]).filter(td => td && td.tagName === 'TD' && visible(td) && (td.innerText || '').trim());
      if (cells.length < 2 || !cells.every(td => FIGURE.test(td.innerText.trim()))) continue;
      // The edge the column is aligned to: amounts sit at the end; codes and numbers kept as text at the start (in
      // English the left, in Arabic the right): their heading starts where they start.
      const style = getComputedStyle(cells[0]), rtl = style.direction === 'rtl';
      const atLeft = style.textAlign === 'left' || (style.textAlign === 'start' && !rtl) || (style.textAlign === 'end' && rtl);
      const edgeOf = rects => atLeft ? Math.min(...rects.map(r => r.left)) : Math.max(...rects.map(r => r.right));
      const rights = cells.map(td => lines(td)).filter(rects => rects.length).map(edgeOf);
      if (rights.length < 2) continue;
      const spread = Math.max(...rights) - Math.min(...rights);
      // The heading over this column: the lowest header cell whose width covers the column (merged and multi-row
      // headings included), found by position rather than by counting cells.
      const box = cells[0].getBoundingClientRect(), centre = (box.left + box.right) / 2;
      const heads = [...table.querySelectorAll('thead th')].filter(th => { const r = th.getBoundingClientRect(); return r.width > 0 && r.left <= centre && r.right >= centre && (th.innerText || '').trim(); });
      const th = heads.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0];
      const label = th ? th.innerText.trim().replace(/\s+/g, ' ').slice(0, 30) : name(table, index);
      const headingLines = th ? lines(th) : [];
      const header = headingLines.length ? edgeOf(headingLines) : null;
      if (spread > 3) issues.push('figures in "' + label + '" do not share one ' + (atLeft ? 'left' : 'right') + ' edge (' + Math.round(spread) + 'px)');
      else if (header !== null && Math.abs(header - (atLeft ? Math.min(...rights) : Math.max(...rights))) > 24)
        issues.push('header "' + label + '" is not aligned with its figures');
    }
  }
  return issues.slice(0, 5);
})()`;

// In-page check: no vendor name in the page's text, no former icon class, every displayed icon drawn (when the icon
// names are given).
const LOOK = String.raw`((icons) => {
  const issues = [];
  const text = document.body.innerText || '';
  const vendor = text.search(/odoo|أودو|اودو/i);
  if (vendor >= 0) issues.push('shows the vendor name: "' + text.slice(Math.max(0, vendor - 30), vendor + 30).replace(/\s+/g, ' ') + '"');
  const shown = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
  const former = [...document.querySelectorAll('.fa')].filter(shown);
  if (former.length) issues.push('shows ' + former.length + ' icon(s) with the former icon class (' + former[0].className + ')');
  if (icons) {
    const known = new Set(icons);
    const undrawn = new Set();
    for (const el of document.querySelectorAll('.oi')) {
      if (!shown(el)) continue;
      const glyph = getComputedStyle(el, '::before').content.replace(/^["']|["']$/g, '');
      if (!glyph || glyph === 'none' || glyph === 'normal' || glyph.startsWith('oi_') || known.has(glyph)) continue;
      undrawn.add(glyph);
    }
    if (undrawn.size) issues.push('shows icons the icon font cannot draw: ' + [...undrawn].slice(0, 5).join(', '));
  }
  return issues;
})`;

let send, evaluate, reconnects = 0, metrics = null;
// A DevTools call that never answers (a hung page) fails after two minutes, so the page is recorded as an ERROR and the
// sweep goes on; a dropped DevTools connection (seen once, after two hours of one lane) is opened again, at most three
// times a lane, with the same device size, and the call is repeated. Without these the lane waited for ever.
const CALL_TIMEOUT = 120000;
async function connect() {
  for (let i = 0; i < 60; i++) { try { await fetch(`http://127.0.0.1:${PORT}/json/version`); break; } catch { await sleep(250); } }
  const target = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find(t => t.type === 'page');
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { socket.onopen = res; socket.onerror = rej; });
  let id = 0; const pending = new Map();
  socket.onmessage = ({ data }) => { const m = JSON.parse(data); noteConsole(m); if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); } };
  socket.onclose = () => { for (const p of pending.values()) p.reject(new Error('DevTools connection closed')); pending.clear(); };
  const call = (method, params) => new Promise((res, rej) => {
    if (socket.readyState !== WebSocket.OPEN) { rej(new Error('DevTools connection closed')); return; }
    const n = ++id;
    const timer = setTimeout(() => { if (pending.delete(n)) rej(new Error('DevTools call timed out: ' + method)); }, CALL_TIMEOUT);
    pending.set(n, { resolve: v => { clearTimeout(timer); res(v); }, reject: e => { clearTimeout(timer); rej(e); } });
    socket.send(JSON.stringify({ id: n, method, params }));
  });
  send = async (method, params = {}) => {
    try { return await call(method, params); } catch (error) {
      if (!/DevTools connection closed/.test(String(error)) || reconnects >= 3) throw error;
      reconnects += 1; await sleep(2000); await connect(); return send(method, params);
    }
  };
  // A page that navigates while being read (a redirect, a reload after assets) is read again, at most three times.
  evaluate = async expression => {
    for (let attempt = 0; ; attempt++) {
      try {
        const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
        if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 300));
        return r.result.value;
      } catch (error) {
        if (attempt >= 2 || !/navigated or closed|context was destroyed|Cannot find context/.test(String(error))) throw error;
        await sleep(1500);
      }
    }
  };
  await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable'); await send('Network.enable');
  if (metrics) await send('Emulation.setDeviceMetricsOverride', metrics);
}
// Console errors since the last page check (reset by each check).
let consoleBuffer = [];
function noteConsole(m) {
  const p = m.params || {};
  let text = null;
  if (m.method === 'Runtime.exceptionThrown') text = 'exception: ' + (p.exceptionDetails?.exception?.description || p.exceptionDetails?.text || '');
  else if (m.method === 'Runtime.consoleAPICalled' && p.type === 'error') text = 'console.error: ' + (p.args || []).map(a => a.value ?? a.description ?? '').join(' ');
  else if (m.method === 'Log.entryAdded' && p.entry?.level === 'error') text = `log (${p.entry.source}): ${p.entry.text} ${p.entry.url || ''}`;
  // Chrome's own note that it blocked a "leave page?" prompt in a page nobody clicked (headless navigation) is not
  // the page's error.
  if (text && /Blocked attempt to show a 'beforeunload' confirmation panel/.test(text)) return;
  if (text && consoleBuffer.length < 20) consoleBuffer.push(text.replace(/\s+/g, ' ').slice(0, 300));
}
const rpc = (url, params) => evaluate(`fetch(${JSON.stringify(url)}, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({jsonrpc:'2.0', method:'call', params:${JSON.stringify(params || {})}})}).then(r=>r.json()).then(r=>r.error ? {error: (r.error.data && r.error.data.message) || r.error.message} : r.result)`);
async function go(url) { consoleBuffer = []; await send('Page.navigate', { url: origin + url }); await sleep(700); }
async function settle(webclient = true) {
  // Settled: the page loaded, nothing is loading, and the action's own content (or the dialog) stopped changing:
  // the same number of elements and the same scroll height three times in a row (at most about 15 s).
  let last = '';
  for (let i = 0, quiet = 0; i < 60 && quiet < 3; i++) {
    const state = await evaluate(`(() => { if (document.readyState !== 'complete' || document.querySelector('.o_loading_indicator, .o_blockUI, .o_spinner')) return 'busy';
      const root = document.querySelector('.modal.show .modal-body') || ${webclient ? "document.querySelector('.o_action_manager > *')" : "document.querySelector('#wrapwrap') || document.body"};
      if (!root || !root.children.length) return 'busy'; return root.querySelectorAll('*').length + ':' + root.scrollHeight; })()`).catch(() => 'busy');
    quiet = state !== 'busy' && state === last ? quiet + 1 : 0; last = state; await sleep(250);
  }
}
async function setLang(lang) {
  const info = await rpc('/web/session/get_session_info', {});
  await rpc('/web/dataset/call_kw/res.users/write', { model: 'res.users', method: 'write', args: [[info.uid], { lang }], kwargs: {} });
}

const results = [];
let failures = 0;
async function check(entry) {
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const value = await evaluate(`${CHECK}(${entry.size === 'phone'})`);
      Object.assign(entry, value);
      break;
    } catch (error) {
      Object.assign(entry, { result: 'ERROR', reason: String(error).slice(0, 200) });
      if (!/navigated or closed|Execution context was destroyed/.test(String(error))) break;
      await sleep(1000); await settle();   // the page navigated while being checked (a redirect): check it again once
    }
  }
  // The page is in the language being checked (the account language or the portal address took effect).
  if (entry.lang && ['PASS', 'SKIP'].includes(entry.result)) {
    const shown = await evaluate('document.documentElement.lang').catch(() => '');
    if (!String(shown).toLowerCase().startsWith(entry.lang.slice(0, 2).toLowerCase())) Object.assign(entry, { result: 'ERROR', reason: 'page shown in "' + shown + '", not ' + entry.lang });
  }
  // Beside a side panel the list fits its box: no sideways scrolling (R45 fix 4, owner decision "Fold the side panel").
  if (entry.result === 'PASS' && entry.kind === 'list') {
    const side = await evaluate(`(() => { const list = document.querySelector('.o_component_with_search_panel .o_list_renderer');
      return list ? [list.scrollWidth, list.clientWidth] : null; })()`).catch(() => null);
    if (side) {
      entry.side_panel = true;
      if (side[0] > side[1] + 1) Object.assign(entry, { result: 'FAIL', reason: 'list scrolls sideways beside its side panel: ' + side[0] + 'px in ' + side[1] + 'px' });
    }
  }
  if (CHECKS.includes('align') && entry.result === 'PASS') {
    const issues = await evaluate(ALIGN).catch(() => []);
    if (issues && issues.length) Object.assign(entry, { result: 'FAIL', reason: 'figures not in a straight line: ' + issues[0], align: issues });
  }
  if (CHECKS.includes('look') && entry.result === 'PASS') {
    const issues = await evaluate(`${LOOK}(${JSON.stringify(ICONS)})`).catch(() => []);
    if (issues && issues.length) Object.assign(entry, { result: 'FAIL', reason: issues[0], look: issues });
  }
  if (consoleBuffer.length) entry.console = consoleBuffer;
  consoleBuffer = [];
  if (!['PASS', 'SKIP'].includes(entry.result)) {
    failures += 1;
    const shot = await send('Page.captureScreenshot', { format: 'png' }).catch(() => null);
    if (shot) { entry.screenshot = `fail-${as}-${failures}.png`; writeFileSync(join(out, entry.screenshot), Buffer.from(shot.data, 'base64')); }
  }
  results.push(entry);
}

try {
  await connect();
  await go('/web/login');
  const auth = await rpc('/web/session/authenticate', { db: 'jakh_staging_a', login, password });
  if (!auth || auth.error) throw new Error('sign-in failed');
  if (as === 'admin') {
    // Every company of the administrator active (its own first), so lists show their records rather than one company's
    // few: the live Administrator works in Sandstone Fit-Out LLC while the demonstration data is in the other company.
    const info = await rpc('/web/session/get_session_info', {});
    const companies = info.user_companies || {};
    const current = companies.current_company;
    const ids = [current, ...Object.keys(companies.allowed_companies || {}).map(Number).filter(id => id !== current)].filter(Boolean);
    if (ids.length) await send('Network.setCookie', { name: 'cids', value: ids.join('-'), url: origin });
  } else {
    const started = await rpc('/jakh/view_as/start', { code: as });
    if (!started || started.error) throw new Error('View as failed: ' + JSON.stringify(started));
  }
  const portal = as.startsWith('portal.');
  const original = (await rpc('/web/session/get_session_info', {})).user_context?.lang || 'en_US';
  for (const lang of langs) {
    await setLang(lang);
    for (const size of sizes) {
      const [width, height] = SIZES[size];
      metrics = { width, height, deviceScaleFactor: 1, mobile: false };
      await send('Emulation.setDeviceMetricsOverride', metrics);
      if (portal) {
        const pages = ['/my', '/my/jakh/projects', '/my/jakh/court', '/my/jakh/supply', '/my/jakh/subcontracts', '/my/invoices', '/my/purchase'];
        // A portal page's language is in its address (/ar/my, /en/my): a portal persona cannot change its account
        // language, so without the prefix every "Arabic" portal page was the English one.
        const prefix = lang.startsWith('ar') ? '/ar' : '/en';
        for (const page of pages) { await go(prefix + page); await settle(false); await check({ as, size, lang, kind: 'portal', url: prefix + page }); }
        continue;
      }
      await go('/odoo'); await settle();
      const menus = await evaluate(`fetch('/web/webclient/load_menus').then(r=>r.json())`);
      const byId = new Map(Object.values(menus).filter(m => m && m.id !== 'root').map(m => [m.id, m]));
      // load_menus gives each menu its children, not its parent: build the parent links from the children lists.
      const parentOf = new Map();
      for (const m of byId.values()) for (const child of m.children || []) parentOf.set(child, m.id);
      const pathOf = m => { const names = []; for (let x = m; x; x = byId.get(parentOf.get(x.id))) names.unshift(x.name); return names.join(' / '); };
      // The sidebar navigation (desktop; a drawer on a phone) reaches its last item.
      if (size === 'desktop') {
        const sidebar = await evaluate(`(async () => { let n = null; for (let i = 0; i < 40 && !n; i++) { n = document.querySelector('.jakh_sidebar_navigation'); if (!n) await new Promise(r => setTimeout(r, 250)); }
          if (!n) return { result: 'ERROR', reason: 'no sidebar' };
          const last = [...n.querySelectorAll('a, button')].filter(e => e.getBoundingClientRect().height > 0).pop(); if (!last) return { result: 'PASS', reason: 'empty' };
          last.scrollIntoView({ block: 'end', behavior: 'instant' }); await new Promise(r => setTimeout(r, 400)); const r = last.getBoundingClientRect(), nr = n.getBoundingClientRect();
          return { result: r.bottom <= Math.min(window.innerHeight, nr.bottom) + 2 ? 'PASS' : 'FAIL', reason: 'sidebar last item', bottom: Math.round(r.bottom), text: last.innerText.trim().slice(0, 40) }; })()`);
        results.push({ as, size, lang, kind: 'sidebar', url: '/odoo', menu: 'sidebar', ...sidebar });
        if (sidebar.result !== 'PASS') failures += 1;
      }
      const seen = new Set();
      let count = 0;
      for (const menu of byId.values()) {
        if (!menu.actionID || !['ir.actions.act_window', 'ir.actions.client'].includes(menu.actionModel) || seen.has(menu.actionID)) continue;
        seen.add(menu.actionID);
        // --only: text in the menu path (in the language being checked), or action numbers ("322,339") for both languages.
        if (ONLY && !(pathOf(menu).toLowerCase().includes(ONLY.toLowerCase()) || ONLY.split(',').includes(String(menu.actionID)))) continue;
        if (LIMIT && ++count > LIMIT) break;
        const base = { as, size, lang, menu: pathOf(menu), action: menu.actionID };
        // --side-panel-only: lists beside a side panel only (client pages and dialogs have none).
        if (SIDE_PANEL_ONLY && (menu.actionModel === 'ir.actions.client')) continue;
        if (menu.actionModel === 'ir.actions.client') {
          await go(`/web#action=${menu.actionID}`); await settle(); await check({ ...base, kind: 'client', url: `/web#action=${menu.actionID}` });
          // A page with an article list (Documentation): the owner's failure showed only with a long article open.
          const articles = await evaluate(`document.querySelectorAll('.jakh-doc-results > button').length`).catch(() => 0);
          for (let index = 0; index < articles; index++) {
            await evaluate(`document.querySelectorAll('.jakh-doc-results > button')[${index}].click()`);
            await settle();
            const title = await evaluate(`(document.querySelectorAll('.jakh-doc-results > button')[${index}]?.innerText || '').trim().slice(0, 60)`);
            await check({ ...base, kind: 'client-article', url: `/web#action=${menu.actionID}`, article: title });
          }
          continue;
        }
        const action = await rpc('/web/action/load', { action_id: menu.actionID });
        if (!action || action.error) { results.push({ ...base, result: 'ERROR', reason: 'action load: ' + JSON.stringify(action).slice(0, 120) }); failures += 1; continue; }
        if (SIDE_PANEL_ONLY && action.target === 'new') continue;
        if (action.target === 'new') {
          await go(`/web#action=${menu.actionID}`); await settle(); await check({ ...base, kind: 'dialog', url: `/web#action=${menu.actionID}` });
          continue;
        }
        let types = [...new Set((action.views || []).map(([, type]) => type))].filter(type => VIEW_TYPES.includes(type));
        if (SIDE_PANEL_ONLY) {
          if (!types.includes('list')) continue;
          await go(`/web#action=${menu.actionID}&view_type=list`); await settle();
          // The panel loads after the list: wait up to 3 s before deciding the list has none.
          const besidePanel = `(async () => { for (let i = 0; i < 12; i++) { if (document.querySelector('.o_component_with_search_panel')) return true; await new Promise(r => setTimeout(r, 250)); } return false; })()`;
          if (!await evaluate(besidePanel).catch(() => false)) continue;
          await check({ ...base, kind: 'list', url: `/web#action=${menu.actionID}&view_type=list` });
          continue;
        }
        for (const type of types) {
          const url = `/web#action=${menu.actionID}&view_type=${type}`;
          await go(url); await settle();
          await check({ ...base, kind: type === 'form' ? 'form-new' : type, url });
          // A saved record (desktop): its lines and every notebook tab, where embedded lists of figures live.
          if (type === 'list' && size === 'desktop' && types.includes('form')) {
            const opened = await evaluate(`(() => { const cell = document.querySelector('.o_list_table .o_data_row .o_data_cell'); if (!cell) return false; cell.click(); return true; })()`).catch(() => false);
            if (!opened) continue;
            await sleep(500); await settle();
            if (!await evaluate(`!!document.querySelector('.o_form_view')`).catch(() => false)) continue;
            await check({ ...base, kind: 'form-record', url });
            // The first notebook's tabs, each once (the one open at first was checked with the record).
            const first = await evaluate(`[...document.querySelectorAll('.o_form_view .o_notebook')].length ? [...document.querySelector('.o_form_view .o_notebook').querySelectorAll(':scope .nav-link')].findIndex(l => l.classList.contains('active')) : -1`).catch(() => -1);
            const tabs = await evaluate(`document.querySelector('.o_form_view .o_notebook') ? document.querySelector('.o_form_view .o_notebook').querySelectorAll(':scope .nav-link').length : 0`).catch(() => 0);
            for (let index = 0; index < Math.min(tabs, 9); index++) {
              if (index === first) continue;
              const tab = await evaluate(`(() => { const link = document.querySelector('.o_form_view .o_notebook').querySelectorAll(':scope .nav-link')[${index}]; if (!link || link.closest('.d-none')) return null; link.click(); return link.innerText.trim().slice(0, 40) || '#${index}'; })()`).catch(() => null);
              if (!tab) continue;
              await sleep(300); await settle();
              await check({ ...base, kind: 'form-tab', url, tab });
            }
          }
        }
      }
    }
  }
  await setLang(original);
  if (as !== 'admin') await rpc('/jakh/view_as/return', {});
} catch (error) {
  results.push({ as, result: 'ERROR', reason: 'sweep stopped: ' + String(error).slice(0, 300) });
} finally {
  const summary = { as, pages: results.length, pass: results.filter(r => r.result === 'PASS').length,
                    fail: results.filter(r => r.result === 'FAIL').length, error: results.filter(r => r.result === 'ERROR').length,
                    skip: results.filter(r => r.result === 'SKIP').length, console_errors: results.filter(r => r.console).length,
                    reconnects };
  writeFileSync(join(out, `sweep-${as}.json`), JSON.stringify({ summary, results }, null, 1));
  console.log(JSON.stringify(summary));
  chrome.kill('SIGTERM'); await sleep(400); rmSync(profile, { recursive: true, force: true });
}
