// Renders public/favicon.ico from public/assets/jakh-icon.svg (website R22): 16, 32 and 48 px PNG images in one
// ICO file, for browsers, feed readers and crawlers that ask for /favicon.ico instead of the declared icons.
// Not part of `npm run build`: run it only when the icon changes, then commit the file.
// Needs a local Playwright with Chromium (not a website dependency):
//   node scripts/render-favicon.mjs
import { createRequire } from 'node:module';
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const pub = fileURLToPath(new URL('../public/', import.meta.url));
const icon = `data:image/svg+xml;base64,${(await readFile(pub + 'assets/jakh-icon.svg')).toString('base64')}`;
const SIZES = [16, 32, 48];

/** An ICO file whose images are PNG data (supported by every current browser and by Windows since Vista). */
export function icoFromPngs(images) {
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); header.writeUInt16LE(1, 2); header.writeUInt16LE(images.length, 4);
  let offset = 6 + 16 * images.length;
  const entries = images.map(({ size, png }) => {
    const entry = Buffer.alloc(16);
    entry.writeUInt8(size >= 256 ? 0 : size, 0); entry.writeUInt8(size >= 256 ? 0 : size, 1);
    entry.writeUInt16LE(1, 4); entry.writeUInt16LE(32, 6);
    entry.writeUInt32LE(png.length, 8); entry.writeUInt32LE(offset, 12);
    offset += png.length;
    return entry;
  });
  return Buffer.concat([header, ...entries, ...images.map(image => image.png)]);
}

const browser = await chromium.launch();
try {
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  const images = [];
  for (const size of SIZES) {
    await page.setViewportSize({ width: size, height: size });
    await page.setContent(`<!doctype html><html><body style="margin:0;background:transparent"><img src="${icon}" width="${size}" height="${size}" style="display:block"></body></html>`);
    await page.waitForFunction(() => [...document.images].every(image => image.complete && image.naturalWidth > 0));
    images.push({ size, png: await page.screenshot({ type: 'png', omitBackground: true }) });
  }
  await writeFile(pub + 'favicon.ico', icoFromPngs(images));
  console.log('favicon.ico', SIZES.join(', '));
} finally {
  await browser.close();
}
