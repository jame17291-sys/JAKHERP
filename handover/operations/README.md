# Release reference and pending work

`pending-review/` is the first continuation task: reconcile the unique review
patch with the latest application and run native regressions.

`login-20261020/` preserves the final reviewed login migration, guarded launcher,
bounded view recovery and successful rehearsal/final-cutover helper sources.
They are frozen, receipt-bound one-off release reference, not a generic deploy
command. Some refer to retained private VM paths by design. Do not rerun them
against a new target or replay the finished migration. The active application
source is in `../erp/`.

`final-operator-manifest-r2.json` is the matching final controller manifest;
older A1–A3 controllers and transport patches were omitted from the working tree.
The A4 physical-snapshot helper and its manifest are kept as reference for the
successful isolated rehearsal. Its frozen manifest names `controller.py`; the
matching retained source is named `controller-a4.py` here to distinguish versions.
The file bytes match the manifest. Do not change the frozen manifest or mistake
that alias for a general deployment entry point. The bounded recovery helper has seven offline
tests; test by running Python from this folder's login subdirectory. Recovery
must use its exact preimage and consider subsequent live writes.

Use `../docs/HANDOVER.md` and `../erp/deploy/CURRENT-RELEASE.md` for current
checkpoint facts. Original logs and superseded helpers are in the private local
recovery archive; live private receipts remain on the VM. This folder contains
no passwords, customer dumps or SMTP settings.
