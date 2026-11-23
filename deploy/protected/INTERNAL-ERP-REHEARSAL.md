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

The loader verifies and compiles the signed Python during unlock. After startup
it keeps code objects and package flags, with no original source bodies in the
loader inventory. The compiler uses source-free filenames and reports invalid
signed Python without printing the failing source line. `__file__` identifies
the public stub for resource compatibility. Compilation still handles plaintext
transiently. Code objects and process memory must remain inaccessible to
untrusted execution.

The 20 November rehearsal retested the compiled loader against the complete
Odoo archive pinned in `vendor.lock.json`. The first attempt with a reduced
native tree failed at initialization due to a missing dependency. With the
verified archive, the 417-file encrypted bundle initialized all 13 JAKH
addons and 155 total modules. Ten ORM, five signed startup and four attachment
checks passed. The synthetic database shut down and HTTP stayed disabled.
All 153 protection tests passed.
[Compiled-loader receipt](../../handover/protected-customer-prototype-2026-11-19/compiled-loader-runtime-check.json).

The next loopback rehearsal exposed two compatibility issues. Odoo 20 stores
permissions and restrictions in `ir.access`. Native evaluations now accept
approved baseline rules only in their model-specific access scope. Designer's
new screens may use their exact built-in company rule for generated screen
models. An authenticated synthetic administrator loaded the Designer catalog,
created and published a screen, and received a source-free refusal for native
module updates. The sign-in page, authenticated web page, and WebSocket
handshake passed with separately launched HTTP and evented processes.
The listeners and database stopped. Both processes used local test keys.
[Web and admin receipt](../../handover/protected-customer-prototype-2026-11-19/protected-web-admin-rehearsal.json).

The standalone PDF loader obtains the service and its two sibling imports
from the verified vault without starting Odoo. On loopback with a separate
macOS headless Chrome profile, the actual service denied an unauthenticated
request and returned valid PDF files for synthetic English and Arabic HTML.
The listener and tracked browser processes stopped. The Linux sandbox and
full ERP-to-PDF service flow on confidential hardware still need acceptance.

The matched-backup rehearsal used a PostgreSQL dump and the synthetic
filestore from the same quiescent application. A fresh, separately
permissioned PostgreSQL cluster restored both. Under the signed policy,
the file-backed and database-backed attachments both matched their expected
data through ORM and stream reads. The published Designer screen survived,
and the protected estimating calculation ran. Both databases stopped.

The native patcher modifies ten files in a NEW source copy. It preserves the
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

A subsequent actual-ORM check also passed four attachment checks with the signed
policy active before registry load: normal attachment and native HTTP-stream
reads worked, and both corresponding reads of a SQL-referenced symlink to an
owned private canary were refused. No HTTP listener or real secret was involved.
This covers actual ORM/stream objects beyond the earlier extracted-function
canary; it does not cover a full HTTP request or hostile cloud-host owner.
[Attachment receipt](../../handover/protected-customer-prototype-2026-11-19/attachment-extraction-receipt.json).

The rehearsal refuses an existing target before entering cleanup, so an invalid
invocation cannot stop or overwrite another marked synthetic test cluster.
An ownership regression check verifies that property. The component suite now
passes117 tests. The later attachment/check-runner changes are a local follow-up
to the previously backed-up commit; see Git status before assuming a newer backup.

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
