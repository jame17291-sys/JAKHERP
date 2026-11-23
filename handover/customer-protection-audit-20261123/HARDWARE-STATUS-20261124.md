# Current hardware test status — 24 November 2026 Dubai

**Customer-hosted extraction resistance is not accepted.** Do not tell a client
that a hosting administrator cannot extract the backend. The ordinary live demo
is a separate deployment and has not been changed by this work.

The uploaded encrypted payload was independently verified in Cloud Shell:
`c7fe3d57285f39e79423924bfc7d1560eaeb8e48cf03a88157748eb7bf102f53`.
It contains the current source revision
`ea6c41f41738f29331c0fe416fff4900af089e43`, with 475 encrypted maintained Python
files. Author AES/signing keys remain on the author laptop. Uploading the payload
is not the same as building or testing a measured image.

Completed this continuation:

- All 222 local protection regression tests passed, with no skips or errors.
- The new native hardware-check body passed all 24 checks on a copied, marked
  synthetic database containing 166 installed modules. No HTTP listener was
  started; PostgreSQL was independently stopped afterward. This is local evidence.
- Signed actions/templates, native calculation and ordinary attachments still
  work; tested SQL action changes, modified templates, injected modules, source
  introspection, symlink reads and credential-path attachment attempts are refused
  or safely return empty data. Native path sanitization must not be mislabeled a
  failure merely because it returns an empty response rather than an exception.
- Added author-side HMAC and independent author-project audit validation, with
  per-boot token fingerprint/time checks to reject replayed success reports.
- Prepared a bounded controller for the exact two existing stopped TDX test VMs.
  Its cloud setup stopped on the KMS public-key command's PEM output being parsed
  as JSON; that bug is corrected locally and covered by regression tests.

No test VM was started in this continuation. The setup created only a fresh
software RSA test key in `jakh-erp-host-eval-hw241`, before any source-key wrapping,
WIF provider, decryption grant, registry repository or Owner principal was created.
The unused key was disabled, then confirmed `DESTROY_SCHEDULED` for
24 November 21:28:13 UTC (25 November 01:28 Dubai). Both exact test VMs were
confirmed `TERMINATED`. See `hardware-cleanup-20261124.json`. Existing stopped
disks and the scheduled key can continue to accrue small storage/key charges. Do not rerun prepare against the half-prepared ring.

The reviewed cloud helper currently installed in Cloud Shell is an older version
of this continuation's helper, not the final corrected local source. Do not build
or start hardware cases with it. Cloud Shell's quota/input issues were recovered,
but automatic approval review rejected printing an encoded helper update because
it classified the test code as sensitive source. The owner has been asked to
approve the exact public helper transfer to the test project. An isolated official
Google Cloud SDK is available locally, with normal Google authorization pending;
no credentials have been exported from the browser.

Reported combined gross usage before setup was USD 5.32 against a TOTAL USD 10
cap. Billing can lag. Read current billing before any future compute start; do
not treat this as a new USD 10 allocation. Keep the live demo unchanged.

Remaining hardware gates include the authenticated current-image positive run,
active-current-key denial for a genuine hosting-project Owner, clone/changed
image/command/environment/mount/debug/monitoring attacks, physical disk/snapshot,
logs/core/cache and token-relay extraction checks, plus a final positive control
and complete cleanup. The current new workload is headless full-backend testing;
it does not certify HTTPS serving or the production external-database topology.
Independent measured-policy readback, fresh workload proof and author audit must
all agree. A log message alone is never acceptance.

Preserve the original test VM IDs and their disks/metadata:

- `jakh-erp-eval-s4721b-pilot`: `7556242752672651460`
- `jakh-erp-eval-s4721b-second`: `3117228206389483995`

The direct local Google SDK lives only inside ignored
`work/hardware-r47-20261124/google-cli`; do not commit its private configuration,
change the user's global CLI profile, print tokens, or use `jakhssh` (production).
Source licensing and distribution rights remain a separate, unsigned gate.
