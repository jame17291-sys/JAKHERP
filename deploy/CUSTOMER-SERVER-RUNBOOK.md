# Customer server runbook (customer set-up plan, step 4: customer zero)

Goal: a fictional customer, `zero` at `zero.jakh.net`, on its own server in a new
Google Cloud project, set up with the reviewed tools exactly as a paying customer
would be, so that every step has been run once before a real customer depends on it.
Nothing here reads or changes jakh.net.

Prepared 23 October 2026. Not run yet. Tools: `deploy/release/host.py` (the server),
`deploy/release/tenant.py` (the system), `deploy/offsite/jakh_backup.py` (backups).

**Status 19 December 2026.** Owner decision: customers run a clean image built from `main`
with `deploy/Dockerfile`, never the demo's image. The tools now take one: step 1 builds it
(`deploy/release/customer_image.py`), `host.py ship-import` and `tenant.py` use its reviewed
launcher (`deploy/release/customer_launcher.py`, release `jakh-customer-20261219-c1`). Tested
with Docker simulated only; no real image has been built with the tool and nothing has run on
a server. Start once the owner decisions below are made; see
`handover/customer-zero-readiness-2026-12-19/README.md`.

## Hosting model (owner decision, 17 December 2026)

Every customer server, customer zero included, follows the JAKH-run model (route A of
the client onboarding guide). It replaces the October model in which the customer owned
the Google Cloud project and granted JAKH admin access.

- **The customer pays Google directly.** The customer opens a Google Cloud billing
  account in its own company name and grants JAKH's operations account one role on it,
  Billing Account User. That role only lets JAKH link a project to the account; it gives
  no view of payment details or cost reports.
- **JAKH owns and runs the project and server.** JAKH creates the customer's project in
  the JAKH Enterprises Google Cloud organization and links it to the customer's billing
  account. JAKH alone administers the project, server, disk, image and backup bucket.
- **The customer gets no project role and no server login.** Billing roles do not reach
  project resources (Google: billing accounts are not IAM parents of projects), so the
  customer sees the project's charges in its own billing reports but cannot reach the
  server, disk, image or bucket. The JAKH modules therefore never sit where the customer
  can copy them.
- **The customer owns its data.** It reaches the customer through the ERP itself
  (exports and reports), any backup copy the agreement promises, and the full final
  backup at exit, delivered to storage the customer owns (section 8 and "Rollback").
- **Before the first real customer:** the JAKH Enterprises organization and a dedicated
  operations account with two-step sign-in must exist; the 13 JAKH modules need the
  proprietary licence the owner's lawyer is drafting; and the agreement must say what
  the final export contains. None of this is done by the steps below.

## Decisions for customer zero (owner may change them)

| Item | Proposal |
|---|---|
| Release | `jakh-customer-20261219-c1`: a clean image built with `customer_image.py` from a commit of `main` the owner accepts for customers |
| Project | new project `jakh-customer-zero` in JAKH's organization, linked to a billing account that stands in for the customer's (a real customer: JAKH's project, their billing account) |
| Region | `<zone>`, like jakh.net (a real customer: the region agreed with them) |
| Server | 4 vCPU / 16 GB (`e2-standard-4`), the starting size for up to 100 users; Ubuntu 24.04 LTS, 100 GB balanced disk, Shielded VM |
| Identity | a dedicated service account `jakh-vm` with only log/metric writing and the backup bucket roles |
| Public access | Cloudflare Tunnel from the server (no inbound web port), `zero.jakh.net` |
| Data | fictional company "Customer Zero Contracting LLC (test)", UAE / AED, owner login a mailbox the owner controls |

Draft record `deploy/tenants/zero.json` (validated against the record rules; the
gateway network `<private-subnet>` on a customer server is fixed by `host.py`):

```json
{
 "schema": 1, "name": "zero", "adopted": false,
 "host": "jakh-zero-vm (project jakh-customer-zero, <zone>)",
 "purpose": "Customer zero: a fictional customer that rehearses the whole customer life cycle.",
 "hostname": "zero.jakh.net", "database": "jakh_zero", "owner_login": "<owner test mailbox>",
 "db_role": "jakh_zero_app", "company_name": "Customer Zero Contracting LLC (test)", "country": "AE", "currency": "AED",
 "localization": "l10n_ae", "support_login": null,
 "db_container": "jakh-zero-db", "db_network": "jakh-zero-db-net", "db_subnet": "<private-subnet>", "db_ip": "<private-ip>",
 "pg_volume": "jakh-zero-pg", "data_volume": "jakh-zero-data", "app_network": "jakh-private", "app_alias": "app-zero",
 "gateway_container": "jakh-gateway", "website_container": null, "website_enquiries": false,
 "serving_config_folder": "jakh-zero-serving", "pdf_network": "jakh-zero-pdf-net", "pdf_subnet": "<private-subnet>",
 "rehearsal": {"subnet": "<private-subnet>", "db_ip": "<private-ip>", "port_subnet": "<private-subnet>", "pdf_subnet": "<private-subnet>"}
}
```

With the owner's answers the agent commits the record, runs the tests and pushes;
the steps below use that commit as `<commit>`.

Meeting recording (`jakh_meeting`) stays off on a customer system until its owner steps in
`docs/MEETING-RECORDING.md` are done for that customer: an SFU of its own, the SFU key as a
mounted file, the internal upload listener, and two recording administrators approving the
notice. None of this is part of the steps below.

## 1. Cloud Shell: build the customer image from main

From a clean clone at the commit accepted for customers (the repository is public, so no
credentials are needed to clone it):

```bash
git clone https://github.com/jame17291-sys/JAKHERP.git ~/jakh-customer-src
cd ~/jakh-customer-src && git checkout <commit>
docker system df
python3 deploy/release/customer_image.py build
```

`build` refuses unless the checkout is clean and its addons are exactly the release's
(`customer_launcher.py`, the release identity block). It builds the tracked source at that
commit with `deploy/Dockerfile` for linux/amd64, then runs the checks CI's
customer-onboarding job runs and, inside the image as UID 101 with no network, reads what the
launcher will check (a clean runtime manifest without overlays, the start script, the
`jakh_erp`/`odoo` alias, the addon paths). It writes `~/jakh-ship/customer-20261219-c1.json`
(the image identity and image-level facts; nothing secret) and prints the image ID, its size
and the file's SHA-256. The build needs Docker space: `docker system df` shows it; free old
build cache first if Cloud Shell is short (`--workdir` puts the unpacked source elsewhere). If
the build succeeded but a later check stopped, fix the cause and rerun the checks only with
`customer_image.py ship --image <image ID>`. Nothing is pushed to a registry.

## 2. Customer's billing account, then the project, identity, bucket and server

### 2a. The customer: billing account and one permission

The customer follows JAKH's one-page guide "Open your Google Cloud billing account for
JAKH ERP": it opens a billing account in its company name (account type Business), grants
JAKH's operations account the **Billing Account User** role and nothing more, sets its
own budget alert, and sends JAKH the billing account name and ID. JAKH never creates,
holds or pays from the customer's billing account.

For customer zero a billing account of the owner's stands in for the customer's. If
JAKH's operations account is not already an administrator of it, grant it Billing
Account User exactly as a customer would, so the rehearsal covers that step.

### 2b. Owner, Cloud Shell, signed in as JAKH's operations account

```bash
P=jakh-customer-zero; Z=<zone>; SA=jakh-vm@$P.iam.gserviceaccount.com; B=gs://jakh-zero-backups-$P
ORG=<JAKH Enterprises organization id>; BILLING=<customer billing account id>
gcloud projects create $P --name "JAKH customer zero" --organization $ORG
gcloud billing projects link $P --billing-account $BILLING
gcloud billing projects describe $P
gcloud services enable compute.googleapis.com monitoring.googleapis.com --project $P
gcloud iam service-accounts create jakh-vm --project $P --display-name "JAKH ERP server"
gcloud projects add-iam-policy-binding $P --member serviceAccount:$SA --role roles/logging.logWriter --condition None
gcloud projects add-iam-policy-binding $P --member serviceAccount:$SA --role roles/monitoring.metricWriter --condition None
gcloud storage buckets create $B --project $P --location us-east1 --uniform-bucket-level-access --public-access-prevention
printf '{"rule":[{"action":{"type":"Delete"},"condition":{"age":35}}]}\n' > ~/zero-lifecycle.json
gcloud storage buckets update $B --lifecycle-file ~/zero-lifecycle.json
gcloud storage buckets add-iam-policy-binding $B --member serviceAccount:$SA --role roles/storage.objectCreator
gcloud storage buckets add-iam-policy-binding $B --member serviceAccount:$SA --role roles/storage.objectViewer
gcloud compute instances create jakh-zero-vm --project $P --zone $Z --machine-type e2-standard-4 \
  --image-family ubuntu-2404-lts-amd64 --image-project ubuntu-os-cloud --boot-disk-size 100GB --boot-disk-type pd-balanced \
  --shielded-secure-boot --shielded-vtpm --shielded-integrity-monitoring \
  --service-account $SA --scopes cloud-platform
gcloud projects get-iam-policy $P --format "table(bindings.role,bindings.members)"
```

`billing projects describe` must show `billingEnabled: True` and the customer's billing
account. Linking needs Billing Account User on that account plus Project Owner (or
Project Billing Manager) on the project, which the operations account has as the
project's creator. The last command is the access check: only JAKH accounts and
JAKH's service accounts may appear; no customer account is ever added to the project.

Until the JAKH Enterprises organization exists, customer zero may be created without
`--organization` under the operations account; a real customer's project is not.

The bucket matches jakh.net's (other region than the server, uniform access, public
access prevented, 35-day lifecycle, create and view but no delete for the server).
The machine type and disk are the starting size for up to 100 users, larger than
jakh.net's own server; a larger team starts bigger. The website's Pricing page
(`hostingRequirements()` in `website/src/commercial-experience.jsx`) states the same
size: change both together.
No firewall rule for web traffic is added: the tunnel connects outwards.

Costs: the customer sees this project's charges in its own billing reports and sets the
budget alert on its billing account (Billing Account User cannot create budgets). JAKH
sees the project's own costs as its owner. A project-scoped budget on JAKH's side needs
the Project Billing Costs Manager role; try it during customer zero and record whether
it works.

## 3. Owner, on the new server: Docker and the tunnel

1. Docker, the same way as on jakh.net (the survey shows the package, version and
   storage driver; image identities are compared exactly, so they must match). With
   Ubuntu's own package: `sudo apt-get update && sudo apt-get install -y docker.io`. If
   jakh.net uses Docker's `docker-ce`, follow Docker's Ubuntu instructions instead.
2. Cloudflare dashboard → Zero Trust → Networks → Tunnels → create a tunnel
   `jakh-zero` (cloudflared), run the Ubuntu install command it shows **on the VM
   only** (it carries the tunnel token: never in chat or a file in Git), and add the
   public hostname `zero.jakh.net` → `HTTP` → `127.0.0.1:8911`. Until step 6 the gateway
   refuses the address, so Cloudflare shows an error page; that is expected.

## 4. Cloud Shell: stream the customer image and its shipment to the new server

From the Cloud Shell session of step 1, with `$Z` the zone of step 2b:

```bash
DST="gcloud compute ssh jakh-zero-vm --zone $Z --project jakh-customer-zero"
SHIP=~/jakh-ship/customer-20261219-c1.json && sha256sum $SHIP
IMAGE=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['image_id'])" $SHIP)
docker save $IMAGE | gzip -1 | $DST --command 'gunzip | sudo docker load'
$DST --command 'mkdir -p ~/jakh-ship && cat > ~/jakh-ship/customer-20261219-c1.json && sha256sum ~/jakh-ship/customer-20261219-c1.json' < $SHIP
```

The image streams from Cloud Shell's Docker to the server's without being stored. Both
`sha256sum` lines must match. Ship the same commit's checkout to the new server as in
`deploy/DEMO-SPLIT-RUNBOOK.md` step 1 (with `$DST`): the server's tools must be the ones the
image was built with. Then connect and `cd ~/jakh-tools/<commit>/jakherp-r6`.

## 5. New server: prepare it

```bash
sudo python3 deploy/release/host.py survey
sudo python3 deploy/release/host.py --host-of zero ship-import
sudo python3 deploy/release/host.py --host-of zero pdf-sandbox
sudo python3 deploy/release/host.py --host-of zero gateway
```

`ship-import` refuses unless the shipment is this checkout's customer release and the
streamed image is exactly the shipped one, pulls the reviewed gateway image (nginx) and the
pinned PostgreSQL image by digest and checks them, and writes the release's image-level facts. `pdf-sandbox` installs the reviewed
`jakh-pdf` AppArmor profile (Ubuntu 24.04 restricts user namespaces). `gateway` creates
the gateway network and starts the hardened gateway on `127.0.0.1:8911`.

## 6. New server: the customer system

```bash
sudo python3 deploy/release/tenant.py --tenant zero plan
sudo python3 deploy/release/tenant.py --tenant zero create
sudo python3 deploy/release/tenant.py --tenant zero init
sudo python3 deploy/release/tenant.py --tenant zero facts
sudo python3 deploy/release/tenant.py --tenant zero serve
sudo python3 deploy/release/tenant.py --tenant zero route
```

`route` installs the customer base plus `zero`'s generated entry and checks it through
the gateway. From here `https://zero.jakh.net` shows the JAKH login.

### ERP and database settings follow the server's size

`plan` names the size it recognises, `create` starts PostgreSQL with that size's settings and
checks that it runs with them, and `serve` starts the ERP with that size's workers
(`deploy/release/server_size.py`):

| Server | ERP workers | PostgreSQL memory (`shared_buffers`) | Database connections allowed |
|---|---|---|---|
| 2 vCPU / 8 GB (`e2-standard-2`) | 4 | 1 GB | 150 |
| 4 vCPU / 16 GB (`e2-standard-4`) | 8 | 4 GB | 200 |

A larger server gets the largest row until a row for it is measured; a server smaller than the
first row is refused. A release keeps the workers the system runs with. A system that shares its
server with another one, such as those on jakh.net's own server, keeps 3 workers and
PostgreSQL's defaults.

Measured on 30 December 2026 with invented data (200,000 tasks, 40,000 purchase orders) by
`.github/workflows/server-size.yml`, which sets a synthetic customer up with these same tools on a
disposable GitHub machine (4 vCPU / 16 GB, with the containers held to 2 CPUs and 7 GB for the
smaller size). Everyone opened or saved something every 10 seconds on average; the middle columns
are their response times (median, and what the slowest 5% take at least) while a few others
exported 3,000 tasks again and again. The last column is 32 clients that never pause, no exports:

| Server and settings | Users, exporting | Median | Slowest 5% | Most actions per second |
|---|---|---|---|---|
| 2 vCPU, 3 workers, PostgreSQL defaults | 50, 3 | 408 ms | 929 ms | 26 |
| 2 vCPU, 4 workers, its row | 50, 3 | 124 ms | 651 ms | 27 |
| 4 vCPU, 3 workers, PostgreSQL defaults | 100, 5 | 530 ms | 1,022 ms | 49 |
| 4 vCPU, 8 workers, its row | 100, 5 | 89 ms | 392 ms | 52 |

Without exports all settings answer alike (median about 40 ms): extra workers keep the ERP quick
while others run something long, they do not raise the total. The ERP, PostgreSQL and the PDF
service together used at most 2.4 GB, and the ERP at most 73 database connections. Not
measured: Google's own processors and disk, a database larger than memory, real customer data.
Start the workflow again (Actions, "Server size measurement") before changing or adding a row.

Changing an existing server's machine type does not change these settings: they are chosen once,
at `create`. There is no stage yet that applies a new size to a running system.

## 7. Backups, monitoring, mail

```bash
sudo install -m 0400 /dev/null /root/brevo.key && sudo nano /root/brevo.key
sudo python3 deploy/offsite/jakh_backup.py --tenant zero install --bucket gs://jakh-zero-backups-jakh-customer-zero --alert-key-file /root/brevo.key && sudo rm /root/brevo.key
sudo systemctl start jakh-backup@zero.service && sudo python3 /opt/jakh-backup/jakh_backup.py --tenant zero status
sudo python3 /opt/jakh-backup/jakh_backup.py --tenant zero verify
```

The Brevo key is typed into the file on the server by the owner (never in chat).
Monitoring → Uptime checks → create: HTTPS, host `zero.jakh.net`, path `/web/login`,
every 5 minutes, response must contain `jakh-login-shell`; alert by email to the owner
(as `jakh-erp-login` for jakh.net). Mail: Settings → Technical → Outgoing Mail Servers
(Brevo), then one password-reset email as the test.

## 8. Life cycle checks (record each result in `deploy/CURRENT-RELEASE.md`)

- [ ] Owner signs in with the initial password (`sudo cat ~/.jakh-tenants/zero/secrets/owner`
      on the server, privately), changes it; invites two users by email with designation presets.
- [ ] Implementation workbook: export, fill with fictional data, preview, import.
- [ ] A governed PDF prints (English and Arabic).
- [ ] From outside: login 200, HSTS, Secure SameSite cookie, `/web/database/manager` 404,
      websocket 101 through Cloudflare.
- [ ] Server reboot (`sudo reboot`): database, PDF service, ERP, gateway and tunnel come back
      by themselves; sign-in works.
- [ ] Backup restore test passed; the uptime alert fires when the ERP is stopped for 10
      minutes (`sudo docker stop jakh-zero-live`, then start it again).
- [ ] A release with rollback, once jakh.net runs its next release (r7): ship it as in
      steps 1 and 4 (that release's shipment and image), `host.py --host-of zero
      ship-import`, then `tenant.py --tenant zero release-plan`, `release-rehearse`,
      `release-cutover`; sign in and print a PDF; then `release-rollback` on purpose (zero
      holds no real users) and check r6 answers again; then rehearse and cut over once more.
- [ ] Retire, last: `tenant.py --tenant zero retire-export` (zero.jakh.net is refused,
      the ERP stops, the final backup is in `gs://jakh-zero-backups-jakh-customer-zero/zero/daily/`
      and restored as a test); `retire-undo` and check sign-in works again;
      `retire-export` again, then hand the final backup over as for a real customer: the
      customer has no access to JAKH's bucket, so copy it (`gcloud storage cp -r <folder>
      <destination>`) to a bucket or drive the customer owns and has given JAKH write access
      to, and have the customer confirm it opens. Then `retire-remove --confirm zero`, remove
      the Cloudflare hostname, unlink the project from the billing account
      (`gcloud billing projects unlink jakh-customer-zero`) and delete the project (the
      owner's decision); the agent removes `deploy/tenants/zero.json`.

## Rollback

Nothing here touches jakh.net. The whole
customer-zero server can be removed by deleting its project once its results are
recorded; that deletion is the owner's decision. For a real customer the project is
JAKH's: JAKH unlinks and deletes it only after the customer has confirmed in writing
that it received its final backup, and the customer's billing account stays the
customer's.
