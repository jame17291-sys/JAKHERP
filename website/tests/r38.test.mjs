// Website R38 (owner, 29 December 2026: "Fix both"): subtitles clear of the spoken words, and a large play button.
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { ROUTES, pageFile } from '../scripts/site-routes.mjs';

const dist = fileURLToPath(new URL('../dist/client/', import.meta.url));
const css = await readFile(new URL('../src/redesign.css', import.meta.url), 'utf8');
// Measured on every half second of the ten videos: nothing is drawn in the top 8.9% of the picture.
const FREE_STRIP = .089;

test('every video has one large play button in the page language, after the video and never in a video-free page', async () => {
  for (const route of ROUTES) {
    const html = await readFile(dist + pageFile(route), 'utf8');
    const frames = [...html.matchAll(/<div class="video-frame"><video\b[\s\S]*?<\/video>([\s\S]*?)<\/div>/g)];
    assert.equal(frames.length, html.split('<video').length - 1, route.path);
    assert.equal(html.split('class="video-play"').length - 1, frames.length, route.path);
    for (const [frame, button] of frames) {
      const title = frame.match(/aria-label="(?:Video|فيديو): ([^"]+)"/)[1];
      assert.ok(button.startsWith(`<button type="button" class="video-play" aria-label="${route.locale === 'ar' ? 'تشغيل الفيديو' : 'Play video'}: ${title}">`), `${route.path}: ${button.slice(0, 120)}`);
      assert.match(button, /<svg [^>]*aria-hidden="true"/, route.path);
    }
  }
});

test('the button leaves the browser controls free and hides without scripts', () => {
  assert.match(css, /\.video-play\{position:absolute;inset:0 0 76px;/);
  assert.match(css, /@media\(scripting:none\)\{\.video-play\{display:none\}\}/);
});

test('two subtitle lines fit the free strip above every video heading', () => {
  const lineHeight = Number(css.match(/\.video-figure video::cue\{font-size:14px;line-height:([\d.]+)\}/)[1]);
  assert.match(css, /@media\(max-width:900px\) and \(min-width:641px\),\(max-width:380px\)\{\.video-figure video::cue\{font-size:13px\}\}/);
  // Widths of the video: a computer and most phones, a tablet, and the narrowest phone (320 px).
  for (const [width, size] of [[290, 14], [240, 13], [232, 13]]) assert.ok(2 * size * lineHeight <= width * 16 / 9 * FREE_STRIP, `${width} px`);
});

test('the first subtitle files stay for cached pages and differ only in place', async () => {
  const second = (await readdir(`${dist}assets`)).filter(name => name.endsWith('-20261229-2.vtt'));
  assert.equal(second.length, 20);
  for (const name of second) {
    const [first, now] = await Promise.all([name.replace('-2.vtt', '.vtt'), name].map(file => readFile(`${dist}assets/${file}`, 'utf8')));
    assert.equal(now.replaceAll(' line:0\n', '\n'), first, name);
  }
});
