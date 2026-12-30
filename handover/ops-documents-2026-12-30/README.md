# JAKH CRM: a Documents page for JAKH's own files — 30 December 2026

**In source, not live.** ops.jakh.net gets it with the next owner-run CRM update (below).

## What it does

- **Documents** in the menu: JAKH's own files (proposals, price notes, signed copies), each with a
  title, a note, who can open it and every version of its file.
- Only admins add, change, add a version or delete. A document is for **Admins only** (the default) or
  for **Everyone on the team**; the other roles get neither the entry nor the file (404) of an
  admin document.
- Staff only: nothing links it to the customer portal, and the ticket file addresses
  (`/api/files/…`, `/portal/files/…`) only know ticket files.
- PDF, Word, Excel, CSV, text and images up to 5 MB, checked by their first bytes like ticket
  attachments, and only served as downloads.
- A file is sent in parts of 512 KB, because the gateway takes requests up to 1 MB on ops.jakh.net.
  **No gateway change is needed.** Parts wait in memory for 15 minutes at most.
- Files are in the database, so the daily SQLite backup and the weekly restore test cover them. The
  JSON export lists them without their contents, as for ticket files.

## Checks run

- `npm test` in `crm/`: 154 passed (7 new in `tests/library.test.mjs`: parts and download, roles,
  portal, versions, refusals, backup and restore, delete).
- A database made by `main` at `dad2ac10` (schema 12) opened with this version: schema 13, integrity
  ok, the same records, `restore-test` of its backup ok.
- In a browser on a local copy with sample data: add (1.3 MB, three parts), a wrong file refused, a new
  version, both downloads complete, change of access, the sales role's view, delete; at 1280 and 375 px.
- Not run here: Docker (CI builds the image) and anything on the server.

## Schema 12 → 13

Two new tables, `library_documents` and `library_files`; nothing existing changes. The previous
image supports schema 12 only, so `update-rollback` refuses after this update. Going back means
restoring the backup the update makes first (`deploy/CRM-RUNBOOK.md`, "Restoring a backup").

## Update ops.jakh.net — owner-run, Google Cloud Shell

After this work is merged into `main`, with `<commit>` = the full reviewed commit:

```bash
[ "$(hostname)" != <vm> ] && (
  set -euo pipefail
  S="$HOME/jakh-publish-dcwaWA/source"
  git -C "$S" fetch origin main
  git -C "$S" show "<commit>:deploy/release/run_ops_update.sh" | JAKH_OPS_BRANCH=main bash -s -- <commit>
)
```

It ships that commit to a new folder on the VM and runs `plan`, `update` (backup first, the new image
offline on a copy of it, then the swap and the gateway checks), `status`, `backup`, `restore-test`.

Expected: `update` reports `"tag": "jakh-crm:e8e1c754aad2"`, `status` shows schema 13 and `healthy`,
`restore-test` reports `"integrity": "ok"` and `"foreign_key_problems": 0`. `main` before this
change is `jakh-crm:dde58d4b71ba`; its page files are the ones ops.jakh.net served on 30 December.
If a stage stops, read its output before running anything again.

Then sign in: **Documents** is in the menu between Support and Reports.
