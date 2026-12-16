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
