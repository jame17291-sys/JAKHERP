# Live ERP role-centre fix: bring it into Git — started 15 December 2026

**Why:** the owner's read-only VM check (15 December, 08:09 UTC, see `START-HERE.md`) found the live ERP app is
`jakh-demo-r47-role-centre-fix-live` (release `jakh-demo-20261210-role-centre-fix`), made after the dashboard
follow-ups release, and that neither release was recorded in Git. `main` is behind live, so no ERP release may be
built from `main` until the fix's source is in Git.

**Status:** read-only inventory prepared; waiting for the owner's output. Nothing on the VM was changed.

## Step A — inventory (read-only)

[inspect.py](inspect.py) runs on the VM as root, sent from Cloud Shell. It reads the running apps and the source
receipt inside each running ERP app, the `/opt/jakh-role-centre-fix-*` and `/opt/jakh-dashboard-followups-*`
folders (file names, sizes, SHA-256, `payload.json`, the controller's description) and the names of the files in
their `/var/lib` state folders plus their small JSON receipts. It never reads database copies, starts or stops
nothing, and prints only `CHECK <name> <json>` lines. Tested on a stand-in folder layout, not on the VM.

Next, from its output: compare each payload file's SHA-256 with Git at the recorded source commit. If all match,
the source is already in Git and only the record is missing; otherwise fetch only the files that differ.
