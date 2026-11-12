Take over maintenance of JAKH ERP from this verified handover. Work in:
/Users/jameelkhabaze/Documents/Codex/JAKH-ERP

This is a continuation, not a new build or redesign. Preserve current work and move directly to the next useful task. Be concise, use plain language, and handle routine reversible work without repeatedly asking me for confirmation. Never ask me to send passwords or SSH passphrases in chat.

CONTEXT AND SOURCE AUTHORITY — 20 OCTOBER 2026

JAKH is an English/Arabic contracting ERP and a separate commercial website at jakh.net. It uses a maintained Odoo Community 20 foundation with canonical jakh_erp imports and intentional legacy compatibility. Preserve original licences, attribution, security, transactions and compatibility; customer-facing JAKH branding does not make the foundation a clean-room implementation.

This consolidated folder is the only active local ERP workspace:
- erp/: current maintained application, eight custom addons, tests, locks and existing Git metadata.
- website/: current published R6 React/Vite/SSR website with Node enquiry backend.
- gateway/: Nginx configuration, preserved production route map and candidate-map generator.
- framework/: generated native framework dependency snapshot; engine changes belong in erp/scripts/build_framework_fork.py, with erp/scripts/build_lean_runtime.py and deploy/runtime-modules.json controlling packaging.
- operations/pending-review/: unique unmerged review patch and per-file comparison.
- operations/login-20261020/: frozen one-off release/recovery reference, not a general deploy command.
- docs/ and evidence/: handover, setup instructions, scoped verification receipts.
- .venv/, .local-tools/, .cache/: installed laptop tools and verified dependency archives.

Only erp/ has an active Git checkout. Remote: https://github.com/jame17291-sys/JAKHERP.git. Baseline commit 437b1ea is incomplete: important subsequent changes remain modified/untracked. Do not reclone over the folder, reset/clean it, or replace it with the remote baseline. Website is a source snapshot. Cleanup did not push or deploy anything.

The old dated workspaces were cleared after recovery verification. Do not search them for current source. private-recovery/ contains old files, databases and potentially credentials; do not read, index, extract, upload or commit it unless I specifically request recovery. The review patch needed for ordinary work is already outside it.

PRODUCT STATE

Eight addons: jakh_core, jakh_estimate, jakh_operations, jakh_workflow, jakh_assurance, jakh_migration, jakh_branding, jakh_designer.

Business flow: opportunity/tender -> BOQ and reviewed estimate -> award/handover -> contract/project/WBS budget -> procurement, material and subcontract execution -> measurements/certificates -> invoices/posting/payments -> final account/closeout. Keep document links, smart buttons, approvals and accounting traceability. Certificate approval, invoicing, posting and payment are distinct states.

An approved fictional connected demonstration uses the existing My Company. Preserve existing records and practice changes. Designer supports fields/sections/tabs on supported forms, operational reports and bounded follow-up/custom-field rules; do not assume full Odoo Studio equivalence or automatic accounting/approval actions.

Designation presets and guided access setup were released on 19 October. Relevant entry points: jakh_core/models/access_setup.py, its data/security/views, and jakh_operations/models/access_policy.py. Keep company/project scoping and least-privilege boundaries. A job title does not prove a specialist function is implemented.

The selected Project Command Centre login was released on 20 October. Arabic is active; admin was restored to English. Sign-in: https://jakh.net/web/login ; app: https://jakh.net/jakh . Existing admin credentials remain with me.

WEBSITE AND COMMERCIAL DECISIONS

R6: 56 canonical EN/AR pages, 114 redirects, ten guides per language, dedicated workflow pages, product tour, sample downloads and form-based demo/contact.
Current offer: $7 USD/user/month, all apps included. Google Cloud hosting is separate and paid to Google. Previous 30% annual-support wording is superseded.
Confirmed: reply within one business day, 30-minute demos, indicative three-month implementation subject to scope/complexity. No invented public address, phone or booking link. Demo/contact mail goes to the privately configured recipient; never display that address or SMTP credentials.
Use concrete contractor language only where supported: BOQ, variations, interim certificates, retention, progress billing, subcontractor payments and cost-to-complete. Screenshots/examples use labelled fictional data; invent no customers, testimonials or compliance claims. Keep bilingual RTL, dedicated pages, hover/keyboard/touch menus, distinct guide images and fast initial loading. Google indexing/rankings and GCC statutory compliance are not established by the website tests.

FIRST UNFINISHED TASK

Unless I give a different priority, reconcile operations/pending-review/README.md, review-fixes-inventory.json and review-fixes-4bb0fe6.patch with current erp/.
Commit 4bb0fe6 was found in a separate bundle and is NOT fully incorporated: 21 files lack its changes, nine are mechanically mergeable, eleven overlap, and three are identical/already covered.
It addresses caller-supplied workflow defaults, controlled attachment relinking/locking/privacy, permit dates, estimate approval state, review ageing and dashboard accuracy/pagination. These are preserved fixes requiring semantic review, not disposable old code or already-confirmed production vulnerabilities.
Reconcile each change with later financial, workflow and access controls. Carry over relevant tests and Arabic text. Do not apply the entire old patch blindly. Implement and validate locally; production deployment is a separate step.

VERIFICATION BASELINE

Recorded after relocation: 240 Python tests, zero skips; nine frontend suites including actual native compiler/RTL branches; framework subset 11/11; website build plus 49 tests; gateway 14 passes with one optional local Nginx/Docker runtime check unavailable. All 56 rebuilt HTML pages and the generated route map match published R6 exactly.
These are scoped source/frontend checks, not new full native business-database regression or customer acceptance. A fresh successful owner-password login after the final redesign remains unverified; anonymous login, CSRF, invalid credentials, reset/passkey controls, mobile and Arabic RTL were checked.
Reuse this baseline instead of rerunning everything before making any change. After functional edits run relevant checks, then full affected regression. Native business tests must use a NEW isolated synthetic database, never live or retained practice data. Do not claim unrun/skipped checks passed.

TOOLS AND COMMANDS

Use the retained Python 3.12 environment, not macOS Python 3.9. It still depends on the installed base interpreter under ~/.cache/codex-runtimes/codex-primary-runtime/dependencies/python. PostgreSQL 16.15 tools and reviewed RTLCSS 4.3.0 are in .local-tools/.

Initial source integrity check, from the root:
.venv/bin/python -B tools/verify_handover.py
Then inspect git -C erp status --short before editing. Manifest differences after intentional edits are expected; do not erase edits to make the manifest pass.

ERP checks, from erp/:
export JAKH_NATIVE_SOURCE=../.local-tools/native-source
export JAKH_RTLCSS=../.local-tools/rtlcss/node_modules/.bin/rtlcss
../.venv/bin/python -B -m unittest discover -s tests -p 'test_*.py'
for f in tests/test_*_frontend.mjs; do node "$f" || exit 1; done

Website, from website/:
npm ci
npm run build
node --test tests/*.test.mjs scripts/*.test.mjs server/*.test.mjs
Dependencies and generated builds were deliberately cleared. Tests use injected mail; send no real enquiry solely to test.

After website build, from gateway/:
node build-routes.mjs
node --test build-routes.test.mjs
Generator writes marketing-routes.candidate.conf and preserves the published map. Keep retained cached-browser assets; they are deliberate compatibility files, not dead code.

PRODUCTION CHECKPOINT — REOBSERVE BEFORE REMOTE CHANGES

GCP project project-ac4b53c4-ae4e-44ca-a52
VM instance-20261015-185136 ; zone us-central1-a ; IP 136.71.184.203 ; SSH user jame17291
ERP container jakh-login-option1-r4-live
Active DB container jakh-access-presets-r1-a4-working-db
PG volume jakh-access-presets-r1-a4-working-pg
Application-data volume jakh-access-presets-r1-a4-working-data
Gateway jakh-public-gateway-1 ; website jakh-public-website-1
Latest ERP runtime /home/jame17291/.jakh-releases/login-option1-20261020-r4-final-runtime
Website runtime /home/jame17291/.jakh-releases/website-20261018-subscription-r6-runtime
Exact image/source pins: erp/deploy/CURRENT-RELEASE.md and docs/HANDOVER.md.

SSH directly through Google Cloud Shell:
gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
I handle credential/passphrase entry privately. Reobserve running identities and private configuration before planning deployment. No local cleanup changed cloud data.

The active ERP uses the same existing database/filestore and one cron thread. Never start the stopped previous ERP against that same data or run historical Compose/controller scripts as a deployment shortcut. erp/deploy/compose.yaml and gateway/compose.reference.yaml are reference/fresh-install material. Code rollback does not revert a database; the latest presentation change has bounded view recovery, not a reason to restore a stale whole database.

Only the gateway bridges website and ERP networks. Preserve private ERP/login/API cache bypasses, native CSRF/session behavior, exact proxy trust and server-only SMTP. Public marketing cache eligibility is limited to exact canonical paths. Website-only releases must not recreate ERP services or restore business data. A VM Python HTTP probe previously received Cloudflare403 while normal Chrome returned200: investigate the request path rather than declaring downtime from that probe alone.

TOKEN-EFFICIENT START

Read CLAUDE.md and applicable AGENTS.md instructions. Use docs/HANDOVER.md for the current checkpoint, then focus on the pending-review README/inventory and affected source. Read docs/DEVELOPMENT.md for exact checks; docs/FRAMEWORK.md only when rebuilding; gateway/README.md only for website releases; current-release details only before host work.
Do not recursively dump the repository, framework, historical manifests, recovery archive or every acceptance register. Use targeted rg searches and relevant ranges. Keep approvals, tenant isolation, licences and dynamically registered dependencies intact; remove code only after proving it unreachable and testing the affected behavior.

Start with a brief acknowledgement of source state, then work on the first unfinished task. Report changes, actual test results and remaining limits plainly. Do not claim full customer readiness, tax/e-invoicing/WPS, bank/payroll transport, MFA, monitoring, recurring backups/RPO/RTO, load or independent security acceptance without evidence.
