# Current hardware test status — 24 November 2026 Dubai

**Customer-hosted extraction resistance is not accepted.** The tests do not yet
justify telling a client that a hosting administrator cannot extract the backend.
The ordinary live demo was not accessed or changed by this work.

## Verified results

- All 234 local protection tests passed without errors, failures or skips.
- The native hardware-check body passed 24 checks locally against a marked,
  copied synthetic database with 166 installed modules. This is local evidence.
- The current encrypted full-backend image was built and privately published:
  `sha256:3abbead7ea1dd7a2108cd2b811d00645464ae9ed065d5843ea5ba2d4fcda2751`.
  It contains the maintained source revision
  `ea6c41f41738f29331c0fe416fff4900af089e43`, with 475 encrypted Python files.
  Author AES/signing keys stayed on the author laptop.
- An author-side export audit checked all 11 layers, including hidden lower-layer
  content, 46,417 entries and the exact approved payload. It found none of the
  checked protected-source hashes or private-key forms. An independent registry
  manifest read matched the audited export. See `r47-image-audit-20261124.json`.
- A genuine simulated hosting-project Owner attempted decryption against the
  current ENABLED author key using the actual wrapped source-key ciphertext.
  KMS specifically denied `cloudkms.cryptoKeyVersions.useToDecrypt`. The author
  project's independent audit confirmed that principal, key, time and denial.
  See `r47-owner-key-denial-20261124.json` and `r47-owner-key-audit-20261124.json`.

## Hardware startup blocker

Two pilot boots ended before JAKH ran. Google's Confidential Space launcher
reported that the workload account lacked `confidentialcomputing.locations.list`.
These are failed startup checks, not proof of extraction resistance. The offline
root-container attempt was also inconclusive because the local Docker image cache
was absent; it is not counted as a successful refusal test.

The prepared correction adds `roles/confidentialcomputing.workloadUser` to only
the two existing workload service accounts in `jakh-protection-test-261119`.
It adds no author-project key permission. Automatic approval review rejected this
IAM change pending specific user authorization; it was not applied through
another route. A pending request replaces the earlier fixed-clock question with
one 90-minute run from the next resume and automatic stop after 85 minutes.
Do not grant or renew permissions until that approval arrives.

## Confirmed safe pause

Both original VMs are TERMINATED, the current hw242 identity provider and source
key version are DISABLED, and the temporary simulated hosting Owner account is
DISABLED. The exact encrypted image and original disks are preserved for resume.
See `r47-hardware-paused-20261124.json`.

- Pilot: `jakh-erp-eval-s4721b-pilot`, ID `7556242752672651460`.
- Second: `jakh-erp-eval-s4721b-second`, ID `3117228206389483995`.

Latest observed combined gross project usage was USD 5.35 before the brief boots;
billing lags and retained disks, image storage and disabled keys may still accrue
charges. Refresh billing before any paid resume. USD 10 is the total cap across
this historical test, not a fresh allocation. Create no new servers.

The older unused hw241 key remains destruction-scheduled; do not restore it.
Current authority is `jakh-erp-host-eval-hw242`. Do not rerun old prepare scripts.
The isolated official Google SDK is authenticated; public helper transfer was
approved and completed. Its ignored private profile and author keys must never
be published. Do not use `jakhssh`, which targets production.

## Remaining acceptance gates

After the specific permission approval, refresh budget, renew the same bounded
permissions and VM stop deadlines, re-enable only the paused test authority and
Owner account, then require an authenticated positive hardware baseline before
accepting negative results. Finish same-account clone, changed-image/command/
environment/mount/monitoring, debug/root/snapshot, logs/core/cache and token-relay
checks, then a final positive control and complete cleanup. Preserve exact VM
identities, original disks and metadata. Fresh workload HMAC, measured policy and
independent author-project KMS audit must agree; logs alone are not acceptance.

This image tests the full backend headlessly with a synthetic database inside
the protected environment. It does not certify HTTPS serving or the production
external customer-database topology. Source licensing/distribution and commercial
customer acceptance remain separate unsigned gates. Production WPS stays pending.
