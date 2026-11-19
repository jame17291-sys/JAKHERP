# Protected customer installation — first implementation

19 November 2026. The owner chose the protected customer-hosting recommendation
and authorized a new separate test project. Implementation is in
[`deploy/protected`](../../deploy/protected/README.md). This checkpoint supersedes
the earlier audit's "research candidate only" status, but does **not** declare
JAKH ERP protected, deployed or production-ready.

## Completed

- Separate source branch; no release controller, addon or live configuration changed.
- A fixed synthetic program can be encrypted, signed, authorized for one
  customer/release/runtime policy and unlocked only with the expected recipient
  private key. The prototype deliberately cannot package actual business addons.
- Google JWT signature verification uses the fixed official issuer/JWKS, then
  validates the production runtime, TDX, exact approved OS/image/arguments/effective
  environment, project/instance, service account, nonce, audience and token freshness.
- Wrapped-key response binds to the workload's recipient key and manifest.
  Single-use challenges persist and consume atomically across local connections.
- Docker-save preflight catches known source/staging paths even when a later
  layer deletes them. It is explicitly not a comprehensive leak certificate.
- File-level review inventory: 1,075 committed maintained files at `87c7018`, with
  hashes, first reachable Git appearance and declared licences. No ownership is
  inferred. Four automatic upstream-reference flags: three branding replacement/
  test strings, and one explicit LGPL/adaptation notice in meeting recording.
- The owner confirms sole development from official Community source with
  OpenAI and Claude Pro; no outside developer or other purchased code reported.
  See [IP review input](../../deploy/protected/IP-REVIEW.md). This is a contributor
  statement, not clearance to relicense upstream or copied/adapted material.
- New **JAKH Protection Test** project created and verified in Cloud Console:
  `jakh-protection-test-261119` / `973623904233`. Google required the existing
  billing account. No VM, database, bucket, service credential or workload was
  created. The existing demo project and its services were not changed.

## Verification and its limits

34 isolated tests pass, zero failures/errors/skips, with real AES-GCM, Ed25519,
RSA-OAEP and JWT cryptographic verification. Google's JWKS fetch is replaced in
tests by a local, in-memory RSA test authority. This is **not a Google-issued
attestation token or confidential hardware result**. No test key/token is saved.

Checks cover tampered bundles, wrong signer/key/customer/release, weak recipient
keys, recipient substitution, replay/expiry/concurrent challenge consumption,
forged/unsigned/HMAC JWTs, untrusted key headers, authority fetch failure, stale
or missing claims, debug/plain machines, cloned identity, changed image/command/
environment/restart/monitoring, lower-layer source leaks, malformed archives and
committed-only provenance reading. The fixture-only gate rejects business-code
grants. 17 existing documentation/deployment structural tests also pass.

Google's public OIDC discovery and JWKS were fetched: the configured issuer/key
URL matches and two RSA public signing keys were returned. This confirms public
trust-anchor discovery, not real workload verification.

Dependencies are pinned separately with official wheel hashes and installed in
an isolated environment; the retained ERP's dependencies were not changed. There
are no affected ERP screens, so no new native/EN-AR browser acceptance is claimed.
Code, cloud experiment, licence and eventual customer acceptance remain distinct.

## Next work

1. Supply a source-free Google workload/bootstrap, real launcher-socket token
   flow, hardened TLS test broker, private key provisioning, reproducible image
   build, attested release policy and reviewable Cloud Shell steps. The current
   in-process fixture broker is not a deployed service.
2. Establish the hardware test's region/available TDX machine, spend ceiling and
   cleanup deadline before chargeable resources. Keep key-release authority
   outside the simulated customer's administrator scope. The project is empty
   preparation; this checkpoint does not approve public endpoints, broad IAM or
   production access. Follow the existing owner-operated VM SSH boundary.
3. Prove extraction resistance from a hostile project-owner test account: image/
   disk copies, clone, debug boot, changed policies/args/env, token/key relay,
   application admin paths, logs and crash dumps. Review independently.
4. Complete original/derived/third-party licence boundaries before packaging
   eligible actual JAKH code; preserve the engine's LGPL rights and notices.
5. Adapt and accept the full JAKH runtime, customer-controlled PostgreSQL/files,
   PDF/websocket/workers, operations/recovery, scoped implementor MCP and selected
   quarterly updates. None of this is established by passing the fixture tests.

The earlier 14-item [continuation register](../customer-release-integration-2026-11-19/gaps.json)
remains open, including R44–R47, configuration parity, fleet control, P6 EPPM,
Primavera Cloud, Unifier and 4D. Local-demo work remains paused.

## Latest continuation note

The owner approved **US$10** for the one-off hardware test. No test compute was
started. Establish the exact priced resource plan and automatic end/cleanup
before spending; a Cloud Billing budget alert is not a hard spending cap.

The Cloud Console session created the test project successfully, but browser
control tools were removed during the turn. The available Node REPL has no
browser agent/session binding, there is no local gcloud/Docker, and plugin
discovery found no usable Google Cloud/browser connector. Do not claim the real
hardware test ran or read browser credentials to work around this. Restore an
approved authenticated control path, then continue the cloud implementation.
The private source and local verification can still be backed up normally.
