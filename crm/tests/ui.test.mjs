import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { addDays, centsToInput, html, inputToCents, money, raw, uaeInputToIso, isoToUaeInput } from '../public/ui.js';

test('templates escape everything that is not raw()', () => {
  const name = '<img src=x onerror=alert(1)> & "quotes"';
  assert.equal(String(html`<p title="${name}">${name}</p>`), '<p title="&lt;img src=x onerror=alert(1)&gt; &amp; &quot;quotes&quot;">&lt;img src=x onerror=alert(1)&gt; &amp; &quot;quotes&quot;</p>');
  assert.equal(String(html`${[html`<b>${'a<'}</b>`, raw('<i>ok</i>')]}`), '<b>a&lt;</b><i>ok</i>');
  assert.equal(String(html`${null}${undefined}${false}${0}`), '0');
});

test('money and UAE time round-trip', () => {
  assert.equal(inputToCents('1,250.5'), 125050);
  assert.ok(Number.isNaN(inputToCents('7.123')));
  assert.equal(centsToInput(700), '7');
  assert.equal(money(700), '$7');
  assert.match(money(123456, 'AED'), /^AED\s1,234\.56$/u);
  assert.equal(uaeInputToIso('2026-10-25T14:00'), '2026-10-25T10:00:00.000Z');
  assert.equal(isoToUaeInput('2026-10-25T10:00:00.000Z'), '2026-10-25T14:00');
  assert.equal(addDays('2026-12-31', 1), '2027-01-01');
});

test('the page has no inline script or style that the CSP would block', () => {
  for (const file of ['index.html', 'app.js', 'ui.js']) {
    const text = readFileSync(new URL(`../public/${file}`, import.meta.url), 'utf8');
    assert.doesNotMatch(text, /\son[a-z]+="/, `${file} has an inline event handler`);
    assert.doesNotMatch(text, /\sstyle="/, `${file} has an inline style attribute`);
  }
  assert.doesNotMatch(readFileSync(new URL('../public/index.html', import.meta.url), 'utf8'), /<script>(?!<\/script>)/);
});
