import { lstat, readFile, readdir, realpath, rename, unlink, writeFile } from 'node:fs/promises';
import { isDeepStrictEqual } from 'node:util';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { publicRouteManifest } from '../website/scripts/site-routes.mjs';

export const MAX_ROUTE_BYTES = 110; // Fits the reviewed map_hash_bucket_size 128.
export const MAX_EXACT_ROUTES = 1024;
// R23: /api/chat is the website assistant (GET says whether it is on; POST answers a question).
// R39: /api/steps counts four visitor steps by name only.
export const PUBLIC_ENDPOINTS = Object.freeze(['/robots.txt', '/sitemap.xml', '/api/enquiries', '/api/chat', '/api/steps']);
export const PUBLIC_DOWNLOADS = Object.freeze([
  '/downloads/jakh-cost-report-en.html', '/downloads/jakh-cost-report-ar.html',
  '/downloads/jakh-cost-report-en.csv', '/downloads/jakh-cost-report-ar.csv',
  '/downloads/jakh-valuation-checklist-en.html', '/downloads/jakh-valuation-checklist-ar.html',
]);
// R22 (3 December 2026): the top-level paths the ERP serves. Each first path segment of the routes declared by
// the 166 modules the demo ERP installs (deploy/runtime-modules.json; jakh.net's own `/`, `/robots.txt` and the
// gateway-blocked `/jakh-intake` left out), plus every module's `/<module>/static/` files. These keep their 302
// to demo.jakh.net (old ERP links and e-mails); every other path now reaches the website, which serves only its
// public files and answers anything else with its "Page not found" page.
export const ERP_PATH_PREFIXES = Object.freeze([
  '.well-known', 'account', 'allocation', 'auth', 'auth-timeout', 'base_import', 'base_import_module', 'base_setup',
  'board', 'bus', 'calendar', 'dashboard', 'digest', 'discuss', 'doc', 'doc-bearer', 'enquiries', 'google_gmail', 'hr',
  'hr_attendance', 'hr_work_entry', 'html_editor', 'invoice', 'jakh', 'json', 'jsonrpc', 'kpi', 'lead', 'leave', 'logo',
  'logo.png', 'mail', 'mail_client_extension', 'mail_plugin', 'microsoft_outlook', 'my', 'odoo', 'payment', 'portal',
  'print', 'product', 'project_sharing', 'rate', 'report', 's', 'sale', 'sale_pdf_quote_builder', 'scoped_app',
  'scoped_app_icon_png', 'sms', 'spreadsheet', 'stock', 'survey', 'terms', 'web', 'web_editor', 'web_enterprise',
  'web_unsplash', 'website', 'websocket', 'xmlrpc',
]);
export const PUBLIC_ROOT_FILES = Object.freeze(['/favicon.ico']);
const defaultDist = fileURLToPath(new URL('../website/dist/client/', import.meta.url));
const publishedMap = fileURLToPath(new URL('./marketing-routes.conf', import.meta.url));
const defaultOutput = fileURLToPath(new URL('./marketing-routes.candidate.conf', import.meta.url));

export function checkRoute(path) {
  if (typeof path !== 'string' || !/^\/[A-Za-z0-9_./-]*$/.test(path)
      || path.includes('//') || path.split('/').some(part => part === '.' || part === '..')
      || Buffer.byteLength(path) > MAX_ROUTE_BYTES) {
    throw new Error('Unsafe or oversized public route');
  }
  return path;
}

async function ordinaryFile(path, root) {
  const info = await lstat(path);
  if (!info.isFile() || info.isSymbolicLink()) throw new Error('Expected an ordinary built public file');
  const actual = await realpath(path);
  if (actual !== root && !actual.startsWith(root + sep)) throw new Error('Public file escapes build root');
  return info;
}

export function renderMarketingMap(paths, namespaces) {
  const routes = [...new Set(paths.map(checkRoute))].sort();
  if (routes.length > MAX_EXACT_ROUTES) throw new Error('Too many exact public routes');
  if (!Array.isArray(namespaces) || namespaces.length !== 2
      || new Set(namespaces).size !== namespaces.length
      || namespaces.some(path => !/^\/[a-z]{2}\/$/.test(path))) {
    throw new Error('Expected two declared locale namespaces');
  }
  const locales = namespaces.map(path => path.slice(1, -1)).join('|');
  const erp = ERP_PATH_PREFIXES.map(prefix => prefix.replace(/[.]/g, '\\.')).join('|');
  return '# Generated from the matching page registry, built manifest and packaged public files.\n'
    + '# Exact public routes first; unknown locale/download paths go to Node for a genuine 404.\n'
    + routes.map(path => `"${path}" jakh_landing;`).join('\n') + '\n'
    + `~^/(?:${locales})(?:/|$) jakh_landing;\n`
    + '~^/downloads(?:/|$) jakh_landing;\n'
    // R22: regexes are tried in order, so the ERP's paths before the website's catch-all.
    + `~^/(?:${erp})(?:/|$) jakh_erp;\n`
    + '~^/[A-Za-z0-9_]+/static(?:/|$) jakh_erp;\n'
    + '~^/ jakh_landing;\n';
}

export async function buildMarketingRoutes({ dist = defaultDist } = {}) {
  const directory = resolve(dist);
  const info = await lstat(directory);
  if (!info.isDirectory() || info.isSymbolicLink()) throw new Error('Expected an ordinary built public directory');
  const root = await realpath(directory);
  const manifestPath = join(root, 'site-routes.json');
  const manifestInfo = await ordinaryFile(manifestPath, root);
  if (manifestInfo.size > 1024 * 1024) throw new Error('Built route manifest exceeds its bound');
  const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
  const expected = publicRouteManifest();
  if (!isDeepStrictEqual(manifest, expected)) throw new Error('Built route manifest differs from the shared page registry');

  const routes = [...PUBLIC_ENDPOINTS];
  for (const page of manifest.pages) {
    checkRoute(page.path);
    await ordinaryFile(join(root, page.file), root);
    routes.push(page.path);
  }
  for (const alias of manifest.redirects) {
    checkRoute(alias.from); checkRoute(alias.to);
    if (alias.status !== 308 || !manifest.pages.some(page => page.path === alias.to)) {
      throw new Error('Redirect does not select a canonical public page');
    }
    routes.push(alias.from);
  }
  for (const endpoint of ['/robots.txt', '/sitemap.xml']) await ordinaryFile(join(root, endpoint.slice(1)), root);
  for (const file of PUBLIC_ROOT_FILES) {
    await ordinaryFile(join(root, file.slice(1)), root);
    routes.push(checkRoute(file));
  }

  let staticFiles = 0;
  const downloadsFolder = join(root, 'downloads');
  const downloadsInfo = await lstat(downloadsFolder);
  if (!downloadsInfo.isDirectory() || downloadsInfo.isSymbolicLink()) throw new Error('Public downloads directory must be ordinary');
  const downloadNames = PUBLIC_DOWNLOADS.map(path => path.slice('/downloads/'.length));
  const allowedDownloadNames = new Set(downloadNames.flatMap(name => [name, `${name}.br`, `${name}.gz`]));
  for (const entry of await readdir(downloadsFolder)) {
    if (!allowedDownloadNames.has(entry)) throw new Error('Unexpected public download file');
    await ordinaryFile(join(downloadsFolder, entry), root);
  }
  for (const path of PUBLIC_DOWNLOADS) {
    await ordinaryFile(join(root, path.slice(1)), root);
    routes.push(checkRoute(path));
    staticFiles++;
  }
  async function collect(folder) {
    const info = await lstat(folder);
    if (!info.isDirectory() || info.isSymbolicLink()) throw new Error('Public asset directory must not be a symlink');
    for (const entry of await readdir(folder, { withFileTypes: true })) {
      const path = join(folder, entry.name);
      if (entry.isDirectory()) await collect(path);
      else {
        await ordinaryFile(path, root);
        if (/\.(?:br|gz)$/.test(entry.name)) continue;
        routes.push(checkRoute('/' + relative(root, path).split(sep).join('/')));
        if (++staticFiles > MAX_EXACT_ROUTES) throw new Error('Too many packaged public files');
      }
    }
  }
  for (const folder of ['assets', 'licenses']) await collect(join(root, folder));
  const configuration = renderMarketingMap(routes, manifest.marketingNamespaces);
  return {
    configuration,
    paths: [...new Set(routes)].sort(),
    pages: manifest.pages.length,
    redirects: manifest.redirects.length,
    staticFiles,
    namespacePatterns: 2,
    maxRouteBytes: Math.max(...routes.map(path => Buffer.byteLength(path))),
  };
}

export async function writeMarketingRoutes(options = {}) {
  const result = await buildMarketingRoutes(options);
  const output = resolve(options.output ?? defaultOutput);
  if (output === publishedMap) throw new Error('The published website R13 route map is a preserved reference; write a separate candidate map');
  const temporary = join(dirname(output), `.marketing-routes-${process.pid}-${Date.now()}.tmp`);
  try {
    await writeFile(temporary, result.configuration, { flag: 'wx', mode: 0o644 });
    await rename(temporary, output);
  } finally {
    await unlink(temporary).catch(error => { if (error.code !== 'ENOENT') throw error; });
  }
  return result;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv.length !== 2) throw new Error('This builder uses only the reviewed sibling website build and separate candidate output path');
  const result = await writeMarketingRoutes();
  console.log(`Prepared ${result.pages} pages, ${result.redirects} redirects, ${result.staticFiles} packaged files, two locale/download-404 rules, the ERP's paths and the website catch-all (${result.paths.length} exact routes).`);
}
