import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { ROUTES, pageFile, publicRouteManifest } from './site-routes.mjs';
import { loadPage } from './page-content.mjs';
import { jsonForHtml, pageHead, robotsTxt, sitemapXml } from './page-seo.mjs';

export function renderDocument(template, page, body) {
  if (typeof body !== 'string' || !body.trim() || !template.includes('<div id="root"></div>')) {
    throw new Error(`A real page renderer and one empty root are required: ${page.id}`);
  }
  let html = template.replace(/<html\b[^>]*>/i, `<html lang="${page.locale}" dir="${page.locale === 'ar' ? 'rtl' : 'ltr'}">`);
  // Retain Vite's hashed module/styles/preloads, charset, viewport and theme color.
  html = html.replace(/<title\b[^>]*>[\s\S]*?<\/title>/gi, '')
    .replace(/<meta\b(?=[^>]*(?:name=["'](?:description|robots|twitter:[^"']+)["']|property=["']og:[^"']+["']))[^>]*>/gi, '')
    .replace(/<link\b(?=[^>]*rel=["'](?:canonical|alternate)["'])[^>]*>/gi, '')
    .replace(/<script\b(?=[^>]*type=["']application\/ld\+json["'])[^>]*>[\s\S]*?<\/script>/gi, '');
  html = html.replace('</head>', () => `${pageHead(page)}</head>`);
  return html.replace('<div id="root"></div>', () => `<div id="root">${body}</div><script id="jakh-page-data" type="application/json">${jsonForHtml(page)}</script>`);
}

export async function prerenderAll({ template, outDir, renderPage }) {
  if (typeof renderPage !== 'function') {
    throw new Error('SSR entry must export renderPage(page); one homepage cannot stand in for distinct pages.');
  }
  for (const route of ROUTES) {
    const page = await loadPage(route);
    const html = renderDocument(template, page, await renderPage(page));
    const target = join(outDir, pageFile(route));
    await mkdir(join(target, '..'), { recursive: true });
    await writeFile(target, html);
  }
  // Compatibility entry required by the unchanged Sites scaffold. The production
  // Node server issues an actual308 for / and /index.html before reading it.
  await writeFile(join(outDir, 'index.html'), '<!doctype html><html lang="en"><head><meta charset="UTF-8"/><meta name="robots" content="noindex, follow"/><link rel="canonical" href="https://jakh.net/en/"/><meta http-equiv="refresh" content="0;url=/en/"/><title>JAKH ERP</title></head><body><a href="/en/">Continue to JAKH ERP</a></body></html>');
  await writeFile(join(outDir, 'site-routes.json'), `${JSON.stringify(publicRouteManifest(), null, 2)}\n`);
  await writeFile(join(outDir, 'sitemap.xml'), sitemapXml());
  await writeFile(join(outDir, 'robots.txt'), robotsTxt);
  return { canonicalPages: ROUTES.length, locales: ['en', 'ar'] };
}
