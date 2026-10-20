import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import * as entry from '../.ssr/entry-server.js';
import { prerenderAll } from './prerender.mjs';
const template = await readFile(new URL('../dist/client/index.html', import.meta.url), 'utf8');
const result = await prerenderAll({ template,
  outDir: fileURLToPath(new URL('../dist/client/', import.meta.url)), renderPage: entry.renderPage });
console.log(`Built ${result.canonicalPages} distinct English/Arabic canonical pages from the shared registry.`);
