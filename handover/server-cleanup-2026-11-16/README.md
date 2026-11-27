# Server cleanup — 16 November 2026: done (10:35 UTC, passed)

**Done.** VM free space 5.5 GB → **17 GB** (38 GB disk, 58% used); Cloud Shell 491 MB → 3.3 GB. The old
OPS ERP is removed for good. Every kept service was verified before and is unchanged; jakh.net (R15),
demo.jakh.net sign-in, ops.jakh.net and my.jakh.net/portal answered 200 from outside at 10:56 UTC.
[Result](live-result-summary.json). **Do not rerun the tool or the OPS removal.**

Owner requests: "do it up to 100% perfect clean the server" (15 November), "Yes, start cleanup" and, for
the old October OPS ERP, "Yes, remove it" (16 November). Website R15 went live first (09:42 UTC).

## Inventory (read-only, 09:58 UTC)

VM: 38 GB disk, 5.5 GB free. `~/.jakh-releases` 9.15 GB: 16 superseded release folders each holding a
340–390 MB database checkpoint, two stopped R38 runs (372 MB each), about 170 old tool/draft/transfer
folders. 31 containers (8 running). `/var/log` 3.1 GB (`syslog.1` 1.1 GB, journal 1.0 GB, ops agent
0.6 GB). `~/jakh-tools` 0.37 GB (October OPS/CRM tool checkouts). Docker images share layers: 90 MB
reclaimable; build cache 3.0 GB (188 MB reclaimable). Cloud Shell: 4.8 GB home, 491 MB free.

## Done

| Step | Result |
|---|---|
| Old OPS ERP (stopped since 23 October; its database still ran) | 10:28:50 UTC, `tenant.py --tenant ops retire-remove --confirm ops` from the kept checkout `~/jakh-tools/0d36dd1…/jakherp-r6` (the runbook's step 6, `deploy/CRM-RUNBOOK.md`). It first checked the final backup `gs://jakh-erp-backups-312916931539/ops/daily/2026-10-23T163059Z/` at the recorded sizes. Removed containers `jakh-ops-live`, `jakh-pdf-ops`, `jakh-ops-db` (and absent rehearsal names), volumes `jakh-ops-pg`, `jakh-ops-data`, its networks, `~/.jakh-releases/jakh-ops-serving`, `/etc/jakh-backup/tenants/ops.json`, `alert-ops.key`, `/var/backups/jakh/ops`. Receipts kept in `~/.jakh-tenants/retired/ops-20261116T102850Z`. Nothing named `jakh-ops` left; 5.8 GB free. The final backup expires with the bucket lifecycle (about 27 November): after that the old OPS ERP cannot be restored. ops.jakh.net (JAKH CRM) unchanged. |
| Server cleanup (`8aced5f`) | Read-only plan `e7b58999c97e80111cb71aa86b8f21b0dc7ce7f606f2144ef20203090a4df801`: 10,397 MB in 37 archives. Run as unit `jakh-server-cleanup-20261116T103554` (started 10:35:54 UTC): every item streamed to `gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261116/` and read back, then checked again, then removed: 18 stopped containers, 208 paths (14 release folders, 16 stopped runs, 2 checkpoints, 153 small items, `~/jakh-tools`, 21 archived journal files, `syslog.1` emptied), 14 of 14 images, `apt-get clean`, dangling build cache. Kept because still named: `maintenance-20261030-r14` and its image `c27f8cbb186e` (constants in `/opt/jakh-demo-reset/release.py`; the reset finds the live ERP by its network alias and uses only `gateway_port`, `http_full`, `restart_check`), one open user journal file. Free 5,873 MB → 16,538 MB (`df`: 17G). Receipt `~/.jakh-releases/server-cleanup-15a9ed608031/cleanup.receipt.json` (also uploaded). Archives expire with the bucket lifecycle (35 days, about 21 December). |
| Cloud Shell | 71 old build/ship folders, checkouts and archives removed (all in Git or already delivered), after checking that no kept checkout points into them (remotes: GitHub only). Kept: `jakh-publish-dcwaWA`, `odoo_20.0.20261012.tar.gz`, `jakh-demo-r19-c95dc714`, `jakherp-r6`. 491 MB → 3.3 GB free. |

## Server cleanup tool

`deploy/cleanup/server_cleanup_20261116.py` (VM, root), shipped and run by
`deploy/cleanup/run_server_cleanup.sh` (Cloud Shell; pinned SHA-256, checked on both ends). Tests:
`tests/test_server_cleanup_20261116.py` (18, synthetic; one runs the real streaming upload against a
stand-in `gcloud`).

- `plan` (read-only) checks every kept service by name, state and image, refuses while any `jakh-ops`
  container exists or any container is not in the inventory, and lists: 18 stopped containers to remove
  (R19, R23–R38 ERPs, the old R14 runtime and its PDF service, the older stopped PDF container); 14
  superseded release folders and 16 stopped runs (whole); the old R14 runtime folder; the R19 and R39
  `before/` checkpoints (folders kept); the old small folders (older than 16 November, not on the keep
  list); `~/jakh-tools`; archived journal files (named); `syslog.1` (emptied, not deleted); 15 unused
  single-tag images; `apt-get clean`; `docker builder prune -f`. It also reports what writes the system log.
  Anything a remaining container mounts or names, a live unit/timer/cron/`/opt`/`/etc/jakh*` file
  names (symlink targets included), a process uses (command, folder, environment, open file) or that holds
  a mount point is listed as KEPT. Ends with `PLAN <sha256>`.
- `run --plan <sha256>` refuses unless the server still gives that plan, holds the nightly-reset lock,
  refuses 20:00–22:45 and 02:00–04:00 UTC, and streams each item (gzip tar, never a local temporary file)
  to `gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261116/`, reading every archive
  back from the cloud. Only after the last readback does it check the plan, identities and every item's
  file signature again; then it empties `syslog.1` (only if it is still the archived file), removes the
  containers (`docker rm`, never `-v`/`-f`, so named volumes stay), the folders and files, the images it can,
  and the caches. Receipt: `~/.jakh-releases/server-cleanup-<id>/cleanup.receipt.json`, also uploaded.
  Runs as a systemd unit at low CPU/IO priority, so a Cloud Shell disconnect does not stop it.

Never touched: R40 (`jakh-demo-r40-live`) with `public-r40-live-0fbf4490dff7` and its R39 checkpoint;
stopped R39 (rollback parent) and its folder (minus its superseded `before/`); the live database and the
shared volume; website R15 and R14 (`website-20261115-r14`, R15's rollback) and their images; the
gateway and `maintenance-20261021-r1`; `login-option1-20261020-r4-final-runtime`;
`access-presets-20261019-r1-runtime`; JAKH CRM, `jakh-crm-previous` and `ops-update-d8700541b062`;
`jakh-pdf-r19` (and the R19 folder holding its token), `jakh-pdf-crm`,
`jakh-pdf-r19-before-init-960430233c3a`; everything dated 16 November; the golden copy, reset runs,
daily backups and `/var/backups/jakh`; the ops agent's files.

An independent review (before commit) found no ordering bug and nothing that would delete live data;
its points were fixed: streaming upload (no temporary archive on the database's disk), backup-window
refusal, journald removing its own files mid-run, syslog emptied only through the archived file's
handle, symlink/process/mount-point/open-file references, single-tag images only and never one named in
configuration, journal files and extras shown in the plan, no command output in the private log,
unexpected errors end with a STOPPED line, low priority.

## System log noise: fixed (11:32 UTC)

The plan step showed 81% of `/var/log/syslog` came from the Google Ops Agent collector (`otelopscol`); a read-only
check found Ops Agent 2.72.0 on default settings refused by Cloud Logging (`logging.logEntries.create` denied):
the VM account `312916931539-compute@developer.gserviceaccount.com` had no project roles (its bucket access is
granted on the bucket). Each refusal was logged with a stack trace: about 150 MB a day of syslog (1.1 GB per
weekly rotation, not 1 GB a day as first said) plus 0.6 GB of agent logs, and no log reached Cloud Logging.
Owner decision "Grant the permission": `roles/logging.logWriter` and `roles/monitoring.metricWriter` on the project
(11:32:31 UTC, run by the owner in Cloud Shell). Verified 11:43 UTC: syslog entries in Cloud Logging, 0 collector
export failures in 5 minutes, queued agent chunks delivered at 11:33 with no errors since. Undo: the same two
bindings with `gcloud projects remove-iam-policy-binding`. Cloud Logging is free up to 50 GiB a month per
project; the metric volume was not measured (check Billing).
