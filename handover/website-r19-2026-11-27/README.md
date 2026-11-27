# Website R19 — clearer menu, plain headings, "Why JAKH" (source ready, release NOT prepared)

Branch `work/website-r19-clarity-2026-11-27`, built on R18 (`work/website-r18-pricing-2026-11-27`, `2daba446`).
Owner, 27 November 2026: "check how the website is put together overall, make sure it's easy to understand
and read, has a good pitch", then "Yes, after R18" to the recommended changes.

## Changes
- Platform menu grouped under two headings: Product (overview, tour, roles, people and payroll, AI, portals,
  plant, quality) and Countries (United Arab Emirates, Saudi Arabia). The duplicate "Explore all workflows"
  link is gone (Solutions is its own menu).
- Plain-sentence page headings: each workflow page uses its one-line summary; Solutions "Five connected
  workflows, from tender to final account."; Product tour "Click through real JAKH screens, stage by stage."
  Search titles are unchanged.
- Homepage "Why JAKH" block after the included-in-every-subscription tiles: built for contractors; Arabic and
  English fully; everyone on the same records (portals); one price, every app. No customers or results claimed.
- Demo library (owner: planned, not yet): goes under Product beside Product tour.

## State

**Website R19 LIVE since 27 November 2026, 06:46 UTC: commit `f8cad7a7`, image `sha256:ef43b8796eb35ffd6b2a30819fbeb6f97d43a9e2d1534e57fb8c1616dcc56902` (parent R18 `4a2c09dd`), main JS `index-CdrJC-2m.js`, CSS `index-CkP2PsRe.css`, vendor `vendor-DQqx05sg.js`. Cutover: 74 pages OK, R18 assets still served, no failures, ERP login 302; VM disk 5.0 GB free at facts. Outside check: Why JAKH block EN/AR, Product/Countries menu headings EN/AR, plain Solutions and Product tour headings, pricing teaser and pages, all pages 200.**
Release `jakh-website-20261127-r19`, folder `website-20261127-r19`, manifest `deploy/release/website-r19.json`
(74 pages, 150 redirects), parent R18 image `4a2c09dd`. R18 main JS/CSS retained (hashes match `website-r18.json`).
Website tests 69 passed; gateway 15; release tests OK (5 historical build matches skipped); browser EN/AR desktop
and 375 px, no sideways scroll, no console errors. Not verified: hosted build and live gateway (the command checks both).

## To put it live (Google Cloud Shell)

    JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
    git -C "$JAKH_SOURCE" fetch origin work/website-r19-clarity-2026-11-27
    git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_clarity.sh > /tmp/jakh-website-r19.sh
    bash /tmp/jakh-website-r19.sh <full commit id>
