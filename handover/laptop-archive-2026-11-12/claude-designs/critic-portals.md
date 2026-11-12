**Critique of the consultant and owner portals design, checked against the JAKH ERP code (read-only)**

The design mostly works. But several of its central mechanisms contradict the current code, a few create cross-scope or financial leaks, and it is roughly three times the scope the owner asked for. I edited nothing, ran no Odoo and opened no database. Path roots: E = /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp, F = /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons.

**Facts the design gets right (confirmed in code)**
- The `_prepare_home_portal_values` override is dead code. The counters API is `_prepare_portal_counter_values` (F/portal/controllers/portal.py:193).
- A submitted certificate has no figures until finance approval.
- The approval engine accepts internal approvers only (E/addons/jakh_core/models/approvals.py:156).
- The identity-check session key and route exist.
- Active contracts refuse writes.
- The new-addon checklist entries it lists are real: quality.yml:285-286, check_native_test_log.py:9, test_arabic_catalogs.py.

## A. Wrong about the existing code

1. **Per-cycle responses (Slice 0, item 3) can never happen.**
   - Certificates: with `CERTIFICATE_STATES=('approved','invoiced')` the client sees only certificates that can no longer change. Writes are blocked (commercial.py:176-181), returns only happen from submitted (certificate_completion.py:196-206), and `review_cycle` never changes after approval.
   - Variations: they move submitted → priced once, then lock (project_control.py:488-490, 529). So `client_cycle` is always 1.
   - The test "return, resubmit and approve allows a cycle-2 response" cannot be reached.
   - **Fix:** drop cycles on `jakh.client.response` and keep one response per record. A dispute is answered by the next certificate; a rejected variation by a new variation.
   - Also allow responding on `invoiced`. Today `can_respond` excludes it (E/addons/jakh_portal/controllers/portal.py:102), so approved certificates that quickly get a draft invoice can never be acknowledged.

2. **Slice 0 misses a live variation leak.** `VARIATION_STATES` (portal.py:18) shows `submitted` variations with their amount before finance has priced them, and shows variations finance rejected internally.
   - **Fix:** restrict to priced, approved and certified.
   - Variations have no "submitted to client" state. Only change events do (change_control.py:63). So the owner overview's "pending variations submitted to the client" has no data source as written.

3. **"Approved variations" and "revised contract sum" would mislabel who approved.** Variation `approved` means the contractor's finance approval, which records revenue (project_control.py:540-561). `current_contract_value` (contract_revision.py:70-81) counts those.
   - Showing these to the Employer as "approved" breaks the rule that approvals stay distinct.
   - **Fix:** label them "approved by the contractor for certification", or count only variations with an Employer decision. Reuse `original_contract_value` / `current_contract_value` rather than recomputing.

4. **Two different "certified" figures.** The portal already labels contractor-approved figures "Certified to date" (portal_templates.xml), and approval writes `certified_revenue` entries.
   - Once the Engineer certifies, the Employer would see two different "certified" numbers.
   - **Fix:** rename the contractor figures ("Applied / contractor statement") before Slice 8.

5. **The Engineer certification cannot reuse the certificate formula as it is.**
   - It lives in `E/addons/jakh_operations/services.py:46`, not `services/certificate_amounts`. It is pure.
   - It raises when a cumulative quantity is below the prior one (services.py:62), so any downward correction by the Engineer fails. Prior figures must come from the previous Engineer certification.
   - Contractor certificates can never go below the prior approved quantity. An Engineer reduction can therefore never be reconciled into the contractor's chain, and the two chains diverge permanently. D5 must define how they are reconciled.
   - **Fix:** drop the `returned` state, because the certificate cannot be corrected. Use withheld lines or a "request for particulars" instead.
   - The current portal certificate page also leaves out `other_deductions`, so its net does not add up.

6. **"Planned %" does not exist.** `jakh.project.schedule.progress` holds `progress_percent` plus planned and earned value as money (execution_controls.py:338-341).
   - Deriving planned % from those money values exposes internal cost weighting.
   - **Fix:** use planned dates and durations of `jakh.schedule.activity`, or contract-value weights.

7. **The EOT and change-event "approvals" shown to the owner are free-typed internal fields.**
   - `jakh.change.event.state` is not read-only and can be written by anyone in the change roles (change_control.py:63, 99).
   - Claim `eot_granted_days` and `state` are plain fields (change_control.py:278).
   - **Fix:** take the owner-facing "EOT granted" and "client approved" from Engineer determination or Employer decision records, or from letters recorded on the owner's behalf. Make `action_client_approved` and `action_client_rejected` require one. Otherwise there are two sources of truth.

8. **The NCR integration breaks existing guards** (E/addons/jakh_assurance/models/assurance.py):
   - `create` rejects any state other than draft even under sudo (lines 76-80).
   - `responsible_id` would default to the portal user.
   - `action_close` checks `env.user.has_group(quality)`, and sudo does not change `env.user` (lines 104, 147).
   - There is no resolved → in_progress transition.
   - **Fix:** record the Engineer's verification as a response that creates an activity, and let internal QA close the case through the existing independence check. Escape portal text, because `description` is HTML.

9. **Applying consultant codes to drawings fails, and three registers duplicate existing ones.**
   - `jakh.document.revision` approval needs the assigned reviewer or a director, and the author cannot approve (documents.py:166-171). `reviewer_id` is locked after submit. A Document Controller cannot apply the code.
   - **Fix:** either make the DC the reviewer at submission, or add a dedicated transition with its own checks.
   - `jakh.document.kind` already has submittal, method and itp. The new `jakh.submittal` should wrap those document revisions.
   - `jakh.assurance.case` already has kind `inspection`. Define how `jakh.inspection.request` relates to it, or users get two "Inspections" menus.

10. **The variation gate override sits in the wrong place.** `action_approve` is wrapped by the approval mixin (approvals.py:397-407; approval_bindings.py:30-33).
    - An override in the new addon runs above the mixin. Raising there blocks every route step, and intermediate approvers get activities they cannot complete.
    - **Fix:** check the gate only when this approval is final, or block the start of the route at `action_price`. Test both with and without approval rules.

11. **The migration claim "nobody loses access" is false.**
    - Today any client contact can approve or reject priced variations (portal.py:133-143). Migrated `reviewer` members cannot make Employer decisions.
    - `date_to` = +12 months silently ends access for existing clients, and migrated rows have no inviter to warn.
    - Certificates use `contract.partner_id` while the migration uses `project.partner_id`; where the two differ, users lose access.
    - **Fix:** derive parties from contract partners too, and set the inviter to the project manager.

12. **Slice 0's counter uses `member_project_ids`, which only exists from Slice 1.** Use the current partner domains in Slice 0. The override must also call `super()` for other counters.

13. **Release touchpoints are missing from the new-addon list.**
    - `deploy/release/release.py` NEW_MODULES (line 99, enforced at 433-436).
    - `deploy/release/promoted_launcher.py` EXPECTED_MODULE_VERSIONS and ADDED_REQUIRED_MODULES (61-67, including the jakh_portal version bump).
    - `tests/test_native_test_log.py`.
    - The creation-guard list in `tests/test_review_controls.py:77`.
    - `AREA_ROOTS` in `workspace.py`.
    - The jakh_mcp model allowlist and Cmd+K global search, if the new registers should be findable.
    - No addon uses `post_init_hook`; the pattern is `migrations/` folders.

14. **D5's dependency is stale.** The pending-review fixes were reconciled on 20 October and committed in 653852b (`requirements/REVIEW-FIXES.md`). D5 needs an owner decision and native tests, not that reconciliation.

15. **D14 can already be answered.** The automatic usage count counts only `share=False` users (E/addons/jakh_branding/controllers/usage.py:35; crm/server/usage.mjs). Portal users are not counted; pricing remains the owner's choice.

## B. Security

1. **Odoo's own portal pages are scoped by partner, not by membership, so revoke and `show_amounts` do not reach them.**
   - The invoice rule `partner_id child_of user.commercial_partner_id` (F/account/security/ir.access.csv:36) lets every Employer contact open all invoices on every project at /my/invoices. That includes viewers, expired members and revoked members.
   - Projects default to `privacy_visibility='portal'` and add the client company as a collaborator (F/project/models/project_project.py:144, 684-691).
   - **Fix:**
     - Say plainly that "revoke" ends only the JAKH pages unless the user is archived.
     - Build owner money figures only from the certificate and cash-document `invoice_id` links for that project, never partner-wide.
     - Link to `/my/invoices/<id>` only when the member's commercial partner is the invoice partner. Otherwise the Engineer, the PMC and an Employer's representative from another firm would all get an error.
     - Treat `show_amounts=False` as meaningless for Employer contacts.
     - Force `privacy_visibility='employees'` on construction projects.
     - Add /my/invoices, /my/orders, /my/projects and /my/tasks to the scoping and leak tests.

2. **Money fields leak to roles without prices.**
   - Amounts on `contract.response`, `item.log` and `employer.decision`, and the IPC lines, are readable by `base.group_user`. That includes "Technical Office — No Prices" and storekeepers.
   - **Fix:** follow the existing convention and put `groups=FINANCIAL` on every amount, valuation and determination field (change_control.py:55-70, 237-238).

3. **The access-row pattern is incomplete.**
   - Existing models carry a company row, a project row, a `managed_readonly_*` row and an explicit auditor read row (E/addons/jakh_operations/security/ir.access.csv:496-508). Add all four to every new model.
   - Add `has_server_defaults` creation guards on all server-controlled fields.

4. **Member and party integrity is not enforced on the server.**
   - "`user_id` set only by the wizard" is only a view attribute. PM and Document Controller hold create/write access, so a remote call can set `user_id`, `level=signatory`, `show_amounts`, `date_to`, or the `partner_id`/`role` of an active party.
   - **Fix:** make these server-controlled, audit them with before and after values, and lock `partner_id`/`role` once a party is active.

5. **The contractor's PM decides who can bind the Employer or the Engineer.**
   - **Fix:** a signatory needs an `appointment_reference` plus an uploaded authority letter, and a second internal approval from a Director or Commercial user who is not the inviter.

6. **Account takeover through the invitation wizard.**
   - **Fix:** never change the login or email of an existing user. Send a signup token only when `user.state=='new'` (as in access_invitation.py:33).
   - Add `project.company_id` to the new user's `company_ids`. Otherwise the `_member` company check returns 404.

7. **Identity check and View as.**
   - `identity-check-last` belongs to the whole session, and View as `_switch` (E/addons/jakh_branding/controllers/view_as.py:12-20) does not clear it. A persona inherits the admin's recent check and signs with `identity_checked=True`.
   - **Fix:** clear the key in `_switch`, and flag decisions made in a View-as session.
   - Personas have no password. The Slice 1 "employer_rep signatory" demo therefore dead-ends at `/web/session/identity`.
   - Ask for the identity check when the sign form opens (GET). If it is only checked on POST, the drawn signature and uploads are lost on redirect.

8. **Recording on the Employer's behalf unblocks revenue gates.**
   - **Fix:** an on-behalf Employer decision satisfies a gate only after a second person confirms it, who is neither the recorder nor the variation approver.
   - Remove the `ru` access on IPC lines for commercial and finance. Certified figures should come only from the portal or the on-behalf wizard with the scanned letter.

9. **`_jakh_move` writes state under sudo for all callers.**
   - **Fix:** follow the existing pattern: `check_access('write')` as the user first. Use sudo only on portal paths, after `_member`.

10. **The portal timeline from `item.log` would show internal notes and amounts.**
    - **Fix:** add an internal/external visibility flag to each log row.
    - Define a response visibility matrix: who sees sub-consultant co-reviews, and who sees Employer decisions.
    - Convert the existing certificate and variation pages to plain read models too. Today they pass sudo recordsets into templates, and once extended they could walk to `margin` and similar fields.

11. **The leak tests are too narrow.**
    - Also cover email bodies (render templates from the read-model dicts), PDFs, `/my/counters` and Odoo's own portal routes.
    - In the hash chain: include the attachment checksum in the hash, and lock the parent row when appending so the chain cannot fork.

12. **Existing scope gaps to fix in Slice 0.**
    - `jakh.client.response` internal read is scoped by company only (E/addons/jakh_portal/security/ir.access.csv:2).
    - `jakh.subcontract.application` is also company-only (row 6). A PM on project A can accept project B's applications.
    - **Fix:** add project-scope rows to both.

13. **AI.**
    - Text written by external parties (RFI answers, comments, NCR text) will reach the internal page assistant. Mark it as untrusted so a comment cannot steer the risk summary.
    - Portal AI (D15) should use exactly the member's read model.

## C. Other corrections

1. **"Received" and numbering.**
   - The receipt records the first time someone opened the item, not contractual delivery. Label it "First opened by".
   - Add a per-contract setting, off by default, that says the portal is an agreed communication system. Without it, nothing should claim that a portal submission is a formal Notice.
   - Number items on submission, not when the draft is created. Use `ir.sequence` (no_gap) per contract and type instead of a custom numbering table.

2. **Working days.**
   - The company calendar is the office Monday–Friday calendar, while sites also work Saturday (scripts/uae_calendar.py). Add a calendar to the contract administration settings.
   - `plan_days` counts the start day and uses `env.company`'s time zone (F/resource/models/resource_calendar.py:810-838). Use `with_company`, start counting from the next day, and flag any due date after the last loaded holiday (the list runs to 2027-02-28).

3. **FIDIC periods (my reading; verify).**
   - "Claim response 42 days" looks like the 1999 edition's clause 20.1. The 2017 edition uses 42 days for agreement, then 42 for determination (3.7.3). Seeding both double-counts, and deemed rejection would fall about 84 days after the detailed claim, not 42.
   - `jakh.claim` also holds Employer claims (`party='employer'`), which the clocks ignore.

4. **Smaller corrections.**
   - Split `requested_by` into two fields: one for an internal user, one for an Engineer party.
   - A "warn, don't block" check on certificate submit needs a confirmation wizard or a banner.
   - Scope `portal.scss` under a portal root class, because `web.assets_frontend` also styles the preserved login redesign.
   - `share_with_client` on site diaries means the client. Reusing it for consultants changes what the flag means; relabel it or add a separate flag.
   - Drop the 300 ms target, which CI cannot enforce. Keep the query budget.

## D. Over-built

- **Too many append-only stores.** The design has three (legacy client response, contract response, Employer decision), plus receipts, `item.log` and the existing `audit.event`.
  - **Fix:** merge the Employer decision into `jakh.contract.response` as a decision kind. Make receipts audit events. Make the hash chain optional, since audit events already cannot be changed through the application.
- **Narrow the scope to the request.** The owner asked for a consultant portal and an owner portal. A minimum version:
  - Slices 0, 1 and 2.
  - RFIs, submittals and NCR verification.
- **Defer** IPC certification (Slice 8), the Employer gate (Slice 7), the claim clocks (Slice 9), digests and `jakh.progress.report` until D4, D5 and D9 are decided. These change financial controls.