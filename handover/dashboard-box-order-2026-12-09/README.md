# Drag the boxes on every dashboard — LIVE 9 December 2026, 18:05 UTC

Owner: "can we apply the box dragging across all dashboards in the ERP?", then "start the drag-and-drop for all
dashboards", then "Prepare release". **Status: live.** Release `jakh-demo-20261209-dashboard-order` (app
`jakh-demo-r47-dashboard-order-live`), source `00950100`, release files `866c43ad`. Rollback: the kept report-order app
`jakh-demo-r47-workspace-order-live` and the pre-upgrade database copy (the `rollback` step below). Owner run and
browser check: `deploy/CURRENT-RELEASE.md` (9 December, 18:05 UTC) and "Owner run" at the end of this file.

## What changes

| Page | Boxes | Saved in |
| --- | --- | --- |
| Home screen | the app tiles | `res.users.jakh_page_orders["home"]` (new) |
| The 13 area overviews | the section cards | `res.users.jakh_page_orders["area:<menu XML ID>"]` (new) |
| Reports hub | the report topics | `res.users.jakh_page_orders["report_hub"]` (new) |
| Role centres | the sections (key figures, chart, reminders…) | the existing `jakh_role_centre_layout` (hidden sections stay hidden) |
| Project overview | the 13 reports (unchanged behaviour) | the existing `jakh_workspace_order` |

Not changed: the seven construction spreadsheet dashboards (charts placed on spreadsheet cells, not separate boxes)
and My Dashboard (Odoo's own board, which already drags).

One shared helper, `addons/jakh_core/static/src/reorder.js` + `reorder.scss`, now drives every page, the Project
overview included: a grip on each box's top edge (shown on hover, focus, while dragging and always on touch screens),
mouse/pen/touch drag with Escape to cancel and scrolling near the page edges, arrow keys (mirrored in Arabic), Home and
End, a screen-reader announcement after each move, "Reset layout" while the order differs from the standard, and a
warning when a save fails. Orders hold menu XML IDs (ids for menus without one) and report-topic codes; a box the person
cannot see is never shown by a saved order, and new boxes appear after their standard neighbour. The page orders reach
the browser with the session (`ir.http.session_info`), so pages draw in the saved order without an extra request.
`res.users.set_jakh_page_order(page, order)` writes only the caller's own field and refuses unknown page names, keys of
the wrong shape, repeats and more than 200 keys or 40 pages.

Versions: `jakh_core` 20.0.2.35.2 → 20.0.2.36.0 (new field), `jakh_operations` 20.0.6.29.4 → 20.0.6.29.5.
After review (`00950100`): the reset bar's `:has(> .btn)` rule became a rule on the button (libsass 3.6.5 compiles both
changed stylesheets), and the overview no longer re-exports `sameOrder`.

## Checks (this Mac)

- `node tests/test_dashboard_reorder_frontend.mjs` (new): helper (pointer drag, no swing-back, Escape, main button only,
  keyboard incl. right to left), home apps, area cards, report hub topics (only visible topics move), role-centre
  sections (hidden ones skipped and kept hidden), saving, session copy, reset, failed save.
- Every `tests/test_*_frontend.mjs` passes; four existing ones now load the shared helper (`tests/reorder_context.mjs`).
- `tests/test_arabic_catalogs.py` passes (10 new `jakh_core` Arabic entries; the retired operations grip hint removed).
- Native test added, not run here (needs the Odoo test database):
  `addons/jakh_operations/tests/test_role_centre.py::test_dashboard_box_orders_are_each_users_own_and_checked`.
- Full portable Python suite: 1,314 tests, 15 errors, all from this Mac's Python 3.9 and missing libraries
  (`markupsafe`, `dateutil`, `reportlab`, `tarfile` `filter`), none in the changed files.
- `scripts/verify_publish_tree.py`: ok.

## The release

- **Payload** (`build-payload.py`, from Git): the 14 runtime files of `00950100` (12 replaced, 2 added: `reorder.js`,
  `reorder.scss`), Python rewritten as the runtime build does. The live runtime is `a6520dd6` for every addon file (the
  build of `83954829` plus the six report-order files); the five report-order files this release replaces were checked
  against what that release shipped (its `payload.json`, `b008f9d7…`), and the `jakh_core` manifest and catalogue
  against what the 2 December release shipped. The test file is not shipped.
- **Image** (`release-controls/erp-overlay.py`, inside `docker build` on the VM): refuses unless the runtime is the
  report-order release (receipt source `b008f9d7…`), each replaced file is its reviewed parent, each added file is
  absent, and the live versions are `jakh_core` 20.0.2.35.2 and `jakh_operations` 20.0.6.29.4.
- **Rollout** (`release-controls/erp-rollout.py`, today's reviewed controller): inspect, backup, prepare (rehearsal on
  an isolated copy of the nightly baseline), promote (rollback copy, upgrade, checks, switch), rollback. Upgrading
  `jakh_core` reloads the modules that depend on it (versions unchanged), as on 2 December; the before/after snapshot
  must still be identical apart from the two versions. New in the feature check: the compiled backend styles (left to
  right and right to left) and scripts must contain the drag helper, so a bundle that does not build stops the release
  before the live switch. It refuses between 20:30 and 22:45 UTC and below the measured free-disk minimum (at least
  5 GB). The Training Library list is read from this release's own folder.

### Checked locally

| Check | Result |
| --- | --- |
| Addon changes `a6520dd6` → `00950100` | exactly the 14 shipped files (2 added) + 1 test file; nothing removed |
| Replaced report-order files | parents equal the files the live report-order release shipped |
| `jakh_core` manifest and catalogue | parents equal the files the 2 December release shipped (Python rewrite matches the server build) |
| Overlay on a stand-in runtime of the live files | accepted; all 14 files then equal the payload; receipt names the new release and both versions |
| Overlay run a second time / a changed parent / an added file already present | refused each time |
| Controller | compiles; its snapshot and feature scripts compile; upgrade `jakh_core,jakh_operations` |
| Stylesheets | libsass 3.6.5 compiles `reorder.scss` and `project_workspace.scss` |
| Scripts and templates | `node --check` on the four changed scripts; the three templates parse |
| Frontend and Arabic tests | pass |

Not checked: the VM, the live data, the native Odoo test, and the browser. Step 3 runs the upgrade and every check on an
isolated copy before anything live changes.

## Owner steps (Cloud Shell)

Run each step once, in order, outside 20:30–22:45 UTC, and not on Sunday 05:30–06:30 UTC if the weekly clean-up timer is
installed (both use the reset lock; the second to start simply stops). Paste each step's output before the next.

### Step 1 — copy the release files to the VM and run the read-only check (about 2 minutes, changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=866c43adfe839346a067abbeb65245e219654dee
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin main
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" archive --format=tar.gz -o "$HOME/dashboard-order-20261209.tgz" "$REF:handover/dashboard-box-order-2026-12-09/release-controls"
  gcloud compute scp "$HOME/dashboard-order-20261209.tgz" jame17291@instance-20261015-185136:/tmp/dashboard-order-20261209.tgz \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    D=/opt/jakh-dashboard-order-20261209
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/dashboard-order-20261209.tgz -C $D
    printf "%s\n" \
      "78ec55ada2a4a3dabb45e24c4937b5a56b1b9f7c24099b8264f2c8de534d694a  .dockerignore" \
      "de0a5b587e2ec9c2b6c90c778baaf27ee399df868320dfb63883a696d48cb47f  Dockerfile" \
      "d909cb9bc77ed2bb5b232dffa9c322455dfc38783d5d89ba99c3933165edd022  erp-overlay.py" \
      "836464b44c7201e43cc6a561fd1fb04819c5be76ee53bb70ce688353d8d6a4be  erp-rollout.py" \
      "3b462f304338cfad6bc76d58c73b8264c3244864e6cbcfc526d0e48702cb0c20  payload.json" \
      | sudo sh -c "cd $D && sha256sum -c"
    S=/var/lib/jakh-dashboard-order-20261209
    sudo install -d -m 700 $S
    sudo test -e $S/media-manifest-20261209.json || sudo install -m 600 /var/lib/jakh-workspace-order-20261208/media-manifest-20261209.json $S/
    echo "aa84c515ec5af1f6ff163e57e114e0aafb3e6d98b7ad9cb579af65169d42f6d2  $S/media-manifest-20261209.json" | sudo sha256sum -c
    sudo systemd-run --unit=jakh-dashboard-order-inspect --collect --wait --working-directory=$D \
      /usr/bin/python3 -B erp-rollout.py inspect || true
    sudo journalctl -u jakh-dashboard-order-inspect --no-pager -n 25 -o cat; df -h / | tail -1; date -u
  '
)
```

Good: six `: OK` lines (five files and the Training Library list), then `JAKH_DASHBOARD_ORDER_PREFLIGHT {...}` with
`"parent_files_checked": 14`, `"module_versions": {"jakh_core": "20.0.2.35.2", "jakh_operations": "20.0.6.29.4"}`,
`"pdf_service": {"ok": true, "browser": true}` and `free_bytes` above `minimum_bytes`; no `Traceback`. Anything else:
stop and paste it; nothing has changed.

### Step 2 — fresh off-VM backup with a restore check (about 1–20 minutes, the demo keeps running)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-dashboard-order-backup --collect --wait --working-directory=/opt/jakh-dashboard-order-20261209 \
      /usr/bin/python3 -B erp-rollout.py backup || true
    sudo journalctl -u jakh-dashboard-order-backup --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_DASHBOARD_ORDER_BACKUP_VERIFIED {...}` and no `Traceback`.

### Step 3 — build and rehearse on an isolated copy (about 20–40 minutes, the live demo is not changed)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-dashboard-order-prepare --collect --wait --working-directory=/opt/jakh-dashboard-order-20261209 \
      /usr/bin/python3 -B erp-rollout.py prepare || true
    sudo journalctl -u jakh-dashboard-order-prepare --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_DASHBOARD_ORDER_REHEARSAL {"module_versions": {"jakh_core": "20.0.2.36.0", "jakh_operations": "20.0.6.29.5"},
"field": "res.users.jakh_page_orders", "arabic": true, "bundles": "ltr, rtl, script", ..., "unchanged": {...}}` and no
`Traceback`. If it says the upgrade changed something or a check failed, nothing live was touched: paste the lines
(details in `/var/lib/jakh-dashboard-order-20261209/rehearsal-differences.json` on the VM). If Cloud Shell disconnects,
the step carries on on the VM: use the status block below, and do not start it again.

### Step 4 — go live (about 10–15 minutes; the demo is unavailable for about 5–10 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    sudo systemd-run --unit=jakh-dashboard-order-promote --collect --wait --working-directory=/opt/jakh-dashboard-order-20261209 \
      /usr/bin/python3 -B erp-rollout.py promote || true
    sudo journalctl -u jakh-dashboard-order-promote --no-pager -n 25 -o cat; date -u
  '
```

Good: `JAKH_DASHBOARD_ORDER_LIVE {"release": "jakh-demo-20261209-dashboard-order", "app":
"jakh-demo-r47-dashboard-order-live", "pdf_service": {"ok": true, "browser": true}, ...}`. If it fails, it puts the
database back from the rollback copy and restarts the report-order app and the nightly pointer by itself; paste the lines.

### Only if needed — return to the previous version (about 5 minutes)

After a successful Step 4, if something misbehaves: run the Step 4 block with `promote` replaced by `rollback` and
`jakh-dashboard-order-promote` by `jakh-dashboard-order-rollback` (three places). It puts back the database copy taken
just before the upgrade and restarts `jakh-demo-r47-workspace-order-live`. Anything entered on the demo after Step 4 is
lost (the nightly reset would replace it anyway), including dragged layouts.

### Status, if Cloud Shell disconnected (read-only)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    systemctl list-units --all --no-legend "jakh-dashboard-order-*"
    sudo journalctl -u "jakh-dashboard-order-*" --no-pager -n 20 -o cat; date -u
  '
```

## After the release

A browser check on the live demo in English and Arabic: drag and keyboard on the home apps, an area overview, the
Reports hub and a role centre; the order survives a reload; Reset layout; the Project overview as before. The weekly
retention rule then treats this release as live: the report-order app becomes the kept rollback, and the older release
folders go once 14 days old.

## Owner run (9 December 2026)

| Step | UTC | Result |
| --- | --- | --- |
| 1 inspect | 17:51 | six `: OK` (five files and the copied Training Library list); `parent_files_checked` 14; 20.0.2.35.2 and 20.0.6.29.4; PDF service healthy; 10.8 GB free, minimum 5.4 GB |
| 2 backup | 17:52–17:53 | off-VM backup `2026-12-09T175209Z` restore-verified: 78 users, 2 companies, 166 modules, 2,095 attachments, 1,779 filestore entries |
| 3 prepare | 17:54–17:59 | rehearsal passed: 20.0.2.36.0 and 20.0.6.29.5, field, Arabic, bundles ltr, rtl and script; unchanged: 78 users, 429 group links, 202 preset groups, 1 extra group, 195 group inheritances, 2,625 access rules, 729 menus, 189 server actions, 68 scheduled actions, 138 parameters, 270 table counts, 166 modules |
| 4 promote | 18:01–18:05 | live: `jakh-demo-r47-dashboard-order-live`, PDF service healthy, the same checks on the live database; one saved Project overview order kept |

Browser check (Claude, about 18:06–18:20 UTC), signed in as the owner: home (16 tiles; key move, reload, reset),
Projects overview (11 cards; key move and a real mouse drag), Reports hub (13 topics; Home key), Arabic right to left
(order carried over, Arabic labels, hint, announcement and reset button, left arrow moves forward), Project overview
(13 reports, Arabic grips). No browser errors; everything left in the standard order, interface back in English. Not
browser-checked: role-centre sections (the owner's account has no designation). The side-menu app list keeps the
standard order by design.
