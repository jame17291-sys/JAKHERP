# AI review on every screen

Addon `jakh_ai` ("JAKH AI Review"). The owner asked on 31 October 2026 for an AI button on every
screen that summarises the page and highlights the risks that need attention. This document is
the user, administrator and privacy guide.

**Status (15 November 2026).** `jakh_ai` is installed on the live demo (R34, `20.0.1.4.0`) with
its switch off, so nobody sees it. The first visible step is **checks-only mode** (the switch on,
the provider "Off (checks only)", no key, no SDK): JAKH's fixed checks only, no AI and no data
leaving the system. It needs the guarded release R38 (`20.0.1.4.1`, after R35–R37) and then the
switch in Settings: [checks-only handover](../handover/ai-review-checks-only-2026-11-15/README.md).
The AI part is not released, not set up anywhere and not accepted on any customer system.

## What it does

- **One button on every screen**, in the top bar beside the language switch ("AI review",
  Arabic "مراجعة بالذكاء الاصطناعي"), hotkey Alt+Shift+A (Ctrl+Shift+A on a Mac; the hint and
  `aria-keyshortcuts` say which). It works on
  forms, lists, kanban, pivot, graph, calendar, hierarchy and activity views (graph, pivot,
  activity and hierarchy are patched from `web.assets_backend_lazy`, where the engine loads them)
  and on the JAKH dashboard, home, area and My Approvals screens.
- **Checks first, at once.** JAKH collects what the person can see on the screen, as that
  person, and runs fixed checks in code (about 60, listed in `addons/jakh_ai/lib/checks.py`).
  The panel shows "At a glance" and the checks immediately, with no AI involved.
- **Then the AI part.** When AI review is fully set up, the review is queued and the "JAKH AI
  reviews" cron calls Claude. Claude writes a headline, two to four summary lines and up to seven
  ranked findings, each citing the evidence ids JAKH gave it. The server checks the answer before
  anyone sees it (below). The panel is told through the bus and polls as a fallback; it shows the
  queue position while waiting.
- **Read-only.** AI review never approves, posts, pays or changes anything, and has no tools.
  The collection runs inside a savepoint that is always rolled back.
- **Screens without business data** (guides, Form/Report/Automation/Screen designers, settings,
  users, security, mail servers, integrations, tokens, website enquiries, any model outside the
  allowlist) get a short help text. Nothing is sent and Claude is not called.

## For people

1. Press the button. The panel opens on the end side of the screen (full screen on a phone, where
   it is a modal dialog). Focus moves to the panel; Escape closes it and returns focus.
2. "At a glance" and "Checks" appear at once. Each check that needs attention shows what was
   measured, the threshold and where the threshold comes from (contract terms, an approved
   project threshold policy, a company setting, a JAKH system rule or a JAKH default), and what
   to do. Evidence chips highlight the field on the open record, or open the linked record.
3. The first time the AI part can run (provider on, a key and the SDK), a notice explains what
   is sent and to whom. "I understand" records it; "Not now" keeps the checks only. In
   checks-only mode nothing is sent and no notice is shown (since `20.0.1.4.1`): the status line
   says "The AI part is not set up on this system: these are JAKH checks only, no data left the
   system." and the footer and copied text say "JAKH's fixed checks"; only an AI answer is called
   AI-generated.
4. The AI summary arrives a few seconds to a few minutes later. Findings show a severity,
   category, title, evidence, why it matters, the next step, the role that should act, a date when
   the data has one, and "Needs verification" when a number in the text was not found in the data.
   The headline and the unknowns carry the same mark when one of their numbers was not found.
5. A form with unsaved changes is reviewed as saved; the panel says so.
6. "Run again" asks again (at most once every 10 minutes for the same data); the same data within
   24 hours gets the saved answer. While a review of the same data is queued or running, opening the
   panel again or "Run again" returns that review: one paid call per person and data at a time. "Copy" puts the headline, findings and a link on the clipboard.
   Thumbs up and down record feedback on each finding.

## How Claude is asked to think

`addons/jakh_ai/prompts/system.md` is the reviewer's brief: a senior quantity surveyor and
project-controls manager asked for a second opinion. It sets the ten review steps (place the
screen in the flow, start from the checks, reconcile the numbers, time, authority and separation,
evidence, linked records, what is missing, rank, next step), the construction logic (variance and
CPI/SPI signs, missing is not zero, approval/certificate approval/invoicing/posting/payment are
five events, received is not actual cost, never mix currencies or tax bases, no periods or rates
from general knowledge, a 13.3.1 change is not a clause-20 claim, an employer's late notice is not
our loss, no compliance statements, patterns are not proof), the severity scale, the writing rules
and the untrusted-text rule. Check results are facts: Claude quotes them and never redoes their
arithmetic. `prompts/rubrics/<family>.md` adds 6–12 lines per family; `prompts/examples.json`
holds three synthetic worked examples (one in Arabic, with injected text that is reported, not
obeyed). The output is JSON under `prompts/schema.json` (structured outputs).

The system blocks are byte-stable (no date, language, person or record), so the prompt cache
works; the date, the language and the data are in the user turn only.

## What the server checks in Claude's answer

`addons/jakh_ai/lib/verifier.py`, in order: the schema; findings citing nothing, or an id that is
not in the pack as sent (a table row trimmed for the size cap cannot be cited) or the checks, are
dropped; evidence values are filled in from the pack (Claude gives ids only, never values); a
finding is at least as severe as the most severe check hit it cites; numbers and dates in the
title, the reason and the next step must appear in the data, else the finding is marked "Needs
verification" (decimals such as a CPI of 0.72, percentages and amounts with a currency or a
multiplier such as "3.4 million", "AED 1.2m" or "مليون" are always checked, at the precision the
text uses; only small bare counts such as "3 lines" are not); the headline, the summary and the
unknowns are checked the same way and the panel marks them; a high or critical check hit Claude
left out is added as a "JAKH check" finding; findings are ranked by severity, money at risk and days
left and capped at seven, and every finding that carries a high or critical check hit is kept
whatever the cap; the verdict is "Hold" while a critical hit (or a certificate dry run that says
approval will refuse) stands, never "No issues found" or "For information" while a high hit or a
high finding stands, and "For information" only on lists and dashboards; `finding_key` is derived on
the server; `person_N` pseudonyms are mapped back to names.

## Families

| Family | Screens | Effort | Main checks |
|---|---|---|---|
| ipc | client payment certificates | high | what approval will compute or refuse (a dry run of `jakh_operations/services.py` `certificate_amounts` with exactly the inputs `action_approve` uses, `_jakh_measurement_limit` and `_jakh_recoverable_advance_cap`; on drafts the submission refusals come first: every BOQ line, variation lines on approved owner variations, no unperformed scope omission), quantities for roles without prices, contract in finance configuration, review stage waiting, independent review (the engine's own rule replayed over the current cycle: an acceptance or approval by the creator, the submitter or an earlier accepting reviewer; creating and submitting is the normal flow; a breach only when the contract requires it, otherwise reported low as the policy state), approved but not invoiced, one low integrity check on approved certificates |
| claim | claims | high | time bar (critical on our claim, medium on the employer's; FIDIC 2017 periods labelled as JAKH defaults), records |
| change | change events | high | notice only for a clause-20 basis or a disputed scope (medium), scope to be decided, negative margin only for an out-of-scope or undecided change priced with owner variations (an in-scope or contingency change has a cost, not a price), an omission credit above the cost saved (low, margin lost), time gap |
| variation | variations | high | priced waiting, approved owner variation not certified (subcontract variations and unperformed scope omissions are never certified by a client certificate), approved variations as a share of the contract, omission |
| pr | purchase requisitions | medium | the approval's budget test as a dry run without the requisition's own reservation, WBS not released, need date passed, approved not ordered |
| po | purchase orders | medium | direct WBS lines against the remaining budget without the order's own commitment, lines without a WBS line, late delivery of goods (service lines are never received), price above the last purchase, order after its bill |
| wbs | WBS lines, budget lines, forecasts | high | one finding for overrun, over-commitment and EAC basis together, no approved forecast, spend against accepted progress, draft line with cost, budget lines over budget |
| project | projects, CVR, dashboard, home, area | high | CPI and SPI (undefined when there is no actual cost or planned value), forecast margin, commitments, missing progress, budget fallback, unbilled age, open alerts |
| approvals | My Approvals | medium | overdue (from submission or the last decision plus the step's days to decide), oldest |
| assurance | quality/HSE cases, documents, revisions, guarantees | medium | severe and overdue, resolved not verified, recurrence, review overdue, the latest construction issue superseded while the current revision is not issued for construction (earlier IFC revisions are history, locked with their revision, never a finding), guarantee expiry |
| site | site diaries | medium | not submitted, working days without a diary (company working calendar and the reviewed UAE public holidays), delay without a change event (none in the following week and none still open from the 60 days before) |
| schedule | programme activities, imports, progress | medium | critical activity late, negative float, progress not accepted |
| generic | every other allowlisted model | medium | dates passed (not on fields a family check covers, not on dates that stop mattering in a state such as a confirmed order's quotation validity, final states per model: a posted invoice is final), approval overdue, activities overdue, no change for a long time (never in a steady state: a released WBS line, an active contract or guarantee, a confirmed order), text addressed to an AI system |
| help | everything else | none | no data, no AI |

**Thresholds** are code defaults (`THRESHOLDS` in `lib/checks.py`) plus approved
`jakh.project.threshold.policy` rows of the same project, for these metrics only:
`prj.cpi` ← `cpi`, `prj.spi` ← `spi`, `prj.margin` ← `forecast_margin_percent`,
`prj.commitment` ← `commitment_percent`, `prj.unbilled` ← `unbilled_days`. A policy applies only
when its comparison is the check's direction (below for CPI, SPI and margin; above for commitment and
unbilled days); a policy that alerts in the other direction answers another question, so the code
default applies and the source says so. There is no editable threshold table: policies already have
draft, approval and audit. Every result names its source. The company materiality is given to
Claude for its own findings; the fixed checks use their own thresholds.

## For administrators (Settings, General, AI review; system administrators)

| Setting | Default | Note |
|---|---|---|
| AI review on every screen | off | Independent of the AI connections (MCP) switch; uses the same entitlement: internal users, on the demo leads with valid demo access (and system administrators while only the checks run), elsewhere an active JAKH subscription. |
| This company | on | Switch one company off. |
| Designations allowed | all | Empty means every internal designation. |
| AI provider | Off (checks only) | Off: nothing leaves the system and nobody is asked to accept the notice. Claude API (Anthropic): see Privacy. There is no Google Cloud (Vertex) option in this version. |
| Model | Claude Opus 5.5 (`claude-opus-5-5`) | Claude Sonnet 5.5 (`claude-sonnet-5-5`) costs about half. |
| Where Claude runs | Global | "United States only" (`inference_geo=us`) is priced about 10% higher. |
| AI reviews per person per day | 10 | Saved answers and checks-only reviews do not count. In View As on the demo it counts against the lead. |
| Monthly token budget per company | 2,000,000 | 0 means no budget. Over a limit, people still get the checks. |
| Days to keep AI results | 30 | Review metadata is kept 180 days. The data sent is never kept after the review. |
| Materiality | 50,000 and 5% | Per company; the AI rates impact at or above it as high severity. The fixed checks use their own thresholds. |

**The key.** "Enter key" opens a small password dialog that calls `jakh.ai.admin.set_key`
(system administrators only). The key goes straight into `jakh.ai.secret`, a table with no
access rows; no settings record ever holds it, `get_values` never returns it, it is not an
`ir.config_parameter`, and the audit records `ai.key_set` / `ai.key_removed` with no part of
the key. "Test connection" asks the Models API for the chosen model and sends no business data.

**What a Settings administrator can still do.** They are trusted with the database: they can add
access rows (`ir.access` can be customised), or read the secret and other people's answers with
sudo code in a server action. The access rules stop ordinary RPC, not a system administrator.
A key in Settings is also in database backups. **A key owned by JAKH must therefore only come from
the platform key file**: set `JAKH_AI_API_KEY_FILE` to a file readable by the ERP process; it wins
over Settings, Settings then shows "Key managed by the platform", and an unreadable file never
falls back to Settings. The planned Developer Python role (ROADMAP) must block `jakh.ai.secret`.

**Platform key file mount (not done here).** `deploy/release/*` was not changed. Mounting the key
needs a release change like the PDF token (`deploy/release/release.py`, the `pdf-token` mount):
a read-only secret file mounted into the ERP container and `JAKH_AI_API_KEY_FILE` pointing at it.

**Menus.** Settings & Administration → AI reviews: review metadata and a usage pivot (tokens and
estimated cost by month, company and person) for system administrators and auditors. No answers.

**Audit (Business Audit).** `ai.review` when a review is requested (as the person), a second
`ai.review.finished` written with the person as actor when the runner finishes (audit events are
immutable, so the first cannot be completed), `ai.consent`, `ai.switched_on/off`,
`ai.company_switched` (written when the company's switch is written, because Settings writes it
when the settings record is created, before `set_values`), `ai.settings_changed` (setting names
only), `ai.key_set`, `ai.key_removed`, `ai.connection_tested`. Details never contain record values.

**Cron.** "JAKH AI reviews" runs when `request_review` triggers it and hourly for stale rows
(running more than 15 minutes: failed; queued more than an hour: expired) and retention. Each
call has an overall deadline of 6 minutes, enforced by a timer that closes the stream (adaptive
thinking with the display omitted streams nothing but pings, which the SDK does not pass on), streams
with `max_tokens` 64,000 and has no larger retry; results are written only while the review is
still running. Just before the call the runner checks the company's monthly budget again (recorded
tokens plus an estimate of 25,000 for each other running review) and finishes the review as checks
only when it is used up; the request-time test also counts 25,000 for each queued or running review,
so a burst of requests cannot pass it together. A call that fails after the stream opened records
the tokens the API had already reported. Error codes: an error event inside the stream by its type
(overloaded or API error: busy; rate limit), a body read timeout as a timeout, a dropped connection
as a connection error, each with its own text for the person. With one cron worker, reviews
run one at a time and share the worker with mail and reminders; measure before adding a worker
(a `release.py` change and about 2.5 GB more memory).

## Privacy

- **What is sent**: what the person's role can see on the screen, collected as that person:
  field groups (prices, HR), record rules, company and project scope and designations apply; only
  fields in the person's own field catalogue (jakh_mcp `_field_catalog`), at most 60 fields, 3
  tables of 50 rows, and 60,000 characters for the whole pack (table rows first, then long texts,
  history and computed figures are cut, and the unknowns say so). Approvals are read through the
  approval inbox, which hides amounts from people without price rights. The screen title Claude
  reads is the server's (the record's title as sent, or the action's name), never the browser's; of
  the search the browser sends only the labels of the screen's own filters and groupings and the
  names of the fields searched, never the searched text or a saved filter's name.
- **Allowlist**: jakh_mcp's `MODELS` plus a reviewed list in `lib/registry.py`
  (`REVIEWED_ADDITIONS`: claims, change events, certificate reviews, contract cash documents,
  subcontract agreements and cash documents, budget lines, cost snapshots, forecasts, schedule
  activities and imports, material batches, tender clarifications, and native requisitions, stock
  moves, bank statements, maintenance requests and fleet records). Users, settings, security, mail
  servers, `ir.*`, integrations, tokens, website enquiries, `jakh.ai.*` and `jakh.mcp.*` are never
  sent, and neither are the employee directory and HR records (`hr.*`; jakh_mcp offers
  `hr.employee.public` to assistants, but every row of it is a colleague's name): those screens get
  the help text (tests enforce it).
- **Never sent**: colleagues' names, sent as `person_1`, `person_2`… and mapped back on the
  server. That covers users and employees, and contacts that are people: the contact of a user or an
  employee (a vehicle's driver, a buyer), a contact marked as an employee and a named contact of a
  company; wherever they appear: links, record titles, table rows, their own name fields, a lead's
  contact name, approval and activity facts and tracked changes. One person keeps one token
  whichever record names them. A contact without a parent company is sent as an organisation
  (the engine marks a company only when it has a tax number), marked untrusted. Personal data
  (identity numbers, passports, bank accounts and IBANs, salary, birthday, private address, phone,
  mobile, email, emergency contacts; and a person contact's own address) is replaced by "[personal
  data not sent]"; a bank account table is never sent (a bank account's title is its number). Also
  never sent: attachments, chatter message bodies, secret-looking fields.
- **Untrusted text**: record text, record titles, table row titles and the names of linked records
  are marked untrusted and scanned for text addressed to an AI system (reported as a security
  notice); ordinary wording such as "acts as a support" or a person called Claude is not. Inside the
  `<screen>`, `<context_pack>`, `<checks>` and `<hidden>` blocks, `<`, `>` and `&` are written as
  JSON escapes, so record text cannot close a block or forge one.
- **Tracking history** is sent only when the optional Discuss Tracking module is installed (it is
  not in the current runtime), filtered by that module's field-access check and by the person's
  field catalogue, so a tracked financial field never reaches a person without price rights.
- **Disclosure text (draft; needs legal review before any customer use)**, in English and
  Arabic in the addon: the data on the screen, as the role sees it, is sent to Anthropic (Claude)
  for processing outside the UAE; colleagues are named only as person_1, person_2; personal data
  such as phone and identity numbers is not sent; JAKH keeps the result for the configured number
  of days and a record of the review, and does not keep the data sent; the result can be wrong;
  AI never approves, posts, pays or changes anything. It says nothing about Anthropic's own
  training or retention policies: only what is contracted may be stated, after legal review.
- JAKH already hosts in us-central1 (`deploy/CUSTOMER-SERVER-RUNBOOK.md`); what is new is a new
  data processor (Anthropic), not the first transfer outside the UAE. Inference is `global` or
  `us`; there is no UAE option.

## View As on the demo

On the demo, leads with valid demo access see AI review. Since 15 December 2026 (owner decision,
`jakh_ai 20.0.1.4.3`) system administrators, the owner's own accounts, see it too, but only while the
AI part cannot run (checks only: nothing leaves the system, nothing is counted); once the AI part is
set up they get `demo_access_required` again. Other internal accounts (support, staff, shared
View As users on their own) do not. AI connections (MCP) are unchanged: leads only.

In View As the session user is a shared demonstration user, which is not a lead. The
entitlement, the consent, the daily cap, the saved-answer cache and who may read an answer use
the lead (or administrator) who started View As (`request.session['jakh_view_as']`), stored on each review as
`origin_user_id`. The designation restriction applies to the designation being viewed.

**Nightly demo reset.** `jakh_branding/models/demo_reset.py` now keeps the `jakh_ai.*` settings
(`PARAMETERS`); the key is meant to come from the platform key file, which no reset touches. The
company switch, materiality and designation list come from the golden copy, and consent, review
and feedback rows start again each night (leads accept the notice again; caps reset).

## Installing the SDK (production needs a new base image)

The addon imports `anthropic` lazily: without it, it installs and runs in checks-only mode (a
native test covers this). `deploy/requirements-jakh.lock.txt` now holds the hash-pinned
`anthropic==1.14.0` closure (httpx2, httpcore2, pydantic, pydantic-core, jiter, anyio, idna 3.20
and the rest). CI and the Dockerfile install it, but **production releases are source-only
overlays on the live parent image, built without network, so overlays cannot add packages**: the
AI part needs a new base-image release with its own rehearsal. Checks-only mode can ship before.

The provider (`lib/provider.py`) follows the claude-api skill for SDK 1.14.0: streaming with
`client.beta.messages.stream(...)` and `get_final_message()`, adaptive thinking with the display
omitted, `output_config` with the family's effort (high for ipc, claim, change, variation, wbs,
project; medium otherwise) and the JSON schema, cache control on both system blocks,
`inference_geo` at the top level, **server-side refusal fallbacks** (`fallbacks="default"` with
the beta `server-side-fallback-2026-07-01`, Claude API only), a float-based `anthropic.Timeout`
(never `httpx.Timeout`), one SDK retry, and the SDK's error classes most specific first. No
temperature, top_p, top_k, budget_tokens, prefill, tools or citations. The answer is the text
blocks joined in order (a fallback can split it), a fallback is detected through
`usage.iterations`, tokens are summed over the iterations, and `response.model` is recorded. The
estimated cost prices each iteration at the rate of the model that ran it (a fallback attempt at the
fallback model's rate: Claude Opus 5 or Opus 4.8 at $5 / $25, Claude Sonnet 5 at $2 / $10, from the
claude-api skill's model table; cache reads at 0.1x input and 5-minute cache writes at 1.25x input
where the table states no rate), and an unknown model at the requested model's rate, never 0.

## Cost (owner decisions; estimates, not measured)

One review sends about 8–15k uncached input tokens (screen, pack, checks) and reuses about 6k
cached prompt tokens (system, examples, rubric), and Claude writes about 3–8k tokens (thinking
and JSON). On Claude Opus 5.5 ($4 / $20 per million, cache reads $0.20, 5-minute cache writes $5)
that is roughly **$0.10–0.30 per review**, more at high effort and when the cache is cold
(traffic gaps over 5 minutes pay the cache write). Claude Sonnet 5.5 is about half. The panel
records tokens and an estimated cost per review (AI reviews menu). With the defaults, one company
spends at most 2,000,000 tokens a month (roughly 80–150 reviews, about $15–30) and one person at
most 10 reviews a day. Against the $10 per user per month offer, these limits are the owner's
decision, as are a shared JAKH key's rate limits (one customer's burst affects the others).

## Owner decisions (defaults chosen here, none assumed final)

1. Provider and residency: Claude API only (no Vertex in v1); `global` inference by default.
   Needs a DPA and legal sign-off; zero data retention is an agreement with Anthropic.
2. Key ownership and billing: a JAKH-owned key only through the platform key file; a customer's
   own key may be entered in Settings.
3. Defaults: off; on for every company and designation once switched on; internal users only.
4. Disclosure text: the draft above, per-person acknowledgement required.
5. Retention: answers 30 days, metadata 180 days, data sent never kept; auditors may read metadata.
6. Personal data: always redacted in v1 (no HR-screen option); chatter bodies excluded.
7. Model, effort and limits: Opus 5.5, high for commercial families and medium otherwise; Sonnet
   5.5 selectable; 10 reviews per person per day; 2,000,000 tokens per company per month.
8. Demo: may be enabled for leads with valid demo access on synthetic data, with the key in the
   platform key file.
9. The engine's ChatGPT translator (`/html_editor/generate_text`) is not touched here.
10. Claim periods stay 28 and 84 days, labelled as JAKH defaults.
11. EAC: the two definitions are reported once, as the forecast basis of `wbs.cost_position`.
12. Thresholds: the code defaults in `lib/checks.py`; projects override five through approved
    threshold policies.

## Not claimed

- No live Claude call has been made: there is no key on any system and none was requested. The
  provider is tested with a fake client; the streaming error codes, the tokens of failed calls, the
  fallback usage and the deadline during silent thinking were also replayed against `anthropic`
  1.14.0 with a mock transport (31 October 2026, not part of the test suite). The evaluation harness
  (`scripts/ai_eval.py`, synthetic cases in `tests/ai_eval/cases/`) has not been run because it
  costs money.
- No accuracy, recall or false-alarm figures; no claim that the review finds every issue.
- No data-residency, compliance or legal statement; the disclosure needs legal review.
- Installed on the demo with the switch off; not visible there, not on any customer system.
  Browser-checked on local synthetic databases in checks-only mode: 31 October 2026 (the button,
  Ctrl+Shift+A on a Mac, the panel on a claim at desktop width and at 375 px, names instead of
  pseudonyms, no module loading errors including the lazily loaded graph, pivot, activity and
  hierarchy patches) and 15 November 2026 (as a demo lead: a payment certificate, a requisition
  and a project, in English and **Arabic RTL**, at 1440 px and 375 px; the Settings switch;
  [evidence](../handover/ai-review-checks-only-2026-11-15/README.md)). In Arabic, ten
  measured-value labels and some native field labels in "At a glance" are still English. The AI
  part has never run end to end.
- Vertex, MCP exposure of the review and a settings-screen family are not built.
