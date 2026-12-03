# Website R22: jakh.net answers unknown addresses itself — 3 December 2026

**Status: LIVE since 3 December 2026, 16:39 UTC.** Commit `b70e33b3fc85e28cfa3c3d8a96541021f43ed274`, website image
`sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697`, parent R21
`sha256:0c8338e834958288ac5e3b1e592e6c7e2725b7b78e27b58d2bd497a87bb19869` (kept for rollback), route map
`4adf3f23…851ba93` (five lines added). Owner run and outside check below.

Owner, 3 December 2026: "check SEO for jakh.net and fix anything required".

## The check (live jakh.net, 3 December 2026, from Claude's sandbox)

- All 72 sitemap pages: 200, server-rendered (268 to 1,619 words, median 626), one H1, no skipped heading level, unique titles and
  descriptions, self canonical, EN/AR/x-default pairs that match the sitemap, `lang`/`dir` right, no noindex, Open
  Graph/X tags, valid JSON-LD, image alt text and sizes, the R21 site icon. R21 is fully live.
- 132 internal links, images and icons: all 200. `http://` → `https://` 301; `/` → `/en/` 308; missing trailing
  slash and `index.html` → 308 to the page; query strings keep the page's canonical.
- robots.txt: Cloudflare's managed AI-training block plus the site's rules; search allowed; names the sitemap.
- Small items left as they are: five descriptions are 166–171 characters (Google may shorten them) and one Arabic
  title is 66 characters; the sitemap has no `lastmod` dates. `www.jakh.net` has no DNS record (the site is jakh.net).
- **Found:** every address the website does not serve answered a 302 to `demo.jakh.net` (`/humans.txt`,
  `/.well-known/security.txt`, `/favicon.ico`, mistyped links). Search engines treat such answers as soft 404s or
  duplicates, and a visitor lands on an ERP sign-in. Under `/en/` and `/ar/` the 404 was the bare text "Page not found.".

## Changes

- **Route map** (`gateway/build-routes.mjs`): after the exact public routes and the locale/download rules, the
  ERP's own paths keep their 302 to the demo: the first path segments of the routes declared by the 166 installed
  modules (`ERP_PATH_PREFIXES`, 61 entries: `/web`, `/odoo`, `/my`, `/mail`, `/report`, `/websocket`, `/jakh`,
  `/portal`, `/survey`, `/payment`, …) and every `/<module>/static/` file, so old ERP links and e-mails still work.
  Then one catch-all sends every other path to the website. The map only adds lines (the release refuses otherwise).
- **404 page** (`website/public/404.html`, `public/assets/not-found.css`): English and Arabic, `noindex, follow`,
  links to Home, Platform, Pricing, Resources, Contact and Sign in in each language, the site icon; no script and no
  inline style (the page security policy is unchanged). Answered with status 404, `no-store`, `X-Robots-Tag: noindex`.
- **`/favicon.ico`**: the JAKH icon at 16, 32 and 48 px (`website/scripts/render-favicon.mjs`).
- **Server** (`website/server/index.mjs`): serves only public files (pages, downloads, `robots.txt`, `sitemap.xml`,
  `favicon.ico`, `/assets/`, `/licenses/`); anything else in the build (the route manifest, `404.html`) gets the 404.

## Checked locally

| Check | Result |
| --- | --- |
| Build vs live R21 (`website-r21.json`) | identical except the three new files: `404.html`, `assets/not-found.css`, `favicon.ico` |
| Route map in real nginx (1.24, same `map` as the gateway) | pages, `robots.txt`, `sitemap.xml`, `favicon.ico`, assets, downloads, `/api/enquiries` → website; `/web/login`, `/my/orders`, `/odoo/…`, `/mail/view`, `/report/…`, `/websocket`, `/jakh/…`, `/<module>/static/…`, `/.well-known/…`, `/s/…`, `/logo.png` → ERP; `/humans.txt`, `/anything`, `/webx`, `/my-account`, `/site-routes.json`, `/EN/pricing/` → website |
| Website server with the build | unknown and private paths: 404 with the page, `noindex`, `no-store`, the page security policy; `/favicon.ico` 200 `image/x-icon` |
| Browser (Chromium) 1440 px and 375 px | both languages readable, Arabic right to left, no sideways scroll, styles and icons load |
| Tests | website 79 (4 new in `tests/seo-r22.test.mjs`); gateway 19, 1 skipped (pinned nginx image); release tooling (`tests/test_website_r22.py`, 7) and the portable suite pass except the full-history check (shallow local clone) |

Not checked: the hosted build and the live gateway (the command checks both, with rollback), and what search engines
show (they update as they recrawl).

## To put it live (Google Cloud Shell, about 10 minutes; jakh.net stays up)

    JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
    git -C "$JAKH_SOURCE" fetch origin work/website-r22-not-found-2026-12-03
    git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_not_found.sh > /tmp/jakh-website-r22.sh
    bash /tmp/jakh-website-r22.sh b70e33b3fc85e28cfa3c3d8a96541021f43ed274

It refuses anything but the live R21 image, builds and checks the site in isolation (pages, icon, `favicon.ico`, the
404 page), then installs the route map, checks that `/web/login`, `/my/orders`, `/odoo`, a report, a module file
and `/websocket` still go to the demo, switches the website and checks every page and the 404 page through the
gateway. On any failure it says to run `rollback`, which restores the previous map and website.

## Owner run (3 December 2026)

- Three Cloud Shell builds each matched the manifest (`build_matches_manifest: true`). The first stopped when the SSH
  passphrase was not accepted; the second copied the release to the VM (`~/.jakh-releases/website-20261203-r22`,
  folder times 12:00–12:08 UTC) and ended before the VM stages; the third stopped silently because that folder
  already existed. No release step had run; R21 stayed live.
- 16:36 UTC, read-only check: live image R21, no R22 image, the copy at `b70e33b3`, no receipts.
- 16:37–16:39 UTC, the VM stages from that copy, run as `systemd-run --unit=jakh-website-r22 --setenv=SUDO_USER=…` so a
  Cloud Shell disconnect cannot stop them: facts (15.5 GB free, ERP sign-in 302), build (image `c67dc887…`, rehearsal
  72 pages and the new checks, no failures, 5 routes added), cutover 16:39:03 (72 pages, assets, 404 page, favicon and
  the ERP paths through the gateway, no failures).
- Outside check from Claude's sandbox at 16:40 UTC: `/humans.txt`, `/anything`, `/en/no-such-page/`,
  `/site-routes.json`, `/404.html` → 404 with the JAKH page (`noindex`, `no-store`); `/favicon.ico` 200
  `image/x-icon`; `/web/login`, `/my/orders`, `/odoo`, `/mail/view`, `/report/…`, `/websocket`, `/jakh/help/training`,
  `/<module>/static/…`, `/s/…`, `/.well-known/…` → 302 to demo.jakh.net; all 72 sitemap pages unchanged in status,
  title, description, canonical, language pairs, H1, robots, sharing image, data and icons; 132 links, images and
  icons 200.
- For the next website release: run its VM stages through `systemd-run` as above, so they survive a Cloud Shell
  disconnect.

## After it is live

1. `https://jakh.net/anything` shows the JAKH "Page not found" page; `https://jakh.net/web/login` still opens the
   demo sign-in; `https://jakh.net/favicon.ico` shows the J icon.
2. Google Search Console (owner account): owner, 3 December 2026, after R22: "done", using Claude in Chrome on the
   owner's computer with these steps: Domain property `jakh.net` verified through Cloudflare (a TXT record; no other
   DNS change), `sitemap.xml` submitted, indexing requested for `/en/` and `/ar/`. Owner's report; not checked from
   Claude's sandbox (no access to the account, and its DNS lookups are unreliable). Over the following weeks, check
   the indexed-page count (72 expected) and the "Not found (404)" report. Bing: owner, 3 December: not wanted.
