# Referral partner programme: website R23, OPS update and the new inbox (3 December 2026)

Prepared, **not live**. Branch `work/website-partners-2026-12-03`.

## What the owner asked

A partner from Algeria asked about referral and reseller terms. The owner chose a referral programme and asked for a
landing page on jakh.net with the 20% commission, a simple portal for registering referrals, and a short partner
agreement, written in a polite, easy-going tone. The owner set these rules:

| Point | Owner's decision |
|---|---|
| Commission | 20% of licence value = annual recurring revenue (ARR), **first year only**, after discount, VAT excluded, nothing on implementation or set-up fees |
| When paid | After the customer has fully paid the first year |
| How a referral is recorded | A portal (built as a form on the partner page, saved in OPS) |
| Who can join | Anyone: freelancers or companies |
| Payout | Bank transfer; bank fees are not paid by JAKH |
| Agreement | A short partner agreement |
| Notifications | The new JAKH mailbox, "for now", for the website and OPS: all notifications, leads and messages |

The owner wrote "after VAT", which the page and agreement read as **VAT excluded** (VAT is a tax, not revenue).

**Claude's proposals, for the owner to confirm or change.** They are on the public page and in the agreement:
- A referral is protected for **6 months** from registration. The first registration wins. No commission if the
  company was already a customer, or was already talking with JAKH in the 6 months before.
- Payment within **30 days** after the customer has fully paid the first year, in **US dollars**. If a transfer to
  the partner's country is not possible, another lawful way is agreed. Refunds or credits adjust the commission.
- Either side can end the agreement by email; referrals already accepted keep their 6 months. JAKH gives 30 days'
  notice of changes. UAE law applies, with UAE courts.
- The commission is on the customer's first order. Users added later are not included.
- Reselling is not offered now: the customer signs and is invoiced by JAKH directly.

A UAE lawyer should review the agreement, as with the subscription agreement in OPS. The page says nothing about
any legal review.

## What changed

- **Website (R23)**: `/en/partners/` and `/ar/partners/` explain the programme: 20% in brief, four steps, who does what,
  the commission rules and a worked example. The example uses the published Team pack: $250 a month × 12 = $3,000,
  so the commission is $600. It is computed from `scripts/commercial-offer.mjs`, never typed. The pages also have two
  forms (apply to join; register a referral) and a FAQ that answers the Algerian partner's five questions.
  `/en/partners/agreement/` and `/ar/partners/agreement/` hold the Referral Partner Agreement, version 1.0,
  3 December 2026, in 12 short sections. The footer gains "Partner programme". The header button "Fill in the form" is now **"DEMO request"**, with **"Become a partner"** beside it (owner, 3 December 2026; inside the menu on phones and tablets). The site now has 76 pages and
  160 redirects. R22's main JS/CSS are retained for cached pages. Source: `website/src/partner-experience.jsx`.
- **Forms**: both use the existing `/api/enquiries` contract with two new types. `partner` has the company optional
  and the agreement version in the message. `referral` treats the client as the enquirer and puts the partner and
  the client's permission in the message.
- **OPS**: the types "Partner application" and "Partner referral" appear in Enquiries and in the form filter.
  "Make it a deal" on a referral sets the deal source to **Partner**, and the partner stays in the deal history.
  Reply emails are pre-written for both. The live **ERP Training Library** link (applied on 30 November outside
  Git) is now in the source, exactly as it is live, so this update keeps it.
- **Inbox**: `deploy/release/website_inbox.py` gives the live website one more private settings file, `inbox.env`,
  that sets only `ENQUIRY_RECIPIENT` on the same image. OPS copies that value into `CRM_NOTIFY_TO` during its update.
  The address is never in Git, on a page or printed in full.

How a partner referral is recorded: the form on jakh.net sends it to OPS, which saves it with the date and time.
OPS then emails the inbox and lists the referral under Enquiries → Partner referral. Partners do not get a login.
JAKH confirms each referral by email (the page promises within 2 working days).

## Checks run (laptop, 3 December 2026)

- Website: 86 tests pass (79 existing, updated from 72 to 76 pages, plus 7 new in `tests/partners.test.mjs`).
  The build has 76 pages.
- OPS: 146 tests pass, including a new one: a partner application without a company, a referral that must name the
  company, the kind filter, and the referral becoming a deal with source Partner and the partner in its history.
- Release tooling: 114 Python tests (website R13–R23, inbox step, OPS release, gateway); 9 skipped as historical.
  Gateway 19 tests pass. The route map equals `website-r23.json`.
- Browser (local server): EN and AR at 1280×800 and 390×844. No sideways scrolling and no console errors.
  `#register` opens the referral tab. A synthetic referral passed the server's checks and got the honest "not sent"
  message, because the laptop has no mail set up.

**Not checked:**
- The Cloud Shell build matching the manifest (the run checks it first and stops if it differs).
- OPS and the website on the server.
- Delivery to the new inbox.

## To put it live (Google Cloud Shell, about 20 minutes)

One command runs three steps in order. Each step stops the run if it fails:
1. The inbox (website restarts on the same image).
2. The OPS update (checked backup, offline trial, swap, backup, restore test).
3. Website R23 (as a VM service, so a disconnect cannot stop it halfway).

Replace `NEW-INBOX` with the mailbox address; it is not stored in Git.

    JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
    git -C "$JAKH_SOURCE" fetch origin work/website-partners-2026-12-03
    git -C "$JAKH_SOURCE" show FETCH_HEAD:deploy/release/run_website_partners.sh > /tmp/jakh-partners.sh
    bash /tmp/jakh-partners.sh <commit> NEW-INBOX

`<commit>` is the full commit id given with this branch. If a step stops, return its output and do not rerun until it
has been read. Rollbacks:
- Inbox: `website_inbox.py rollback`.
- OPS: `crm_release.py update-rollback`.
- Website: `website_release_r23.py rollback`.

## After it is live

1. Open `https://jakh.net/en/partners/` and the Arabic page. Send one test referral marked "TEST" from the form.
2. Check that it arrives in OPS → Enquiries → Partner referral and that an email reaches the new inbox. Then mark
   the test enquiry Spam.
3. In OPS → Settings, the public reply-to address is separate. Change it there if customer replies should go to the
   new mailbox too.
