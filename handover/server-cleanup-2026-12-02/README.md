# Server clean-up after the checked-fixes release — 2 December 2026

Owner: "make sure to remove any extra storage on the cloud, I have 40 GB, usually about 17 GB is empty".
VM `instance-20261015-185136`, root disk 38 GB usable. Owner-run through Cloud Shell; every script is in
`deploy/cleanup/` on branch `work/server-cleanup-2026-12-02` (now in `main`).

| Step (UTC) | Script | Free after |
| --- | --- | --- |
| 15:44 read-only inventory | `inventory_20261202.sh` | 6.7 GB (32 GB used) |
| 15:57–16:05 round one | `server_cleanup_20261202.sh` | 14 GB |
| 16:20–16:22 round two | `server_cleanup_20261202b.sh` | 15 GB |
| 16:28–16:29 round three | `server_cleanup_20261202c.sh` | **16 GB** (23 GB used) |

## Removed

Every folder and volume was streamed to `gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261202/`,
read back and hash-matched before removal (the bucket lifecycle deletes archives after about 35 days).

- Stopped containers of retired releases: the R47 onboarding, document-control, Arabic-training and learning-library
  apps; the 23 November trial demo (gateway, R43 app, database); the seven 27 November fresh-install checks; the R39
  and R43 demo apps; the pre-init R19 PDF copy.
- Their volumes: the 27 November fresh-install databases and filestores, the 23 November trial database.
- Release folders: `/var/lib/jakh-{onboarding-20261127, document-control-20261127, arabic-training-20261130,
  learning-library-20261130, learning-library-20261130-v2, handover-rule-20261130, handover-rule-20261130-v2,
  native-pdf-20261201, r47-existing-demo-20261123, post-reset-20261127}`; `~/r47-existing-demo-{ea6c41f4,faa5875f}`;
  `~/.jakh-releases/{public-r40-live-0fbf4490dff7, public-r41-live-e072c5b93d87, public-r42-live-f378214334b9,
  website-20261127-dms, website-20261127-r19}`.
- Golden copies: all but the two the reset and rollback use. Twelve went: six unused ones in round one; in round three
  six that only receipts and logs of earlier runs named (the reset restores only `golden.json`'s copy and reads
  `golden.receipt.json` only for a `golden.json` without the ERP identity, which today's records).
- Docker build cache (the image store went from 12 GB to 8.8 GB), three disabled snap revisions, downloaded packages.

## Kept, and why

- Live demo `jakh-demo-r47-checked-fixes-live`, its rollback app `jakh-demo-r47-native-pdf-live`, their folders
  (`/var/lib/jakh-checked-fixes-20261202` holds the pre-upgrade database copy), `/var/lib/jakh-r47-live-20261123`
  (served configuration), the training media disk, CRM/OPS, website (R21 live, R20 rollback image and folder),
  gateway, both PDF services, the live database and data volume, every image.
- Golden copies: `checked-fixes-2026-12-02T113007Z` (golden.json) and `native-pdf-2026-12-02T055747Z` (rollback).
- `~/.jakh-releases`: folders a container mounts (access presets, login, gateway, R19 PDF token, R39, R43) and
  those named by a service (`maintenance-20261030-r14`) or recorded as kept on 16 November (`ops-update-…`).
- `/var/lib/jakh-demo-reset/pre-release` (231 MB): kept because files inside it name its own path (the round-three
  check did not exclude the folder itself). It holds the 27 November onboarding and seven-workflow pre-release
  verification; a later round may archive it.
- Not touched: `/var/lib/jakh-demo-reset/runs` (338 MB of reset run history), the Ops Agent's current self-logs
  (618 MB in `/var/log/google-cloud-ops-agent/subagents`), snaps, the system.

## Why not 17 GB

The images the running services use take most of the remaining space (`/var/lib/containerd` 8.8 GB): the R47 demo
images are about 1.5 GB larger than the R40-era images of mid-November, when about 17 GB was free. Docker reports
only 14 MB reclaimable among unused image tags, because they share layers with images in use. The pre-release copy,
the reset run history and the Ops Agent log would add up to about 1 GB more.

## For future releases (28 November brief)

Each R47 release adds a golden copy, a rollback database copy and a release folder; clear the build cache and keep
only the newest two of each after a release is accepted, archive-first, as here.
