# Website R18 — pricing back on the website (27 November 2026)

**Website R18 LIVE since 27 November 2026, 06:13 UTC: commit `2daba446`, image `sha256:4a2c09ddcd4a96a6fc128cf507539e9ec61087cc2c10002385502d55059582fc` (parent R17 `759db83c`), main JS `index-kcTEqmeS.js`, CSS `index-CF7UjLxU.css`, vendor `vendor-DQqx05sg.js`. Cutover: 74 pages OK, R17 assets still served, no failures, ERP login 302; VM disk 5.7 GB free at facts. Outside check: EN/AR pricing pages 200, old pricing short addresses 308 to the pricing pages, homepage pack teaser and Pricing menu, terms quote US$12, offer metadata on the pricing page, all R17 pages 200. Two later reruns by the owner stopped safely (SSH closed; the existing release folder refused a second copy).**
Branch `work/website-r18-pricing-2026-11-27` (from the live R17 source `aed33775`), release
`jakh-website-20261127-r18`, folder `website-20261127-r18`, manifest `deploy/release/website-r18.json`
(74 pages, 150 redirects). Website only: the ERP, OPS, databases and access are untouched.

## What the owner asked

- 27 November 2026: "i changed my mind, return the pricing to the website". This reverses the
  22 November decision that produced R17.
- Same day: "also check how the website is put together overall, make sure it's easy to understand
  and read, has a good pitch, also note I am about to create a demo library, take that into
  consideration, not yet though".

## What changes on jakh.net

- **Pricing returns as it was in R16**: the Pricing pages (`/en/pricing/`, `/ar/pricing/`) with the
  pack grid, calculator and questions; the Pricing menu item; the homepage pack teaser (now after the
  People & payroll section); the footer price line; price lines on the demo, contact, guide and tour
  pages; the subscription terms; hosting "paid directly to Google"; the offer metadata on the pricing
  page. Packs still come from `website/scripts/commercial-offer.mjs` (OPS parity unchanged).
- Everything R17 added stays (Saudi Arabia, People & payroll, AI and MCP, Platform hub, WPS and the
  other ERP features).
- The homepage browser-tab title and the About heading now name Saudi Arabia, like the hero.
- R17's main JS and CSS are retained for cached pages (fetched from jakh.net, hashes match
  `website-r17.json`). The pricing addresses become pages again; the gateway keeps every route.

## Site review (27 November 2026), for the owner's decision

Done in this release: pricing back; Saudi named consistently. Recommended next (not done):
1. The Platform menu has 11 links mixing product pages with the UAE and Saudi pages; split into
   "Product" and "Countries".
2. Solutions pages use search-style headings ("Construction Tendering & BOQ Estimating") while the
   rest use plain sentences; align them.
3. The homepage has no "why JAKH" block in one place (contractor-built, Arabic and English, portals
   included, one price for every app, AI within permissions).
4. Demo library (owner: not yet): best home is the Platform menu beside Product tour, and the hero's
   second button ("Take the product tour") can point to it when it exists.

## Evidence

Website tests 69 passed; release tests 35 OK (4 skipped historical build matches); browser EN/AR
desktop and 375 px: pricing page, homepage teaser, demo page price line, no sideways scroll, no
console errors. Not verified: hosted build and live gateway (the owner command checks both).

## To put it live (Google Cloud Shell)

    JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
    git -C "$JAKH_SOURCE" fetch origin work/website-r18-pricing-2026-11-27
    git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_pricing.sh > /tmp/jakh-website-r18.sh
    bash /tmp/jakh-website-r18.sh <full commit id>
