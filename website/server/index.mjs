import { createReadStream, readFileSync } from 'node:fs';
import { realpath, stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { dirname, extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createEnquiryMiddleware, permittedOrigin } from './enquiries.mjs';
import { createChatMiddleware } from './chat.mjs';

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.ico': 'image/x-icon', '.txt': 'text/plain; charset=utf-8',
  '.mp4': 'video/mp4', '.vtt': 'text/vtt; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8', '.woff2': 'font/woff2', '.csv': 'text/csv; charset=utf-8',
};
// Vite's generated JS/CSS bundles use an eight-character content hash. Public
// images keep stable names, so they must not inherit an immutable asset policy.
const FINGERPRINTED_BUNDLE = /^\/assets\/[^/]+-[A-Za-z0-9_-]{8}\.(?:js|css|woff2)$/;
// Product screenshots, videos and subtitles carry their date (product-portfolio-20261115-1280.webp) and are never overwritten.
const DATED_MEDIA = /^\/assets\/[a-z0-9-]+-20\d{6}(?:-\d+)?\.(?:webp|mp4|vtt)$/;
// Browsers fetch a video in parts, and Safari plays one only from a server that answers byte ranges (R37).
const RANGED = /\.mp4$/;
function byteRange(header, size) {
  const match = /^bytes=(\d*)-(\d*)$/.exec((header || '').trim());
  if (!match || !match[1] && !match[2]) return null; // Absent, several parts or another unit: answer the whole file.
  const start = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]));
  const end = match[1] && match[2] ? Math.min(Number(match[2]), size - 1) : size - 1;
  if (match[1] && match[2] && Number(match[2]) < start) return null;
  return start < size && !(match[1] === '' && Number(match[2]) === 0) ? { start, end } : 'unsatisfiable';
}
const COMPRESSIBLE = /\.(?:html|js|css|json|svg|txt|xml|csv)$/;
// These public examples are downloads, not canonical pages or an HTML directory.
const PUBLIC_DOWNLOADS = new Set([
  '/downloads/jakh-cost-report-en.html', '/downloads/jakh-cost-report-ar.html',
  '/downloads/jakh-cost-report-en.csv', '/downloads/jakh-cost-report-ar.csv',
  '/downloads/jakh-valuation-checklist-en.html', '/downloads/jakh-valuation-checklist-ar.html',
]);
// R22: jakh.net sends every path that is not the ERP's to this server, so only public files are
// served: pages, downloads, these root files and what is under /assets/ and /licenses/. Anything
// else in the build (the route manifest, 404.html itself) answers the 404 page.
const PUBLIC_ROOT_FILES = new Set(['/robots.txt', '/sitemap.xml', '/favicon.ico']);
const PUBLIC_FOLDER = /^\/(?:assets|licenses)\/[^/]/;
// The site loads only its own files and calls only /api/enquiries: no inline script, style or
// event handler (tests/security-headers.test.mjs checks every built page). The HTML downloads
// are printable documents with inline styles and no script of their own. The one script from
// elsewhere is Cloudflare Web Analytics' beacon, which Cloudflare adds to every HTML answer on
// its way to a browser. It loads from static.cloudflareinsights.com and reports to /cdn-cgi/rum,
// or to cloudflareinsights.com. R10 blocked it, which stopped the visitor statistics. The gateway
// adds HSTS, nosniff and the referrer policy to every jakh.net answer, so they are not repeated here.
export const CLOUDFLARE_ANALYTICS = { script: 'https://static.cloudflareinsights.com', report: 'https://cloudflareinsights.com' };
export const PAGE_POLICY = `default-src 'self'; script-src 'self' ${CLOUDFLARE_ANALYTICS.script}; style-src 'self'; img-src 'self'; `
  + `font-src 'self'; connect-src 'self' ${CLOUDFLARE_ANALYTICS.report}; form-action 'self'; frame-ancestors 'none'; base-uri 'none'; `
  + "object-src 'none'";
export const DOWNLOAD_POLICY = `default-src 'none'; script-src ${CLOUDFLARE_ANALYTICS.script}; connect-src 'self' ${CLOUDFLARE_ANALYTICS.report}; `
  + "style-src 'unsafe-inline'; img-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'";
function securityHeaders(download) {
  return {
    'Content-Security-Policy': download ? DOWNLOAD_POLICY : PAGE_POLICY,
    'X-Frame-Options': 'DENY',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=()',
    'Cross-Origin-Opener-Policy': 'same-origin',
  };
}

function routeRegistry(root) {
  // Built from scripts/site-routes.mjs; runtime ships no build tooling/content DB.
  const manifest = JSON.parse(readFileSync(resolve(root, 'site-routes.json'), 'utf8'));
  if (manifest.schema !== 1 || manifest.origin !== 'https://jakh.net' || manifest.pages?.length !== 72
      || JSON.stringify(manifest.signInHrefs) !== JSON.stringify({ portal: 'https://my.jakh.net/portal/', ops: 'https://ops.jakh.net/', demo: 'https://demo.jakh.net/web/login' })
      || manifest.unknownMarketingStatus !== 404 || !Array.isArray(manifest.redirects)) throw new Error('Build the reviewed public route registry before serving.');
  const pages = new Map(), redirects = new Map(), ids = new Set();
  for (const page of manifest.pages) {
    if (!['en', 'ar'].includes(page.locale) || !page.id?.startsWith(`${page.locale}.`)
        || !new RegExp(`^/${page.locale}/(?:[a-z0-9-]+/)*$`).test(page.path)
        || page.file !== `${page.path.slice(1)}index.html` || pages.has(page.path) || ids.has(page.id)) throw new Error('Invalid canonical marketing path.');
    pages.set(page.path, page.file);
    ids.add(page.id);
  }
  for (const id of ids) if (!ids.has(`${id.startsWith('en.') ? 'ar' : 'en'}.${id.slice(3)}`)) throw new Error('Incomplete paired marketing registry.');
  const expectedAliases = new Map([['/', '/en/'], ['/index.html', '/en/']]);
  for (const path of pages.keys()) {
    expectedAliases.set(path.slice(0, -1), path);
    expectedAliases.set(`${path}index.html`, path);
  }
  // Retired What's new page (27 November 2026) forwards to the Platform page.
  for (const locale of ['en', 'ar']) for (const from of [`/${locale}/whats-new`, `/${locale}/whats-new/`, `/${locale}/whats-new/index.html`]) expectedAliases.set(from, `/${locale}/platform/`);
  // Retired Solutions overview (29 December 2026) forwards to the Platform page; its five workflow pages stay.
  for (const locale of ['en', 'ar']) for (const from of [`/${locale}/solutions`, `/${locale}/solutions/`, `/${locale}/solutions/index.html`]) expectedAliases.set(from, `/${locale}/platform/`);
  // Retired country pages (29 December 2026) forward to the homepage in the same language.
  for (const locale of ['en', 'ar']) for (const page of ['gcc-contractors', 'saudi-arabia', 'egypt', 'middle-east']) {
    for (const from of [`/${locale}/${page}`, `/${locale}/${page}/`, `/${locale}/${page}/index.html`]) expectedAliases.set(from, `/${locale}/`);
  }
  for (const item of manifest.redirects) {
    if (item.status !== 308 || !pages.has(item.to) || !/^\/[a-z0-9./-]*$/.test(item.from)
        || item.from.includes('..') || redirects.has(item.from) || pages.has(item.from)
        || expectedAliases.get(item.from) !== item.to) throw new Error('Invalid exact marketing redirect.');
    redirects.set(item.from, item.to);
  }
  if (redirects.size !== expectedAliases.size) throw new Error('Incomplete marketing redirect registry.');
  return { pages, redirects };
}

// Compression is performed during the build. Requests only stream a prepared
// file, so a busy page or SMTP request cannot block on synchronous compression.
function acceptedEncodings(header) {
  const weights = new Map();
  for (const entry of (header || '').toLowerCase().split(',')) {
    const [name, ...parameters] = entry.trim().split(';');
    if (!name) continue;
    const parameter = parameters.find(value => value.trim().startsWith('q='));
    const value = parameter ? parameter.trim().slice(2) : '1';
    weights.set(name, /^(?:0(?:\.\d{0,3})?|1(?:\.0{0,3})?)$/.test(value) ? Number(value) : 0);
  }
  return name => weights.get(name) ?? (name === 'identity' ? (weights.get('*') === 0 ? 0 : 1) : weights.get('*') ?? 0);
}

async function representation(target, realRoot, header) {
  const quality = acceptedEncodings(header);
  const candidates = COMPRESSIBLE.test(target)
    ? [['br', '.br'], ['gzip', '.gz'], ['identity', '']]
    : [['identity', '']];
  const ranked = candidates.filter(([name]) => quality(name) > 0)
    .sort((a, b) => quality(b[0]) - quality(a[0]));
  for (const [encoding, suffix] of ranked) {
    const file = target + suffix;
    try {
      const actual = await realpath(file);
      if (!actual.startsWith(realRoot + sep)) continue;
      const info = await stat(file);
      if (info.isFile()) return { file, info, encoding };
    } catch { /* A sidecar is optional; try the next acceptable representation. */ }
  }
  return null;
}

// Four visitor steps (R39; owner, 29 December 2026: count them "with no names or cookies"). A count is one fixed line in
// this private service's log, holding the step's name only: no address, cookie, page or browser is read or kept.
// deploy/release/website_steps.py adds the lines up. The cap is for the whole site, so it needs no visitor's address.
export const VISITOR_STEPS = Object.freeze(['tour_opened', 'video_played', 'form_started', 'form_sent']);
const STEP_WINDOW_MS = 60_000, STEPS_PER_WINDOW = 120, STEP_BODY_BYTES = 64;
export function createStepCounter({ env = process.env, now = Date.now, log = line => console.log(line) } = {}) {
  const origins = env.PUBLIC_ORIGIN ? [env.PUBLIC_ORIGIN] : [];
  let until = 0, counted = 0;
  const answer = (res, status, headers = {}, body) => {
    res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow', ...headers });
    res.end(body);
  };
  return function steps(req, res, next) {
    if ((req.url || '').split('?')[0] !== '/api/steps') return next();
    if (req.method === 'GET') return answer(res, 200, {}, JSON.stringify({ steps: VISITOR_STEPS }));
    if (req.method !== 'POST') return answer(res, 405, { Allow: 'GET, POST' });
    if (!permittedOrigin(req, origins)) return answer(res, 403);
    let body = '', tooLong = false;
    req.setEncoding('utf8');
    req.on('data', chunk => { if (body.length + chunk.length > STEP_BODY_BYTES) tooLong = true; else body += chunk; });
    req.on('error', () => {});
    req.on('end', () => {
      let step = null;
      try { step = tooLong ? null : JSON.parse(body).step; } catch { /* answered below */ }
      if (!VISITOR_STEPS.includes(step)) return answer(res, 400);
      const time = now();
      if (until <= time) { until = time + STEP_WINDOW_MS; counted = 0; }
      if (++counted <= STEPS_PER_WINDOW) log(JSON.stringify({ event: 'visitor_step', step }));
      return answer(res, 204);
    });
    return undefined;
  };
}

/** Keep the standalone listener private; put a reviewed TLS reverse proxy in front. */
export function createLandingServer({ env = process.env, transport, intake, chatFetch, chatKnowledge, stepLog, distDir = resolve(dirname(fileURLToPath(import.meta.url)), '../dist/client') } = {}) {
  const root = resolve(distDir);
  const routes = routeRegistry(root);
  // The bilingual "Page not found" answer (public/404.html); plain text if a build has none.
  let notFound = null;
  try { notFound = readFileSync(resolve(root, '404.html')); } catch { /* plain-text answer below */ }
  const enquiries = createEnquiryMiddleware({ env, transport, intake });
  // The website assistant (R23): FAQ menu always works; optional Workers Free AI needs explicit server configuration.
  const chat = createChatMiddleware({ env, fetchApi: chatFetch, knowledge: chatKnowledge, knowledgeFile: resolve(root, '../chat/knowledge.txt') });
  const steps = createStepCounter({ env, ...(stepLog ? { log: stepLog } : {}) });
  const server = createServer((req, res) => {
    const staticHandler = async () => {
      if (!['GET', 'HEAD'].includes(req.method)) {
        res.writeHead(405, { Allow: 'GET, HEAD' }); res.end(); return;
      }
      try {
        const path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
        if (path.includes('\0') || path.split('/').some(part => part.startsWith('.')) || /\.(?:br|gz)$/.test(path)) throw new Error('invalid-path');
        if (routes.redirects.has(path)) {
          res.writeHead(308, { Location: routes.redirects.get(path), 'Cache-Control': 'no-cache' });
          res.end();
          return;
        }
        const page = routes.pages.get(path);
        const download = PUBLIC_DOWNLOADS.has(path);
        if (/^\/+downloads(?:\/|$)/i.test(path) && !download) throw new Error('unknown-download');
        if (!page && !download && (/^\/(?:en|ar)(?:\/|$)/.test(path) || /\.(?:html|csv)$/i.test(path))) throw new Error('unknown-page');
        if (!page && !download && !PUBLIC_ROOT_FILES.has(path) && !PUBLIC_FOLDER.test(path)) throw new Error('not-public');
        const routeFile = page ? `/${page}` : path;
        const target = resolve(root, `.${routeFile}`);
        if (target !== root && !target.startsWith(root + sep)) throw new Error('invalid-path');
        const [realRoot, realTarget] = await Promise.all([realpath(root), realpath(target)]);
        if (!realTarget.startsWith(realRoot + sep)) throw new Error('invalid-path');
        if (!(await stat(target)).isFile()) throw new Error('missing-file');
        const selected = await representation(target, realRoot, req.headers['accept-encoding']);
        if (!selected) {
          res.writeHead(406, { Vary: 'Accept-Encoding', 'Content-Type': 'text/plain; charset=utf-8' });
          res.end(req.method === 'HEAD' ? undefined : 'No acceptable representation.');
          return;
        }
        const { info, encoding } = selected;
        const ranged = RANGED.test(target);
        const etag = `${ranged ? '' : 'W/'}"${info.size.toString(16)}-${info.mtimeMs.toString(16)}-${encoding}"`;
        const headers = {
          'Content-Type': MIME[extname(target)] || 'application/octet-stream',
          'Content-Length': info.size,
          ...securityHeaders(download),
          'Cache-Control': routes.pages.has(path)
            ? 'public, max-age=0, s-maxage=300, must-revalidate'
            : FINGERPRINTED_BUNDLE.test(path) || DATED_MEDIA.test(path) ? 'public, max-age=31536000, immutable' : 'no-cache',
          ETag: etag,
          ...(download ? { 'X-Robots-Tag': 'noindex, follow' } : {}),
          ...(download && extname(path) === '.csv' ? { 'Content-Disposition': `attachment; filename="${path.slice('/downloads/'.length)}"` } : {}),
          ...(COMPRESSIBLE.test(target) ? { Vary: 'Accept-Encoding' } : {}),
          ...(encoding !== 'identity' ? { 'Content-Encoding': encoding } : {}),
          ...(ranged ? { 'Accept-Ranges': 'bytes' } : {}),
        };
        if ((req.headers['if-none-match'] || '').split(',').some(value => value.trim() === etag || value.trim() === '*')) {
          delete headers['Content-Length'];
          res.writeHead(304, headers); res.end(); return;
        }
        const validator = req.headers['if-range'];
        const range = ranged && req.method === 'GET' && (!validator || validator === etag) ? byteRange(req.headers.range, info.size) : null;
        if (range === 'unsatisfiable') {
          res.writeHead(416, { 'Content-Range': `bytes */${info.size}`, 'Cache-Control': 'no-store' }); res.end(); return;
        }
        if (range) Object.assign(headers, { 'Content-Range': `bytes ${range.start}-${range.end}/${info.size}`, 'Content-Length': range.end - range.start + 1 });
        res.writeHead(range ? 206 : 200, headers);
        if (req.method === 'HEAD') return res.end();
        const stream = createReadStream(selected.file, range || {});
        stream.on('error', () => res.destroy());
        stream.pipe(res);
      } catch {
        res.writeHead(404, { 'Content-Type': notFound ? MIME['.html'] : 'text/plain; charset=utf-8', ...securityHeaders(false),
          'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow' });
        res.end(req.method === 'HEAD' ? undefined : (notFound || 'Page not found.'));
      }
    };
    enquiries(req, res, () => steps(req, res, () => chat(req, res, staticHandler))).catch(() => {
      if (!res.headersSent) res.writeHead(500, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow' });
      res.end('{"ok":false,"message":"We could not process your enquiry. Please try again later."}');
    });
  });
  server.requestTimeout = 20_000;
  server.headersTimeout = 10_000;
  server.keepAliveTimeout = 5_000;
  return server;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const host = process.env.HOST || '127.0.0.1';
  const port = Number(process.env.PORT || 4173);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Invalid PORT');
  createLandingServer().listen(port, host, () => {
    console.log(`JAKH landing server listening on ${host}:${port}`);
  });
}
