# Website R23: JAKH Enterprises, customer hosting and search titles — 15 December 2026

**Status: PREPARED, not live; merged into `main` on the owner's "Merge" (15 December 2026).** Branch `work/website-r23-search-hosting-2026-12-15`, release
`jakh-website-20261215-r23`, folder `website-20261215-r23`, manifest `deploy/release/website-r23.json` (72 pages,
152 redirects). Parent: only the live R22 image `sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697`.
Nothing is deployed until the owner runs the command below.

Owner, 15 December 2026, answering the website review: "Company name JAKH enterprises"; "Regarding hosting, i want
the customer to be in charge of it, too much headache i dont wanna go through, you can put references storage, speed
and location etc etc for the host"; "Being found is a disaster, fix it, be aware the JAKH shouldnt be the search word".

## What was found

- On-page SEO was already in good order (R16, R21, R22). jakh.net pages did not show up in web searches on
  15 December 2026, although the owner set up the Search Console Domain property and sitemap on 3 December. So the
  main gap is being indexed at all, then ranking for what buyers type.
- Titles led with "JAKH" or with internal wording. Buyers search for "construction ERP software UAE", "ERP for
  contractors Dubai/Saudi", "construction accounting software", "construction estimating / BOQ software",
  "payment certificates", and in Arabic "برنامج مقاولات", "برنامج محاسبة مقاولات", "برنامج مستخلصات".
  Competitors seen for these terms: firstbit.ae, factserp.ae, Intrakore, Sage partners; Arabic daftra, dexef;
  directories capterra.ae, SoftwareSuggest, GoodFirms, Clutch.

## Changes

- **Titles and descriptions** (`website/scripts/content/route-data.json`): home, the four solution pages, GCC, pricing
  and About in both languages lead with the buyer's words; JAKH comes last.
- **Company name**: Organization data `name: JAKH Enterprises`, `alternateName: JAKH, JAKH ERP`; footer
  "© 2026 JAKH Enterprises."; About, terms and privacy name JAKH Enterprises. No licence number, address, phone,
  founder or legal form added (none supplied; AGENTS.md forbids personal details).
- **Hosting is the customer's**: Pricing `#hosting` explains that the customer opens the hosting account, owns the
  server and data and pays the provider; JAKH installs and sets up backups. "Reference requirements" lists server
  (2 vCPU / 8 GB), storage (50 GB SSD), speed, location (Doha or Dammam), system (Ubuntu 24.04, Docker, PostgreSQL 16),
  backups (daily, another region, 35 days, monthly restore test), access (Cloudflare tunnel) and cost, from
  `deploy/CUSTOMER-SETUP-PLAN.md` and `deploy/CUSTOMER-SERVER-RUNBOOK.md`. "Paid directly to Google" and
  "Google Cloud hosting" are gone from buyer pages (the privacy page still says where the website itself is hosted).
- **Demo length**: 45 minutes everywhere, including the English demo page title that the fix list left at 30.
- **Also in this release, from main** (owner fix list, commit `1766d83`, not yet live): the business email on the
  contact page and the likely-spam check on enquiries (still accepted; filed in the CRM's Spam list without an email).
- R21's main JS/CSS (`index-D_ucrk4_.js`, `index-D-gwW7X9.css`, still served by R22) retained for cached pages,
  rebuilt byte for byte from `5836e9d` (jakh.net was not reachable from the build workspace).

## Checked locally

| Check | Result |
| --- | --- |
| Build | 72 pages, 152 redirects; vs R22 the 72 pages, the new main JS/CSS (`index-TWp6t1RU.js`, `index-COpxNFEB.css`) and the enquiry server changed; 404 page, favicon and vendor chunk identical |
| Tests | website 85 (new `tests/seo-r23.test.mjs`); gateway 19; CRM 146; release tooling `tests/test_website_r23.py` 7; portable Python suite passes except modules needing `polib` (not installed here) and the full-history check (shallow clone) |
| Not checked | a browser render (no browser available in this workspace), the hosted build and live gateway (the command checks both, with rollback), what search engines show |

## To put it live (Google Cloud Shell; jakh.net stays up)

    JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
    git -C "$JAKH_SOURCE" fetch origin work/website-r23-search-hosting-2026-12-15
    git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_search_hosting.sh > /tmp/jakh-website-r23.sh
    bash /tmp/jakh-website-r23.sh <full commit id of the reviewed branch head>

It refuses anything but the live R22 image, builds and checks the site in isolation, then switches the website and
checks every page, the 404 page and the ERP paths through the gateway. The VM stages run as the systemd unit
`jakh-website-r23`, so a Cloud Shell disconnect cannot stop them. On any failure it says to run `rollback`.

## Owner steps outside the code

1. Search Console (Domain property `jakh.net`, set up 3 December): open Pages (indexing) and see how many pages are
   indexed and why others are not; after R23 is live, URL Inspection → Request indexing for `/en/`, `/ar/`,
   `/en/pricing/` and `/ar/pricing/`; check the sitemap shows 72 discovered pages.
2. Google Business Profile for JAKH Enterprises (needs a real address or service area and phone, owner's choice).
3. Free listings that rank for these searches: Capterra/GetApp, SoftwareSuggest, GoodFirms, Clutch; a LinkedIn
   company page for JAKH Enterprises. Each links to jakh.net.
4. Trust details not on the site because none were supplied: trade licence number, business phone, business email
   on jakh.net, legal form.
