# Actual ERP: internal protection rehearsal

19 November 2026. This is an internal engineering evaluation, with local private
test keys. It is not a deployable customer edition or commercial licence clearance.
No existing demo/customer database was used. No paid cloud resource was started.

The source separation inventories every committed file in the thirteen addons
at commit `2588db9`: 260 backend candidates, one explicitly adapted upstream
controller, 169 browser assets, 240 configuration files, 157 acceptance files and
two licence notices. Candidate classification does not prove original ownership.
All thirteen manifest licences and the root notices remain unchanged.

`internal_build.py` prepares a new copy, retaining upstream/adapted sources and
notices, public assets/configuration and source-free Python stubs. The signed
AES-GCM bundle contains 417 backend/test Python files, including migration scripts.
The public tree is checked for exact private-source hashes and its raw test key.
Empty/import-only boilerplate is exempted only at an identical upstream path;
executable bodies receive no such exemption. This is a bounded content audit,
not a proof against every possible encoding or fragment leak.

The loader runs signed Python in memory. Code filenames provide no plaintext
source; `__file__` identifies the public stub for ordinary resource compatibility.
Arbitrary Python already executing in the same interpreter can inspect memory.
Therefore the loader is only one component of the design.

The native patcher modifies eight files in a NEW source copy. It preserves the
original files/notices and records original/modified hashes. Signed policies
cover database expressions, model-specific actions, computed code and QWeb.
Generic unsigned inputs are limited to data literals. Module changes/uploads
are refused, startup modules require an allowlist, and the customer's data
directory is excluded from addon discovery. Attachment reads use pinned
descriptors with symlink refusal, including the HTTP file-stream path. Unexpected
client exceptions omit stack/source details. These hooks are internal prototypes.

The baseline policy is collected from the author-created synthetic database,
signed outside SQL and activated before the second process loads its registry.
Never generate release trust by signing a customer's current database contents.
The customer cannot authorize proprietary code through ERP configuration rows.

The actual ERP initialized with all thirteen JAKH addons and 155 total modules.
Ten actual ORM checks passed, including encrypted imports, normal estimate/action/
template execution, SQL-edited action refusal, changed-template refusal and
superuser module-install refusal. Five signed-startup checks passed, including
normal registry access and rejection by the actual native module loader. All test
database processes were stopped. The first ten checks used the pre-startup-guard
copy; the second five include the subsequent module allowlist/path guards.
The local native-source canary also reproduced a private-file read through a
filestore symlink and showed the patched read refusing it while retaining normal
document reads. This tests owned synthetic files, not a live exploitation claim.

[Exact evidence](../../handover/protected-customer-prototype-2026-11-19/real-erp-offline-receipt.json)
and [file inventory](../../handover/protected-customer-prototype-2026-11-19/real-erp-distribution.json).

For a new offline rehearsal only, use the existing reviewed Python/native
dependencies and portable PostgreSQL binaries. `internal_build.build` requires
a new destination. Then `python -B -m deploy.protected.offline_rehearsal --build
NEW_BUILD --root NEW_WORK_CHILD --postgres POSTGRES_PREFIX` initializes an empty
marked database, runs the checks and requests cluster shutdown in `finally`.
The macOS portable PostgreSQL may require its own `lib` in `DYLD_LIBRARY_PATH`.
No HTTP service or scheduler starts. Inspect the sanitized receipt and private
logs; zero exit status requires initialization, ORM/startup checks and shutdown.
Keep keys, policy-signing authority and database logs out of Git/container context.

## Remaining acceptance

- Original-code provenance/licensing and a distribution mechanism that preserves
  mandatory LGPL modification/relinking rights. No manifests were relabelled.
- Full selected runtime inventory, English/Arabic UI, Designer configuration,
  workers, PDF subprocess bootstrap, migrations, restart and matched restore.
- Real-ERP attested key release in a new isolated cloud test. The old public
  fixture's resources are retired; its evidence does not transfer to this build.
- Customer-host owner extraction attempts: disk/image copies, clones/debug,
  arguments/environment/mount changes, metadata, SQL, logs/core dumps and relay.
- Restricted implementor MCP, clean customer provisioning, selected fleet
  upgrades and the earlier R47/Primavera integration gaps remain separate work.

Do not give a customer this local-key rehearsal or claim total theft prevention.
