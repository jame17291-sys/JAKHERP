# R41 — the flattened base image (R40's runtime in one image layer) — 16 November 2026

**LIVE since 16 November 2026, 19:33 UTC — passed.** Owner run of `907f5b8721954d150a52fd616da1e6acc309a8be` passed (unit `jakh-flat-base-20261116T185908`, 18:59–19:33 UTC, runtime 33.5 min): release `jakh-demo-20261116-r41`, app `jakh-demo-r41-live`, one-layer image `sha256:60e93816ced8453fb2cdc99553b73a8fc40e5a4f314d7efef287bfdd8b00b823` (tag `jakh-flat-base:907f5b872195`), receipt `public-r41-live-e072c5b93d87`, `passed: true`. Proof before anything stopped: 465 layers merged to 1 (49,325 entries, 3,547 shadowed, 12 whiteouts), configuration identical, 49,322 paths identical (41,618 files, 1.61 GB; 4 modification times differ, not compared), R40's own start guard passed on the copy (check mode, read-only). Then R40's recipe: 39 users' menus preserved, demo phases unchanged, company names, portal grants (court 2 RFIs, 1 submittal, 1 NCR), Studio and financial facts preserved, PDFs EN 70,674 / AR 99,300 bytes, native dashboard 214.2 ms vs R40 212.1 ms (limit 462.1), nightly golden `2026-11-16T192905Z` on R41 with restore verified, daily backup verified, timers active, website/OPS unchanged. R40 kept stopped as rollback parent; R39 stopped and untouched; `jakh-pdf-r19` still on the R39 image. 13 GB free (was 17). Outside checks 19:34 UTC: demo sign-in, jakh.net, OPS, portal 200; sign-in EN/AR, Home and portal home EN/AR with no visible "Odoo"; Settings not re-rendered (browser pane hidden). [Live result](live-result-summary.json). **Do not rerun R41.**

_Prepared text follows (written before the run)._

- Release commit: **`907f5b8721954d150a52fd616da1e6acc309a8be`**, branch `work/r41-flat-base-2026-11-16` (from
  `work/demo-readiness-2026-11-14` at `fbc7b08`).
- Parent: only the exact live R40 — app `jakh-demo-r40-live`, image
  `sha256:0b0533b9f3a5e706f1ee1cdea59e2feef254702d7112d73b3b2d6f80a8f218fd`, receipt folder
  `public-r40-live-0fbf4490dff7`, source `f777eca5cdcb3076399e9e612b22463ed102044c`, release
  `jakh-demo-20261115-r40`, 465 image layers. Anything else is refused before anything changes.
- New app `jakh-demo-r41-live`, release `jakh-demo-20261116-r41`, receipt folder
  `public-r41-live-<id>`, service unit `jakh-flat-base-<UTC time>`, image tag `jakh-flat-base:<commit 12>`.
- Owner command: `deploy/release/run_public_flat_base.sh` from Google Cloud Shell (step 2).

## Why

Every public ERP release since R19 was built `FROM` the previous live image. Live R40 has **465
layers**; `compact_overlay.py` refuses results above 470 and hosted builds fail near 485 (the kernel's
overlay mount option limit, see the R35 hand-over). No further ERP release can be built on R40.

R41 changes **no product file, addon version, setting or record of its own**. It replaces R40's image
with a copy that has the same files and the same image configuration in **one layer**. After R41 the
next release builds `FROM` R41 again, two layers at a time (room for about 230 more).

## What R41 does

New files: `deploy/release/flatten_image.py` (how the copy is made and proved),
`deploy/release/update_public_flat_base.py` (the R41 controller), `deploy/release/run_public_flat_base.sh`
(the pinned Cloud Shell command), tests, and a CI job.

### 1. The one-layer copy (nothing live is stopped while this runs)

1. `docker image save` writes the exact R40 image (configuration and all 465 layers) to the private
   receipt folder.
2. The configuration is checked against its own digest, and **every layer against R40's own layer
   digests** (`rootfs.diff_ids`).
3. The layers are merged from the top down by the OCI layer rules: a higher entry wins; `.wh.<name>`
   removes a lower path; `.wh..wh..opq` hides a lower directory's content; a file, link or device hides
   everything below its own path. Each kept entry is copied **as its exact tar bytes** (headers,
   extended attributes, sub-second times, data), nothing is re-encoded. A hard link whose target a
   higher layer replaced becomes an ordinary copy of the content it had (exactly what Docker shows).
4. The one-layer image is streamed into `docker load` with **R40's image configuration unchanged**
   (entrypoint, command, environment, user `101:101`, working directory, exposed port, labels, and any
   volumes, health check or stop signal); only the layer list and history differ.
5. The saved image and the merged layer are deleted; the copy stays in Docker.

### 2. Proof before anything stops

- The copy has exactly **one layer**, and it is the merged one.
- Docker reports the **same configuration** for both images.
- A throwaway container of **each** image (no network, read-only, every capability dropped except
  reading files) lists every path Docker shows: type, mode, owner, size, SHA-256, symlink target, device
  numbers and extended attributes. The two lists must be **identical** (only `/proc`, `/sys`, `/dev` and
  the per-container `/etc/hosts`, `/etc/hostname`, `/etc/resolv.conf` are skipped, the same in both).
  On any difference R41 stops and keeps the first 200 differing paths privately.
- **R40's own start guard** (`public_r19_launcher.py`, `check` mode) runs on the copy with R40's exact
  facts, configuration and data volume (read-only) and a read-only database session: it verifies every
  runtime file against the runtime manifest and the evented entry point, exactly as at every restart.

### 3. Then the R40 recipe, unchanged, with all its gates

The R40 controller (itself the R39…R31 chain) runs as it did for R40: rehearsal on a cold private copy
(module upgrade with the **same** versions, original data, menus, Studio and financial facts preserved;
every demo phase replayed and required to change nothing, including R39's company names and R40's
warehouse names and portal grants; the fresh customer probe; the R31…R40 acceptance checks plus R41's
read-only check that the runtime and tools in the image are R40's), a cloud-verified rollback checkpoint,
the same steps on the live data, startup facts that follow the demo company names (unchanged), governed
English/Arabic PDFs, the speed guard, a new nightly golden on R41 with its restore rehearsed, and the
daily backup verified. **R40 stays stopped as the rollback parent; R39 stays stopped and untouched.**

Guards kept or added:
- exact parent pins (only live R40; R39 must not be running; if present it must still have its own image);
- the demo company name startup guard: both companies must be named **Sandstone Fit-Out LLC** (1) and
  **Sandstone Contracting LLC** (2), and company 1 must match R40's facts — otherwise it refuses before
  anything stops;
- the reset lock, the "target release already exists" refusal, active-job refusal;
- **refused between 21:00 and 22:40 UTC**: R41 takes about 45 minutes and must not overlap the 22:00 UTC
  nightly reset (R40's window was 21:50–22:40; R41 is longer);
- disk: at least **10 GiB free** before the image is saved; the merge stops if free space falls below
  3 GiB; the load needs twice the merged layer plus 3 GiB; at least 4 GiB must remain afterwards.
  Each refusal happens before anything live changes;
- a systemd unit that survives a Cloud Shell disconnect (journal streamed to Cloud Shell).

No addon file is sent to the VM (R41 overlays nothing). The 66 other transport files are byte-identical
to R40's release commit; only `flatten_image.py` and `update_public_flat_base.py` are new.

## Owner steps (Google Cloud Shell only, one at a time)

Every block runs in **Google Cloud Shell** (prompt `jame17291@cloudshell`), not on the VM and not on the
Mac. Type `exit` first if still logged in to the VM. **Not between 21:00 and 22:40 UTC** (01:00–02:40
Dubai). Best right after the nightly reset (from 22:45 UTC) or in the UTC morning: R41 replays R40's portal
demo check, which expects the consultant's two RFIs, one submittal and one NCR still waiting, as the nightly
reset leaves them. Close every demo.jakh.net tab during step 2. Paste the last lines back.

### Step 1 — read-only check (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R40 image layers: {{len .RootFS.Layers}}" sha256:0b0533b9f3a5e706f1ee1cdea59e2feef254702d7112d73b3b2d6f80a8f218fd
    DB=jakh-access-presets-r1-a4-working-db
    PGU=$(sudo docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $DB | sed -n "s/^POSTGRES_USER=//p")
    sudo docker exec $DB psql -XqAt -U "$PGU" -d jakh_prod -c "SELECT id, name FROM res_company ORDER BY id"
    echo "Active JAKH jobs:"; systemctl list-units --type=service --state=active --no-legend --plain "jakh-*"
    sudo docker info --format "Docker {{.ServerVersion}} {{.Driver}}"
    df -h / | tail -1; date -u
  '
```

Good:
- `/jakh-demo-r40-live running sha256:0b0533b9f3a5…`, `/jakh-demo-r39-live exited sha256:49d260382a4f…`,
  `/jakh-pdf-r19 running …`;
- `R40 image layers: 465`;
- `1|Sandstone Fit-Out LLC` and `2|Sandstone Contracting LLC`;
- no active JAKH job;
- at least **10G** available on `/`;
- the time is not between 21:00 and 22:40 UTC.

If anything differs, do not run step 2: paste it and ask first.

### Step 2 — R41 (about 45–60 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=907f5b8721954d150a52fd616da1e6acc309a8be
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r41-flat-base-2026-11-16
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_flat_base.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `sha256sum` `OK` lines for the 68 files, `Flattened base update service: jakh-flat-base-<UTC time>`,
then progress lines, in this order:

1. `R41 parent: exact live R40; R39 stopped; demo company names {...}`
2. `save the R40 image (465 layers) to a private file; nothing live changes`
3. `merge the 465 layers into one, each checked against R40's own layer digests`
4. `load the one-layer image jakh-flat-base:<12 characters> (<size> MB)`
5. `prove the one-layer image identical to R40: configuration and every file, as Docker shows them`
6. `R40's own start guard, in check mode and read-only, on the one-layer image`
7. `one-layer image sha256:… proved identical to R40 (<number> paths, 465 layers -> 1)`
8. then R40's usual lines: `briefly pause demo for a matched private rehearsal copy…`, the rehearsal,
   `existing menu actions preserved for … internal users`, the demo phases, `portal demo grants…`,
   `rehearsal passed; take a fresh cloud-verified final rollback checkpoint`, the live steps and
   `create matching updated nightly golden…`.

Lines 1–7 change nothing live (the demo keeps running on R40). If Cloud Shell stops updating, the job
continues; check read-only with `systemctl list-units --all "jakh-flat-base-*"` and
`sudo journalctl -u "jakh-flat-base-*" -n 20` over `gcloud compute ssh`. Do not start it again.

A **good result** ends with exit 0 and a JSON block with `"passed": true`,
`"release": "jakh-demo-20261116-r41"`, `"nightly_restore_verified": true`,
`"daily_backup_restore_verified": true`, `"timers_active": true`; inside `live_forms`:
- `"flat_base_image"` with `"layers": 1`, `"parent_layers": 465`, `"files_identical": true`,
  `"configuration_identical": true` and `"r40_start_guard_on_copy": {"passed": true, …}`;
- `"acceptance"` → `"flat_base"` with `"runtime_release": "jakh-demo-20261115-r40"` and
  `"runtime_source": "f777eca5cdcb3076399e9e612b22463ed102044c"`;
- `"company_names_verification"` with `"left_unchanged": {"contacts": 0, "warehouses": 0}`;
- `"portal_grants_verification"` with `"consultant_court": {"ncr": 1, "rfi": 2, "submittal": 1}`.

If it stops it prints `FLAT BASE UPDATE STOPPED: <reason>`. A stop during lines 1–7 changed nothing
live. A later stop puts R40 back automatically (the inherited rollback). Paste the last lines; do not
run it again before they are read.

### Step 3 — read-only checks (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo docker inspect -f "{{.Name}} {{.State.Status}} {{.Image}}" jakh-demo-r41-live jakh-demo-r40-live jakh-demo-r39-live jakh-pdf-r19
    sudo docker image inspect -f "R41 image layers: {{len .RootFS.Layers}}" "$(sudo docker inspect -f "{{.Image}}" jakh-demo-r41-live)"
    systemctl is-active jakh-demo-reset.timer jakh-backup.timer jakh-backup-verify.timer
    df -h / | tail -1; date -u
  '
```

Good: `jakh-demo-r41-live running` with a new image, `jakh-demo-r40-live exited` (rollback parent),
`jakh-demo-r39-live exited`, `jakh-pdf-r19 running`; `R41 image layers: 1`; three `active`. Then in the
browser at demo.jakh.net: the sign-in page, Home, Settings and a portal page in English and Arabic look
exactly as under R40 (no "Odoo" in what people see).

## Disk

The saved R40 image and the merged layer are temporary (deleted before the rehearsal). The loaded
one-layer image stays: with Docker's containerd image store it is kept as one uncompressed layer plus
its unpacked files, roughly twice the size of the image's files; R40's and R39's layers stay as long as
those stopped apps are kept. The rest of the run uses what R40 used (about 2–2.5 GB during, about 1 GB
kept). The tool measures free space at each stage and refuses before the disk could fill.

Later (separate tasks, after R41 has run and been checked): retiring R39's and R40's stopped apps and
images archive-first frees the 465-layer chain. Note: `jakh-pdf-r19` runs on the R39 image, so the PDF
service must first be moved to the R41 image (the existing PDF helper only re-checks on a second run; a
small reviewed variant is needed).

## For the next ERP release (R42)

Chain on R41 like every release: import `update_public_flat_base` as R41, pin R41's image and receipt,
and **restore the two-layer build**: `U.build_overlay = R41.COMPACT_BUILD` (R41 keeps R40's compact
build there; it replaces it only for its own run). R42 will then have 3 layers.

## Evidence (local; no Docker on this laptop)

- `tests/test_flatten_image.py` (10 tests): the merge compared with an independent bottom-up application
  of the same layers on named cases (deleted files and directories, replaced and opaque directories,
  directory↔file, symlink over a directory, hard links kept and copied, setuid, owners, devices, fifo,
  aufs bookkeeping) and on **250 randomized layer stacks**; exact tar bytes kept (extended attributes,
  long and Arabic names, sub-second times); legacy and OCI save layouts, plain and gzip layers;
  refusals (layer or configuration not matching its digest, hard link outside its layer, duplicate
  entries, unsafe paths, global headers); the one-layer archive `docker load` reads; the in-container
  file walker on local trees; the proof's refusals. A mutation check (each merge rule disabled in turn)
  was caught by the randomized comparison every time.
- `tests/test_public_flat_base.py` (8 tests): exact R40 pins (cross-checked with R40's live result), no
  file/version/tool change, the composed acceptance (R41's check is read-only and every name it reads is
  defined earlier; run against synthetic runtime manifests), the build with Docker stubbed (order: save,
  merge, load, prove, R40's start guard; large files removed; private evidence kept), its refusals
  (layer count, disk, a differing file, the start guard) with nothing live touched, the parent/window/R39/
  company-name checks, the demo phase gate, the transport (every hash, no addon file, runs `--help` from
  the transport alone).
- Portable suite on the release commit tree: **1,086 OK, 4 skipped**; publication check `ok`.
- CI job `flat-base-image` (`tests/docker_flatten_check.py`): builds a ~60-layer synthetic image that
  exercises every rule above plus all configuration fields and a volume, flattens it exactly as R41 does
  and proves it, under Docker's **classic** and **containerd** image stores. **It has not run:** GitHub
  Actions started no job for this branch (run #306: "recent account payments have failed or your spending
  limit needs to be increased", GitHub billing on `jame17291-sys/JAKHERP`; every other CI job is blocked the
  same way). After billing is fixed, "Re-run jobs" on that run gives the real-Docker evidence. Without it,
  the first real Docker run of the flatten is R41's own lines 1–7 on the VM, which change nothing live and
  stop safely on any problem.
- Native tests: not rerun — R41 changes no addon, runtime or ORM code; its only new acceptance code reads
  two JSON files and was executed above.

## Only the hosted run can prove

- `docker image save` / `docker load` of the real 465-layer R40 image on Docker 29.9.1 with the
  containerd overlayfs snapshotter, its size and duration;
- the file-for-file identity of the real images, and R40's start guard passing on the copy against the
  live database;
- the inherited rehearsal on the private copy (upgrade, replays, customer probe, PDFs, speed, golden
  restore) with the one-layer image, and the live cut-over.
