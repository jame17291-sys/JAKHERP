# Dependency-aware source cleanup — verification

3 November 2026. Authorized to remove optional hidden-app source outside the current JAKH contracting scope and consolidate the supported code. The decision register and one-command rebuild are in [CLEAN-RUNTIME.md](../../docs/CLEAN-RUNTIME.md).

## Result

One complete canonical source runtime contains **160 operational modules: thirteen JAKH addons and 147 native dependencies**. It omits **546 unused module implementations**, including all **20 explicitly excluded audit items**. Their operational code directories are absent. Shared accounting, stock, project, HTTP/portal, mail, security, authentication, reporting, migration, localization and compatibility foundations remain.

The verified source inputs contain **1,348,557,870 logical bytes**. The complete clean directory, including provenance and file manifests, contains **165,161,464 bytes**: approximately **87.75% smaller**. This reduction includes optional app code, unrelated translation catalogues and known generated caches. It is a source/storage/distribution result, not proof that unloaded apps previously slowed business execution.

Inert initialization descriptors and required icon/notices remain separate from ordinary serving. Native accounting/project tests need a 55,782-byte mail sample file. Only its literal constants and empty namespace initializers remain; no `test_mail` models, addon manifest or installable test app was restored. The first test attempt exposed this missing fixture dependency and was not counted as a pass. Its generated candidate was subsequently retired; the verified replacement is active.

## Engineering checks

- The official archive was reverified against `vendor.lock.json` before extraction. The final clean directory passed complete file-hash verification and exact addon/dependency inventory validation before and after execution.
- A **fresh marked PostgreSQL target** was initialized with the entire 160-module inventory from the cleaned canonical source, with a reviewed RTL compiler. No tests ran over retained customer/demo records.
- **862 native tests passed: zero failures/errors and zero skip notices**, covering all thirteen JAKH test packages. The native log checker confirmed completed coverage; a process exit alone was not accepted.
- **529 portable tests passed**, with the real pinned native source and RTL compiler configured. These include exclusion conflicts, unsafe/missing output, corrupted archive rejection, canonical metadata receipts, fixture-only retention and the existing controls.
- **14 frontend regression files passed.** The frontend implementation did not change during cleanup.
- Native RTL health used actual version/conversion probes on the canonical layout. **38 Arabic CSS bundles** were regenerated through the native derived-assets API. No business attachment was replaced by this process.
- English/Arabic executive construction dashboard, reports navigation, original project-filtered figures and English return were checked in the browser. No console errors were observed in those checks. Existing practice figures, including Palm Crest actual cost, remained intact.

The build path is now shared by the clean-source command, Docker source stage and CI. Fresh container initialization reads the complete runtime inventory instead of an old hardcoded eight-addon list. CI is configured to run native regressions from the cleaned canonical runtime. The modified Docker image was not built/run on this Mac, and a remote CI run was not claimed as observed.

## Retained local demo

The existing marked fictional preview at `http://127.0.0.1:10330/jakh/` now serves the tested cleaned runtime. Configuration paths changed; no schema/addon upgrade or uninstall was performed. Scheduled jobs remain disabled. Previous source/configuration and a fresh consistent private database/filestore backup were retained for recovery. The full pinned vendor reference/archive remains outside the active runtime, as a rebuild and regression-test input.

Every original row value, including audit metadata, was compared before/after source activation, derived asset generation and browser verification:

| Preserved records | Rows | Result |
|---|---:|---|
| Project-control facts | 1,019 | Exact original-row hashes unchanged |
| Journal entries | 393 | Exact original-row hashes unchanged |
| Journal lines | 931 | Exact original-row hashes unchanged |
| Business attachments | 713 | Exact original-row hashes unchanged |

All **712 file-backed business attachments** also matched their native physical-content checksums. The runtime inventory still exactly matches all 160 installed modules. The automatically searched per-user addon cache contains no extra addon manifests. The refreshed web assets are disposable derived files; native source cleanup did not alter business evidence.

## Bounded performance check

Same local database, owner permissions, selected fictional company and read endpoints. One warm-up followed by seven measured requests per endpoint on each source. Stable response hashes were identical, excluding only the generated timestamp.

| Authenticated read | Before median | After median |
|---|---:|---:|
| Workspace dashboard | 54.08 ms | 53.92 ms |
| Reports catalogue | 41.09 ms | 41.83 ms |

No material slowdown was observed in these small checks. They are not a load test or a claim about every workflow, deployment host or production SLA. No performance improvement is attributed merely to removing uninstalled app code.

## Continue on another machine

Use the private repository as the maintained source of truth. The delivered clean-code bundle separates maintained `source/` from generated `runtime/`; edit the former and rebuild the latter. Do not hand-edit a generated snapshot or copy this Mac's environment/binaries as an installer. Follow the relocation guide for dependencies and enrollment, and transfer existing database/filestore/secrets separately through an authorized private channel.

The current data backup and previous runtime paths remain private on this laptop; they were not uploaded to GitHub or bundled with source. No production deployment, customer acceptance, payroll/bank/email integration, statutory localization sign-off or off-device backup transfer was performed by this cleanup.
