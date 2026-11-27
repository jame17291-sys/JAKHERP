# Website R17 — no pricing; people, payroll, WPS and Saudi Arabia where they belong (22 November 2026)

**Website R17 LIVE since 23 November 2026, 06:01 UTC: commit `7fbedfe2`, image `sha256:759db83c9cce4eb682bdcd9327085fb9ffa8590bffe5072300baae75a58e83aa` (parent R16 `5ffab24e`), main JS `index-Bp5ugR_a.js`, CSS `index-DmVIa5xQ.css`, vendor `vendor-DQqx05sg.js`. Cutover: 72 pages OK, R16 assets still served, no failures, ERP login 302. Outside check from the Mac: EN/AR home, Saudi Arabia, AI, People & payroll, Platform, terms, demo and sitemap 200; old pricing addresses 308 to the demo page; hero names Saudi Arabia in EN and AR; no price or pricing link (only the estimate's "pricing basis").**
Branch `work/website-r17-no-pricing-2026-11-22` (from the live R16 source `e16a8794`), release
`jakh-website-20261122-r17`, folder `website-20261122-r17`, manifest `deploy/release/website-r17.json`
(72 pages, 152 redirects). Website only: the ERP, OPS, databases and access are untouched.

## What the owner asked (22 November 2026)

1. "hide pricing from the website fully, not to be mentioned anywhere"
2. "read codex and see what's on R47, promote what's missing vs current website"
3. "do not add them as what is new, i don't have any clients yet, put everything where it belongs, no new
   or old category, also, add WPS, even if it's not yet live, I am working on it and I don't want to do
   the website again in a day or two for this"
4. "i think saudi page is missing, while the Erp supports it, make sure nothing else is missing and it's
   all there, also, have a look again at the pages and see if redesign is required/recommended"
5. On the Platform redesign and a People & payroll page: "Yes, do it"; then "same for AI, WITHIN YOUR
   PERMISSIONS, make it more detailed and invest in it"
6. "yes name saudi in the hero too, regarding stuff with no available screenshots, just keep them in
   writing": the homepage hero, the footer line and the homepage description now say "contractors in the
   UAE and Saudi Arabia"; the People & payroll and AI pages stay text-only by the owner's choice.

## What changes on jakh.net

- **Pricing is gone everywhere**: the Pricing pages and menu item, calculator and questions, homepage
  price teaser, footer price line, price lines on the demo, contact, guide and tour pages, the figures in
  the website terms, the download pages' pricing links and the price data search engines read. Hosting
  text no longer mentions cost. Old `/en/pricing/` and `/ar/pricing/` addresses forward to the demo
  request page. "Price" in guides and product copy still means the contractor's BOQ and supplier prices.
- **People, HR and payroll** as ordinary product content, with no "new" or "next release" label: its
  own page (`/people-payroll/`) and a homepage section in the old pricing slot (payroll and the WPS salary
  file, one record per employee, UAE leave and My team, delegation and document history), roles page
  tasks, and the UAE requirements card.
- **AI page** (`/ai/`): how AI works within each person's permissions, connecting an assistant in four
  steps, example questions, what it can read and never sees, drafts through the import check, the
  review's fixed checks by area, administrator controls and what AI does not do.
- **Platform page** is now a hub: links to its blocks and to the detailed pages, with the five workflows
  in one tabbed block (about 8,500 px instead of 13,000).
- **Saudi Arabia page** (`/en/saudi-arabia/`, `/ar/saudi-arabia/`, in the Platform menu): Saudi riyal,
  Saudi chart of accounts, 15% VAT, Qiwa and Nitaqat records, Saudi leave defaults, UAE and Saudi
  companies together. ZATCA Fatoora, GOSI and Mudad are described as set up with the customer.
- **Other ERP features the site never mentioned**, each on the page where it belongs: tender register
  and hit rate; mobilisation and preliminaries recovery; purchase agreements, supplier performance,
  slow stock and remittances; bank guarantees, claims and change events, subcontractor compliance and
  statements; project cash flow and the 13-week cash forecast, project limits and alerts, month-end
  pack, WIP, financial statements, UAE VAT summary, labour charging and manpower histogram; internal
  plant hire, hired-in equipment, tool custody and equipment requests; vehicle fines, tolls, accidents,
  fuel and cost of ownership; landed costs, expiry dates, drop-shipping and margin analysis; training;
  two-step sign-in; scheduled reports. The report count is now "80+" (the catalogue lists 87).
- OPS keeps its user packs: `website/scripts/commercial-offer.mjs` is unchanged and no page uses it.

## Stated plainly once

The live demo is ERP R43. Payroll, the employee overview, My team and the other R44 to R47 items are
built and tested but not on the demo, the WPS salary file is still being built, and the Saudi company
setup passed on test data only. The owner chose to list them now. A lead who asks to see them on the
demo before R47 is live will not find them.

## Evidence

- Website tests 70 passed, 0 failed; one scans every built page, download, title, description and the
  sitemap for a price, a pack or a pricing link, and key pages for any "next release" label.
  Gateway tests 15 passed. OPS pack test 8 passed.
- Release tests 56 passed, 2 skipped (the R14 and R15 "matches the current build" checks, historical
  now). R17's own tests run every release gate on the built site: 72 pages, expected and forbidden
  texts, no pricing words on any page, the six old pricing addresses forwarding (308), navigation on
  every page, unknown parent image refused.
- Every file R16 served is still shipped byte for byte; R16's main JS, CSS and vendor chunk were fetched
  from jakh.net on 22 November and match `website-r16.json`.
- The gap list came from a source comparison of the ERP's models, report catalogue and handbook with the
  website text. An attendance kiosk and UBL e-invoice files were inferred only and are NOT on the site.
- Browser (local build): homepage, Platform hub and tabs, People & payroll, AI, roles, plant and Saudi
  pages in English and Arabic at desktop and 375 px: no sideways scroll, no console errors.

Not checked: the hosted build in the pinned Node image (the owner command does it and refuses any
difference from the manifest), and the pages through the live gateway. Older retained script files from
R14 to R16 still contain the old figures; nothing links to them and they are kept only so cached pages
keep working. No new screenshots were captured for payroll or the employee record (they are not on the
demo to capture).

## Design: done and still open

Done in R17: Platform hub, People & payroll page, AI page. Still open: the UAE and Saudi requirement
pages are plain text cards; the hero still says "ERP for UAE contractors" (the owner decides whether it
should name Saudi Arabia); the People & payroll and AI pages have no screenshots yet (payroll is not on
the demo to capture, and the AI screens were not captured in this session).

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

## Note for the coordinating session

`work/demo-readiness-2026-11-14` still carries the R15 website source; R16 and R17 live on their own
branches. Merge this branch's `website/`, `gateway/` and website release files there when convenient.

## First live attempt (22 November 2026)

The owner ran commit `fdd02d96`. The hosted build matched, then the command stopped at "Candidate route
map differs from the reviewed one" before touching the VM. Cause: after the hero change the manifest was
regenerated without first re-running `node build-routes.mjs`, so it recorded the route map of the
previous build's asset names. Always run `npm run build`, then `node build-routes.mjs` in `gateway/`,
then the `manifest` command, in that order. Corrected in the next commit; nothing went live.

The second attempt (`fb0419cd`) printed nothing and returned: one of the opening checks failed silently,
most likely the 500 MB free-space check, because the stopped first attempt left its build folder in
Cloud Shell (not confirmed). The owner command now says why it stops and first removes folders left
by earlier stopped attempts of this same command (`~/jakh-website-r17-??????`).


The third attempt stopped at the free-space check (268 MB free; Cloud Shell home was 99% full). The owner removed the two R16 run copies (`~/jakh-website-r16-*`, about 600 MB); a Cloud Shell disconnect then ended a run before it reached the VM (checked read-only: nothing copied, R16 healthy). The next run of `7fbedfe2` completed: facts, build and cutover with no failures.
