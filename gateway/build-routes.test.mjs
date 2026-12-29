import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtemp, mkdir, readFile, readdir, rm, symlink, unlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { publicRouteManifest } from '../website/scripts/site-routes.mjs';
import { buildMarketingRoutes, checkRoute, MAX_EXACT_ROUTES, MAX_ROUTE_BYTES, PUBLIC_DOWNLOADS, renderMarketingMap, writeMarketingRoutes } from './build-routes.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const manifest = publicRouteManifest();
async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'jakh-gateway-routes-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  await writeFile(join(root, 'site-routes.json'), JSON.stringify(manifest));
  for (const page of manifest.pages) {
    await mkdir(dirname(join(root, page.file)), { recursive: true });
    await writeFile(join(root, page.file), `<title>${page.id}</title>`);
  }
  for (const directory of ['assets/screenshots', 'licenses', 'downloads']) await mkdir(join(root, directory), { recursive: true });
  for (const file of ['robots.txt', 'sitemap.xml', 'favicon.ico', 'assets/index-currentHASH.js',
    'assets/index-oldHASH.js', 'assets/screenshots/project.webp', 'licenses/Font-OFL.txt',
    'assets/index-currentHASH.js.br', 'assets/index-currentHASH.js.gz']) {
    await writeFile(join(root, file), 'fixture');
  }
  for (const path of PUBLIC_DOWNLOADS) await writeFile(join(root, path.slice(1)), 'fixture download');
  return root;
}
function mapBackend(configuration, uri) {
  const path = uri.split('?')[0];
  const exact = [...configuration.matchAll(/^"([^"\n]+)" jakh_landing;$/gm)].map(match => match[1]);
  // Nginx map string keys compare case-insensitively and win; then regexes in order, the first match wins.
  if (exact.some(value => value.toLowerCase() === path.toLowerCase())) return 'jakh_landing';
  for (const [, expression, backend] of configuration.matchAll(/^~(.+) (jakh_landing|jakh_erp);$/gm)) {
    if (new RegExp(expression).test(path)) return backend;
  }
  return 'jakh_erp';   // nginx.conf's map default
}

test('every canonical page and declared alias in the current registry selects the website backend', async t => {
  const result = await buildMarketingRoutes({ dist: await fixture(t) });
  assert.equal(result.pages, manifest.pages.length); assert.equal(result.redirects, manifest.redirects.length);
  for (const page of manifest.pages) assert.equal(mapBackend(result.configuration, page.path), 'jakh_landing', page.path);
  for (const alias of manifest.redirects) assert.equal(mapBackend(result.configuration, alias.from), 'jakh_landing', alias.from);
  assert.equal(result.namespacePatterns, 2);
});

test('R22: the ERP paths and module files stay ERP; every other path reaches the website and its 404', async t => {
  const { configuration } = await buildMarketingRoutes({ dist: await fixture(t) });
  for (const path of ['/en/not-a-page/', '/ar/not-a-page/', '/en/web/login', '/ar/a/b/c', '/en/missing?x=1']) {
    assert.equal(mapBackend(configuration, path), 'jakh_landing', path);
  }
  for (const path of ['/jakh', '/jakh/demo', '/jakh/sale.order/23', '/web/login', '/web/login?redirect=/en/',
    '/web/assets/abc/web.assets_web.min.js', '/web/content/12', '/web/image/12',
    '/jakh_core/static/src/dashboard.js', '/jakh_designer/static/src/builders.js', '/mail/static/src/mail.js',
    '/websocket', '/websocket?version=20', '/mail/view', '/my/orders', '/my', '/portal', '/html_editor/test',
    '/bus', '/report/pdf/name/1', '/odoo/action-12', '/s/survey-code', '/survey/start/1', '/calendar/meeting/accept',
    '/.well-known/oauth-authorization-server', '/logo.png', '/payment/status', '/invoice/1', '/xmlrpc/2/common']) {
    assert.equal(mapBackend(configuration, path), 'jakh_erp', path);
  }
  // Not the ERP's: the website answers them (its 404 page for anything that is not a public file).
  for (const path of ['/longpolling/poll', '/api/other', '/api/enquiries/', '/en_US', '/ar_001', '/enough', '/english/',
    '/arabic/', '/arbitrary', '/unknown-public-page', '/download', '/download/file', '/downloads-extra',
    '/downloads_extra/file', '/humans.txt', '/apple-touch-icon.png', '/webx', '/jakhx', '/my-account', '/logo.pngx',
    '/static/x', '/a/b/static', '/site-routes.json']) {
    assert.equal(mapBackend(configuration, path), 'jakh_landing', path);
  }
  assert.ok(configuration.trimEnd().endsWith('~^/ jakh_landing;'), 'the website catch-all comes last');
});

test('only the six fixed downloads are exact routes and unknown downloads select the Node404 boundary', async t => {
  const root = await fixture(t);
  await writeFile(join(root, 'downloads/jakh-cost-report-en.csv.br'), 'fixture compressed');
  await writeFile(join(root, 'downloads/jakh-valuation-checklist-ar.html.gz'), 'fixture compressed');
  const result = await buildMarketingRoutes({ dist: root });
  assert.deepEqual(result.paths.filter(path => path.startsWith('/downloads/')).sort(), [...PUBLIC_DOWNLOADS].sort());
  for (const path of PUBLIC_DOWNLOADS) assert.equal(mapBackend(result.configuration, path), 'jakh_landing', path);
  assert.ok(result.configuration.includes('~^/downloads(?:/|$) jakh_landing;'));
  for (const path of ['/downloads', '/downloads/missing.html', '/downloads/nested/unknown.csv', '/downloads/jakh-cost-report-en.csv.br']) {
    assert.equal(mapBackend(result.configuration, path), 'jakh_landing', path);
    assert.ok(!result.paths.includes(path), 'Fallback is not an approved exact file route');
  }
});

test('all six ordinary downloads must exist and stray entries or unapproved sidecars are refused', async t => {
  const missing = await fixture(t);
  await unlink(join(missing, PUBLIC_DOWNLOADS[0].slice(1)));
  await assert.rejects(buildMarketingRoutes({ dist: missing }), { code: 'ENOENT' });
  for (const name of ['unapproved.html', 'unapproved.csv', 'nested', 'unapproved.html.gz', 'jakh-cost-report-en.csv.br.gz', '.secret']) {
    const root = await fixture(t);
    if (name === 'nested') await mkdir(join(root, 'downloads', name));
    else await writeFile(join(root, 'downloads', name), 'must not expand the allowlist');
    await assert.rejects(buildMarketingRoutes({ dist: root }), /Unexpected public download file/);
  }
  for (const name of ['jakh-cost-report-en.html', 'jakh-cost-report-en.html.br']) {
    const root = await fixture(t);const path = join(root, 'downloads', name);
    await unlink(path).catch(error => { if (error.code !== 'ENOENT') throw error; });
    await symlink(join(root, 'robots.txt'), path);
    await assert.rejects(buildMarketingRoutes({ dist: root }), /ordinary built public file/);
  }
  const linked = await fixture(t);
  await rm(join(linked, 'downloads'), { recursive: true });
  await symlink(join(linked, 'assets'), join(linked, 'downloads'));
  await assert.rejects(buildMarketingRoutes({ dist: linked }), /downloads directory must be ordinary/);
});

test('only packaged assets, nested screenshots, licenses and explicitSEO/API select website', async t => {
  const root = await fixture(t); const result = await buildMarketingRoutes({ dist: root });
  for (const path of ['/assets/index-currentHASH.js', '/assets/index-oldHASH.js', '/assets/screenshots/project.webp',
    '/licenses/Font-OFL.txt', '/robots.txt', '/sitemap.xml', '/favicon.ico', '/api/enquiries', '/api/chat', '/api/steps']) {
    assert.equal(mapBackend(result.configuration, path), 'jakh_landing', path);
    assert.ok(result.paths.includes(path), path);
  }
  // R22: missing or private files also reach the website now, which answers them with its 404 page
  // (website/server: only pages, downloads, the root files and /assets/, /licenses/ are served).
  for (const path of ['/assets/missing.js', '/licenses/missing.txt', '/site-routes.json', '/assets/index-currentHASH.js.br']) {
    assert.ok(!result.paths.includes(path), path);
  }
  await unlink(join(root, 'assets/index-oldHASH.js'));
  assert.ok(!(await buildMarketingRoutes({ dist: root })).paths.includes('/assets/index-oldHASH.js'));
});

test('stale or broadened built manifest fails before replacing existing gateway mapping', async t => {
  const root = await fixture(t); const output = join(root, 'keep.conf'); await writeFile(output, 'existing');
  const altered = structuredClone(manifest); altered.pages.pop();
  await writeFile(join(root, 'site-routes.json'), JSON.stringify(altered));
  await assert.rejects(writeMarketingRoutes({ dist: root, output }), /differs from the shared page registry/);
  assert.equal(await readFile(output, 'utf8'), 'existing');
});

test('every actual canonicalHTML and SEO file must exist', async t => {
  const root = await fixture(t);
  await unlink(join(root, manifest.pages.at(-1).file));
  await assert.rejects(buildMarketingRoutes({ dist: root }), { code: 'ENOENT' });
  await writeFile(join(root, manifest.pages.at(-1).file), 'restored');
  await unlink(join(root, 'sitemap.xml'));
  await assert.rejects(buildMarketingRoutes({ dist: root }), { code: 'ENOENT' });
});

test('symlink public files and asset directories cannot expand the allowlist', async t => {
  const root = await fixture(t); const target = join(root, 'assets/linked.js');
  await symlink(join(root, 'robots.txt'), target);
  await assert.rejects(buildMarketingRoutes({ dist: root }), /ordinary built public file/);
  await unlink(target); await symlink(join(root, 'licenses'), join(root, 'assets/linked-dir'));
  await assert.rejects(buildMarketingRoutes({ dist: root }), /ordinary built public file/);
});

test('canonical page parents cannot link outside the selected built directory', async t => {
  const root = await fixture(t); const other = await fixture(t);
  await rm(join(root, 'ar'), { recursive: true }); await symlink(join(other, 'ar'), join(root, 'ar'));
  await assert.rejects(buildMarketingRoutes({ dist: root }), /escapes build root/);
});

test('unsafe nginx syntax, traversal, oversized keys and namespace injection fail', () => {
  for (const path of ['/assets/a"; default public;', '/en/\n', '/assets/../secret', '/assets/./x',
    '/assets//x', '/assets/a?x=1', '/assets/%2e%2e', '/assets/مرحبا.js', '/' + 'a'.repeat(MAX_ROUTE_BYTES)]) {
    assert.throws(() => checkRoute(path), /Unsafe or oversized/);
  }
  assert.equal(checkRoute('/' + 'a'.repeat(MAX_ROUTE_BYTES - 1)).length, MAX_ROUTE_BYTES);
  assert.throws(() => renderMarketingMap(['/'], ['/en/', '/en/']), /locale namespaces/);
  assert.throws(() => renderMarketingMap(['/'], ['/en/', '/.*; /']), /locale namespaces/);
  assert.throws(() => renderMarketingMap(Array.from({ length: MAX_EXACT_ROUTES + 1 }, (_, i) => `/assets/${i}.js`), manifest.marketingNamespaces), /Too many exact/);
});

test('validated map output is deterministic and leaves no temporary output', async t => {
  const root = await fixture(t); const output = join(root, 'marketing.conf');
  const first = await writeMarketingRoutes({ dist: root, output });
  const second = await writeMarketingRoutes({ dist: root, output });
  assert.equal(first.configuration, second.configuration);
  assert.equal(await readFile(output, 'utf8'), first.configuration);
  assert.equal((await readdir(root)).some(name => name.startsWith('.marketing-routes-')), false);
});

// Customer systems' entries are generated between these markers by deploy/release/gateway_config.py
// (tests/test_gateway_config.py checks them), and JAKH CRM's entry is placed between its own by
// deploy/release/crm_release.py (tests/test_crm_release.py); jakh.net's own configuration is the rest.
const REGIONS = [
  ['    # ---- customer systems (generated by deploy/release/gateway_config.py from deploy/tenants; do not edit)\n',
    '    # ---- end of customer systems\n'],
  ['    # ---- JAKH CRM at ops.jakh.net', '    # ---- end of JAKH CRM\n'],
];
function withoutRegions(text) {
  for (const [begin, end] of REGIONS) {
    const start = text.indexOf(begin);
    if (start < 0) continue;
    const stop = text.indexOf(end, start);
    assert.ok(stop > start, 'the region has its end marker');
    text = text.slice(0, start) + text.slice(stop + end.length);
  }
  return text;
}

// jakh.net serves the website only: its ERP paths redirect to demo.jakh.net (deploy/release/gateway_config.py
// WEBSITE_ONLY, installed by tenant.py website-only) where r6 served them (R6_ERP_PATHS).
const R6_ERP_PATHS = "        location = /websocket {\n            proxy_read_timeout 3600s;\n            proxy_pass http://jakh_erp_websocket;\n        }\n        location / {\n            proxy_pass http://$jakh_backend;\n        }\n    }\n";
const WEBSITE_ONLY = "        # jakh.net is the website: every path the website does not serve (the ERP's sign-in,\n        # /odoo, /websocket) goes to the demo ERP's own address with the same path and query.\n        location / {\n            if ($jakh_backend = jakh_erp) {\n                return 302 https://demo.jakh.net$request_uri;\n            }\n            proxy_pass http://$jakh_backend;\n        }\n    }\n";

test('jakh.net serves the website only and sends every other path to demo.jakh.net', async () => {
  const text = withoutRegions(await readFile(join(here, 'nginx.conf'), 'utf8'));
  assert.equal(text.split(WEBSITE_ONLY).length, 2, 'the redirect is there once');
  assert.ok(!text.includes(R6_ERP_PATHS));
  assert.ok(WEBSITE_ONLY.includes('return 302 https://demo.jakh.net$request_uri;'));
});

test('the reviewed main nginx config and its native security/cache/proxy boundaries are unchanged', async () => {
  // r6's file: the regions left out and jakh.net's ERP paths as r6 served them.
  const text = withoutRegions(await readFile(join(here, 'nginx.conf'), 'utf8')).replace(WEBSITE_ONLY, R6_ERP_PATHS);
  // r6 hardening (deploy/release/release.py gateway): HSTS, Secure/SameSite cookies, no database manager,
  // /websocket to the evented port with the single-process port as backup.
  assert.equal(createHash('sha256').update(text).digest('hex'), '66abeb248c9a012678dcd44558aa79d5bce4dda30732dd5a60fededb47508c53');
  for (const directive of ['add_header Strict-Transport-Security "max-age=31536000" always;',
    'proxy_cookie_flags ~ secure samesite=lax;', 'location ^~ /web/database/ {', 'server app:8072 resolve;',
    'server app:8069 resolve backup;', 'proxy_pass http://jakh_erp_websocket;']) {
    assert.ok(text.includes(directive), directive);
  }
  // HSTS also on the one location that declares its own headers (nginx does not inherit them there).
  const enquiries = text.slice(text.indexOf('location = /api/enquiries {'), text.indexOf('location ^~ /jakh-intake/ {'));
  assert.ok(enquiries.includes('Strict-Transport-Security'));
  for (const directive of ['default jakh_erp;', 'include /etc/nginx/marketing-routes.conf;', 'proxy_cache off;',
    "~^jakh_erp: 'no-store';", "location = /api/enquiries {", 'client_max_body_size 8k;',
    "add_header Cache-Control 'no-store' always;", 'location = /websocket {', 'proxy_read_timeout 3600s;',
    'listen 8081;', 'allow 172.30.42.20;', 'deny all;', 'location = /jakh-intake/enquiry {',
    'location ^~ /jakh-intake/ {', 'proxy_set_header Host jakh.net;',
    'proxy_set_header X-Forwarded-For $remote_addr;', "proxy_set_header CF-Connecting-IP '';", 'return 444;']) {
    assert.ok(text.includes(directive), directive);
  }
});

test('both Compose healthchecks target canonical English200 instead of the redirecting root', async () => {
  const text = await readFile(join(here, 'compose.reference.yaml'), 'utf8');
  assert.ok(text.includes("get('http://127.0.0.1:4173/en/'"));
  assert.ok(text.includes("'http://127.0.0.1:8080/en/'"));
  assert.ok(text.includes('r.statusCode===200?0:1'));
  assert.ok(text.includes("TRUST_PROXY_IP: 172.30.42.10"));
  assert.ok(text.includes('ipv4_address: 172.30.42.20'));
  assert.ok(text.includes('name: deploy_private'));
});

test('nginx -t uses only an already-local pinned gateway image, otherwise reports unavailable', async t => {
  const image = 'sha256:970364228b1e4f932abc22d321932816782cca8a20b85a77552a7cfe9acfb3b5';
  const inspected = spawnSync('docker', ['image', 'inspect', '--format', '{{.Id}}', image], { encoding: 'utf8', timeout: 5000 });
  if (inspected.error || inspected.status !== 0) return t.skip('Local Docker/pinned gateway image unavailable; nginx runtime validation not claimed');
  assert.equal(inspected.stdout.trim(), image);
  const root = await fixture(t); const result = await buildMarketingRoutes({ dist: root });
  const map = join(root, 'nginx-map.conf'); await writeFile(map, result.configuration, { mode: 0o644 });
  const checked = spawnSync('docker', ['run', '--rm', '--pull=never', '--network', 'none', '--read-only',
    '--user', '101:101', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true', '--tmpfs', '/tmp:rw,mode=1777',
    '--mount', `type=bind,src=${join(here, 'nginx.conf')},dst=/etc/nginx/nginx.conf,readonly`,
    '--mount', `type=bind,src=${map},dst=/etc/nginx/marketing-routes.conf,readonly`,
    '--entrypoint', 'nginx', image, '-t'], { encoding: 'utf8', timeout: 10000 });
  assert.equal(checked.status, 0, checked.stderr || checked.error?.message);
});

test('the preserved published map cannot be overwritten by the candidate generator', async t => {
  const output = join(here, 'marketing-routes.conf');
  const before = await readFile(output);
  await assert.rejects(writeMarketingRoutes({ dist: await fixture(t), output }), /preserved reference/);
  assert.deepEqual(await readFile(output), before);
});
