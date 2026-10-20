import { readFile } from 'node:fs/promises';
import { resolvePage, redirectFor, isMarketingNamespace } from './site-routes.mjs';
import { loadPage } from './page-content.mjs';
import { renderDocument } from './prerender.mjs';

// The dev preview follows the same real URL and SSR/hydration contract as a build.
// Vite's asset and HMR requests continue through its existing middleware.
export function createMarketingDevMiddleware(vite) {
  return async (req, res, next) => {
    if (!['GET', 'HEAD'].includes(req.method)) return next();
    const path = new URL(req.url, 'http://localhost').pathname;
    const redirect = redirectFor(path);
    if (redirect) {
      res.writeHead(308, { Location: redirect, 'Cache-Control': 'no-store' });res.end();return;
    }
    const route = resolvePage(path);
    if (!route) {
      if (!isMarketingNamespace(path)) return next();
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow' });
      res.end(req.method === 'HEAD' ? undefined : 'Page not found.');return;
    }
    try {
      const raw = await readFile(new URL('../index.html', import.meta.url), 'utf8');
      const template = await vite.transformIndexHtml(req.url, raw);
      const { renderPage } = await vite.ssrLoadModule('/src/entry-server.jsx');
      if (typeof renderPage !== 'function') throw new Error('SSR entry must export renderPage(page).');
      const page = await loadPage(route);
      const html = renderDocument(template, page, await renderPage(page));
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(req.method === 'HEAD' ? undefined : html);
    } catch (error) { vite.ssrFixStacktrace(error);next(error); }
  };
}
