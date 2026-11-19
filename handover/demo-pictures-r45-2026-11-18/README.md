# R45 pictures — prepared and tested, NOT deployed (18 November 2026; owner decisions of 19 November applied)

Owner, 18 November 2026: *"i want pictures for all employees and all products across the ERP, and anything else that
can take a picture"*. Owner choices: pictures **generated here**, shipped in the **next release, R45**.

Branch `work/r45-demo-pictures-2026-11-18` (from the R44 branch at `05cb28f`), worktree `JAKH-ERP/wt-r45-pics`.
Nothing is live. The R45 release controller and wrapper come after R44's owner-run receipt (they need live R44's
image, receipt and source).

## In plain words

Every person, product, company contact and vehicle in the demo now shows a picture instead of a grey letter:

- **People** (employees, their accounts, the named colleagues `staff.<designation>`, the View-as accounts, portal
  users and the contact people of clients, suppliers, subcontractors and consultants): an illustrated portrait. Site,
  plant and safety staff wear a hard hat and a high-visibility vest: white hat for managers, engineers and surveyors,
  yellow for supervisors and foremen, blue for technical trades, green for safety staff, orange for operators and
  drivers. One person has one face everywhere: the employee card, their own account, the View-as account of the same
  name, and My team.
- **Organisations** (clients, suppliers, subcontractors, consultants, banks): a simple fictional logo whose shape
  follows the trade (steel beam, bricks, lightning bolt, water drop, glass grid, leaf, shield, columns, gear, road...).
- **Products**: a clean illustration of the item (blocks, ready-mix truck, rebar, tiles, window, façade, fuel can,
  barrier, filter, tools, excavator, piling rig, building going up...).
- **Vehicles**: the vehicle's make shows the type of vehicle (pickup, staff bus, water tanker).
- **Car makes, in every database** (not only the demo): the engine ships 67 car makes (Audi, BMW, Toyota...) with the
  car makers' real logos. JAKH now shows one neutral grey car badge for all of them, on install and on upgrade, for
  every customer. The make and model stay as text. No car maker's trademark is shown anywhere.
- **Discussion channels** get a simple mark; the **survey** gets a site backdrop.

All pictures are drawn on this laptop by a small Python program (`scripts/demo_r45_drawing.py`, Pillow only): no
download, no stock photo, no image service, no real face, no real company's logo, **no text inside any picture**, so
English and Arabic pages show the same picture. Each picture is a 512 × 512 PNG of at most 21 KB (limit 60 KB). The
same name always gives the same picture.

## What was left as it is, and why

| Record | Why it keeps what it has |
|---|---|
| Both companies (Sandstone Fit-Out LLC, Sandstone Contracting LLC) | They already show the **JAKH logo**, which also prints on documents. Never replaced. |
| Expense categories, badges, payment methods, languages, portal cards | The engine ships its own pictures for these. Never replaced. |
| A car make that someone gave its own picture | Kept. Only the engine's exact car-maker logo is replaced. |
| Administrators', the platform owner's and system accounts (and their employee records) | Never given a fictional face (they may be real people). |
| Signatures on orders and deliveries | Never invented. |
| Plant and equipment, including personal devices (100 records on the seeded copy) | This engine has **no picture field** for them; adding one is a product change, not demo data. |
| Vehicles and vehicle models | The engine shows their **make's** picture; that is what R45 fills. |

**Owner decisions, 19 November 2026** (relayed by the R44 coordinator):

1. *"Yes, use them"*: the grey initial letter the engine stores when an account is created counts as "no picture"
   and is replaced by the portrait. This is the default, not an option (on the seeded copy: 25 employee records and
   57 contacts/accounts, including all 25 named colleagues). Any other existing picture is never touched.
2. *"Neutral icons"*: no car makers' trademarks; make and model stay as text.
3. *"Yes, everywhere"*: the neutral badge for every customer too, not only the demo. A new database gets it on install,
   an existing customer's upgrade replaces the logos. A make is changed only while its picture is still exactly the
   logo the fleet app loaded (compared byte for byte with the fleet app's own file), so a make with its own picture
   keeps it. The fleet app's files and licence stay in its source; only what users see changes.

## Product change: no car makers' trademarks (every database)

`jakh_resources` **20.0.1.23.0** (the only JAKH addon that depends on fleet):

- `models/fleet_makes.py`: reads the fleet app's own data file to know each make's logo, and replaces exactly those
  logos with the neutral badge `static/img/neutral_make.png` (128 px, 3.5 KB, drawn by
  `scripts/demo_r45_drawing.make_icon(128)`; nothing else is written; names untouched).
- `data/fleet_make_data.xml` calls it on install and on **every update** of `jakh_resources`. Because the module
  depends on fleet, it runs after the fleet app's data; updating the fleet app alone also updates `jakh_resources`
  after it (checked: after `-u fleet` no logo is left). Running it again changes nothing.

**Release-recipe impact (for the R45 controller):**
- Version bump `jakh_resources` 20.0.1.22.0 → **20.0.1.23.0**, in `deploy/release/r45_pictures_candidate.py`
  (VERSION_CHANGES, FILES, NEW_FILES). The R45 employee-360 candidate moves `jakh_resources` to the same 20.0.1.23.0:
  one version for both when merged. The guard test's child list gains this candidate.
- Rewrite the inherited acceptance pins naming `jakh_resources` 20.0.1.22.0 (R44's "team", "leave" and "clock" checks).
- **No protected-table exception:** the upgrade writes only `fleet_vehicle_model_brand` rows (write date/user) and
  their image attachments. Neither is in the release's strict business tables (R19's list and later additions) nor
  in its audit review.
- R45's module upgrade must include `jakh_resources`; the pictures demo phase refuses to start while a car maker's
  logo is shown (it tells you to update `jakh_resources` first).

## How the demo phase works (`scripts/demo_r45_pictures.py`)

- `run(env, *, commit=False)` as the platform owner (never superuser), demonstration database only (`require_demo`),
  offline (`offline_only`), no notifications, default rolls back. Recorded in `jakh.sales_demo.r45_pictures.v1`: per
  model, the ids written and one SHA-256 digest of their pictures. A replay finds the record and changes nothing
  (it refuses only if a picture R45 wrote has since been removed: "inspect rather than repeat").
- It plans a picture for every record that shows one, then writes only where the record has **no picture** or the
  engine's initials placeholder (people only). Car makes are the product's (above): the phase refuses to start while
  any make still shows a car maker's logo. It refuses the whole transaction if any picture would exceed 60 KB, if any
  planned record still shows no picture, if mail or a chatter message appeared, or if any accounting or
  project-control row changed: `financial_baseline` plus a digest of every row of every `account_*` and
  `jakh_project*` table, `project_project` and `project_task` (116 tables on the seeded copy), before and after.
- `verify(env)` is read-only (it checks that the row counts and last writes of the touched tables are unchanged):
  every picture R45 wrote is still there (same digest), drawing it again gives the **same bytes** (211 of 211), each is
  a plain PNG (no text or metadata chunks) of at most 60 KB, nothing that shows a picture lacks one, no car make
  shows a car maker's logo, each person has
  one portrait across employee, work contact, account and View-as account (60 of 60), and each manager position's
  named colleague (director, CFO, commercial, HR, purchasing, quality/HSE, plant) and the site engineer read every
  picture in **My team** and the **Directory** with their own access, in English and Arabic. Then its replay.

## Acceptance check (`deploy/release/r45_checks/pictures.py`)

Read-only `CHECK` (names prefixed `r45pic_`, result in `r45_pictures`, ends rolled back), for the release shell. It
passes before and after the demo phase: every screen the survey found showing a picture still shows that field
(14 views, incl. the JAKH avatar widget on both Directory kanbans), My team still links to each person's picture,
the engine placeholder is still the SVG the phase recognises, pictures are counted per model, `jakh_resources`
20.0.1.23.0 is installed and **no car make shows a car maker's logo** (compared independently with the fleet app's
own files; the upgrade guarantees it, so it holds before and after the phase); once the phase has run, every picture
it wrote is unchanged and every employee, account, product and vehicle make shows one.

Seeded copy, before the phase: employees 60 (25 placeholders, 35 none), accounts 62 (57 placeholders, 5 none),
products 25 (7 pictured), demo makes 3 (0); car-maker logos 67 before the module upgrade and 0 after it. After the
phase: all pictured, demo phase "applied".

## For the R45 release controller (later)

- Ship `scripts/demo_r45_pictures.py` **and** `scripts/demo_r45_drawing.py` as tools; `verify()` also imports
  `demo_r44_team` (an R44 tool, already in the image) for the named colleagues.
- Run it with the R44 pattern (`phase_code(module, statement)`, `normal` = `base.user_admin` on the sales-demo company,
  `run(normal, commit=True)` then `verify(normal)` in its own process). `require_feature_phase` conditions hold:
  `mail_queued` false, `invitations_sent` false, `accounting_and_project_facts_unchanged` true; verification
  `new_rows_created` 0, `read_only_transaction` true.
- **Order:** run the other R45 data phases first (the R45 demo-data session's `demo_r45_partners.py` creates contact
  people and marks organisations `is_company`; agreed in the shared notes), then pictures, then every phase verified
  again. Pictures draws whatever people and products exist when it runs.
- Pictures are drawn on the VM by the image's Pillow; the rehearsal and the live run use the same image, so their
  bytes match. Refresh the nightly golden after the run (as every release does), or the nightly reset removes them.

## Evidence (laptop, synthetic data only)

- Seeded cluster `wt-r45-pics/work/p1` (PostgreSQL 18745): fresh install of every runtime module at the R44 tip,
  `tests/native_r44_rehearsal.py` `seed` (sales demo, expansion, showcase, seven readiness phases, names, grants; R31
  report coverage failed as known since R40) and `demo` (R43 replay, R44 View-as phase and all eight R44 feature phases,
  every one verified). Then R45: `run` (commit) 16 s, `verify` 8 s, replay unchanged, and **every R44 phase verified
  again after R45** (view_as_dashboards, team, leave, delegation, setup, studio, automation, clock, history: all ok).
- Acceptance check: passed on the copy before the phase and after it.
- Screenshots (`screens/`, 1280 × 800 and 390 × 844, English and Arabic): employee kanban, product kanban, My team
  and Directory (director's named colleague), plus contacts and vehicles (desktop), and Fleet → Configuration →
  Manufacturers as it opens ("With Models": the 3 demo makes with their vehicle type) and without that filter (all 70
  makes; the 67 engine makes with the neutral badge, desktop), and a vehicle form. On all of them every picture loads, nothing
  scrolls sideways at 390 px, no "Odoo" on screen; the only initials left are the signed-in administrator's own.
- The whole R45 run was then repeated the release's way at the committed code, from the after-R44 snapshot (which
  still had the 67 logos): module update of `jakh_resources` (no error; logos 67 → 0), acceptance, the demo phase,
  verify, acceptance again, every R44 phase again: all passed.
- **Install:** a new cluster (`work/p3`) installed at this code: the whole `jakh_resources` suite, 281 tests, 0 failed,
  including `test_neutral_car_makes` (no make shows a maker logo after install).
- **Upgrade:** a database installed at the previous code (`work/p2`): `-u jakh_resources` replaced all 67 logos with no
  error; `-u fleet` alone afterwards left none; then `test_neutral_car_makes` (install state; an upgrade from logos
  keeps a make's own picture, names unchanged; nothing served from `/web/image` for a make, a model or a vehicle is a
  maker logo) and `test_demo_pictures`: 7 of 7.
- **Fleet sweep** (`fleet-sweep.json`): every Fleet screen in the menus (13), Manufacturers without its default filter
  and a vehicle form, English and Arabic, 1280 × 800 and 390 × 844: 58 pages, 398 pictures loaded, 0 failed, **0 car
  maker logos served** (fingerprints of all 67 logo files), 0 console errors, nothing scrolls sideways, no "Odoo".
- Tests at the committed code: portable suite 1,187 OK (4 skipped, as before); frontend 34 of 34. The native test
  caught one real defect earlier, fixed: an account linked to an employee but named differently got its own face; it
  now always takes its employee's.

## Not checked here

The hosted rehearsal and live run; the owner's own browser review; the native suites of the other addons (only
`jakh_resources` changed).

## Seen on the way (not pictures; for the screens owners)

- Arabic product kanban shows "On Hand" in English; department names, job titles and product names stay English on
  Arabic pages (Arabic-completeness).
- The Arabic vehicle form shows "Available From" in English.
