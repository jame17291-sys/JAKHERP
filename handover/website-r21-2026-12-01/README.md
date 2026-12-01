# Website R21 — search and sharing fixes (1 December 2026)

**Website R21 LIVE since 1 December 2026, 12:22 UTC: commit `5836e9d0`, image `sha256:0c8338e834958288ac5e3b1e592e6c7e2725b7b78e27b58d2bd497a87bb19869`, parent R20 `c6901667`. Main JS `index-D_ucrk4_.js`, CSS `index-D-gwW7X9.css`, vendor `vendor-vf9zdaai.js`. Owner run in Cloud Shell: build matched the manifest; facts (VM disk 7.5 GB free, ERP login 302), isolated rehearsal 72 pages and cutover 72 pages with no failures, 15 routes added, R20 assets still served. The first attempt stopped before any upload because Cloud Shell had no active gcloud account; `gcloud auth login` fixed it. Outside check (12:23–12:30 UTC, through Cloudflare): all 72 sitemap pages 200 and byte-identical to the reviewed build (the English homepage first came from Cloudflare's 5-minute cache, then matched), sitemap identical, site icon on every page, icon and all 10 guide share images 200, R20 main JS/CSS still 200, redirects 308, ERP sign-in 302; the SEO audit found no heading, canonical, language-pair, duplicate or metadata issue.**

Branch `work/website-r21-seo-2026-12-01`, release `jakh-website-20261201-r21`, folder
`website-20261201-r21`, manifest `deploy/release/website-r21.json` (72 pages, 152 redirects), parent: the live R20
image `sha256:c6901667e9a154b50e1dced37a646bbdca24369eb7f5999606a528b64cab5fc6` only. Website only; no ERP, OPS,
database, credential or gateway-rule change (new files under `/assets/` get their exact routes from the generated map,
as every asset does). Main JS `index-D_ucrk4_.js`, CSS `index-D-gwW7X9.css`, vendor `vendor-vf9zdaai.js` (unchanged).

## Owner requests (1 December 2026)
"Check JAKH ERP SEO is set up perfectly", "Its jakh.net not www", "What is suggested actions now?", then "Yes" to
preparing R21 and "Use shorter titles (Recommended)" for the eight titles below.

## The check that led to R21 (live jakh.net, R20)
All 72 sitemap pages answered 200 with server-rendered text, one H1, unique titles and descriptions, a self canonical,
EN/AR/x-default pairs that match the sitemap, correct `lang`/`dir`, no noindex, Open Graph/X tags, parseable JSON-LD
and image alt text and sizes. robots.txt (Cloudflare's managed AI-training block plus the site's own rules) allows
search and names the sitemap; the four printable downloads are noindex. The local build of `main` (62dc109) was byte
for byte the live site. Lighthouse mobile on a local copy: SEO 100, performance 94–97, accessibility 96–100.
www.jakh.net did not resolve from two networks; the owner confirms the site is jakh.net without www (all canonicals
already say so). Gaps found are fixed below, except the two gateway items under "Not in R21".

## Changes
- **Site icon** on every page: `/assets/jakh-icon.svg`, `jakh-icon-192.png`, Apple touch icon `jakh-icon-180.png`
  (navy tile, white J, teal line from the wordmark). Before, pages declared none and `/favicon.ico` forwarded to the demo.
- **Guide share images:** each of the 10 guides shares its own 1200 x 630 PNG (`/assets/share-<guide>.png`, made from
  its existing cover by `website/scripts/render-site-images.mjs`), also as the article's `image` in the page data.
  Other pages keep the product preview. Still no author, date, rating or review in the data (unchanged rule).
- **Breadcrumb data** says Home / Resources / Solutions (`الرئيسية` / `الموارد` / `الحلول`), as the visible breadcrumbs
  do, instead of the parent pages' full search titles.
- **Guide links:** the Certificates & variations solution page lists all six of its guides; four guides were linked only
  from the guide library.
- **Headings:** Resources, Portals and Move from Excel (EN/AR) jumped from H1 to H3. A visually hidden H2 now names
  each section ("All guides", "Who works in each portal", "How an import works, step by step"); the design is unchanged.
- **Contrast:** breadcrumb text `#657469` → `#5b6a5f` (4.48:1 on the Pricing background → 5.19:1).
- **Titles (owner-approved):** EN Saudi Arabia "Saudi Construction ERP: SAR, VAT, Qiwa & ZATCA"; EN Quality & documents
  "Construction Document Management, Quality & HSE"; AR Platform, Resources, UAE requirements, Saudi Arabia, People &
  payroll and AI shortened (see `website/scripts/content/route-data.json`). Each still ends "| JAKH ERP".
- Retained for cached pages: R20 main JS/CSS `index-oKxDbi29.js`, `index-DYNbQW_8.css` fetched from jakh.net on
  1 December 2026 (hashes match `website-r20.json`) with gzip sidecars.

## Evidence
Website tests 75 passed (69 + 6 new in `website/tests/seo-r21.test.mjs`); gateway 15 passed, 1 skipped (pinned Nginx
image unavailable locally); website release tests 48 OK, 7 historical build matches skipped. Browser (Chromium,
local build): EN/AR home, pricing, resources, portals, Move from Excel, Certificates & variations, a guide and the
Arabic Saudi page at 1440 px and 375 px: no sideways scroll, no console warning or error, hidden headings 1 x 1 px,
six guide cards. Lighthouse mobile (local): SEO 100 and best practices 100 on EN/AR home, pricing and resources
(the favicon error is gone); accessibility 100 including Pricing; performance 94–97. Not verified: hosted build and
live gateway (the command checks both), what Google shows (icon and titles update after Google recrawls).

## To put it live (Google Cloud Shell)

    JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
    git -C "$JAKH_SOURCE" fetch origin work/website-r21-seo-2026-12-01
    git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_search_fixes.sh > /tmp/jakh-website-r21.sh
    bash /tmp/jakh-website-r21.sh <full commit id>

It refuses anything but the live R20 image, builds and checks the site in isolation, then switches only the website
and checks every page through the gateway, including the site icon on each. Return its output for an outside check.

## Not in R21 (gateway follow-ups, owner decision)
- Every path the website does not serve (`jakh.net/anything`, `/favicon.ico`) gets a 302 to `demo.jakh.net`. Limiting
  that to the ERP's own paths (`/web`, `/odoo`, `/websocket`) and answering other paths with the website's 404 needs a
  gateway change; the 404 page itself is plain text.
- Search Console and Bing Webmaster Tools (owner account): confirm jakh.net, submit `https://jakh.net/sitemap.xml`,
  check the indexed-page count (72 expected).
