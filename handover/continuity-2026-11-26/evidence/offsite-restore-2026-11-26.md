# Offsite backup restore drill, 26 November 2026

The drill downloaded fresh backup packages from the owner's private Google Cloud Storage bucket and restored them into disposable containers on the authorized JAKH VM. The containers had no network connectivity and mounted no live database or filestore. The live ERP and CRM applications continued serving. The temporary restore containers and downloaded data were removed after verification.

## ERP demo

Backup `2026-11-26T023325Z` (06:33:25 Dubai time) in `gs://jakh-erp-backups-312916931539/daily/`. The database dump and filestore archive matched both byte sizes and SHA-256 digests in the downloaded manifest. PostgreSQL accepted the complete dump with `pg_restore --exit-on-error`. The restored database contained 74 users, two companies, 166 installed modules, 13 projects, 827 posted journal entries, and 2,039 attachment records. Both Sandstone companies were present.

The drill extracted 922 content-addressed filestore objects; every one of the 921 distinct attachment file references in the restored database was present and matched its recorded content checksum. There were zero missing references and zero mismatches. The extra object was not referenced by an attachment record in this backup. Odoo housekeeping markers were outside the attachment content comparison.

## CRM

Backup `2026-11-26T031534Z` (07:15:34 Dubai time) in the same bucket under `crm/daily/`. The independent CRM restore verifier opened a restored SQLite copy at schema 12. The integrity check passed, no foreign-key problems were found, attachment file contents matched, and a second restore from the JSON export produced the same record counts.

## Repeat the checks from an authorized cloud session

Use the reviewed runbooks and the existing installation's cloud identity. On the VM, the standard ERP verifier is `sudo python3 -B /opt/jakh-backup/jakh_backup.py verify`. The CRM verifier is `sudo python3 -B /opt/jakh-crm/crm_release.py restore-test`. Both pull the newest backup from the configured private bucket and use disposable containers. The commands and their expected scope are defined in [`jakh_backup.py`](../../../deploy/offsite/jakh_backup.py) and [`crm_release.py`](../../../deploy/release/crm_release.py).

For ERP attachment comparison, after restoring the dump and the matched archive, query distinct `store_fname` and `checksum` values from `ir_attachment` where `store_fname` is set. Inside the isolated copy, locate each object under `filestore/<restored-database>/<store_fname>` and compare its SHA-1 with the database checksum and content-addressed filename. The archive manifest itself uses SHA-256. Record only counts and outcomes. Do not export the database or attachment contents to GitHub.

This drill verified database and file recovery. It did not provision a new public endpoint or boot the full demo application from the recovered copy. An actual host replacement still follows the [deployment and restore procedure](../../../deploy/DEPLOYMENT.md), using owner-controlled Google Cloud access and secrets.
