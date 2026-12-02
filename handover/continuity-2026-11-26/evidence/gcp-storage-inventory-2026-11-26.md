# JAKH Google Cloud storage inventory

Read-only inventory on 26 November 2026. Compute Engine disk sizes measure provisioned GiB. Snapshot storage reports incremental on-disk bytes, which can change when dependencies are redistributed. Bucket totals measure live objects plus any noncurrent generations returned by the inventory. Soft-deleted objects are measured separately. The figures are storage measurements and do not represent a change in billed cost.

| Resource | Measured storage | Cleanup assessment |
|---|---:|---|
| Live ERP Compute Engine VM | 40 GiB balanced boot disk | Keep. This disk hosts production services. Free space inside the filesystem and provisioned disk capacity are separate measurements. |
| Production snapshots | 16 snapshots, approximately 56.00 GiB reported | The live disk is attached to `daily-backup-schedule`, which runs once a day and retains snapshots for 14 days. The manual pre-resize snapshot from 16 October accounts for 6.56 GiB of the reported total and is a candidate after checking rollback dependency. |
| Production offsite bucket | 31.71 GiB | The bucket has a 35-day object lifecycle and seven-day soft delete. Review historical release copies by release and checksum, while retaining the daily, golden, and current rollback sets. |
| Two stopped confidential-compute test VMs | 40 GiB of balanced boot disks, 20 GiB each | Best first candidate if both test VMs are retired and their evidence and recovery copies are retained. |
| Confidential-compute test snapshot | 17.75 GiB reported | Review `jakh-hw242-production-snapshot` independently. Its name alone does not establish that its contents are disposable. |
| All five hardware test buckets | 12.92 GiB | Lead with the 11.95 GiB staging bucket. Its `outputs/` prefix accounts for 10.53 GiB across 30 files. Confirm which outputs are needed to reproduce or verify signed releases, and retain the final receipts and required artifacts. |
| Hardware test Artifact Registry | Three Docker repositories | Confirm which digests must remain reproducible. Use dry-run cleanup policies to inspect old, untagged manifests before applying any deletion. |

The largest production backup prefixes were `release-recovery/` (23.72 GiB), `demo-golden/` (3.91 GiB), and `daily/` (1.84 GiB). Two R38 recovery sets use 1.76 GiB each. Compare hashes and verify rollback dependencies before deciding whether both sets are needed. The production bucket had approximately 0.012 GiB of soft-deleted objects at the check. The test staging bucket had approximately 0.056 GiB in soft delete and no bucket lifecycle rule was returned.

The six largest staging objects are three pairs of R46 and R47 image tarballs, about 1.76 GiB each. Their GCS checksums differ. If release owners confirm that only the final corrected pair is needed, the four older tarballs are candidates for approximately 7.02 GiB of eventual object storage savings. Keep the verified signed release, any required rollback, and the small receipts. Soft-deleted data remains billable during its retention window. [Google Cloud soft delete](https://docs.cloud.google.com/storage/docs/soft-delete)

The audit covered the live project, the hardware test and key projects, and the JAKH TTS project. Compute Engine was disabled or unavailable in the key and TTS projects. The inventory did not require enabling any APIs. Existing disks, snapshots, buckets, registry repositories, and retention policies were kept as found.
