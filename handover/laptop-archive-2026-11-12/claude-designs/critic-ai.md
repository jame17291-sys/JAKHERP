The design gets several things right: no AI call in an HTTP worker, no tools, ids-only evidence, keeping high or critical check hits, and checks before the model. But it has 4 blockers, and several of its checks rest on code that works differently from what it assumes.

## A. Blockers: data exposure and key handling

1. **The generic family and the settings family break the MCP allowlist and leak secrets.**
   - jakh_mcp only offers the `MODELS` list (`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_mcp/models/tools.py:28-43`).
   - `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/docs/MCP.md:60-61` says models outside that list are never offered (users, settings, security, audit, integrations, website enquiries).
   - The `SECRET` regex (tools.py:53) only checks field names, so it misses secrets stored in ordinary fields:
     - `ir.config_parameter.value`, which holds `database.secret` and `jakh_mcp.registration_secret`.
     - `ir.mail_server.smtp_pass` (`framework/jakh_erp/addons/base/models/ir_mail_server.py:153`, administrators only, and `smtp_pass` does not match `password`).
   - Fix:
     - Use the `MODELS` allowlist plus additions reviewed one by one. `jakh.claim`, `jakh.change.event` and the certificate review are not in it today.
     - Any other model goes to `help`: no data is sent and no AI call is made.
     - Drop the `settings` family, or limit it to a fixed list of on/off settings.

2. **Key storage is not safe.**
   - `res.config.settings` is a TransientModel, so a Char `jakh_ai_key_input` is written to the `res_config_settings` table (and WAL and backups) before `set_values` runs. Store the key with a dedicated `set_key()` RPC method that writes straight to the secret.
   - "No group can read it over RPC" and "even administrators cannot read others' content" are both false. A Settings administrator can add an `ir.access` row (the fork's `ir.access` has `customize()`), or read the secret with `.sudo()` in a code server action.
   - Say this in the docs. A JAKH-owned key must only come from the platform key file. Mount it in `deploy/release/release.py` the same way as `pdf-token` (lines 889-891); the design does not mention that change.
   - The planned Developer Python role (`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/ROADMAP.md`, step 7) must block `jakh.ai.secret`.

3. **Approval data cannot be read as the user, except by managers and auditors.**
   - `jakh.approval.request` is readable only by `group_manager` and `group_auditor` (`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_core/security/ir.access.csv:80-81`).
   - Its `amount` field has no group, while `get_inbox` deliberately hides amounts from people without financial rights (`addons/jakh_core/models/approvals.py:473`).
   - So `gen.approval_overdue`, `apr.*` and "approval request" in the collectors fail for quantity surveyors, project managers and site staff. Reading it with sudo would leak amounts.
   - Fix: use `get_inbox()` rows, or a narrow helper shaped like `_row()`.

4. **The action check refuses every non-admin.**
   - `ir.actions.act_window` and `ir.actions.actions` have read access only for `base.group_system` (`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/base/security/ir.access.csv:89-90`). So `check_access('read')` on the action fails for all staff.
   - Fix: do what `addons/jakh_core/models/dashboard.py:74-80` does. Read the action with sudo, check its `group_ids` against the user's groups, then check `has_access('read')` on its `res_model`.

5. **Tracking history leaks financial fields.**
   - Fields with financial groups are tracked, for example `jakh.claim.amount_claimed` (tracking=True, groups=FINANCIAL).
   - Fix: drop any history entry whose field is not in the user's field catalogue.

6. **View As on the demo is broken, and its users are shared.**
   - In View As the session user is the shared `view-as.<code>` user, which is not a lead. `access_state()` requires `jakh_demo_lead`, so `entitlement()` gives `demo_access_required` and the button disappears.
   - Every lead shares that user, so reviews, the cache, the "own" content rule and feedback notes would be shared across leads.
   - Fix:
     - Resolve `origin_uid` from `request.session['jakh_view_as']` for entitlement.
     - Store `origin_user_id` on review and feedback rows.
     - Key the cache, caps and content rule on it.

7. **Names of colleagues are personal data.**
   - Authors, approvers and submitters are sent by name.
   - Fix: send pseudonyms ("person_3") and map them back on the server. The model only needs to know whether two roles were the same person. Name this in the disclosure.

## B. Wrong about existing code or contract logic

8. **Payment certificate checks.**
   - `cumulative_gross`, `period_gross`, `retention_amount` and `recovery_amount` are server fields set only inside `action_approve`, under lock, by `services.certificate_amounts` (`addons/jakh_operations/models/commercial.py:230-268`). They are zero while draft or submitted, and after approval the period, previous-link, retention and recovery checks only re-check the server's own sums.
   - The quantity limit is `_jakh_measurement_limit(date)`: contract quantity minus approved omissions (`addons/jakh_operations/models/contract_revision.py:55-62`). It is not "plus approved variations", which are measured on their own variation lines.
   - The recovery cap is `_jakh_recoverable_advance_cap()`: the smaller of `advance_cap` and the advance actually received and settled (`addons/jakh_operations/models/closeout_workflow.py:63-69`). It is not `advance_cap`.
   - Approval already refuses deductions with no reason (commercial.py:244) and quantities out of range.
   - Fix:
     - For draft and submitted certificates, run `certificate_amounts` with exactly the inputs `action_approve` uses (it is a pure function) and report "approval will compute X" or "approval will refuse because Y".
     - Downgrade the checks on approved certificates to one low-severity integrity check.

9. **Certificates do not use the approval engine.**
   - They are bound with `rules=False` (`addons/jakh_operations/models/approval_bindings.py:83-88`). Their route is `jakh.certificate.review` with `review_stage`, `submitted_at`, `approved_at` and `return_reason` (`certificate_completion.py`).
   - The contract has its own setting, `certificate_independent_review` (line 41).
   - `ipc.same_person` ("high, authority") contradicts that setting. Report the policy state instead, and flag a breach only when independent review is on.

10. **"Approval overdue" almost never fires.**
    - `_cron_remind` resets an overdue `step_deadline` to today + 1 (approvals.py:269-277).
    - Fix: compute the wait from `submitted_at` or the last decision plus `step_id.due_days`.

11. **Requisition and purchase order budget checks double-count.**
    - Approving a requisition checks `availability(_effective_budget, other reservations, amount)` and records a `commitment` entry (`addons/jakh_operations/models/procurement.py:123-153`).
    - After approval, `control_remaining` already includes this requisition. Before approval, the check only previews a hard refusal.
    - Fix: run the same services as a dry run and leave out the document's own reservation.

12. **`chg.no_notice` as critical is wrong contract logic.**
    - The default basis is `13.3.1` (variation by instruction), which is valued under clause 13, not a clause-20 claim.
    - `jakh.change.event` has no awareness date; it has `date` (received).
    - Fix: limit the check to `basis == 'claim'` or disputed scope, at medium severity, worded as "consider a notice".

13. **Claim time bars ignore who is claiming.**
    - `jakh.claim.party` includes employer's claims (`change_control.py:226`), and `deadline_status` (243-268) ignores party.
    - A passed time bar on an employer's claim is not a loss for the contractor. Set severity by party.

14. **CPI and SPI are 0 when they cannot be calculated.**
    - WBS rows and the cost report store 0 when undefined (`project_control.py:698-699`, `reporting_workflow.py:61-62`). Only `_totals` returns None.
    - `prj.cpi` and `prj.spi` would report red. Treat 0 with no actual cost or no planned value as not evaluable.

15. **`gen.overdue_date` gives false alarms.**
    - It fires on `jakh.claim.notice_due` after the notice was given, and on invoice due dates after payment.
    - Fix: switch it off for fields a family check already covers, and use final states per model.

16. **Three checks report one fact.**
    - With no approved forecast, the forecast cost is max(budget, committed, actual) (`cost_control.py:222-224`). Then `wbs.overrun`, `wbs.overcommitted` and `wbs.eac_basis` all fire on the same over-commitment. Merge them into one finding.

17. **"Amounts are tax-exclusive unless labelled" is wrong.**
    - It is false for `account.move` totals and residuals. The reporting code keeps payments tax-inclusive (`construction_reporting.py`, `_collections`).
    - Fix: label the tax basis on each monetary field.

18. **Project threshold policies only cover 7 metrics.**
    - `jakh.project.threshold.policy` has `METRICS` with 7 entries, one project each, with a greater-than or less-than comparison (`construction_reporting.py:31-39`). Most check ids have no matching policy; write the mapping down explicitly.
    - `jakh.ai.threshold` can be changed by managers with no audit or approval, so a manager could raise thresholds to quiet findings on their own projects.
    - Fix: copy the policy pattern (draft, then approval, then immutable and audited), or at least audit every change and show who changed it in the source label.

19. **`dia.midday` can never run.** `jakh.site.diary` has no start or end times (`site_controls.py:178-187`), so the check is always not evaluable. Drop it.
    - Working-day checks must use the company calendar and the UAE public holidays.
    - The owner's direction of 22 October is UAE only, so "UAE and Saudi Arabia" in the system prompt and the Saudi PDPL items need an owner decision.

## C. Release and deployment gaps

20. **The SDK cannot reach production as described.**
    - Production releases are source-only overlays on the live parent image, built with `--network none` (`deploy/release/build_overlay.py`, `release.py:643-646`).
    - `requirements-jakh.lock.txt` only reaches `deploy/Dockerfile:37` and CI.
    - Installing `anthropic` and its dependencies needs a new base-image release, with its own rehearsal. S0 and S1 can ship in checks-only mode first.
    - SDK 1.x uses `httpx2`/`httpcore2`, not `httpx`, so the dependency list is out of date. Passing `httpx.Timeout` will break; use `anthropic.Timeout` or a float.
    - The Vertex option adds the google-auth dependencies.

21. **Module lists the design does not update.**
    - `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/tests/test_arabic_catalogs.py:38-42` checks an exact set of addons, so adding jakh_ai will fail it.
    - Its JavaScript `_t` check (line 78) covers only jakh_core and jakh_branding.
    - Also: `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/scripts/check_native_test_log.py:9`, `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/.github/workflows/quality.yml:285-286`, `deploy/release/promoted_launcher.py:64-67`, the version map in `release.py:107`, and the expected delta for `build_overlay`.

22. **The demo's nightly reset wipes it all.**
    - The reset keeps only `PARAMETERS` and `ACCOUNT_ROWS` (`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_branding/models/demo_reset.py:29-32`), so the key, `jakh_ai.*` settings, consent fields, the company switch and review rows go every night.
    - Lead user ids also change. Caps and budgets reset nightly.
    - Fix: extend the kept lists (with `tests/test_demo_reset.py`) or use the platform key file. The S2 plan to "enter a key in Settings on the demo" would not survive the night.

23. **Timing and cron.**
    - `timeout=180` with `max_retries=2` can take 9 minutes, and the 64k retry can double it to 18. That is past the 10-minute stale cutoff, so a review that is still running gets marked failed and then overwritten.
    - Fix:
      - Set `max_tokens=64000` from the start (it is a ceiling when streaming) and drop the retry.
      - Give each call an overall deadline.
      - Write results only while the state is still `running`.
    - The panel stops polling after 120 seconds while the queue can be longer. Keep the bus subscription and show the queue position.
    - The every-minute cron is not needed alongside `_trigger()`.
    - One cron worker is shared with the mail queue and reminders. Adding a second worker is a `release.py` change (`cron=1`) and costs memory (2.5 GB limit per process).

24. **Audit records.**
    - `_append` records `env.uid` as the actor, which is the cron user in the runner. Audit events cannot be changed after they are written (`foundation.py:148-165`), so "details finalised by the runner" is impossible.
    - Fix: add a second event with `.with_user(review.user_id)`, as `jakh_mcp/models/grant.py:119` does.

25. **Customer systems stay off until subscription reporting is live.** Entitlement needs the CRM subscription report, which `deploy/CURRENT-RELEASE.md` records as not live. Until then, `subscription_inactive` turns the feature off on every customer system.

## D. Anthropic API corrections

26. **Reading the answer after a fallback.**
    - After a mid-stream fallback, the JSON continues across `text` blocks around a `fallback` block, so "take the first text block" breaks. Join the text blocks in order.
    - Detect a fallback with `usage.iterations`, not the block.
    - Count the budget as the sum over `usage.iterations`; the top-level usage covers only the last attempt.
    - Record `response.model` as the model used.
    - Branch on `stop_reason`, because `stop_details` can be null.

27. **Vertex limits.**
    - On Vertex, do not send `inference_geo`.
    - Vertex has no Models API, so "Test connection" would fail there; use `count_tokens` instead.
    - Vertex has no server-side fallbacks; use `BetaRefusalFallbackMiddleware`.
    - Use the VM's own service account instead of storing a `vertex_sa` key in the database.
    - Leave Vertex out of v1.

28. **Smaller API points.**
    - `inference_geo='us'` is priced at a premium.
    - With traffic gaps longer than 5 minutes, most calls pay the 1.25x cache write; measure `cache_read_input_tokens`.
    - Make `due_date` a choice of a date-format string or null, instead of "or empty".
    - `finding_key` is never defined; derive it on the server from category, check ids and evidence ids.

## E. Cost, the disclosure and over-building

29. **Cost against price.** The offer is $7 per user per month. The default cap of 30 reviews a day at about $0.15–0.30 each can cost about $100–200 per user per month. The owner needs to set:
    - a much lower daily cap;
    - a non-zero monthly budget by default;
    - whether Sonnet 5.5 is offered, which is the owner's choice.

    A shared JAKH key also means one customer's burst can hit the rate limits for everyone.

30. **Disclosure.**
    - It states Anthropic's training policy as fact and leaves out Anthropic's own data retention. State only what has been contracted, after legal review.
    - JAKH already hosts in us-central1 (`deploy/CUSTOMER-SERVER-RUNBOOK.md:16`). What is new is a new data processor, not the first transfer outside the UAE.

31. **Cut from v1:** the Vertex option, the settings family, `dia.midday`, `po.split_pattern` (purchase orders have no JAKH approval binding), the duplicate WBS checks, arithmetic checks that copy server code, the editable threshold model (start from code defaults plus approved project policies), and S5.