# Prototype Instructions

Run the local server yourself and open the preview in the browser available to this environment. Do not give the user server-start instructions when you can run it.

Before making substantial visual changes, use the Product Design plugin's `get-context` skill when the visual source is unclear or no longer matches the current goal. When the user gives durable prototype-specific design feedback, preferences, or decisions, record them in `AGENTS.md`.

When implementing from a selected generated mock, treat that image as the source of truth for layout, component anatomy, density, spacing, color, typography, visible content, and hierarchy.

Build app UI in `src/`. Keep `.openai/hosting.json`, `worker/index.js`, `scripts/prepare-sites-build.mjs`, and `tests/sites-worker.test.mjs` intact so the same local prototype can be handed to Sites. Before a Sites handoff, run `npm run build` and `npm run test:sites`; the build must leave `dist/client/index.html`, `dist/server/index.js`, and `dist/.openai/hosting.json`.

## Selected JAKH ERP target
- User selected the SECOND displayed Option 2 image: ~/.codex/generated_images/01a145dd-6e93-7c53-978c-da33d663306e/exec-ab051e9b-5334-420a-91b9-164369eebbfa.png.
- Faithful white/teal centered hero, illustrative project dashboard, lifecycle row. English/Arabic with RTL.
- Keep site lean; no invented pricing, testimonials, customer counts, compliance or installs. Dashboard uses labelled sample data.
- Since R9, Sign in links to the customer portal https://my.jakh.net/portal/ (see "Sign-in links" below); the former https://jakh.net/web/login?login_version=20261016-csrf2 link is gone. Contact/demo enquiries require private server-side SMTP; do not expose recipient address in public assets and do not claim sent unless SMTP accepts it.
- This is a local review prototype. Do not deploy without user instruction. Root requests production-ready robots/sitemap metadata for the separate public host routes; no production SEO changes are applied here.

## Product-detail feedback (2026-10-16)
- The website is now published with user authorization. Routine improvements to this authorized release may be deployed while preserving the private ERP and rollback path.
- Each module must explain concrete business value and show substantive workflow snapshots, not a one-line teaser. Cover all eight modules in English and Arabic, including Reports and Settings.
- Use clearly labelled illustrative sample data grounded in implemented source capabilities; never publish private business records. Keep rich module previews loaded on demand to preserve initial page speed.

## Website direction feedback (2026-10-17)
- User rejects the current long one-page product exploration pattern and its up/down section jumps. They want proper dedicated pages and a clearer commercial website.
- User clarified that “vlogs” meant written blog articles for Google discovery. A phased plan was requested; no replacement visual direction has been selected yet.
- Preserve existing source as the starting point until a new visual target and page architecture are selected. The earlier Option 2 mock describes the existing design, not an accepted future redesign.

## Selected replacement concept (2026-10-17)
- The user selected the FIRST DISPLAYED new concept, Connected Contractor: ~/.codex/generated_images/01a145dd-6e93-7c53-978c-da33d663306e/exec-bda6ccd6-6598-4a5f-9c3c-9edc8aa68486.png.
- This exact image is the visual source for the replacement: asymmetric white/teal construction-photo hero with a real dashboard on the right, five genuinely linked workflow pages, sales-order evidence, practical guides, dark CTA and restrained footer.
- Use genuine separate locale-prefixed pages, equivalent-page language links and per-route SSR/hydration; the earlier Option 2 remains historical only.
- Keep the existing private enquiry API contract and exact native login. Use authentic fictional-data product screenshots, no invented customers, results, pricing or editorial identities. Record actual article publication dates when the articles are launched.

## New website concepts (2026-10-17)
- Three fresh concepts were displayed independently. The user selected the first displayed new concept (Connected Contractor), explicitly superseding the earlier historical Option 2.
- Displayed order: 1 = exec-bda6ccd6-6598-4a5f-9c3c-9edc8aa68486.png; 2 = exec-8be34806-ed22-4195-80f0-3489ac160137.png; 3 = exec-5a6dc5cf-b6c7-4915-a64d-65d367727fef.png, under ~/.codex/generated_images/01a145dd-6e93-7c53-978c-da33d663306e/.
- Concepts use actual fictional live ERP dashboard and sales-order evidence. Generated UI is a visual reference; implementation must embed the real screenshots and preserve truthful copy.
- Article cards need distinct covers relevant to each topic. Choose covers by article identity, preserving the same cover across English/Arabic and related-guide lists; do not rotate two generic photographs by card position.
- Desktop top navigation opens its dropdown when the mouse enters the label or arrow. Keep the dropdown usable while moving into it; retain touch click controls, keyboard disclosure/Escape and focus handling in English and Arabic.
- The routing foundation in scripts/site-routes.mjs and page-content.mjs defines 36 canonical EN/AR routes and per-page hydration. App and renderPage are now wired to substantive per-route templates; responsive implementation and browser design QA use the selected first concept. Full build and validation must pass before deployment.

## Buyer clarity feedback (2026-10-17)
- Replace abstract ERP promises with contractor outcomes: estimate-to-budget handover, late cost overruns, unbilled variations, retention, certificates and subcontract payments. Label worked examples as fictional.
- Public research must include an ungated product tour and sample report. Demo and Contact forms serve distinct purposes; optional phone, role and company size qualify demo requests. Keep the Website honeypot visually hidden and out of accessibility navigation.
- User confirms replies within one day, 30-minute demonstrations and an indicative approximately three-month implementation subject to complexity/scope. Annual support is30%ofsoftwarelicencevalue; do not invent licence prices or SLA targets. Supporthours/severitytargets belong inagreedproposal.
- User has no public address or booking URL and requests form-based demo/contact. Do not invent these details or display the receiving email.
- Regional copy must distinguish demonstrated EN/AR RTL/project controls from country tax/e-invoicing/WPS/Arabic-print/currency requirements that need scoping and acceptance. No unsupported compliance badge.
- Add practical implementation/security/data-migration details, privacy/terms, footertrust, reciprocalhreflang, socialpreview, truthfulSoftwareApplication schema, informativeimagealt and ten substantial localized guides with distincttopiccovers.

## Platform depth and copy feedback (2026-10-17)
- Use supported contractor vocabulary visibly and naturally: BOQ, interim certificates, retention, variation orders, progress billing, subcontractor payments and cost-to-complete. Keep certification, invoicing, posting and payment states distinct.
- Platform must explain the user task, system output and related downstream records for each workflow, with actual fictional-data ERP screenshots and links to dedicated detail pages. Retain the existing six-stage click-through tour.
- Give Home, Platform, Implementation and individual workflows specific outcomes and relevant next actions. Do not repeat a generic closing block across these pages.
- Explain Designer with practical examples of form fields, report columns/filters and follow-up tasks. Avoid unexplained phrases such as "bounded activities" and do not imply automatic approval, bank transfer or posting.

## Whole-site subscription revision (2026-10-18)
- Preserve the selected Connected Contractor design and current native ERP boundaries. This task fixes the existing whole website, not a new visual direction.
- Owner confirms the software subscription is $7 USD per user per month, all apps included. This supersedes legacy licence-based software pricing. No app tiers or invented annual billing/discounts/trial/cancellation/minimum-seat claims.
- Hosting is on Google Cloud. Requirements and cost are discussed per project and hosting is paid directly to Google, not JAKH. Clearly separate software subscription from hosting.
- JAKH has no customers yet. Use actual product evidence and labelled demo data; do not invent customers, pilots, logos, results or company biographies.
- Phone, business email and address will be provided later. Omit those blocks for now and preserve working form-based contact.
- Existing one-day replies, 30-minute demos and indicative ~three-month implementation were previously owner-confirmed in the source conversation; preserve with appropriate scope qualification unless owner updates them.
- Ongoing support inclusion and implementation charges remain unconfirmed. Remove the legacy 30%-of-licence support statement from this subscription revision without implying included/free support or implementation.
- Add equivalent Pricing and About pages, update navigation/metadata, simplify demo intake, make the educational checklist ungated, and fix the confirmed heading/image overlap and mobile text readability. Keep all ten existing substantive guides and their distinct covers.

## Trust strip, roles page and founder About (2026-10-23, local review only)
- Owner asked for three improvements, built locally and not deployed: a homepage trust strip of checkable product facts (replacing the old two-item proof strip), a new EN/AR "For every role" page (`/en/roles/`, `/ar/roles/`, 58 pages / 118 redirects), and a founder-led About page.
- Role groups use the real designation presets in `jakh_core`/`jakh_resources` (27). Capabilities prepared in ERP r5 but not hosted (portals, phone site receipts, snags, drawing register, guided set-up, role workspaces) carry a "Next release" badge controlled by `NEXT_RELEASE_LIVE` in `src/release-status.js`; flip it only after r5 is live and checked.
- Founder name, title, photo, story and background come only from the owner (`src/about-founder.js`). Never write or guess them. While any field is missing the About page shows amber "Owner to provide" boxes and a test stays TODO: do not deploy in that state.
- The About page now states plainly that JAKH is new and working with its first contracting teams, plus a "what we will and will not do" list. Owner should confirm this wording before release.
- Founder details supplied by the owner on 23 October 2026: name shown as "JAKH", title Founder & CEO, 16 years in construction software and AI, and the reason for building JAKH (expensive, complex, hard-to-implement ERP). Claude edited the wording for tone at the owner's request and removed the owner's "most affordable/most functional" superlatives as unverifiable claims; the facts were kept. No photo yet.
- R7 went live on 23 October 2026. ERP r5 (portals, phone site entry, snags, drawing register, guided set-up, role workspaces) went live on 22 October, so `NEXT_RELEASE_LIVE` is now true and the "Next release" badges are gone (prepared as website release R8). The R7 main JS/CSS are retained in `public/assets` and `deploy/retained-assets.json`.
- R8 went live at 23:43 UTC on 22 October 2026 (03:43 UAE on 23 October). Before the next website release, retain the R8 main JS (`index-DqmqCCtB.js` and its sidecars) as R7 was.

## Sign-in links (owner, 23 October 2026; live as website release R9)
- JAKH CRM now runs at `ops.jakh.net` and its customer portal at `my.jakh.net`; the ops ERP was retired and jakh.net is becoming website-only (its ERP paths forward to `demo.jakh.net`).
- Header and mobile **Sign in** (and the contact page's sign-in link) go to the customer portal `https://my.jakh.net/portal/`. **Request a demo** stays the main demo button.
- The footer keeps two small links next to each other: **OPS sign in** → `https://ops.jakh.net/` (JAKH CRM, for the owner's convenience) and **DEMO sign in** → `https://demo.jakh.net/web/login` (for leads given a demo account after a qualification meeting). Arabic: "تسجيل دخول OPS" and "تسجيل دخول DEMO".
- The links live in `SIGN_IN_HREFS` (`scripts/site-routes.mjs`); `server/index.mjs` refuses a build whose route manifest carries other values. The old `/web/login?login_version=20261016-csrf2` link is gone from the pages; the path itself keeps forwarding to the demo for old bookmarks.
- R8's main JS (`index-DqmqCCtB.js` and sidecars) is now a retained asset. Before the next website release, retain R9's main JS/CSS the same way.

## Security headers (inspection of 24 October 2026; website release R11 live since 05:19 UTC)
- `server/index.mjs` sends a content security policy for the site's own files (`PAGE_POLICY`), a no-script one for the printable downloads (`DOWNLOAD_POLICY`), `X-Frame-Options: DENY`, a `Permissions-Policy` and `Cross-Origin-Opener-Policy`. The gateway sends HSTS, nosniff and the referrer policy; the server does not repeat them.
- Keep pages free of inline scripts, inline styles, event-handler attributes and files from other sites: `tests/security-headers.test.mjs` fails otherwise. A new external font, script, image or analytics service needs a reviewed policy change in `server/index.mjs` and `deploy/release/website_release.py` together.
- Cloudflare adds its Web Analytics beacon (`static.cloudflareinsights.com`) to every HTML answer for browsers. It is not in the build and `curl` does not get it. R10 blocked it and the visitor statistics stopped; R11 allows exactly that script and its report address (`CLOUDFLARE_ANALYTICS`). After any header change, load the live site in a real browser and read the console.
- R10 changes only the server: its client build is R9's byte for byte. R9's main JS/CSS (`index-CbCjLe-N.js`, `index-i5DtSepX.css` and sidecars, served by R9 to R11) are retained in `public/assets` and `deploy/retained-assets.json` for R12, byte-identical to what jakh.net served (rebuilt from `528229d` and compared).
- R12 went live at 15:59 UTC on 30 October 2026 and changed the client: its main JS/CSS are `index-DF0QcrTV.js` and `index-se5vPspt.css` (with sidecars). Retain them the same way before the next release that changes the client.
- R9 went live at 18:38 UTC on 23 October 2026 (22:38 UAE). Its main JS/CSS to retain next are `index-CbCjLe-N.js` and `index-i5DtSepX.css` (with their sidecars).

## Plant, equipment and fleet section (owner request, 26 October 2026; updated for ERP r14, live as website R12 on 30 October 2026)
- A "Plant, equipment and fleet" section (`src/plant-experience.jsx`, id `plant`) sits on the Procurement & site workflow page after the worked example, with a jump link under the intro's demo button. It is a section, not a new route: still 58 pages and 118 redirects, no gateway change.
- Every claim matches ERP r14 (live 30 October 2026): plant booking to project/WBS with the 100% capacity check and the breakdown/archived-machine check, actual cost accepted before posting, native Maintenance and Fleet, hour-meter readings and servicing by hours, repair parts issued by stores at stock value, the fixed asset register with straight-line depreciation and disposal, and the Plant & Equipment Manager role centre and its reminders. Four cards in a 2×2 grid. No figures and no screenshot yet; a real plant workspace screenshot from the demo would strengthen it.
- The closing "not in the standard set-up" line now names only off-hire dates for hired-in plant (depreciation, repair parts and hour-meter servicing arrived in ERP r14). It is deliberate honesty; the owner may remove it.
- The roles page "Procurement, stores and plant" group gained the task "Book plant to projects and follow maintenance and vehicles".
- The Arabic for plant follows the ERP's term "الآليات والمعدات" (role title "مدير الآليات والمعدات"), not "المعدات والآليات".
- ERP r14 (live 30 October 2026) added three plant designations and retired the Financial Controller. Website R12 follows: `DESIGNATION_PRESET_COUNT` is 29, the roles page lists Workshop Supervisor, Maintenance Technician and Fleet Coordinator under "Procurement, stores and plant" (with a workshop task), and the leadership group lists the CFO (with a lock-dates task) but no Financial Controller.

## Owner-directed website rebuild (4 November 2026)
- Rebuild the public English/Arabic site around the current ERP with a simple, friendly teal/white system, clear workflow navigation and genuine product screenshots. The owner explicitly permits redesign; previous concept selection is historical.
- Software is now **USD 10 per user per month**, all apps included. This supersedes USD 7. Keep hosting separate, paid directly to Google, and do not invent support/implementation inclusions.
- Preserve the existing header Sign in button and the exact portal, OPS and DEMO destinations in SIGN_IN_HREFS. Keep Sign in visible on mobile too.
- Make “Fill in the form” / “عبّئ النموذج” prominent. The homepage has the existing enquiry form; dedicated demo/contact pages remain. Preserve the existing same-origin API and private OPS CRM intake, not a new browser redirect to an OPS login.
- Use versioned optimized images of fictional records from the current product preview. Do not overwrite immutable prior public assets or imply the hosted ERP was upgraded by a website release.

## Website R14: follow the live R34 ERP (owner, 15 November 2026; live since 16:03 UTC, see handover/website-r14-2026-11-15/live-result-summary.json)
- Source: `handover/website-value-review-2026-11-15/README.md`. The owner chose all fixes plus new pages, UAE-first positioning, the reworded About line and fresh screenshots from the live demo (the owner signs in; agents never type passwords).
- Ten new EN/AR routes (68 pages, 138 redirects): `/portals/`, `/data-migration/`, `/plant-equipment/`, `/quality-documents/`, `/whats-new/`. Content lives in `src/capability-pages.jsx`. The plant section moved from the Procurement & site page to `/plant-equipment/`; that page now has a material-lifecycle section instead.
- Removed claims: "consent-based AI reviews" (AI review is not released on the demo and has never run a model) and the "Payroll Officer" job title (a placeholder preset; JAKH does not run payroll). `DESIGNATION_PRESET_COUNT` is 28 (selectable presets).
- Positioning: titles, hero and About say UAE; Saudi Arabia and other GCC countries are "reviewed per project" on the regional page. About says "We are choosing our first contracting teams."
- What's new (`RELEASE_NOTES`) lists only owner-confirmed live releases with their UAE dates. Never add a prepared, rehearsed or pending release (for example R35) before its owner receipt.
- Demo page describes the post-call demo access from `docs/DEMO-ACCESS.md` (own sign-in for up to two weeks, View as job titles and portal users, nightly reset, no outgoing e-mail). The demo form adds optional Country (added to the message text) and Company size (the server's existing `companySize`).
- After any ERP release that changes visible screens, review the website screenshots and re-capture any that no longer match. Retain the currently served main JS/CSS (R13: `index-q6Iic1z3.js`, `index-QhAqBmuo.css`, `vendor-DWz1WngH.js`) before the next client change, as done here.

## No personal information about the owner (owner, 15 November 2026)
- The owner said: "i don't want personal info to be shared about me". Never add the owner's name, photo, e-mail, phone, LinkedIn or other social links, or a personal biography anywhere on the website, including meta/Open Graph tags, structured data, alt text and footers. The About page founder stays anonymous ("JAKH — Founder & CEO"). Do not suggest a named founder again.
- The private enquiry recipient and SMTP settings stay out of the source and the pages, as before.
- Website R14 scan (15 November 2026): source, the built EN/AR pages and the live R13 pages had no owner name, handle, personal e-mail, phone, photo or social link. Matches were only code (a "founder-photo-placeholder" class, a `tel` input type) and synthetic test values in `server/enquiries.test.mjs`. Old laptop image paths in this file were shortened to `~/`.
- AI and MCP (owner requests, 15 November 2026): the Platform page's "AI, within your permissions" section (`AiSection` in `src/capability-pages.jsx`) labels AI connections (MCP) "Available · set up with you" and, since website R15, AI review "Released · checks only" (ERP R38, live 15 November 2026 12:09 UTC: fixed checks, no model call, nothing leaves the system, read-only, off until a company administrator switches it on). The AI summary from a connected provider is not live: describe it only as optional, set up later with the customer. Do not say AI review can be tried on the demo until the owner confirms the demo switch is on. The homepage shows AI only as one fact tile (owner wording: value plus MCP) linking to `/platform/#ai`; the owner removed the homepage AI box.
- Screenshots (website R15, owner: "the screenshots used in the website are very low quality, fix them"): every product image is named in `src/screens.js` and rendered through `screenImage(name, locale)` (1x 1280 px and 2x 2560 px WebP in `srcset`, `sizes`, intrinsic 1280x800, Arabic twin on Arabic pages). CSS never shows a screenshot wider than 1280 CSS px. Capture with `scripts/capture-demo-screens.mjs` (Chrome DevTools, 1280x800 at device scale 2; the owner signs in to the capture window) and encode with `scripts/encode-screens.py`; the in-app browser caps captures at 800 px and must not be used for finals. The R14 (800 px) and 4 November images are retained files only. Since ERP R39 (16 November 2026) company 1 is "Sandstone Fit-Out LLC" and company 2 "Sandstone Contracting LLC", pinned by the ERP startup guard and kept by the nightly golden copy: never rename the demo companies by hand. Never capture the company switcher list.
- User packs (owner decisions, 15 November 2026; supersede the flat $10 offer): four rates, $12, $10, $8, $6: up to 10 users at $12 per user; Team 25 users $250 ($10); Company 100 users $800 ($8); Group 250 users $1,500 ($6) per month; more than 250 users priced on request. Every app in every pack; extra users cost the pack's per-user rate and the cheaper total applies. Logic and tests: `scripts/commercial-offer.mjs`, `tests/subscription.test.mjs`. Do not add annual discounts, free portal users or price locks without the owner's decision.
- OPS (JAKH CRM at ops.jakh.net) mirrors these packs from `scripts/commercial-offer.mjs` at `4db34ff`, and a test compares the two. Do not change the pack figures or rules without telling the coordinating session and updating OPS in the same change. Publish website R14 only after the OPS pack-pricing update is live.

## Website R15 (owner requests, 15 November 2026; live since 16 November 2026 09:42 UTC, see handover/website-r15-2026-11-15/live-result-summary.json)
- Homepage: five short sections (owner: "too long, redesign it based on best practice for ERP softwares"): hero with
  "Request a demo" and "See pricing" plus one product visual; a strip of checkable facts (28 pre-made user access
  rights, 70+ reports, the four portals, easy migration with row-by-row checks, AI + MCP); four outcome pillars that
  link to the solution pages with an "Also included" line; the user-pack pricing teaser (figures only from
  `scripts/commercial-offer.mjs`); one closing call to action. No form on the homepage: the buttons open the demo form.
  Keep it short; move detail to subpages instead of adding sections.
- Multi-company (owner request): `CompaniesSection` on the Platform page (`#companies`), linked from the homepage.
  Claims follow the native multi-company tests only; no consolidation, inter-company billing or per-company pricing.
- Footer: only About, Privacy and Website terms; every other page is in the top menus (owner request).
- Retain R15's main JS/CSS and vendor chunk (`index-DMIeF8x9.js`, `index-BbpcCcL_.css`, `vendor-CMOCQTWn.js`, live since 16 November) before the next client change, as R15 retained R14's
  (`index-Xl8FRfep.js`, `index-DHP8PjBN.css`, `vendor-DTvA2nfd.js`, fetched from jakh.net with their .gz).

## No pricing; people, payroll, WPS and Saudi where they belong (owner, 22 November 2026; website R17, not live)
- The owner said: "hide pricing from the website fully, not to be mentioned anywhere". This supersedes every earlier
  pricing note in this file for the website (the $12 to $6 packs, "See pricing", the pricing teaser, the footer price
  line, the pricing schema). Removed: the Pricing pages and menu item, calculator, FAQ, price lines on the demo,
  contact, article and tour pages, the footer line, the homepage teaser, the terms figures and the offer metadata.
  `/en/pricing*` and `/ar/pricing*` forward to the demo request page, so no gateway route is removed. "Price" in guides and product copy means the contractor's BOQ and supplier prices and stays.
- `scripts/commercial-offer.mjs` is kept unchanged: OPS (`crm/tests/pricing.test.mjs`) checks its packs against it.
  Nothing in `src/` may import it. `tests/subscription.test.mjs` fails if any built page, download or metadata shows
  a price, a pack or a pricing link. Older retained bundles in `public/assets` still contain the old figures; they
  are unlinked and kept only for cached pages.
- The owner asked to promote what the prepared ERP R47 has that the website lacks, then (same day): "do not add them
  as what is new, i don't have any clients yet, put everything where it belongs, no new or old category, also, add
  WPS, even if it's not yet live, I am working on it and I don't want to do the website again in a day or two".
  So R44 to R47 features are ordinary product content with NO "new", "coming" or "Next release" label, and payroll
  and the WPS salary file are listed although they are not on the demo yet (owner's instruction; do not re-add a
  label or a "not included yet" line). Where they live: `PEOPLE_AREAS` in `src/capability-pages.jsx` (the People &
  payroll page `/people-payroll/` and the homepage "People and payroll" teaser in the old pricing slot), the roles page people,
  supply and finance tasks, vehicle costs on the plant page, and the UAE requirements "Payroll, WPS and planning"
  card. What's new keeps only its dated live notes; do not add a "coming" block there.
- Saudi Arabia page (owner: "saudi page is missing, while the Erp supports it"): `/en/saudi-arabia/`,
  `/ar/saudi-arabia/` (kind `saudi`, content `buyerContent[locale].saudi`, in the Platform menu): SAR, Saudi chart,
  15% VAT, Qiwa and Nitaqat records, Saudi leave defaults, UAE and Saudi companies together. ZATCA Fatoora, GOSI and
  Mudad are "set up with you", never claimed as a live connection.
- Platform page redesign (owner: "Yes, do it"): a hub. `PlatformHub` links to the page's blocks and to the pages
  with the detail; the five workflows share one tabbed block (`platform-modules.jsx`: every panel stays in the
  HTML, collapsed with `hidden`); about 8,500 px instead of 13,000. Keep it a hub: new detail goes on its own page.
- AI page (owner: "same for AI, WITHIN YOUR PERMISSIONS, make it more detailed and invest in it"): `/ai/`,
  `src/ai-experience.jsx`, following `docs/MCP.md` and `docs/AI-REVIEW.md`: principles, connecting in four steps,
  example questions, what it reads and never sees, drafts through the import check, the review's fixed checks,
  administrator controls and what AI does not do. The Platform page keeps a short `#ai` block; the homepage AI tile
  opens `/ai/`. Still true: no model call in AI review, the AI summary is optional and later, no accuracy claim,
  and do not say AI review can be tried on the demo until the owner confirms the demo switch is on.
- 72 pages, 152 redirects. "Other missing features" (bank guarantees, cash forecast, claims, tender register, plant
  hire, tool custody, two-step sign-in, scheduled reports and more) were added to their workflow, plant, roles and
  platform content from a source comparison; an attendance kiosk and UBL e-invoice files were only inferred and
  are not on the site.
- Hosting wording no longer mentions cost: "arranged directly with Google".
- Prepared as website R17 on `work/website-r17-no-pricing-2026-11-22`, built on the live R16 source (R16 is the SEO
  navigation release of 18 November, live from `work/website-seo-2026-11-18`). R16's main JS/CSS and vendor chunk
  (`index-B0GVp4EO.js`, `index-BbpcCcL_.css`, `vendor-CMOCQTWn.js`) are retained. Owner steps:
  `handover/website-r17-2026-11-22/README.md`. Before the next client change after R17, retain R17's main JS/CSS.


## Pricing is back (owner, 27 November 2026)

"i changed my mind, return the pricing to the website" reverses the 22 November no-pricing decision. Website R18 restores the R16 pricing (pages, menu, homepage teaser, footer line, demo/contact/guide/tour price lines, subscription terms, offer metadata) and keeps all R17 pages. Packs come only from `scripts/commercial-offer.mjs`. A demo library is planned by the owner (not yet built): place it beside the Product tour. See `handover/website-r18-2026-11-27/README.md`.

## Search and sharing (website R21, live since 1 December 2026 12:22 UTC)
- Every page declares the site icon (`SITE_ICONS` in `scripts/page-seo.mjs`: `/assets/jakh-icon.svg`, 192 px PNG, 180 px Apple icon). Keep it; `tests/seo-r21.test.mjs` checks it.
- Each guide shares its own 1200 x 630 PNG (`/assets/share-<guide>.png`). A new guide needs its cover in `src/guide-covers.js` and `node scripts/render-site-images.mjs` (needs a local Playwright), then commit the PNG.
- Breadcrumb data uses the visible labels (Home, Resources, Solutions), not page titles. Every guide must be linked from a solution page (`articleSlugs` in `scripts/content/workflows.json`), and no page may skip a heading level; use a `visually-hidden` H2 where a section has no visible one.
- The owner approved eight shorter titles on 1 December 2026; keep titles short enough for Google (about 60 characters with "| JAKH ERP").
- Before the next client change after R21, retain R21's main JS/CSS (`index-D_ucrk4_.js`, `index-D-gwW7X9.css`) as R21 retained R20's (`index-oKxDbi29.js`, `index-DYNbQW_8.css`).

## Referral partner programme (owner, 3 December 2026; website R23, prepared)
- Owner's rules: 20% of the first year's subscription (ARR) after discount, VAT excluded, nothing on implementation or
  set-up; paid after the customer has fully paid its first year; bank transfer, bank fees on the partner; anyone may
  join (freelancer or company); referrals registered through a form; a short, polite partner agreement.
- Pages `/en|ar/partners/` and `/en|ar/partners/agreement/` (`src/partner-experience.jsx`); 76 pages, 160 redirects.
  The worked example comes from `USER_PACKS` (never type a figure). The agreement has a version
  (`PARTNER_AGREEMENT_VERSION` in `src/enquiry-client.mjs`); a wording change is a new version and date.
- Claude's own proposals on the page (owner to confirm): 6-month referral protection, payment within 30 days in USD,
  30 days' notice of changes, UAE law. Reselling is not offered.
- Forms use `/api/enquiries` types `partner` and `referral`; OPS must know them first (it does from this OPS update).
- The footer now has About, Partner programme, Privacy and Website terms (placement proposed to the owner on 3 December 2026; move it if the owner prefers).
- Since R23 the enquiry inbox is the new JAKH mailbox, set privately on the VM (`deploy/release/website_inbox.py`);
  never show it on the site. R23's main JS/CSS must be retained before the next client change.

## Website assistant "Ask JAKH" (owner, 3 December 2026; R23 prepared)
- Current owner choice: topics → questions → approved answers; typing suggests questions, never guesses an answer.
  Optional free AI is explicit: the visitor clicks “Ask free AI”, sending that question to Cloudflare.
- `src/chat-faq.js` contains bilingual answers grounded in public website content, prices from the commercial module.
  The menu and matching run only in the browser, always work without credentials, and incur no AI API charges.
- AI uses only Cloudflare Workers Free, fixed `@cf/meta/llama-3.3-70b-instruct-fp8-fast`, via built-in fetch.
  No Anthropic SDK, alternate model, retries or paid fallback. Provider 429 pauses AI until next UTC day.
  A local cap of at most 30 AI answers/day and 20 questions/visitor/15 minutes limits abuse; provider quota is the
  cross-restart free-plan hard limit. Never promise zero cost on a Workers Paid account.
- Activation requires CHAT_AI_ENABLED=true, CLOUDFLARE_WORKERS_FREE=true, CLOUDFLARE_ACCOUNT_ID and private
  CLOUDFLARE_AI_TOKEN. The operator must verify Workers Free without paid Workers/prepaid AI Gateway credits.
  The activation helper records that operator verification; it does not independently query billing.
- Context builder reads public built English pages and approved bilingual FAQ answers ONLY. Never send the private
  ERP handbook to Cloudflare. PUBLIC_WEBSITE_FAQ_ONLY_V1 marks the new context; older context is rejected.
  Retrieval selects at most 6,000 source characters; output is capped at 384 tokens. Server stores no conversation.
- Privacy notice names Cloudflare and explains the explicit AI action. Questions/suggestions stay local otherwise.
  The current chat is in sessionStorage and resets with the tab or Start again.
- Maintain bilingual safe links, text-only rendering and accurate prices. Test English/Arabic and 390 px layout.
- Agreement 1.1: commission is 20% of first-year subscription fees actually received, after discounts and excluding
  VAT/other taxes and the listed service fees. Full first-year payment is required before commission is payable.
  JAKH reviews referral eligibility; submitting a company name alone does not reserve it.

- Owner wording, 3 December 2026: headline says «عمولة 20% من اشتراكها» / “20% commission on their subscription”. Keep first-year-only details explicit in commission terms and agreement, with a visible terms link beside the offer.

## Ask JAKH workflow and answer view (owner, 3 December 2026)

- Use a short header and show the current question and answer with an explicit All topics control. Once a
  question is selected, hide the previous question list and do not add a “More in this topic” section.
- The assistant covers the ERP's functional areas as well as demo, pricing and partners. Public bilingual
  workflow summaries map to maintained ERP Documentation articles. Only the public summaries may be
  included in the optional Workers AI context. The private handbook and permission-filtered screen references
  remain in the ERP. Keep demo requests on the demo path and commission on the approved partner terms.

- Every ERP chatbot guide link should open the exact workflow procedure in the active language. Keep guide fragments stable and verify their content in the built HTML.

## Company name, customer hosting and search terms (owner, 15 December 2026; website R31, prepared)
- Owner: "Company name JAKH enterprises". The organisation in the page data is `JAKH Enterprises` (alternate names
  JAKH and JAKH ERP); the footer reads "© 2026 JAKH Enterprises."; About, privacy and terms name it. The product stays
  JAKH ERP. No licence number, address, phone or legal form until the owner gives them (`tests/seo-r23.test.mjs`).
- Owner: "Regarding hosting, i want the customer to be in charge of it ... you can put references storage, speed and
  location etc etc for the host". This supersedes "paid directly to Google": the customer opens the hosting account,
  owns the server and data and pays the provider; JAKH installs JAKH and sets up backups. Reference requirements are
  on the Pricing page (`#hosting`, `hostingRequirements()` in `src/commercial-experience.jsx`), taken from
  `deploy/CUSTOMER-SETUP-PLAN.md` and `deploy/CUSTOMER-SERVER-RUNBOOK.md` (2 vCPU / 8 GB, 50 GB SSD, Ubuntu 24.04,
  PostgreSQL 16, daily backup to another region kept 35 days with a monthly restore test, Cloudflare tunnel).
  The set-up tools are built for Google Cloud; another provider is reviewed per project.
- Owner: "Being found is a disaster, fix it, be aware the JAKH shouldnt be the search word". Titles lead with what
  buyers search: construction ERP software UAE/Saudi, construction accounting, estimating, project management,
  payment certificates, pricing; Arabic برنامج مقاولات / برنامج محاسبة مقاولات / برنامج مستخلصات. Keep the brand at
  the end. jakh.net pages did not show up in web searches on 15 December 2026, although the owner set up the Search
  Console Domain property and sitemap on 3 December (R22 handover); its Pages report is the owner's to check. Bing:
  not wanted (owner, 3 December).
- Demos are 45 minutes (owner decision, supersedes 30 minutes above).
- R31 is built on the live R30 partner source (`work/website-partners-2026-12-03`), not on `main`: `main` never had the
  partner programme or Ask JAKH, so a release from `main` would remove them (the R30 parent gate stopped exactly that
  on 15 December 2026). Ask JAKH's ready answers say the same about hosting and 45-minute demos, and the chat
  knowledge holds no email address (the contact page shows it).

## Hosting model: the customer pays Google, JAKH runs the server (owner, 17 December 2026; merged into main and prepared as website release R32, not live until the owner runs it)
- Owner: "let's work on correction the website and things related to hosting on jakh.net and amend to this recommendation",
  meaning route A of the client onboarding guide. This supersedes the 15 December "customer owns the server" wording above.
- The customer opens a Google Cloud billing account in its own company name and pays Google directly. JAKH creates the
  customer's server on that billing account, installs JAKH, sets up backups and runs it; access to the server stays with
  JAKH. The customer owns its data, can export it from JAKH and receives a copy on leaving. Hosting is Google Cloud only
  (the "another provider is reviewed per project" line was removed).
- Shared sentence: "Hosting is separate: Google bills your company directly for the server, and JAKH runs it." /
  "الاستضافة منفصلة: تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله."
- The Terms "Hosting" section and intro are legal text and need the owner's lawyer's review before release. They add no
  no-copying or licence clause: the 13 JAKH modules are still marked LGPL-3, which a closed licence must replace first.
- `tests/seo-r23.test.mjs` now fails any page that says the customer owns or holds the server.
- Before the next website release after R32, retain R32's main JS (`index-5Yr-7MJm.js`) as R31's was. Every change, before and after: `docs/website-hosting-wording-2026-12-17.md`.

## Search fixes (28 December 2026; website release R35, live since 29 December 2026 08:09 UTC)
- The full product name "JAKH ERP" stays at the end of the home titles and in the homepage introduction, so a
  search for the product by name can find the site.
- The guides on tender handover, progress payment certificates and committed cost open with a short definition. A guide's `title`
  and `metaDescription` in `articles.json` must match `route-data.json`.
- `COMPANY_PROFILES` in `scripts/page-seo.mjs` lists JAKH's own YouTube and TikTok channels for search engines. The owner's personal
  information rule stands: never add a personal profile.
- Dated screenshots (`...-YYYYMMDD-WIDTH.webp`) are cached for a year: a new capture needs a new date in its name.
- Arabic pages preload both Noto Sans Arabic weights (`arabicFontPreloads` in `scripts/prerender.mjs`), so text does not move when
  the font arrives. After the release, measure `/ar/pricing/` on mobile again: its layout shift was 0.134 on R34 (keep it under 0.1).
- R35 retains R34's main JS (`index-BMLjaA1V.js`) and reads its parent image from R34's receipts on the server
  (`accepted_parent` in `deploy/release/website_release_r35.py`). Before the release after R35, retain R35's main JS (`index-CYwGRaVi.js`).

## No Countries section and no country pages (owner, 29 December 2026; prepared as website release R36, live since 29 December 2026)
- Owner: "remove this section from the website fully, not needed", with a picture of the menu's Countries section, then "Remove
  the pages too". The Platform menu keeps its Product links; the United Arab Emirates, Saudi Arabia, Egypt and Middle East pages
  are gone in both languages (72 pages, 176 redirects). This supersedes the Saudi page of 22 November and the regional pages of R34.
- `RETIRED_COUNTRY_PAGES` in `scripts/site-routes.mjs` forwards the old addresses to the homepage in the same language, which names
  the same markets. Keep the forwards. `tests/country-pages.test.mjs` fails if a menu, page, sitemap or Ask JAKH answer links one.
- Unchanged: the country choices in the demo and partner forms, the Ask JAKH answer about Saudi Arabia (it now links to the Platform
  page) and the market names in titles and copy. The old pages' CSS rules stay, so R36 serves R35's CSS file unchanged.
- R36 retains R35's main JS and vendor chunk and reads its parent image from R35's receipts (`accepted_parent` in
  `deploy/release/website_release_r36.py`). Before the release after R36, retain R36's main JS and vendor chunk (`index-BWdyAA1H.js`, `vendor-Y1CFmdPF.js`).

## Videos, easier demo form and small faults (owner, 29 December 2026; prepared as website release R37, live since 29 December 2026)
- Owner, choosing from the website review: "Videos, demo form, small faults". No page is added or removed (72 pages, 176 redirects).
- Videos: the ten approved walkthroughs are self-hosted (`public/assets/video-*-20261229.*`, 720x1280 H.264, under 4 MB each) and
  placed by `PAGE_VIDEOS` in `src/product-video.jsx`. They stay in English (owner, 19 December: "stick only to english"); Arabic pages
  switch Arabic subtitles on. Never autoplay, never embed YouTube (the page policy allows own files only), and never overwrite a dated
  file: give a new cut a new date. `server/index.mjs` answers byte ranges for `.mp4`; Safari does not play a video without them.
- Phones: `ScreenPicture` shows a close-up of each product picture up to 640 px wide. The crops are `CLOSE_UPS` in `src/screens.js`, cut by
  `node scripts/make-closeups.mjs`. The Arabic estimate shows its record details, because its amounts sit too far from their labels to fit.
- Header: "Request a demo" (as everywhere else; it was "DEMO request") and "Contact us". "Become a partner" left the header and the phone
  menu; "Partner programme" stays in the footer, which now also has "Contact us". This replaces the header choice of 3 December 2026.
- Demo form: an optional phone or WhatsApp number (the server's existing `phone` field) and an optional preferred day (in the message
  text, like the country). This replaces "phone stays off the form" of 15 November 2026. The privacy notice names both.
- Breadcrumbs, visible and in the search data, use the short names in `src/page-labels.js`. The home title no longer names Egypt.
- Arabic: "أوامر التغيير" for variations, "التنفيذ" for Implementation and "خادم شركتك" for "your server" ("خادمك" reads as "your servant").
- R37 retains R36's main JS, vendor chunk and stylesheet and reads its parent image from R36's receipts (`accepted_parent` in
  `deploy/release/website_release_r37.py`), so R36 must be live first. Before the release after R37, retain R37's main JS and stylesheet.

## Clear subtitles and a large play button (owner, 29 December 2026; prepared as website release R38, live since 29 December 2026)
- Owner, after the live check of R37: "Fix both". The videos show their spoken English words near the bottom, and the first subtitles
  covered them. Every cue now has `line:0`, in the strip above the video's own heading that stays empty (8.9% of the height). Two lines
  of the `::cue` sizes in `redesign.css` just fit it at 290, 240 and 232 px, so check that strip before a larger size or a new cut.
- Subtitle files carry `SUBTITLE_STAMP` (`20261229-2`) in `src/product-video.jsx`; the first cut stays for cached pages.
- `VideoPlayer` lays one button over the picture, down to the browser's own controls. It leaves on play and returns at the end.
- R38 retains R37's main JS and stylesheet and reads its parent image from R37's receipts (`accepted_parent` in
  `deploy/release/website_release_r38.py`). Before the release after R38, retain R38's main JS and stylesheet.

## Solutions merged into Platform, one Help page, plainer main pages, four counted steps (owner, 29 December 2026; prepared as website release R39, seen live on 30 December 2026)
- Owner, "Yes" to changes 8 and 9 of the website review: "merge Solutions into Platform, move the help articles to one page and rewrite the
  main pages in plainer words" and "count tours opened, videos played, forms started and forms sent, with no names or cookies".
- 72 pages, 182 redirects. `/en|ar/solutions/` forwards to Platform; the five workflow pages keep their `/solutions/<name>/` addresses
  (search results) and sit under "Workflows" in the Platform menu, with Platform as their parent. The Platform page introduces each workflow
  once, in `PlatformModules`; do not bring back a second set of cards or a screenshot switcher.
- Help: `/en|ar/help/` (`src/workflow-guides.jsx`) holds every guide by topic with the same `#guide-<id>` fragments. Assistant answers link there. An address
  saved before R39 on a sales page is forwarded in the browser. The Excel import steps stay on Move from Excel. No guides on sales pages.
- One closing banner per page (`Cta`); the second one, `FormInvitation`, is gone.
- Wording: say what a contractor loses today (unbilled variations, late cost surprises) in everyday words. Avoid "evidence", "traceable",
  "commitments" and "records" on Home, Platform and the workflow pages. The Home H1 stays. Claims stay within what the product does.
- Footer: YouTube and TikTok, from `COMPANY_PROFILES` in `scripts/site-routes.mjs` (owner, 29 December 2026: "Prepare the links"), the same list as
  the search data. No LinkedIn link until a company page exists, and never a personal profile.
- Steps: `src/visitor-steps.js` posts one of four fixed names to `/api/steps`; `server/index.mjs` writes one fixed log line and nothing about the visitor.
  Do not add a page, address, cookie or id: the privacy notice says there is none. Totals by week: `deploy/release/website_steps.sh` from Cloud Shell. The log goes with
  its container, so each release from R39 on must save the totals first (`keeping_steps` in `deploy/release/website_release_r39.py`).
- R39 retains R38's main JS and stylesheet (the vendor chunk was already retained) and reads its parent image from R38's receipts. Before the
  release after R39, retain R39's main JS, stylesheet and vendor chunk.

## Starting server size (owner, 29 December 2026; prepared as website release R40, live since 30 December 2026)
- The Pricing page's reference server is 4 vCPU and 16 GB memory (Google `e2-standard-4`) with a 100 GB SSD, for up to 100 users, in both
  languages. This replaces the 2 vCPU / 8 GB / 50 GB of 15 December 2026. Do not call it the demo's size: the demo server is smaller.
- `deploy/CUSTOMER-SERVER-RUNBOOK.md` creates the same size; change both together (`tests/test_website_r40.py` checks both). No hosting
  prices on the website.
- R40 retains R39's main JS, stylesheet and vendor chunk and reads its parent image from R39's receipts. Only the two Pricing pages' text
  changes. Before the release after R40, retain R40's main JS.

## Phone header that fits (owner, 30 December 2026: "Fix it"; prepared as website release R41, not live until the owner runs it)
- Arabic pages were 12 px wider than a 375 px phone, because the Arabic header labels are longer. Up to 480 px wide the demo button may now
  take two lines; up to 350 px the Arabic Sign in does too. Sign in and Request a demo stay visible on every phone (4 November 2026).
- After any change to a header label or button, check that no page slides sideways at 320, 360, 375 and 390 px, in both languages.
- Only the stylesheet changes. R41 retains R40's main JS and reads its parent image from R40's receipts. Before the release after R41,
  retain R41's main JS and stylesheet.
