# OPS (JAKH CRM 3) review — 15 November 2026

The owner asked to "study the OPS and make sure it's done correctly". This is a review
of JAKH CRM 3 (`crm/`), the company's own sales system at **ops.jakh.net** with the
customer portal at **my.jakh.net**, its release tooling and its live deployment.
Nothing was deployed by the agent; VM access stays owner-run from Google Cloud Shell.

## Verdict

- **Built and deployed correctly.** The live site serves exactly the repository's
  current OPS code (byte-identical assets; same image tag), routing, hardening and
  enquiry wiring match the runbook, and all existing tests pass.
- **Nine real defects fixed in source** (below), each with a regression test that
  fails on the old code. One is visible on the live site (a blocked Cloudflare script
  on every page); the most important are access-control and record-integrity issues
  that would matter once real customers use the portal. **They are not live until the
  owner runs the update below.** Live OPS currently holds one marked test customer and
  no real portal customers (CURRENT-RELEASE, 23 Oct and 5 Nov), so nothing indicates
  the defects were exercised.
- Six further items need an owner/accountant decision rather than a silent change.

## What was checked

| Check | Result |
|---|---|
| Source read | `crm/` README, server, portal, billing, auth, intake/notify, release tool `deploy/release/crm_release.py` (+ `inspect_crm_update.py`, `update_ops_readiness.sh`), `deploy/CRM-RUNBOOK.md`, `gateway/crm.nginx.conf`, the 5 Nov readiness handover. An independent code-review pass looked for auth/CSRF/role, portal isolation, webhook, billing and escaping defects; every finding below was re-verified by reading and by a failing test before fixing |
| CRM tests (`cd crm && npm test`) | 119/119 before; **129/129 after** (8 new regressions in `crm/tests/review-fixes.test.mjs`, 2 in `security.test.mjs`) |
| Python release/gateway tests | `test_crm_release`, `test_crm_release_stages`, `test_crm_update_preflight`, `test_gateway_config`, `test_crm_presentation`, new `test_ops_update_handoff`: **51 OK**; gateway `build-routes.test.mjs` 15 pass, 1 skipped (no local pinned nginx image) |
| Not run locally | the CI Docker jobs (packaged-container start under production restrictions, `rehearse-onboarding.mjs`) — no local Docker; they run in `.github/workflows/quality.yml` |
| Local app (`jakh-crm` launch config, fictional dev data) | signed in with the seed's local-only account; Today, Enquiries, deal from enquiry, stage move (history: "Stage: Qualified → Demo"), Settings/Team/roles text, Arabic portal (`lang="ar" dir="rtl"`), quotation actions after the fix |
| Website → OPS enquiry path, end to end, local | the website's real `createEnquiryMiddleware` (its own forwarder) posted EN contact, AR demo and checklist enquiries to the local CRM intake with a throwaway key: all **200** and listed in Enquiries with no mail fallback used; wrong key **401**. Field rules match (`domain.test.mjs` also imports the website validator) |
| Notification wiring | `crm_release.py env_text()` takes the website container's own `BREVO_API_KEY`, `ENQUIRY_RECIPIENT` and `SMTP_FROM` (never printed); new-enquiry emails go to that recipient with the enquirer as reply-to. No recipient or credential value was read or displayed in this review |
| Live, read-only (no sign-in, no form submitted) | `ops.jakh.net` 200 "JAKH CRM", HTTP→HTTPS 301, HSTS, strict CSP, `X-Frame-Options: DENY`, `noindex`, COOP/CORP; `/api/session` 401; `/jakh-intake/enquiry`, `/healthz`, `/portal/` 404 on the staff host; `/jakh-inbound/brevo` and `/jakh-payments/stripe` answer only POST (405 to GET); `my.jakh.net/portal/` 200 in English and Arabic (`dir="rtl"`), `/api/session` 404 there |
| Deployed version = repository | live ETags of `app.js` `nYZIniXjrn…`, `ui.js`, `app.css`, `portal.js`, `portal.css` equal the SHA-256 of this branch's files before the fixes; the image tag computed from this branch before the fixes is **`jakh-crm:7a651a90cca8`**, the live tag recorded on 5 Nov; runtime files are identical between live source `3ef8ddc` and the pre-fix branch |

Still owner-only (not verifiable signed out): Settings → Website enquiries says
*Connected* with a recent arrival on live OPS; the step-5 items still open in
CURRENT-RELEASE (the test enquiry's notification email and the phone home screen);
uptime checks of runbook 4b. No evidence of them is claimed here.

## Defects fixed in source (pending deployment)

| # | Defect (verified) | Fix |
|---|---|---|
| 1 | **Removed portal access came back when any document was emailed** to that contact (staff *Remove access* or a customer admin removing a colleague): `outbox.sendDocument` → `ensurePortalUser` set `active = 1` and mailed a 7-day sign-in link; the daily round does this automatically for invoices and reminders | Only a deliberate invitation re-enables access (`ensurePortalUser(..., { reactivate: false })` from the outbox); the document is still sent, without a sign-in link |
| 2 | **A contact moved to another company kept portal access to the old company** (sessions and links kept working; `portal_users.company_id` never followed); changing the address left the old address able to sign in | Moving the contact or changing its email ends portal access (account off, sessions and links deleted, history line); re-inviting attaches it to the contact's current company |
| 3 | **A quotation the customer accepted online could be reopened** (accepted → sent → draft), edited, and marked accepted again while still printing the customer's name, signature and fingerprint; Duplicate also copied the signature image into the new draft | Online-accepted quotations (`accepted_sha256` set) stay as signed ("Duplicate it to make a new version"); the UI no longer offers *Undo* for them; Duplicate drops all acceptance fields. Staff-recorded acceptance can still be undone |
| 4 | **Per-account sign-in lockout bypass**: the limit counted `email.toLowerCase()` but the lookup used `email.trim()`, so `" owner@…"` got 5 fresh attempts each time | The address is trimmed once and used for both |
| 5 | **One payment could be applied twice to the same invoice** (each allocation checked against the original balance) | The remaining balance is reduced as allocations are checked |
| 6 | **Changing a customer's system address kept its usage key**, so the next user count / subscription report sent the key to the new host | The key and report state are cleared on an address change ("connect again for the new address") |
| 7 | **VAT CSV was not formula-safe** (company names from the website form or CSV import, e.g. `=HYPERLINK(…)`), unlike the other exports | Same neutralisation as `backup.mjs`; negative credit-note amounts stay numbers |
| 8 | `$&` / `$'` typed in a document email message garbled the HTML email (String.replace patterns) | Replacement by function |
| 9 | **Cloudflare injects its Web Analytics beacon into every OPS and portal page** (zone-wide on the Free plan; Rules cannot exclude hosts there); the CRM's CSP blocks it, so every page load logs a CSP error and Cloudflare rewrites private-app HTML | HTML responses send `Cache-Control: no-store, no-transform` (Cloudflare's documented opt-out); scripts, styles and JSON keep edge compression. Analytics on jakh.net is unaffected |

Code: `crm/server/{app,auth,billing,outbox,portal,store}.mjs`, `crm/public/app.js`.
Tests: `crm/tests/review-fixes.test.mjs`, `crm/tests/security.test.mjs`. All eight new
review tests and the new header test were run against the unfixed code and fail there.
No schema change (still 12), so `update-rollback` to the current live image stays
possible after the update.

## Needs an owner decision (not changed)

1. **Issuing keeps the draft's dates.** An invoice drafted on 28 Dec and issued on
   3 Jan is numbered `…-2027-0001` but dated 2026, and its due date may already be
   past (an immediate reminder). Decide with the accountant whether issuing should
   re-date to the issue day.
2. **Auto-renewal off without a notice of non-renewal**: the daily round keeps
   invoicing (and AI connections stay open) after `term_end`; it stops only when a
   notice is recorded. Decide whether "does not renew automatically" should stop
   billing at the term end.
3. **Portal sign-in timing**: the page text is identical for known and unknown
   addresses, but the response waits for the email only for known ones.
4. **Inbound email (runbook 4c, optional)** trusts the From address; ticket numbers
   are sequential. If 4c is enabled, consider requiring Brevo's SPF/DKIM result.
5. **Concurrent runs** ("Run the daily round now" during the scheduled round, or a
   double click on announcements) can send a reminder twice; month-end period
   arithmetic can roll a 31st into the next month.
6. **Reply due** counts UAE weekends but not public holidays (stated in Settings).

Also observed: the staff UI is English with Arabic content shown `dir="auto"`;
documents and the portal are bilingual. Staff ticket replies still email a removed
raiser (the link in it does not sign in, because tokens require an active account).

## Owner step: deploy the fixes (Google Cloud Shell only)

Run in **Google Cloud Shell** (`jame17291@cloudshell`), not on the VM and not in the
Claude app. If you are still connected to the VM from another release, `exit` first.
Do not run it while another release or cleanup is running.

The command is in this folder's [`DEPLOY.md`](DEPLOY.md), pinned to the reviewed fix commit
`6a3ba6b67177ec6af1a027d059413385e4dd35b4`; it uses
`deploy/release/run_ops_update.sh` (same sequence as the 5 Nov update that passed:
new release folder, `plan`, `update` with checked off-VM backup and offline
candidate on a copy of it, `status`, `backup`, `restore-test`). The new image tag
must be **`jakh-crm:c596e3eea912`**.

After it finishes, the agent (or anyone) can check signed out that
`https://ops.jakh.net/` answers `cache-control: no-store, no-transform` and serves
`app.js?v=aveWrlD1QO`. Then sign in once and open a quotation and Settings.
