# Demo r16 preparation — 4 November 2026

The owner's read-only VM inventory confirms the hosted demo is still r14, image
`c27f8cbb…`, with 142 installed modules. Every installed module is included in the
current clean 160-module runtime. The additional 18 include the current AI/meeting,
expense, training/survey, personal dashboard and associated native bridges.

The owner clarified that **there are no real ERP users yet**. The 43 reported
accounts are setup/demo identities; the system is in its building stage. The owner
permits backup-first replacement and space reclamation. We need not preserve every
intermediate historical version indefinitely. Keep one verified matching backup
and a working rollback image until the replacement is verified, preserve owner
access and the existing demo URL, and do not apply this authority to OPS or other
customer/portal systems.

The original hosted dataset is about 77 MB of application data and a 225 MB
PostgreSQL volume. The VM has 4.4 GB free of its roughly 30 GB disk; 24 GB is already
used. There is no separate 4.4 GB ERP quota. Old releases, system files, backups,
logs and Docker data must be identified before deleting particular files. Docker
reports shared layers; its total cache size is not all immediately reclaimable.

## Prepared matched backup

`deploy/release/demo_upgrade_backup.py` has `plan` and `backup` actions. It checks
the observed parent, demo marker, pending modules, exact reviewed library hashes,
service inactivity and disk reserve. Before stopping the demo it runs the parent's
own startup guard in check mode. It locks out the scheduled reset, briefly stops
only the current ERP, refuses other DB clients, creates a native dump and full
application-data archive, validates the dump catalogue/hashes and always attempts
to restart the same application after any stop attempt.

Root-only backup/intent receipts and archives remain on the VM under
`~jame17291/.jakh-releases/demo-20261104-r16-preparation/`. The tool neither changes
module state nor initializes, restores, deletes or upgrades a database. It does
not publish the new ERP. Its terminal summary excludes raw configuration,
credentials, detailed counts and account data. Seven tests verify target/capacity
refusal, pinned libraries, private receipts and recovery on failures.

The helper can be supplied on stdin with `--library-root` pointing to the existing
R13 shipment's `source/deploy/release` directory. Both imported libraries must match
the pinned hashes; an old or modified helper is refused before it executes. This
lets the owner run a source-pinned backup command without modifying the immutable
R13 website release or installing an unchecked new ERP controller.

## Next

Create and verify the matched backup, inspect the root filesystem's large consumers,
and reclaim only confirmed obsolete material. Build the replacement away from the
live VM where possible. The build-stage clarification permits a fresh populated
demo replacement rather than preserving unnecessary intermediate demo states;
owner access, correct runtime/data pairing and a tested reversal remain required.
Container/PDF/RTL checks, an isolated restore/rehearsal and actual cutover are still
pending. Do not run the historical R15 cutover for the current source.
