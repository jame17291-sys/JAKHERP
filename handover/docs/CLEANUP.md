# Local cleanup record

Completed 20 October 2026. The only active local ERP workspace is the parent
JAKH-ERP folder. Four dated workspaces were consolidated: the original ERP
build, latest ERP work, branding/framework work and the newer website work.
Each former folder now contains a small relocation pointer only.

## Removed from working source

- Superseded login PNG: 2,976,443 bytes; current WebP retained.
- Three unreachable legacy website preview files: 62,963 bytes.
- Old generated framework/runtime copies, failed rehearsal controllers,
  upload packets, repeated release archives, temporary build output and caches.
- Sixteen redundant ERP downloads/old prototype files, after exact preservation.

No active dynamically registered model, view, access rule, accounting control,
framework dependency, compatibility entry point or legal notice was removed.
The cached-browser website assets are intentional compatibility material and
remain in a hash-verified retained-assets manifest.

## Recoverability

Before cleanup, 635,535 old files representing 14,415,394,090 logical bytes were
preserved as 148,772 unique objects in a private content-addressed ZIP. The ZIP
is 2,184,616,738 bytes. Every object was reopened and checked against SHA-256;
all original file sizes/timestamps and symlink targets were rechecked before
removal. A sample file was restored and compared byte for byte. Rebuildable
dependency caches, node_modules, virtual environments and bytecode were excluded.
Current working dependencies were separately recreated and tested before cleanup.

The recovery folder also retains the complete older Git history bundle, the
unique review-controls bundle and the original browser prototype archive.
It can contain private data and credentials. It is excluded from publication
and normal search; do not upload or inspect it as application source.
Use `tools/recover_local_files.py --prefix <old-path-prefix>` to list a requested
subset, or add `--restore-to <new-absent-directory>` to recover it. Symlinks and
special files are not automatically restored. No service is started by recovery.
This is local file preservation, not a new production restore/RPO/RTO guarantee.

All four old local test workspaces are cleared, and the three running obsolete
PostgreSQL clusters were stopped normally before the archive. The unrelated
JAKH CRM server, CRM files and separate riddle project were left in place.
Live jakh.net, cloud containers/databases/backups, credentials and business
records were not changed during this cleanup.

## Validation

The relocated ERP source passed 240 Python checks without skips and nine
frontend suites, including actual pinned native compiler/RTL branches.
The relocated framework passed 11 checks. Website build plus all 49 tests
passed, with all 56 HTML pages byte-identical to published R6. Gateway checks
passed 14, with one optional local Nginx container check unavailable.
After old-folder removal, the Python dependencies, PostgreSQL16.15 and RTLCSS4.3.0
still load from their consolidated locations. Native business-database regression
and a fresh successful owner login remain separate tasks.

`SOURCE-MANIFEST.json` records the completed source snapshot. Run
`.venv/bin/python -B tools/verify_handover.py` to check it and the preserved
framework inventory. Future intentional edits will naturally change hashes.

The unmerged review patch under operations/pending-review is preserved work,
not dead code; it is the first functional reconciliation task for Claude.
