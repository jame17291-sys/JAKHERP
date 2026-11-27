# Website SEO review — 18 November 2026

Status: **R16 live since 18 November 2026, 18:33:56 UAE (14:33:56 UTC)**. The owner returned
successful build and cutover receipts for source `1e7078ea193296b0d894451f81d9fc650807d001`, image
`sha256:5ffab24e7fa957622fef57d1c82545a1b45b45ad12d25154425cab8e80d22fe5`. Both rehearsal and
gateway checks passed all 68 pages, retained assets and headers with zero failures; ERP login
remained 302. One asset route was added, none removed. R15 remains the rollback parent.
**Do not rerun the shipment or cutover commands below.** Transfer initially remained in progress;
the build guard refused incomplete source before cutover. Once transfer finished, the exact build
verification and owner-run facts/build/cutover passed. See `live-result-summary.json`.

External verification after cutover: all 68 public pages returned HTTP 200, used R16's
`index-B0GVp4EO.js`, and included all four collapsed navigation groups. All 68 were reachable
through HTML anchors from the English homepage. Metadata, language pairs, headings and linked
internal targets passed with no duplicate titles/descriptions or other audited SEO issues.
No new Chrome control was used after the owner requested copy/paste only.

## As prepared

R16 is a
website-only navigation correction requested by the owner: “check jakh.net SEO and make sure
it's updated to best practices”. The remaining preparation notes retain their original scope.

## Findings and fix

All 68 sitemap pages were fetched from jakh.net. Each has a unique title and description,
one H1, self-canonical URL, reciprocal en/ar/x-default alternatives and parseable JSON-LD.
No missing image alt attributes, unknown canonical internal links or broken linked fragments
were found. English Solutions returned HTTP 429 once, then 200 on recheck with correct metadata;
this is recorded as a transient response, not silently counted as a first-pass success.
The live robots file permits ordinary search crawling and declares the sitemap. Cloudflare's
additional AI-training crawler rules were observed and left alone.

The initial HTML only creates dropdown links after interaction. Four URLs (EN/AR UAE requirements
and What's new) therefore had no HTML-link path from the homepage. The shared header now renders
all dropdown anchors at build time and uses the native `hidden` attribute while collapsed.
The public layout, keyboard disclosure/Escape, mobile controls and content are preserved.
The previously published main JS is retained and verified against R15's manifest, with a lossless
gzip sidecar. Existing CSS and vendor names are unchanged. No unsupported product, pricing,
author, review, date, customer or personal-information claims were added.

This follows Google's [crawlable links guidance](https://developers.google.com/search/docs/crawling-indexing/links-crawlable)
and preserves its [localized page guidance](https://developers.google.com/search/docs/specialty/international/localized-versions).
The current [SEO starter guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide)
was reviewed. No keyword stuffing, fabricated ratings, or artificial sitemap lastmod was added.

## Evidence

- Production build: 68 pages. Website tests: 69 passed, zero failures/skips.
- New regression follows real built HTML links from either homepage to all 68 canonical pages.
- Release-controller tests: 15 passed. Unknown parent image and missing navigation are refused.
- Local publication checks: all 68 pages, R15 content expectations, collapsed dropdowns on every
  page, redirects and retained R15 JS passed with no failures.
- Gateway tests: 15 passed; existing optional Nginx/Docker check skipped because its pinned image
  is unavailable locally. Hosted isolated build and gateway checks remain required.
- Chrome: EN/AR homepages at desktop and 390 px; mobile menu/disclosures and keyboard
  opening/Escape checked. Both mobile pages had scrollWidth 390 at viewport 390. No console
  warning/error observed. Temporary viewport override reset.
- Both repositories returned unauthenticated 404 before source publication.

Not verified: Search Console ownership/index coverage, ranking/query/traffic data, Google-selected
canonicals, field Core Web Vitals or Google Rich Results eligibility. PageSpeed API returned quota
429. JSON-LD parse validity does not guarantee rich results; no rating was invented to obtain them.
Three Arabic titles over 65 characters and two descriptions over 170 characters are editorial
review opportunities, not failed Google length limits; no arbitrary truncation was applied.

## Publication — owner runs in Google Cloud Shell

Use the reviewed full commit SHA from this chat. Do not run during another website publication or
server maintenance. The existing source clone is `$HOME/jakh-publish-dcwaWA/source`; if it moved,
set `JAKH_SOURCE` to its current location first. The helper refuses a non-Cloud-Shell host, low
disk space, an existing shipment directory, a live image other than accepted R15, changed
observed identities, removed gateway routes, or a build differing from the reviewed manifest.

```bash
JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
git -C "$JAKH_SOURCE" fetch origin work/website-seo-2026-11-18
git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_seo.sh > /tmp/jakh-website-seo-r16.sh
bash /tmp/jakh-website-seo-r16.sh REVIEWED_FULL_COMMIT_SHA
```

It prepares a clean pinned checkout, builds the shipment, sends it to a new VM folder, collects
fresh facts, performs the isolated image build/checks, then cuts over only the website and checks
all pages through the gateway. The owner enters any SSH passphrase. It does not change ERP,
OPS, a database, credentials or access. Return its result for outside verification before claiming live.

If the controller reports a post-cutover failure, retain the output and use its exact rollback
stage on the VM (not a database restore):

```bash
[ "$(hostname)" = instance-20261015-185136 ] && sudo python3 -B "$HOME/.jakh-releases/website-20261118-r16/source/deploy/release/website_release_r16.py" rollback
```

After successful publication, verify the 68 external pages and new navigation HTML, then update
CURRENT-RELEASE and this handover with the returned live image and receipt. Search Console URL
Inspection and field-performance review still require the site's owner account.
