# JAKH public website

This is the maintained English/Arabic marketing website for JAKH ERP, based on
published subscription release R6. Website R14 (live since 15 November 2026, 16:03 UTC) contains 68 canonical
pages, 138 declared redirects, ten practical guides per language, About, For every role,
Portals, Data migration, Plant & equipment, Quality, HSE & documents, What's new, a product tour,
sample cost reports, and separate demo/contact forms. The November 2026 rebuild uses the current ERP product preview, a shared teal/white
design system, a homepage enquiry form and current workflow coverage. Historical
concepts are preserved as provenance; see `docs/REDESIGN-2026-11-04.md`.

**No pricing on the website (owner, 22 November 2026).** The source now has 72 pages and 152
redirects (Saudi Arabia, People & payroll and AI pages were added the same day): the Pricing pages, calculator, price lines, pack teaser and offer metadata are removed,
and the old `/en/pricing/` and `/ar/pricing/` addresses forward to the demo request page. Do not
add a price, a pack or a pricing link anywhere; `tests/subscription.test.mjs` scans every built
page. `scripts/commercial-offer.mjs` stays only because OPS (`crm/`) checks its packs against it.
Google Cloud hosting is arranged directly with Google. Implementation is indicatively about three
months, depending on scope. Reply within one day and 45-minute demos were owner-confirmed.
Do not invent customers, compliance certification, contact details or SLAs.

## Local development and validation

Use Node 24 LTS and the committed package lock. Dependencies and generated files
are intentionally excluded from this handover.

```sh
npm ci
npm run dev -- --host 127.0.0.1 --port 4173 --strictPort
```

The local development server serves canonical `/en/` and `/ar/` pages. No SMTP
configuration is supplied; local enquiry delivery is unavailable unless private
settings are intentionally configured. Never put mail secrets in Vite variables.

```sh
npm run build
node --test scripts/*.test.mjs tests/*.test.mjs server/*.test.mjs
HOST=127.0.0.1 PORT=4173 npm start
```

The build prerenders each canonical page into `dist/client`, generates reciprocal
hreflang/canonical/schema metadata, sitemap/robots and the route manifest, and
precompresses text assets with Brotli/gzip. React hydration uses page-specific
serialized data. The standalone Node server serves these files and the private
enquiry endpoint. The retained Sites worker is static-only compatibility tooling;
it does not implement email delivery.

## Source map

- `src/App.jsx`: page rendering, navigation, language links and route selection.
- `scripts/site-routes.mjs`: canonical pages and explicitly allowed redirects.
- `scripts/content/`: localized route/workflow data and substantial guide text.
- `src/commercial-experience.jsx`: About content. `scripts/commercial-offer.mjs`: user packs kept
  for OPS only, not shown on the website.
- `server/index.mjs`: restricted static routes, redirects, caching and serving.
- `server/enquiries.mjs`: private email delivery, origin checks, honeypot, bounded
  input/rate limits, and truthful success/failure responses.
- `public/assets/`: product screenshots with fictional demo records, covers,
  brand assets, fonts and explicitly retained compatibility assets.
- `public/downloads/`: ungated sample reports and educational checklists.
- `public/licenses/`: required third-party font/icon notices.
- `deploy/runtime/`: separately locked minimal mail dependency for the image.

## Production boundaries

The website is separate from the ERP. The gateway routes exact marketing paths,
assets, SEO endpoints and `/api/enquiries` to the website; native login, application,
RPC, reports and sessions stay with the ERP. Keep the native sign-in/CSRF/session
flow intact. Website-only publication must not restart the ERP or restore a
business database. Consult the top-level handover for the current live identities,
gateway map and deployment records before preparing another release.

Only canonical public marketing HTML receives five-minute shared caching;
browsers revalidate. Enquiries and private ERP pages stay noncacheable. Cloudflare
must respect origin TTLs and limit HTML eligibility to exact canonical paths.
Retain currently serving content-hashed assets before any replacement so a cached
page keeps working. `deploy/retained-assets.json` documents historical assets
preserved intentionally; do not remove them merely because current source does
not import them. The website remains off the private database network.

The owner configured Yahoo SMTP privately on the VM. Recipient and credentials
are absent from this source and must remain private. No genuine enquiry is needed
for routine validation: tests inject a mail transport and never send real mail.
`server/.env.example` contains variable names and blank placeholders only;
`server/README.md` documents the delivery contract and configuration.

## Provenance and cleanup

The historical `source-manifest-r6.json` matches the R6 editable source archive
before cleanup; it is retained unchanged as provenance, not as an assertion that
every file still exists. `cleanup-manifest.json` records removal of three
unreachable legacy module-preview source files, addition of safe configuration
examples and explicit retention of published R5/R6 main assets. README now
describes the current multipage release. Generated build
outputs and dependencies are reproducible and are excluded from the final tree.
No production service, stored enquiry or ERP business record was changed by this
local consolidation.
