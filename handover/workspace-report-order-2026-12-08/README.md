# Demo ERP release: drag the Project overview reports — prepared 8 December 2026

**Status: LIVE since 9 December 2026, 13:15 UTC** (owner run, release files `29d6f08ee59c37b9fdc4cdc9afb5eecd31a35888`).
Rollback app `jakh-demo-r47-checked-fixes-live` and the pre-upgrade database copy are kept. Browser check (Claude,
signed in as the owner): passed — see "Owner run" below.

Release `jakh-demo-20261208-workspace-order`, app `jakh-demo-r47-workspace-order-live`, on top of the live
checked-fixes release.

## What changes for people using the demo

On a project's **Project overview** (for example `/jakh/dashboards/8/jakh_project_workspace`):

- Every report (status, to-do, costs, billing, BOQ lines, quick links, WIP, needs attention, figures, questions,
  journey, forecast, source records) has a grip on its top edge. Drag it, or focus it and use the arrow keys
  (Home/End for first/last; left and right are mirrored in Arabic), to put the reports in your own order.
- Each user's order is saved on their user, so it is the same on every device and every project. **Reset layout**
  (shown once the order differs from the standard) puts it back.
- The standard order looks like the R44 page; costs and BOQ lines no longer stretch beside the card below them.
- The "Forecast loss" note says "on this page" instead of "below".
- English and Arabic. Menus, users, access and data stay as they are (checked before and after the upgrade).

Source: `main` at `8b7c9ad6` and `a6520dd6`.

## How the release works

- **Image** (`erp-overlay.py`, run inside `docker build` on the VM): on the live checked-fixes runtime it writes the 6
  files of `payload.json`, all in `jakh_operations`, all replacements. Each file is what the runtime build makes from
  Git: unchanged, except Python, which the build rewrites (`scripts/build_framework_fork.py`, `transform_python`:
  `odoo` becomes `jakh_erp`). Each file it replaces must still be byte for byte that build of `83954829` (the live
  runtime for every non-test file); each new file is that build of `a6520dd6`. It refuses unless the image's
  receipt is the checked-fixes release (`jakh-demo-20261202-checked-fixes`, source = SHA-256 of that release's
  `payload.json`, `41f537bc…`) and `jakh_operations` is the live 20.0.6.29.3. The test file is not shipped.
- **Database**: one module upgraded, `jakh_operations` 20.0.6.29.3 → 20.0.6.29.4. It adds one column,
  `res_users.jakh_workspace_order` (empty for everyone until they move a report).
- **Nothing else may change.** The same before/after snapshot as 2 December (menus EN/AR, users and groups, group
  inheritance, access rules, server actions, scheduled actions, system parameters, record counts, module versions);
  any difference stops the step; on the live database it is put back from the rollback copy taken just before.
- **Checks after the upgrade (`FEATURE`)**: version 20.0.6.29.4; the field and its `jsonb` column, no user order yet;
  the save method and the 13 report keys; Arabic for the field, the server message and the overview's web texts
  ("Reset layout", "Move report: %s", the "on this page" note); the runtime script, template and styles are the new ones.
- **Controller** (`erp-rollout.py`): the 2 December controller with these names and checks (same reviewed base
  `/opt/jakh-designer-renderer-20261125/rollout.py`, reset helpers, PDF service and media checks): inspect, backup,
  prepare (rehearsal on an isolated copy of the nightly baseline), promote (rollback copy, upgrade, checks, switch),
  rollback. It refuses a rehearsal or promotion between 20:30 and 22:45 UTC (nightly reset at 22:00 UTC) and below
  5 GB free disk (or the measured need, if larger).
- `build-payload.py` rebuilds `payload.json` and `payload/` from Git, with the build's Python rewrite, and refuses unless the only addon changes from
  `83954829` to `a6520dd6` are these 6 files and the one test file.

## Checked locally (8 December 2026)

| Check | Result |
| --- | --- |
| Addon changes `83954829` → `a6520dd6` | exactly the 6 shipped files + 1 test file; no added or removed file |
| Owner Step 1, 9 December 11:28 UTC (first package `fb98038b`) | stopped safely: 5 of 6 live files matched; `project_workspace.py` did not, because the build rewrites Python imports |
| Live `project_workspace.py` read from the image (owner, 9 December) | `b8b3e17a…`; differs from Git only by `odoo` → `jakh_erp` in its two import lines |
| Build rewrite applied to the `83954829` file | reproduces `b8b3e17a…` exactly; `build-payload.py` now checks this |
| Owner Steps 1–2, 9 December 12:23–12:25 UTC (package `bc624518`) | Step 1 passed (6 files, 20.0.6.29.3, PDF service ok, 13 GB free); off-VM backup `2026-12-09T122359Z` restored: 78 users, 2 companies, 166 modules, 2,095 attachments, 1,774 filestore entries |
| Owner Step 3, 12:25 UTC | stopped safely before any build: the Training Library no longer matched the 2 December list (4,200 files) |
| Media disk scan (owner, read-only) | library rebuilt 2 December 15:47 – 3 December 10:36 UTC: 189 lessons, 756 files, 476,861,999 bytes; old copy under `.checked-training-media/library-visibility` (17 GB). Owner: intended |
| Library list written on the VM (owner, 12:29 UTC) | `/var/lib/jakh-workspace-order-20261208/media-manifest-20261209.json`, SHA-256 `aa84c515ec5af1f6ff163e57e114e0aafb3e6d98b7ad9cb579af65169d42f6d2`, pinned in `erp-rollout.py` |
| New media check on a stand-in library | passes on an exact copy; refuses a missing, extra or resized file and a changed list |
| Overlay on a stand-in runtime of the built `83954829` files (checked-fixes receipt) | accepted; the 6 files then equal the built `a6520dd6`; receipt names the new release and 20.0.6.29.4 |
| Overlay run a second time | refused (`not the checked-fixes runtime`) |
| Overlay with one live file drifted | refused (`not the reviewed live parent`) |
| `erp-rollout.py` and the rendered `FEATURE` script | compile |
| Stylesheet with libsass (as CI) | compiles; no clash with existing `jakh-report-*` classes |
| Frontend tests (workspace, overview) | pass |
| No-database suite (`unittest discover -s tests`, as CI) on this Mac | 1306 run, 0 failures; 15 errors, all from the Mac's Python 3.9 or missing libraries (`tarfile` filter, ISO dates, `pathlib`, `markupsafe`, `reportlab`, `dateutil`), none in a file this release touches; CI runs 3.12 |
| Publish-tree check | ok, no finding in this folder |

Not checked: the VM, the live data, an Odoo database run of the new `test_report_order_is_each_users_own_and_validated`
test, and the browser. Step 3 (the rehearsal) runs the upgrade and all checks on an isolated copy before anything
live changes.

## Release (owner-run, Google Cloud Shell → VM)

Run each block in **Google Cloud Shell** (prompt `jame17291@cloudshell`, not the VM). Type `exit` first if you are
still logged in to the VM. After each block, paste the last lines back and wait for them to be read before the next
block. If Cloud Shell disconnects, the step keeps running on the VM: check it with the status block at the end; do
not start it again. Do not run Step 3 or 4 between 20:30 and 22:45 UTC (00:30–02:45 UAE time); the controller refuses.

| File | SHA-256 |
| --- | --- |
| `.dockerignore` | `78ec55ada2a4a3dabb45e24c4937b5a56b1b9f7c24099b8264f2c8de534d694a` |
| `Dockerfile` | `1c1f8140e2c7c2c798ffd8b99e0565db6026563304bf8f8780c7c1c7b68a162b` |
| `erp-overlay.py` | `31f748776f37d54673b937e434f65d8ecfbb35c75581745527046b230bad7dc1` |
| `erp-rollout.py` | `34a053889a0de8c509a7af5474063fb44235813c5cf0803937bcc9186a8dbca9` |
| `payload.json` | `b008f9d7fc11609df5b5153068e9f5f43faa170509f9752674fa7373bbc8e9b0` |

The 6 files under `payload/` (named by their SHA-256) are checked by the image build itself against `payload.json`.

### Step 1 — copy the release files to the VM and run the read-only check (about 2 minutes, changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=29d6f08ee59c37b9fdc4cdc9afb5eecd31a35888
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin main
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" archive --format=tar.gz -o "$HOME/workspace-order-20261209b.tgz" "$REF:handover/workspace-report-order-2026-12-08/release-controls"
  gcloud compute scp "$HOME/workspace-order-20261209b.tgz" jame17291@instance-20261015-185136:/tmp/workspace-order-20261209b.tgz \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    D=/opt/jakh-workspace-order-20261209b
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/workspace-order-20261209b.tgz -C $D
    printf "%s\n" \
      "78ec55ada2a4a3dabb45e24c4937b5a56b1b9f7c24099b8264f2c8de534d694a  .dockerignore" \
      "1c1f8140e2c7c2c798ffd8b99e0565db6026563304bf8f8780c7c1c7b68a162b  Dockerfile" \
      "31f748776f37d54673b937e434f65d8ecfbb35c75581745527046b230bad7dc1  erp-overlay.py" \
      "34a053889a0de8c509a7af5474063fb44235813c5cf0803937bcc9186a8dbca9  erp-rollout.py" \
      "b008f9d7fc11609df5b5153068e9f5f43faa170509f9752674fa7373bbc8e9b0  payload.json" \
      | sudo sh -c "cd $D && sha256sum -c"
    sudo systemd-run --unit=jakh-workspace-order-inspect --collect --wait --working-directory=$D \
      /usr/bin/python3 -B erp-rollout.py inspect || true
    sudo journalctl -u jakh-workspace-order-inspect --no-pager -n 25 -o cat; df -h / | tail -1; date -u
  '
)
```

Good: five `: OK` lines, then `JAKH_WORKSPACE_ORDER_PREFLIGHT {...}` with `"parent_files_checked": 6`,
`"module_versions": {"jakh_operations": "20.0.6.29.3"}`, `"pdf_service": {"ok": true, "browser": true}` and
`free_bytes` above `minimum_bytes`; no `Traceback`. Anything else: stop and paste it. If it says the live image is not
the reviewed checked-fixes build, or there is not enough free disk, nothing has changed; paste the lines (for disk,
the 28 November retention brief applies: archive-first clean-up of all but the newest two goldens and release folders).

### Step 2 — fresh off-VM backup with a restore check (about 1–20 minutes, the demo keeps running)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-workspace-order-backup --collect --wait --working-directory=/opt/jakh-workspace-order-20261209b \
      /usr/bin/python3 -B erp-rollout.py backup || true
    sudo journalctl -u jakh-workspace-order-backup --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_WORKSPACE_ORDER_BACKUP_VERIFIED {...}` and no `Traceback`.

### Step 3 — build and rehearse on an isolated copy (about 15–30 minutes, the live demo is not changed)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-workspace-order-prepare --collect --wait --working-directory=/opt/jakh-workspace-order-20261209b \
      /usr/bin/python3 -B erp-rollout.py prepare || true
    sudo journalctl -u jakh-workspace-order-prepare --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_WORKSPACE_ORDER_REHEARSAL {"module_versions": {"jakh_operations": "20.0.6.29.4"}, "reports": 13, ...,
"unchanged": {"access_rules": …, "menus": …}}` and no `Traceback`. If it says the upgrade changed something or a
check failed, nothing live was touched: paste the lines (details in
`/var/lib/jakh-workspace-order-20261208/rehearsal-differences.json` on the VM).

### Step 4 — go live (about 10 minutes; the demo is unavailable for about 5–10 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-workspace-order-promote --collect --wait --working-directory=/opt/jakh-workspace-order-20261209b \
      /usr/bin/python3 -B erp-rollout.py promote || true
    sudo journalctl -u jakh-workspace-order-promote --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_WORKSPACE_ORDER_LIVE {"release": "jakh-demo-20261208-workspace-order", "app":
"jakh-demo-r47-workspace-order-live", "pdf_service": {"ok": true, "browser": true}, ...}`. If it fails, it puts the
database back from the rollback copy and restarts the checked-fixes app and the nightly pointer by itself; paste the lines.

### Only if needed — return to the previous version (about 5 minutes)

After a successful Step 4, if something misbehaves: run the Step 4 block with `promote` replaced by `rollback` and
`jakh-workspace-order-promote` by `jakh-workspace-order-rollback` (three places). It puts back the database copy taken
just before the upgrade and restarts `jakh-demo-r47-checked-fixes-live`. Anything entered on the demo after Step 4 is
lost (the nightly reset would replace it anyway).

### Status, if Cloud Shell disconnected (read-only)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    systemctl list-units --all --no-legend "jakh-workspace-order-*"
    sudo journalctl -u "jakh-workspace-order-*" --no-pager -n 20 -o cat; date -u
  '
```

## Owner run (9 December 2026)

| Step | UTC | Result |
| --- | --- | --- |
| 1 inspect | 12:36 | five `: OK`; `parent_files_checked` 6; `jakh_operations` 20.0.6.29.3; PDF service healthy; 13 GB free |
| 2 backup | 12:24 | off-VM backup `2026-12-09T122359Z` restored: 78 users, 2 companies, 166 modules, 2,095 attachments, 1,774 filestore entries (taken with package `bc624518`; same state folder) |
| 3 prepare | 12:37 | rehearsal passed: 20.0.6.29.4, 13 reports, field, Arabic; unchanged: 78 users, 429 group links, 202 preset groups, 1 extra group, 195 group inheritances, 2,625 access rules, 729 menus, 189 server actions, 68 scheduled actions, 138 parameters, 270 table counts, 166 modules; new nightly golden saved. (Cloud Shell disconnected; a rerun at 13:11 was refused by the run-once check, as designed.) |
| 4 promote | 13:12–13:15 | `JAKH_WORKSPACE_ORDER_LIVE`, app `jakh-demo-r47-workspace-order-live`, PDF service `{"ok": true, "browser": true}` |

Browser check (13:18–13:25 UTC, signed in as the owner, Marina Gate Residences G+4): 13 reports with grips in the
standard order; Home on the WIP grip moved it first and announced "Work in progress by WBS is now report 1 of 13.";
the order survived a reload; a mouse drag moved "Your to-do" to the top; "Reset layout" restored the standard order
and disappeared (left at standard). Not checked in the browser: Arabic (checked by the release on the server), phone.
Found: the "Reset layout" button's accessible name is its tooltip ("Put the reports back in their standard order."),
not its visible label; a small follow-up for the next release.

## After the release

1. Signed in, open a project's **Project overview** (e.g. `/jakh/dashboards/8/jakh_project_workspace`), in English
   and in Arabic: each report shows a grip on hover; dragging one moves it; after a refresh, and on another browser or
   phone, the order is the same; **Reset layout** brings back the standard order; Tab to a grip and use the arrow keys.
2. Another demo user still sees the standard order.
3. Quotation Download still gives a PDF; a correspondence screen still reads in Arabic (earlier releases stay).
4. Record the receipt in `deploy/CURRENT-RELEASE.md` and `START-HERE.md`.
5. Retention (28 November brief): this release adds one golden copy and a rollback copy. Keep the newest two goldens
   and the newest two release folders (this one and checked-fixes), archive-first; the native-PDF app and its
   `/opt` and `/var/lib` folders can then be retired.

## Files

- `release-controls/`: what goes to the VM (`Dockerfile`, `.dockerignore`, `erp-overlay.py`, `erp-rollout.py`,
  `payload.json`, `payload/`). The Training Library list is not in the package: it was written on the VM (below).
- `build-payload.py`: makes `payload.json` and `payload/` from Git (parent `83954829`, release `a6520dd6`), with the
  build's Python rewrite.
- The earlier packages' folders `/opt/jakh-workspace-order-20261208` and `/opt/jakh-workspace-order-20261209` on the
  VM (from the stopped runs) are not used; they can be removed with the other retired release folders.
