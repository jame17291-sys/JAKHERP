# R47 image source recovery · 16 December 2026

The owner supplied the attached files from the ERP container
`jakh-demo-r47-role-centre-fix-live`. Each file under `observed-opt/` is an
unchanged copy of the corresponding path below `/opt`. The independent
networkless scan of the immutable image confirmed every byte count and SHA-256.
The table in `recovered-files.csv` records original ownership and modes.
Git stores the bytes, not the container's access permissions.

* Image and local repo digest suffix — `sha256:cf809bac2e1e50dc8e1de184d846894f0212cae6e1b0287659325c3f739d6837` (linux/amd64, 68 layers).
* Release — `jakh-demo-20261210-role-centre-fix`. The older image labels identify R47. The later AI Review package was absent.
* Source audit baseline — `ad28a04283f1da050c51bd0684fa0d3f13963a85`.
* Filesystem listing — 53,282 paths, no read errors, normalized digest `c9b08a7ee2559d854597b5bd7b76d97525d04e1e066f3dc8d4d0f48096303603` from `deploy/release/flatten_image.py`.

## What was recovered

The owner supplied four original runtime and release records in the audit
and facts downloads. The separate source export contained 25 retained R47
controls and the readability parent manifest. The migration export contained
eight older R44 and R45 scripts, including two repeated byte sequences.
Those 34 paths had no matching source blob in the audited Git history.
All 38 paths are listed separately, including the repeated scripts.

* Source archive SHA-256 — `ac8687c989a93af77fbd9dc5930148af4b84bf384fed0273b220868bc7fd970f`.
* Migration archive SHA-256 — `3c030a15b8b8e26788c08f0d3eb33ecdf34e6c99603fd79bfb75a833e50c742c`.

These are historical inputs and provenance. Do not execute the retained
deployment controls or migration scripts during image assembly or start-up.
The stored launcher is distinct from the host's guarded serving controls.
No database, filestore, training media, secrets or user configuration is included.
This record confers no deployment or cleanup authority.

## Image verification

Build commit `62f4d09dab14b3cd206d2900295cae24812d49af` produced the verified
Linux amd64 single-layer archive. The SHA-256 values identify distinct objects.

| Object | SHA-256 |
| --- | --- |
| Uncompressed rehearsal archive | `9eac839370743692bd515ad99c6ae0e19e184ace2737731e06d73458a2e21a6f` |
| Image configuration | `74ca8de200794e7a4a83927e9cf90ec86d584ffa1e63f15f321d3add2f8a0a72` |
| Uncompressed layer | `5675e13431ff9fb5e68b556a3a1c50a6914e8f521ca0d0c835a97306084d8f76` |
| Docker Engine 29 image ID observed during rehearsal | `bcb5a2b81405a97657a224bc66ca2815d2ce5db137238b60d99cc0cf29fb8f20` |

The 22,004 application paths and 14,455 runtime files matched the captured
role-centre baseline. All 166 module identities and 13 custom versions matched.
The later AI Review change on main was absent from that baseline. Use the
[pinned recipe](../../deploy/role-centre/README.md) to reproduce this selection.
The corrected test harness in `6ee21fe1` passed all 1,203 native tests on Arm.
It leaves the original test files in the shipped image.

The whole system image differs outside the application. Of 5,128 content
differences, 5,108 were reproduced from Python cache timestamps. The other
20 cover two native libraries and their wheel indexes, six regenerable caches,
six installation logs, two machine IDs and two system account files. The last
two matched the saved live whole-file digests after substituting only the
recorded build day in memory. All entries were locked. No account data is
included in this record.

The isolated rehearsal exercised the guarded launcher, a private golden
pointer, 76 preserved accounts, injected failure recovery and image rollback.
It did not switch the public gateway, run the real timer or change the golden.
This is evidence for review only. Do not use an addon-upgrade release package
or capture a new golden for this image-only change.

## Host reset maintenance

The installed reset digest recorded during rehearsal matches the version of
`deploy/release/demo_reset.py` at `01ca3ee5bf1bce813e69469b4b3a0af7d9a47355`.
Its safety-copy failure handler restarts the unchanged app on storage or
adapter errors. This branch preserves that handler. The installed release
dependency was separately identified at `f671a4efd64288759aa20202e81f7a919175980e`.
Do not implicitly replace either host file when changing the image.

Golden capture now leaves older copies for the existing weekly
[archive-first job](../server-retention-2026-12-09/README.md). It protects
the active pointer, the two newest copies, recent copies and referenced data.
If that job is unavailable, capture leaves the copies on disk. The reset
tool itself only expires timestamped scratch runs and keeps the latest three.
The old transport checksum remains bound to the original reset source in
`tests/fixtures/r29/deploy/release/demo_reset.py`. That file is test data only.
Local tests simulate these changes. No host installation is part of this work.
