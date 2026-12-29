import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import * as entry from '../.ssr/entry-server.js';
import { arabicFontPreloads, prerenderAll } from './prerender.mjs';
const template = await readFile(new URL('../dist/client/index.html', import.meta.url), 'utf8');
const outDir = fileURLToPath(new URL('../dist/client/', import.meta.url));
const result = await prerenderAll({ template, outDir, renderPage: entry.renderPage,
  arabicPreloads: await arabicFontPreloads(template, outDir) });
console.log(`Built ${result.canonicalPages} distinct English/Arabic canonical pages from the shared registry.`);
