# Demo split runbook (customer set-up plan, step 3)

Goal: JAKH's own business system (working name `ops`, address `ops.jakh.net`)
created with `deploy/release/tenant.py` on the jakh.net VM, and the real website
enquiries moved into it, so the demo database can be reset without losing leads.
jakh.net, its demo and the website keep running throughout; nothing here stops them.

Prepared 23 October 2026. Not run yet.

## Before you start: four answers from the owner

1. **Address** for JAKH's own system: `ops.jakh.net` (owner, 23 October).
2. **Owner email** for it (its owner login; the initial password stays on the VM): *open*.
3. **Legal entity name** as it should appear on documents: *open*.
4. **Country and currency**: UAE / AED with the UAE chart of accounts (owner, 23 October).

With these, the agent commits `deploy/tenants/ops.json` and regenerates
`gateway/nginx.conf` (`python3 deploy/release/gateway_config.py --host-of demo
--write`), runs the tests and pushes. The generated part of the file holds the `ops`
server block and, because the record has `"website_enquiries": true`, a copy of the
gateway's internal enquiry listener (port 8081, the website container's address only)
that sends the website's enquiries to `ops`; jakh.net's own part of the file is not
edited. The draft record (names and ranges checked against the host on 23 October):

```json
{
 "schema": 1, "name": "ops", "adopted": false,
 "host": "instance-20261015-185136 (project-ac4b53c4-ae4e-44ca-a52, us-central1-a)",
 "purpose": "JAKH's own business system: website enquiries, prospects and proposals.",
 "hostname": "ops.jakh.net", "database": "jakh_ops", "owner_login": "<owner email>",
 "db_role": "jakh_ops_app", "company_name": "<legal entity name>", "country": "AE", "currency": "AED",
 "localization": "l10n_ae", "support_login": null,
 "db_container": "jakh-ops-db", "db_network": "jakh-ops-db-net", "db_subnet": "10.74.0.64/28", "db_ip": "10.74.0.66",
 "pg_volume": "jakh-ops-pg", "data_volume": "jakh-ops-data", "app_network": "deploy_private", "app_alias": "app-ops",
 "gateway_container": "jakh-public-gateway-1", "website_container": "jakh-public-website-1", "website_enquiries": true,
 "serving_config_folder": "jakh-ops-serving", "pdf_network": "jakh-ops-pdf-net", "pdf_subnet": "10.77.0.0/24",
 "rehearsal": {"subnet": "10.75.0.0/24", "db_ip": "10.75.0.66", "port_subnet": "10.76.0.0/24", "pdf_subnet": "10.78.0.0/24"}
}
```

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
takes a few minutes (it installs the full add-on set and the UAE chart). `serve` ends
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
   `sudo cat ~/.jakh-tenants/ops/secrets/owner`. Sign in at `https://ops.jakh.net`, then
   change the password straight away (Preferences → Account Security).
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
- `demo.jakh.net` as the demo's own address, and the jakh.net sign-in link moving to
  `ops.jakh.net` for the owner, are a later, small gateway change.
