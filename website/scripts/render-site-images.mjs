// Renders the site icon PNGs and the guides' 1200 x 630 social preview PNGs (website R21).
// Not part of `npm run build`: run it only when the icon or a guide cover changes, then commit the PNGs.
// Needs a local Playwright with Chromium (not a website dependency):
//   node scripts/render-site-images.mjs
// Inputs: public/assets/jakh-icon.svg and the guide covers named in src/guide-covers.js.
import { createRequire } from 'node:module';
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { guideCovers } from '../src/guide-covers.js';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const assets = fileURLToPath(new URL('../public/assets/', import.meta.url));
const dataUrl = async file => `data:image/svg+xml;base64,${(await readFile(assets + file)).toString('base64')}`;

const browser = await chromium.launch();
try {
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  async function render(html, width, height, out) {
    await page.setViewportSize({ width, height });
    await page.setContent(`<!doctype html><html><body style="margin:0">${html}</body></html>`);
    await page.waitForFunction(() => [...document.images].every(image => image.complete && image.naturalWidth > 0));
    await writeFile(assets + out, await page.screenshot({ type: 'png', omitBackground: false }));
    console.log(out);
  }
  const icon = await dataUrl('jakh-icon.svg');
  // 192 px keeps the rounded tile (browsers, Android, search results). The Apple touch icon is full-bleed
  // because iOS rounds the corners itself.
  await render(`<img src="${icon}" width="192" height="192" style="display:block">`, 192, 192, 'jakh-icon-192.png');
  await render(`<div style="width:180px;height:180px;background:#1c333e"><img src="${icon}" width="180" height="180" style="display:block"></div>`,
    180, 180, 'jakh-icon-180.png');
  // Each cover is 960 x 600 on a #f2f7f5 field; centre it at 630 px high on the same field.
  for (const [key, cover] of Object.entries(guideCovers)) {
    const slug = key.replace(/^article\./, '');
    await render(`<div style="width:1200px;height:630px;background:#f2f7f5;display:flex;justify-content:center">`
      + `<img src="${await dataUrl(cover.file)}" width="1008" height="630" style="display:block"></div>`, 1200, 630, `share-${slug}.png`);
  }
} finally {
  await browser.close();
}
