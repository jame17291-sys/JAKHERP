import assert from 'node:assert/strict';
import { mkdir, mkdtemp, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { request } from 'node:http';
import { test } from 'node:test';
import { brotliCompressSync, brotliDecompressSync, gzipSync, gunzipSync } from 'node:zlib';
import { createLandingServer } from './index.mjs';
import { publicRouteManifest } from '../scripts/site-routes.mjs';

const html = '<html lang="en"><h1>JAKH construction ERP</h1></html>'.repeat(20);
async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'jakh-static-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  await mkdir(join(root, 'assets'));
  await mkdir(join(root, 'en'));
  await writeFile(join(root, 'site-routes.json'), JSON.stringify(publicRouteManifest()));
  await writeFile(join(root, 'en/index.html'), html);
  await writeFile(join(root, 'en/index.html.br'), brotliCompressSync(html));
  await writeFile(join(root, 'en/index.html.gz'), gzipSync(html));
  await writeFile(join(root, 'assets/font-Abcd1234.woff2'), 'font');
  const server = createLandingServer({ env: {}, distDir: root });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  return { root, port: server.address().port };
}
function get(port, path = '/en/', headers = {}, method = 'GET') {
  return new Promise((resolve, reject) => {
    const req = request({ host: '127.0.0.1', port, path, headers, method }, res => {
      const chunks = [];
      res.on('data', chunk => chunks.push(chunk));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks) }));
    });
    req.on('error', reject); req.end();
  });
}

test('build-time Brotli/gzip negotiate quality, preserve MIME and HEAD byte lengths', async t => {
  const { port } = await fixture(t);
  for (const [accept, encoding, decode] of [
    ['br, gzip', 'br', brotliDecompressSync],
    ['br;q=0, gzip', 'gzip', gunzipSync],
    ['gzip;q=0.4, br;q=0.8, identity;q=0', 'br', brotliDecompressSync],
    ['gzip;q=1, br;q=0.5', 'gzip', gunzipSync],
  ]) {
    const response = await get(port, '/en/', { 'Accept-Encoding': accept });
    assert.equal(response.status, 200);
    assert.equal(response.headers['content-encoding'], encoding);
    assert.equal(response.headers.vary, 'Accept-Encoding');
    assert.match(response.headers['content-type'], /^text\/html/);
    assert.equal(Number(response.headers['content-length']), response.body.length);
    assert.equal(decode(response.body).toString(), html);
    const head = await get(port, '/en/', { 'Accept-Encoding': accept }, 'HEAD');
    assert.equal(head.headers['content-length'], response.headers['content-length']);
    assert.equal(head.headers['content-encoding'], encoding);
    assert.equal(head.body.length, 0);
  }
  for (const headers of [{}, { 'Accept-Encoding': 'br;q=0, gzip;q=0' }]) {
    const response = await get(port, '/en/', headers);
    assert.equal(response.headers['content-encoding'], undefined);
    assert.equal(response.body.toString(), html);
  }
  assert.equal((await get(port, '/en/', { 'Accept-Encoding': '*;q=0' })).status, 406);
});

test('conditional requests avoid transfer and hashed fonts cache immutably', async t => {
  const { port } = await fixture(t);
  const initial = await get(port, '/en/', { 'Accept-Encoding': 'br' });
  assert.equal(initial.headers['cache-control'], 'public, max-age=0, s-maxage=300, must-revalidate');
  const cached = await get(port, '/en/', { 'Accept-Encoding': 'br', 'If-None-Match': initial.headers.etag });
  assert.equal(cached.status, 304);
  assert.equal(cached.body.length, 0);
  assert.equal(cached.headers['content-length'], undefined);
  assert.equal(cached.headers.vary, 'Accept-Encoding');
  assert.equal(cached.headers['cache-control'], initial.headers['cache-control']);
  assert.equal((await get(port, '/en/', { 'Accept-Encoding': 'gzip', 'If-None-Match': initial.headers.etag })).status, 200);
  const font = await get(port, '/assets/font-Abcd1234.woff2');
  assert.equal(font.headers['cache-control'], 'public, max-age=31536000, immutable');
});

test('sidecars cannot escape static root or leak server/secret paths', async t => {
  const { port, root } = await fixture(t);
  await rm(join(root, 'en/index.html.br'));
  await symlink(new URL('./index.mjs', import.meta.url), join(root, 'en/index.html.br'));
  const response = await get(port, '/en/', { 'Accept-Encoding': 'br, gzip' });
  assert.equal(response.headers['content-encoding'], 'gzip');
  for (const path of ['/.env', '/server/index.mjs', '/index.html.gz', '/missing.html']) {
    const response = await get(port, path, { 'Accept-Encoding': 'br, gzip' });
    assert.equal(response.status, 404);
    assert.equal(response.headers['content-encoding'], undefined);
    assert.ok(!response.body.toString().includes('createLandingServer'));
  }
});
