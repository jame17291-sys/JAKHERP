# Public website gateway

The route map routes 58 canonical English/Arabic pages (R8),
118 declared redirects and explicit public assets/downloads to the separate Node
website. The website serves genuine 404 responses for unknown locale/download
paths. Every other path on jakh.net (`/web/login`, `/odoo`, `/jakh`, `/web/assets`, RPC,
reports, `/websocket`) answers a 302 to the same path and query at `demo.jakh.net`, the demo
ERP's own address: jakh.net serves the website only (`WEBSITE_ONLY` in
`deploy/release/gateway_config.py`, installed with `tenant.py --tenant demo website-only`).
`/web/database/*` and `/jakh-intake/*` still answer 404 there.

## Preserved production references

- `nginx.conf`: the gateway configuration with the internal-only enquiry intake
  listener (port 8081, website container only; public path returns 404), as
  deployed by r1 (SHA256 `3e3d31facf4172290a2f00bd6ba37407831587e28eaacf24f69edf9f054b59cb`)
  plus the r6 hardening: `Secure; SameSite=Lax` on every proxied cookie, HSTS
  (`max-age=31536000`, also on `/api/enquiries`, which declares its own headers),
  `/web/database/*` answers 404, and `/websocket` goes to the ERP's evented port
  8072 with 8069 as backup (works with a single- or multi-process ERP). SHA256
  `66abeb248c9a012678dcd44558aa79d5bce4dda30732dd5a60fededb47508c53`. It goes live
  with `deploy/release/release.py gateway` (nginx -t, reload, checks, and the
  previous file put back on any failure). Since then the file also holds the generated
  customer-systems region (`gateway_config.py`, installed by `tenant.py route`), JAKH CRM's
  region (`crm.nginx.conf`, `crm_release.py route`) and jakh.net's website-only redirect in
  place of r6's ERP paths; the tests check that taking those three out gives r6's file again.
  Since 24 October 2026 every generated system address also answers 404 for the ERP's external
  API (`gateway_config.EXTERNAL_API_HIDDEN`: XML-RPC, JSON-RPC, JSON-2, `/json`, `/doc`, sign-in
  by API, `/web/version`); the web client's own calls are not affected.
- `marketing-routes.conf`: a preserved, historical copy, **not** the live map: website
  R13's map, SHA256
  `c1a08b4482939064843fecd100cfd12ee63708b5b1e120830797da762cf25dbf`
  (`deploy/release/website-r13.json`); releases R14–R21 shipped freshly generated maps
  while CI was not running and did not refresh it. Earlier copies were R8
  (`5ebf2a3b4ae7450e43cb3daec053a2933ef13000c279abbfe6e4cc79bd0f270d`), R7
  (`e0534abf3e320e77164332542c36d603397f0dbdf5dbd54415c82f9adfc60a88`) and R6
  (`046e4d53a7491d270a9ef1bde57804315c75ccec3b1251e24fe99e15a3fd8ec7`). Each release
  installs its generated `marketing-routes.candidate.conf` with
  `deploy/release/website_release.py cutover`, whose SHA-256 its manifest records as
  `gateway_map_sha256`. Owner decision, 1 December 2026: CI no longer compares this copy;
  `check-release-map.mjs` requires the generated candidate to equal the map the newest
  `deploy/release/website-rN.json` records, the same comparison the release makes.
- `compose.reference.yaml`: nonsecret reference to the existing two-service
  topology, updated for this folder layout and requiring an explicitly verified
  website image. It is not an instruction to replace running services. Live
  identities, private environment locations and release receipts must be inspected
  before constructing a deployment plan. Do not run an unrestricted Compose up
  against production or recreate the ERP as part of a website update.

Only the gateway joins both the marketing bridge and `deploy_private`. Website
IP is `<private-ip>`; gateway marketing IP is `<private-ip>`. The website has no
published host port and no database-network membership. The gateway listens on
loopback behind the existing TLS ingress. SMTP settings remain outside source.

## Prepare a separate candidate map

Build `../website` first, then run:

```sh
node build-routes.mjs
node --test build-routes.test.mjs check-release-map.test.mjs
node check-release-map.mjs
```

The last command (also in CI) fails while the website build's routes differ from the newest
release manifest: a website change that alters routes or packaged assets needs its reviewed
`website-rN.json` (`website_release.py manifest` through that release's controller).

The generator reads the shared source route registry and the exact built
`../website/dist/client/site-routes.json`, verifies canonical files, SEO files,
six fixed downloads and real packaged assets, and writes only
`marketing-routes.candidate.conf`. It refuses stale/broadened manifests, unsafe
route syntax, escaping symlinks and attempts to overwrite the preserved published
map. Inspect differences and prepare a reviewed website-only release separately;
no command here publishes, reloads Nginx or changes Cloudflare.

The tests cover current registry counts without freezing obsolete page totals,
all public/native routing boundaries, retained packaged assets, missing/unsafe
files, unchanged Nginx security directives, and preservation of the recorded map.
An optional Nginx syntax test uses only an already local pinned Docker image; it
reports skipped when Docker/image is absent. Actual deployment still requires
`nginx -t` against the observed running gateway before reload.

## Cache, enquiry and login boundaries

Canonical public marketing HTML receives `public, max-age=0, s-maxage=300,
must-revalidate`. Browsers revalidate and Cloudflare must respect origin TTLs;
HTML eligibility enumerates exact canonical paths only. Aliases revalidate,
unknown marketing pages stay uncached and private application pages remain
`no-store`. Keep private cache bypasses and native session/CSRF handling intact.
Never enable a shared response cache for the ERP/login or all requests.

`POST /api/enquiries` remains the one exact enquiry endpoint, with an 8 KiB body
limit, origin and rate checks, hidden honeypot and private server-only mail
settings. It is `no-store` and `noindex`. Nginx overwrites forwarding headers and
accepts connecting-IP assertions only from the exact configured host gateway IPs.
Do not broaden proxy trust or log enquiry bodies, addresses or SMTP exceptions.

## Retain serving assets before each release

`../website/deploy/retained-assets.json` lists compatibility files physically in
`../website/public/assets`. Vite copies these automatically into the build;
`build-locales.mjs` prerenders pages and does not fetch old files. This handover
retains both old cached-browser assets and the main JS/CSS of published R5/R6,
including compressed sidecars. Current R6 code rebuilds the same names/bytes;
future code changes keep the saved prior main files available.

Before every later release, inventory the actual serving image, save any newly
serving content-hashed JS/CSS/fonts and their sidecars that are missing from the
retention set, record their SHA256 values and verify all retained paths appear in
the candidate map. Do not copy secrets or overwrite an existing filename with
unequal bytes. Retire compatibility files only after a separate cache review.
Purge only changed canonical public URLs after origin verification. Website
rollback restores website image/configuration/map only; it never restores an ERP
business database. File bind mounts preserve their original inode, so a host-side
rename alone is insufficient to replace the map observed by an existing gateway.
