import assert from 'node:assert/strict';
import test from 'node:test';
import { createMarketingDevMiddleware } from './dev-pages.mjs';

function fixture() {
  const calls = [];
  const vite = {
    async transformIndexHtml(url, template) { calls.push(['transform', url]);return template; },
    async ssrLoadModule(path) { calls.push(['ssr', path]);return { renderPage: page => `<main><h1>${page.title}</h1></main>` }; },
    ssrFixStacktrace(error) { calls.push(['error', error]); },
  };
  const response = { writeHead(status, headers) { this.status = status;this.headers = headers; }, end(body) { this.body = body; } };
  let next;
  return { vite, calls, response, middleware: createMarketingDevMiddleware(vite), next(error) { next = error ?? 'pass'; }, result: () => next };
}

test('dev canonical pages use the same page-specific SSR/hydration and locale metadata', async () => {
  const value = fixture();
  await value.middleware({ method: 'GET', url: '/ar/resources/boq-resource-based-estimating/' }, value.response, value.next);
  assert.equal(value.response.status, 200);
  assert.ok(value.response.body.includes('<html lang="ar" dir="rtl">'));
  const page = JSON.parse(value.response.body.match(/<script id="jakh-page-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
  assert.equal(page.id, 'ar.article.boq-resource-based-estimating');
  assert.equal(page.article.language, 'ar');
  assert.ok(value.response.body.includes('<h1>'+page.title+'</h1>'));
  assert.equal(value.result(), undefined);
});

test('dev leaves assets/HMR/API handling intact, redirects equivalents and returns unknown locale404', async () => {
  for (const url of ['/assets/app.js', '/@vite/client', '/src/main.jsx', '/api/enquiries']) {
    const value = fixture();await value.middleware({ method: 'GET', url }, value.response, value.next);
    assert.equal(value.result(), 'pass');assert.equal(value.calls.length, 0);
  }
  const redirect = fixture();await redirect.middleware({ method: 'HEAD', url: '/en/platform' }, redirect.response, redirect.next);
  assert.equal(redirect.response.status, 308);assert.equal(redirect.response.headers.Location, '/en/platform/');
  const missing = fixture();await missing.middleware({ method: 'GET', url: '/ar/missing/' }, missing.response, missing.next);
  assert.equal(missing.response.status, 404);assert.equal(missing.calls.length, 0);
});
