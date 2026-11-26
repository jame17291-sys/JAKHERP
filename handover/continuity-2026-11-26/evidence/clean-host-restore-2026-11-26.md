# JAKH clean-host recovery drill

26 November 2026. A fresh Ubuntu 24.04 Compute Engine VM in the owner's GCP project was used for the recovery drill. Cloud Shell checked out private GitHub source and fetched both dated backups using the owner's existing accounts. The test VM had no service account. It accepted SSH through Identity-Aware Proxy (IAP) only. The production VM, gateway, DNS, and scheduled jobs were outside the drill.

## Recovery inputs

| Component | Source |
|---|---|
| ERP source | `jame17291-sys/JAKHERP`, commit `3d179d23e18ca1f662a9034e6f8c01e6d5df1bc3` |
| Hosted CRM source | `jame17291-sys/JAKHERP`, `crm/` at the same commit. Its last CRM source change is `d8700541b06225de03e9e3928daaf9e5f0732f72`. |
| ERP data | `gs://jakh-erp-backups-312916931539/daily/2026-11-26T023325Z/` |
| CRM data | `gs://jakh-erp-backups-312916931539/crm/daily/2026-11-26T031534Z/` |

The separate `jame17291-sys/JAKHCRM` repository was also fetched at `adfac75960aa6a88ca6f30938b08cf85f9351b36`. It contains the desktop CRM project. The offsite SQLite and JSON package belongs to the hosted OPS CRM under `JAKHERP/crm/`.

For a future drill, select the newest complete backup for each app. Record each source commit and backup timestamp. The GitHub ERP source includes reviewed deploy changes and drafts. A source build does not establish binary identity with the live demo image or the confidential-hardware evaluation image.

## Operator steps

1. Open Cloud Shell from a machine with access to the owner's GCP and private GitHub accounts. Use a temporary working directory with room for both repositories and backups. Clone the ERP handover branch, check out the recorded commit, and use `git archive` to export tracked source only. This includes the hosted CRM under `crm/`.
2. Download the ERP manifest, PostgreSQL dump and matched filestore archive, plus the CRM SQLite and JSON pair, from the private bucket. Record hashes for the source archives and the CRM objects at download and check them again on the test host. Check the ERP dump and archive size and SHA-256 against the ERP manifest before any extraction.
3. Create a separate VM and boot disk in a dedicated VPC and subnet. The drill used `e2-standard-4`, a 35 GiB balanced boot disk with auto-delete, and a two-hour VM limit with termination action `DELETE`. Permit only IAP TCP forwarding to SSH from `35.235.240.0/20`. Use a dedicated temporary SSH key for this instance. Use `gcloud compute scp --tunnel-through-iap` to transfer the source archives and backups. Do not add bucket access to the test VM.
4. Install Docker Engine with Buildx from its official Ubuntu package repository. Build the ERP using `docker build -f deploy/Dockerfile -t restore-erp .` from the ERP checkout. Build the CRM using its Dockerfile and its directory as the build context. Pull the PostgreSQL image in the ERP vendor lock. No live VM image, volume, backup utility credential or application configuration is needed from the laptop.
5. Create an internal Docker network for PostgreSQL and ERP. Initialize PostgreSQL with a new local administrative password and a dedicated application role. Create an empty database with the name in the ERP manifest. Restore the dump with `pg_restore --no-owner --no-acl --exit-on-error` and the owner role configured on the new database. Extract only the matching `filestore/` tree. Check every distinct `ir_attachment.store_fname` against its recorded SHA-1 before running the application.
6. Make an ERP configuration with the database, role and temporary database password. Use the built addon paths `/opt/jakh-runtime/vendor/jakh_erp/addons` and `/opt/jakh-runtime/addons`. Set `max_cron_threads = 0`, `http_interface = 127.0.0.1`, and `list_db = False`. Run `python -m jakh_erp` as UID/GID 101 inside the test image with this configuration and the restored filestore mounted writable by that UID. The fresh-database initialization command is inappropriate for a recovered database. Use a drill-only login or temporary credential on the restored copy. Probe the login page, sign in, and check data via the Projects, Finance and HR endpoints in both companies.
7. Run `node bin/crm.mjs restore-test /path/to/backup` inside the CRM image. Copy the verified SQLite database to the CRM data directory under the name `crm.sqlite` and give the Node container user access. Create a temporary drill user with the CRM CLI and pass its password over stdin. Start the CRM on a loopback-only container network with no integration credentials. Check `/healthz`, the sign-in page, and authenticated access to `/api/session`, `/api/enquiries` and `/api/deals`. Stop the container after checking it.
8. Capture counts, HTTP results, and source and backup references. Delete the test instance and disk, then the IAP firewall rule, subnet and test VPC. Use Compute Engine inventory to confirm all four types of resource are gone. Remove the temporary Cloud Shell files and SSH key. Keep only the sanitized receipt and instructions in private GitHub.

## CRM result

The hosted CRM rebuilt as version 3.1.0. The restored SQLite database remained at schema 12. The SQLite integrity result was `ok`, the foreign-key check found zero problems, and the separate JSON restore matched the SQLite record counts. The backup contained one active user, one company, seven enquiries, 16 activity entries, and zero attached files. The health and sign-in pages responded and a drill-only user authenticated. The session, enquiries and deals endpoints each returned HTTP 200. The CRM container was stopped after the check.

## ERP result

The source image built and its package dependency check passed. The restored database contained 74 users, two companies, 166 installed modules, 2,039 attachment records and 13 project rows. All 921 distinct database file references matched the restored filestore by SHA-1.

The ERP login page returned HTTP 200. An administrator authenticated with a temporary credential assigned solely on the restored copy. The authenticated API completed these reads with each company selected individually.

| Company ID | Visible projects | Posted accounting entries | Visible employees |
|---|---:|---:|---:|
| 1 | 2 | 30 | 0 |
| 2 | 10 | 797 | 62 |

The ERP and PostgreSQL shared an internal Docker network. CRM ran with only container loopback. The drill covered application boot, sign-in, records and backup integrity. Public gateway, TLS, integrations, and individual report exports were outside the test.

## Teardown result

Compute Engine confirmed that the temporary instance `jakh-restore-261126-zbsxjz`, its boot disk, IAP firewall rule, subnet and VPC were absent after cleanup. No reserved address remained. The Cloud Shell staging directory, its backup copies and the temporary SSH key were removed. The original live instance remained running and its application, database, and routing were untouched.
