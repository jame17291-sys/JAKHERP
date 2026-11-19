# First-customer runbook and go/no-go checklist (plan step 5)

Updated 5 November 2026 from `deploy/CUSTOMER-SETUP-PLAN.md`. A customer goes live
only when every item in "Go/no-go" is ticked with evidence (a receipt, a screenshot
or a signed document). Each actual customer needs its own evidence. Synthetic
release-readiness results are recorded in
`handover/customer-readiness-2026-11-05/`; they are not customer sign-off.

The owner's next managed-service requirements (named-user device sessions,
24-hour recovery-point monitoring, JAKH-controlled releases and preserved Studio
customizations) are recorded with current gaps and acceptance gates in
[MANAGED-SERVICE-POLICY.md](MANAGED-SERVICE-POLICY.md). These are not yet deployed
controls; include their agreed service terms and evidence in customer onboarding.

## 1. Commercial and legal (owner)

- [ ] Written proposal: users, apps (all included; use the owner-approved user packs
      in `website/AGENTS.md`, section "User packs", rather than the superseded flat US$10 offer),
      implementation scope and timeline (about three months, subject to scope),
      support, and that Google Cloud hosting is paid directly to Google.
- [ ] OPS enquiry converted to a deal; quotation issued and accepted, with the
      customer's acceptance evidence retained. Record the won subscription
      against that accepted quotation.
- [ ] First invoice issued; cleared payment verified, recorded and fully
      allocated to it. OPS normal **Activate** requires the linked accepted
      order and full recorded payment of that first issued invoice. Partial
      payment, credit-only settlement or an unrelated invoice does not qualify.
- [ ] Subscription start date and term reviewed, then activated. An Admin may
      deliberately approve an exception with a reason; actor, date, document
      references and missing conditions remain in automatic system history.
      Editing status or completing implementation cannot bypass this action.
- [ ] Terms and a data-processing agreement covering hosting location, access
      (JAKH support user), backups and retention, breach notice and exit/export.
- [ ] Hosting region agreed with the customer and checked against what Google Cloud
      offers and any residency rule they must follow.
- [ ] Country-specific needs named and either scoped with a partner or excluded in
      writing (tax/e-invoicing, payroll/WPS, bank transfers are not claimed).

## 2. Customer project and server (owner with the agent)

Commercial activation records the subscription decision. Provisioning is a
separate operator action; **Activate** does not create a database or grant ERP
owner access. Use a fresh customer database, role, files and generated secrets.
Never clone the populated demo as a new customer. Review launcher/image facts
against the accepted release before using the host/tenant commands below;
historical release-bound launcher receipts do not identify the latest candidate.

- [ ] Google Cloud project created on the customer's billing account; JAKH granted
      the agreed roles; budget alert set.
- [ ] VM from the reviewed template (Ubuntu 24.04, Docker, the `jakh-pdf` AppArmor
      profile, reserved address) in the agreed region and zone.
- [ ] The current JAKH release image and its launcher facts shipped to the VM and
      verified (`host.py ship-export` / `ship-import`, `deploy/CUSTOMER-SERVER-RUNBOOK.md`).
- [ ] `host.py pdf-sandbox` and `gateway` passed; Cloudflare Tunnel with the public
      hostname `<customer>.jakh.net` → `127.0.0.1:8911`.
- [ ] Customer record `deploy/tenants/<customer>.json` reviewed and committed.
- [ ] `tenant.py --tenant <customer>`: `plan`, `create`, `init`, `facts`, `serve`,
      `route` all passed (receipts kept on the VM).
- [ ] Backups: `jakh_backup.py --tenant <customer> install` to a bucket in the
      customer's project (lifecycle and access as agreed), first backup and a restore
      test passed.
- [ ] Uptime check and alert for `https://<customer>.jakh.net/web/login`.
- [ ] Outgoing mail (Brevo, sender domain agreed) tested with one password-reset email.

## 3. Their system (customer with JAKH)

- [ ] Owner signs in with the initial password delivered privately, changes it.
- [ ] Legal entity details, logo, fiscal year, taxes checked against their adviser.
- [ ] Agreed features and approval workflows configured against the implementation
      scope. Finance configures the accounts, journal and WIP accounting policy
      before preparing draft adjustments; review and posting remain authorized
      Finance actions.
- [ ] Users invited by email with their designation presets (least privilege);
      the JAKH support user reviewed and, if the customer prefers, deactivated.
- [ ] Master data and open projects imported with the implementation workbook
      (export, fill, preview, import); opening balances agreed with their accountant.
- [ ] Training by role; role workspaces and dashboards checked with real users.
- [ ] Parallel run or dry-run month agreed; acceptance criteria signed.

## 4. Go/no-go

- [ ] Every item above ticked with evidence.
- [ ] `tenant.py --tenant <customer> restart-check` true; one real restart done.
- [ ] Restore test of the latest backup passed within the last 7 days.
- [ ] Rollback path written for the go-live day (what to restore, who decides).
- [ ] Customer sign-off on acceptance, in writing.

## 5. Running and leaving

- Releases: after jakh.net runs a release, ship it to the customer server
  (`host.py ship-export` / `ship-import`) and run `tenant.py --tenant <customer>`
  `release-plan`, `release-rehearse` (copies only), then `release-cutover` in a window
  agreed with the customer. `release-rollback` only before their users write to the new
  release (later writes would be lost).
- Monthly: restore test result, uptime, costs reviewed with the customer.
- Exit, after the customer's written notice: CSV/Excel of key records exported with
  them while the system still runs; then `tenant.py --tenant <customer> retire-export`
  (the address is refused, the ERP stops, a final backup of database and files goes
  to their bucket and is restored as a test). Hand them that backup within the bucket's
  35-day lifecycle (it is deleted after that). Only after their written confirmation
  of receipt: `retire-remove --confirm <customer>` (removes everything on the server,
  keeps the receipts), the Cloudflare hostname and the record; deleting their Google
  Cloud project is their decision. `retire-undo` reverses `retire-export` before that.
