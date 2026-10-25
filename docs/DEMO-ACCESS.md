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

## Turning it on (after ERP release r7, `jakh-maintenance-20261023-r7`)

On the VM, from that release's checkout, with the CRM's key piped in so it is never typed
into chat or a file:

```bash
K=$(openssl rand -hex 32); printf %s "$K" | sudo python3 deploy/release/tenant.py --tenant demo demo-access-key && printf %s "$K" | sudo docker exec -i jakh-crm-live node bin/crm.mjs set-demo-key; unset K
```

It refuses unless Demonstration database is on and the running release has demo
accounts. Its receipt lists the real accounts whose contact has an email (a lead can read
a contact's email), so the owner can clear any that should stay private.

## The nightly reset (02:00 UAE time)

Every night at 22:00 UTC the demo database goes back to its **golden copy**, and no account
changes because of it (`deploy/release/demo_reset.py`, account handling in
`addons/jakh_branding/models/demo_reset.py`):

1. The ERP image the golden copy was taken from is compared with the running ERP's; a
   different or missing one stops the reset here, nothing touched (see below).
2. Every account is exported from the running ERP, by login: password hash and authenticator
   secret, active, expiry, groups, companies, language, time zone, contact name and email,
   last sign-in, API keys and passkeys, plus the CRM's keys and the demo switches.
3. A safety copy of the database and its filestore is taken (the ERP stopped).
4. The golden copy is restored, the ERP started and checked at `demo.jakh.net`.
5. Every account is applied again and compared with the export (login, password hash, active,
   expiry, groups, last sign-in must all match).

Any failure puts the safety copy back, starts the ERP and emails the backups' alert address.
The ERP is down for about a minute. A lead whose account the golden copy does not hold gets
it back with a new user ID, so they sign in again with the same password. Designations
(Users & Access policies) come from the golden copy itself, so it is taken after they are
prepared. The account export stays in the reset's memory: it goes back to the ERP with the
apply script on the ERP shell's input, never in a file, an argument or the environment. (Until
25 October it went through a file copied into the container, which the ERP's read-only file
system refuses, so the first nightly reset on 24 October failed and put the safety copy back.)

### The golden copy must come from the running release

Every release builds a new ERP image, and one that upgrades modules adds tables, screens and
data an older golden copy lacks (r8, r9). The launcher's guard notices only changed module
versions or required modules, so restoring an older copy used to remove the release's new
features every night without a word. Now `golden` records which ERP it copied: the app
container's image ID and the release name from its launcher facts (in `golden.json` and the
golden receipt). Before exporting or stopping anything, the reset compares that image with
the running ERP's. If they differ, or the golden copy has no recorded image, it restores
nothing (the demo keeps the day's data and accounts), records a `reset-refused` receipt
and emails the backups' alert address, every night until the golden copy is retaken from
the running release's checkout:

```bash
sudo python3 deploy/release/demo_reset.py golden --confirm demo
```

then `install`. Only the image decides; the container name and release name are there for
people. `demo_reset.py status` shows the golden copy's ERP beside the running one
(`erp.match`), and `plan` shows the running one. A release that upgrades modules on the demo
still retakes the golden copy right after its cut-over; forgetting it now means a refused
reset and an email instead of a quietly broken demo.

A golden copy taken before this check (r9's and earlier) has no recorded image. `install`
records the running ERP's for it only when it was taken from that very container: the golden
receipt names the running container, and that container already existed when the copy was
taken (a container never changes image). Otherwise `install` still installs the tool and the
timer, then stops with "Installed, but the nightly reset will refuse": retake the golden copy.

### Step C and the golden copy (owner, once, after the ERP release with demo accounts)

On the VM, from that release's checkout:

```bash
sudo python3 deploy/release/tenant.py --tenant demo demo-access-key
```
(with the key piped in, as above) prepares every designation; then:

```bash
sudo python3 deploy/release/demo_reset.py plan
```
read-only: the running ERP, the enquiries still in the demo database, JAKH CRM's import
receipt, the golden copy and the timer.

```bash
sudo python3 deploy/release/demo_reset.py golden --confirm demo
```
**Step C**, approved by the owner on 23 October 2026: the website enquiries still in the
demo database are deleted, but only when JAKH CRM's import receipt and its unchanged export
of that database show the CRM holds every one of them (any other enquiry stops it, nothing
deleted). Then, after the launcher's restart check, the ERP stops for about a minute while
the golden copy is taken; it is kept on the VM (`/var/lib/jakh-demo-reset/golden/`, the last
two) and in the backup bucket (`demo-golden/<stamp>/`).

```bash
sudo python3 deploy/release/demo_reset.py install
```
installs the tool in `/opt/jakh-demo-reset` and the daily `jakh-demo-reset.timer`
(22:00 UTC). `demo_reset.py status` shows the last golden copy, reset, refusal or failure,
and whether the golden copy matches the running ERP. To change
the demo's settings or sample data for good, change them in the ERP and run `golden` again;
step C has nothing left to delete then.
