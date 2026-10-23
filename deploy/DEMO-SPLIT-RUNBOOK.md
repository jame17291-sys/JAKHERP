# Demo split runbook (customer set-up plan, step 3)

> Done on 23 October 2026 (see `CURRENT-RELEASE.md`). The owner then decided that
> `ops.jakh.net` shows JAKH CRM instead of this ERP system: `deploy/CRM-RUNBOOK.md`
> retires `ops` and moves its enquiries into the CRM. Kept as the record of what ran.

Goal: JAKH's own business system (working name `ops`, address `ops.jakh.net`)
created with `deploy/release/tenant.py` on the jakh.net VM, and the real website
enquiries moved into it, so the demo database can be reset without losing leads.
jakh.net, its demo and the website keep running throughout; nothing here stops them.

Prepared and run 23 October 2026; the result is in `deploy/CURRENT-RELEASE.md` ("Demo split done").

## The owner's answers (23 October 2026)

1. **Address:** `ops.jakh.net`.
2. **Owner login:** the address the website's Contact form delivers to, kept private: the
   record says `"owner_login": "website:enquiry-recipient"` and `tenant.py` reads the
   address on the VM from the website container's private configuration
   (`ENQUIRY_RECIPIENT`). It is never in Git, chat, receipts or output; the initial
   password stays on the VM.
3. **Legal entity name:** JAKH Enterprises.
4. **Country and currency:** UAE / AED with the UAE chart of accounts.

The record was `deploy/tenants/ops.json` (names and ranges checked against the host on
23 October; removed later that day, when JAKH CRM replaced the ops ERP: `deploy/CRM-RUNBOOK.md`). `gateway/nginx.conf` is regenerated from it (`python3
deploy/release/gateway_config.py --host-of demo --write`): its generated part holds the
`ops` server block and, because the record has `"website_enquiries": true`, a copy of the
gateway's internal enquiry listener (port 8081, the website container's address only)
that sends the website's enquiries to `ops`. jakh.net's own part of the file is not edited.

## 1. Cloud Shell: ship the reviewed checkout (no release folder needed)

```bash
git -C ~/jakherp-r6 fetch -q && git -C ~/jakherp-r6 checkout -q <commit> && git -C ~/jakherp-r6 log --oneline -1 && tar -C ~/jakherp-r6/.. -czf ~/jakh-ops.tar.gz jakherp-r6
```
```bash
gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'T=~/jakh-tools/<commit>; test ! -e $T && mkdir -p $T && tar -C $T -xzf - && git -C $T/jakherp-r6 rev-parse HEAD' < ~/jakh-ops.tar.gz
```
It must print the full `<commit>` hash. Then connect to the VM and `cd ~/jakh-tools/<commit>/jakherp-r6`.

## 2. VM: create, initialise and start `ops` (jakh.net unaffected)

Each line stops by itself on any problem; paste the output of each.

```bash
sudo python3 deploy/release/tenant.py --tenant ops plan
sudo python3 deploy/release/tenant.py --tenant ops create
sudo python3 deploy/release/tenant.py --tenant ops init
sudo python3 deploy/release/tenant.py --tenant ops facts
sudo python3 deploy/release/tenant.py --tenant ops serve
```

`plan` checks the host runs r6 with this checkout's launcher, every name and range is
free, and there is room (about 1–1.5 GB of the 6.9 GB available is needed). `init`
takes a few minutes (it installs the full add-on set and the UAE chart).

`init`'s database steps were rehearsed on 23 October on a new synthetic database
(`scripts/native_staging.py`, the upstream engine source, so the owner script imported
`odoo` instead of `jakh_erp`): base with English and Arabic, company JAKH Enterprises /
AE / AED, the release's required modules plus `l10n_ae`, then the owner. Result: Arabic
and English active with English the default, chart of accounts `ae`, the owner a
Platform Owner, invitation-only sign-up, every module installed, and every JAKH menu
named in Arabic except the brand name "JAKH ERP". It did not run the r6 image or Docker. `serve` ends
with a login check inside the container and a restart check.

## 3. VM: move the enquiries (website keeps working)

```bash
sudo python3 deploy/release/move_enquiries.py --from demo --to ops key
sudo python3 deploy/release/tenant.py --tenant ops route
sudo python3 deploy/release/move_enquiries.py --from demo --to ops export
sudo python3 deploy/release/move_enquiries.py --from demo --to ops import
sudo python3 deploy/release/move_enquiries.py --from demo --to ops verify
```

`route` installs the reviewed gateway file: `ops.jakh.net` gets its server block and the
website's enquiry listener now delivers to `ops`. It checks `ops` and jakh.net through
the gateway, and from inside the website container that the listener reaches an ERP that
refuses a request without the intake key (401), and puts the previous file back on any
failure. After `route`, new
enquiries land in `ops`; `export` then takes everything the demo database holds, and
`import` skips anything already moved. The demo database keeps its copy.

## 4. Backups for `ops`

```bash
sudo python3 deploy/offsite/jakh_backup.py --tenant ops install --bucket gs://jakh-erp-backups-312916931539
sudo systemctl start jakh-backup@ops.service && sudo python3 /opt/jakh-backup/jakh_backup.py --tenant ops status
sudo python3 /opt/jakh-backup/jakh_backup.py --tenant ops verify
```

Backups go to `gs://jakh-erp-backups-312916931539/ops/daily/…` (same bucket and
35-day lifecycle as jakh.net's), alerts by email through Brevo.

## 5. Owner: Cloudflare and first sign-in

1. Cloudflare: add the public hostname `ops.jakh.net` exactly like `jakh.net`'s entry
   (same tunnel or proxied record, same origin service). The gateway already knows it.
2. Read the initial owner password privately on the VM (never in chat):
   `sudo cat ~/.jakh-tenants/ops/secrets/owner`. Sign in at `https://ops.jakh.net` with the
   address the website's Contact form delivers to, then change the password straight away
   (Preferences → Account Security).
3. Settings → Technical → Outgoing Mail Servers: add Brevo as on jakh.net (API key),
   so enquiry notifications and password resets are emailed from `ops`.
4. Check `https://ops.jakh.net/enquiries` lists every enquiry. Then send one test
   enquiry through the website's contact form: it must appear in `ops`.

The agent then checks from outside: login 200, HSTS, Secure SameSite cookie,
`/web/database/manager` 404, websocket 101 through Cloudflare, and that jakh.net is
unchanged; and records the result in `deploy/CURRENT-RELEASE.md`.

## Rollback

- Before `route`: `ops` is separate; stop it with `sudo docker stop jakh-ops-live
  jakh-pdf-ops` (its data stays). jakh.net never noticed.
- After `route`: `sudo python3 deploy/release/tenant.py --tenant ops route-rollback`
  puts the previous gateway file back (enquiries go to the demo database again;
  anything received meanwhile is in `ops` and can be exported the same way back).
- Nothing in this runbook deletes data. Retiring `ops` later uses `tenant.py`
  `retire-export` / `retire-remove`; it also gives the enquiry listener back to jakh.net's
  ERP (the demo database).

## After the split

- The demo database no longer receives enquiries; resetting it (`restore-demo-base`)
  stops being a risk to real leads.
- `demo.jakh.net` as the demo's own address: step 6 below. Moving jakh.net's own sign-in
  link and ERP pages (so jakh.net is only the website) is a later change with the website.

## 6. `demo.jakh.net` for the demo ERP (additive; jakh.net unchanged)

The demo record lists `"aliases": ["demo.jakh.net"]`; the gateway file's generated part
serves it with the same hardening as `ops.jakh.net`, to the same demo ERP that jakh.net
serves. jakh.net's own part of the file does not change. Ship the reviewed checkout as in
step 1, then on the VM:

```bash
sudo python3 deploy/release/tenant.py --tenant demo route
```

It installs the reviewed file only if the live one is exactly the reviewed file without
`demo.jakh.net`, checks `demo.jakh.net` through the gateway (login, Secure SameSite cookie,
HSTS, database manager hidden, websocket) and that jakh.net and `ops.jakh.net` still
answer, and puts the previous file back on any failure. Then Cloudflare: route
`demo.jakh.net` → `http://localhost:8810` on the `jakh-erp` tunnel, like jakh.net's.
Undo: `tenant.py --tenant demo route-rollback` (removes only the alias) and the Cloudflare
route.
