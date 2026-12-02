# Demo ERP release: the checked fixes — prepared 2 December 2026

**Status:** prepared and rehearsed locally on branch `work/erp-checked-fixes-2026-12-02`, release files pinned to
`{{REF}}`. **Not deployed.** demo.jakh.net is unchanged until the owner runs the steps below.

Release `jakh-demo-20261202-checked-fixes`, app `jakh-demo-r47-checked-fixes-live`, on top of the live native-PDF
release (`jakh-demo-20261201-native-pdf`, app `jakh-demo-r47-native-pdf-live`, image `sha256:fadc7ded…bde2b9`), which
is kept for rollback.

## What changes for people using the demo

The fixes recorded in `handover/main-live-sync-2026-12-02/README.md` ("Fixes after the live baseline"):

- Project correspondence and transmittals: 84 messages, buttons and labels in Arabic (they showed in English); the
  "Correspondence" buttons show a mail icon instead of stray letters; their status columns read "Status"/"الحالة".
- Role centres: the shortcuts "All quality & HSE actions" and "Document Control" read like the menus they open, in
  English and Arabic; report H03 in the reports hub too.
- Payroll periods keep their history in the chatter (who prepared, approved, posted or reversed, and when).
- Excel import lists 12 more data types as entered on their own screens, with the reason.
- Menus, users, access and data stay as they are (checked before and after the upgrade, see below).

## How the release works

- **Image** (`erp-overlay.py`, run inside `docker build` on the VM): on the live native-PDF runtime it writes the 32
  files of `payload.json`: 31 replaced files and one added upgrade step. Each file it replaces must still be byte for
  byte the reviewed live parent (the runtime of `cf1ea42e`, proved identical to live on 2 December), and each new
  file is byte for byte what `scripts/build_clean_runtime.py` makes from `83954829` (the fixes of `ec2310e1` plus the
  H03 upgrade step). Test files are not shipped. It also checks the six module versions are the live ones.
- **Database**: six modules are upgraded, `jakh_assurance, jakh_core, jakh_migration, jakh_operations, jakh_portal,
  jakh_resources` (the engine also refreshes the JAKH modules that depend on them).
- **Nothing else may change.** Before and after each upgrade the controller takes a read-only snapshot of every menu
  (names in English and Arabic, place, order, action, groups), users and their groups (direct, role preset, extra),
  group inheritance, access rules, server actions with their groups (including the 30 November scheduled-rule fix),
  scheduled actions, system parameters and the record counts of all JAKH tables and the main business tables. Any
  difference stops the step; on the live database it is put back from the rollback copy taken a moment earlier.
- **Controller** (`erp-rollout.py`): the same reviewed controller and reset helpers as the learning-library and
  native-PDF releases (`/opt/jakh-designer-renderer-20261125/rollout.py` on the VM): inspect, backup, prepare
  (rehearsal on an isolated copy of the nightly baseline), promote (rollback copy, upgrade, checks, switch), rollback.
  It refuses to start a rehearsal or promotion between 20:30 and 22:45 UTC (nightly reset at 22:00 UTC) and below
  5 GB free disk.

## Checked locally (2 December 2026, synthetic data, the exact pinned engine)

{{LOCAL}}

Not checked: the VM itself, the live demo data, and the browser. Those are the owner steps below and the checks after.

## Release (owner-run, Google Cloud Shell → VM)

Run each block in **Google Cloud Shell** (prompt `jame17291@cloudshell`, not the VM). Type `exit` first if you are
still logged in to the VM. After each block, paste the last lines back and wait for them to be read before the next
block. If Cloud Shell disconnects, the step keeps running on the VM: check it with the status block at the end; do
not start it again.

| File | SHA-256 |
| --- | --- |
{{TABLE}}

The 32 files under `payload/` are checked by the image build itself against `payload.json`.

### Step 1 — copy the release files to the VM and run the read-only check (about 2 minutes, changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF={{REF}}
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin work/erp-checked-fixes-2026-12-02
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" archive --format=tar.gz -o "$HOME/checked-fixes-20261202.tgz" "$REF:handover/erp-checked-fixes-2026-12-02/release-controls"
  gcloud compute scp "$HOME/checked-fixes-20261202.tgz" jame17291@instance-20261015-185136:/tmp/checked-fixes-20261202.tgz \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    D=/opt/jakh-checked-fixes-20261202
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/checked-fixes-20261202.tgz -C $D
    printf "%s\n" \
{{CHECKS}}
      | sudo sh -c "cd $D && sha256sum -c"
    sudo systemd-run --unit=jakh-checked-fixes-inspect --collect --wait --working-directory=$D \
      /usr/bin/python3 -B erp-rollout.py inspect || true
    sudo journalctl -u jakh-checked-fixes-inspect --no-pager -n 25 -o cat; df -h / | tail -1; date -u
  '
)
```

Good: six `: OK` lines, then `JAKH_CHECKED_FIXES_PREFLIGHT {...}` with `"parent_files_checked": 32`, the six live
module versions (`jakh_assurance` 20.0.2.5.0 … `jakh_resources` 20.0.1.36.3), `"pdf_service": {"ok": true,
"browser": true}` and `free_bytes` above `minimum_bytes`; no `Traceback`. Anything else: stop and paste it.

### Step 2 — fresh off-VM backup with a restore check (about 1–20 minutes, the demo keeps running)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-checked-fixes-backup --collect --wait --working-directory=/opt/jakh-checked-fixes-20261202 \
      /usr/bin/python3 -B erp-rollout.py backup || true
    sudo journalctl -u jakh-checked-fixes-backup --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_CHECKED_FIXES_BACKUP_VERIFIED {...}` and no `Traceback`.

### Step 3 — build and rehearse on an isolated copy (about 15–30 minutes, the live demo is not changed)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-checked-fixes-prepare --collect --wait --working-directory=/opt/jakh-checked-fixes-20261202 \
      /usr/bin/python3 -B erp-rollout.py prepare || true
    sudo journalctl -u jakh-checked-fixes-prepare --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_CHECKED_FIXES_REHEARSAL {"module_versions": {...}, ..., "unchanged": {"access_rules": …, "menus": …}}`
and no `Traceback`. If it says the upgrade changed something, nothing live was touched: paste the lines (the details
are in `/var/lib/jakh-checked-fixes-20261202/rehearsal-differences.json` on the VM).

### Step 4 — go live (about 10 minutes; the demo is unavailable for about 5–10 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-checked-fixes-promote --collect --wait --working-directory=/opt/jakh-checked-fixes-20261202 \
      /usr/bin/python3 -B erp-rollout.py promote || true
    sudo journalctl -u jakh-checked-fixes-promote --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_CHECKED_FIXES_LIVE {"release": "jakh-demo-20261202-checked-fixes", "app": "jakh-demo-r47-checked-fixes-live",
"pdf_service": {"ok": true, "browser": true}, ...}`. If it fails, it puts the database back from the rollback copy and
restarts the native-PDF app and the nightly pointer by itself; paste the lines.

### Only if needed — return to the previous version (about 5 minutes)

After a successful Step 4, if something misbehaves: run the Step 4 block with `promote` replaced by `rollback` and
`jakh-checked-fixes-promote` by `jakh-checked-fixes-rollback` (three places). It puts back the database copy taken just
before the upgrade and restarts `jakh-demo-r47-native-pdf-live`. Anything entered on the demo after Step 4 is lost
(the nightly reset would replace it anyway).

### Status, if Cloud Shell disconnected (read-only)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    systemctl list-units --all --no-legend "jakh-checked-fixes-*"
    sudo journalctl -u "jakh-checked-fixes-*" --no-pager -n 20 -o cat; date -u
  '
```

## After the release

1. Signed in, in English and Arabic: a project's **Correspondence** button shows a mail icon; correspondence screens
   read in Arabic; the Quality & HSE and Document Control role centres show "All quality & HSE actions" and "Document
   Control" (Arabic: "جميع إجراءات الجودة والصحة والسلامة والبيئة", "ضبط المستندات"); Reports hub H03 reads the same.
2. As an HR manager: a payroll period shows its history in the chatter.
3. Quotation Download still gives a PDF (the native-PDF fix stays).
4. Record the receipt in `deploy/CURRENT-RELEASE.md` and `START-HERE.md`.
5. Retention (28 November brief): this release adds one golden copy and a rollback copy. Keep the newest two goldens
   and the newest two release folders (this one and native-PDF), archive-first; the learning-library app and folders
   can be retired then, as can the first native-PDF attempt's `/opt/jakh-native-pdf-20261201` and
   `/var/lib/jakh-native-pdf-20261201`.

## Files

- `release-controls/`: what goes to the VM (`Dockerfile`, `.dockerignore`, `erp-overlay.py`, `erp-rollout.py`,
  `payload.json`, `payload/`, `media-manifest.json`, the live 30 November media manifest).
- `build-payload.py`: makes `payload.json` and `payload/` from the two runtimes (parent `cf1ea42e`, new `83954829`).
