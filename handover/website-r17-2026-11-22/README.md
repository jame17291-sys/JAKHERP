# Website R17 — no pricing; R44 to R47 shown as "Next release" (22 November 2026)

**Prepared and tested, NOT live. Website R16 stays live until the owner runs the command below.**
Branch `work/website-r17-no-pricing-2026-11-22` (from the live R16 source `e16a8794`), release
`jakh-website-20261122-r17`, folder `website-20261122-r17`, manifest `deploy/release/website-r17.json`
(222 files, 66 pages, 140 redirects). Website only: the ERP, OPS, databases and access are untouched.

## What the owner asked (22 November 2026)

- "hide pricing from the website fully, not to be mentioned anywhere"
- "read codex and see what's on R47, promote what's missing vs current website"

## What changes on jakh.net

- **Pricing is gone everywhere**: the Pricing pages and menu item, the calculator and questions, the
  homepage price teaser, the footer price line, the price lines on the demo, contact, guide and tour
  pages, the figures in the website terms, the two download pages' pricing links and the price data
  search engines read. The old `/en/pricing/` and `/ar/pricing/` addresses forward to the demo request
  page. "Price" in guides and product copy still means the contractor's own BOQ and supplier prices.
- **Next release, clearly labelled** (R44 to R47 are built and tested but not on the demo; R43 is the
  last confirmed live ERP): a homepage teaser where the price teaser was, a "Coming in the next
  release" block on What's new, and two labelled tasks on the roles page. It covers payroll and
  payslips (with a plain "WPS files are not included yet"), the employee overview, My team, UAE
  contracts and leave types, approval delegation, vehicle fines, tolls, accidents, fuel and cost of
  ownership, red problem numbers on dashboards, Studio, document history, and margin analysis,
  expiry dates, landed costs and drop-shipping.
- "JAKH does not run payroll" now reads that payroll is built for the next release and is not on the
  demo yet; "does not produce WPS wage files or pay salaries" stays.
- OPS keeps its user packs: `website/scripts/commercial-offer.mjs` is unchanged and no page uses it.

## Evidence

- Website tests 70 passed, 0 failed; a new test scans every built page, download, title, description
  and the sitemap for a price, a pack or a pricing link. Gateway tests 15 passed. OPS pack test 8 passed.
- Release tests 56 passed, 2 skipped (the R14 and R15 "matches the current build" checks, which are
  historical now). R17's own tests run every release gate on the built site: 66 pages, 53 expected and
  20 forbidden texts, no pricing words on any page, the six old pricing addresses forwarding (308),
  navigation on every page, unknown parent image refused.
- Every file R16 served is still shipped byte for byte; R16's main JS, CSS and vendor chunk were fetched
  from jakh.net on 22 November and match `website-r16.json`.
- Browser (local build): English and Arabic homepage and What's new at desktop and 375 px, no sideways
  scroll, no console errors, `/en/pricing/` lands on the demo page.

Not checked: the hosted build in the pinned Node image (the owner command does it and refuses any
difference from the manifest), and the pages through the live gateway. Older retained script files
from R14 to R16 still contain the old figures; nothing links to them and they are kept only so cached
pages keep working.

## Publication — owner runs in Google Cloud Shell (one command, about 10 minutes)

Use the reviewed full commit SHA given in the chat. Not during another website publication.

```bash
JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
git -C "$JAKH_SOURCE" fetch origin work/website-r17-no-pricing-2026-11-22
git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_no_pricing.sh > /tmp/jakh-website-r17.sh
bash /tmp/jakh-website-r17.sh REVIEWED_FULL_COMMIT_SHA
```

Good output ends with `R17 command finished. Return the result for outside verification.` The helper
refuses the VM or a Mac, a live image other than the accepted R16
(`sha256:5ffab24e…2fe5`), removed gateway routes, or a build that differs from the manifest. The
owner enters any SSH passphrase. Paste the output back; do not rerun after a pass.

Rollback (only if the controller reports a failure after cut-over; run on the VM):

```bash
[ "$(hostname)" = instance-20261015-185136 ] && sudo python3 -B "$HOME/.jakh-releases/website-20261122-r17/source/deploy/release/website_release_r17.py" rollback
```

## After R47 is confirmed live

Set `UPCOMING_LIVE` to true in `website/src/release-status.js`, move the `UPCOMING` items in
`website/src/capability-pages.jsx` into `RELEASE_NOTES` with their live dates, and review the UAE
requirements page. That is a later website release.

## Note for the coordinating session

`work/demo-readiness-2026-11-14` still carries the R15 website source; R16 and R17 live on their own
branches. Merge this branch's `website/`, `gateway/` and website release files there when convenient.
