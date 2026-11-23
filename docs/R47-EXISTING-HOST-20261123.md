# R47 on the existing demo host — 23 November 2026

**R47 is live on <https://demo.jakh.net/> on the original E2 host.**
The corrected deployment passed at 18:43:21 UTC on 23 November 2026 (22:43 Dubai).
The retained database, attachments and original website/CRM/PDF services were
preserved. No new cloud server was created. Production WPS remains pending each
company's provider acceptance. Customer-hosted source protection is separate and
is not accepted by this ordinary demo deployment.

[Actual deployment receipt](../handover/r47-existing-live-20261123/deployment-result.json),
[matched nightly-backup restore proof](../handover/r47-existing-live-20261123/final-golden-restore-proof.json),
[final CLI/browser observations](../handover/r47-existing-live-20261123/post-verification.json).

## Release identity

- Business commit: `ea6c41f41738f29331c0fe416fff4900af089e43`.
- Ordinary image: `sha256:9d58b1fff714ddc87ec1e3fea7efdb242d9aceb054de1eb2c8816aee86eee26e`.
- Resources version: `20.0.1.36.1`; 166 installed modules.
- Actual-R43-compatible guard: `478faceb55632a2b63c3baba4c87df9e71b45d1d493b4c21e84cad099790cf45`.
- New package manifest: `414d9c835f51de80487dff0af3c92da1ef23c489c3a48938252bb69cb847cb0e`.
- New runtime manifest: `6fee254aa08b49f5e2981dbaf478452431741adc50145d07298f0cca55479ed7`.
- Existing host: `instance-20261015-185136`, `e2-standard-2`.
- Destination: <https://demo.jakh.net/>. Retain its existing database, volume,
  hostname, TLS gateway, PDF service and other website/CRM services.

The patch restricts employee WPS routing/account fields to HR Managers. Finance
uses the approved payslip snapshot for exports. The previous HR-or-Finance field
group caused a native public-employee prefetch failure for Finance users; the
actual-cloud regression now proves public reads work and private bank reads fail.
No banking submission or provider acceptance was performed.

## Verified on the isolated copy on that same host

- Full R43 → R44 → R45 → R46 → R47 migration, followed by the private-field patch.
- Original 444 account moves, 1,042 journal lines, 1,079 project-control rows and
  74 original user accounts retained; 399 original physical attachment files
  retained. The original accounting/account values are checked independently.
- 1,001 original attachment records audited: 479 unchanged bindings, 455 approved
  initials-placeholder replacements and 67 approved native vehicle-mark updates.
  Business-document bindings remain strict. Replacement drawings were independently
  reproduced and verified, including team/directory access, with zero new rows.
- Actual HTTP payroll: independent HR approval, balanced accounting posting,
  duplicate-post prevention, unauthorized payslip denial, reversal/recharge
  recovery and evented websocket handshake.
- Actual English and Arabic single-page A4 payslips downloaded and visually
  reviewed. Earnings 7,200 minus deductions 300 equals net 6,900 AED. No clipping,
  broken Arabic shaping or replacement characters were observed.
- Actual nightly reset, preservation of post-golden accounts, injected backup
  failure recovery, matched R43 restore and old-image startup, then matched R47
  restore and startup guard. The acceptance receipt was written at 16:09 UTC.
- Browser login, company selection, posted payroll form and English/Arabic form
  text were observed. English payroll screenshot and both rendered PDF previews
  are saved in the private author evidence directory. The final post-correction
  browser check passed at 17:23 UTC: posted status, AED 6,900 net, WPS pending and
  corrected Arabic company-provider menu were observed and captured.
- The WPS menu now derives its Arabic name from the already installed translated
  WPS action. Native ORM read-back passed. This is an idempotent configuration
  correction, also inserted into the final live migration recipe.
- 55 focused local release, startup-contract, preservation, attachment-binding,
  payroll/WPS and cutover-gating checks passed.

## Accepted live deployment and recovery

- All R43 → R44 → R45 → R46 → R47 migrations passed on the retained live
  database, with the original accounting, project-control rows, user accounts and
  399 original physical files preserved. The strict 1,001-record attachment
  binding audit passed before serving changed.
- The exact accepted image started successfully and passed its actual startup
  guard before taking the existing gateway's application alias. The final unit
  `jakh-r47-existing-live-retry1-20261123` exited successfully.
- A new quiesced matched R47 nightly backup was uploaded and its bytes read back
  and verified. It was restored into the isolated copy: all accounting, account
  and module values matched, and all **1,860 physical files** matched. Only then
  was `/var/lib/jakh-demo-reset/golden.json` updated.
- The original reset timer remains active at **22:00 UTC / 02:00 Dubai**. The
  next observed run is 24 November 2026 at 02:00 Dubai. Nightly reset and injected
  backup-failure recovery had already passed on the same image in rehearsal.
- Public HTTPS returned HTTP/2 200 with normal certificate validation. Existing
  owner access and the live English/Arabic Payroll navigation were checked.
  No acceptance-test payroll or test users were copied into the live database.
- The original R43 application container/image and original golden are retained.
  The fresh matched R43 rollback pair is
  `/var/lib/jakh-r47-live-20261123/rollback-R43`, with verified cloud copies.
  A rollback must restore the matching database/files and image together.
- The isolated copy's app, gateway and database are stopped. Both experimental
  C3 test VMs were independently read back as TERMINATED after deployment.

The first attempt failed at the HTTP startup check because the helper's `http`
function hid the imported `http.client` module. Its recovery restored the matched
R43 pair and restarted R43. A second incorrect assumption used gateway port 8911;
the actual gateway publishes 8810. Both were corrected and tested before retry:
the helper now imports `HTTPConnection` directly, discovers the exact single
loopback gateway binding and probes the original gateway before quiescing it.
Original ERP restart is permitted only for the same container ID/image; all other
service identities/start times remain strict. **32 focused regression tests pass.**
Actual original-image/database-guard/HTTP-200 recovery was verified before retry.
The failed attempt and its backup remain under
`/var/lib/jakh-r47-live-20261123-failed-1758`.

The completed staged helper is
`/opt/jakh-r47-existing-demo-20261123/r47-existing-privatefix/cutover-existing-host-retry1.py`,
SHA-256 `dd76b3424d0a3171ecac50368553288d261e4f02fe4bbbf3fd0b315145bc66e9`.
**Do not rerun it**: the live release and state already exist. Older `final-audit`,
`httpfix`, protected-host and dummy launchers are superseded. Canonical operator
source is `deploy/release/cutover_existing_r47.py`; the staged artifact pins its
reviewed host/package paths and consequently has a different file hash.

The two experimental C3 VMs were last read back as `TERMINATED`; the original
production project contains only the original running E2 host. Stopped resources
and retained backups can still incur storage charges. No new recurring hosting
commitment was made.

Production WPS remains pending until each company's chosen provider accepts a
synthetic test file and the required acceptance evidence is recorded. Provider
selection and exporting a file do not establish salary payment.

Maintained operator sources require an explicit `JAKH_R47_PACKAGE` environment
variable selecting the verified release package on the authorized host. The
already staged one-host scripts pin that package path directly; their checksum
above is for the staged artifact, not an environment-configured source file.

## Customer-hosted source protection is not accepted

This ordinary demo image contains readable backend application files. A hosting
administrator with full server/Docker access can obtain them. Do not supply this
image to a customer as an accepted source-protected installation.

Earlier confidential-host prototypes ran real encrypted JAKH backend code. Saved
image audits found no matching protected plaintext source or private keys, and an
unapproved host using the same image and service account was denied federation.
Those are bounded checks against earlier exact images; they do not establish that
every administrator extraction route is blocked, nor qualify this final ordinary
image. The final protected customer package still needs explicit security
acceptance covering hosting access, ERP admin/customization execution, backup and
attachment paths, errors/logs, and release/key-policy tampering. No claim that
JAKH is impossible to steal is supported. Open-source obligations and public
browser assets must remain distinct from proprietary backend protection.

The owner explicitly separated this workstream from the existing-host demo
deployment. No confidential production server or recurring protection cost has
been authorized by this ordinary-host cutover.
