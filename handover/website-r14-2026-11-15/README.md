# Website R14 — 15 November 2026: live since 16:03 UTC

**Live.** Owner-run cut-over of `e108cfc` (content `4db34ff`) passed at 16:03:53 UTC: 68 pages, the three
R13 assets and three new ones, headers and ERP sign-in (302) through the gateway, 0 failures. Public
checks from outside (87 paths, headers) and a browser look (EN home, AR pricing at 375 px) passed. Image
`sha256:271d592d…`; rollback stays available (`website_release_r14.py rollback`). See
[live-result-summary.json](live-result-summary.json). **Do not run the steps below again.**

Original preparation notes follow.


Website R14 makes jakh.net follow the live R34 ERP. It applies the owner's decisions on
[the website value review](../website-value-review-2026-11-15/README.md): all fixes plus
new pages, UAE-first positioning and the suggested wording. **Nothing is deployed.** The live
site stays website R13 until the owner runs the steps below. The ERP is not touched.

Reviewed website content: **`4db34ff7c7cddf5e43b484b0b09662836eaeb393`**. **Release commit to ship:
`e108cfcb704cefa946ad31ed10b1a6dbd38750b8`** (the same website files plus the release-tool fix below; branch
`work/demo-readiness-2026-11-14`). Identity: `jakh-website-20261115-r14`, folder
`website-20261115-r14`, manifest `deploy/release/website-r14.json` (166 files, 68 pages,
138 redirects, 303 exact gateway routes, route map sha256 `959816fb…671f`).

**First owner run, 15 November 2026:** step 1 (Cloud Shell ship of `4db34ff`) passed:
`build_matches_manifest: true`, 166 files, ship sha256 `92fa2e40…acb8e`. Steps 2-3 at 15:42 UTC:
send and `facts` passed (live website `sha256:d4469b71…`, live R13 assets
`index-QhAqBmuo.css`, `index-q6Iic1z3.js`, `vendor-DWz1WngH.js`, ERP sign-in 302, 4.9 GB free),
then `build` stopped in its isolated rehearsal with `KeyError: '/ar/?r14=ai'`: the rehearsal
fetched pages and `expect_text` paths but not the `expect_absent`-only ones R14 is the first to
use. Nothing live changed (no cut-over; the rehearsal container is removed). Fixed in `e108cfc`
(`checked_paths`); a local build matching the manifest then passed all 87 checked paths and the
header checks with 0 failures. The stopped VM folder is renamed
`website-20261115-r14-stopped-1542` by the retry command below.

## What changes on jakh.net

- **Claims removed** (EN/AR): "consent-based AI reviews" (AI review is not released on the
  demo) and the "Payroll Officer" job title (placeholder preset; JAKH does not run payroll).
  The roles page says "28 ready-to-use job titles".
- **UAE first**: page titles, hero, About and the regional page lead with UAE contractors;
  "Arabic-first teams across the GCC are welcome; Saudi requirements are scoped per project".
  About says "We are choosing our first contracting teams." and "English and Arabic, with
  right-to-left screens, across the product."
- **P6/Jisr**: "Import Primavera P6 or MS Project schedule progress, and labour cost from
  Jisr, through approved file mappings." No live connection is claimed. The Designer PDF
  note moved into a regional-page FAQ.
- **New pages** (`src/capability-pages.jsx`): `/portals/`, `/data-migration/`,
  `/plant-equipment/` (the plant section moved here), `/quality-documents/`, `/whats-new/`
  (owner-confirmed live releases only), each in English and Arabic.
- **Selling**: new hero ("From BOQ to final account. In English and Arabic."), proof strip
  of checkable facts, eight capability cards pointing at real pages, "One price. Every app."
  pricing with worked examples, a demo-page section on what happens after the call, optional
  country and company size on the demo form (server contract unchanged), material lifecycle
  on the Procurement page, portals and 70+ reports on the workflow pages, updated schema
  `featureList`.
- **AI and MCP** (owner request, 15 November 2026): the Platform page has an "AI, within
  your permissions" section in EN/AR. AI connections (MCP) are labelled "Available · set up
  with you" (read-only by default, drafts only through the same import review, never approve,
  post, pay or delete, every call audited, can be switched off; leads can try them on the demo).
  AI review on every screen is labelled "In preparation · not yet released". What's new lists
  AI connections on 26 October 2026; the Data migration page mentions MCP drafts.
- **Owner feedback round** (15 November 2026): closing banners rewritten in plain EN/AR with a
  readable white heading; the homepage shows the AI and MCP section and six fact tiles (28 pre-made
  user access rights, 70+ ready-made reports, 4 outside portals, Excel import checked row by row,
  2 languages, AI connections through MCP).
- **User packs** (owner decisions, 15 November 2026): four rates, $12, $10, $8, $6: up to 10 users at $12 per
  user, Team 25 users $250, Company 100 users $800, Group 250 users $1,500 per month, more than
  250 on request; every app in every pack; the cheaper total always applies. Pricing page, calculator,
  price lines, terms (dated 15 November 2026) and the AggregateOffer schema ($6–$12) follow.
- **Retained**: the live R13 main JS/CSS and vendor chunk (with gzip sidecars) in
  `website/public/assets` and `website/deploy/retained-assets.json`.

- **Screenshots**: the October test-data images are replaced by read-only captures from the
  live demo (owner signed in, 15 November 2026, during R36): estimate, sales order, interim
  certificate, material installation, project control, portfolio health, quality & HSE actions,
  Implementation & Data Centre and Report Builder, with Arabic RTL twins for seven
  (`src/screens.js`). The browser tool returns at most 800 px wide, so the images are 800 px
  (desktop layout captured at 1000–1150 px). The demo interface was switched to Arabic for the
  Arabic captures and back to English afterwards; no record was created or changed. No built page
  references the old images; they stay only as retained assets. The consultant portal image is
  still the earlier genuine capture from `handover/demo-report-coverage-2026-11-14`.

Not in R14: a video, new guides, an English consultant-portal capture, the AI-crawler decision,
the English "CONSTRUCTION DASHBOARDS" label on the Arabic dashboard and the Arabic sentence on the
ERP sign-in page (both ERP side). The founder stays anonymous by the owner's decision.

## Verification (local, 15 November 2026)

- `npm run build`: 68 distinct EN/AR pages. Website tests: 63/63 pass.
- `gateway`: `node build-routes.mjs` (68 pages, 138 redirects, 303 exact routes; an earlier draft said 289);
  15 tests pass, 1 skipped (nginx -t needs the pinned gateway image; not claimed).
- `tests/test_website_r14.py`, `test_website_r13.py`, `test_website_release.py`: 18 run,
  OK, 1 skipped (the historical R13 build check skips on a 68-page build).
- The built server answered 200 for the new pages, the retained R13 assets and the
  query-string variants the manifest uses (`/en/?r14=hero`, `/en/roles/?r14=payroll`).
- Browser (local preview): homepage, Portals, Arabic Data migration, What's new, Pricing and
  Demo pages rendered with no console errors; Arabic homepage at 375 px has no horizontal scroll.
- Publication check: no finding for any R14 file (other sessions' unstaged addon edits were
  reported separately and are not part of this commit).
- Not run: the Docker build in Cloud Shell, the VM rehearsal, cutover or live checks.

## Owner steps

**Publish R14 only after the OPS update with the same user-pack pricing is live**, so a lead never
sees packs on jakh.net and a flat $10 in an OPS quote (owner decision, 15 November 2026).

These commands run in **Google Cloud Shell** and then **on the VM**, never in the Claude app.
Do not run them while an ERP release (R35/R36/R37) or a storage cleanup is running. If you are
still signed in to the VM from another release, type `exit` first.

### Retry after the first stopped build (use this one; it replaces steps 1-3)

Cloud Shell only. It renames the first attempt's Cloud Shell checkout/shipment (suffix `-4db34ff`)
and the stopped VM folder (`website-20261115-r14-stopped-1542`), ships `e108cfcb704cefa946ad31ed10b1a6dbd38750b8`, then runs
`facts` and `build` on the VM. Two passphrase prompts. Then step 4.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && ( set -euo pipefail; JAKH_WEB_REF=e108cfcb704cefa946ad31ed10b1a6dbd38750b8; JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"; JAKH_WEB="$HOME/jakh-website-r14-checkout"; JAKH_SHIP="$HOME/jakh-website-r14-shipment"; git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14; git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_WEB_REF" FETCH_HEAD; test ! -e "$JAKH_WEB-4db34ff"; test ! -e "$JAKH_SHIP-4db34ff"; mv "$JAKH_WEB" "$JAKH_WEB-4db34ff"; mv "$JAKH_SHIP" "$JAKH_SHIP-4db34ff"; git clone --quiet "$JAKH_SOURCE" "$JAKH_WEB"; git -C "$JAKH_WEB" checkout --quiet --detach "$JAKH_WEB_REF"; git -C "$JAKH_WEB" log --oneline -1; python3 -B "$JAKH_WEB/deploy/release/website_release_r14.py" ship --checkout "$JAKH_WEB" --work "$JAKH_SHIP"; gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'set -eu; umask 077; cd ~/.jakh-releases; test -d website-20261115-r14; test ! -e website-20261115-r14-stopped-1542; mv website-20261115-r14 website-20261115-r14-stopped-1542; mkdir website-20261115-r14; tar -C website-20261115-r14 -xzf -; ls website-20261115-r14' < "$JAKH_SHIP/ship.tar.gz"; gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'set -eu; S="$HOME/.jakh-releases/website-20261115-r14/source"; R="$S/deploy/release/website_release_r14.py"; test -f "$R"; git -C "$S" log --oneline -1; sudo python3 -B "$R" facts; sudo python3 -B "$R" build' )
```

### 1. Cloud Shell (prompt ends `@cloudshell`): build, compare and pack (first run; done)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_WEB_REF=4db34ff7c7cddf5e43b484b0b09662836eaeb393
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  JAKH_WEB="$HOME/jakh-website-r14-checkout"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  test ! -e "$JAKH_WEB"
  git clone --quiet "$JAKH_SOURCE" "$JAKH_WEB"
  git -C "$JAKH_WEB" checkout --quiet --detach "$JAKH_WEB_REF"
  git -C "$JAKH_WEB" log --oneline -1
  python3 -B "$JAKH_WEB/deploy/release/website_release_r14.py" ship \
    --checkout "$JAKH_WEB" --work "$HOME/jakh-website-r14-shipment"
)
```

It builds the site with the pinned Node image, stops if anything differs from the reviewed
manifest, and prints the send command. Paste its final lines.

### 2. Cloud Shell: send the package to a new VM release folder

```bash
gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'umask 077 && mkdir ~/.jakh-releases/website-20261115-r14 && tar -C ~/.jakh-releases/website-20261115-r14 -xzf - && ls ~/.jakh-releases/website-20261115-r14' < "$HOME/jakh-website-r14-shipment/ship.tar.gz"
```

You enter the SSH passphrase yourself. If the folder already exists, stop and ask.

### 3. VM (prompt ends `@instance-20261015-185136`): facts and isolated build

```bash
[ "$(hostname)" = instance-20261015-185136 ] && R="$HOME/.jakh-releases/website-20261115-r14/source/deploy/release/website_release_r14.py" && test -f "$R" && git -C "$HOME/.jakh-releases/website-20261115-r14/source" log --oneline -1 && sudo python3 -B "$R" facts && sudo python3 -B "$R" build
```

The first line printed must be the shipped commit (`e108cfc Website release: the rehearsal fetches every path the site checks read` for the retry). `build` makes the new image
FROM the live website image, runs it without a network and requests every page, the retained
assets and the headers. Paste the result.

### 4. VM: publish (only after step 3 passed)

```bash
[ "$(hostname)" = instance-20261015-185136 ] && sudo python3 -B "$HOME/.jakh-releases/website-20261115-r14/source/deploy/release/website_release_r14.py" cutover
```

The cutover installs the reviewed route map (it may only add routes), restarts only the
website, then checks every page, old and new assets, headers and the ERP sign-in through the
gateway. If a check fails after cutover, the same script has a `rollback` stage that restores
the R13 website and route map; ask before using it.

### 5. After publishing

Check jakh.net in English and Arabic: the new hero, Portals, Data migration, What's new,
Pricing (user packs $12/$10/$8/$6, worked examples), the demo form (do not send a fake enquiry) and the
Sign in / OPS / DEMO links. Then record the live identity in `deploy/CURRENT-RELEASE.md`.

## Next

Publish R14 with the steps above. Later screenshot refreshes need the owner signed in to
demo.jakh.net with the in-app browser pane visible; a hidden pane renders JAKH blank.
