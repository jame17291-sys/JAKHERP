# Protected customer installation: engineering prototype

Latest internal audit: [24 November current-R47 results](../../handover/customer-protection-audit-20261123/README.md). 211 local regressions, 166-module initialization, 23 native checks and actual separate hosting-Owner authority isolation passed. The latest full image hardware attack matrix and customer distribution remain unaccepted; the verified new payload awaits a supported browser transfer. Older evidence below retains its original scope.

**21 November R47 cloud result:** the protected R46 → R47 native registry and
payroll rehearsal passed on both synthetic installations. The author verified the
exact result HMAC and separate KMS audit; an unapproved server was denied. Both
matched export pairs remained after VM/disk removal, and temporary access was
retired. WPS remains pending. This does not grant commercial or full hosted UI
acceptance. [Evidence](../../handover/customer-release-integration-2026-11-19/r47-protected-cloud-rollout-result.json).

Owner-selected direction, 19 November 2026: customer-owned hosting/data, with
JAKH-controlled release signing and protected-code unlock. This package is an
isolated **synthetic prototype**, not a deployable or accepted JAKH ERP edition.
The original cloud fixture executes only a fixed SHA-pinned public dummy. A
separate [internal actual-ERP rehearsal](INTERNAL-ERP-REHEARSAL.md) now encrypts
committed addon Python and initializes a new synthetic database with HTTP off.
It uses private local test keys, not hardware key release. Existing licences,
retained demos and customer records are unchanged.

## Native cloud fixture milestone — 19 November 2026

The owner-observed v4.1 Google TDX fixture passed: public result47 and an
independent author-project KMS Decrypt audit confirmed; VM/disk deleted and
verification disabled. [Exact receipt and limits](../../handover/protected-customer-prototype-2026-11-19/hardware-positive-owner-receipt.json).
Customer-ready ERP packaging, licence clearance, hostile-owner extraction/relay tests and
customer runtime acceptance remain open. Immediate key/image/access retirement actions succeeded twice. The key remains
scheduled until20Nov17:44:43UTC; billing ends after actual destruction. The earlier local broker below is a different path:
it does not inherit native hardware acceptance or transfer its nonce guarantees
to the STS/KMS fixture. Keep these evidence scopes distinct.

## Implemented

- `bundle.py`: a fixed public test program sealed with AES-256-GCM. An Ed25519
  signature covers the manifest, nonce and ciphertext. Customer, release,
  bootstrap-image digest and fixture hash are bound to it. The trusted signing
  key is supplied separately; a key inside a received bundle is never trusted.
- `attestation.py`: Google OIDC JWT verification through PyJWT using only Google's
  fixed issuer/JWKS and RS256. It refuses unsigned data, alternate key headers,
  wrong issuer/audience, stale tokens, debug/ordinary VMs, non-TDX hardware,
  unsupported/monitored runtimes, another project/instance/service account,
  image/argument changes and environment/command overrides. Exact OS versions
  are operator-reviewed policy inputs, not invented current hardware acceptance.
- `broker.py`: fixture-only, in-process authorization. Per-customer release
  assignments, short-lived challenges, atomic persisted single-use consumption
  and an in-memory key wrapped using RSA-OAEP/SHA-256. The attested nonce binds
  the challenge, manifest and recipient-key fingerprint. A transport relay
  cannot decrypt the response with its own key. No raw-key HTTP response exists.
- `image_audit.py`: conservative Docker-save preflight reads every referenced
  layer, including lower-layer source hidden by a later whiteout. It also flags
  secret-named image environment values without echoing values. It does not
  extract files, and it refuses unknown/malformed image layouts.
- `scripts/protected_source_inventory.py`: file-by-file committed-source hashes,
  reachable first-appearance commits and declared addon licences for review.
  Git appearance is explicitly not treated as ownership or relicensing clearance.

The broker is NOT a network service, KMS, licensing system or production
credential issuer. It has no deployment command. There is no flag that switches
this fixture builder to packaging real application source. Actual cloud
attestation and author KMS use now have separate native dummy-fixture evidence;
this local broker has no hardware acceptance. Approved distribution and the full
ERP runtime remain separate gates. Do not expose this Python object as an
Internet endpoint or use its local SQLite challenge store as a fleet service.

## Reproduce the isolated tests

Use a new Python 3.12+ environment outside the source checkout. Do not install
these dependencies into the retained ERP environment. The separate lock pins
PyJWT, cryptography and its dependencies with official PyPI wheel hashes.

From the repository root, with that environment's Python:

```sh
python -m pip install --require-hashes -r deploy/protected/requirements-prototype.lock.txt
python -B -m unittest discover -s deploy/protected/tests -v
python -B -m deploy.protected.selfcheck --report /private/new/synthetic-test-result.json
```

The report path must be new and its parent must exist. Good evidence says
`passed: true`, no failures/errors/skips, and **hardware/production accepted:
false**. The tests replace only Google's signing-key fetch with an in-memory
test authority; signature verification and encryption run normally. No test
authority private key, token, decryption key or customer record is saved.

An existing Docker-save archive can be checked read-only with:

```sh
python -B -m deploy.protected.image_audit /private/image-save.tar
```

A clean known-path preflight is not a source-secrecy or distribution certificate.
Renamed/embedded/compiled source, build history, caches, logs, public assets and
additional layer layouts require further inspection. Never treat deletion in a
later layer as removal from the delivered image.

To prepare ownership-review input for the committed source:

```sh
python -B scripts/protected_source_inventory.py --output /private/new/source-review.json
```

It reads only committed `addons`, `scripts`, `deploy`, `LICENSE` and `COPYRIGHT`.
It neither reads private recovery material nor changes licences. Review the
selected production release separately; this branch does not merge R44/R45 work.

## Trust boundaries and essential constraints

1. The key-release authority and signing keys belong to JAKH, outside the
   customer's cloud project/organization controls. Application data, files and
   recoverable backups remain customer-controlled. Do not put a plaintext
   proprietary payload or raw unlock key into any distributed image layer.
2. The production workload must generate the ephemeral recipient private key
   **inside the TEE**, keep it there and construct the token nonce itself. It
   must not accept a caller's recipient key or offer an arbitrary nonce/token
   relay endpoint. Otherwise signed attestation can be relayed to an attacker.
3. The broker must independently validate the real Google JWT and all policy
   claims before releasing anything. A decoded JSON claim object, test signature,
   debug token, workload-supplied certificate or customer-owned key policy is not
   production proof. Bind freshness and response delivery to the intended key
   or a verified end-to-end channel. TLS termination must be inside JAKH's trust
   boundary, and cannot expose raw unlock material to the customer operator.
4. Pin customer/project/instance and selected release/image, not just "signed by
   JAKH" or "some confidential VM". Production needs its own revocation, replay,
   atomic assignment changes, distributed rate limits and durable audit design.
   This prototype's persisted challenge test is not distributed-service acceptance.
5. A future JAKH adapter must prevent code export through Settings/technical
   tools, unsafe expressions, installation paths, report engines, file endpoints,
   logs and crash dumps. The current inventory retains `base_import_module` and
   native technical models: these are review surfaces, not a demonstrated exploit.
   Do not remove dependency modules blindly. The bounded Designer alone is not
   proof that every native administrative path is safe inside an enclave.
6. Google Confidential Space has no durable local state; a fresh workload build
   and external PostgreSQL/files, PDF service, websocket/workers, observability,
   patching and recovery must be accepted. Do not layer this onto the current
   source-containing image. No existing demo container has been converted.
7. The application processes customer data even if JAKH is not the hosting owner.
   Access, support, AI-provider processing, incident response and contractual
   duties still need to match the actual arrangement. Do not promise zero liability.
8. LGPL-covered upstream/modified code retains its licence rights. The encryption
   design cannot substitute for an ownership/licence review or revoke past grants.
   The public bootstrap/test tooling can remain inspectable; it is the eligible
   server-side business logic whose protection must be established.

## Next hardware experiment: scope, not an execution instruction

The owner selected a new separate project. **JAKH Protection Test** was created
and verified in Cloud Console on 19 November 2026: ID `jakh-protection-test-261119`,
number `973623904233`, in the existing owner organization. Google required linking
the existing billing account; no VM, database, storage bucket, key or workload was
created. Production and the existing demo project were not modified.

Use only synthetic data. The owner approved a US$10 one-off test budget. An available TDX zone, exact
resource estimate and a cleanup deadline still need to be established before
starting chargeable resources.
This Mac has no Docker or gcloud executable, but an authenticated Cloud Console
session was available. Current project rules reserve VM SSH execution to the
owner; do not reuse a remembered production project or weaken those rules.

The next implementation slice must supply a source-free test workload/bootstrap,
Google launcher-socket integration, a hardened TLS test broker in JAKH's separate
trust domain, reproducible image build/audit, private key provisioning, exact
measured image policy and self-verifying Cloud Shell steps. The completed local
broker library is not that deployed system. Cloud instructions will name exact
reviewed artifacts after the destination and image facts are established.

Required experiment results before calling customer hosting protected:

- Valid production Confidential Space token unlocks the signed fixture; a plain
  VM and a debug workload fail. No simulated authority can unlock the cloud test.
- Customer project-owner attempts to copy disks/images, launch a clone, alter
  image/args/env, replace the policy in their project or substitute recipient
  keys cannot obtain readable protected payloads. Test logs and console output.
- A signed release assignment change unlocks only the assigned release/customer;
  unapproved downgrade, revoked assignment, stale token and replay fail.
- Provider restart/outage, lost challenge, key rotation and rollback remain
  controlled; no silent fail-open or customer-data deletion. Design availability
  and export/recovery before tying ERP availability to an online unlock service.
- Afterwards, independently reviewed JAKH integration proves actual EN/AR ERP
  workflows, role isolation, files/PDF/websockets, DB/files backup/restore and
  quarterly upgrade/customization preservation without plaintext-code leaks.

Do not conflate passing local crypto tests with hostile-host extraction tests.
The latter and independent security review remain mandatory and unperformed.

## Primary references checked 19 November 2026

- [Google security/threat model](https://docs.cloud.google.com/docs/security/confidential-space)
- [Google exact token claims](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/reference/token-claims)
- [OIDC/JWKS validation fields](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/reference/token-validation-endpoint-fields)
- [External relying parties and nonce/channel binding](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/connect-external-resources)
- [Production image constraints](https://docs.cloud.google.com/confidential-computing/confidential-space/docs/confidential-space-images)
- [PyJWT signature/claim validation](https://pyjwt.readthedocs.io/en/stable/usage.html)

Google's public discovery issuer and JWKS URL were also fetched and compared
with the verifier. This verifies the public trust-anchor URL, not a real workload.
