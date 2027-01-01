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
| **Pipeline** | Board (drag between stages) or list. Stages: New lead → Qualified → Demo → Proposal → Negotiation, then Won or Lost (with a reason). Value = users × price per user per month. New deals are priced by the website's user packs (`public/pricing.js`, checked against `website/scripts/commercial-offer.mjs`): up to 10 users at $12 per user; Team 25 users $250, Company 100 users $800, Group 250 users $1,500 a month, extra users at the pack's rate, the cheaper total applies; a smaller count that costs less as a bigger pack is recorded as that pack's users; more than 250 users is priced by hand. Saved prices never change by themselves |
| **Deal** | Stage bar, the one next step with a date ("Done — what's next?"), call/email/meeting/WhatsApp notes, users, price, monthly and yearly value, one-off implementation fee, the website message, an owner. **Demo**: a calendar invitation (.ics) emailed to the contact; moving the demo and sending again moves it in their calendar instead of adding a second meeting; "Add to my calendar" for your own |
| **Quotations** | A quotation for the JAKH ERP subscription, made from a deal (users, price and implementation fee filled in) or a company. Lines are per month (the subscription) or one-off (implementation, data migration, training, custom work), with discounts and an optional tax such as VAT. Totals: per month, per billing period, one-off and the first term (12 months by default). Printed or saved as an A4 PDF in English or Arabic, with the letterhead from Settings. Draft → Sent (the deal moves to Proposal) → Accepted or Declined; a sent quotation is not changed (Duplicate makes the next version); an accepted one can mark the deal won with its users and price |
| **Companies** | Contractors (type, emirate, size), their contacts, deals, subscription, invoices and the full history. **Import CSV**: companies, contacts or leads from a spreadsheet or another CRM, with a preview before anything is saved |
| **Customers** | Each won deal becomes a customer subscription and keeps the accepted quotation and its term. **Activate** requires an accepted order linked to the subscription/deal and full recorded payment of its first issued invoice (both shown); partial payments, credit-only settlement and unrelated company invoices do not qualify. Only Admin can approve a deliberate exception with a reason, actor and missing conditions retained in the activation history; the term starts and gets its end and notice dates. Renew, turn auto-renewal on or off, record or withdraw a notice of non-renewal, end the subscription. **Change users**: an increase inside an invoiced period drafts a pro rata invoice for the rest of it (upselling). A customer on the website's packs moves with them, up and down, so they always pay the cheaper pack total (10 users growing to 25 pay $250 a month); an agreed price stays unless a new one is entered, and above 250 users a price is needed; **New price from the renewal** is announced to the customer before the notice deadline and applies from the next term. **Milestones** (the proposal's six, dated from the kick-off), yearly **maintenance hours** in half hours and the **monthly service note** are kept here and shown in the portal; user counts are recorded (by hand, or **automatically** once a day from the customer's own JAKH ERP, which answers with two counts and no names) and anything above the contract is flagged here, on Today and in the daily summary. With the same key, the customer's system is told the subscription state its **AI connections** follow: open while the subscription is Active, until the last day the agreement still owes the service without a newer payment; closed when paused or ended (within ten minutes of a change, and daily). **Onboarding** and **offboarding** checklists follow deploy/CUSTOMER-ONBOARDING.md: commercial and legal, the customer's own Google Cloud project, the server (with the exact host.py / tenant.py / jakh_backup.py commands for this customer, and a draft deploy/tenants/<name>.json the validator accepts), their system, go-live; and on exit notice, final invoice, exports, final backup in their bucket, handover confirmed, JAKH's access removed, server removed. The CRM holds no cloud or server credentials: you run the commands, it keeps the record |
| **Billing** | Proforma invoices, invoices and credit notes with lines and VAT, made from a quotation, a subscription's next billing period, or by hand. A draft has no number; issuing numbers it (JAKH-PF / JAKH-INV / JAKH-CN-year-0001) and freezes it, supplier and customer details included; corrections are credit notes. Payments (bank transfer by default) are applied to the oldest unpaid invoices or to the one chosen, and each makes a payment receipt (JAKH-RC). Statements of account per customer. Once your TRN is in Settings, documents are UAE tax invoices: 5% VAT per line, both TRNs and addresses, and AED totals at 3.6725 for USD invoices. Not e-invoices |
| **Documents and email** | Every document (quotation/order form with signature blocks, proforma, invoice, credit note, receipt, statement, agreement) is rendered on the server in English or Arabic: the preview, Print, the PDF (the CRM's own sandboxed renderer on the server) and the email. Send by email goes through Brevo from the website's sender with your public email as reply-to, logs the email, marks a quotation sent and issues a draft invoice first |
| **Agreement** | The JAKH Subscription Agreement (a starting draft written for JAKH, for a UAE lawyer to review; versions are published, never edited) and standard quotation terms with notice period, payment terms and governing law from Settings. Settings also says which contract an accepted quotation is an order under: this agreement (only once published) or the signed proposal. A sent quotation keeps the terms it was sent with |
| **Customer portal** (my.jakh.net) | Customers sign in with an emailed one-time link (opening it shows a Sign in button, so mail scanners cannot use it up). They see their subscription and system address, what waits for them, quotations (accept with name, title, an optional drawn signature, the agreement version, IP, time and a SHA-256 fingerprint of the document as shown; or decline with a reason), invoices, proformas, credit notes, receipts, the published agreement, documents JAKH shared with them (the signed contract), signed orders, monthly service notes, maintenance hours, guides and their statement, in English or Arabic. Requests: support tickets (topic, priority, thread) and structured subscription changes (add users, fewer users from the renewal, notice of non-renewal, which turns auto-renewal off). Documents emailed to a contact carry a sign-in link straight to them; people in copy get the document in an email of its own, without it. **Who may do what:** the first person is the main contact and an admin, everyone after that a member until an admin or JAKH says otherwise; admins (and the person a quotation is addressed to) sign, admins give notice, change the billing details, manage people and support contacts (3 by default) and read the history; nobody at the customer can remove the main contact. A second sign-in step and "sign out everywhere" are under Your account. **Project:** go-live date and milestones, accepted in the portal or answered with open points. **Balances** are per currency, as on the statement, and payments not yet applied are shown as held. **Emails to the customer:** request received, answered, resolved (to everyone who follows it), order signed with the signed copy, receipt, notice received, renewal ahead and done, new price, milestone ready, document shared, access changed or removed. The portal address serves only the portal; the staff address never does |
| **Support** | Tickets from the portal or by email, most urgent first: replies (the customer is emailed a link back and, with the support address set up, can simply reply to the email), internal notes the customer never sees, attachments (screenshots, PDF, Excel, Word; checked by content, downloads only), status, an assignee. Subscription requests link to the subscription and an amendment quotation. Contacts get "Invite to the customer portal" / "Remove access". **Announcements** (news, planned maintenance, service problems) show at the top of the portal and can be emailed once to everyone with access |
| **Documents** | JAKH's own files (proposals, price notes, signed copies), for staff only: never in the customer portal. Admins add them, choose who can open each one (admins only, the default, or everyone on the team), add newer versions (the earlier ones stay) and delete them. PDF, Word, Excel, CSV, text and images up to 5 MB, checked by content, downloads only; sent in parts of 512 KB, so the gateway's 1 MB limit stays. Kept in the database, so the daily SQLite backup has them; the JSON export lists them without their contents |
| **Reports** | Recurring revenue by month and how it moved (new, more, less, ended), growth and net revenue retention, a weighted pipeline forecast, win rate and time to win, lost reasons, where customers come from, invoiced against received, and what is owed by age |
| **Settings** | Team (Admin, Sales, Finance, Support; invited by email), website connection status, default currency/invoice prefix, the user packs (read only), the letterhead, VAT and bank details, automation (subscription invoices, reminders), the customer portal (urgent phone, support hours and answer times, support contacts, and what is still missing before the first customer), replies by email, demos (meeting link, length, booking page), the agreement, personal data requests (find, download, erase) and spam retention, complete backup (JSON) and CSV exports, password, two-step sign-in, sign out everywhere |
| **Daily round** | Every morning after 07:00 UAE: next-period invoices (drafted or issued and emailed), payment reminders and the notice before suspension, the renewal email 30 days before a customer's last day to say no, service notes that are due, automatic user counts and the subscription report for AI connections, clean-up of spam and expired links; the owner gets one email with what happened and what needs them |

In the portal customers can also pay an invoice by card (Stripe Checkout, once its keys
are set; the signed webhook records the payment), and a customer admin invites and removes
colleagues.

Money is kept in cents; USD and AED (AED added to USD totals at the 3.6725 peg). Google
Cloud hosting is billed by Google to the customer and is not part of the price.

## Technical shape

- Node 24, **no npm packages**: `node:http` and `node:sqlite` (one SQLite file, WAL).
  `server/` (API, sign-in, intake, store), `public/` (the app: plain JavaScript modules,
  no build step), `bin/crm.mjs` (owner tasks: accounts, intake key, import, backup).
- **Sign-in:** scrypt password hashes, a random session token whose SHA-256 is stored,
  `__Host-` cookie (HttpOnly, Secure, SameSite=Lax), a CSRF token and same-origin check on
  every change, lockout after repeated failures (per address and per account), sessions
  ending after 7 idle days or 30 days, optional two-step sign-in (authenticator app codes,
  RFC 6238, with single-use recovery codes). Roles are enforced by the server on every
  change. Strict Content-Security-Policy (no inline script or style), `frame-ancestors
  'none'`, `noindex`.
- **Website intake:** `POST /jakh-intake/enquiry` accepts exactly what the website already
  sends to JAKH ERP (`website/server/enquiries.mjs`): bearer key checked against its stored
  SHA-256, 8 KiB limit, the same field rules as the ERP, one enquiry per submission ID, then
  an email to the owner (Brevo). The gateway exposes it only on its internal listener.
- **Data safety:** every change is one transaction and leaves a history line; edits carry
  the version you saw and are refused (409) if the record changed elsewhere; nothing is
  hard-deleted except contacts, your own notes, JAKH's own documents (by an admin, with
  their files), erased personal data and spam past its
  retention; complete backup excludes passwords, sessions, two-step secrets, key hashes and
  customer usage keys; CSV cells that look like formulas are neutralised.
- **Other endpoints:** `/jakh-inbound/brevo` (email replies; its own key, SHA-256 only),
  `/jakh-payments/stripe` (only with Stripe keys; signature checked), both on ops.jakh.net.

## Develop and test

```sh
npm run dev     # seeds crm-dev.sqlite with fictional records; http://127.0.0.1:8766
npm test        # node --test: API, intake parity with the website, CLI, UI helpers
```

The development account is in `scripts/dev-seed.mjs` and works only with that local
database. `crm-dev.sqlite` and any `*.sqlite` file are ignored by Git. The Python tests for
the release tool and the gateway entry are `tests/test_crm_release.py` at the repository root.
