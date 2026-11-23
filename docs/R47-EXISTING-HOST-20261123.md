# R47 on the existing demo host — 23 November 2026

Deployment is authorized by the owner, but **has not started**. The live demo
remains R43. Do not represent rehearsal acceptance as a completed deployment.
No new cloud VM, hosting project or hardware-protection service is required.
Customer-hosted source protection is a separate workstream.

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
  74 original account records retained; 399 original physical attachment files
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
  are saved in the private author evidence directory. Browser control subsequently
  detached; final recheck after the menu-label correction remains pending.
- The WPS menu now derives its Arabic name from the already installed translated
  WPS action. Native ORM read-back passed. This is an idempotent configuration
  correction, also inserted into the final live migration recipe.
- 55 focused local release, startup-contract, preservation, attachment-binding,
  payroll/WPS and cutover-gating checks passed.

## Remaining deployment gates and action

1. Restore working Chrome/Cloud Shell input. Do not type behind a stale browser
   connection. Cancel any incomplete harmless input before the next command.
2. Complete the post-configuration browser recheck and record an honest
   `browser-acceptance.json` against the exact image and business commit above.
   Do not manufacture the receipt or bypass the gate.
3. Stop the bounded rehearsal browser controller; verify the original services
   remain unchanged and the two old C3 test VMs remain stopped.
4. Verify the exact final cutover source hash and run the existing-host cutover.
   It must obtain the installed reset lock, take a fresh quiesced matched R43
   database/filestore rollback pair, upload and verify it, migrate the retained
   live database, run the strict document audit and publish the new app only after
   its private HTTP and startup checks pass.
5. Preserve the R43 container/image and original golden. Capture a new matched
   R47 nightly golden, verify its cloud bytes, restore it into the isolated copy
   and compare the restored records/files before publishing the golden pointer.
6. Verify public HTTPS, installed versions, reset timer, rollback receipt and
   stopped rehearsal resources. Only then mark R47 deployed.

The latest staged cloud directory is
`/opt/jakh-r47-existing-demo-20261123/r47-existing-privatefix/`.
Use its `browser-fixture.py` and `cutover-existing-host-final-audit.py`.
Earlier `finish`, `checkfix`, protected-host and dummy-test launchers are obsolete.
The final cutover source currently reconstructs to SHA-256
`1f97e1c7e68194c7fabbcca90a8f3205962fa698da096ec19473b238cfa539f0`.
Verify it on the host before execution; do not assume a similarly named file is
current. The native staged attachment helper is named `attachment-binding-audit.py`;
its maintained source is `deploy/release/existing_r47_attachment_audit.py`.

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
