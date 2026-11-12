# JAKH ERP laptop workspace

This is the only active local JAKH ERP workspace. `erp/` is the Git checkout of
`JameelKhab/JAKH` (private; moved there on 26 October 2026 from `jame17291-sys/JAKHERP`,
now an archive), the source of truth since 20 October 2026.
**Follow `erp/CLAUDE.md`** (pull first, verify, confirm privacy, commit and push).
Root `website`, `gateway`, `docs` and `operations` are links into `erp/`. The full
original version of this file is archived at `erp/handover/WORKSPACE-CLAUDE.md`.

Before editing, read `docs/HANDOVER.md`, `erp/AGENTS.md`,
`erp/deploy/CURRENT-RELEASE.md` and each component's instructions. Handover facts
dated 20 October 2026 or later override older release descriptions.

## Laptop-only facts (not in Git)

- Use `.venv/bin/python`, never macOS Python 3.9. Setup: `docs/DEVELOPMENT.md`,
  `docs/FRAMEWORK.md`.
- `framework/` is a verified generated dependency snapshot. Make engine changes in
  `erp/scripts/build_framework_fork.py`. Keep compatibility imports, dynamic
  registrations, licences and original authorship.
- `private-recovery/` may hold old databases, attachments and credentials. Do not
  read, index, upload, commit or extract it unless the owner explicitly asks for
  recovery. Never put recovery data, `.venv`, caches, logs or production secrets
  in Git.

## Preserve and reconcile

- Preserve the Designer, connected workflows, financial controls, designation
  access and the selected login redesign.
- Website: R6, 56 EN/AR pages, 114 redirects. The old 30% support copy is
  superseded. Read `website/AGENTS.md` and `website/README.md`.
- Before any functional change, read `operations/pending-review/README.md`.
  Commit `4bb0fe6` has review fixes not fully in the current tree. Reconcile it
  carefully with later controls/access changes using the preserved patch and
  per-file comparison, then run native database tests on a new synthetic target.
  Never replace current files with the old branch.

## Production

- Take container names from `erp/deploy/CURRENT-RELEASE.md`. They are historical
  checkpoints, not authority to reset or replace data. The active database reuses
  existing business data. Observe identities fresh before any remote action.
- SSH happens in Google Cloud Shell. The owner enters passwords and passphrases;
  never in chat or source.
- `operations/login-20261020/` holds frozen one-off helpers, not a deployment command.
- Do not invent production/SOW acceptance (the rest of that list is in `erp/CLAUDE.md`).
- The owner confirmed on 22 October 2026 that signing in with their password works
  after the final login redesign. Automated checks covered anonymous login/CSRF,
  reset/passkey controls, invalid credentials, mobile and Arabic RTL.
