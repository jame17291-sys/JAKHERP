# Customer-hosted source protection audit

Started 23 November; continued 24 November 2026 Dubai time.

**Current status:** read [HARDWARE-STATUS-20261124.md](HARDWARE-STATUS-20261124.md)
for the latest evidence and safe pause. The exact encrypted image is now built,
published and layer-audited; an actual current-key Owner denial is independently
audited. Two hardware startups failed before JAKH ran because of a missing Google
verifier permission. All 234 local tests passed. Both VMs and test authority are
paused pending the specific IAM approval. The sections below retain the earlier
23 November audit results and earlier transfer blocker as historical context.

**Decision: not yet accepted for customer hosting.** Actual tests established
hosting-Owner key-authority separation and current-release software protections.
They do not establish that the complete latest ERP image resists every hosting
administrator extraction path. Keep this distinction when speaking to clients.

The live R47 demo was unchanged. No cloud VM or new paid key was started during
this audit. Both existing test VMs were read back as TERMINATED; all six local
synthetic database clusters were independently checked stopped. Refreshed Billing
Reports showed US$4.12 test-project and US$1.18 key-project gross usage: US$5.30
combined against the existing total US$10 cap. Reporting can lag. Credits were
not used to manufacture budget headroom.

## Initial audit: passed and repaired

The selected business source is `ea6c41f41738f29331c0fe416fff4900af089e43`.
Protection tooling was imported from the separate continuation repository at
`d8f5525d`, then repaired in this isolated audit branch. No live deploy ran.

- All **211 local regression tests** passed, with no failures/errors/skips.
- A fresh protected database initialized all **166 selected modules**, including
  UAE and Saudi localization. Initialization-only metadata is validated against
  its source-hashed lean-runtime manifest and excluded from serving addon paths.
- **23 actual native runtime checks** passed: all maintained loaded backend
  modules use the encrypted importer; ordinary estimation, approved actions and
  templates work; source introspection, SQL-modified executable actions, changed
  template rendering, unapproved module loading and attachment symlink reads
  are refused. Signed restart also passed. These tests used local test keys and
  HTTP stayed disabled; they are not hardware or browser acceptance.
- The old lane split left the 22,019-byte adapted recording controller readable.
  The internal evaluation now encrypts it too, bringing the inventory to **475
  backend/test Python files**. Its complete original and attribution remain in
  the author's private authority/source-offer directory. No licence was changed.
  Serving preparation now inspects the actual maintained Python files and refuses
  readable bodies even when a summary flag claims encryption.
- The public tree scan checked 14,431 files, including all 429 non-import-only
  protected source bodies over 64 bytes and raw/hex/base64 forms of both private
  keys. Those checked bodies and keys were absent. Empty/import-only boilerplate
  is not treated as secret business logic. The transfer archive was independently
  reopened: all 14,435 members matched their input hashes and contained no checked
  private key forms. This is a payload audit, not a current Docker-layer audit.

## Initial separate Owner test

A new service account received **roles/owner only in the disposable hosting
project**, and a short-lived impersonated credential was obtained after IAM
propagation. Real API calls confirmed project IAM/VM-metadata/snapshot permissions.
The same identity had no author-project IAM permissions and no author-key decrypt
or key-policy permissions. Its actual asymmetric-decrypt request received HTTP403
with the specific `cloudkms.cryptoKeyVersions.useToDecrypt` denial.

The request used synthetic zero ciphertext against an existing disabled key,
not the real source key or a successful unlock control. This proves authority
isolation, not full runtime extraction resistance. No author-project policy or
key was modified. Both probe accounts and Owner grants were removed. The first
attempt's credential failure was inconclusive; only the successful second run
is labelled passed. The saved receipt checksum matched Cloud Shell exactly.

## Initial remaining work and transfer blocker (superseded)

The exact new 475-file serving image has not been hardware-rehearsed. Older
component/serving/snapshot/clone evidence is historical and does not automatically
cover this candidate. Still required: current approved boot with independent KMS
proof; hostile-Owner clone/modified-image/args/environment/mount/debug/monitoring
cases; full image/disk/log/core/cache and token-relay checks.

Automatic upload reports that the connected Chrome extension cannot access local
files. Native file-picker control returned `noWindowsAvailable`. The small public
Owner helper was transferred through terminal typing and SHA-verified, but that
path is not practical for the **56,712,069-byte encrypted payload**. No browser
security restriction was bypassed and no source/private key was published.

Prepared internal payload, outside Git:
`work/JAKH-R47-PROTECTION-PREPARED-PAYLOAD-20261124.tgz`

SHA256: `c7fe3d57285f39e79423924bfc7d1560eaeb8e48cf03a88157748eb7bf102f53`.
It contains public native code, maintained backend stubs plus ciphertext, signed
policy, public verification key and metadata. It contains neither raw author
private key nor the author's adapted-source offer. This is not a ready serving
image or a customer distribution package. Restore a supported transfer method
before provisioning fresh key authority or starting bounded hardware tests.

Existing LGPL declarations and mandatory source/modification/relinking rights
remain. Encryption is not a licence exception or a legal ownership determination.
Do not claim that all open-source foundation/adapted code can be kept secret.

Machine-readable decision: [result.json](result.json). Actual evidence:
[Owner authority](actual-owner-authority-isolation.json),
[fresh initialization](fresh-initialization.json),
[native extraction and restart](native-extraction-recheck.json),
[public tree](public-tree-audit.json),
[payload archive](operator-payload-receipt.json),
[regressions](regression-suite.json),
[cloud/budget cleanup](cloud-cleanup-and-budget.json),
[local cleanup](local-database-cleanup.json).
