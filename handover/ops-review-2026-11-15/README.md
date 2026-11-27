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
  that would matter once real customers use the portal. **(Live since 15 November 2026, 15:09 UTC:
  `jakh-crm:5796928e1428` from `d870054`; see [live-result-summary.json](live-result-summary.json).)** **They were not live until the
  owner runs the update below.** Live OPS currently holds one marked test customer and
  no real portal customers (CURRENT-RELEASE, 23 Oct and 5 Nov), so nothing indicates
  the defects were exercised.
- The owner then asked to follow the review's best practices and suggestions: the
  open decisions now have **recommended defaults in source** (second commit, below).
  Only inbound-email sender checks stay a recommendation.

## What was checked

| Check | Result |
|---|---|
| Source read | `crm/` README, server, portal, billing, auth, intake/notify, release tool `deploy/release/crm_release.py` (+ `inspect_crm_update.py`, `update_ops_readiness.sh`), `deploy/CRM-RUNBOOK.md`, `gateway/crm.nginx.conf`, the 5 Nov readiness handover. An independent code-review pass looked for auth/CSRF/role, portal isolation, webhook, billing and escaping defects; every finding below was re-verified by reading and by a failing test before fixing |
| CRM tests (`cd crm && npm test`) | 119/119 before; **137/137 after** (16 regressions in `crm/tests/review-fixes.test.mjs`, 2 in `security.test.mjs`); also passed in a clean worktree of the commit |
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

## Recommended defaults applied (owner's go-ahead, 15 November 2026)

Commit `8b8e539`. Each was a decision point; the choice follows the agreement, UAE VAT
practice and common billing practice, and is easy to revisit.

| # | Was | Now |
|---|---|---|
| 1 | Issuing kept the draft's dates: a draft from 28 Dec issued on 3 Jan was numbered `…-2027-…` but dated 2026, its due date possibly already past | A draft nobody re-dated is **dated the day it is issued**, its payment term kept (due date moves with it). A date chosen on the draft (for example an invoice issued earlier elsewhere) is kept, and the **number's year is the invoice date's year** |
| 2 | Nothing renewed a term; billing went on past `term_end` unless a notice was recorded, even with auto-renewal off | The daily round **renews auto-renewing terms** at their end (logged; the agreement renews them unless notice is given). A subscription that does not renew (notice, or auto-renewal off) is **not invoiced past its term**, its AI connections stay open only to the term's last day, and the owner is told every morning until it is renewed or ended |
| 3 | A monthly period from the 31st ended on the 2nd of the month after next, and the day drifted | Periods and terms **keep the subscription's day of the month** (31 Jan–27 Feb, 28 Feb–30 Mar, 31 Mar…); pro rata upgrades use the running invoice's own period start |
| 4 | Reply due skipped only weekends | Also skips **UAE private-sector public holidays** from the owner-reviewed list in `scripts/uae_calendar.py` (a test keeps both lists equal). MoHRE confirmed National Day 2026 as **2–3 December** on 13 November 2026, matching the list. After 28 Feb 2027 only weekends count until the next announced dates are added to both lists |
| 5 | "Run the daily round now" during the scheduled round, or two clicks on an announcement, could email twice | **One daily round at a time** per database (a second gets 409); an announcement is **claimed before** it is emailed |
| 6 | Portal sign-in waited for the email only for addresses with access | The answer **no longer waits for the email**, so it takes the same time for every address |

Still a recommendation only: **inbound email (runbook 4c, optional)** trusts the From
address. It cannot read anything (replies go to the real raiser), but a forged From
could add a message to an open ticket. If 4c is turned on, first confirm what
authentication result Brevo's inbound payload carries and require a pass for ticket
replies; it was not changed blind.

Also observed: the staff UI is English with Arabic content shown `dir="auto"`;
documents and the portal are bilingual. Staff ticket replies still email a removed
raiser (the link in it does not sign in, because tokens require an active account).

## User-pack pricing (owner decision, 15 November 2026)

Commit `d870054`: OPS prices new deals, converted enquiries, quotations and customers
with website R14's user packs (`crm/public/pricing.js`, a port of
`website/scripts/commercial-offer.mjs`; `crm/tests/pricing.test.mjs` fails if they ever
disagree for 1–400 users). A pack is recorded as its users at its rate (22 users → Team
pack, 25 users at $10 = $250). More than 250 users or AED: price entered by hand.
Quotation lines, subscription invoices, record views and the portal (EN/AR) name the
pack. Saved prices never change (no migration, no backfill); Settings shows the packs.
145/145 CRM tests, 51 release Python tests, publish check ok. Schema still 12.
**Publish website R14 only after this OPS update is live.** Not changed: the
"Website offer: $10" line in the repository's `CLAUDE.md` (an agent-instruction file,
left for the owner to update); `AGENTS.md` and `deploy/CRM-RUNBOOK.md` have no price lines.

## Owner step: deploy the fixes (Google Cloud Shell only)

Run in **Google Cloud Shell** (`jame17291@cloudshell`), not on the VM and not in the
Claude app. If you are still connected to the VM from another release, `exit` first.
Do not run it while another release or cleanup is running.

The command is in this folder's [`DEPLOY.md`](DEPLOY.md), pinned to
`d8700541b06225de03e9e3928daaf9e5f0732f72` (`6a3ba6b` fixes, `8b8e539` defaults,
`d870054` user packs); it uses
`deploy/release/run_ops_update.sh` (same sequence as the 5 Nov update that passed:
new release folder, `plan`, `update` with checked off-VM backup and offline
candidate on a copy of it, `status`, `backup`, `restore-test`). The new image tag
must be **`jakh-crm:5796928e1428`**. Still no schema change (12).

After it finishes, the agent (or anyone) can check signed out that
`https://ops.jakh.net/` answers `cache-control: no-store, no-transform` and serves
`app.js?v=nUOekDNmER`. Then sign in once and open a quotation and Settings (Automation
and the reply-due note describe the new behaviour).
