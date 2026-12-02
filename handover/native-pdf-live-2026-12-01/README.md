# Quotation, pro forma, order and invoice PDFs on the live R47 runtime — 1 December 2026

**Status:** corrected release prepared and checked on branch `work/native-pdf-live-2026-12-01`, release files pinned to
`50161defd701c9621d3abb8ce74923e8acebf47a`. **Not deployed.** demo.jakh.net is unchanged until the owner runs the steps below.

## Why a second preparation

The fix itself (print every standard document through the sandboxed PDF service when wkhtmltopdf is missing) was
prepared on `work/native-pdf-2026-12-01` against Git `main`. The owner ran its Steps 1 and 2 (passed; off-VM backup
restored at 18:23 UTC: 78 users, 2 companies, 166 modules) and Step 3, whose image build **stopped safely** at 18:25 UTC
(`image-build failed, exit 1`): the overlay refused to replace `pdf_renderer.py` because the live file is not Git
`main`'s.

The live R47 learning-library runtime is built from `handover/2026-11-26-laptop-continuity` (`f33dae9`,
`jakh_operations` 20.0.6.29.2), about 360 files ahead of `main` (20.0.6.25.1). Its `pdf_renderer.py`
(sha256 `5d023eb1…`, `35b49afa…` with the runtime's `jakh_erp` imports) moves the governed reports' source-access
check into `_jakh_check_pdf_source_access`, which `jakh_designer` overrides, and only sends `qweb-pdf` reports through
the governed download. Replacing it with `main`'s file would have broken Designer PDF access. The guard did its job.

## The fix on the live source (this branch)

- `addons/jakh_operations/models/pdf_renderer.py` and its test file: a clean three-way merge of the fix into the live
  20.0.6.29.2 file (base: `main` `62dc109`). The live access hook and `report_action` guard are kept; the native
  document printing is added unchanged (see `handover/native-pdf-2026-12-01/README.md` on `work/native-pdf-2026-12-01`
  for what it does).
- `release-controls/`: the same reviewed controls as the first attempt, with two changes: the overlay accepts only the
  live parent file above and ships the merged file; the rollout keeps its state in a fresh folder
  (`/var/lib/jakh-native-pdf-20261201b`) and the files go to `/opt/jakh-native-pdf-20261201b`, because the first
  attempt's folders exist on the VM (left untouched; they hold no running service).

## Checked (synthetic local copy, exact pinned Odoo nightly, 1 December 2026)

| Check | Result |
| --- | --- |
| Overlay simulated on the live file | accepted; its output is byte-identical to `build_clean_runtime.py` on this branch |
| Live source + fix: runtime build, all 166 modules installed | no error |
| Documents through the separate PDF service (token, sandbox on) | quotation EN/AR, English quotation for an Arabic-named client, 46-line quotation (4 pages), pro forma EN/AR, two quotations together, posted invoices EN/AR, delivery slip, purchase order: valid PDFs; Arabic right-to-left |
| "Send PRO FORMA Invoice" and "Send" (mail composer) | `PRO FORMA - S….pdf` and `Quotation - S….pdf` attached |
| Native tests `jakh_operations,jakh_portal,jakh_designer` (845 tests, with dependent addons) | with the fix: 9 failed, 8 errors, none in PDF tests (role-centre menu names, report catalogue, demo pictures, "demo phase" helpers); the same 845-test run without the fix (live file restored): the identical 9 failed, 8 errors of 840 tests. None is caused by the fix; it adds 5 passing PDF tests |
| `TestJakhOfflinePdf` (11 tests, real sandboxed browser) | all pass |

The same fix on Git `main` (first preparation, re-checked on the exact nightly): 0 failed of 701 native tests, portal
download and the web client's Download button give PDFs — `handover/native-pdf-2026-12-01/independent-check-2026-12-01.md`.

Not checked: the live VM itself beyond Steps 1–2 of the first attempt, the live demo data and company layout.

**LIVE since 2 December 2026, about 06:00 UTC:** release `jakh-demo-20261201-native-pdf`, app
`jakh-demo-r47-native-pdf-live`, PDF service healthy at promotion. Rollback app `jakh-demo-r47-learning-library-live`
kept. **Owner browser check, 2 December 2026: "it's working"** (Download, Send PRO FORMA, portal on a phone).
Recorded on `main` in `deploy/CURRENT-RELEASE.md` and `START-HERE.md` (`cbfc45b`).

## Owner run so far (2 December 2026)

- Step 1 at 05:35 UTC passed: six `: OK`, live file `35b49afa…`, PDF service healthy, 7.9 GB free.
- Step 2 passed twice (05:38 and 05:40 UTC): off-VM backup restored, 78 users, 2 companies, 166 modules.
- Step 3 at 05:43 UTC: **the image built**; the rehearsal's feature check then stopped (`rehearsal-feature failed`).
  Cause, reproduced locally on the live source: the check required a `.o_main_table` stylesheet rule that the pinned
  Odoo 20.0 nightly does not have. Commit `9309c83` corrects only `erp-rollout.py`
  (sha256 `ce6a57fb59833ca1b8091e61bcbbb8101ac986ec81eb5a94d1560581c92ccc94`); it passes locally. Step 3a below puts it
  in place on the VM; then run Step 3 again. Live demo unchanged throughout.

- Step 3a at 05:54 UTC: corrected `erp-rollout.py` in place (seven `OK`); no leftover container or network; the failed
  attempt's private copy and working files were moved, not deleted, to `/var/lib/jakh-native-pdf-20261201b/failed-20261202T0543/`.
- Step 3 again at 05:58 UTC passed: `JAKH_NATIVE_PDF_REHEARSAL {"quotation": "S00011", "document_bytes": 432331,
  "css_bytes": 416429}`; the first attempt's log confirmed `AssertionError`. New nightly golden saved for the new image.
- Step 4 at 06:00 UTC passed: `JAKH_NATIVE_PDF_LIVE {"release": "jakh-demo-20261201-native-pdf", "app":
  "jakh-demo-r47-native-pdf-live", "pdf_service": {"ok": true, "browser": true}}`; 7.49 GB free before the switch.

## Release (owner-run, Google Cloud Shell → VM)

Same controller as the first attempt (`erp-rollout.py`: inspect, backup, prepare, promote, rollback). **Not between
21:00 and 22:40 UTC** (nightly reset at 22:00 UTC). Type `exit` first if still logged in to the VM. After each block,
paste the last lines back and wait for them to be read before the next block. If Cloud Shell disconnects, the step
keeps running on the VM: check it with the status block at the end; do not start it again.

| File | SHA-256 |
| --- | --- |
| `.dockerignore` | `7234806c2d4a93fdc7082bedf611a533ee60f08c6adb387fe88d66d77aeb7f62` |
| `Dockerfile` | `97945007d42fd8b5cd358e750cae84ac6428f7b42b6e345f3c9add55f88b598c` |
| `erp-overlay.py` | `bdc6847ef661c83e9e0846bedf036bf19ebc446a6ad0b018e276f87cd9c1fb59` |
| `erp-rollout.py` | `b8f115728ce6164ea67161bb23b37b00b3b0b4f049950eb3e873d83cfc1ddcde` (Step 1); `ce6a57fb59833ca1b8091e61bcbbb8101ac986ec81eb5a94d1560581c92ccc94` after Step 3a |
| `pdf_renderer.py` (identical to the addon file on this branch) | `0a883e1c51d5a3fe01b805f65b919b261ac05154e6b143aeac96505a8f0d4bfc` |
| `media-manifest.json` (the live 30 November manifest) | `997687143fcdaaad81341265b52c8ce6fe96372b8bffacf1821a1ec7b9e34ee3` |

### Step 1 — copy the corrected files to the VM and run the read-only check (about 2 minutes, changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=50161defd701c9621d3abb8ce74923e8acebf47a
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin work/native-pdf-live-2026-12-01
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" archive --format=tar.gz -o "$HOME/native-pdf-20261201b.tgz" "$REF:handover/native-pdf-live-2026-12-01/release-controls"
  gcloud compute scp "$HOME/native-pdf-20261201b.tgz" jame17291@instance-20261015-185136:/tmp/native-pdf-20261201b.tgz \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    D=/opt/jakh-native-pdf-20261201b
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/native-pdf-20261201b.tgz -C $D
    printf "%s\n" \
      "7234806c2d4a93fdc7082bedf611a533ee60f08c6adb387fe88d66d77aeb7f62  .dockerignore" \
      "97945007d42fd8b5cd358e750cae84ac6428f7b42b6e345f3c9add55f88b598c  Dockerfile" \
      "bdc6847ef661c83e9e0846bedf036bf19ebc446a6ad0b018e276f87cd9c1fb59  erp-overlay.py" \
      "b8f115728ce6164ea67161bb23b37b00b3b0b4f049950eb3e873d83cfc1ddcde  erp-rollout.py" \
      "0a883e1c51d5a3fe01b805f65b919b261ac05154e6b143aeac96505a8f0d4bfc  pdf_renderer.py" \
      "997687143fcdaaad81341265b52c8ce6fe96372b8bffacf1821a1ec7b9e34ee3  media-manifest.json" \
      | sudo sh -c "cd $D && sha256sum -c"
    sudo docker run --rm --network none --entrypoint sha256sum jakh-demo:native-pdf-parent-20261201 \
      /opt/jakh-runtime/addons/jakh_operations/models/pdf_renderer.py
    sudo systemd-run --unit=jakh-native-pdf-b-inspect --collect --wait --working-directory=$D \
      /usr/bin/python3 -B erp-rollout.py inspect || true
    sudo journalctl -u jakh-native-pdf-b-inspect --no-pager -n 25 -o cat; df -h / | tail -1; date -u
  '
)
```

Good: six `: OK` lines; the live file's checksum starts with `35b49afaff080b4c`; then `JAKH_NATIVE_PDF_PREFLIGHT {...}`
with `"pdf_service": {"ok": true, "browser": true}` and `free_bytes` above `minimum_bytes`; no `Traceback`. If the
checksum is anything else, stop and paste it: the live server runs yet another version.

### Step 2 — fresh off-VM backup with a restore check (about 1–20 minutes, the demo keeps running)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-native-pdf-b-backup --collect --wait --working-directory=/opt/jakh-native-pdf-20261201b \
      /usr/bin/python3 -B erp-rollout.py backup || true
    sudo journalctl -u jakh-native-pdf-b-backup --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_NATIVE_PDF_BACKUP_VERIFIED {...}` and no `Traceback`.

### Step 3a — replace the rehearsal check with commit 9309c83 (about 1 minute, changes no service)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=9309c83ee9e67b3dfd2c638911f5742b19ce0cc1
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin work/native-pdf-live-2026-12-01
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" show "$REF:handover/native-pdf-live-2026-12-01/release-controls/erp-rollout.py" > "$HOME/erp-rollout-20261202.py"
  gcloud compute scp "$HOME/erp-rollout-20261202.py" jame17291@instance-20261015-185136:/tmp/erp-rollout-20261202.py \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    D=/opt/jakh-native-pdf-20261201b
    echo "ce6a57fb59833ca1b8091e61bcbbb8101ac986ec81eb5a94d1560581c92ccc94  /tmp/erp-rollout-20261202.py" | sha256sum -c
    sudo install -m 644 -o root -g root /tmp/erp-rollout-20261202.py $D/erp-rollout.py
    printf "%s\n" \
      "7234806c2d4a93fdc7082bedf611a533ee60f08c6adb387fe88d66d77aeb7f62  .dockerignore" \
      "97945007d42fd8b5cd358e750cae84ac6428f7b42b6e345f3c9add55f88b598c  Dockerfile" \
      "bdc6847ef661c83e9e0846bedf036bf19ebc446a6ad0b018e276f87cd9c1fb59  erp-overlay.py" \
      "ce6a57fb59833ca1b8091e61bcbbb8101ac986ec81eb5a94d1560581c92ccc94  erp-rollout.py" \
      "0a883e1c51d5a3fe01b805f65b919b261ac05154e6b143aeac96505a8f0d4bfc  pdf_renderer.py" \
      "997687143fcdaaad81341265b52c8ce6fe96372b8bffacf1821a1ec7b9e34ee3  media-manifest.json" \
      | sudo sh -c "cd $D && sha256sum -c"
    echo "== leftovers"; sudo docker ps -a --format "{{.Names}} {{.Status}}" | grep -i native-pdf || true
    sudo docker network ls --format "{{.Name}}" | grep -i native-pdf || true
    sudo ls -la /var/lib/jakh-native-pdf-20261201b; date -u
  '
)
```

Good: seven `OK` lines (the new file, then all six), no container or network named `native-pdf`, and the state folder
without `prepared.json`. Paste the end before running Step 3 again.

### Step 3 — build and rehearse on an isolated copy (about 15–30 minutes, the live demo is not changed)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-native-pdf-b-prepare --collect --wait --working-directory=/opt/jakh-native-pdf-20261201b \
      /usr/bin/python3 -B erp-rollout.py prepare || true
    sudo journalctl -u jakh-native-pdf-b-prepare --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_NATIVE_PDF_REHEARSAL {"quotation": "S…", "document_bytes": …, "css_bytes": …}` and no `Traceback`.

### Step 4 — go live (about 3–5 minutes; the demo is unavailable for about 1–2 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-native-pdf-b-promote --collect --wait --working-directory=/opt/jakh-native-pdf-20261201b \
      /usr/bin/python3 -B erp-rollout.py promote || true
    sudo journalctl -u jakh-native-pdf-b-promote --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_NATIVE_PDF_LIVE {"release": "jakh-demo-20261201-native-pdf", "app": "jakh-demo-r47-native-pdf-live", ...}`.
If it fails, it puts the learning-library app and the nightly pointer back by itself; paste the lines.

### Only if needed — return to the previous version (about 2 minutes)

After a successful Step 4, if printing or anything else misbehaves: run the Step 4 block with `promote` replaced by
`rollback` and `jakh-native-pdf-b-promote` by `jakh-native-pdf-b-rollback` (three places). It brings back
`jakh-demo-r47-learning-library-live`; the database is unchanged by this release.

### Status, if Cloud Shell disconnected (read-only)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    systemctl list-units --all --no-legend "jakh-native-pdf-b-*"
    sudo journalctl -u "jakh-native-pdf-b-*" --no-pager -n 20 -o cat; date -u
  '
```

## After the release

1. Signed in, EN and AR: open a quotation → Download (and gear → Print); a PDF downloads. "Send PRO FORMA Invoice"
   attaches a PDF. Print one invoice and one governed report (e.g. Cost-value reconciliation) and one Designer report.
2. On a phone: the customer link of a quotation → Download; a PDF opens.
3. Record the receipt in `deploy/CURRENT-RELEASE.md` and `START-HERE.md`.
4. Retention (28 November brief): the rehearsal adds one golden copy; keep only the newest two, archive-first. The
   first attempt's `/opt/jakh-native-pdf-20261201` and `/var/lib/jakh-native-pdf-20261201` can be removed then.
5. `main` is about 360 files behind the live source: bring `handover/2026-11-26-laptop-continuity` and this branch
   into `main` (separate task) so the next fix starts from what is live.
