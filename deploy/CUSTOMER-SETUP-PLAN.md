# Customer set-up plan

Agreed 23 October 2026. The owner asked for a reviewed, rehearsed way to give a
customer their own database, files, backups and address, and to move the demo off
the live database, and delegated the decisions below ("best practices").

## Decisions

1. **One deployment per customer.** Each paying customer gets their own Google
   Cloud project and one VM in the region agreed with them. *Amended 17 December
   2026 (owner decision):* the project is JAKH's, created in the JAKH Enterprises
   organization and linked to a billing account the customer opens and pays Google
   from; the customer grants JAKH only Billing Account User on it and gets no
   project role or server login, and owns its data (see "Hosting model" in
   `deploy/CUSTOMER-SERVER-RUNBOOK.md`). The October text said the project was the
   customer's with JAKH granted admin access. The VM runs the same hardened stack
   as jakh.net: PostgreSQL, the ERP with workers, the sandboxed PDF service, the gateway behind
   Cloudflare, off-VM backups to a bucket in that project with a monthly restore
   test, and an uptime check. This matches the website ("Google Cloud hosting is
   sized per project and paid directly to Google"; location, backups and residency
   "agreed for each customer deployment"), isolates data and outages, and makes the
   hosting cost the customer's own while the code stays on servers only JAKH can reach. Trade-off: releases repeat per VM (automate
   later).
2. **Address:** `<customer>.jakh.net` by default; a customer's own domain later.
3. **Support access:** each customer system has its own owner (invited by email)
   and a separate, audited JAKH support user that the customer can deactivate. No
   shared passwords; never in chat or source.
4. **Demo split:** the current jakh.net database becomes the demo at
   `demo.jakh.net` (fictional data, resettable, "View as"); JAKH's own business
   (website enquiries first) moves to a fresh internal system created with the new
   tooling. Until then, do not reset the demo database: it still holds the real
   enquiries.

Decided per customer, outside the code: hosting region (check what Google Cloud
offers for each customer's requirements) and the legal terms / data-processing
agreement.

## Starting point (23 October 2026)

- jakh.net runs one stack and one database (`jakh_prod`) with the fictional "My
  Company" scenario, the "JAKH Demo Contracting LLC" demo and the real website
  enquiries.
- The release tool, backups, the launcher guard and the gateway were written for
  that one stack: names were literal, the guard expected the login `admin`, and
  the gateway answers only `jakh.net`.
- `deploy/compose.yaml` (one Compose project per customer, empty-database `init`
  with an owner email) exists but was never accepted on a host.
- The jakh.net VM: 2 vCPU, 8 GB, about 12 GB free disk.

## Steps

| Step | Work | Owner involvement |
|---|---|---|
| 1 | **Customer records** (`deploy/tenants/<name>.json`): every name of a customer system in one reviewed file. The release tool requires `--tenant` and reads the record; the launcher takes the owner login from its facts. jakh.net becomes the record `demo` with its current names (nothing live renamed). | Next ERP release only |
| 2 | **Set-up tool** `tenant.py` (staged, receipts): `plan`, `create`, `init` (empty database only, owner email), `serve`, `route`, `backup`, `monitor`, `retire`. Gateway entries per address; backups per tenant; release identities per tenant from receipts instead of code. | No |
| 3 | **Demo split**: `demo.jakh.net` for the current database; JAKH's own system created with the tool; website enquiries moved there. | Cloud Shell, Cloudflare |
| 4 | **Customer zero**: a fictional customer in a fresh Google Cloud project through the whole life cycle (set up, owner invitation, workbook import, users per designation, backup and restore test, a release with rollback, restart check, uptime alert, retire). | Yes |
| 5 | **First-customer runbook** and go/no-go checklist (onboarding, training, go-live, offboarding and export). | Review |

## Progress

- **Step 1 (23 October 2026, in source, ships with the next ERP release):** records
  in `deploy/tenants/` (`demo.json` = today's jakh.net names), validator
  `deploy/release/tenant_records.py`, `release.py --tenant` required, owner login in
  the launcher facts.
- **Step 2a (23 October 2026, in source, not run on a server yet):**
  `deploy/release/tenant.py` with `plan`, `create`, `init`, `facts`, `serve` and
  `status` (see its header). Records gained the database range/address/volume,
  database role, legal entity name, country, currency, localisation, support login
  and `adopted` (jakh.net = `demo` is adopted: never created or changed by the
  tool). `init` installs the base system, sets the company's country and currency,
  then installs the release's required modules and the localisation (so the chart
  follows the country), sets the owner (email login, Platform Owner, initial
  password in the system's secrets folder, never printed), the JAKH support user
  (no password) and invitation-only sign-up, and writes the enrolment marker. A
  new system runs a launcher that takes the owner login (see step 2b).
  Tested with Docker simulated; the first real run is step 4's rehearsal.
- **Step 2b (23 October 2026, in source, not run yet):** gateway entries per
  address (`deploy/release/gateway_config.py`, `tenant.py route`/`route-rollback`),
  backups per system (`jakh_backup.py --tenant`), and a new system now runs this
  checkout's reviewed launcher, which must belong to the release the host runs, so
  JAKH's own system can be created on the current r6 server without an ERP release.
  Customer servers: see step 4 tooling below.
- **Customer image from main (19 December 2026, in source, not run yet):** owner decision:
  customers run a clean image built from `main` with `deploy/Dockerfile`, never the demo's.
  `deploy/release/customer_image.py build` (Cloud Shell) builds and checks it and writes its
  shipment; `deploy/release/customer_launcher.py` is its reviewed launcher (release
  `jakh-customer-20261219-c1`), used by `host.py ship-import` and `tenant.py`; `host.py
  ship-export` is removed. See `handover/customer-zero-readiness-2026-12-19/README.md`.
- **Step 4 tooling (23 October 2026, in source, not run yet):**
  `deploy/release/host.py` prepares a customer's own server: `survey` (read-only, any
  server), the customer image streamed from Cloud Shell, `ship-import` (the image is the
  shipped customer release; gateway and PostgreSQL images pulled by digest), `pdf-sandbox` and
  `gateway` (fixed network `<private-subnet>`, hardened gateway on `127.0.0.1:8911`, base
  `gateway/customer-host.nginx.conf`). `tenant.py plan` and `route` now work on such a
  server (no jakh.net there; route checks every other system on the server). Runbook:
  `deploy/CUSTOMER-SERVER-RUNBOOK.md`.
- **Life cycle (23 October 2026, in source, not run yet):** `tenant.py` releases and
  retires a served system; nothing about a release is coded per system (what it runs is
  `state.json`; the release is the host's facts that this checkout's launcher belongs
  to). Decisions:
  - **Release:** `release-plan` (read-only), `release-rehearse` (an online backup
    restored on the record's rehearsal ranges, upgraded, started and checked; removed when
    it passes), `release-cutover` (short stop, final backup, upgrade, new containers named
    after the release, the same checks), `release-rollback` (only before users write to the
    new release). Every installed JAKH module is upgraded, because r3 and r6 changed modules
    without raising their version and a customer may skip releases; missing required
    modules are installed. One rollback point is kept per system: the latest cut-over's
    final backup and the containers it stopped; older ones are removed at the next
    successful cut-over (the daily off-server backups remain). A release that changes the
    addons paths is refused (the serving configuration would need renewing).
  - **Retire:** `retire-export` (address refused, ERP stopped, final backup through the
    reviewed backup tool to the system's bucket folder and restored as a test, daily
    backups off), `retire-undo`, `retire-remove --confirm NAME` (only while that final
    backup is still in the bucket as recorded; removes containers, volumes, networks,
    serving and backup configuration and local copies; keeps the receipts in
    `~/.jakh-tenants/retired/`). The bucket's 35-day lifecycle is the customer's window to
    collect the export; the record and the Cloudflare hostname go after removal.
  - `restart-check` per system (the onboarding checklist named `release.py`, which only
    serves jakh.net).
  - A new system now loads Arabic with the base install (English stays the default); before
    this, nothing activated Arabic on a new system.
- **Step 3 tooling (23 October 2026):** the record field `website_enquiries` (at most one
  new system per server, only where the website runs) makes the generated gateway
  configuration copy jakh.net's internal enquiry listener for that system as the default
  server of port 8081, so `route`, `route-rollback` and `retire-export` move the website
  enquiries with the system and jakh.net's own part of the file is never edited (editing
  it by hand would also have made `route` refuse the live file). `route` checks the
  listener from the website container. Owner answers: `ops.jakh.net`, JAKH Enterprises,
  UAE / AED, and the owner signs in with the website's private enquiry address. A record
  may name that address by reference only (`website:enquiry-recipient`); `tenant.py`
  reads it on the server, so it is never in Git or output, and the backup tool finds the
  owner account itself. `deploy/tenants/ops.json` was committed and run (step 3 below), then
  removed when JAKH CRM replaced the ops ERP the same day (`deploy/CRM-RUNBOOK.md`).
- **Step 3 done (23 October 2026):** `ops` (JAKH Enterprises) runs beside jakh.net at
  `ops.jakh.net` (r6 image, its own database, PDF service, backups and Brevo mail), the
  website enquiries go there and the two existing ones were moved; the owner signed in.
  Run with `deploy/DEMO-SPLIT-RUNBOOK.md`; record in `deploy/CURRENT-RELEASE.md`. The run
  found and fixed three tool faults (init's module check, route's enquiry-listener check,
  and no way to restart an unserved set-up: `discard`) and added `tenant.py mail`. Next for
  the demo: its own address `demo.jakh.net` and, once nothing real is left in it, a reset.
- **Aliases (23 October 2026):** a record's `aliases` are extra addresses of the same system,
  served by the generated gateway configuration with the same hardening and checked by
  `route` (a customer's own domain later; `demo.jakh.net` now). For an adopted system
  (jakh.net) `route` adds only its aliases and never touches its own address. Runbook:
  `deploy/DEMO-SPLIT-RUNBOOK.md` step 6.
- **Step 5 prepared:** `deploy/CUSTOMER-ONBOARDING.md` (go/no-go checklist).

## Customer records

A record holds names and network ranges only, never secrets. One file per
customer system in `deploy/tenants/`; `deploy/release/tenant_records.py` validates
it (name formats, valid and non-overlapping ranges, the rehearsal database address
inside its range) and checks that systems on the same host share no container,
volume, network, database container, address or range. Shared on a host: the
gateway, the website and the gateway's private network.
