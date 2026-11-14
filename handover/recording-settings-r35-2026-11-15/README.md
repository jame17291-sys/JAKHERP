# Recording settings readability — prepared 15 November, NOT live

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

## Prepared owner rollout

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
