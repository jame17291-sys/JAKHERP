# Quotation, order and invoice PDFs: native documents print again — 1 December 2026

**Status:** source fix and owner-run release controls prepared on branch `work/native-pdf-2026-12-01`.
**Not deployed.** demo.jakh.net is unchanged until the owner runs the steps below.
**Independently re-checked on the exact pinned Odoo nightly (1 December 2026):** every standard document printed
through the separate PDF service, portal and Download button give PDFs, 0 failures in 701 native tests — see
[independent-check-2026-12-01.md](independent-check-2026-12-01.md).

## What the owner saw

Printing a quotation on demo.jakh.net failed in both places:

- **CRM / Sales → Print:** a yellow notice "Unable to find the PDF engine on this system. The report will be
  shown in html", then an HTML preview. On a phone the description column was one letter wide.
- **Customer portal → Download:** an error page "422: Unprocessable Entity — Unable to find the pdf engine on
  this system. The PDF can not be created."

## Why

The hardened ERP image has no wkhtmltopdf, by design. PDFs are printed by the separate sandboxed Chromium
service (`deploy/pdf/README.md`), but `jakh_operations/models/pdf_renderer.py` sent only the governed JAKH
reports (construction control, cash forecast, CVR, month-end pack, WIP, client certificate) to it. Every
native document — quotations, sales orders, invoices, purchase orders, delivery slips — still asked for
wkhtmltopdf, so the web client fell back to the HTML preview and the portal answered 422.

## The fix (one file: `addons/jakh_operations/models/pdf_renderer.py`)

- When wkhtmltopdf is missing and the PDF service (or, in development, a local Chromium) is available, every
  qweb-PDF report prints through the sandboxed browser, and the web client's PDF status is `ok`, so **Print
  downloads a PDF**. An installed wkhtmltopdf, or a report with its own engine, is left alone.
- Native documents keep their own look: the report's compiled stylesheet (Bootstrap grid, report tables,
  company layout) is inlined after removing anything that could load a resource (imports, web fonts, non-data
  `url()`, CSS escapes). Fonts fall back to the installed Noto/DejaVu sans fonts. The letterhead header and
  "Page x / y" footer repeat on every page.
- Direction follows each record's print language (an English quotation for a client with an Arabic name stays
  left-to-right; Arabic quotations are right-to-left).
- Several records print together (up to 100, in batches of the service's 20); the merged PDF marks where each
  record starts, so posted invoices are still saved one PDF per invoice.
- Phone HTML preview: the line table scrolls sideways instead of squeezing the description (screen only;
  printing is unaffected).
- The governed JAKH reports, their access checks and their stylesheet are unchanged. No module version,
  view, translation, menu or database record changes. `jakh_branding` is not touched (the live server carries
  the 30 November Training Library overlays of that module, which are not in Git).

## Checked (synthetic local copy, 1 December 2026)

Environment: upstream Odoo 20.0 source at commit `65028bb` (12 October 2026, the date of the pinned nightly;
the nightly archive host is blocked from this workspace, so it is not byte-identical), PostgreSQL 16, the JAKH
addons from this branch, and `pdf_service.py` run as a separate non-root process with its token, exactly as
in production (sandbox on, no `--no-sandbox`).

| Check | Result |
| --- | --- |
| Quotation EN, quotation AR (right-to-left), English quotation for an Arabic-named client, posted invoice | valid PDFs, 1 page each, words wrap normally, totals correct |
| 46-line quotation; two quotations printed together | 6 and 7 pages; the pair is split back into one PDF per quotation |
| Customer portal download (`/my/orders/<id>?report_type=pdf&download=true`) | 200 `application/pdf`; wrong access token 303; signed-out report URL 303 |
| Signed-in `/report/download` (the Print button's call), invoice in Arabic | 200 `application/pdf` |
| Real web client on an iPhone 13 viewport: quotation → gear → Print → Quotation | downloaded `Quotation - S00001.pdf` |
| HTML preview on an iPhone 13 viewport | before: description one letter per line; after: readable, table scrolls |
| Native tests `TestJakhOfflinePdf` (11: 6 new or rewritten), `jakh_portal` (84) | all pass |
| `jakh_core`, `jakh_operations`, `jakh_portal`, `jakh_branding` suites (620 tests) | same 31 failures/errors with and without this change: modules not installed in the local copy (estimates, resources, access presets); none involves PDFs |
| Portable tests (`tests/`) | same pre-existing failures as `main`, plus none; Arabic catalogue test passes |
| Overlay build script, dry run on a simulated runtime | replaces the one file with the runtime's import spelling, updates the runtime manifest and receipt, refuses a second run |

Not checked: the live VM, the exact pinned nightly, GitHub CI (Actions jobs are not starting: the account's
billing/spending limit), other company document layouts' decorative shapes (hidden in the header), icon fonts
(not embedded). **Visual acceptance on demo.jakh.net is still to be done after the release.**

## Release (owner-run, Google Cloud Shell → VM)

`release-controls/` follows the 30 November learning-library rollout exactly (same reviewed controller
`/opt/jakh-designer-renderer-20261125/rollout.py`, reset helpers, Training Library media mount, offsite backup
gate, isolated rehearsal, new nightly golden, automatic rollback), with three differences: the image changes
one file, no module is upgraded, and the parent app's PDF service wiring (setting, network, `/health`) is
checked before anything changes. It refuses unless the live app is `jakh-demo-r47-learning-library-live`
(release `jakh-demo-20261130-learning-library`), the file in the image is the reviewed parent, and at least
5 GB is free (28 November brief). Not between 21:00 and 22:40 UTC (nightly reset at 22:00 UTC).

| File | SHA-256 |
| --- | --- |
| `.dockerignore` | `7234806c2d4a93fdc7082bedf611a533ee60f08c6adb387fe88d66d77aeb7f62` |
| `Dockerfile` | `97945007d42fd8b5cd358e750cae84ac6428f7b42b6e345f3c9add55f88b598c` |
| `erp-overlay.py` | `66bdf2e16193adf2d030b14abb5aa1fb7e25fa74f8965b56259ead89b12d2e7e` |
| `erp-rollout.py` | `39e99ff5ae9c272b6d412186e46ae72d45978582b474d49d03ee9fc906f8df93` |
| `pdf_renderer.py` (identical to the addon file) | `3e0ad3853b7dac99e97266dfc492c359ea39616c503935e74ae76f33de96a8cd` |
| `media-manifest.json` (the live 30 November manifest) | `997687143fcdaaad81341265b52c8ce6fe96372b8bffacf1821a1ec7b9e34ee3` |

All blocks run in **Google Cloud Shell** (prompt `jame17291@cloudshell`), one at a time, as for R42. Type `exit` first
if still logged in to the VM. **Not between 21:00 and 22:40 UTC.** After each block, paste the last lines back and
wait for them to be read before the next block. If Cloud Shell disconnects, the step keeps running on the VM: check
it with the status block at the end; do not start it again.

### Step 1 — copy the reviewed files to the VM and run the read-only check (about 2 minutes, changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=ae3e4f486c952433227cff063749e4ae455acc76
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin work/native-pdf-2026-12-01
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" archive --format=tar.gz -o "$HOME/native-pdf-20261201.tgz" "$REF:handover/native-pdf-2026-12-01/release-controls"
  gcloud compute scp "$HOME/native-pdf-20261201.tgz" jame17291@instance-20261015-185136:/tmp/native-pdf-20261201.tgz \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    D=/opt/jakh-native-pdf-20261201
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/native-pdf-20261201.tgz -C $D
    printf "%s\n" \
      "7234806c2d4a93fdc7082bedf611a533ee60f08c6adb387fe88d66d77aeb7f62  .dockerignore" \
      "97945007d42fd8b5cd358e750cae84ac6428f7b42b6e345f3c9add55f88b598c  Dockerfile" \
      "66bdf2e16193adf2d030b14abb5aa1fb7e25fa74f8965b56259ead89b12d2e7e  erp-overlay.py" \
      "39e99ff5ae9c272b6d412186e46ae72d45978582b474d49d03ee9fc906f8df93  erp-rollout.py" \
      "3e0ad3853b7dac99e97266dfc492c359ea39616c503935e74ae76f33de96a8cd  pdf_renderer.py" \
      "997687143fcdaaad81341265b52c8ce6fe96372b8bffacf1821a1ec7b9e34ee3  media-manifest.json" \
      | sudo sh -c "cd $D && sha256sum -c"
    sudo systemd-run --unit=jakh-native-pdf-inspect --collect --wait --working-directory=$D \
      /usr/bin/python3 -B erp-rollout.py inspect || true
    sudo journalctl -u jakh-native-pdf-inspect --no-pager -n 25 -o cat; df -h / | tail -1; date -u
  '
)
```

Good: six `: OK` lines, then `JAKH_NATIVE_PDF_PREFLIGHT {...}` with `"pdf_service": {"ok": true, "browser": true}` and
`free_bytes` above `minimum_bytes`, and no `Traceback`. Anything else (for example `AssertionError`, or
`Insufficient free disk`): stop and paste it.

### Step 2 — fresh off-VM backup with a restore check (about 10–20 minutes, the demo keeps running)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-native-pdf-backup --collect --wait --working-directory=/opt/jakh-native-pdf-20261201 \
      /usr/bin/python3 -B erp-rollout.py backup || true
    sudo journalctl -u jakh-native-pdf-backup --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_NATIVE_PDF_BACKUP_VERIFIED {...}` and no `Traceback`.

### Step 3 — build and rehearse on an isolated copy (about 15–30 minutes, the live demo is not changed)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-native-pdf-prepare --collect --wait --working-directory=/opt/jakh-native-pdf-20261201 \
      /usr/bin/python3 -B erp-rollout.py prepare || true
    sudo journalctl -u jakh-native-pdf-prepare --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_NATIVE_PDF_REHEARSAL {"quotation": "S…", "document_bytes": …, "css_bytes": …}` and no `Traceback`. This builds the new image (one file changed), lays out a real demo quotation on the copy and saves a new nightly golden for the new image.

### Step 4 — go live (about 3–5 minutes; the demo is unavailable for about 1–2 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-native-pdf-promote --collect --wait --working-directory=/opt/jakh-native-pdf-20261201 \
      /usr/bin/python3 -B erp-rollout.py promote || true
    sudo journalctl -u jakh-native-pdf-promote --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_NATIVE_PDF_LIVE {"release": "jakh-demo-20261201-native-pdf", "app": "jakh-demo-r47-native-pdf-live", "pdf_service": {"ok": true, "browser": true}}`. If it fails, it puts the learning-library app and the nightly pointer back by itself; paste the lines.

### Only if needed — return to the previous version (about 2 minutes)

After a successful Step 4, if printing or anything else misbehaves: run the Step 4 block with each `promote` replaced by
`rollback` (three places). It brings back `jakh-demo-r47-learning-library-live`; the database is unchanged by this
release, so nothing else needs restoring.

### Status, if Cloud Shell disconnected (read-only)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    systemctl list-units --all --no-legend "jakh-native-pdf-*"
    sudo journalctl -u "jakh-native-pdf-*" --no-pager -n 20 -o cat; date -u
  '
```

## After the release

1. Signed in, EN and AR: open a quotation → Print → Quotation; a PDF downloads. Print one invoice and one
   governed report (e.g. Cost-value reconciliation) as well.
2. On a phone: the customer link of a quotation → Download; a PDF opens.
3. Record the receipt in `deploy/CURRENT-RELEASE.md` and `START-HERE.md`.
4. Retention (28 November brief): the rehearsal adds one golden copy; keep only the newest two, archive-first.
