# JAKH CRM 3 (ops.jakh.net)

JAKH's own sales system: the website's enquiries arrive here, become deals, deals
become customers with a subscription, and customers are billed. It replaces the ops
JAKH ERP system at `ops.jakh.net` (owner's decision, 23 October 2026; deployment in
`deploy/CRM-RUNBOOK.md`).

It is a redesign of JAKH CRM 2 (GitHub `jame17291-sys/JAKHCRM`, the local Mac app made
for Oracle NetSuite channel sales). That app and its records stay where they are; nothing
of them is copied here. What carried over: next steps that move into the history when
done (with the planned date), readable records with separate editing, the activity
history, complete backups, spreadsheet exports, and refusing an edit made on a stale copy.
What went: partners, PDR/DDA checkpoints, iLines exports and NetSuite vocabulary.

## How JAKH sells, and what each screen does

| Screen | For |
|---|---|
| **Today** | Replies due (the website promises a reply within one working day; UAE weekend Saturday–Sunday), follow-ups overdue/today/this week, demos coming up, pipeline by stage, deals without a next step, last 90 days |
| **Enquiries** | Every website form (demo request, contact, checklist). Reply by email (pre-written English or Arabic), WhatsApp or phone; mark replied, not a fit or spam; follow-up date and notes; **Make it a deal** creates the company, contact and deal in one step and keeps the message in the deal history |
| **Pipeline** | Board (drag between stages) or list. Stages: New lead → Qualified → Demo → Proposal → Negotiation, then Won or Lost (with a reason). Value = users × price per user per month ($7 by default, Settings) |
| **Deal** | Stage bar, the one next step with a date ("Done — what's next?"), call/email/meeting/WhatsApp notes, users, price, monthly and yearly value, one-off implementation fee, demo time, the website message |
| **Quotations** | A quotation for the JAKH ERP subscription, made from a deal (users, price and implementation fee filled in) or a company. Lines are per month (the subscription) or one-off (implementation, data migration, training, custom work), with discounts and an optional tax such as VAT. Totals: per month, per billing period, one-off and the first term (12 months by default). Printed or saved as an A4 PDF in English or Arabic, with the letterhead from Settings. Draft → Sent (the deal moves to Proposal) → Accepted or Declined; a sent quotation is not changed (Duplicate makes the next version); an accepted one can mark the deal won with its users and price |
| **Companies** | Contractors (type, emirate, size), their contacts, deals, subscription, invoices and the full history |
| **Customers** | Each won deal becomes a customer subscription and keeps the accepted quotation and its term. **Activate** when the order is accepted and the first invoice paid (both shown); the term starts and gets its end and notice dates. Renew, turn auto-renewal on or off, record or withdraw a notice of non-renewal, end the subscription. **Change users**: an increase inside an invoiced period drafts a pro rata invoice for the rest of it (upselling); user counts are recorded and anything above the contract is flagged here and on Today. **Onboarding** and **offboarding** checklists follow deploy/CUSTOMER-ONBOARDING.md: commercial and legal, the customer's own Google Cloud project, the server (with the exact host.py / tenant.py / jakh_backup.py commands for this customer, and a draft deploy/tenants/<name>.json the validator accepts), their system, go-live; and on exit notice, final invoice, exports, final backup in their bucket, handover confirmed, JAKH's access removed, server removed. The CRM holds no cloud or server credentials: you run the commands, it keeps the record |
| **Billing** | Proforma invoices, invoices and credit notes with lines and VAT, made from a quotation, a subscription's next billing period, or by hand. A draft has no number; issuing numbers it (JAKH-PF / JAKH-INV / JAKH-CN-year-0001) and freezes it, supplier and customer details included; corrections are credit notes. Payments (bank transfer by default) are applied to the oldest unpaid invoices or to the one chosen, and each makes a payment receipt (JAKH-RC). Statements of account per customer. Once your TRN is in Settings, documents are UAE tax invoices: 5% VAT per line, both TRNs and addresses, and AED totals at 3.6725 for USD invoices. Not e-invoices |
| **Documents and email** | Every document (quotation/order form with signature blocks, proforma, invoice, credit note, receipt, statement, agreement) is rendered on the server in English or Arabic: the preview, Print, the PDF (the CRM's own sandboxed renderer on the server) and the email. Send by email goes through Brevo from the website's sender with your public email as reply-to, logs the email, marks a quotation sent and issues a draft invoice first |
| **Agreement** | The JAKH Subscription Agreement (a starting draft written for JAKH, for a UAE lawyer to review; versions are published, never edited) and standard quotation terms with notice period, payment terms and governing law from Settings |
| **Customer portal** (my.jakh.net) | Customers sign in with an emailed one-time link (opening it shows a Sign in button, so mail scanners cannot use it up). They see their subscription and system address, what waits for them, quotations (accept with name, title, an optional drawn signature, the agreement version, IP, time and a SHA-256 fingerprint of the document as shown; or decline with a reason), invoices, proformas, credit notes, receipts, the published agreement, signed orders and their statement, in English or Arabic. Requests: support tickets (topic, priority, thread) and structured subscription changes (add users, fewer users from the renewal, notice of non-renewal, which turns auto-renewal off). Documents emailed to a contact carry a sign-in link straight to them. The portal address serves only the portal; the staff address never does |
| **Support** | Tickets from the portal, most urgent first: replies (the customer is emailed a link back), internal notes the customer never sees, status (new, in progress, waiting for the customer, resolved, closed). Subscription requests link to the subscription and an amendment quotation. Contacts get "Invite to the customer portal" / "Remove access" |
| **Settings** | Website connection status, default price/currency/invoice prefix, the quotation letterhead (legal name, address, public email, phone, tax registration number), validity, tax and terms in English and Arabic, complete backup (JSON) and CSV exports, password, sign out everywhere |

Money is kept in cents; USD and AED (AED added to USD totals at the 3.6725 peg). Google
Cloud hosting is billed by Google to the customer and is not part of the price.

## Technical shape

- Node 24, **no npm packages**: `node:http` and `node:sqlite` (one SQLite file, WAL).
  `server/` (API, sign-in, intake, store), `public/` (the app: plain JavaScript modules,
  no build step), `bin/crm.mjs` (owner tasks: accounts, intake key, import, backup).
- **Sign-in:** scrypt password hashes, a random session token whose SHA-256 is stored,
  `__Host-` cookie (HttpOnly, Secure, SameSite=Lax), a CSRF token and same-origin check on
  every change, lockout after repeated failures (per address and per account), sessions
  ending after 7 idle days or 30 days. Strict Content-Security-Policy (no inline script or
  style), `frame-ancestors 'none'`, `noindex`.
- **Website intake:** `POST /jakh-intake/enquiry` accepts exactly what the website already
  sends to JAKH ERP (`website/server/enquiries.mjs`): bearer key checked against its stored
  SHA-256, 8 KiB limit, the same field rules as the ERP, one enquiry per submission ID, then
  an email to the owner (Brevo). The gateway exposes it only on its internal listener.
- **Data safety:** every change is one transaction and leaves a history line; edits carry
  the version you saw and are refused (409) if the record changed elsewhere; nothing is
  hard-deleted except contacts and your own notes; complete backup excludes passwords,
  sessions and the intake key hash; CSV cells that look like formulas are neutralised.

## Develop and test

```sh
npm run dev     # seeds crm-dev.sqlite with fictional records; http://127.0.0.1:8766
npm test        # node --test: API, intake parity with the website, CLI, UI helpers
```

The development account is in `scripts/dev-seed.mjs` and works only with that local
database. `crm-dev.sqlite` and any `*.sqlite` file are ignored by Git. The Python tests for
the release tool and the gateway entry are `tests/test_crm_release.py` at the repository root.
