> **Status 16 December 2026: LIVE.** Cutover 08:26:18Z, image `sha256:dedb74fdeba40a39accd4020b779029ab7b4bc8ee79396c1532b5c8e86de2429`,
> 76 pages OK, no failures. Rollback image: R30 `sha256:8ba4bbd84d70df1100ddb7e4b02dbf42f35d66293ddf433929adade1101c4492`.

# Website R31 — 15 December 2026 (prepared, not live)

Owner, 15 December 2026: "Company name JAKH enterprises"; "Regarding hosting, i want the customer to be in charge of
it ... you can put references storage, speed and location etc etc for the host"; "Being found is a disaster, fix it,
be aware the JAKH shouldnt be the search word". The website part of the owner's fix list of the same day rides along.

## Why R31 and not R23

The R23 prepared from `main` (`deploy/release/run_website_search_hosting.sh`, commit `de09ea06`) stopped on the VM at
19:36:57 UTC in its first stage: the live website image was not R22. The owner's read-only checks showed:

- live website image `sha256:8ba4bbd84d70df1100ddb7e4b02dbf42f35d66293ddf433929adade1101c4492`, named in
  `~/.jakh-releases/website-20261203-r30/build.receipt.json` and `cutover.receipt.json`;
- release folders `website-20261203-r23` to `-r30` on the VM: the partner programme and Ask JAKH releases from
  `work/website-partners-2026-12-03` (tip `bfa2acff`), never merged into `main`.

Nothing changed on the VM except `~/.jakh-releases/website-20261215-r23` (an earlier upload, renamed
`website-20261215-r23.old-191452`) and a new `website-20261215-r23` upload; neither was built or used.

## What R31 is

Branch `work/website-r31-search-hosting-2026-12-15`, from `bfa2acff` (the R30 source: a local build of it matches all
270 files and the chat knowledge of `deploy/release/website-r30.json`).

- Website source changes from `main` (`git diff ca537bc de09ea0 -- website`, without `main`'s R21/R22 asset copies):
  titles and descriptions, JAKH Enterprises, the pricing `#hosting` reference requirements, 45-minute demos, the
  contact email and the likely-spam check (fix list).
- Conflicts kept both sides: the footer keeps "Partner programme" and reads "© 2026 JAKH Enterprises."
- Ask JAKH: the price and hosting answers say the customer holds the hosting account and pays the provider (link to
  `/en/pricing/#hosting`); the demo answers say 45 minutes. The partner commission rules say "hosting costs" (was
  "Google hosting costs"). The chat knowledge replaces email addresses with "the email on the contact page".
- R30 main JS/CSS retained (`index-BzAgzLGQ.js`, `index-gFo9swU6.css`); the vendor chunk is rebuilt unchanged.
- `deploy/release/website_release_r31.py`: the R23–R30 controller with identity `jakh-website-20261215-r31`, parent
  only the live R30 image, and extra checks (new titles, footer, organisation, hosting, 45 minutes, contact email,
  partner page and header kept; no "paid directly to Google", "30-minute", "Google hosting costs" or old footer).
- `deploy/release/website-r31.json`: 76 pages, 160 redirects, 272 files (R30's 270, all kept, plus the new main JS
  and CSS); server files `chat.mjs` and `enquiries.mjs` changed, runtime packages unchanged.

Spam check note: the live OPS (CRM) intake ignores the new `spamReasons` field, so a flagged enquiry is filed as a
normal one until a CRM release with the Spam list goes live; the email fallback still marks its subject.

## Checks (15 December 2026, cloud session)

- Website build: 76 pages; `node --test tests/*.test.mjs scripts/*.test.mjs server/*.test.mjs`: 118 pass.
- Gateway: build-routes and check-release-map tests 19 pass; the generated map equals `website-r31.json`.
- `python3 -m pytest tests/test_website_*.py`: 71 pass, 10 skipped (older build gates).
- No browser check (Playwright's browser download is blocked in the cloud session).

## Owner command (Cloud Shell)

    eval "$(ssh-agent -s)"; ssh-add ~/.ssh/google_compute_engine; S="$HOME/jakh-publish-dcwaWA/source"; git -C "$S" fetch origin work/website-r31-search-hosting-2026-12-15 && git -C "$S" show FETCH_HEAD:deploy/release/run_website_r31.sh > /tmp/r31.sh && bash /tmp/r31.sh <reviewed commit SHA>

It prints four numbered steps and ends with "R31 command finished." Rollback after cut-over: the engine's
`rollback` stage restores the R30 image.

## Still open

- `main` is behind the live website (R23–R31 are not in it). Merging the partner branch and this branch into `main`
  is the owner's decision; until then, never prepare a website release from `main`.
