# Final R47 confidential hardware verification

24 November 2026. One isolated synthetic pilot passed the attested ERP startup and signed upgrade check.

| Evidence | Verified result |
|---|---|
| Source commit | `faa5875f70d55f3b2d2008e6e8c11f877a2b787b` |
| Registry image digest measured by the Confidential Space launcher | `sha256:c228ed45b93d056913b9e9f42a75aa2672b20528732f5b0f8062b8276c878bc1` |
| Image configuration digest read by the launcher | `sha256:b8e5c9ecb752721d6c18a83a7e2ee8ba037ba7e28d3779f0f56d4455aaaf5ae8` |
| Confidential hardware | Pilot instance `7556242752672651460`, Intel TDX, Secure Boot enabled, `us-central1-c` |
| PostgreSQL | Private, TLS enabled, restored the synthetic fixture matching SHA-256 `6c9163e9103fa3ed1b6d5fe0421e304f4456e99deae492ff660ae88c65529a14` |
| Signed upgrade and authenticated result | Request `fdf2075e-cdf7-4c72-a848-912b0b2b8c66`, result generation `1795545419027163`. Verified the author HMAC, all 166 installed module versions, protected backend code loaded and database-backed attachments. |
| Independent author-project KMS audit | Successful decrypt at 18:36:33.105819 UTC, with the matching pilot instance identity and key version 1. |
| Shutdown | Pilot had a server-side stop deadline of 19:20 UTC and was stopped early. Both confidential test VMs were confirmed stopped. The PostgreSQL Batch job and VM were removed. The attestation provider and key version were confirmed disabled. The temporary database credential object was removed from active storage. |

The last available posted Cloud Billing usage was **$5.97 before credits** across the two test projects. Billing did not return a newer total during closeout, so the exact posted amount including this run remains pending. The live demo was unchanged.

The evidence covers the exact image's attested startup and signed upgrade on one synthetic pilot. Sustained HTTPS serving, browser workflows, a second pilot, production deployment, and resistance to source extraction by a hosting administrator remain outside this result.
