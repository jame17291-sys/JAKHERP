# JAKH CRM at ops.jakh.net, in place of the ops ERP

The owner asked on 23 October 2026 to stop using a JAKH ERP system for JAKH's own
business and to use JAKH CRM there instead: `ops.jakh.net` shows the CRM, and the
website's forms (demo request, contact, checklist) arrive in it. The CRM is redesigned
for JAKH's own sales (see `crm/README.md`); the earlier JAKH CRM for Oracle channel
work (GitHub `jame17291-sys/JAKHCRM`, the Mac app) and its records are not touched or
copied.

**Steps 1–4 ran on 23 October 2026** (facts in `CURRENT-RELEASE.md`). Each stage checks
itself and stops on any problem; paste the output of each one.

What changes on the VM:

| Item | Now | After |
|---|---|---|
| `ops.jakh.net` | the ops ERP (`jakh-ops-live`, `jakh-pdf-ops`, `jakh-ops-db`) | JAKH CRM (`jakh-crm-live`, volume `jakh-crm-data`, network `jakh-crm-net` `<private-subnet>`) |
| Website enquiries | gateway listener → ops ERP | gateway listener → CRM (same URL and key; the website is not changed) |
| ops ERP | running, daily backups | stopped; final backup in `gs://…/ops/` restored as a test; then removed |
| Backups | `jakh-backup@ops` daily | `jakh-crm-backup.timer` daily to `<bucket>/crm/daily/<stamp>/` |
| PDF documents | the ops ERP's `jakh-pdf-ops` | the CRM's `jakh-pdf-crm` (internal network, no internet) |
| jakh.net, demo.jakh.net, website | unchanged | unchanged |
| Cloudflare | `ops.jakh.net` route on the tunnel | **keep it** (the CRM uses the same address), and **add `my.jakh.net`** (the customer portal) the same way |

`ops.jakh.net` is unavailable for a few minutes (from step 3 to step 4). Enquiries sent
in that time go to jakh.net's ERP and step 4 copies them into the CRM; none are lost.

## 1. Cloud Shell (`<user>@cloudshell`): ship the reviewed checkout

These two commands run in **Google Cloud Shell**, not in the Claude app and not on the VM.

```bash
git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q <commit> && git -C ~/jakherp-r6 log --oneline -1 && tar -C ~/jakherp-r6/.. -czf ~/jakh-crm.tar.gz jakherp-r6
```
```bash
gcloud compute ssh <user>@<vm> --zone <zone> --project <project> --command 'T=~/jakh-tools/<commit>; test ! -e $T && mkdir -p $T && tar -C $T -xzf - && git -C $T/jakherp-r6 rev-parse HEAD' < ~/jakh-crm.tar.gz
```

It must print the full `<commit>` hash. Then connect to the VM and
`cd ~/jakh-tools/<commit>/jakherp-r6`.

## 2. VM (`<user>@<vm>`): the CRM, not reachable yet

```bash
sudo python3 deploy/release/crm_release.py plan
```
`plan` changes nothing. Check: both containers `true`, every website setting `true`,
`subnet_…_used_by_others` empty, `crm_container` `absent`, `gateway_now` `with the ops ERP`.

```bash
sudo python3 deploy/release/crm_release.py install
```
Builds the image from this checkout's `crm/` (base `node:24.22.0-bookworm-slim`, no
npm packages), creates the network and volume, starts the CRM's own PDF renderer
`jakh-pdf-crm` (the image of jakh.net's reviewed renderer `jakh-pdf-r6`, same hardening,
seccomp and AppArmor profile, on the internal network `jakh-crm-pdf-net` `<private-subnet>`
with no internet), starts `jakh-crm-live` (read-only, no capabilities, 512 MB, no
published port), stores the SHA-256 of the website's intake key and turns on emails
(new-enquiry alerts to you; quotations, invoices, receipts and statements to customers)
with the website's Brevo key and sender. None of these values is printed.

Before sending anything to a customer, fill in Settings → Letterhead (a public email:
replies go there), VAT and invoicing (TRN once registered, bank details) and Agreement
(have the subscription agreement reviewed, then publish it).

```bash
sudo python3 deploy/release/crm_release.py owner
```
Asks for the name the CRM greets you with, then the container asks for your password
twice (hidden, at least 12 characters). You sign in with the website's private enquiry
address, as on the ops ERP.

## 3. VM: retire the ops ERP (final backup, address refused)

```bash
sudo python3 deploy/release/tenant.py --tenant ops retire-export
```
`ops.jakh.net` is refused at the gateway (jakh.net and demo.jakh.net are checked), the
ops ERP and its PDF service stop, a final backup goes to the bucket's `ops/` folder and is
restored as a test (users, companies and attachments must match), and its daily backups
stop. The database container keeps running for step 4.

## 3b. Cloudflare dashboard (owner): the portal's address

In the tunnel `jakh-erp`, add a public hostname `my.jakh.net` pointing to the same service
as `ops.jakh.net` (`http://localhost:8810`), as was done for `ops.jakh.net` on 23 October.
Nothing answers there until step 4.

## 4. VM: ops.jakh.net to the CRM, then the enquiries

```bash
sudo python3 deploy/release/crm_release.py route
```
Joins the gateway to `jakh-crm-net` (`<private-ip>`, live, no restart), adds the reviewed
`gateway/crm.nginx.conf` entry, `nginx -t`, reload, then checks through the gateway:
the CRM page with HSTS and its security policy at `ops.jakh.net`, its API refusing a
request without a session, `/jakh-intake/` and `/healthz` hidden from the public, the
portal's sign-in page at `my.jakh.net` (which refuses the staff API, while `ops.jakh.net`
refuses the portal), the
website's enquiry listener answered by the CRM (`401 crm` from inside the website
container), and jakh.net, demo.jakh.net and the website still answering. Any failure puts
the previous file back.

```bash
sudo python3 deploy/release/crm_release.py import
```
Read-only exports of the website enquiries in the stopped ops ERP (with its statuses,
follow-up dates and notes) and in jakh.net's ERP (anything that arrived during step 3),
imported once each by submission ID; `missing` must be 0. It can be run again safely.
jakh.net's ERP is the public demo, so from it only enquiries received since step 3 began
(and copies of the ops ERP's own) are taken; the receipt counts what was left out.

```bash
sudo python3 deploy/release/crm_release.py backup-install
```
Installs this tool to `/opt/jakh-crm`, the daily `jakh-crm-backup.timer` (03:10 UTC)
and takes the first backup: a consistent SQLite copy checked with `integrity_check`
and record counts, plus a JSON export, uploaded and listed in the bucket. Then it runs
the first restore test, which `jakh-crm-restore-test.timer` repeats every Sunday
(04:20 UTC): the newest copy **from the bucket** is downloaded and opened in a
throwaway container of the live image (no network, the live volume not mounted):
`integrity_check`, foreign keys, every attachment's SHA-256, and the JSON export
restored into an empty CRM with the same record counts; it also fails if the newest
backup is more than 36 hours old. Failures of either email the ERP backups' alert
address. Run it by hand at any time:

```bash
sudo python3 deploy/release/crm_release.py restore-test
```

## 4b. Google Cloud console (owner): uptime checks

Monitoring → Uptime checks → Create, twice, like `jakh-erp-login` for jakh.net. The
CRM's `/healthz` is not reachable from outside, so each check loads a page the CRM
itself serves:

| Name | Protocol, host, path | Response must contain |
|---|---|---|
| `jakh-crm-staff` | HTTPS, `ops.jakh.net`, `/` | `<title>JAKH CRM</title>` |
| `jakh-crm-portal` | HTTPS, `my.jakh.net`, `/portal/` | ` · JAKH</title>` |

Every 5 minutes, from at least three regions. Alert: add both checks to the
"jakh.net is down" policy (or a new policy "JAKH CRM is down" with the same email
channel). Test it once: `sudo docker stop jakh-crm-live` on the VM, wait for the
email (about 10 minutes), then `sudo docker start jakh-crm-live`.

## 4c. Optional: customers reply to support emails by email

Until this is done, support replies ask customers to answer in the portal, and replies
to the email reach the business email address as before.

1. **Cloudflare DNS (owner):** a subdomain only for this, e.g. `reply.jakh.net`, with
   the MX records Brevo's *Inbound parsing* page lists (DNS only, not proxied). Mail for
   `jakh.net` itself is not touched.
2. **VM:** a new random key, stored in the CRM as its SHA-256; it is shown once in the
   owner's own terminal for the next step (never paste it into chat):
   ```bash
   K=$(openssl rand -hex 32); printf %s "$K" | sudo docker exec -i jakh-crm-live node bin/crm.mjs set-inbound-key; echo "$K"; unset K
   ```
3. **Brevo (owner):** an inbound webhook for the domain `reply.jakh.net` to
   `https://ops.jakh.net/jakh-inbound/brevo`, authenticated with the key as a bearer
   token. If the form offers no bearer option, use Basic authentication with any user
   name and the key as the password; the CRM accepts both and refuses anything else (401).
4. **CRM:** Settings → Replies by email → Support address, e.g. `support@reply.jakh.net`.
   Support replies then use it as Reply-To; the ticket number is in their subject.
5. **Check:** reply to a support email from a portal user's mailbox; within a minute the
   reply is on the ticket and Settings → Replies by email lists it. If nothing arrives,
   look at Cloudflare → Security → Events for a blocked POST to `/jakh-inbound/brevo`.

What happens to each message: with a ticket number, from someone at that company → on
the ticket (a closed ticket or an unknown sender → an internal note); without a number,
from a portal user → a new ticket; from another contact → the company's history; from
anyone else → an enquiry. Automatic replies are ignored. Attachments are fetched from
Brevo with the same limits as the portal (3 files, 5 MB, checked types).

## 4c-2. Before the first customer signs in

Settings → Customer portal lists what is still missing: bank details, a phone for urgent
requests, the business address, and which contract an accepted quotation is an order
under (the published agreement or the signed proposal).

Alerts to the owner come from `alerts@` on the domain of `CRM_MAIL_FROM`, apart from the
sender customers' email uses; `CRM_ALERT_FROM` chooses another address. If Brevo refuses
that sender, the alert goes from the usual one. After the release, run Settings →
Automation → Run the daily round now, and check that its email arrives in the inbox.

## 4d. Optional: card payments (Stripe)

Off until both values are set; customers then see **Pay by card** on unpaid invoices in
the portal, next to the bank details. Stripe's fee is not deducted in Billing.

1. **Stripe dashboard (owner):** Developers → Webhooks → add the endpoint
   `https://ops.jakh.net/jakh-payments/stripe` for the events
   `checkout.session.completed` and `checkout.session.async_payment_succeeded`; copy its
   signing secret (`whsec_…`) and a secret or restricted key (`sk_…`/`rk_…`; a restricted
   key needs write access to Checkout Sessions). Start with test-mode values.
2. **VM:** the two values go into hidden prompts and stay root-only on the server:
   ```bash
   sudo python3 deploy/release/crm_release.py stripe
   ```
   ```bash
   sudo python3 deploy/release/crm_release.py update --restart
   ```
   Settings → On this server then says *Connected (Stripe, test mode)*. To turn it off:
   `stripe --remove`, then `update --restart`.
3. **Check (test mode):** issue a small invoice to a test customer, pay it in the portal
   with Stripe's test card; within a minute the invoice is paid, a receipt is in Billing,
   and the owner gets an email. Then repeat steps 1-2 with live values.

## 4e. The team

Settings → Team → **Invite someone** (Admin, Sales, Finance or Support). They get an email
to choose their own password (the link works once, within 3 days). Everyone can read
everything except exports; what each role may change is listed on the card and enforced
by the server. Changing a role or removing access signs that person out at once. Deals
have an owner and tickets an assignee; both are told by email when something is given to
them.

## 4f. Demo accounts for leads (after the ERP release that brings them)

The demo ERP at demo.jakh.net gives leads their own demo account (`jakh_branding`, built by
the ERP side); JAKH CRM asks it through `POST https://demo.jakh.net/jakh/demo-access` with a
key the two share. Once that ERP release is live, one line on the VM sets the same new key on
both sides; the key is piped, never typed or shown:

```bash
K=$(openssl rand -hex 32); printf %s "$K" | sudo python3 deploy/release/tenant.py --tenant demo demo-access-key && printf %s "$K" | sudo docker exec -i jakh-crm-live node bin/crm.mjs set-demo-key; unset K
```

Run it from the release's own checkout (r7: `~/.jakh-releases/maintenance-20261023-r7/source`),
whose `release.py` names the running ERP container. Then check that the two keys match, from
the CRM itself (prints only the answer; `200 {"ok": true, "users": []}` means connected; 401
means the keys differ, 404 that demo accounts are off; before the release the demo ERP answers
400, invalid CSRF token, because it has no such endpoint):

```bash
sudo docker exec jakh-crm-live node --input-type=module -e "import {openDatabase,settings} from '/app/server/db.mjs'; const k=settings(openDatabase(process.env.CRM_DB)).demo_access_key; const r=await fetch('https://demo.jakh.net/jakh/demo-access',{method:'POST',redirect:'error',headers:{Authorization:'Bearer '+k,'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({action:'status',emails:[]})}); console.log('demo-access check:', r.status, await r.text())"
```

Then on a deal: **Demo account → Give demo access** (the lead's email, name, language and
days; 3 by default, at most 14). The password is shown once with a message to pass on; the
lead signs in with their email. Extend, a new password or End access are on the same card;
the daily round reports leads who signed in and accounts that ended.

After the key, the demo ERP's step C, golden copy and nightly reset follow (`docs/DEMO-ACCESS.md`,
"The nightly reset": `demo_reset.py plan`, `golden --confirm demo`, `install`). Step C reads this
CRM's `/var/lib/jakh-crm/import.receipt.json` and `exports/demo-enquiries.private.json` to delete
only the demo database's enquiries the CRM holds: keep both files until it has run. The reset
re-applies the demo-access and usage keys each night, so the CRM's keys keep working.

## 5. The owner checks

1. Sign in at `https://ops.jakh.net` (website enquiry address, the new password).
2. **Enquiries** lists the enquiries moved from the ops ERP.
3. Send one clearly labelled test from `https://jakh.net/en/contact/`. It must appear
   under Enquiries within seconds, and the notification email must arrive. Then mark it
   **Spam**.
4. On a phone: open `https://ops.jakh.net`, sign in, and add it to the home screen.

## 6. VM: remove the ops ERP for good (irreversible, after step 5)

```bash
sudo python3 deploy/release/tenant.py --tenant ops retire-remove --confirm ops
```
Only while its final backup is still in the bucket as recorded; removes the ops ERP's
containers, volumes, networks and configuration and keeps its receipts in
`~/.jakh-tenants/retired/`. **Do not remove the `ops.jakh.net` Cloudflare hostname**
(tenant.py's general note says to; here the CRM uses it).

Run it, and `retire-undo` below, from a checkout that still has `deploy/tenants/ops.json`
(the one used for steps 1–4 is kept in `~/jakh-tools/`, for example
`~/jakh-tools/0d36dd1…/jakherp-r6`). Later checkouts no longer have that record: on
23 October 2026 it was removed, `gateway/nginx.conf` was committed as routed (equal to the
live file, `72cfff7e…`), the r6 base pin now leaves out the CRM's region, and `ops` is
reserved in `deploy/release/tenant_records.py`, so no customer system can take
`ops.jakh.net`. `tenant.py route` for another system works again from those checkouts.

## Undo

- **Before step 6:** `sudo python3 deploy/release/crm_release.py route-rollback`, then
  `sudo python3 deploy/release/tenant.py --tenant ops retire-undo`: the ops ERP serves
  `ops.jakh.net` and the enquiries again. Enquiries received by the CRM meanwhile stay in
  the CRM (Settings → Your data → Enquiries CSV).
- **A CRM update that misbehaves:** use the current source helper, then
  `sudo python3 deploy/release/crm_release.py update-rollback`. It checks the
  previous image's supported schema against the data through a read-only,
  network-isolated probe before removing the live container. If the database is
  newer, image-only rollback is refused; restore its matching pre-upgrade backup
  only in a reviewed recovery window after preserving any later writes.

  The 5 November OPS update applied the previously pending migration 11 → 12
  (nullable subscription AI-state columns). CRM 3.1.0/schema 12 then ran with
  checked SQL/JSON backup and restore evidence (schema 13 since 30 December 2026,
  below). The retained CRM 3.0.0 image
  supports schema 11 and cannot directly use the schema 12 database. Archived
  older release helpers do not contain the new pre-removal guard; do not use
  their image-only rollback for this upgrade.

## Later CRM releases

Ship the new checkout as in step 1, then on the VM
`sudo python3 deploy/release/crm_release.py update`: backup first, the new image on the
same volume, health and gateway checks. Before any live stop, the new image must
start offline against a copy of the checked/off-VM backup. On failure, the previous
container is used only if its schema supports the current data. If schema
compatibility is unknown or the data is newer, current data/new container and
the previous image are preserved for reviewed recovery. Successful updates keep
the prior image stopped as `jakh-crm-previous`.

From 15 November 2026 the whole sequence is one owner-run Cloud Shell helper,
`deploy/release/run_ops_update.sh <full reviewed commit>`: it ships that pushed commit
into a new `~/.jakh-releases/ops-update-<commit>` folder on the VM, then runs `plan`,
`update`, `status`, `backup` and `restore-test`. The exact command for a reviewed
update is given in its handover (first use: `handover/ops-review-2026-11-15/README.md`).

The helper first copies the whole source (about 150 MB) and prints nothing meanwhile; on 30 December
2026 that took about 15 minutes. Keep the window open. If it is lost, look before running anything:
the copy may still be going on (`pgrep -x tar` on the VM), and a second run stops at
`mkdir: ... File exists` without changing anything. Once no copy or update is running and the copied
files are checked against the commit, run the five stages from that folder.

The Documents page, live since 30 December 2026, raised the schema from 12 to 13. The image before it
(`jakh-crm:dde58d4b71ba`, kept stopped as `jakh-crm-previous`) supports schema 12 only, so
`update-rollback` refuses: see `handover/ops-documents-2026-12-30/README.md`.

## Restoring a backup

The newest copies are in `/var/backups/jakh/crm/<stamp>/` and in the bucket
(`<bucket>/crm/daily/<stamp>/`). To put one back (it replaces everything entered since):

```bash
sudo docker stop jakh-crm-live
```
```bash
S=<stamp>; sudo docker run --rm --user 1000 -v jakh-crm-data:/data -v /var/backups/jakh/crm/$S:/restore:ro node:24.22.0-bookworm-slim sh -c "cp /data/crm.sqlite /data/crm.sqlite.before-restore && cp /restore/crm-*.sqlite /data/crm.sqlite && rm -f /data/crm.sqlite-wal /data/crm.sqlite-shm"
```
```bash
sudo docker start jakh-crm-live && sudo python3 deploy/release/crm_release.py status
```

## Not covered

No load test or independent security review. Monitoring is the two uptime checks of
step 4b and the backup and restore-test alerts, once the owner has set them up.
Two-step sign-in (authenticator app codes and recovery codes) is available under
Settings → Two-step sign-in and is off until each person turns it on; if a phone is
lost and the recovery codes too, the owner turns it off on the VM:
`sudo docker exec jakh-crm-live node bin/crm.mjs reset-2fa --email …` (this also signs
that person out everywhere). More accounts are invited from Settings → Team (4e); `add-user` on the VM adds an admin.
