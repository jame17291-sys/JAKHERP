// Website R41 (owner, 30 December 2026: "Fix it"): the phone header fits the screen in both languages, with Sign in still visible.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { ROUTES, pageFile } from '../scripts/site-routes.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const css = await readFile(new URL('../src/redesign.css', import.meta.url), 'utf8');

test('the demo button may take two lines on a phone and nothing else in the header is squeezed', () => {
  assert.match(css, /@media\(max-width:480px\)\{\.header-actions \.language-link,\.header-actions \.sign-in,\.header-actions \.mobile-toggle\{flex-shrink:0\}\.site-header \.header-demo\{white-space:normal;/);
  // Two lines of the 11 px label, the padding and the 1 px borders stay inside the button's 40 px height.
  const [, lineHeight, padding] = css.match(/\.site-header \.header-demo\{white-space:normal;text-align:center;line-height:([\d.]+);padding-block:(\d+)px\}/);
  assert.ok(2 * 11 * lineHeight + 2 * padding + 2 <= 40);
  assert.match(css, /@media\(max-width:350px\)\{\.site-header\{padding-inline:12px\}html\[dir=rtl\] \.header-actions \.sign-in\{width:min-content;white-space:normal;/);
});

test('Sign in and the demo button are in every header and never hidden on a phone', async () => {
  const phone = css.slice(css.indexOf('@media(max-width:1100px){'));
  assert.match(phone, /\.header-actions>\.sign-in\{display:inline-flex;/);
  assert.doesNotMatch(phone, /\.(?:sign-in|header-demo)\{display:none/);
  for (const route of ROUTES) {
    const actions = (await readFile(dist + pageFile(route), 'utf8')).match(/<div class="header-actions">[\s\S]*?<\/div>/)[0];
    assert.ok(actions.includes('class="sign-in" href="https://my.jakh.net/portal/"'), route.path);
    assert.ok(actions.includes('class="button header-demo"'), route.path);
  }
});
