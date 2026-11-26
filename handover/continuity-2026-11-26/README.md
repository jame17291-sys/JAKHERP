# JAKH continuity from a new computer

This handover records the November 26, 2026 source checkpoint. The private canonical repository is `jame17291-sys/JAKHERP`. Checkout `handover/2026-11-26-laptop-continuity` for the newest source snapshot and this guide. GitHub's default branch is a separate release baseline.

```sh
git clone --branch handover/2026-11-26-laptop-continuity https://github.com/jame17291-sys/JAKHERP.git
cd JAKHERP
```

## Start here

- [Requirements and acceptance](../../requirements/acceptance-matrix.json), [source layout and checks](../../README.md), and [vendor and image pins](../../vendor.lock.json).
- [Install from source](../../deploy/RELOCATION.md), [deploy and recover](../../deploy/DEPLOYMENT.md), and [earlier release records](../../deploy/CURRENT-RELEASE.md). Check current identities on the host before operating it. Several older records describe superseded releases.
- Website and gateway source are in `website/` and `gateway/`. The public website's repository and release process stay separate from the private ERP repository. See the [website release instructions](../../website/README.md).
- [R47 confidential runtime proof](evidence/JAKH-R47-final-hardware-verification.md), [protection evidence](evidence/JAKH-R47-protection-evidence.md), and [sustained HTTPS evidence](evidence/JAKH-R47-sustained-HTTPS-verification.md) concern separate synthetic test environments. They are not the live demo release receipt or a final Google Cloud billing statement.

## Development history and sales assets

The R45–R47 design and source histories are preserved on private `work/` branches. The laptop-only [R45 Arabic search and register layout edits](https://github.com/jame17291-sys/JAKHERP/tree/handover/laptop-work/r45-search-arabic-layout-20261126) have a separate branch. These drafts are for source recovery and review.

The private [handover asset release](https://github.com/jame17291-sys/JAKHERP/releases/tag/handover-assets-2026-11-26) contains the English and Arabic capabilities decks and PDF copies. The [reviewed media archive](https://github.com/jame17291-sys/JAKHERP/releases/download/handover-assets-2026-11-26/JAKH-media-archive-redacted-2026-11-26.zip) contains 98 first-party files, including the demo review pack, videos, captions, example CVR, and R44 and R45 screenshots. It includes an internal file manifest and has a [separate SHA-256 verification file](https://github.com/jame17291-sys/JAKHERP/releases/download/handover-assets-2026-11-26/JAKH-media-archive-redacted-2026-11-26.sha256.txt). Four HR screenshots are in redacted form. Third-party reference images are outside the archive. The separate [JAKH CRM repository](https://github.com/jame17291-sys/JAKHCRM) contains the desktop CRM history. The hosted OPS CRM source is under [crm/](../../crm/), with its own SQLite and JSON backups in Cloud Storage. The [reviewed protection and hardware drafts](sanitized-drafts/README.md) preserve portable changes on their published baseline. The older full laptop archive contains material outside the GitHub source and media handover.

## Live demo checkpoint

| Item | Verified checkpoint |
|---|---|
| Demo | https://demo.jakh.net |
| Google Cloud VM | `instance-20261015-185136`, `us-central1-a`, project `project-ac4b53c4-ae4e-44ca-a52` |
| App | `jakh-demo-r47-project-company-live` |
| Release | `jakh-demo-20261126-project-company` |
| Image | `sha256:7082bb4d5702883795db19fbac00306938b53488a819037ec621c8d7fb416adf` |
| Prior app retained for rollback | `jakh-demo-r47-language-fast-live` |
| Matched pre-cutover backup on the VM | `/var/lib/jakh-project-company-20261126/rollback` |
| Deployment receipt on the VM | `/var/lib/jakh-project-company-20261126/deployment-result.json` |
| Nightly demo reset | `jakh-demo-reset.timer` at 02:00 Asia/Dubai, using baseline `2026-11-25T112459Z` with the new image identity |

The source snapshot includes in-progress work as well as deployed changes. Use the exact hosted receipt for the live runtime identity. Do not assume building this branch recreates the same image digest or that every source change is live.

### Project company verification

The fix is in `addons/jakh_core/models/construction_setup.py`. The hosted rehearsal created, edited and deleted a project in each company with both companies enabled and checked the analytic account's company. The live Chrome check, signed in as TEST, created actual projects in Sandstone Fit-Out LLC and Sandstone Contracting LLC through **Projects → New Project**. Both projects used the active company. Their analytic accounts showed the matching company in **Finance → Configuration → Analytic Accounts**. The site access note edit survived reload in both projects. Both projects and linked cost centers were deleted and the database returned zero matching records, including archived records.

After a later reset, check `jakh-demo-reset.service` on the host for the intended run and its baseline and image. In Chrome, sign in as TEST, select each company in turn, then create one uniquely tagged synthetic project through **Projects → New Project** without choosing a customer. Open **Configure Project → Settings** and check **Company** and **Project Plan**. Search the tag under Analytic Accounts and confirm the account company for each. Delete only the two tagged records, then search the tag again. Leave Fit-Out active. This procedure can be run by any authorized operator without an AI task or chat history.

## Cloud recovery and accounts

The database, filestore and credentials are operational state. Use the owner's Google Cloud access from a new computer or Cloud Shell. The [offsite backup procedure](../../deploy/CURRENT-RELEASE.md#backups-and-monitoring-phase-0-21-october-2026) identifies the private backup bucket and restore tooling. The [November 26 offsite restore drill](evidence/offsite-restore-2026-11-26.md) verified both ERP and CRM recovery from the private bucket, including all referenced ERP attachments. See the [separate-host recovery drill](evidence/clean-host-restore-2026-11-26.md) for the full boot procedure and the [Google Cloud storage inventory](evidence/gcp-storage-inventory-2026-11-26.md) for retention and cleanup candidates. Check backup freshness and bucket permissions again before any actual recovery. Restore a matched database and filestore into an isolated system using a compatible image before relying on recovery. The VM-local rollback is also useful for release rollback but cannot be the only cloud-disaster recovery copy.

Verify that the owner can access GitHub, Google Cloud IAM and billing, DNS, mail delivery, and any registry or CI identity from a new device. Use the owner's independent account recovery method or approved secret manager for passwords, SSH credentials, deployment signing keys and service tokens. Chrome sessions, local tools, and Codex automations are replaceable. The portable source suite in the local checkout was not green at the checkpoint. The hosted project-company rehearsal and live focused browser checks passed.
