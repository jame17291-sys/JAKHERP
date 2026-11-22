import assert from 'node:assert/strict';
import { readdir, readFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { CLOUDFLARE_ANALYTICS, createLandingServer, DOWNLOAD_POLICY, PAGE_POLICY } from '../server/index.mjs';

// Inspection of 24 October 2026: the website had no content security policy and no framing
// protection, and sent nosniff and the referrer policy twice (once here, once by the gateway).
const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));

async function files(folder, extension) {
  const found = [];
  for (const entry of await readdir(folder, { withFileTypes: true })) {
    const path = join(folder, entry.name);
    if (entry.isDirectory()) found.push(...await files(path, extension));
    else if (entry.name.endsWith(extension)) found.push(path);
  }
  return found;
}

function ownFile(value) {
  return value.startsWith('/') && !value.startsWith('//');
}

test('every built page needs nothing the page policy refuses', async () => {
  const pages = (await files(dist, '.html')).filter(path => !relative(dist, path).startsWith('downloads/'));
  assert.ok(pages.length >= 66, `${pages.length} pages`);
  for (const path of pages) {
    const html = await readFile(path, 'utf8');
    const name = relative(dist, path);
    assert.doesNotMatch(html, /<style[\s>]/i, `${name}: a style element`);
    assert.doesNotMatch(html, /<[a-z][^>]*\sstyle=/i, `${name}: a style attribute`);
    assert.doesNotMatch(html, /<[a-z][^>]*\son[a-z]+=/i, `${name}: an event handler attribute`);
    assert.doesNotMatch(html, /javascript:/i, `${name}: a javascript: link`);
    assert.doesNotMatch(html, /<(?:iframe|object|embed|base)[\s>]/i, `${name}: a frame, plugin or base element`);
    for (const [script, attributes, body] of html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/gi)) {
      const source = attributes.match(/\ssrc="([^"]*)"/);
      if (source) assert.ok(ownFile(source[1]), `${name}: ${script.slice(0, 80)}`);
      else assert.match(attributes, /\stype="application\/(?:ld\+)?json"/, `${name}: an inline script ${body.slice(0, 40)}`);
    }
    // A srcset lists "file width" pairs (website R15 screenshots); every file must be our own.
    const ownSet = value => value.split(',').every(item => ownFile(item.trim().split(/\s+/)[0]));
    for (const [tag, attributes] of html.matchAll(/<(?:img|source|video|audio|track|input)([^>]*)>/gi)) {
      for (const [, value] of attributes.matchAll(/\s(?:src|srcset|poster)="([^"]*)"/gi)) {
        assert.ok(ownSet(value), `${name}: ${tag.slice(0, 80)}`);
      }
    }
    for (const [tag, attributes] of html.matchAll(/<link([^>]*)>/gi)) {
      const rel = (attributes.match(/\srel="([^"]*)"/) || [])[1];
      if (['canonical', 'alternate'].includes(rel)) continue;   // addresses, not loaded by the page
      // React preloads an eager srcset image with imagesrcset and no href.
      const href = attributes.match(/\shref="([^"]*)"/), imageSet = attributes.match(/\simagesrcset="([^"]*)"/i);
      assert.ok(href ? ownFile(href[1]) : rel === 'preload' && imageSet && ownSet(imageSet[1]), `${name}: ${tag.slice(0, 80)}`);
    }
    for (const [form, attributes] of html.matchAll(/<form([^>]*)>/gi)) {
      const action = attributes.match(/\saction="([^"]*)"/);
      assert.ok(!action || ownFile(action[1]), `${name}: ${form}`);
    }
  }
  for (const path of await files(join(dist, 'assets'), '.css')) {
    for (const [, url] of (await readFile(path, 'utf8')).matchAll(/url\(\s*["']?([^"')]+)/g)) {
      assert.ok(ownFile(url) || !/^[a-z]+:/i.test(url), `${relative(dist, path)}: url(${url})`);
    }
    assert.doesNotMatch(await readFile(path, 'utf8'), /@import/, `${relative(dist, path)}: @import`);
  }
});

test('the HTML downloads run no script and load nothing else', async () => {
  const downloads = await files(join(dist, 'downloads'), '.html');
  assert.equal(downloads.length, 4);
  for (const path of downloads) {
    const html = await readFile(path, 'utf8');
    assert.doesNotMatch(html, /<script|<link|<img|<iframe|<form|url\(|@import|\son[a-z]+=|javascript:/i, relative(dist, path));
  }
});

test('pages, assets, downloads and the 404 carry the policy and framing headers; nosniff and the referrer policy are left to the gateway', async t => {
  const server = createLandingServer({ env: {}, distDir: dist });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  const base = `http://127.0.0.1:${server.address().port}`;
  const css = relative(dist, (await files(join(dist, 'assets'), '.css'))[0]);
  for (const [path, status, policy] of [['/en/', 200, PAGE_POLICY], ['/ar/contact/', 200, PAGE_POLICY], [`/${css}`, 200, PAGE_POLICY],
    ['/downloads/jakh-cost-report-en.html', 200, DOWNLOAD_POLICY], ['/downloads/jakh-cost-report-ar.csv', 200, DOWNLOAD_POLICY],
    ['/en/missing/', 404, PAGE_POLICY]]) {
    const response = await fetch(base + path);
    assert.equal(response.status, status, path);
    assert.equal(response.headers.get('content-security-policy'), policy, path);
    assert.equal(response.headers.get('x-frame-options'), 'DENY', path);
    assert.equal(response.headers.get('permissions-policy'), 'camera=(), microphone=(), geolocation=(), payment=(), usb=()', path);
    assert.equal(response.headers.get('cross-origin-opener-policy'), 'same-origin', path);
    assert.equal(response.headers.get('x-content-type-options'), null, `${path}: the gateway adds it`);
    assert.equal(response.headers.get('referrer-policy'), null, `${path}: the gateway adds it`);
    await response.arrayBuffer();
  }
  assert.match(PAGE_POLICY, /frame-ancestors 'none'/);
  assert.match(DOWNLOAD_POLICY, /default-src 'none'/);
  assert.doesNotMatch(PAGE_POLICY, /unsafe|\*/, 'no inline script or style, no wildcard');
  assert.doesNotMatch(DOWNLOAD_POLICY, /\*/, 'no wildcard');
});

function directives(policy) {
  return Object.fromEntries(policy.split(';').map(part => part.trim().split(/\s+/)).map(([name, ...values]) => [name, values]));
}

test("Cloudflare Web Analytics' beacon is the only script from elsewhere, and it may report", () => {
  // 24 October 2026: R10 blocked the beacon Cloudflare adds to HTML on its way to a browser
  // (static.cloudflareinsights.com), which stopped the visitor statistics.
  const page = directives(PAGE_POLICY), download = directives(DOWNLOAD_POLICY);
  assert.deepEqual(page['script-src'], ["'self'", CLOUDFLARE_ANALYTICS.script]);
  assert.deepEqual(download['script-src'], [CLOUDFLARE_ANALYTICS.script]);
  for (const policy of [page, download]) {
    assert.deepEqual(policy['connect-src'], ["'self'", CLOUDFLARE_ANALYTICS.report], "/cdn-cgi/rum is 'self'");
    const elsewhere = Object.values(policy).flat().filter(value => /^https?:/.test(value));
    assert.deepEqual([...new Set(elsewhere)].sort(), [CLOUDFLARE_ANALYTICS.report, CLOUDFLARE_ANALYTICS.script].sort());
  }
  assert.equal(CLOUDFLARE_ANALYTICS.script, 'https://static.cloudflareinsights.com');
  assert.equal(CLOUDFLARE_ANALYTICS.report, 'https://cloudflareinsights.com');
});
