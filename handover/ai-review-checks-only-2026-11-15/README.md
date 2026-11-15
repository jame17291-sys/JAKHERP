# AI review, checks-only mode on the demo — 15 November 2026

**Prepared, not deployed. Nothing changed on the live demo.** This is the first step of making
JAKH's AI review visible on demo.jakh.net: **checks-only mode** — JAKH's fixed checks on every
screen, no AI model call, no `anthropic` SDK, no API key, no data leaving the system.

## Answer in one paragraph

Turning checks-only mode on is a **Settings value** an administrator sets (Settings → General
Settings → AI review → "AI review on every screen", provider left at "Off (checks only)"). It is
kept across the nightly demo reset. But on the live code (R34, `jakh_ai 20.0.1.4.0`) a lead who
opens the panel is first shown the **draft AI notice** ("AI review sends the information shown on
this screen … to Anthropic (Claude) for processing outside the UAE") with "I understand / Not
now", although nothing is sent in checks-only mode, the notice has had no legal review, and every
lead sees it again each day after the nightly reset. The panel footer and the copied text also
call the fixed checks "AI-generated". So a small **guarded release is needed first: R38**
(`jakh_ai 20.0.1.4.1`), chained after R35 → R36 → R37. After R38, the owner switches the setting
on. Screenshot 03 shows the problem on the old code; 04–15 show the corrected panel.

## What has to change, exactly

| Item | Where | Default | On the demo |
|---|---|---|---|
| The switch | `jakh_ai.enabled` (`ir.config_parameter`), Settings → General → AI review, system administrators only | off | **owner turns it on after R38** |
| Provider | `jakh_ai.provider` | `off` = "Off (checks only)" | leave off: checks only |
| This company | `res.company.jakh_ai_enabled` | on for every company | leave on (R38's check reports how many companies are on) |
| Designations allowed | `jakh_ai.designations` | empty = every internal designation | leave empty |
| Key | platform key file `JAKH_AI_API_KEY_FILE`, else `jakh.ai.secret` | none | none (no key, no SDK on the live image) |
| Who sees the button on the demo | `jakh_mcp.access.entitlement` | — | **leads with valid demo access only**; administrators, support and staff accounts do not (reason `demo_access_required`). In View as, the lead who started it is the person; the designation viewed must be allowed (empty list: all) |
| Nightly reset | `jakh_branding/models/demo_reset.py` `PARAMETERS` | — | keeps all eight `jakh_ai.*` settings; consent and review rows start again each night |

Gate order (`addons/jakh_ai/access.py` `ai_state`): switch → entitlement → company →
designation → **provider (on, key, SDK)** → consent → daily limit → monthly budget. R38 moved the
provider before consent: the notice is asked for only when the AI part can actually run. When
the AI part is set up later, the notice (after legal review) is still required first.

## R38 (prepared, not deployed)

- Branch `work/r38-ai-checks-2026-11-15`, release commit `37d2e7b520b16fbd819258d19304c846a02e683b`, on the exact R37
  `4a2cea09d03ac756a34f158ae9caa7200692e77c` (re-targeted R35 `b3e8bd0` → R36 `283fb20` → R37
  `4a2cea0`, merged into `work/demo-readiness-2026-11-14` as `cbc8aa4`). R38's source is R34 +
  R35 + R36 + R37 + these files only; it is merged into `work/demo-readiness-2026-11-14` as
  `4f2fa36`.
- Overlays five runtime files (`jakh_ai 20.0.1.4.1`): `__manifest__.py`, `access.py`,
  `i18n/ar.po`, `static/src/ai_panel.js`, `static/src/ai_panel.xml`. No model, view, access rule,
  migration, setting or data change. **It does not turn the switch on.**
- `deploy/release/update_public_ai_checks.py` accepts only the exact accepted R37 (app
  `jakh-demo-r37-live`, source `4a2cea0`, release `jakh-demo-20261115-r37`); R37's image and
  receipt folder are read from the running container only to be compared exactly with the
  committed state and passed receipt. It reuses the R37 recipe (R36..R31 controller) unchanged:
  idempotent demo replay, isolated customer probe, preservation, PDFs, timing, backup/reset
  restores and the R32–R37 checks; two-layer build (R37 459 layers → R38 461; budget in
  `deploy/release/compact_overlay.py`, refused above 470). On failure it restores R37.
- New acceptance on the isolated copy, with **no writes**: `jakh_ai` 20.0.1.4.1 installed; with
  stand-in settings (switch on, provider off), a stand-in entitled person who never accepted the
  notice gets `('checks_only', 'provider_off')`; the live `jakh_ai.*` settings are only read and
  are unchanged afterwards; the compiled `web.assets_web` bundle carries the checks-only footer;
  the Arabic web catalog serves the new text. It reports the live switch, provider, designations,
  companies switched on, SDK presence and platform key presence.
- Transport `deploy/release/run_public_ai_checks.sh` pins 170 files by SHA-256: R37's 164 with
  unchanged hashes (including `deploy/release/compact_overlay.py`), plus the five `jakh_ai` files
  and the R38 updater.
- **Not in R38: the performance review (`3838e10`).** Its runtime files (`jakh_ai/lib/checks.py`,
  `jakh_ai/lib/provider.py`, `jakh_core/models/dashboard.py`, `jakh_core/models/report_catalogue.py`,
  `jakh_core/static/src/home.scss`, `jakh_designer/models/designer.py`,
  `jakh_operations/models/role_centre.py`, `jakh_operations/static/src/project_workspace.scss`)
  are on `work/demo-readiness-2026-11-14` only. R38 does not drop them: it ships none of these
  files, so live keeps the R34 bytes until **a separate R39 after R38** ships them (chained on
  R38 `37d2e7b`, with manifest version bumps, which `3838e10` does not have yet, and a fresh
  native run on that release tree).

## Owner steps (in this order, one at a time, never during a cleanup)

1. Run **R35, then R36, then R37** with their own commands (their handovers:
   `handover/recording-settings-r35-2026-11-15/`, `handover/apps-cleanup-r36-2026-11-15/`,
   `handover/portals-review-2026-11-15/`). R38 refuses to run on anything but the exact R37.
2. **R38, in Google Cloud Shell only** (not on the VM, not on the Mac), after R37 completed:

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=37d2e7b520b16fbd819258d19304c846a02e683b
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r38-ai-checks-2026-11-15
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_ai_checks.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

   It prints `AI checks update service: jakh-ai-checks-<UTC time>`. If Cloud Shell stops
   updating, the job continues on the VM; check it read-only with
   `systemctl list-units --all "jakh-ai-checks-*"` and `sudo journalctl -u "jakh-ai-checks-*" -n 20`
   over `gcloud compute ssh`. Paste the final lines (they include `ai_review` in
   `ERP_REVIEW_JSON`).
3. **Switch it on (browser, signed in as administrator at demo.jakh.net):** Settings → General
   Settings → AI review → tick **AI review on every screen**. Leave **This company** ticked,
   **Designations allowed** empty and **AI provider** at **Off (checks only)**. Save. The key line
   should read "No key saved. AI review runs its checks only. The Anthropic SDK is not installed
   on this server." (screenshot 02). This writes the audit event `ai.switched_on`. To switch it off
   again, untick and Save.
4. **Look at it as a lead.** Administrators do not see the button on the demo. Give a lead demo
   account to an address you control (the Demo access card of a test deal in JAKH CRM), sign in
   with it, open a payment certificate, a requisition and a project, press **AI review**
   (Ctrl+Shift+A on a Mac, Alt+Shift+A elsewhere). Expected: no notice, the status line "The AI
   part is not set up on this system: these are JAKH checks only, no data left the system.", "At
   a glance", the checks, and the footer "JAKH's fixed checks, from what your role can see …".

Running R38 without step 3 changes nothing visible. Step 3 without R38 (on R34–R37) shows every
lead the draft Anthropic notice: not recommended.

## Evidence (local synthetic targets only)

New synthetic cluster in a temporary worktree `JAKH-ERP/wt-aico` (PostgreSQL port 18741), full
160-module runtime installed in two databases, English and Arabic loaded. Not `nm1`, not live
data. Details and file hashes: `verification.json`.

- **Native `jakh_ai` tests** (`native_staging.py test --modules jakh_ai`, database
  `jakh_staging_a`, fresh, never seeded) → **85 tests, 0 failures, 0 errors**, three times: twice
  on the branch tree (`3838e10` plus these changes, after the gate change and after the final
  panel/catalogue change), and once on a second new cluster built from the **R38 release commit
  `37d2e7b` itself** (PostgreSQL port 18743, full runtime). All 9 gate tests ran each time,
  including the new `test_checks_only_never_asks_for_the_notice_and_sends_nothing`.
- **R38 acceptance check**, the exact `AI_CHECK` from the committed updater, run in an Odoo shell
  on the R38-tree database: passes (`checks_only`, `provider_off`; settings unchanged; compiled
  bundle carries the checks-only footer; Arabic catalogue serves the new text) and **refuses**
  R37's `access.py` ("Checks-only mode still asks for the AI notice: ('checks_only',
  'consent_required')").
- **Browser** (headless Google Chrome 157 over the DevTools protocol, database `jakh_staging_b`
  seeded with `scripts/seed_construction_demo.py`, demo mode and demo accounts on, one lead
  granted through `jakh.demo.access._grant` with the real lead role, a temporary administrator):
  - 01–02: Settings before and after an administrator ticks the switch and saves; provider stays
    "Off (checks only)". The administrator's own state afterwards: `off`, `demo_access_required`.
  - 03: **old code**, lead, project: the draft Anthropic notice with "I understand / Not now",
    footer "AI-generated …".
  - 04–15: **new code**, lead, payment certificate (submitted, awaiting review), requisition
    (awaiting approval) and project, in English and Arabic, at 1440 px and 375 px. In all 12: no
    notice; `ui_state` `checks_only` / `provider_off`, `consent_required` false; status line in
    the person's language; "At a glance" and checks (certificate 12 checks, 0 need attention;
    requisition 9, 0; project 13, 4 need attention); no AI summary; no error; no horizontal
    overflow. Desktop: side panel 420 px, `role=complementary`. 375 px: full-width modal,
    `role=dialog`. Arabic: `dir=rtl`, panel on the inline end.
- **Portable** with the verified engine source and the reviewed RTL compiler: release tree
  (`37d2e7b` content) **957 OK, 1 skipped**; merged branch tip (`4f2fa36`) **993 OK, 2 skipped**.
  All **21 frontend suites** pass on both (`test_ai_frontend.mjs` gains checks for the footer and
  copied text). Release tests `test_public_ai_checks.py` (5), the R37/R36/R35/R29 release tests,
  the composite-version test and `test_compact_overlay.py` pass, also after the commit.
- The temporary lead/administrator accounts existed only in the synthetic database; both
  clusters, the test worktree and the credentials were removed afterwards. The headless browser
  signed in through `/web/session/authenticate` on 127.0.0.1 only.

![Settings, switch on, provider off](02-settings-ai-review-on-checks-only-en.png)
![Before R38: the notice in checks-only mode](03-before-fix-project-notice-en.png)
![After: certificate, English, desktop](04-certificate-en-desktop.png)
![After: project, Arabic, desktop](12-project-ar-desktop.png)
![After: requisition, Arabic, 375 px](14-requisition-ar-phone.png)
![After: project, English, 375 px](09-project-en-phone.png)

All fifteen screenshots are in this folder.

## Found, not fixed here (follow-ups)

- **Arabic gaps in the panel:** ten measured-value keys have no translated label and show in
  English in Arabic (e.g. "Index: 0.75 · Red below: 0.9" on the project): `days_to_decide`, `due`,
  `forecast_margin_percent`, `index`, `party`, `red_below`, `remaining_without_this`,
  `requested`, `step`, `waiting_since` (`lib/checks.py` `MEASURED_LABELS`, plus `ar.po`). Some
  "At a glance" labels taken from native project fields ("Currency", "Sale Order Amount Total",
  "Estimated Cost", "Real Cost") are English in Arabic too. A small later `jakh_ai` release.
- The Settings help for the switch says "then Claude writes a summary", true only once the AI
  part is set up.
- The website (R14, prepared) says AI review is "in preparation · not yet released". After R38
  and step 3 it could say "checks on every screen on the demo; AI summary in preparation" — the
  website session's decision, not changed here.

## Owner decisions still needed before the AI part itself

None of these is needed for checks-only mode.

1. **Provider and residency.** Claude API (Anthropic) only in this version; inference `global`
   by default or "United States only" (about 10% dearer). No UAE region; no Google Cloud
   (Vertex) option built. JAKH already hosts in us-central1; the new element is a data
   processor (Anthropic).
2. **DPA and legal review of the disclosure.** A data-processing agreement with Anthropic
   (zero data retention is an agreement, not a setting), and legal review of the English and
   Arabic notice text in `models/review.py` before any lead or customer sees it. Changing the
   text means a new `DISCLOSURE_VERSION` (everybody accepts again).
3. **Key ownership and billing.** A JAKH-owned key only through the platform key file (needs a
   `deploy/release/release.py` change to mount a read-only secret file and set
   `JAKH_AI_API_KEY_FILE`, like the PDF token); a customer's own key may be entered in Settings
   (it is then in that customer's database backups). Who pays per customer.
4. **Limits and cost against the $10/user/month price.** Estimates, not measured: about
   $0.10–0.30 per review on Claude Opus 5.5 (Sonnet 5.5 about half). Defaults: 10 AI reviews per
   person per day, 2,000,000 tokens per company per month (roughly 80–150 reviews, about
   $15–30 per company per month). For a 3-user company paying $30/month, the default budget
   could cost as much as the subscription. Choose the model, the per-person cap and the company
   budget (or a paid add-on). A shared JAKH key's rate limits are shared by all customers.
   `docs/AI-REVIEW.md` "Cost" said "$7 per user per month"; corrected to $10.
5. **A new base-image release for the SDK.** Releases are source overlays on the live image,
   built without network, so they cannot add `anthropic` (hash-pinned 1.14.0 closure in
   `deploy/requirements-jakh.lock.txt`). The AI part needs a new base image with its own
   rehearsal. Live R34 has 453 image layers; after R38 about 461, with roughly four more two-layer
   releases before the 470 refusal — so this base-image release can also be the flattened base
   that the layer budget will need anyway.
6. **A paid evaluation run** (`scripts/ai_eval.py`, synthetic cases in `tests/ai_eval/cases/`)
   before any accuracy statement: no live Claude call has ever been made; there are no accuracy,
   recall or false-alarm figures.
7. **Who sees it on the demo** (new, small): only leads with valid demo access today. Decide
   whether JAKH staff and support accounts should see it too (an entitlement change).

## Not claimed

No live check, no hosted rehearsal, no live acceptance. No AI call, key or SDK anywhere. The
fixed checks' correctness is covered by the existing native tests; nothing here claims that
the checks find every issue.
