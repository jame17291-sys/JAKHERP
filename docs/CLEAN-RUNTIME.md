# Clean JAKH source runtime

The maintained repository is the single source of truth. The clean builder assembles its fifteen JAKH addons and the required native engine into one source directory. Optional app implementations outside the current contracting scope are absent from that directory. The verified upstream archive remains an immutable rebuild/recovery input, outside the active runtime.

## Build once, from the reviewed source

From the repository root, with the pinned native Python requirements and JAKH dependency lock installed:

```sh
python3.12 -B scripts/build_clean_runtime.py \
  --archive /absolute/path/odoo_20.0.20261012.official.tar.gz \
  --destination work/jakh-clean-runtime
```

The archive must match `vendor.lock.json`; the destination must not exist. The builder verifies the archive, puts the official corrections named in that file in place, computes the complete installed dependency closure, enforces the exclusion policy, keeps Arabic/English resources, creates the canonical engine with legacy compatibility, verifies every output file and removes its own intermediate extraction. It never changes an existing installation, database, filestore, private configuration or archive.

The resulting source has:

```text
jakh-clean-runtime/
  addons/                         fifteen maintained JAKH addons
  vendor/jakh_erp/                 required native engine and dependency addons
  vendor/odoo/                    intentional import/CLI compatibility entry
  bootstrap_addons/               inert fresh-install identities/assets/notices
  runtime-manifest.json           complete file hashes and module inventory
  clean-build-receipt.json         source pin, exclusion policy, size and fixtures
  framework-fork-receipt.json      explicit canonical/compatibility transforms
  upstream-runtime-manifest.json  pre-transform provenance
```

Serve only the two operational addon roots: `vendor/jakh_erp/addons` and `addons`. The initialization descriptors are exposed only to fresh database initialization, never ordinary serving. The existing guarded container entrypoint enforces that split. Keep runtime data, private configuration, Python/PostgreSQL binaries and backups outside this source directory.

## Scope decisions from the hidden-feature audit

`deploy/runtime-modules.json` records 172 supported installed modules and the reasons for 19 explicit optional exclusions. Dependency closure preserves every required model, access rule, asset and bridge module. An exclusion that conflicts with the installed inventory or a transitive dependency stops the build before it creates output. Installed data is never silently uninstalled to satisfy a cleanup list.

| Optional source removed from the runtime | Decision |
|---|---|
| `point_of_sale`, `pos_restaurant`, `lunch` | Retail, restaurant and food ordering are outside contracting operations. |
| `mass_mailing`, `mass_mailing_sms`, `marketing_card`, `im_livechat` | Bulk marketing/public chat is outside the internal ERP scope. Ordinary operational mail, SMS libraries and discussions remain. |
| `website`, `website_sale`, `website_event`, `website_hr_recruitment` | The maintained JAKH marketing website is separate. Native HTTP, portal and reporting foundations remain. |
| `website_slides` | Internal JAKH training/induction and native Survey assessments already provide the reviewed learning workflow. |
| `repair` | Existing JAKH maintenance parts issues/returns preserve stock, equipment and costs; avoid a second repair engine. |
| `mrp`, `project_mrp` | Fabrication/precast/manufacturing needs a separately reviewed scope. |
| `google_calendar`, `microsoft_calendar` | Calendar synchronization is not enrolled. Native calendar and operational mail adapters remain. |
| `base_automation`, `data_recycle` | Preserve JAKH's bounded automations/approvals and controlled evidence; no second unrestricted automation or deletion engine. |

HR-23 includes internal recruitment (`hr_recruitment`), attachment indexing and the recruitment skills and SMS bridges. Public job posting remains excluded. Inclusion of a bridge does not authorize outbound messages.

The allowlist also omits other unused modules and optional bridges, not just the named audit items. This does not mean every omitted capability could never be useful. A future requirement needs an explicit inventory/policy change and its own integration tests.

The audit's restricted margins, lead-mining guards, public-sharing controls, passkeys, purchase agreements, quote PDF builder, skills, discounts and project/stock settings are not dead app code. They belong to installed foundations or protect retained references/data. Deleting them because they lack a visible menu would break JAKH. Their existing permission/configuration boundaries remain.

## Initialization and test dependencies

Native fresh initialization refers to original module/category identities and a few icon files even when those apps are not installed. `bootstrap_addons` retains only non-installable descriptors, empty discovery sentinels, explicit PNG dependencies and notices. It contains no operational models, hooks, templates or app data.

The native accounting/project test packages import mail sample constants from `test_mail`. The clean runtime retains only that literal data file and empty Python namespace initializers. It has no addon manifest, models or installable test app. The builder rejects a fixture changed to executable statements. Removing those constants would prevent the full accounting regression suite from loading; retaining an entire unused app is unnecessary.

## One build path and validation

The Docker source-build stage calls the same clean builder. Fresh container initialization reads the complete runtime inventory rather than the old hardcoded eight-addon list. CI builds the cleaned canonical runtime, installs the full inventory into a new synthetic database and runs all fifteen JAKH addons' tests there. This validates the source actually being shipped.

Canonical runtime metadata receipts are explicitly admitted by the staging validator; arbitrary top-level scripts, changed hashes, missing files, unsafe paths, undeclared addon manifests and missing installed dependencies remain rejected. The native RTL compiler health check supports both the raw upstream and canonical engine layouts.

See [verification](../handover/cleanup-2026-11-03/VERIFICATION.md) for measured build sizes, tests and local-preview status. Smaller source is a storage/distribution improvement. Uninstalled app code was not executing before cleanup, so no claim is made that its removal alone speeds up active business operations. Fresh Docker builds, host deployment, production acceptance and private data transfer remain separately governed.
