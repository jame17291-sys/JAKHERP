# Recording settings readability — R35 prepared on exact R34, NOT live

**Compact image build, 15 November 2026.** The owner's first R35 run (`3ec454b`) stopped
while building its image, before anything live was stopped or changed; R34 stayed live.
R35 now builds its image in two layers. Run only the release commit
**`b3e8bd03e3bfa35414591414588dafa4b0d7f56b`** from branch `work/r35-compact-build-2026-11-15`; do not run
`3ec454b` again, nor the never-run R33-based `9de4148`. See "Compact image build"
below for the cause, verification and owner command.

The owner screenshot shows a narrow Meeting recording setting with red "Missing"
prefixes followed by affirmative sentences (for example "The recording server
address is configured"), an unexplained demo blocker and a detached checkbox.
The server readiness failures are real. The public demo intentionally refuses
live recording; a customer installation needs SFU infrastructure/environment key,
approved notice, internal callback/upload endpoint and file-store attachment
storage. This correction does not provision hosting or enable capture.

Shared product correction, `jakh_meeting 20.0.1.0.2`:

- Give the native setting its full available width, with wrapping label/state
  rows and vertically stacked fields on narrow screens. All styles are scoped to
  the recording setting; no global Settings overrides.
- State explicitly that live recording is disabled in the public demo and point
  to the existing sample notice, consent and event workflows.
- Show actual setup actions instead of "Missing" followed by success claims.
  Distinguish hosting tasks, approved notice and secure key/file-store states.
- Keep retention and size limits visible. Keep the meeting restriction checkbox
  beside its label. Put administrator hosting details in a collapsible section.
- Translate all new messages into Arabic. Keep existing action bindings, native
  inputs, permissions, readiness checks, consent enforcement, demo refusal,
  audit, limits and secret-storage policy unchanged. No keys/addresses are read
  into the readiness HTML; all translated output is escaped.

The existing readiness policy in `models/policy.py` and capture/consent controllers
are unchanged. Customer databases use these same shared presentation files and
show customer-specific readiness, without the public-demo explanation. No
fictitious readiness, automatic approval or external recording traffic is added.

## Validation

Seven rendered-output/layout tests pass: demo blocked, incomplete customer,
ready-but-not-enabled customer, escaping, Arabic coverage, native field/action
bindings and unchanged readiness/consent gate. Three owner-runner tests pass:
exact R33 parent, meeting-only patch, inherited acceptance, transport file checksums
and shell syntax. Five native-source catalog checks pass with the pinned vendor
source supplied (no catalog skips). Existing meeting recording frontend checks
pass. Scoped Sass compiles successfully.

The actual readiness HTML renderer and compiled scoped Sass were inspected in
English and Arabic browser presentation previews. At a measured narrow viewport
of 300 px, document and row scroll widths match client widths: no horizontal
text overflow. Desktop/default preview also checked. These are presentation
previews, not native Settings browser acceptance or live acceptance.

An attempted local native database-fixture rehearsal was not executed because
automatic approval review failed with Bad Request. This was a review-service
failure, not an unsafe-action determination. No alternate native database route
was used. The prepared owner rollout must pass its isolated native upgrade,
bilingual Settings compilation/render checks and LTR/RTL bundle compilation
before live cutover. Native database/browser acceptance is not claimed complete.

## Compact image build (15 November 2026)

### What happened

The owner ran `3ec454b` (unit `jakh-recording-settings-20261115T045836`, private folder
`public-r35-live-2b3391409743`). Parent checks passed; the job stopped in
"build verified reviewed form/sidebar overlay" with `public_stop_started: false`, so the
live R34 app, database and timers were not touched. An owner-run read-only check
afterwards showed `jakh-demo-r34-live` up, Docker 29.9.1 with the containerd
`overlayfs` snapshotter, kernel 7.0.0-1017-gcp, 11 GB free of 38 GB, and the build log
tail.

Cause: every release since R19 is built `FROM` the previous live image, and the shared
`build_overlay` writes one `COPY` per file. Live R34 has **453 image layers** (R19 4,
then 26, 37, 54, 19, 56, 7, 44, 33, 34, 49 and 90 per release). R35's per-file build
needed 35 more. At step 35 of 36 the overlay mount listed 486 lower layers; its mount
options were 4,096 bytes, one more than the kernel accepts, so the last layer path was
cut and BuildKit failed with `no such file or directory`. With four-digit snapshot ids
a build step can mount at most about 485 layers.

### Fix

`deploy/release/compact_overlay.py` keeps everything the reviewed `build_overlay`
prepares (exact source files and hashes, the generated overlay and tool programs, image
tag and inspection) and replaces only the Dockerfile handed to `docker build`: one
`COPY` of the private build context to `/opt/jakh-overlay-stage/` and one `RUN` that
performs the original copy and run steps in their original order (base runtime check,
the five `jakh_meeting` files as 101:101, runtime apply and verification, the 25 tool
files, tool overlay), with the same destinations, owners and file modes, then deletes the
staged copy. The per-file Dockerfile stays in the private build folder as
`Dockerfile.per-file`. Before building it refuses a parent whose result would exceed
470 layers, and afterwards it requires the result to be exactly parent + 2 layers. R35's image will have
455 layers. R36 and R37, which call R35's configuration, inherit the compact build once
they are re-targeted: as prepared on `work/demo-readiness-2026-11-14` they accept only R35
source `3ec454b` and pin its old updater bytes, so they must be moved to `b3e8bd0` (and this
branch merged) with regenerated transports before either is offered.

A flattened base image will be needed after roughly seven more two-layer releases; that
is separate, reviewed work and is not part of R35.

The R35 updater changes only by installing the compact build; its parent (exact live
R34), files, version change, acceptance checks and rollback are unchanged. The release
is committed on its own branch from the R35 handover commit, so its source contains only
R34 plus R35, not the later unreleased R36/R37 source on `work/demo-readiness-2026-11-14`.

### Verification

- `tests/test_compact_overlay.py`: runs the real R35 `build_overlay` with Docker stubbed;
  the Dockerfile has exactly two layer instructions and every per-file instruction is
  preserved in order. The generated step program then runs the real overlay `check`,
  `apply` and tool programs on a synthetic runtime built from R34's `jakh_meeting` bytes:
  owners and modes as before, `runtime-manifest.json` records the R35 overlay and passes
  `verify_runtime`, the tool manifest lists the 25 tools, the staged copy is removed.
  Refusal without layer headroom and of unreviewed Dockerfile instructions is tested.
- Clean branch checkout of the exact committed index: publish check OK, 941 portable
  tests (one website-build skip) and 21 frontend suites pass; R35's tests anchored to the
  release commit pass. The transport now carries 160 checksum-verified files (the 159
  before plus `compact_overlay.py`).
- Not run: an actual Docker build (no Docker on the laptop), hosted rehearsal/rollout and
  live Settings browser acceptance. The first real two-layer build is the owner's run.

### Owner command (Google Cloud Shell only)

Run in **Google Cloud Shell** (`jame17291@cloudshell`), not on the VM and not in the
Claude app, and not while a cleanup or another release is running.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=b3e8bd03e3bfa35414591414588dafa4b0d7f56b
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r35-compact-build-2026-11-15
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_recording_settings.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `jakh-recording-settings-<UTC time>` and streams that unit's journal; the
first visible difference from the failed run is a short build phase. If the Cloud Shell
display stops updating, do not start it again; check read-only over
`gcloud compute ssh`. Record the final receipt and live Settings checks (English and
Arabic) before marking R35 live.

## Re-targeted rollout (exact R34) — first attempt, superseded by the compact build

`deploy/release/update_public_recording_settings.py` now accepts only the owner-confirmed
live R34: app `jakh-demo-r34-live`, image
`sha256:fe01e989a59ce0e047201a9e8f9188a42440c9b2ca9b85a650acfa1dd384579c`, source
`1f44955818ba21a70afeee5123b52171a2691c46`, receipt `public-r34-live-b2878fd6fc45`,
release `jakh-demo-20261115-r34` ([R34 receipt](../app-icons-r34-2026-11-15/live-result-summary.json)).
The full image is recorded, so the inherited exact check compares it with the running
container, committed state, passed receipt, labels, facts, startup guard, volumes,
gateway, golden and backup destinations; nothing is adopted. R34 stays the rollback
parent. It reuses the deployed R34 recipe (R31 controller): matched checkpoints,
private original-role rehearsal, fresh empty customer probe, access/data/Studio
preservation, idempotent sample replay, PDF, response time, offsite recovery/restore,
nightly reset, rollback, and the R32-R34 search-icon, module-icon, top-bar and
vendor-icon checks, before R35's recording-settings check.

`deploy/release/run_public_recording_settings.sh` transports 159 checksum-verified files
(everything R34 shipped, the five `jakh_meeting` runtime files and the updater) and runs
`jakh-recording-settings-*` on the VM; it survives a Cloud Shell disconnect. Only the
five `jakh_meeting` files change at runtime; `settings.scss` is the only new one.

Also fixed while re-targeting: the 24 new Python readiness messages (including the
shared "Recording notice" and "Approved" entries) were not marked `odoo-python` in the
Arabic catalogue, so the engine would have shown them in English to Arabic users.

### Re-target verification (15 November 2026)

- Clean checkout of the exact committed index: publish check OK, 937 portable tests
  (one website-build skip) and 21 frontend suites pass.
- Existing synthetic staging database (not live or retained practice data): upgrade
  of `jakh_meeting` with no errors; 41 native `jakh_meeting` tests, 0 failed.
- The R32-R35 acceptance chain on that database (public-demo flag set only inside the
  rolled-back check transaction): search icons LTR/RTL/JS, 13 module icons, top-bar
  fit, 726 vendor icons replaced, and recording settings rendered in English and
  Arabic with the demo explanation, six setup rows and LTR/RTL scoped styles.
- Not run: hosted rehearsal/rollout and live Settings browser acceptance.

### Earlier owner command for `3ec454b` (ran 15 November 2026 and stopped at the image build; do not rerun)

Run in **Google Cloud Shell**, not on the VM and not in the Claude app. Do not run it
while a cleanup or any other release is running; the controller's reset lock also
refuses overlapping releases.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=3ec454ba934d1cb8889095a22eba11ec0f92fbf4
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_recording_settings.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `jakh-recording-settings-<UTC time>` and streams that unit's journal. If the
Cloud Shell display stops updating, do not start it again: check read-only with
`systemctl list-units --all "jakh-recording-settings-*"` and
`sudo journalctl -u "jakh-recording-settings-*" -n 20` over `gcloud compute ssh`.
Record the final receipt and actual live Settings browser checks (English and Arabic)
before marking R35 live.

## Original R33-based preparation (superseded)


`deploy/release/run_public_recording_settings.sh` transports 62 checksum-verified
files and runs `update_public_recording_settings.py` as `jakh-recording-settings-*`
on the VM. It survives Cloud Shell disconnection. Only five jakh_meeting runtime
files change; settings.scss is the sole new runtime file. The R33 controller
retains its existing matched checkpoints, private original-role rehearsal, fresh
empty customer probe, access/data/Studio preservation, idempotent sample replay,
PDF, response-time, offsite recovery/restore, nightly reset and rollback gates.
Additional acceptance checks require the actual public-demo refusal, six rendered
setup rows, correct English/Arabic demo explanation and compiled scoped styles in
both writing directions. No readiness flag is changed to force a pass.

The exact accepted parent is **R33**, source
`efc050280f445bc0a6cac204b7aba50c58413d7f`, receipt
`public-r33-live-5b913aafe806`. Its full image is adopted from Docker only when the
inherited check also matches running state, committed private state, exact source,
passed receipt, release and labels. A newer release must not be downgraded.

This prepared release uses R35 to avoid the concurrent R34 app-icon work. R34 is
not silently bundled. If R34 or another release becomes live first, do not run
this R33-based recipe: rebase/review its exact-parent guard and preservation tests
before providing another pinned command. Do not overlap with cloud cleanup or
another deployment. No deployment has been launched by the agent.

After publication, owner command pattern:

```bash
(
  set -euo pipefail
  JAKH_FIX_REF=FULL_REVIEWED_COMMIT
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show \
    "$JAKH_FIX_REF:deploy/release/run_public_recording_settings.sh" |
    bash -s -- "$JAKH_FIX_REF"
)
```

Direct agent SSH remains prohibited by the earlier automatic approval rejection;
use owner Cloud Shell. Keep the source, test result and deployment outcome on
GitHub. Record final service/receipt and actual live Settings browser checks before
marking R35 live or completed.
