# Consultant and supplier portals review — 15 November 2026

The owner asked to "check consultant and vendor portal and make sure they are set correctly".
This review covers the external **consultant** (Engineer / sub-consultant) and **supplier /
subcontractor** portals of `jakh_portal`, in English and Arabic, locally and on the live demo.

**Outcome.** Access isolation, grants, revocation, the supplier and consultant workflows and
Arabic RTL behave as designed. Six defects were found and fixed in source with native tests
(portal 20.0.3.0.3) and prepared as the guarded owner-run **R37**, which runs after R35 and R36
(see "Release"; re-targeted onto the re-cut R35 and R36 the same day). **Nothing is deployed.** On the live demo, one View-as persona (Subcontractor)
and the consultant registers have nothing to show; both need an owner decision, listed below.
No live data, grant, message or approval was changed.

Release commit: **`4a2cea09d03ac756a34f158ae9caa7200692e77c`** on branch `work/r36-r37-compact-2026-11-15`
(R37, prepared on the re-targeted R36 `283fb20`, not deployed). The first R37 commit `7c41fd5`
is superseded: do not run it.

## Live demo (read-only, 15 November 2026)

Checked from the owner's already signed-in Administrator session in the in-app browser with
read-only queries and page reads. With the owner's approval (relayed by the coordinating
session), View as → Supplier portal and View as → Consultant portal were used for read-only page
checks only (GET requests; no submission, decision, grant or message), and the session was
switched back to the Administrator each time (four View-as audit events in all). The
Subcontractor persona was not opened (not part of the approval). Back-office screens could not
render because the app window was not showing this session.

- Live is R34 with `jakh_portal 20.0.3.0.2`, `jakh_branding 20.0.1.19.0`, `jakh_operations
  20.0.6.25.0` — the portal matches the reviewed source before these fixes.
- Signed out, every portal route (`/my/jakh/supply`, `…/inspections`, `…/court`,
  `…/subcontracts`, `…/remittance/1`, `…/files/1041`, `/ar/…`) redirects to sign-in; a raw
  `/web/content` file request answers 404.
- Internal menus exist in both languages: Contract administration → Project parties
  (أطراف المشروع), Supplier responses (ردود الموردين), Supplier payment evidence
  (أدلة دفعات المورد).
- Supplier walkthrough data is present on Crescent Tower: a rejected and a corrected quotation,
  a message, an accepted invoice with its bill and one published fictional remittance.
- Consultant walkthrough data: one conditional inspection decision (marked as recorded in View
  as) and its resubmission awaiting the Engineer. **There are no RFIs or submittals at all, and
  none of the 18 NCRs is shared with parties**, so the Consultant persona's registers and My
  court show only that inspection.
- **View as → Supplier portal (Maya Karim, Gulf Readymix):** lists only P00058 (RFQ) and P00057
  (order) on Crescent Tower; Gulf Readymix's orders on other projects answer 404. The order
  pages show the rejected and corrected quotations with the buyer's replies, the message, the
  accepted invoice, bill BILL/2026/11/0001 as Paid with 0.00 AED outstanding and the fictional
  remittance (its PDF opens). The Engineer's inspection and files, project pages and raw
  `/web/content` files are refused. **At 375 px in Arabic the line-entry table shows the item
  name one letter per line and ~30 px input boxes** (screenshot 04) — defect 3 below, live today.
- **View as → Consultant portal (Leila Mansour):** My court (EN/AR) shows "0 RFIs · 0
  submittals · 0 NCRs to verify · 1 inspection"; the inspection inbox shows the resubmission
  awaiting a decision (form offered) and the earlier inspection as "Approved with comments" with
  its comment and file. The RFI and submittal registers are empty. Marina Gate, the supplier
  order, the payment proof and the native bill/order are refused; no amounts appear. Arabic pages
  at 375 px have no horizontal overflow.

### External contacts and grants needing an owner decision

No real external user exists on live; the only active portal accounts are the four View-as
demonstration personas (no password, never signed in). Grants were deliberately not
back-filled; nothing was granted in this review.

| Persona / contact | Firm | Live grant | Decision needed |
|---|---|---|---|
| Vinod Pillai (Demo) — `view-as.portal-subcontractor` | BlueShield Waterproofing | **None** | Since 20.0.3 the subcontractor pages need an explicit Subcontractor grant, so View as → Subcontractor portal shows an empty list ("No subcontracts are shared with your company yet"; inferred from the live grants and code, the page itself was not viewed). BlueShield holds the active agreement "Subcontract terms — Marina Gate Residences G+4" (P00021). Either approve a Subcontractor (reviewer) grant on Marina Gate Residences G+4, or remove this persona from View as. |
| Rania Saeed (Demo) — `view-as.portal-client` | Marina Gate Holdings | Employer, reviewer, Marina Gate Residences G+4, **no end date** (migrated) | Confirm; optionally set an end date. |
| Leila Mansour (fictional resident engineer) — `view-as.portal-consultant` | (individual) | Engineer, reviewer, Crescent Tower, 14 Nov 2026 – 12 Feb 2027 | Confirm. Decide whether the demo should also include fictional RFIs, submittals and a shared NCR so this persona's registers are not empty. |
| Maya Karim — `view-as.portal-supplier` | Gulf Readymix Concrete | Supplier, reviewer, Crescent Tower, 14 Nov 2026 – 12 Feb 2027 | Confirm. Gulf Readymix's orders on other projects stay hidden, as designed. |

Firms with an active subcontract but no portal contact: Skyline MEP Contracting (Palm Crest
Villas, P00009), Apex Facade Systems (Harbour Logistics Warehouse, P00031) and Greenline
Landscaping (Al Qudra School Fit-out, P00040). Seven Employer parties created by the 20.0.2
migration have no contacts. None of these can sign in, so nothing is exposed; give access
only if the owner wants them in the demo.

The demo database is reset nightly at 02:00 UAE time, so a grant made by hand in the live
screens would disappear at the next reset unless it is also in the reset baseline. An approved
grant (or demo RFIs/submittals) should therefore be added by the guarded release, as the
supplier and consultant personas were.

## Defects fixed in source (portal 20.0.3.0.3)

1. **A viewer-level subcontractor could submit payment applications.** Give portal access
   tells staff a viewer "reads only", and supplier submissions already required reviewer, but
   `/my/jakh/subcontracts/<id>/apply` accepted any live Subcontractor member. Applying now
   needs reviewer (or an approved signatory) and the form is hidden for viewers, with a note.
   Viewers still read the subcontract, certificates and applications.
2. **The subcontract upload promised what the server refuses.** The form advertised `.xlsx`
   and "up to 5 files"; the server accepts only PDF/images, up to 10 files of 20 MB, and a
   refused file showed the quantity error. The form now accepts exactly those types, states the
   real limit, and a refused file gets its own message (EN/AR).
3. **Portal tables were unreadable on a phone.** `overflow-wrap: anywhere` on portal table cells
   let columns shrink below one character: at 375 px the supplier line table showed item names,
   Arabic headings and prices one letter per line (screenshots 01 and 02). Cells now wrap only
   between words, the responsive wrapper scrolls sideways, and supplier entry fields keep a
   typing width. Confirmed on live today (screenshot 04).
4. **Inspection decisions recorded in View as were not marked.** RFI, submittal, NCR,
   certificate and variation answers record "recorded in View as"; the receipt/installation
   inspection decision did not. It now does.
5. The inspection page showed a dangling "·" after the project when there is no location
   (receipt inspections; screenshot 03).
6. Smaller: the supplier order page recomputed the invoice scope once per bill (now once per
   page); the subcontract empty state now says "No subcontracts are available under your
   current project access" instead of implying company-wide sharing; subcontract dates use the
   reader's date format.

Arabic strings for every new or changed text are in `i18n/ar.po`; a template/Python scan finds
no untranslated portal strings.

## Verification

Native tests ran on **new synthetic clusters** created for this review in a separate worktree
(never `erp/work/nm1`, never live data):

- Baseline on unchanged code: 58 `jakh_portal` tests, 0 failures.
- With the fixes, on a second new cluster: **61 `jakh_portal` tests, 0 failures** (3 new: viewer
  cannot apply and the refused-file message in EN/AR; View-as inspection flag and no dangling
  separator; compiled frontend CSS keeps whole words in LTR and RTL). The first two were also
  run against the unfixed controllers, templates and translations and failed there, as
  expected (the separator and CSS assertions were added afterwards).
- Full regression on the same new cluster with the final tree: **956 native tests across all
  13 addons, 0 failures, 0 errors**; portable suite with the actual RTL compiler 950 tests OK
  (1 skipped); 21 frontend suites pass; the R37, R36, version-composite and R28 transport
  release tests pass at the committed release.
- The R37 acceptance check itself was run against the corrected synthetic copy and passed
  (EN/AR templates, LTR/RTL compiled styles).

Browser, on a seeded synthetic copy (real portal-group sign-ins built from the portal test
fixtures, EN/AR, 375 px and desktop):

- Supplier: only the firm's three orders on its granted project are listed; other-project and
  foreign-company RFQs, the Engineer's inspection and files, RFIs, project pages and the
  subcontract answer 404; native `/my/purchase` of another project redirects away. The rejected
  quote shows the buyer's reply and is no longer offered for correction once corrected; the
  invoice shows the posted bill as Paid with $0 outstanding; the remittance proof downloads as a
  PDF. The response-type script hides irrelevant fields in both languages.
- Engineer: My court lists 2 RFIs, 1 submittal and 1 NCR with ball in court and due dates (EN
  and AR). Answering an RFI moved it to Answered, ball in court Contractor. Code B without
  comments was refused with "Write a comment: it is required for this answer."; with comments it
  was recorded and the ball moved to the Contractor. Supplier pages, payment proof, another
  project's inspection and the native bill/order were all refused.
- Inspection Engineer: inbox shows "Awaiting your decision"; a conditional decision with a
  comment and an attached PDF was recorded once and the form closed; RTL at 375 px without
  horizontal overflow.
- Subcontractor: the viewer contact sees the subcontract and the read-only note, no form; the
  reviewer sees the form.

These are synthetic engineering checks, not hosted visual acceptance, penetration testing or
Finance UAT.

## Release (R37, prepared, not deployed)

**Re-targeted (15 November 2026, later the same day).** The owner's R35 run from `3ec454b`
stopped at the image build (live R34 has 453 image layers, past the overlay mount limit for a
per-file build); nothing live changed. R35 was re-cut as `b3e8bd03e3bfa35414591414588dafa4b0d7f56b`
(two-layer build, branch `work/r35-compact-build-2026-11-15`), R36 was re-targeted onto it as
`283fb20d96e7ca2abe9f812ac0ea535e9bf03b20`, and R37 is now the same seven portal files (identical
bytes, same version) on that R36: release commit `4a2cea09d03ac756a34f158ae9caa7200692e77c` on
branch `work/r36-r37-compact-2026-11-15`. R37 inherits the two-layer build (R36 457 layers,
R37 459). The earlier `7c41fd5` command accepts only the old R36 and must not be run.

R37 changes only `jakh_portal` controllers, templates, stylesheet, Arabic strings and version
(`jakh_portal 20.0.3.0.3`) — no models, access rules, migrations, grants or data. It follows the
R36 pattern exactly: `deploy/release/update_public_portals_review.py` accepts only the exact
accepted R36 (app `jakh-demo-r36-live`, source `283fb20d96e7ca2abe9f812ac0ea535e9bf03b20`,
release `jakh-demo-20261115-r36`); because it was prepared before R35 and R36 ran, R36's image
and receipt folder (`public-r36-live-<12 hex>`) are read from the running container only to be
compared exactly with the committed state and passed receipt. It overlays the seven portal
files listed in `verification.json` and reuses the R36 recipe (R35..R31 controller) unchanged:
idempotent demo replay, isolated customer probe, preservation, PDFs, timing, backup/reset
restores and the R32–R36 checks. New acceptance: the corrected subcontract/inspection templates
in English and Arabic and the compiled LTR/RTL portal styles. On failure it restores R36. The
transport `deploy/release/run_public_portals_review.sh` pins all 164 files by SHA-256 (including
`deploy/release/compact_overlay.py`).

**Order: R35, then R36, then R37 — one at a time, never concurrently with a cleanup.** R37
does not include any of the grant or sample-data decisions above; an approved demo grant or
consultant sample data needs its own reviewed step.

Owner command (Google Cloud Shell only, after R36 has completed successfully):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=4a2cea09d03ac756a34f158ae9caa7200692e77c
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r36-r37-compact-2026-11-15
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_portals_review.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Portals update service: jakh-portals-<UTC time>`. If Cloud Shell stops updating, the
job continues on the VM; check it read-only with
`systemctl list-units --all "jakh-portals-*"` and `sudo journalctl -u "jakh-portals-*" -n 20`
over `gcloud compute ssh`. Paste the final lines. Then recheck, signed in: View as → Supplier
portal on a phone width (Arabic and English), and View as → Consultant portal.

To keep the old R28 transport check exact, the R29 bytes of `portal_templates.xml` (unchanged
from R29 to R34) were frozen under `tests/fixtures/r29/`, as for the other portal files.

## Not done

- The live Subcontractor persona page was not opened; recheck the Supplier persona at phone
  width after R37.
- No hosted rehearsal or rollout of R37; it cannot run before R35 and R36.
- No grant was given and no demo data was added on live or in the reset baseline.

## Screenshots (synthetic data)

- `01-supplier-ar-375px-before.jpg` — Arabic supplier response form at 375 px before the fix.
- `02-supplier-ar-375px-after.jpg` — the same form after the fix.
- `03-inspection-ar-375px-conditional.jpg` — Arabic inspection after a conditional decision
  (taken before the separator fix).
- `04-live-supplier-ar-375px-before-r37.jpg` — live demo, View as → Supplier portal, Arabic,
  375 px: the same letter-per-line defect on R34 (fictional demo data).
