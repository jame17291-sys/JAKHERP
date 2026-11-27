# Brief for whoever runs the demo (ERP) releases — keep the server from filling up (28 November 2026)

**Audience:** Codex or any agent that prepares and runs JAKH demo releases (the R47 series) on the VM
`instance-20261015-185136`. **Owner request (28 November 2026):** "Yes, write it", after asking why the disk was full
again a day after space had been freed.

## What happened

| When (UTC) | VM free | Note |
|---|---|---|
| 16 Nov, after the archive-first clean-up | 17 GB | `handover/server-cleanup-2026-11-16/` |
| 23 Nov | 10.5 GB | R47 work starts |
| 27 Nov 06:45 | 5.0 GB | |
| 27 Nov 19:21 | 1.0 GB | about 16 R47 demo releases in four days |
| 28 Nov, after four clean-ups | 8.8 GB | `deploy/CURRENT-RELEASE.md`, 27–28 Nov entries |

Measured on 28 November (owner-run, read-only):
- **Docker images are not the cause.** Each R47 image adds only kilobytes to about 10 MB of its own layers
  (`docker system df -v`). Removing 15 stopped-release images freed 0.6 GB; retiring one more rollback image freed 26 kB.
- **The cause is demo data that is never pruned:**
  - `/var/lib/jakh-demo-reset/golden/` held about **5.5 GB**: a golden copy (database dump + 138 MB filestore) for
    almost every demo release since 26 October, including names such as `onboarding-…`, `seven-pack-…`,
    `sandstone-document-control-…`.
  - One `/var/lib/jakh-<release>-<date>/` folder (rollback copy, first-check copies, failed attempts) per R47 release:
    about **4.3 GB**, never removed when the release was superseded.
  - Docker build cache from building images on the VM: about 4.3 GB (only about 0.3 GB reclaimable).

Everything removed on 27–28 November was archived first to
`gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-2026112{7,8}/` with a read-back SHA-256 match
(the bucket lifecycle deletes archives after about 35 days). Scripts: `deploy/cleanup/server_cleanup_*_2026112*.sh`.

## What to change in the demo release tooling

1. **Keep the last two of each, every release.** After a release is accepted, keep only the newest two golden copies
   and the newest two `/var/lib/jakh-<release>` folders (the live release's and its rollback's). Archive-first to the
   bucket, read back, then delete; never delete what a container mounts, a unit/timer/cron names, or `golden.json` points to.
2. **Fix `demo_reset.py` `prune()`.** It keeps the last two by **sorted name**. Golden folders are now named with
   prefixes (`document-control-…`, `onboarding-…`, `sandstone-…`, `seven-…`) as well as bare timestamps, so name order
   is not age order: it can keep the wrong two and could delete the golden `golden.json` points to. Sort by the
   timestamp suffix or by mtime, and always exclude the pointed-to stamp.
3. **Save goldens through one path.** The R47 releases appear to create golden copies outside `stage_golden`, so its
   prune never ran for them. Route every golden through the same function (or call the fixed prune after each one).
4. **Check which golden the 02:00 reset restores.** On 28 November the clean-up kept `golden/2026-11-17T133621Z` and
   `golden/2026-10-30T150418Z` because reset files still name them. If `golden.json` still points to 17 November, the
   nightly reset may restore an R43-era company onto the R47 demo. Confirm `golden.json` names the current
   document-control golden.
5. **Refuse to start a release below 5 GB free** (the release itself needs room for an image, a rollback copy and a
   golden), and say so plainly to the owner.
6. **Build images off the VM** (Cloud Shell or Cloud Build, then transfer), or prune the VM's build cache after each
   successful release, so build leftovers do not accumulate on the server.
7. **Two 23 November folders are still mounted** by stopped containers: `/var/lib/jakh-r47-existing-demo-20261123`
   (1.3 GB) and `/var/lib/jakh-r47-live-20261123` (291 MB). Retire those containers and folders together when they are
   no longer a rollback.

## Also: website changes go through Git and the website release

On 27 November a Document Management section went live on jakh.net from **uncommitted** edits in
`JAKH-ERP/wt-web-r17`, outside `deploy/release/website_release*.py`. The edits were rescued into commit `80a010d8` and
released as part of website R20 (`handover/website-r20-2026-11-27/README.md`). For future website changes: commit to a
`work/website-r*` branch, prepare a guarded release (manifest + tests), and let the owner run it.
