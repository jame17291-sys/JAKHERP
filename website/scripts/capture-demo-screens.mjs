#!/usr/bin/env node
// Sharp product screenshots from the live demo (website R15, owner request 15 November 2026:
// "the screenshots used in the website are very low quality, fix them").
//
// The in-app browser caps captures at 800 px, so final images come from a real Chrome window
// driven through the DevTools protocol (Node only, no packages):
//
//   1. node scripts/capture-demo-screens.mjs launch --profile <temporary folder outside Git>
//      Opens Chrome on the demo sign-in page. The OWNER signs in there; agents never type passwords.
//   2. node scripts/capture-demo-screens.mjs shot --name estimate-en --url /jakh/action-626/10 --out <folder>
//      Opens the page read-only at 1280x800 CSS pixels, device scale factor 2, and saves a PNG
//      (2560x1600). Options: --scroll "<css selector>" brings that element to the top of the
//      scrolling area; --scroll-y <px> scrolls the main content; --wait <ms> extra settle time;
//      --width/--height change the viewport.
//   3. node scripts/capture-demo-screens.mjs find --text "<visible text>"   (read-only inspection)
//      node scripts/capture-demo-screens.mjs click --text "<exact visible text>"
//      Only for the owner-approved interface switches (Arabic and back, View as and back).
//
// Never submit forms, save, approve, post or delete. Delete the temporary profile afterwards:
// it holds the owner's demo session cookie.
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const ORIGIN = 'https://demo.jakh.net';
const PORT = Number(process.env.JAKH_CDP_PORT || 9333);
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const args = process.argv.slice(2), command = args.shift();
const option = (name, fallback) => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : fallback; };
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function page() {
  const targets = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json();
  const target = targets.find(t => t.type === 'page' && t.url.startsWith(ORIGIN));
  if (!target) throw new Error(`No ${ORIGIN} tab in the capture window`);
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  let id = 0; const pending = new Map(), listeners = [];
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id && pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id); pending.delete(message.id);
      message.error ? reject(new Error(message.error.message)) : resolve(message.result);
    } else if (message.method) listeners.forEach(listener => listener(message));
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => { const n = ++id; pending.set(n, { resolve, reject }); socket.send(JSON.stringify({ id: n, method, params })); });
  const evaluate = async expression => (await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result.value;
  return { send, evaluate, listeners, close: () => socket.close() };
}

// Wait until the page is loaded and the ERP's web client has stopped loading for a moment.
async function settle(tab, extra) {
  const deadline = Date.now() + 30000; let quiet = 0;
  while (Date.now() < deadline && quiet < 4) {
    const busy = await tab.evaluate(`document.readyState !== 'complete' || !!document.querySelector('.o_loading_indicator, .o_blockUI, .o-main-components-container .o_loading')`).catch(() => true);
    quiet = busy ? 0 : quiet + 1; await sleep(400);
  }
  await sleep(extra);
}

if (command === 'launch') {
  const profile = option('profile');
  if (!profile) throw new Error('--profile <temporary folder> is required');
  mkdirSync(profile, { recursive: true });
  // Keep rendering while the window is behind other windows (an occluded ERP page stays blank).
  const chrome = spawn(CHROME, [`--user-data-dir=${profile}`, `--remote-debugging-port=${PORT}`, '--no-first-run', '--no-default-browser-check',
    '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding', '--disable-background-timer-throttling',
    '--window-size=1400,950', `${ORIGIN}/${option('start', 'web/login?lang=en_US')}`], { detached: true, stdio: 'ignore' });
  chrome.unref();
  console.log(`Chrome opened on ${ORIGIN}/web/login (DevTools port ${PORT}, profile ${profile}). The owner signs in there.`);
} else if (command === 'close') {
  // Closes the capture Chrome (the temporary profile keeps the session until it is deleted).
  const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json();
  const socket = new WebSocket(webSocketDebuggerUrl);
  await new Promise(resolve => { socket.onopen = resolve; });
  socket.send(JSON.stringify({ id: 1, method: 'Browser.close' }));
  await sleep(1500);
  console.log('Capture Chrome closed.');
} else if (command === 'status') {
  const tab = await page();
  console.log(JSON.stringify(await tab.evaluate(`({url: location.href, title: document.title, lang: document.documentElement.lang, dir: document.documentElement.dir, signedIn: !location.pathname.startsWith('/web/login')})`)));
  tab.close();
} else if (command === 'shot') {
  const name = option('name'), url = option('url'), out = option('out');
  if (!name || !url || !out) throw new Error('--name, --url and --out are required');
  const width = Number(option('width', 1280)), height = Number(option('height', 800));
  const tab = await page();
  await tab.send('Page.enable');
  await tab.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 2, mobile: false });
  // --url . keeps the current page (reached by an owner-approved button such as a dashboard tab).
  if (url !== '.') {
    const loaded = new Promise(resolve => tab.listeners.push(m => m.method === 'Page.loadEventFired' && resolve()));
    await tab.send('Page.navigate', { url: url.startsWith('http') ? url : ORIGIN + url });
    await Promise.race([loaded, sleep(20000)]);
  }
  await settle(tab, Number(option('wait', 2500)));
  const scroll = option('scroll'), scrollY = option('scroll-y');
  if (scroll) await tab.evaluate(`(() => { const el = document.querySelector(${JSON.stringify(scroll)}); if (el) el.scrollIntoView({block: 'start'}); return !!el; })()`);
  if (scrollY) await tab.evaluate(`(() => { const box = document.querySelector('.o_content') || document.scrollingElement; box.scrollTop = ${Number(scrollY)}; })()`);
  if (scroll || scrollY) await settle(tab, 1200);
  const shot = await tab.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
  mkdirSync(out, { recursive: true });
  const file = join(out, `${name}.png`);
  writeFileSync(file, Buffer.from(shot.data, 'base64'));
  const info = await tab.evaluate(`({url: location.href, title: document.title, dir: document.documentElement.dir})`);
  await tab.send('Emulation.clearDeviceMetricsOverride');
  console.log(JSON.stringify({ file, ...info }));
  tab.close();
} else if (command === 'srcset-check') {
  // Opens a separate tab on a (local) website page at device scale factor 1 and 2 and reports, for
  // every screenshot, the file the browser chose and how wide it is shown. The demo tab is untouched.
  const url = option('url'), width = Number(option('width', 1440));
  const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json();
  const browser = new WebSocket(webSocketDebuggerUrl);
  await new Promise(resolve => { browser.onopen = resolve; });
  let id = 0; const pending = new Map();
  browser.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  const call = (method, params = {}, sessionId) => new Promise(resolve => { const n = ++id; pending.set(n, resolve); browser.send(JSON.stringify({ id: n, method, params, ...(sessionId && { sessionId }) })); });
  const { result: { targetId } } = await call('Target.createTarget', { url: 'about:blank', background: true });
  const { result: { sessionId } } = await call('Target.attachToTarget', { targetId, flatten: true });
  for (const scale of [1, 2]) {
    await call('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: scale, mobile: width < 700 }, sessionId);
    await call('Network.setCacheDisabled', { cacheDisabled: true }, sessionId);
    await call('Page.navigate', { url }, sessionId);
    await sleep(3500);
    const expression = `(async () => { const imgs = [...document.querySelectorAll('img[srcset]')]; for (const img of imgs) { img.loading = 'eager'; img.scrollIntoView(); await new Promise(r => setTimeout(r, 150)); }
      await new Promise(r => setTimeout(r, 1500));
      return imgs.map(img => ({ file: img.currentSrc.split('/').pop(), natural: img.naturalWidth, shown: Math.round(img.getBoundingClientRect().width) })); })()`;
    const { result } = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, sessionId);
    console.log(JSON.stringify({ scale, width, images: result.result.value }));
  }
  await call('Target.closeTarget', { targetId });
  browser.close();
} else if (command === 'inspect') {
  // Read-only: the class, title and start of the markup of elements matching a CSS selector.
  const tab = await page();
  console.log(JSON.stringify(await tab.evaluate(`[...document.querySelectorAll(${JSON.stringify(option('selector'))})].slice(0, 12).map(el => ({cls: el.className, title: el.title || el.getAttribute('aria-label') || '', html: el.outerHTML.slice(0, 220)}))`)));
  tab.close();
} else if (command === 'find' || command === 'click') {
  const text = option('text');
  if (!text) throw new Error('--text is required');
  const tab = await page();
  const script = `(() => {
    const wanted = ${JSON.stringify(text)}, all = [...document.querySelectorAll('a, button, [role=menuitem], [role=button], .dropdown-item, span, div')];
    const label = el => (el.getAttribute('aria-label') || el.title || el.textContent || '').replace(/\\s+/g, ' ').trim();
    const matches = all.filter(el => ${command === 'click' ? 'label(el) === wanted' : 'label(el).includes(wanted) && label(el).length < 80'});
    const leaf = matches.filter(el => !matches.some(other => other !== el && el.contains(other)));
    ${command === 'click' ? "if (leaf.length !== 1) return {clicked: false, count: leaf.length}; leaf[0].click(); return {clicked: true};" : "return leaf.slice(0, 20).map(el => ({tag: el.tagName, cls: el.className, text: label(el)}));"}
  })()`;
  console.log(JSON.stringify(await tab.evaluate(script)));
  if (command === 'click') await settle(tab, 2500);
  tab.close();
} else if (command === 'fill' || command === 'press') {
  // Owner-approved edits only (15 November 2026: the two demo companies' names). `fill` replaces
  // the text of one input; `press` clicks one element by CSS selector (for example the Save button).
  const selector = option('selector');
  if (!selector) throw new Error('--selector is required');
  const tab = await page();
  const count = await tab.evaluate(`document.querySelectorAll(${JSON.stringify(selector)}).length`);
  if (count !== 1) throw new Error(`${selector} matched ${count} elements`);
  if (command === 'fill') {
    const value = option('value');
    if (!value) throw new Error('--value is required');
    await tab.evaluate(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); el.focus(); el.select(); })()`);
    await tab.send('Input.insertText', { text: value });
    await tab.evaluate(`document.querySelector(${JSON.stringify(selector)}).dispatchEvent(new Event('change', {bubbles: true}))`);
    console.log(JSON.stringify({ filled: selector, value: await tab.evaluate(`document.querySelector(${JSON.stringify(selector)}).value`) }));
  } else {
    await tab.evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
    await settle(tab, 2500);
    console.log(JSON.stringify({ pressed: selector }));
  }
  tab.close();
} else {
  console.log('Commands: launch --profile <dir> | status | shot --name --url --out | find --text | click --text | fill --selector --value | press --selector');
  process.exitCode = 2;
}
