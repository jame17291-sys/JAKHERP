# Website R32 — 17 December 2026 (live)

**Live since 2026-12-17 10:12:27Z:** the owner ran the command below with `1e3ed7a104f27822d22e0e003a70716525077c08`;
image `sha256:9a1131e084dc027df3bb569f7fec0f181d9a49d062e2b81203f3488937f35e3c`, 76 pages OK, no failures, ERP login
302, R31 main JS retained, new main JS `index-5Yr-7MJm.js`. Rollback: the R31 image. Do not rerun R32.

Owner, 17 December 2026: "let's work on correction the website and things related to hosting on jakh.net and amend to
this recommendation" (the client onboarding guide's route A: the client opens a Google Cloud billing account in its own
name and pays Google directly; JAKH creates, runs and administers the server on it; server access stays with JAKH; the
client owns its data). After the before-and-after list and a preview: "Install and test", then "Merge and prepare now".

## What R32 is

Branch `work/website-hosting-model-2026-12-17`, from `main` at `5cfba19` (the live R31 source), merged into `main`.

- 13 places, English and Arabic, now describe the JAKH-run server model: pricing hosting section, FAQ, calculator
  note and reference requirements; homepage teaser; About promises; demo and contact panels; implementation step;
  UAE and Saudi readiness lists; Terms intro and hosting section; the pricing search description and offer data; the
  Ask JAKH price and hosting answers. Every change, before and after:
  [docs/website-hosting-wording-2026-12-17.md](../../docs/website-hosting-wording-2026-12-17.md).
- The Terms hosting section is legal text. It adds no licence or no-copying clause, because the 13 JAKH modules are
  still LGPL-3. The owner planned a lawyer review of it and chose to prepare the release before that review.
- R31's main JS retained (`index-D6Y9Cscl.js`, rebuilt byte for byte from `main` at `5cfba19`; hash matches
  `website-r31.json`); R31's CSS `index-BhbUAH1O.css` and vendor chunk `vendor-C35vrKDC.js` are rebuilt unchanged.
- `deploy/release/website_release_r32.py`: the R23–R31 controller with identity `jakh-website-20261217-r32`, parent
  only the live R31 image `sha256:dedb74fd…de2429`, checks for the new hosting wording and the absence of the old
  ("pays the provider directly", "in your own account", "owns the server", …), and R31's still-valid checks (title,
  footer, organisation, 45 minutes, contact email, partner page and header kept).
- `deploy/release/website-r32.json`: 76 pages, 160 redirects, 273 files (R31's 272, all kept, plus the new main JS);
  server files and runtime packages unchanged from R31.
- `tests/test_website_r32.py`; `tests/test_website_r31.py` now leaves the current-build gate to R32.

## Checks (17 December 2026, cloud session)

- Website build: 76 pages; `node --test tests/*.test.mjs scripts/*.test.mjs server/*.test.mjs`: 118 pass.
- Gateway: build-routes and check-release-map tests 19 pass; the generated map equals `website-r32.json`.
- `python3 -m pytest tests/test_website_*.py`: 76 pass, 11 skipped (older build gates).
- No browser check (no browser in the cloud session). A static preview of the pricing and terms pages was shown to the owner.

## Owner command (Cloud Shell)

Use the full SHA of the `main` commit that merged this work.

    eval "$(ssh-agent -s)"; ssh-add ~/.ssh/google_compute_engine; S="$HOME/jakh-publish-dcwaWA/source"; git -C "$S" fetch origin main && git -C "$S" show FETCH_HEAD:deploy/release/run_website_r32.sh > /tmp/r32.sh && bash /tmp/r32.sh <merged main commit SHA>

It prints four numbered steps and ends with "R32 command finished." Rollback after cut-over: the engine's
`rollback` stage restores the R31 image.

## Still open

- Lawyer review of the Terms hosting section; closed licence before the first client.
- `deploy/CUSTOMER-SERVER-RUNBOOK.md` still creates the project in the client's own account; it is not on jakh.net
  and was not changed.
