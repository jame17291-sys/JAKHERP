# Demo accounts for leads (ERP side)

JAKH CRM gives a lead a time-limited account on the demo ERP (`demo.jakh.net`) after the
qualification meeting. This is the ERP half; the CRM half (the deal's Demo access card,
`crm.mjs set-demo-key`, the daily status) lives in `crm/`. Code:
`addons/jakh_branding/models/demo_access.py`, `controllers/demo_access.py`, tests in
`addons/jakh_branding/tests/test_demo_access.py`.

## On and off

Two settings, both under Settings → General → Demonstration, must be on:
**Demonstration database** (already used for View as) and **Demo accounts for leads**.
`tenant.py --tenant demo demo-access-key` turns the second one on together with the key.
With demo accounts on:

- every page of the web client and the portal shows, in English and Arabic: "Sample data
  for a JAKH ERP demonstration. Changes are erased every night at 02:00 UAE time. Other
  demo visitors can see what you enter; do not enter real business information.";
- the sign-in page adds "Demo accounts are given after a qualification meeting." with
  **Request a demo** (`https://jakh.net/en/demo/` or `/ar/demo/`);
- outgoing email is off: nothing is sent, Brevo is not called, including password-reset
  emails for the owner.

## The endpoint

`POST https://demo.jakh.net/jakh/demo-access`, `Authorization: Bearer <key>`, JSON body of
at most 8 KiB. The ERP keeps only the key's SHA-256 (`jakh.demo_access_key_sha256`).

| Status | Meaning |
|---|---|
| 404 `{"ok": false}` | demo accounts are not on for this database (any key) |
| 401 `{"ok": false}` | no key set, or not the right key |
| 413 `too_large` | body over 8 KiB |
| 400 `invalid_json`, `invalid_request`, `invalid_email`, `invalid_days`, `invalid_name`, `invalid_emails` | the request is refused, nothing changed |
| 409 `other_account` | the address is the login of an account the endpoint did not create (owner, support, staff) |
| 409 `not_found`, `not_active` | extend: no such lead, or their access already ended (grant again) |
| 409 `role_not_limited` | the demo role would include administration (a safety stop; nothing changed) |

| Action | Body | Answer |
|---|---|---|
| grant | `email`, `name`, `days` (1–14), optional `lang` (`en` or `ar`, default `en`) | `ok`, `login` (the email), `password` (new each time, only here), `expires_at` |
| extend | `email`, `days` (1–14) | `ok`, `expires_at` (from the later of now and the current expiry, at most 14 days ahead) |
| revoke | `email` | `ok` (also when there is no such lead) |
| status | `emails` (at most 200) | `ok`, `users`: `email`, `active`, `expires_at`, `last_login_at` for each lead found |

Times are UTC, `YYYY-MM-DDTHH:MM:SSZ`. Every grant, extend and revoke is in the Business
Audit log; request bodies are never logged.

## The lead's account

- Signs in with their email (any case) and the password from the grant.
- The ERP never stores the email: only its SHA-256, readable by administrators only. The
  login is a random `demo.xxxxxxxxxx`, the name is the **first name only**, the contact
  has no email or company. Another visitor can see that first name on a record the lead
  touched that day, nothing else.
- Role: the Construction Director designation (every business app on the sample
  companies); no Settings, users, apps or database tools. The grant stops if that
  designation ever implies administration.
- View as: the lead may switch into designations the owner has prepared (the
  `demo-access-key` stage prepares all of them) and back to their own account; a lead
  never creates or changes a demonstration user.
- At expiry (or revoke): sign-in is refused at once, every request of an open session ends
  it, including one viewing as a designation, and a job every 15 minutes archives the
  account and changes its password. 30 days after expiry the name becomes "Former demo
  visitor" and the address hash is removed.

## Turning it on (after the ERP release that contains it)

On the VM, from that release's checkout, with the CRM's key piped in so it is never typed
into chat or a file:

```bash
K=$(openssl rand -hex 32); printf %s "$K" | sudo python3 deploy/release/tenant.py --tenant demo demo-access-key && printf %s "$K" | sudo docker exec -i jakh-crm-live node bin/crm.mjs set-demo-key; unset K
```

It refuses unless Demonstration database is on and the running release has demo
accounts. Its receipt lists the real accounts whose contact has an email (a lead can read
a contact's email), so the owner can clear any that should stay private.

## Not built yet

The nightly reset at 02:00 UAE (golden copy restored, every account kept) and the owner's
step C before the golden copy (deleting the two real enquiry copies) are the next piece.
