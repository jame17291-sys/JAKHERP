# Website R15 — LIVE since 16 November 2026, 09:42 UTC

**Live.** Owner-run cut-over of `b1074fe` passed at 09:42:14 UTC: image
`sha256:cd41c6fa588bb2b169032146bb4d4cc047df94e04f2c3976119dd927dee6b714` built FROM the R14 image,
55 routes added (none removed), 68 pages, three retained R14 assets and three new ones, headers and the
ERP sign-in (302) through the gateway: 0 failures. Outside checks (68 pages, 39 expected and 14 removed
texts, assets, no "Odoo") and EN/AR desktop and 375 px views passed. The first Cloud Shell run (07:58 UTC)
never reached the VM and a resume (08:12) stopped before facts; a file-by-file size check matched the
package before facts and build at 09:39. Rollback (`website_release_r15.py rollback`) was not used.
[Live result](live-result-summary.json). **Do not rerun these steps.**

## As prepared (15 November 2026)

Owner-approved changes to jakh.net after R14 went live (16:03 UTC); the owner approved the homepage
and R15 ("yes apply it"). Reviewed commit `b1074fe28fa1c07d3f982d40cadd4534c2008d83` on
`work/demo-readiness-2026-11-14` (site content from `8926d3e`; `b1074fe` only rewords source comments
and adds the platform-name test, built files identical), release
`jakh-website-20261115-r15`, folder `website-20261115-r15`, manifest
`deploy/release/website-r15.json` (221 files, 68 pages, 138 redirects, 358 exact gateway routes,
route map sha256 `81881f0b…ca66`). Same guarded website-only controller as R14, including the
`e108cfc` rehearsal fix. The ERP, OPS and pricing are unchanged; pack figures still mirror OPS.

## What changes on jakh.net

- **Homepage** (owner: "too long, redesign it based on best practice for ERP softwares"): five
  sections instead of nine, 2,459 px tall at desktop width (R14: 7,111 px); hero with "Request a
  demo" and "Take the product tour" and one product visual; checkable facts (28 pre-made user
  access rights, 70+ reports, Portals for the four parties, Easy migration, AI + MCP in the owner's
  short wording); four outcome pillars with an "Also included" line (incl. Multi-company); the
  user-pack pricing teaser; one closing call to action. No form on the homepage; the long
  sections already live on Platform, Solutions, Resources and Request a demo.
- **AI review** is shown as released in checks-only mode (ERP R38): fixed checks, no AI model,
  nothing leaves the system, read-only, off until an administrator switches it on. The AI summary
  stays "optional, later, set up with you". What's new lists it on 15 November.
- **Screenshots**: 13 screens recaptured at 2x from the live demo in English and Arabic (52 WebP
  files, 2560 and 1280 px, `srcset`), including the English consultant portal. Old R14 images,
  R14's main JS/CSS and its vendor chunk stay as retained assets (fetched from jakh.net, hashes
  match the R14 manifest), so cached pages keep working.
- **Multi-company** section on the Platform page (claims follow the native multi-company tests).
- **Footer**: only About, Privacy and Website terms (everything else is in the top menus); price
  line "From $12 down to $6 per user per month".
- **All 68 EN/AR pages reviewed** by four reviewers and corrected: one name per thing (estimate,
  Request a demo, sample cost report, Take the product tour), no repeated paragraphs on the
  solution pages, plain wording, What's new as customer release notes, privacy notice now lists
  Cloudflare Web Analytics and every demo-form field, Terms no longer imply payroll, shorter guide
  titles, Arabic job titles and terms matching the ERP (`ar.po`), correct Arabic number agreement.
- **No platform name anywhere** (owner decision, 15 November 2026): three third-party platform
  documentation citations were removed from the guides; built output, served files and all 26
  screenshots (read with on-device text recognition) contain no platform name, and
  `website/tests/platform-name.test.mjs` fails if it appears in any built file or website source.

## Verification (local, 15 November 2026)

- `npm run build` (68 pages) and `node --test tests/*.test.mjs scripts/*.test.mjs server/*.test.mjs`:
  68/68 pass, including new checks for the five-section homepage, the AI status, every
  screenshot's 1x/2x files (pixel sizes from the WebP header, < 400 KB) and `srcset` on every page.
- `gateway`: `node build-routes.mjs` (68 pages, 138 redirects, 358 exact routes) and its tests
  (15 pass, 1 skipped as before).
- `tests.test_website_r15/_r14/_r13/_release`: 23 OK, 2 skipped (historical R13/R14 build checks).
- The manifest's checks against the local production server (`npm start`): all 68 pages 200,
  39 expected texts, 14 forbidden texts, the security headers, R14's retained JS/CSS/vendor and
  images 200, 52 screenshot files served; every R14 manifest file is still in R15.
- Real Chrome at device scale 1 and 2: the browser picks the 1280 px file on 1x and the 2560 px file
  on 2x screens; no screenshot is shown wider than 1280 CSS px. Desktop and 375 px EN/AR checked,
  no horizontal scroll, no console errors.
- Publish check clean on all 88 files; both GitHub repositories answered 404 (private).

## Owner steps

Run only when no ERP release (for example R39) or storage cleanup is running. These commands run
in **Google Cloud Shell**, then **on the VM**, never in the Claude app. If you are still signed in
to the VM from another release, type `exit` first.

### 1. Cloud Shell (prompt ends `@cloudshell`): ship, send, facts and isolated build

One block, as the R14 retry that worked. It checks free space, refuses if any R15 folder already
exists, builds and compares with the reviewed manifest, sends the package to a new VM folder, then
runs `facts` and `build` there. Two passphrase prompts.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && ( set -euo pipefail; df -h "$HOME" | tail -1; JAKH_WEB_REF=b1074fe28fa1c07d3f982d40cadd4534c2008d83; JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"; JAKH_WEB="$HOME/jakh-website-r15-checkout"; JAKH_SHIP="$HOME/jakh-website-r15-shipment"; git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14; git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_WEB_REF" FETCH_HEAD; test ! -e "$JAKH_WEB"; test ! -e "$JAKH_SHIP"; git clone --quiet "$JAKH_SOURCE" "$JAKH_WEB"; git -C "$JAKH_WEB" checkout --quiet --detach "$JAKH_WEB_REF"; git -C "$JAKH_WEB" log --oneline -1; python3 -B "$JAKH_WEB/deploy/release/website_release_r15.py" ship --checkout "$JAKH_WEB" --work "$JAKH_SHIP"; gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'set -eu; umask 077; cd ~/.jakh-releases; test ! -e website-20261115-r15; mkdir website-20261115-r15; tar -C website-20261115-r15 -xzf -; ls website-20261115-r15; df -h / | tail -1' < "$JAKH_SHIP/ship.tar.gz"; gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'set -eu; S="$HOME/.jakh-releases/website-20261115-r15/source"; R="$S/deploy/release/website_release_r15.py"; test -f "$R"; git -C "$S" log --oneline -1; sudo python3 -B "$R" facts; sudo python3 -B "$R" build' )
```

The commit line printed (twice) must be
`b1074fe Website R15: name no underlying platform anywhere, with a regression test`.
If Cloud Shell has less than about 300 MB free on `$HOME`, stop and ask before deleting anything.
`build` makes the new image FROM the live website image, runs it without a network and requests
every page, the retained assets and the headers. Paste the result.

### 2. VM (prompt ends `@instance-20261015-185136`): publish, only after step 1 passed

```bash
[ "$(hostname)" = instance-20261015-185136 ] && sudo python3 -B "$HOME/.jakh-releases/website-20261115-r15/source/deploy/release/website_release_r15.py" cutover
```

The cutover installs the reviewed route map (it may only add routes), restarts only the website,
then checks every page, old and new assets, headers and the ERP sign-in through the gateway. If a
check fails after cutover, the same script's `rollback` stage restores the R14 website and route
map; ask before using it.

### 3. After publishing

Check jakh.net in English and Arabic on a phone and a desktop: the five-section homepage and its
sharp product image, the AI + MCP tile (opens Platform → AI), Platform (multi-company, AI review
"Released · checks only"), Pricing (packs $12/$10/$8/$6), What's new, the demo form (do not send a
fake enquiry) and the Sign in / OPS / DEMO links. Then record the live identity in
`deploy/CURRENT-RELEASE.md` and this folder.

## Open items (not in R15)

- Privacy and Terms lack the operating entity's name, enquiry-email retention, governing law,
  liability and website-content-use wording: owner or legal to supply; nothing was invented.
- Demo company names: since ERP R39 (16 November 2026, 04:23 UTC) company 1 is "Sandstone Fit-Out LLC"
  and company 2 "Sandstone Contracting LLC", pinned by the ERP startup guard and kept by the nightly
  golden copy. Never rename them by hand. The screenshots show only the active company.
- Recapture method for later releases: `website/scripts/capture-demo-screens.mjs` (Chrome DevTools,
  owner signs in to the capture window) and `website/scripts/encode-screens.py`; see `website/AGENTS.md`.
