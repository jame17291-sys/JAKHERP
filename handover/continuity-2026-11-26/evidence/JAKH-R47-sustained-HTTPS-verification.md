# R47 sustained HTTPS verification

The exact final R47 image passed 21 consecutive HTTPS requests over 300 seconds on the isolated Intel TDX pilot. The probe checked the certificate chain and hostname and required HTTP 200 and JAKH's sign-in page on each sample.

- Registry digest: `sha256:c228ed45b93d056913b9e9f42a75aa2672b20528732f5b0f8062b8276c878bc1`
- Source commit: `faa5875f70d55f3b2d2008e6e8c11f877a2b787b`
- Fresh signed startup request: `9818323e-68db-4cef-9ec6-4e76e7bc3817`. The author proof verified all 166 installed modules, the protected backend, and database-backed attachments.
- Google Cloud KMS recorded a successful decrypt for the same pilot at 19:03:54 UTC on 24 November.
- Probe endpoint: `/web/login`, sampled every 15 seconds.
- Probe window in Google Cloud Logs: 2026-11-24T19:04:34.630994752Z to 2026-11-24T19:09:34.662292339Z. The application measured an uninterrupted 300 seconds.

The first run returned 10 consecutive HTTP 200 responses before its inherited 10-minute container limit stopped the probe. The corrected test started a fresh signed run and completed all 21 samples with a bounded container and job deadline.

The probe job finished successfully, the temporary database VM was removed, and both confidential VMs were confirmed stopped. The temporary test key and federation provider were disabled, and the temporary database credential objects were removed from active storage. The live demo was unchanged.

Cloud Billing reported **$5.97 before credits** when refreshed before this HTTPS check. The post-run browser connection failed, so the settled total including this run remains unconfirmed.
