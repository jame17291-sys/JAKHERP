# Website value review — 15 November 2026

Does jakh.net reflect what JAKH ERP really does, and does it sell it well? This is a
read-only review with prioritised proposals. **No website code was changed and nothing
was deployed.** Every proposal below must still follow `website/AGENTS.md` (truthful
copy, no invented customers/testimonials/addresses/phones/compliance, private enquiry
recipient, preserved `SIGN_IN_HREFS`, retained hashed assets, CSP tests).

## What was checked

| Source | What |
|---|---|
| Live site | `https://jakh.net` — all 58 sitemap URLs (29 EN + 29 AR) fetched read-only on 15 November 2026 and their text extracted; homepage EN/AR and mobile (375 px) viewed in the browser; structured data, Open Graph, `robots.txt`, all workflow screenshots downloaded and inspected. No form was submitted. |
| Website source | `website/AGENTS.md`, `website/README.md`, `src/`, `scripts/content/`, `server/enquiries.mjs`. Live site = **website R13** (`41e96a2`, published 4 November 2026); the website source has not changed since. |
| Live demo | `https://demo.jakh.net/web/login` (anonymous page only; no sign-in). |
| ERP | `START-HERE.md`, `deploy/CURRENT-RELEASE.md` (R34 live 15 November), handovers R25–R35, `requirements/*.json`, the 13 addons. |

Note: the workspace `CLAUDE.md` still describes the site as "R6, 56 EN/AR pages, 114
redirects". The live site is R13 with 58 pages (README: 118 declared redirects).

## Verdict in one paragraph

The site is honest, well organised, fully bilingual and unusually disciplined: it never
claims compliance, customers or results it cannot prove, and its five workflow pages
explain the commercial-control story (BOQ → budget → materials → certificates → cost)
better than most construction-ERP sites. **But it sells the product as it was on
4 November (ERP r14/R16 era).** Ten releases later (R25–R34) the ERP has supplier and
consultant portals (RFIs, submittals, inspections, supplier quotes and bills), a material
lifecycle down to the installed serial number, an Implementation & Data Centre, 78
working reports (CVR, earned value, portfolio health…), a JAKH home, menu search and
JAKH icons — and the website mentions almost none of it. Worse, every October
screenshot shows raw test data (`DEMO ONLY [JD2]`, `My Company`, six-decimal zeros,
USD, a visible mouse cursor) while the live demo now holds a polished AED sample
company. Two phrases overclaim (AI reviews; a Payroll Officer role). The strongest
commercial hook — **$10 per user per month, every app** — is present but never turned
into an argument, and the site never tells a prospect what they get after the call
(their own sign-in to a sample company for up to two weeks). There is no video.

## Status after this review (15 November 2026)

The owner chose all fixes plus new pages, UAE-first positioning and the suggested
wording (relayed again by the starting session as "Use suggested wording"). **Website R14
is live on jakh.net since 15 November 2026, 16:03 UTC** (owner-run, reviewed website commit
`4db34ff`, shipped with release-tool fix `e108cfc`; recorded in `c9610ee`): see
[the R14 release handover](../website-r14-2026-11-15/README.md) and its
`live-result-summary.json`. The English consultant-portal screenshot is deferred to a later
website update, when the owner asks (owner decision, 15 November 2026).

| # | Item | R14 |
|---|---|---|
| 1 | Replace the October test-data screenshots | Done: 16 English/Arabic captures from the live demo (800 px wide; consultant portal still the earlier capture) |
| 2 | Remove AI review and Payroll Officer claims | Done (EN/AR); 28 ready-to-use job titles |
| 3 | About wording | Done: "We are choosing our first contracting teams." |
| 4 | UAE-first positioning | Done: titles, hero, About and regional page; Saudi requirements scoped per project |
| 5 | R28–R34 capabilities | Done as new pages and sections (portals, material lifecycle, Data Centre, 70+ reports, quality/HSE, plant) |
| 6 | Price argument | Done: "One price. Every app." with worked examples |
| 7 | Demo offer and video | Demo offer done; no video yet |
| 8 | Pages for general cards | Done: five new EN/AR pages (68 pages, 138 redirects) |
| 9 | Hero and proof strip | Done |
| 10 | Form qualification | Done: optional country and company size |
| — | AI and MCP (owner request) | Done: Platform section with honest status (MCP available and set up with the customer; AI review in preparation, not released) |
| 11 | SEO | `featureList`, schema screenshot and page titles done; new guides and the AI-crawler decision not done |
| 12 | Arabic parity | Partly: new pages are fully Arabic; workflow screenshots and the Arabic demo login sentence (ERP side) remain |
| 13 | Founder identity | **Declined by the owner** (15 November 2026): no personal information about the owner on the website. Do not raise again |

### Owner privacy decision (15 November 2026)

The owner does not want personal information about them shared on the website. A scan of
the website source, the built R14 EN/AR pages (including meta/Open Graph tags, structured
data, alt text and footers) and the live R13 pages found no owner name, handle, personal
e-mail, phone, photo or social link. The only matches were code (a placeholder CSS class and
an input type) and synthetic test values in a server test that is never served. Old laptop
file paths containing the owner's username in `website/AGENTS.md` (a private maintenance note,
never served) were shortened to `~/`. One owner-supplied career detail remains on the About
page (the founder's years of experience in construction software and AI); it names no one and
was kept pending the owner's view. The private enquiry recipient stays hidden.

## Priority list

| # | Priority | Fix | Why it matters | Effort |
|---|---|---|---|---|
| 1 | P0 | Replace all eight October screenshots (workflow images, tour, Roles, About, schema `screenshot`) with fresh R34 captures from the AED sample company, in **English and Arabic** | The site's central trust argument is "actual screens"; today those screens look like a test database | Medium (owner sign-in to demo; capture; re-export webp; versioned file names) |
| 2 | P0 | Remove "consent-based AI reviews" (homepage, Platform) and "Payroll Officer" (Roles) | AI review is not released on the demo and has never run a model; payroll does not exist (the preset is a placeholder) | Small |
| 3 | P0 | Confirm or reword "We are working with our first contracting teams" (About) | Repo records "no real ERP users" (4 Nov); AGENTS.md said this wording needed owner confirmation. If untrue it is an invented-customer claim | Small |
| 4 | P0 | Decide the Saudi positioning (page titles say "UAE & Saudi Contractors") | Product data/calendar is UAE-only by owner rule; nothing Saudi-specific (ZATCA, Saudi payroll) is evidenced. Over-promising in the title invites the first question JAKH cannot yet answer | Small (owner decision) |
| 5 | P1 | Add the R28–R34 capabilities: supplier and consultant portals, material lifecycle, Data Centre, 78 reports, approvals, home/search, role preview | These are the differentiators a buyer cannot get from a generic ERP; today they are invisible | Medium–large |
| 6 | P1 | Turn the price into the headline argument (one price, every app, no modules) | $10/user/month for everything is the single most unusual fact about JAKH | Small |
| 7 | P1 | Describe the demo offer (own sign-in for up to 14 days, View as 28 job titles and portal users) and show the product moving (60–90 s captioned video, richer tour) | Buyers judge ERP by watching it; the site never says what they get after the call | Medium |
| 8 | P1 | Point the three general Platform cards (People, Access & integrations, Studio & docs) at pages that cover them, and add Portals, Data Centre, Plant pages | Those cards link only to the general Roles, Implementation and Platform pages, which do not describe what the card promises; new pages also add search entry points | Medium |
| 9 | P1 | Rewrite the homepage hero and trust strip with specific, checkable facts | "Connected projects. Clearer decisions." could describe any ERP | Small |
| 10 | P2 | Enquiry form: optional "number of users" and "country"; more workflow choices | Better qualification for the 30-minute call; server already accepts similar optional fields | Small |
| 11 | P2 | SEO/discovery: price `offers` in schema, updated `featureList`, new guides for new capabilities, review AI-crawler blocking | Free discovery gains | Small–medium |
| 12 | P2 | Arabic parity of images and the demo sign-in page | Arabic is a core selling point; Arabic pages show English screens; the Arabic demo login shows an English sentence | Small–medium |
| 13 | — | ~~About page: show the founder's real name/photo~~ | **Declined by the owner on 15 November 2026** ("i don't want personal info to be shared about me"). The founder stays anonymous as "JAKH — Founder & CEO". Later reviews must not suggest it again | Closed |

Details, evidence and suggested copy follow.

---

## 1. P0 — The screenshots show test data, not the product

Inspected the live files (`/assets/product-*.webp`, dated 20 October 2026 except the
4 November portfolio/documentation/plant images):

| Asset | Used on | What a buyer sees |
|---|---|---|
| `product-estimate.webp` | Platform, Tendering, Product tour 1, Roles | `DEMO ONLY [JD2] — 11 Villas, one variant, active site`; columns of `0.000000` and six-decimal quantities; "Header markup (%) 0.000000"; "legacy item/header markup"; truncated columns; mouse cursor |
| `product-sales-order.webp` | Platform, Projects, tour 2, Roles, and the JSON-LD `screenshot` on **every page** (what search engines may show) | `DEMO ONLY [JD2] — 11 Villas Client`; USD; cut-off amount column; cursor |
| `product-dashboard.webp` | About, Roles | "My Company", USD, one `DEMO ONLY [JD2]` project, "1 Project exceptions" |
| `product-report.webp` | Roles, Cost control | `DEMO ONLY — Tender review`, "My Company", USD, rows of $0.00, admin menu items such as "Production readiness" |
| `product-materials.webp` | Platform, Procurement, tour 3 | `My Company: DEMO ONLY [JD2] — Site issues and retu…`; one line; cursor over a button |
| `product-certificate.webp` | Platform, Certificates, tour 4 | `DEMO ONLY [JD2] — Measured owner certificate`; company "My Company"; six-decimal quantities |
| `product-dashboard-detail.webp` | Platform, Cost control, tour 5 | "My Company", USD, "1 Project exceptions", single fixture project |
| `product-designer.webp` | Platform | `DEMO ONLY — Site access notes`; cursor |

**Why they are old.** The eight images were captured on 17 October (the screens show
"Oct 17, 6:12 PM"; first committed 20 October in `81e58e2`) from a local test database
whose only project was the synthetic `DEMO ONLY [JD2]` fixture in USD under "My
Company"; the AED sample company did not exist yet. The 4 November rebuild (`e54e316`,
live as website R13) re-captured only the portfolio (EN/AR), plant and documentation
images and deliberately kept the rest: `website/docs/REDESIGN-2026-11-04.md:22` says
"Older workflow screenshots remain labelled illustrative evidence". Since then no
website release has happened; ERP releases (R25–R34) use a separate release path that
never touches the website, and nothing prompts a re-capture after an ERP release.
Capturing from the live demo also needs the owner to sign in.

**Process fix.** Add to `website/AGENTS.md`: after any ERP release that changes visible
screens, review the website images and re-capture any that no longer match.

By contrast, `product-portfolio-20261104.webp` (homepage hero) and the R30+ demo
(`handover/demo-report-coverage-2026-11-14/03-portfolio-health.png`) show a credible
company: *JAKH Contracting LLC*, AED, Al Qudra School Fit-out, Crescent Tower, Harbour
Logistics Warehouse, Palm Crest Villas, red "Attention required" cards.

**Proposal.** Re-capture each workflow from the live R34 sample company (owner signs in;
agents never enter passwords):

1. Tender study with a real BOQ, resource build-up and margin (Crescent Tower or Palm Crest).
2. Sales order → estimate / contract / project smart buttons.
3. Material lifecycle: receipt with quality release → installation with lot/serial →
   consultant inspection (shows the new R28 depth in one image).
4. Interim certificate with retention, advance recovery and an approved variation.
5. Project cost & forecast (CVR) or Earned value & S-curve.
6. Data Centre import preview with a correction row.
7. Supplier or consultant portal screen.
8. Arabic RTL versions of at least 1, 4 and 5.

Hide the demo banner/cursor, use 1440 px width, export as new versioned files
(`product-*-20261115.webp`, never overwrite retained assets), and keep the
"Illustrative demo data" captions. Keep alt text specific.

## 2. P0 — Claims that need the owner's decision or rewording

| Where | Text on the live site | Issue | Suggested action |
|---|---|---|---|
| About (EN/AR) | "We are working with our first contracting teams. JAKH is new. Early teams work directly with the people building it…" | Repo: "JAKH has no customers yet" (AGENTS.md, 18 Oct) and "no real ERP users, only setup/demo accounts" (CLAUDE.md, 4 Nov). AGENTS.md flagged the wording for owner confirmation. | If no team is using it: "**We are choosing our first contracting teams.** Early teams work directly with the people who build JAKH, and their feedback shapes the next releases." |
| Every page title, About, GCC page | "Construction ERP for **UAE & Saudi** Contractors"; "Built for the UAE and Saudi Arabia" | The ERP's calendar/holiday logic is deliberately UAE-only; demo data is AED; no Saudi VAT/ZATCA, Saudi payroll or Saudi calendar evidence. The GCC page itself correctly says all of that must be scoped. | Owner choice: (a) lead with "for UAE contractors" and say "Arabic-first teams across the GCC — Saudi requirements are scoped per project", or (b) keep Saudi but never in the `<title>` until a Saudi requirement is evidenced. |
| About | "English and Arabic **on every screen**" | Strong absolute. R29 receipt: 2,102 compiled bilingual views; the anonymous Arabic demo login still shows one English sentence. | "English and Arabic, with right-to-left screens, across the product." |
| Roles | "**29** ready-made presets" and **"Payroll Officer"** listed under People and self-service | The native test still asserts 29 presets, but only **28 are selectable**: the Payroll Officer preset is deliberately unavailable ("payroll never is", `addons/jakh_core/tests/test_access_setup_views.py:87-95`). Listing it implies payroll processing exists. | Keep "29" only if the owner accepts it; better "28 ready-to-use job titles". Remove Payroll Officer from the role list (the page already says payroll country requirements are scoped). |
| GCC | "Designer PDF export is not enabled in the current demonstration." | Still true in code (`jakh_designer/models/reporting.py:322` gate). Fine, but it reads as a weakness on a sales page. | Move to an FAQ: "Designer reports print as HTML and export CSV; PDF output is enabled per installation after acceptance." |
| Homepage and Platform card "Access, controls & integrations" | "…and **consent-based AI reviews**" | `docs/AI-REVIEW.md:293-301`: AI review is "not released, not on the demo"; the panel is hidden while the mode is off (default); no model call has ever run. A buyer who asks to see it cannot. | Remove the phrase now. Reintroduce only after checks-only review is switched on in the demo and checked live; mention a model provider only after a real run. |
| Roles page | "Phone entry for site receipts with a photo of the delivery note" | True, but it is the responsive web app, not a native or offline app. | Keep; never say "mobile app" or "works offline". |
| Homepage/Platform card | "reviewed P6 and Jisr inputs" | Evidenced as P6 / MS Project schedule import and approved source mappings; Jisr is only an approved labour-cost source for project cost, not payroll; live P6/Jisr transports are disabled (`jakh_core/excel_registry.py:287`, `jakh_operations/models/schedule_import.py`, `execution_controls.py:228`). "Reviewed inputs" is jargon. | "Import Primavera P6 or MS Project schedule progress, and labour cost from Jisr, through approved file mappings." No live connection claimed. |

Apart from the AI review phrase and the Payroll Officer listing, no unsupported tax,
e-invoicing, WPS, MFA, uptime, backup/RPO/RTO or security-certification claim was
found. The GCC page handles these carefully and should stay.

## 3. P1 — What the ERP really delivers vs what the site says

Status key: **Live** = deployed in the owner-confirmed R34 demo with live browser or
receipt evidence; **Deployed** = in R34 and its menus open live, but the full workflow
was proven only on a local/synthetic copy; **Off** = installed but not available to
users; **Pending** = source only (R35). The R34 receipt still records
`browser_acceptance_completed: false`, and live posting/payment controls were never
executed, so the site should describe what the product does, never certify outcomes.
Before publishing copy for a **Deployed** item, run one live walkthrough of it.

### 3a. Strong capabilities the site under-sells or omits

| Capability (status) | Evidence | On the website today | Suggested copy (EN) |
|---|---|---|---|
| **External portals** — owners answer certificates and variations; the **Engineer/consultant answers RFIs, codes submittals and inspects receipts and installations**; **suppliers quote, confirm availability and submit draft bills**; subcontractors apply for payment. External users see only explicitly granted projects (supplier and consultant: **Live**, R30/R31 View-as checks in EN/AR; owner/client and subcontractor sides: **Deployed** since r5, no recent live portal-side check) | `addons/jakh_portal/__manifest__.py` (20.0.3.0.2); `handover/external-portals-2026-11-12/`; R30 audit ran real Supplier/Consultant "View as" roles and denied access to an unassigned project, a supplier invoice attachment and the Data Centre (`handover/demo-report-coverage-2026-11-14/README.md`, `live-browser-checks.json`) | Only "Client portal" and "Subcontractor portal" on the Roles page; no supplier or consultant portal anywhere; no page | "**Bring the Engineer, suppliers and subcontractors into the same records.** The consultant answers RFIs, codes submittals and inspects deliveries and installations online. Suppliers send quotations, confirm availability and submit bills for your review. Subcontractors apply for payment against their agreement. Each external user sees only the projects you grant." |
| **Material lifecycle** — budget provenance (products, quantities, approved studies, rates, waste), approved quantity/location plans, receipt quality release, lot/serial installation, inspection/replacement history (**Deployed** in R28: "Material plans & approvals" and "Installation & exceptions" open live; the demo holds a 20-floor glazing plan of 800 windows with serials, a quality hold, an NCR, a replacement and scrap; tab-level flow checked locally) | `handover/material-lifecycle-2026-11-12/`, `handover/demo-readiness-2026-11-14/README.md`, `START-HERE.md` permanent product decisions (`requirements/material-lifecycle.json` still says `deployed:false`, which is stale since R28) | Procurement page stops at receipt / issue / return / supplier bill | "**From the BOQ quantity to the installed, inspected item.** Plan quantities by location, release deliveries only after a quality check, record the lot or serial number installed, and keep every inspection, rejection and replacement on the record — with the stock and accounting controls underneath." |
| **Implementation & Data Centre** — reviewed Excel workbooks, preview, corrections, review and atomic import, with role-based access; ordinary data entry stays available (library and workbook preparation **Live**: R30 checked 10 preparation controls and the EN/AR catalogue — 10 Excel, 4 specialist, 74 guided, 82 controlled entries; full preview → correct → review → all-or-nothing import **Deployed**, proven locally; no password or opening-balance import) | `handover/data-centre-2026-11-13/`; screenshot `handover/demo-report-coverage-2026-11-14/05-data-centre-en.png` | Not mentioned; Implementation page talks only about a generic "migration rehearsal" | "**Move from Excel without retyping.** Download the workbook, fill it in, preview every row, correct errors on screen, have a reviewer approve, then import it all at once — or not at all." |
| **Reports** (**Live**) — 78 report catalogue entries opened live without a runtime error in the R30 audit (95 defined in source, filtered by permission); the 16 that were empty are populated since R31. Includes Portfolio health, Project cost & forecast (CVR), Budget vs committed vs actual by cost type, BOQ & building cost, Cost ledger detail, Preliminaries recovery, Month-end cost history and pack, Earned value & S-curve, WIP schedule, project cash flow, rolling 13-week cash forecast, retention, advances/guarantees, supplier performance, data-quality exceptions and 22 plant/HR reports; English and Arabic PDFs for the main JAKH reports; Excel export for every user (audited). There is no standalone aged AR/AP report (only role-centre charts) | `handover/demo-report-coverage-2026-11-14/README.md` and `03-portfolio-health.png` | "Export CSV / print HTML"; one sample cost report; earned value named once on Roles | "**78 ready reports**, from portfolio health to CVR, earned value and month-end cost history — each one opens the records behind the figure." (re-count before publishing) |
| **Quality, HSE & document control** (**Live** menus) — controlled documents and revisions; drawing register with sheets tagged to BOQ items and superseded-revision warnings; inspections, NCRs, permits to work, incidents, risk assessments, corrective actions, snags; RFIs, submittals and ball-in-court; site diaries and site receipts with photos (responsive web, not a native app) | `addons/jakh_assurance/__manifest__.py` (20.0.2.3.0); `jakh_operations/models/drawings.py`; `jakh_portal/models/registers.py` | Mentioned as words in a card ("drawings, site diaries, quality, HSE") and Roles bullets | A dedicated page: "Inspections, NCRs, permits to work and corrective actions, linked to the project, the WBS and the consultant's response." |
| **AI connections (MCP)** — endpoint with OAuth/API key; AI apps such as Claude read JAKH *as the signed-in person* (read-only tools, plus draft-only Excel/Designer tools since r11), every call in the business audit; on the demo only leads may connect (**Deployed** since r8: OAuth endpoints checked live, full flow proven on a local copy; a real AI app on demo.jakh.net is still recorded as "Not yet") | `addons/jakh_mcp/__manifest__.py`; `docs/MCP.md`; `deploy/CURRENT-RELEASE.md:1145-1146` | Not mentioned | A genuine differentiator, but publish only after one real connection is recorded: "Ask your AI assistant about your projects. JAKH connects as you, within your permissions, and logs every question." |
| **AI review** — fixed checks in code, then an optional model summary of ranked risks, read-only, with consent, daily caps and designation limits (**Off**: provider defaults to "Off (checks only)"; `docs/AI-REVIEW.md:293-301` says no live model call has ever been made, "not released, not on the demo") | `addons/jakh_ai/access.py:46-52`; `docs/AI-REVIEW.md` | **"consent-based AI reviews"** on the homepage and Platform card | **Remove** the phrase until checks-only review is switched on in the demo and checked live (see §2). |
| **Meetings & recording** — native Discuss/calendar/video calls are live; JAKH recording (consent from every participant, scope, retention, legal hold) is installed but **Off**: no recording server, the demo refuses recording, transcription always off; R35 settings correction **Pending** | `addons/jakh_meeting/__manifest__.py`; `docs/MEETING-RECORDING.md` | Not mentioned | Do not market recording or transcripts. |
| **JAKH home, menu search, JAKH icons, readable top bar** (Live R32–R34) | `handover/search-icons-r32-2026-11-14/`, `module-icons-r33-…`, `app-icons-r34-…` | Screenshots predate them | Show them in new captures; "Find any screen by typing its name, in English or Arabic." |
| **"View as" role preview** — an administrator sees exactly what a designation or external party sees | Portfolio screenshot top bar; R30 audit used Supplier/Consultant View-as | Not mentioned | "Check what each job title will see before go-live." |
| **Documentation library** — **43** bilingual articles at R34 (the 43rd covers material/serial installation; `docs/DOCUMENTATION.md:10` still says 42) plus a permission-filtered screen/tab/field reference | `git show 1f44955:addons/jakh_core/data/documentation/handbook.json` (43 entries) | Yes (one block + tour stage 6) | Keep; add the number after one live check of the library. |
| **Approvals** — configurable multi-step rules, delegation, My Approvals and history across 20 document types (**Live** menus) | `jakh_core/models/approvals.py` | Mentioned generically | "Route 20 kinds of documents — requisitions, orders, certificates, variations and more — through your own approval steps, with delegation and a full history." |
| **Variations, change events, claims, guarantees, BOQ/contract revisions, WIP adjustments** (draft journals, posting stays manual) (**Live** menus) | `jakh_operations/models/change_control.py`, `contract_revision.py`, `wip_close.py` | Partly (variations, claims) | Name change events, guarantees and WIP on the Certificates and Cost pages. |
| **HR, timesheets and expenses** — employees, time off, attendance, WBS timesheets charged to project cost, expenses, skills, training & induction, onboarding/offboarding (**Live** menus). **No payroll, no WPS** | `jakh_resources`; `labour_costing.py:64`; `jakh_core/data/access_presets.xml:203-210` | Brief | Describe as "people and labour cost on the project", never as payroll. |
| **Plant, equipment & fleet**, fixed assets and workshop roles (Live since r14) | `website/AGENTS.md` plant section; `addons/jakh_resources` | Good section, buried in Procurement | Own page (§7). |
| **Estimate-to-commercial handover** (tender → BOQ study → quotation → contract → project → WBS budgets) | `addons/jakh_estimate`, `addons/jakh_workflow` | Well covered | Keep; it is the site's spine. |

### 3b. Covered accurately (keep)

BOQ resource build-ups and study versions; award handover into draft budgets with
separate release; WBS/cost codes/buildings; requisitions against budget; partial
receipts, issues and returns; measured certificates with retention and advance
recovery; owner variations; subcontract valuations; separate certificate, invoice,
posting and payment steps; budget/commitment/actual/forecast; plant bookings with the
100% capacity check, hour-meter servicing, repair parts at stock value, depreciation;
role designations; English/Arabic RTL; P6 schedule import; Designer forms, reports
and rules (rules start disabled).

### 3c. Not evidenced — must stay off the site

- Tax/VAT/e-invoicing or ZATCA compliance (the demo company uses the UAE chart and 5%
  VAT and there is a "VAT summary by return box" report, but localisation acceptance is
  only planned — gate GATE-04).
- Payroll processing and WPS files (not present; the Payroll Officer preset is a placeholder).
- Bank feeds, host-to-host or payment transport (only native payments/reconciliation).
- MFA as an enforced or accepted control.
- Uptime/SLA (99.5% gate planned), monitoring, load capacity (no load test).
- Backup/RPO/RTO promises: daily off-VM backups and per-release restore checks exist,
  but the 24-hour RPO is unaccepted and RTO is unmeasured (`deploy/MANAGED-SERVICE-POLICY.md`).
- Independent security review or penetration test.
- Native mobile app, offline use, OCR, scheduled report e-mail delivery (disabled).
- AI review (not released), meeting recording/transcripts (off), and any R35 behaviour
  until its owner-run receipt and live checks exist.
- Customer results, customer UAT or production acceptance, Saudi-specific localisation,
  data-residency acceptance.

## 4. P1 — Make the price an argument

Today "$10 USD per user per month · All apps included · Hosting separate" appears on
almost every page, but as a footnote. Nothing explains why that is unusual.

Suggested pricing-page lead (EN):

> **One price. Every app. $10 per user per month.**
> Estimating, projects, procurement, stores, plant, certificates, finance, portals,
> documentation and the Data Centre are all included. There are no modules to buy,
> no feature tiers and no app bundles. Google Cloud hosting is sized with you and paid
> directly to Google, so you see exactly what infrastructure costs.

Add two worked examples beside the calculator (arithmetic only, no competitor prices):
"25 office and site users → $250 per month"; "60 users → $600 per month".
Keep the existing honest lines about implementation and support being agreed in the
proposal. Do not invent a free trial, discount, minimum term or support inclusion.

## 5. P1 — Homepage hero and trust strip

Current hero: *"Connected projects. Clearer decisions."* — accurate but generic.
Current strip: "English & Arabic · Workspaces by role · All apps included · Site &
office, connected" — labels, not facts.

Hero options (EN; Arabic to be written by an Arabic editor using ERP terminology):

- **"From BOQ to final account — in English and Arabic."** Sub: "One contracting ERP
  for estimating, site, plant, certificates and finance, with supplier and consultant
  portals. $10 per user per month, every app included."
- **"Know what each project will really cost."** Sub: "Budgets, commitments, actuals and
  cost-to-complete, traced back to the BOQ, the delivery note and the certificate."

Trust strip of checkable product facts (re-verify each number before publishing):

- "28 ready-to-use job titles" (selectable presets; re-count on the live release)
- "43 bilingual how-to articles inside the product" (R34 handbook)
- "78 ready reports" (live R30 audit) and "20 document types with your own approval steps"
- "Supplier, subcontractor, consultant and client portals"
- "Excel import with preview and review" (Data Centre)
- "Arabic right-to-left screens"

## 6. P1 — Show the product moving

- There is no video anywhere on the site. A captioned 3 min 22 s walkthrough and an
  87 s promotional tour were produced on 3 November (`handover/walkthrough-2026-11-03/`),
  but they predate the readability redesign and R25–R34. Re-record a 60–90 s silent,
  captioned tour on R34 (EN with an Arabic segment) and a 3-minute "BOQ to final
  account" version. Host it on the site as a self-hosted MP4/WebM with a poster image
  so the CSP does not need a third-party player.
- The six-step product tour is a static screenshot carousel; five of its six images
  are the fixture screenshots above. Rebuild it with the new captures, eight stages
  (add portals and Data Centre) and a short caption per stage stating the decision the
  screen supports.

## 7. P1 — Pages and navigation

- Platform/homepage cards **People & their work**, **Access, controls & integrations**
  and **Studio & documentation** have no "Explore" link: the journey stops there.
- Plant, equipment and fleet is a section inside the Procurement page; it deserves its
  own route (it has strong, evidenced content).
- Proposed new EN/AR routes (each needs gateway route-map updates, sitemap, hreflang
  and tests per `website/README.md`): `/portals/`, `/data-migration/` (Data Centre),
  `/plant-equipment/`, `/quality-documents/` (diaries, snags, drawing register, HSE,
  consultant inspections), `/security-access/` (roles, company/project scoping, audit,
  approvals — evidence-only, no certification claims), `/whats-new/`.
- **"What's new" page**: the ERP shipped R25→R34 in five days. A dated, plain-language
  release log ("15 Nov — JAKH icons and menu search across the product") is the
  cheapest proof that a new vendor is active. Only list releases with an owner-confirmed
  live receipt; never describe pending R35 work as available.

## 8. P2 — Calls to action, enquiry path and demo access

What works: one consistent primary CTA ("Fill in the form"), a short form (name, work
email, company), a stated one-day reply, a 30-minute demo, privacy notice, honeypot,
truthful success/failure handling, ungated sample cost report and checklist.

What to improve:

- **Two near-identical forms** (homepage/demo vs contact) and two button labels ("Fill in
  the form", "Request a demo"). Use the outcome as the label: "Book a 30-minute demo".
- **Qualification**: add optional "Number of users" and "Country" (UAE / Saudi Arabia /
  other GCC / other). `server/enquiries.mjs` already validates optional phone, role and
  company size; adding fields keeps the private recipient and same-origin API intact.
- **Workflow list** in the form offers only the original five; add Plant & equipment,
  Portals, Data migration, HR & timesheets.
- **Demo access is a strong offer the site never describes.** Per `docs/DEMO-ACCESS.md`,
  after the qualification meeting the owner grants the lead their own sign-in from
  JAKH CRM for 1–14 days (extendable, revocable). The lead works as a Construction
  Director in a Dubai/AED sample company with about a year of connected history, and can
  "View as" 28 prepared job titles plus supplier, consultant, client and subcontractor
  portal personas. Data is shared and erased nightly at 02:00 UAE; outgoing email is off.
  Suggested demo-page copy: "**After a 30-minute call, explore JAKH yourself.** We give
  you your own sign-in to a sample contracting company for up to two weeks. Switch
  between job titles — estimator, QS, project manager, storekeeper, accountant — or see
  what a supplier or the consultant sees." (Owner to confirm the 14-day wording.)
- A further option for the owner: issue time-limited sample-workspace accounts
  automatically after a validated work-email enquiry. That is an ERP/CRM change, not
  website-only, and changes the qualification model.
- **Header "Sign in"** goes to the customer portal (`my.jakh.net/portal/`). This is an
  owner rule to preserve; just note that for prospects the more useful header action
  is the demo.

## 9. P2 — Trust signals available without inventing anything

- Real product facts (counts above), dated "What's new", the documentation library
  (link a public sample article or the screen reference), visible English/Arabic toggles.
- The honest "What we will and will not do" list on About is a genuine differentiator;
  surface a short version on the homepage.
- ~~Named founder with photo/LinkedIn~~: declined by the owner (15 November 2026). No owner
  name, photo, contact details, social links or personal biography on the website.
- Security & access page describing only evidenced controls: role presets, company and
  project scoping, approval sequences, separate certificate/invoice/posting/payment
  steps, lock dates, audit trail, external users limited to explicit grants, demo
  JSON-RPC/XML-RPC and database manager closed. MFA/2FA: Odoo's native TOTP and passkey
  modules are installed but are user opt-in, with no enforced policy and no identity
  acceptance, so `CLAUDE.md` forbids an MFA claim. At most "users can turn on two-step
  sign-in or passkeys" after one live check — owner decision.
- Do **not** add logos, testimonials, certifications, uptime or backup promises.

## 10. P2 — Search and discovery

- The pricing page already publishes the $10 `Offer` with a `UnitPriceSpecification`;
  other pages carry the `SoftwareApplication` without it, which is fine. Update its
  `featureList` and `screenshot` (portals, material lifecycle, Data Centre, plant).
- Ten guides per language, all from October. Add guides tied to the new features:
  "Supplier portal: let suppliers confirm availability and submit draft bills",
  "Material installation and consultant inspection", "Moving from Excel: import, preview
  and review", "Cost-value reconciliation (CVR) explained", "Earned value for
  contractors". Show visible publication dates.
- `robots.txt` (Cloudflare-managed block) disallows several AI crawlers and sets
  `ai-train=no`. That is a legitimate choice; the owner should decide whether AI search
  visibility (answer engines recommending ERPs) matters more than training opt-out, and
  configure Cloudflare accordingly.
- Open Graph image is shared across all pages; per-page images for workflow pages would
  improve link previews on LinkedIn/WhatsApp.

## 11. P2 — Arabic parity

Text parity is good: every EN page has an AR twin with identical heading and image
counts; terminology follows the ERP. Gaps:

- Only the homepage hero (`product-portfolio-ar-20261104.webp`) and the About dashboard
  have Arabic screenshots. The six workflow images and the product tour on Arabic pages
  show **English, left-to-right** screens. Arabic RTL is a headline differentiator, so
  Arabic pages should show Arabic screens.
- The Arabic demo sign-in page mixes in the English sentence "Demo accounts are given
  after a qualification meeting." (ERP-side `jakh_branding` login text, not the website).

## 12. Page-by-page notes

| Page | Keep | Change |
|---|---|---|
| Home | Lifecycle row; honest captions; form on page | Hero/strip (§5); new screenshots; add portals/Data Centre cards; "What we will and will not do" teaser |
| Platform | "What your team does / What the system produces / What it connects to" structure — excellent | New screenshots; better targets for three general cards; add Portals, Material lifecycle, Data Centre, Reports blocks |
| Solutions (5) | Worked examples (15% markup ≠ 15% margin; 80 received ≠ 80 consumed) are the best content on the site | Procurement: add quality release, lot/serial installation, consultant inspection, supplier portal. Certificates: subcontractor/consultant portal. Cost: name CVR, earned value/S-curve, preliminaries recovery, month-end history, portfolio health |
| Product tour | Ungated; sample cost report and CSV | New images; 8 stages; video |
| Roles | Job-title model; role groups; plant roles | Re-count presets and drop Payroll Officer (§2); add supplier and consultant portal users; add "View as" role preview if the owner wants it shown |
| Pricing | Calculator; hosting separation; honest FAQ | §4 lead and examples |
| Implementation | Four-step plan; honest scope language | Add the Data Centre (Excel templates, preview, corrections, review, atomic import) and guided set-up — this answers "three months?" with a concrete tool |
| GCC | Careful scoping, official references | Title/positioning decision (§2); reframe PDF note |
| About | Founder story; "will and will not do" | §2 wording. The founder stays anonymous (owner decision) |
| Resources | Ten substantial guides, distinct covers, ungated checklist | New guides (§10); dates |
| Demo / Contact | Short forms, one-day reply | §8 |

## 13. Implementation notes for whoever builds this

- Website-only release; follow `deploy/release/` website controller and the
  `website/README.md` validation (`npm ci && npm run build && node --test …`), then the
  gateway route build/tests if routes change.
- Retain the R13 main JS/CSS hashed assets before the next client change (AGENTS.md
  pattern); never overwrite existing `/assets/*` names.
- New images and any video must be same-origin to satisfy `tests/security-headers.test.mjs`.
- Every number on the site must be re-verified against the then-current live release
  receipt; record the source in the website handover.
- Arabic copy must be written/reviewed in Arabic, using the ERP's own terms
  (e.g. "الآليات والمعدات" for plant).

## Stale internal records to fix before copy draws on them

Not changed by this review (other sessions own these files):

- `requirements/material-lifecycle.json`, `external-portals.json`, `data-centre.json`
  still say `deployed: false` although R28 deployed them.
- `docs/DOCUMENTATION.md:10` says 42 articles; the R34 handbook has 43.
- `README.md` mentions "recording and transcript workflows"; recording is off and
  transcription always off.
- `website/src/release-status.js` `DESIGNATION_PRESET_COUNT = 29` counts the Payroll
  Officer placeholder.
- Workspace `CLAUDE.md` describes the website as R6 / 56 pages / 114 redirects.

## Not checked

- No enquiry was submitted (per README, no genuine enquiry is needed for validation).
- Signed-in demo screens were not opened by this review; screenshots referenced from
  handovers were captured by earlier sessions. Capability statuses come from repository
  evidence (receipts, handovers, source) read on 15 November, not from new live checks.
- Page speed/Lighthouse and Cloudflare analytics were not measured.
