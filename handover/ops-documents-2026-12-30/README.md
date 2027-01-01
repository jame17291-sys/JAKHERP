# JAKH CRM: a Documents page for JAKH's own files — 30 December 2026

**Live on ops.jakh.net since 30 December 2026, between 10:57 and 11:00 UTC**, from commit
`59dbd37ccf8d27dcbd7583ad275afaa759390abe` (PR #82). See "Live result" below. Don't run that update again.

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
- Docker was not run on the laptop; CI built the image. The server part is under "Live result".

## Schema 12 → 13

Two new tables, `library_documents` and `library_files`; nothing existing changes. The previous
image supports schema 12 only, so `update-rollback` refuses after this update. Going back means
restoring the backup the update makes first (`deploy/CRM-RUNBOOK.md`, "Restoring a backup").

## Live result — 30 December 2026

- The owner ran `plan`, `update`, `status`, `backup` and `restore-test` from the shipped commit and
  reported that the run reached its last line. Each stage has to pass before the next one starts. The
  stage output itself was not returned, so no receipt values are recorded here.
- Before the stages, the shipped copy was checked against the commit: all 3,603 files, one SHA-256.
- Checked from outside: `ui.js` and `app.css` equal the commit's; `app.js` differs only in the version
  stamps the server adds to its imports. `/api/library` asks for a sign-in (401; it was 404 before).
- Signed in as an admin: **Documents** is in the menu; a PDF was added as "Admins only" and downloaded
  back with the same SHA-256. The other roles' view was checked on the local copy only.
- The shipping step took about 15 minutes: the source is about 150 MB and the copy prints nothing. The
  first window was closed meanwhile and the copy went on by itself. What to do then is in
  `deploy/CRM-RUNBOOK.md`, "Later CRM releases".

## The update as planned (done; kept for reference)

With `<commit>` = the full reviewed commit:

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
`restore-test` reports `"integrity": "ok"` and `"foreign_key_problems": 0`. The image before this
change was `jakh-crm:dde58d4b71ba`.
If a stage stops, read its output before running anything again.

Then sign in: **Documents** is in the menu between Support and Reports.
