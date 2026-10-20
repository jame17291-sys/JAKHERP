# JAKH ERP continuation instructions

**From 20 October 2026 GitHub is the source of truth.** `erp/` is the Git
checkout of `jame17291-sys/JAKHERP` (private) and now also holds `website/`,
`gateway/` and `handover/` (docs + operations). The root `website`, `gateway`,
`docs` and `operations` entries are links into it. Follow `erp/CLAUDE.md`:
pull first, commit and push verified work, confirm the repo is private before
pushing. Statements below that only `erp/` is in Git, or that the website is a
snapshot, are superseded.

Use this folder as the only active local JAKH ERP workspace. Read this file,
`docs/HANDOVER.md`, `erp/AGENTS.md`, `erp/deploy/CURRENT-RELEASE.md` and the
instructions in each component before editing. Root handover facts dated
20 October 2026 take precedence over older release descriptions.

## Source authority

- `erp/` is the latest maintained working tree, including uncommitted/untracked
  Designer, connected workflows, financial controls, designation access and the
  selected login redesign. Preserve those changes. Its Git baseline is
  `437b1ea`; cloning the remote alone will lose later work.
- `website/` is published R6 source: 56 EN/AR pages, 114 redirects, $7/user/month
  with all apps; Google Cloud hosting is separate. Older 30% support copy is
  superseded. Read `website/AGENTS.md` and `website/README.md`.
- `framework/` is a verified generated dependency snapshot. Canonical engine
  changes belong in `erp/scripts/build_framework_fork.py`. Keep compatibility
  imports, dynamic registrations, licenses and original authorship.
- Only `erp/` retains an active Git checkout. The website is a source snapshot.
  No push, repository migration or production deployment occurred in cleanup.

## Immediate unfinished work

Read `operations/pending-review/README.md` before any functional changes.
Commit `4bb0fe6` contains important review fixes not fully incorporated in the
latest tree. Its exact patch and per-file comparison are preserved. Reconcile
it carefully with later controls/access changes and run native database tests
on a new synthetic target. Do not replace current files with the old branch.

## Local development

Use `.venv/bin/python`, not macOS Python 3.9. See `docs/DEVELOPMENT.md` and
`docs/FRAMEWORK.md` for the installed tools and rebuild instructions. The website
uses `npm ci`, `npm run build` and its existing Node test suites. Dependencies
and generated website builds were cleared after verification.

## Private state and deployment

Do not read, index, upload, commit or automatically extract `private-recovery/`.
It can contain old database files, attachments and credentials. Only access it
when the owner explicitly needs recovery. The current source is outside it.
Never place recovery data, .venv, caches, logs or production secrets in Git.

Live ERP container: `jakh-login-option1-r4-live`. Active DB container:
`jakh-access-presets-r1-a4-working-db`. They reuse existing business data.
Freshly observe identities before any remote action; names are historical
checkpoints, not authority to reset or replace data. Source cleanup did not
change production. SSH is handled directly in Google Cloud Shell; passwords
and passphrases are entered by the owner, never in chat or source.

`erp/deploy/compose.yaml` is fresh-install/reference material, not the active
production deployment. `gateway/compose.reference.yaml` is also reference only.
`operations/login-20261020/` contains frozen one-off release/recovery helpers;
they are not a general deployment command. Do not rerun old controllers or
resume stopped old ERP containers against the current database/filestore.

No production/SOW, GCC tax/e-invoicing/WPS, live bank/payroll transport, MFA,
independent security, recurring backup/RPO/RTO or load-test acceptance should be
invented. Native successful login with the owner's password after the final
redesign still needs owner verification; automated checks covered anonymous
login/CSRF, reset/passkey controls, invalid credentials, mobile and Arabic RTL.
