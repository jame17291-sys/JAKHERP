# Consultant and owner portals for JAKH ERP: buildable design

I read the code only. I edited nothing, ran no Odoo and opened no database. I checked these facts against the source: the Odoo 20 portal counter API (`framework/jakh_erp/addons/portal/controllers/portal.py:193`), the approval engine accepting internal approvers only (`jakh_core/models/approvals.py:156`), the immutable certificate and contract writes (`jakh_operations/models/commercial.py`), the per-cycle certificate review (`certificate_completion.py`), the claim clocks (`change_control.py:213-330`), the access-domain pattern (`ir.access.csv` rows with `('project_id','access','read')`), the identity check (`base/models/res_users.py:98`, session key `identity-check-last`, `/web/session/identity`) and the View as personas (`jakh_branding/models/view_as.py:18`).

## 0. Interpretation and ground rules

- **"Owner"** here means the **Employer**, the client who owns the project, plus the Employer's Representative or PMC. If the owner meant the contracting company's own director, that is internal (the Construction Director role centre), not a portal. This is decision D1.
- **"Consultant"** means the **Engineer** (the supervision consultant under FIDIC) and its sub-consultants (for example MEP or structural).
- JAKH is the **contractor's** ERP. The Engineer and the Employer act on the contractor's records. What they decide is stored as their own append-only records, tied to one submission cycle.
- **What a portal action may change:** only the state of contract-communication records whose purpose is to carry the external answer (RFI answered, submittal coded, inspection result, NCR verified, certification issued). It never changes a JAKH internal approval, budget, invoice, posting or payment state. Internal staff act on what the portal records.
- **Fallback for parties who stay on email:** a Document Controller can record a response received by letter or email "on behalf" of the external party. The scanned letter is required and the record is flagged as recorded by the contractor. This keeps the register complete when consultants stay on email or use Aconex.
- **Keep the current security pattern:** portal users get no ACL on any JAKH model. Every route resolves the user's membership, returns 404 otherwise, reads with sudo through explicit allowlists, and writes only through append-only models under sudo.
- **No compliance claims.** Every FIDIC period is seeded as "FIDIC 2017 Red Book default, confirm against the Particular Conditions". It counts as confirmed only when a named person confirms it on that contract.

## 1. What is reused as it stands

| Need | Reuse |
|---|---|
| Portal shell, RTL, language switch, 2FA and passkeys | `portal.portal_layout`, `/my/security` (auth_totp_portal, auth_passkey_portal) |
| Invoices and paying online | Native `/my/invoices/<id>`; link to it from certificate pages, do not rebuild it |
| Signature capture | `portal.signature_form` (generic in `portal/views/portal_templates.xml`) |
| Identity re-check | Session `identity-check-last` (10 min), redirect to `/web/session/identity?redirect=` |
| Audit | `jakh.audit.event._append` (immutable) |
| Documents | `jakh.document` / `jakh.document.revision` (register_status current/superseded, issued_for_construction) |
| NCR and snags | `jakh.assurance.case` (kinds ncr/snag, responsible_partner_id, before/after photos) |
| Change and time | `jakh.change.event` (basis, time asked/granted, revised completion), `jakh.claim` (28/84-day bars, cron) |
| Progress | `jakh.project.schedule.progress` (accepted), `jakh.schedule.activity` (milestone, critical, finish_variance) |
| Cash | `jakh.payment.certificate` + invoice `payment_state`, `jakh.contract.cash.document` (advance and retention releases), `jakh.bank.guarantee` (direction issued, partner is the Employer) |
| Photos | Approved `jakh.site.diary` with `share_with_client`, existing safe photo route |
| Working calendar | Company `resource_calendar_id` + global `resource.calendar.leaves` (UAE MoHRE dates from `scripts/uae_calendar.py`) |

## 2. Slice 0: fix the existing portal before building on it (jakh_portal 20.0.1.1.0)

1. **Home counters.** Replace the dead `_prepare_home_portal_values` override with `_prepare_portal_counter_values(counter)`, which returns `(model, domain, 'sudo')`:
   - `jakh_project_count` → `('project.project', [('id','in', member_project_ids)], 'sudo')`
   - `jakh_subcontract_count` → `('jakh.subcontract.finance.agreement', [('partner_id','child_of', partner)], 'sudo')`
   - later `jakh_court_count` → the open items in the user's court
2. **Certificate visibility.** Set `CERTIFICATE_STATES = ('approved', 'invoiced')`. A `submitted` certificate is still in internal review and has no figures yet. Remove the SQL figure shortcut in `tests/test_portal.py:73` and produce real figures with `action_review_approve`/`action_approve`.
3. **Responses per cycle.** Add `cycle = fields.Integer(readonly=True)` to `jakh.client.response`, stamped from `certificate.review_cycle` (variations: a new `client_cycle`, incremented on each move to `priced`). `can_respond` then checks "no response for the current cycle". A migration sets cycle 1 on existing rows.
4. **Internal follow-up.**
   - On a dispute or a variation rejection, schedule an activity for the project manager (`project.user_id`) and post an internal note.
   - On `jakh.subcontract.application` create, schedule an activity for the PM. Today nobody is told.
   - Add an internal list action and menu, "Client responses", under Commercial.
5. **Invoice link.** On the certificate page, when `invoice_id.state == 'posted'`, link to `/my/invoices/<id>` and show `payment_state`. The native record rule already lets the client open it.

Tests: counters are non-zero for both personas through `/my/counters`; a submitted certificate returns 404; return, resubmit and approve allow a cycle-2 response; activities are created.

## 3. Data model: new addon `jakh_contract_admin`

- **Name:** "JAKH Contract Administration" / "إدارة العقود".
- **Depends:** `jakh_operations`, `jakh_assurance`, `mail`.
- **What it holds:** the internal registers. They are useful without any portal, so they do not live in `jakh_portal`.
- **jakh_portal 20.0.2.0.0** depends on it and holds all portal routes and templates.
- **Adding a new addon requires updating:**
  - `deploy/runtime-modules.json`
  - `.github/workflows/quality.yml` (install and test module lists, lines 285-286)
  - `scripts/check_native_test_log.py:9`
  - `tests/test_arabic_catalogs.py:41`
  - the release new-modules list, in the style of `deploy/r4-new-modules.json`

### 3.1 Project parties (`models/parties.py`)

**`jakh.project.party`** (mail.thread, `_check_company_auto`)

| Field | Detail |
|---|---|
| `project_id` | m2o project.project, required, index, ondelete restrict |
| `company_id` | related project company, stored |
| `contract_id` | m2o jakh.project.contract, domain on project, optional |
| `partner_id` | res.partner, required; constraint: must equal its `commercial_partner_id` and must not be a company partner of a JAKH company |
| `role` | Selection: `employer` (Employer / Owner, صاحب العمل / المالك), `employer_rep` (Employer's representative, ممثل صاحب العمل), `pmc` (Project management consultant, استشاري إدارة المشروع), `engineer` (Engineer / supervision consultant, المهندس / الاستشاري المشرف), `sub_consultant` (Sub-consultant, استشاري فرعي) |
| `appointment_reference` | Char |
| `date_from`, `date_to` | Date |
| `authority_note` | Text, e.g. "PC 3.2: Employer approval needed for variations above X" |
| `state` | draft / active / ended, server-controlled (`action_activate`, `action_end`), audited `party.<state>` |
| `member_ids` | o2m |

Constraints:
- At most one active `employer` and one active `engineer` per contract, or per project when there is no contract.
- The project's company is in the user's companies.

**`jakh.project.party.member`**

| Field | Detail |
|---|---|
| `party_id` | required, cascade |
| `project_id`, `company_id`, `role` | related, stored |
| `partner_id` | Contact; constraint `child_of party.partner_id` |
| `user_id` | res.users, readonly, set only by the access wizard; constraint `user_id.share` is True |
| `function` | Char |
| `level` | Selection: `viewer` (read), `reviewer` (answer and comment), `signatory` (binding and value-bearing acts) |
| `show_amounts` | Boolean. Default True for employer/employer_rep/pmc/engineer, False for sub_consultant |
| `discipline_ids` | m2m `jakh.discipline`, routes RFIs and submittals to sub-consultants |
| `date_from`, `date_to` | Required expiry (default per decision D3) |
| `revoked_at`, `revoked_by`, `revoke_reason` | Server-controlled |
| `state` | Computed: invited / active / expired / revoked |
| `last_seen` | Related to `user_id.login_date` |

One user may hold only one role per project (constraint).

**Role × tool matrix** (code constant `ROLE_TOOLS`, documented in the addon README). The member's level then decides read, answer or sign.

| Tool | engineer | sub_consultant | employer / employer_rep / pmc |
|---|---|---|---|
| Documents shared or transmitted to the party | read | read (own disciplines) | read |
| RFIs | answer (reviewer+) | comment only | read (decision D9) |
| Submittals / material approvals | code (reviewer+) | co-review comment | read approved |
| Inspection requests (WIR/MIR) | schedule, inspect (reviewer+) | inspect own discipline | summary |
| Engineer's instructions / Notices | issue (signatory) | – | read; approve where gated |
| NCR / snags | raise, verify close (reviewer+) | raise | read |
| IPC certification | certify (signatory) | – | read certified, acknowledge |
| Variations / change events | value or consent (reviewer+) | – | approve where gated (signatory) |
| Claims / EOT | respond, determination (signatory) | – | read notified |
| Progress, milestones | read | read | read |
| Cash: invoiced, paid, retention, advance | – | – | read (if show_amounts) |
| Guarantees issued to the Employer | – | – | read |
| Photos, monthly reports | read | read | read |

**Migration**, in jakh_contract_admin `post_init_hook` (run before the jakh_portal 2.0 controllers):
- For every project with `partner_id`, create an active `employer` party (contract = the active contract when there is exactly one).
- For every existing share user whose commercial partner is that partner, create a member at level `reviewer` (today's acknowledge/dispute power), with `date_to` = today + 12 months.
- Audit `party.migrated`.
- Nobody loses access. New contacts need explicit membership.

### 3.2 Contract administration settings (`models/contract_admin.py`)

**`jakh.contract.administration`** (one per contract, unique `contract_id`). Kept separate because an active `jakh.project.contract` refuses writes.

| Field | Detail |
|---|---|
| `contract_id`, `project_id`, `company_id` | Links |
| `number_prefix` | Char, required, e.g. "TWR01"; locked once a number is issued |
| `commencement_date`, `time_for_completion` | Date |
| `eot_granted_days` | Computed: claims `eot_granted_days` + change events `time_granted_days`, de-duplicated by change_event link |
| `revised_completion` | Computed |
| `forecast_completion` | Computed: max `forecast_finish` of the latest accepted progress per WBS |
| `dnp_months` | Defects notification period |
| `certification_route` | `client_acknowledges` (today) / `engineer_certifies` (default when an active engineer party exists) |
| `employer_gate_variations` | none / above_threshold / all |
| `employer_gate_threshold` | Monetary, groups FINANCIAL |
| `employer_gate_eot` | Boolean |
| `employer_gate_instructions` | Boolean |
| `review_code_ids` | o2m |
| `clock_ids` | o2m |

**`jakh.contract.clock`**

| Field | Detail |
|---|---|
| `admin_id` | Parent settings record |
| `item_type` | Selection: rfi, submittal, programme_initial, programme_revised, wir_notice_hours, ncr_response, instruction_ack, variation_particulars, ipc_certification, ipc_payment, claim_notice_check, claim_response, claim_agreement, claim_determination, nod, minutes_comments |
| `days`, `basis` | basis = calendar / working |
| `source` | fidic_2017_default / particular_conditions / specification / practice_default |
| `confirmed_by`, `confirmed_at` | Readonly |
| `note` | Text |

**Seeded defaults** (button "Load default periods"):

| Item | Default | Source label |
|---|---|---|
| RFI | 7 working days | practice default |
| Submittal | 21 calendar days | FIDIC 2017 default |
| Programme | 21 days initial / 14 revised | FIDIC 2017 default |
| WIR notice | 24 hours | specification, unverified |
| NCR response | 7 days | practice default |
| Variation particulars | 28 days | FIDIC 2017 default |
| IPC certification | 28 days from the Statement | FIDIC 2017 default |
| Payment | 56 days from the Statement | FIDIC 2017 default |
| Claim notice check | 14 days | FIDIC 2017 default |
| Claim response | 42 days | FIDIC 2017 default |
| Agreement | 42 days | FIDIC 2017 default |
| Determination | 42 days | FIDIC 2017 default |
| Notice of dissatisfaction | 28 days | FIDIC 2017 default, background knowledge, verify |
| Minutes comments | 7 days | practice default |

Every edit is audited with before and after values (`contract_clock.changed`). Any unconfirmed FIDIC default shows a banner on internal and portal pages.

**Day arithmetic.** `jakh_contract_admin/tools/clock.py: add_days(env, company, start, days, basis)`:
- calendar basis: `start + days`
- working basis: `company.resource_calendar_id.plan_days(days, start_dt, compute_leaves=True)`, so UAE public holidays loaded as global leaves count. Only UAE dates, from the reviewed list.

**`jakh.review.code`**

| Field | Detail |
|---|---|
| `admin_id` | False = company default |
| `code` | Char |
| `name` | translate=True |
| `meaning` | translate |
| `proceed` | Boolean |
| `requires_resubmission` | Boolean |
| `closes` | Boolean |
| `sequence` | Integer |

Seeds, editable per project:
- A: Approved / no objection (proceed, closes)
- B: Approved as noted, incorporate comments (proceed, closes, no resubmission; decision D7)
- C: Revise and resubmit (no proceed, resubmit)
- D: Rejected (no proceed, resubmit)
- R: For record only (closes)

### 3.3 The shared formal-item framework (`models/items.py`)

**`jakh.contract.item.mixin`** (AbstractModel), inherited by every register:

| Field | Detail |
|---|---|
| `name` | Readonly number from `_jakh_next_number(item_type)` |
| `project_id`, `company_id` (related, stored), `contract_id`, `admin_id` | Computed from the contract |
| `party_id` | The addressed party (default: the active engineer) |
| `cc_party_ids` | m2m party |
| `subject` | Char |
| `discipline_id`, `location_id` (`jakh.project.location`), `wbs_id` | Links |
| `document_revision_ids` | m2m jakh.document.revision |
| `court` | contractor / engineer / employer / none |
| `court_since` | Datetime |
| `due_date` | Computed on each court change from `clock` and `basis` |
| `is_overdue` | Non-stored, with `_search_overdue` like assurance |
| `days_late` | Computed |
| `cycle` | Integer |
| `manager_id` | Internal res.users, default project manager, `share=False` |

Rules:
- **Numbering:** `jakh.contract.numbering` (company_id, admin_id, item_type, next_value; `SELECT … FOR UPDATE`). Format `{prefix}-{TYPE}-{seq:04d}`, plus `-R{nn}` for revisions. Immutable, never reused. Delete is allowed only in draft and leaves a gap. The format is decision D10.
- **Court transitions:** only `_jakh_move(state, court, action, note)`. It writes the state under sudo after the caller's checks, appends a log row and an audit event, schedules or clears activities, and queues the notification.

**`jakh.contract.item.log`** (append-only; create only through `_append` under sudo; write and unlink raise):

| Field | Detail |
|---|---|
| `res_model`, `res_id`, `company_id`, `project_id`, `cycle` | Which record and cycle |
| `action` | What happened |
| `actor_user_id`, `actor_party_id` | False = contractor |
| `recorded_on_behalf`, `source_reference`, `received_date` | For entries recorded from a letter |
| `from_state`, `to_state`, `from_court`, `to_court` | Transition |
| `note`, `decision_code`, `amount`, `days` | Content |
| `signature_attachment_id`, `identity_checked` | Sign-off evidence |
| `prev_hash`, `hash` | sha256(prev_hash ‖ canonical JSON of the row), chained per (res_model, res_id) |

- `_verify_chain()` is exposed to auditors as the button "Verify history".
- This is tamper-evident, not tamper-proof (a database superuser can rebuild a chain). Never call it "unalterable".

**`jakh.contract.response`** (append-only, create only under sudo or through the on-behalf wizard):

| Field | Detail |
|---|---|
| `res_model`, `res_id`, `cycle` | Which record and cycle |
| `party_id`, `member_id`, `user_id` | Who answered |
| `kind` | official / co_review / comment / valuation / determination / acknowledgement |
| `code` | m2o jakh.review.code, or a Char for results |
| `comment` | Text, max 4000 |
| `amount` | Monetary |
| `days` | Integer |
| `attachment_ids` | m2m |
| `signed` | Boolean |
| `recorded_on_behalf` | Boolean |
| `source_reference` | Char |

Unique `(res_model, res_id, cycle, party_id)` where `kind='official'`.

Use this instead of `mail.thread` portal chatter on internal records. JAKH posts internal notes to the chatter (approval routes, deductions), and the portal must never show them.

**`jakh.contract.item.receipt`**: `(res_model, res_id, cycle, party_id, user_id, first_seen_at)`. Created on first portal open, or when an email deep link is followed while signed in. This is the "received" acknowledgement shown to both sides.

**Portal uploads** go through a single helper:
- max 10 files of 20 MB each
- allowed: PDF and raster images, plus DWG and Office files if decision D8 allows them
- stored `public=False`; the type is sniffed on the server, and HTML or SVG is refused
- linked to the response, never to the internal record's chatter

### 3.4 Registers (each `mail.thread` + `mail.activity.mixin` + the mixin, `_check_company_auto`)

**`jakh.rfi`** (`models/rfi.py`)
- Fields: `question` (required), `proposed_solution`, `spec_section`, `required_by`, `cost_impact` and `time_impact` (none / possible / yes), `answer` (Text, readonly, copied from the official response), `answered_at`, `change_event_id`, `previous_id` (re-issue chain), `closing_note`.
- States: draft → submitted (court engineer, clock `rfi`) → answered (court contractor) or returned ("contractor's own responsibility", court contractor) → closed, or void.
- Close rule: when either impact is `yes`, closing requires a `change_event_id` (button "Raise change event": origin `rfi`, reference = number) or a `closing_note`.
- Answering: only an engineer member at reviewer level or above gives the official answer; sub-consultants give `co_review` only.

**`jakh.submittal`**
- `submittal_type`: shop_drawing, material, method_statement, sample, prequalification, itp, programme, other.
- Material fields: `product_id`, `supplier_id`, `manufacturer`, `origin_country`, `compliance_statement`.
- Other fields: `sample_reference`, `required_on_site`, `procurement_lead_days`, `revision` (00, 01…), `previous_id` / `next_id`.
- `log_state`: draft / submitted / under_review / returned / closed / superseded / void.
- Review fields: `review_code_id` (readonly, from the official response), `proceed` (related to the code), `returned_attachment_ids` (the Engineer's marked-up files).
- Resubmission: "Create revision" copies into `R+1`, links the two and supersedes the old one.
- The internal button "Apply consultant code to document revisions" (group_document_controller) calls the existing `jakh.document.revision` approve or reject as the Document Controller. That keeps internal accountability and makes A/B revisions `current`.

**`jakh.transmittal`**
- Fields: purpose (for approval / information / construction / record), `party_id`, `cc_party_ids`, `line_ids` (document revisions, submittals), `sent_at`.
- States: draft → sent; acknowledgement comes from receipts.
- **Document visibility rule for portals:** a revision is visible to a party only if it is on a transmittal sent to it (to or cc), or attached to an item addressed to it.

**`jakh.inspection.request`**
- Fields: `kind` wir/mir; `itp_document_id`; `point_type` hold/witness/surveillance; `requested_for` Datetime; `notice_given_at`; `inspector_member_id`; `site_receipt_id` (MIR, `jakh.site.receipt`); `material_submittal_id`; `result` (approved / approved_with_comments / rejected / not_ready); `inspected_at`; `photo_ids`; `ncr_id`.
- Warning on submit: an MIR without an approved (A/B) material submittal, or notice shorter than `wir_notice_hours`.
- States: draft → requested (engineer) → scheduled → inspected (contractor) → closed. A `rejected` result offers "Raise NCR", which creates a linked `jakh.assurance.case` (kind ncr).
- Certificate warning, not a block (decision D11): `action_submit` on a payment certificate lists WBS lines with open rejected WIRs or open engineer NCRs.

**`jakh.engineer.instruction`**
- Fields: `kind` (engineer_instruction 3.5, site_instruction, notice, confirmation_of_oral by the contractor); `clause` (Char); `instruction`; `issued_at`; `issued_by_member_id`; `acknowledged_by` / `acknowledged_at` (internal); `contractor_position` (no_change / constitutes_variation / notice_of_claim); `change_event_id`; `claim_id`; `employer_approval` (not_required / pending / approved / rejected).
- `constitutes_variation` creates a change event (origin `engineer_instruction`) and starts the `variation_particulars` clock on the contractor side.
- `confirmation_of_oral` is sent by the contractor to the Engineer for written confirmation.

**`jakh.ipc.certification`** + `jakh.ipc.certification.line`
- Created by the new internal action **"Send Statement to Engineer"** on a `jakh.payment.certificate` in `approved` or `invoiced` (groups commercial, finance or manager).
- Fields: `certificate_id`, `cycle`, `statement_date` (default today), `certification_due` (+28), `payment_due` (+56).
- Lines are a snapshot: per measurement and variation line, applied cumulative quantity, contract rate and applied amount; then `certified_quantity` (default = applied), `certified_amount`, `difference`, and `reason` (required when the difference is not 0). Extra `withheld` lines carry an amount and a reason.
- Totals use the same formula as `jakh_operations/services/certificate_amounts` for retention, cap, advance recovery and net. Confirm the function is pure before reusing it. Otherwise one shared function, with a test that both give equal results for equal quantities.
- States: with_engineer → certified (signatory, signature, identity check) or returned (reason; FIDIC discourages withholding a whole certificate, so the page warns about it).
- **The certificate itself never changes.** Invoicing stays on `action_create_invoice` from the contractor-approved figures, and the variance is shown to the QS and finance. Invoicing on the certified amount is decision D5 and a functional change to invoicing; it must go through the pending-review reconciliation first.

**`jakh.employer.decision`** (append-only, create only under sudo)
- Fields: `res_model`, `res_id`, `cycle`, `requested_at`, `requested_by` (internal user, or an engineer party when the Engineer recommends), `amount`, `days`, `decision` (approved / approved_with_conditions / rejected), `conditions`, `member_id`, `user_id`, `signature`, `identity_checked`.
- Request button "Request Employer approval" on variation, change event, claim EOT and instruction when the contract gate applies.
- **Gate:** in `jakh_contract_admin`, override `jakh.project.variation.action_approve`. If the contract's `employer_gate_variations` applies (all, or abs(amount) ≥ threshold) and there is no `approved*` decision for the current `client_cycle`, raise a UserError (EN/AR) naming the gate.
- The default is `none` on existing contracts, so current behaviour is unchanged. The legacy `jakh.client.response` approve/reject stays readable but new decisions go here.
- This fixes the "advisory only" defect when the owner turns the gate on.

**Extensions to existing models**
- **`jakh.assurance.case`:**
  - New fields: `raised_by_party_id`, `inspection_request_id`, `contractor_root_cause`, `contractor_correction`, `contractor_corrective_action`, `contractor_preventive_action`, `proposed_close_date`.
  - New server method `_jakh_portal_raise(values, member)`, which creates a case already `submitted` under sudo after the member checks. The existing create guard stays for everyone else.
  - Engineer verification comes from the portal: `closed`, or `not_accepted` (back to `in_progress`, with an extra log entry).
- **`jakh.claim`:**
  - New fields: `notice_received_by_engineer`, `engineer_check_due` (+14), `late_notice_objection_date`, `engineer_response_due` (detailed + 42), `agreement_due`, `determination_due`, `deemed_rejected` (computed: determination due passed with no determination), `nod_due`, `determination_amount` / `determination_days` (FINANCIAL), `engineer_response_ids`.
  - The cron `_cron_time_bars` is extended to the engineer-side clocks, with reminders to the claim's internal user.
  - The Engineer's portal response kinds: receipt, late-notice objection, request for particulars, response on basis, determination (signatory).
- **`jakh.project.variation`:** `client_cycle`, `engineer_valuation_ids` (responses of kind valuation, with amount and days), `shared_attachment_ids` (attachments explicitly marked for the client).
- **`jakh.change.event`:** `share_with_parties` (Boolean, default True once `submitted`), `rfi_id`, `instruction_id`.
- **`jakh.progress.report`** (new, small): project, period, PDF attachment, snapshot of % planned/actual, forecast completion, EOT granted, `issued_at`, sent to parties. The Engineer and Employer acknowledge it through receipts.

## 4. Access control

**Portal users get no ACL rows on any JAKH model.** Tests assert that `ir.access` for `base.group_portal` touches no `jakh.*` model.

**Internal ACLs** in `jakh_contract_admin/security/ir.access.csv`, following the existing format:

| Model | Read | Write/create | Scope row (no group) |
|---|---|---|---|
| party, member | base.group_user | group_manager, group_project_manager, group_document_controller (`ru`/`c`, no `d` once active) | `[('project_id','access','read')]` |
| contract.administration, clock, review.code | base.group_user | group_manager, group_commercial, group_project_manager | `[('project_id','access','read')]` |
| rfi, submittal, transmittal, engineer.instruction | base.group_user | group_manager, group_project_manager, group_technical, group_document_controller | project access |
| inspection.request | base.group_user | + group_quality | project access |
| ipc.certification(+line) | group_commercial, group_commercial_reviewer, group_finance, group_project_manager, group_manager, group_auditor | group_commercial, group_finance, group_manager (lines `ru` only while with_engineer) | project access |
| employer.decision, contract.response, item.log, item.receipt | base.group_user (r) | none (sudo or wizard only) | project access |
| numbering | none | none (sudo) | — |

- `group_auditor` reads everything.
- Python guards (`require_role`) follow the existing style, and unlink is refused after submit.

**Controller authorization** (`jakh_portal/controllers/access.py`):
- `_member(project_id, tool, level='viewer')` returns the member row or raises `not_found()`.
- It checks that the member is active, today is within `[date_from, date_to]`, `party.state == 'active'`, the role carries the tool, and the level is high enough.
- It also checks that the project's company is one of the user's companies.
- Every record route loads the record under sudo and then checks `record.project_id == member.project_id` plus the tool's visibility rule (addressed to or cc the party, transmitted, `share_with_parties`, state allowlist).
- POST actions additionally require the level, and binding acts require `signatory` + `_require_identity()`. If `identity-check-last` is older than 10 minutes, redirect to `/web/session/identity?redirect=<page>`.
- CSRF stays on (the default).

**Read models** (`jakh_portal/controllers/views.py`): new pages receive plain dicts built from explicit field allowlists, never sudo recordsets of JAKH models. Templates therefore cannot walk to `rom_cost`, `estimated_cost`, `margin`, `cost_estimate`, budgets, commitments, subcontract prices, `review_note` or the chatter. Monetary values are formatted in the builder (`formatLang`) and dropped entirely when `show_amounts` is False.

**Files** (`/my/jakh/files/<attachment_id>`):
- Served only if the attachment belongs to a response, transmittal line or item visible to the member.
- PDF as `attachment` disposition; raster images inline.
- Headers: `nosniff`, CSP `default-src 'none'`, private cache.

## 5. Consultant portal (Engineer and sub-consultants)

Templates live in `jakh_portal/views/portal_consultant_templates.xml`, with shared pieces in `portal_common_templates.xml`: tab nav, court badge, due chip, timeline from item.log, receipt line, upload block, signature block, unconfirmed-clock banner.

| Route | Purpose | Level |
|---|---|---|
| `GET /my/jakh/court` | "My court": every item with court=engineer across member projects, sorted by due date; filters project/type/overdue/discipline; counts by type | viewer |
| `GET /my/jakh/projects/<id>` | Engineer overview: open items per register, overdue count, IPCs awaiting certification, claims with clocks, latest progress, recent photos | viewer |
| `GET /my/jakh/projects/<id>/<register>` | Lists: rfi, submittals, inspections, instructions, ncr, certifications, variations, claims, documents, reports | viewer |
| `GET /my/jakh/rfi/<id>`; `POST …/answer`, `…/return`, `…/comment` | Official answer (engineer reviewer+), return as the contractor's responsibility, co-review comment | reviewer / sub_consultant |
| `GET /my/jakh/submittals/<id>`; `POST …/review` (code, comments, marked-up files), `…/comment` | Coding by the Engineer; co-review by sub-consultants | reviewer |
| `GET /my/jakh/inspections/<id>`; `POST …/schedule`, `…/result` (result, comments, photos, signature), `…/ncr` | Inspection | reviewer |
| `GET /my/jakh/instructions/new`, `POST /my/jakh/instructions` | Issue an Engineer's instruction or Notice (signature, identity check) | signatory |
| `GET /my/jakh/ncr/<id>`; `POST …/verify` (closed / not accepted), `POST /my/jakh/projects/<id>/ncr` | Raise and verify NCRs and snags | reviewer |
| `GET /my/jakh/certifications/<id>`; `POST …/certify`, `…/return` | Line grid applied vs certified with reasons; totals; certify (signature, identity check) | signatory (view: reviewer with show_amounts) |
| `GET /my/jakh/variations/<id>`; `POST …/valuation` | Engineer's assessed amount and time, consent to a 13.3.2 proposal | reviewer |
| `GET /my/jakh/claims/<id>`; `POST …/respond`, `…/determination` | Clocks shown (14/42/42/28) with deemed outcomes in plain words | reviewer / signatory |
| `GET /my/jakh/files/<attachment_id>` | Safe download | viewer |

Every page shows: number, revision and cycle; court; due date and days late; the contractual basis with the "check Particular Conditions" note; the receipt line ("Received by X on …"); and the timeline. Answers recorded on behalf show "Recorded by the contractor from letter <ref> dated <date>".

## 6. Owner portal (Employer, Employer's representative, PMC)

The project overview at `/my/jakh/projects/<id>` replaces today's single tables, and the role decides which sections show. All queries are batched (`read_group`).

- **Contract sum:** original (sum of contract lines, quantity × rate), approved variations, pending variations submitted to the client, revised sum.
- **Money:** certified to date (Engineer-certified when the route is `engineer_certifies`, else the approved certificate's cumulative), invoiced, paid, outstanding and overdue (posted invoices), retention held and released, advance paid and recovered (cash documents).
- **Time:**
  - Time for Completion, EOT granted and claimed, revised and forecast completion.
  - Planned % vs actual % and an S-curve from accepted `jakh.project.schedule.progress`, shown as percentages only, never PV/EV money.
  - Milestones and critical activities (`jakh.schedule.activity` with milestone or critical; late = `finish_variance > 0`).
- **Needs your attention:**
  - decisions in the Employer's court
  - overdue items by party and days late
  - claim clocks and deemed outcomes
  - open NCRs by severity
  - Code C/D submittals that have open WIRs
  - guarantees expiring within 60 days
  - overdue invoices

| Route | Content |
|---|---|
| `/my/jakh/projects` | Projects where the user is an active member (existing page, membership-based) |
| `/my/jakh/projects/<id>/approvals` | Employer decisions inbox: variations, change events, EOT, gated instructions; `POST /my/jakh/decisions/<model>/<id>` (signatory + signature + identity check when value-bearing) |
| `/my/jakh/projects/<id>/cash` | Certificates and certifications with due dates (statement + 56), invoice links to `/my/invoices/<id>`, retention and advance, guarantees issued to the Employer (kind, bank, amount, expiry, state) |
| `/my/jakh/projects/<id>/changes` | Change events with `share_with_parties`: title, basis, time asked/granted, revised completion, linked owner variations at client value; claims once notified (decision D9) |
| `/my/jakh/projects/<id>/documents` | Transmitted revisions plus current IFC drawings shared with the Employer |
| `/my/jakh/projects/<id>/issues` | Engineer NCRs and snags (incidents hidden by default, D9) |
| `/my/jakh/projects/<id>/photos` | Existing feed with month and location filters, paged |
| `/my/jakh/projects/<id>/reports` | Monthly progress reports (PDF) with acknowledgement |
| `/my/jakh/certificates/<id>` | Existing page: shows the certified figures and the variance from the Engineer when one exists; acknowledge or dispute per cycle (only on the `client_acknowledges` route) |
| `/my/jakh/variations/<id>` | Existing page plus change event, time impact, shared attachments, Engineer's valuation, decision form |

**Home cards** (`data/portal_entries.xml`, new records, `noupdate="1"`):
- "Contract administration" → `/my/jakh/court` (counter `jakh_court_count`)
- the existing "Construction projects" card, renamed "Your projects"

**Look:**
- `jakh_portal/static/src/portal.scss` in `web.assets_frontend` adds JAKH tokens: cards, status chips and court badges. Use logical Bootstrap classes (`ms-`/`me-`, `text-end`) so the reviewed RTL compiler flips them.
- No Odoo branding. Native `/my/invoices` and `/my/security` stay linked from the JAKH nav.
- Target on demo data: project overview under 300 ms and 60 queries, enforced with an `assertQueryCount` test.

## 7. Internal side

- **Menus:** a new area "Contract administration" / "إدارة العقود" on the home screen (via `jakh_core` NATIVE_APPS/area mechanism or the jakh menus in the addon), shown to PM, Technical Office, Document Controller, Commercial, Quality, Planner, Director and Auditor. Entries:
  - RFIs
  - Submittals
  - Transmittals
  - Inspection requests
  - Engineer's instructions
  - Engineer certifications
  - Employer decisions
  - Client and consultant responses
  - Project parties
  - Contract administration settings
  - Ball in court: a list or pivot over every item, grouped by court, with days late
- **Workspaces:** add these menus to the designation workspaces (`jakh_core/models/workspace.py`). The existing test that "every workspace lists only menus its designation can open" must stay green.
- **Activities:** every portal response, decision, certification, inspection result or new NCR schedules an activity for `manager_id` (or the project manager), so "My approvals and activities" shows it.
- **On-behalf wizard** `jakh.contract.response.record` (group_document_controller; group_commercial for certifications):
  - Inputs: item, party, kind, code or result, comment, letter reference, received date, scanned letter (required).
  - It creates the response with `recorded_on_behalf=True` and logs it.
  - It cannot sign as the external party and cannot create an `employer.decision` marked signed.

## 8. External access setup (invitations)

**Wizard** `jakh.external.access` (TransientModel, jakh_contract_admin), opened from the project and the party form, for group_manager, group_document_controller and group_project_manager (projects they manage only).

Steps: project → party (pick one, or create with company partner and role) → contact (existing child partner, or new with name, email, language en_US/ar_001) → level, show_amounts, disciplines, `date_to` → preview (the tools this role sees, in plain EN/AR) → apply.

Apply does the following under sudo:
1. Find or create the `res.users`: `share=True`, `group_ids = [Command.set([base.group_portal])]`, `no_reset_password` context. Refuse if the partner already has an internal user, or if the user would carry any non-portal group (checked after create).
2. Create or reactivate the member.
3. Audit `external_access.granted` with role, level and projects.
4. Optionally email the invitation.

This does not touch `jakh.access.setup`, which keeps refusing portal groups, or the admin-only native wizard. `auth_signup.invitation_scope=b2b` stays.

- **Invitation email:** `mail.template` `jakh_contract_admin.mail_external_invitation`, EN/AR by partner language. It names the project, the role and the inviting company, links to set a password (auth_signup token, `create_user=1` reset like `access_invitation.py`), and mentions passkeys and 2FA at `/my/security`.
- **Revoke:** `member.action_revoke()` requires a reason, and access ends at once. The optional "Also remove portal sign-in" archives the user only if it has no other active memberships and no subcontract agreements. Audited.
- **Expiry:** a daily cron marks expired members. It warns the inviter 14 days before, and the party's internal manager when no members are left.

## 9. Notifications

- **mail.template records** (EN and AR, rendered in the partner's language), each with a deep link to the `/my/jakh/...` page (sign-in required; no access-token links, since JAKH models deliberately do not inherit `portal.mixin`).
  - To the Engineer: new RFI, submittal, inspection request (with time), Statement for certification, NCR response ready, claim notice, confirmation of oral instruction.
  - To the Employer: decision requested, IPC certified, monthly report issued, guarantee nearing expiry (decision D9).
- **Delivery:** a per-member preference, immediate or daily digest (default digest). The cron `_cron_contract_reminders` sends due-in-2-days and overdue digests per member and runs only clocks in the external court.
- **Internal side:** activities, not email.
- **Mail server:** this needs production outgoing mail configured. That is an owner step, and the design does not claim delivery.

## 10. English and Arabic

- **Translations:** every model label, selection, template term, mail template and portal entry goes in `jakh_contract_admin/i18n/ar.po` and `jakh_portal/i18n/ar.po`, with 0 untranslated. `tests/test_arabic_catalogs.py` gains the new module.
- **Glossary to confirm with the owner (D2):**

| English | Arabic |
|---|---|
| Engineer | المهندس |
| Employer | صاحب العمل |
| Employer's representative | ممثل صاحب العمل |
| RFI | طلب استيضاح |
| Submittal | طلب اعتماد |
| Material approval | طلب اعتماد مواد |
| WIR | طلب فحص أعمال |
| MIR | طلب فحص مواد |
| NCR | تقرير عدم مطابقة |
| Engineer's instruction | تعليمات المهندس |
| Interim payment certificate | شهادة دفع مرحلية |
| Extension of time | تمديد مدة الإنجاز |
| Ball in court | لدى من الإجراء |

- **Numbers and dates:** record numbers stay in Latin digits (searchable; Arabic-digit search already works in Cmd+K). Dates follow the user's language format. The certificate and certification PDFs use the governed PDF service with RTL.

## 11. Build order (each slice is a release-sized, verifiable step)

Every slice ends with:
- native tests on a **new** synthetic cluster (`scripts/native_staging.py prepare/install/test`)
- the portable suite and the Arabic catalogs
- a browser check through View as, on desktop, at phone width and in Arabic
- `verify_publish_tree` ok, then commit and push

| # | Slice | Done when |
|---|---|---|
| S0 | Portal fixes (section 2) | Cards visible on `/my`; submitted IPC 404; cycle-2 response; activities |
| S1 | Parties, members, migration, external access wizard, invitation, revoke/expiry; controllers switch to membership; View as personas: keep `portal.client` (relabel "Owner (client) portal", its user becomes an employer_rep signatory) and add `portal.consultant` → `/my/jakh/court`; seed contacts | Scoping matrix test green; existing client users keep access; personas start and return |
| S2 | Owner overview from existing data (contract sum, certified, invoiced, paid, retention, advance, guarantees, progress %, milestones, change events, photos filter, attention list) | Owner sees real demo figures; no internal sentinel leaks |
| S3 | Framework: contract administration settings, clocks + `add_days`, numbering, item mixin, log hash chain, responses, receipts, on-behalf wizard, Ball-in-court list, internal menus | Clock and chain tests green |
| S4 | RFIs + consultant "My court" + notifications | Full RFI loop through the portal and on behalf; impact → change event |
| S5 | Submittals, review codes, transmittals, document sharing (consultant and owner documents tabs), apply code to document revisions | A/B/C/D loops with a revision chain |
| S6 | WIR/MIR, engineer NCR/snag raise and verify, certificate warning | Rejected WIR → NCR → verified close |
| S7 | Engineer's instructions, contractor position → change event, Employer decisions and the variation gate (off by default) | Gate on blocks approval; gate off is unchanged |
| S8 | IPC certification (Statement → certify) and owner payment-due view | Certificate, invoice and payment untouched; variance visible |
| S9 | Claims: engineer clocks, deemed outcomes, determinations, owner claim view | Clocks and deemed rejection shown |
| S10 | Progress reports, programme submittal type, minutes and recordings hook (after the meeting/video workstream) | Reports acknowledged |
| Later | Offline phone capture for inspectors (WIR/MIR/NCR), with defined conflict rules | Not in this design's acceptance |

## 12. Tests to write

**In `jakh_portal/tests/`:**
- `test_portal_home.py`: `/my/counters` returns non-zero for client, owner, consultant and subcontractor; zero for a revoked member.
- Update `test_portal.py`: real certificate figures (no SQL), submitted-state 404, per-cycle responses, invoice link only when posted.
- `test_portal_scoping.py` (HttpCase): a matrix of personas against every route, expecting 200/303/404.
  - Personas: employer viewer, employer signatory, engineer reviewer, engineer signatory, sub-consultant (own vs other discipline), subcontractor, a client of another project, an expired member, a revoked member, a member of another company's project, an internal user without project access.
  - Covers every GET and POST route and file download.
- `test_portal_leaks.py`: seed sentinel values (for example 987654.32 in `rom_cost`, `estimated_cost`, budget, subcontract price, `review_note`, an internal chatter note). Assert that no portal response body contains them, and that amounts are absent when `show_amounts` is False.
- `test_portal_views.py`: read-model builders return only primitives, lists and dicts (no `BaseModel`).
- `test_portal_signoff.py`: a signatory action without `identity-check-last` redirects to `/web/session/identity`; with it, the decision is created with `identity_checked=True` and a signature attachment; a reviewer cannot sign.

**In `jakh_contract_admin/tests/`:**
- `test_parties.py`: one engineer and one employer per contract, contact child_of, share-only user, one role per project, the migration creates parties and members.
- `test_external_access.py`: a PM can invite only on own projects; the created user has only `base.group_portal`; refused when an internal user exists; revoke; expiry cron; audit rows; the invitation renders in Arabic for `ar_001`.
- `test_clocks.py`: calendar vs working days with a UAE public-holiday global leave; court change pauses and restarts; recalculation per cycle; overdue search; an unconfirmed FIDIC default is flagged.
- `test_item_log.py`: create only under sudo, write and unlink raise, `_verify_chain` passes, then fails after a direct SQL update.
- `test_numbering.py`: concurrent next numbers are unique, immutable and never reused; prefix locked after first issue.
- `test_rfi.py`, `test_submittal.py`, `test_inspection.py`, `test_instruction.py`: state machines, level and role checks, close rules, revision chain, code semantics, MIR warning, WIR → NCR.
- `test_certification.py`: the certificate and the invoice stay unchanged; reasons are required on differences; 28/56-day dates; totals equal the certificate formula for equal quantities; the owner sees only certified.
- `test_employer_gate.py`: gate off is the regression of current approval; gate on blocks without a decision for the current cycle; above-threshold logic; a rejected decision blocks.
- `test_claim_engineer_clocks.py`: 14-day check, 42-day response, deemed rejection, 28-day notice of dissatisfaction.
- `test_notifications.py`: templates queued in the partner's language with a deep link; digest grouping.
- `test_menus_workspaces.py`: new menus are visible only to designations that can open them.

**Elsewhere:**
- `jakh_branding/tests/test_view_as.py`: consultant persona start and return, the share-only guard, audit.
- Repository tests: `tests/test_arabic_catalogs.py`, `tests/test_demo_seed.py` / `test_connected_demo_seed.py` (the new seed objects exist), `tests/test_rtl_layout.py` for portal.scss, and `tests/test_ci_workflow.py` / `test_lean_runtime.py` for the module lists.

**Demo seed** (`scripts/seed_sales_demo_field.py` `portals()`):
- A fictional consultant firm with a "(Demo)" suffix, a Resident Engineer (signatory) and an MEP sub-consultant (reviewer). Rania Saeed (Demo) becomes the employer_rep signatory.
- Three RFIs (one overdue, one answered with cost impact → change event), four submittals (A, B, C with an R01 resubmission, one pending), two WIRs (approved; rejected → NCR), one instruction, one certification certified with a difference, and one pending Employer decision.
- Dates on UAE working days through `scripts/uae_calendar.py` only.

## 13. Owner decisions needed

| # | Decision |
|---|---|
| D1 | "Owner portal" means the Employer (assumed here), not JAKH's own director. |
| D2 | Party roles list and the Arabic glossary. |
| D3 | Default access expiry, e.g. contract completion + DNP, or 12 months rolling. |
| D4 | Employer approval gates: binding or advisory by default on new contracts; variation threshold; EOT and instruction gates. |
| D5 | Invoice on the Engineer-certified amount instead of the contractor-approved figures. This changes invoicing and needs the pending-review reconciliation first. |
| D6 | May consultants raise NCRs and issue instructions directly in JAKH, or only through letters recorded on behalf? Both are designed; pick the default. |
| D7 | Default review code set; whether code B needs resubmission. |
| D8 | Allowed upload types and sizes (DWG and Office?). |
| D9 | What the Employer sees: claims (notified only?), incidents (hidden by default), RFIs, the list of the contractor's own guarantees. |
| D10 | Number format and the prefix per contract. |
| D11 | Open rejected WIRs or NCRs: warn on payment certificates (designed) or block them. |
| D12 | Signature and consent text in EN/AR for binding acts, approved by the owner or their lawyer. These are simple electronic signatures, not TDRA-qualified ones, and nothing should claim legal equivalence. |
| D13 | Whether to store IP addresses in the decision log (privacy). The default stores user, time and identity-check only. |
| D14 | Pricing: are external portal users free under the $7/user offer? Verify that the subscription count excludes share users. |
| D15 | AI page assistant (separate workstream) on portal pages: off for external users until the owner decides. The provider key is entered by the owner in Settings, never in chat or source. If enabled, it reads only the page's read model. |
| D16 | Meeting minutes and recordings in the portals: participant consent text and recording retention. This depends on the meeting/video workstream. |
| D17 | Confirm each FIDIC default period against the project's Particular Conditions, and set the record retention period (10-year decennial liability + 3 years to sue). |

## 14. Limits not to claim

- FIDIC day counts come from secondary sources and must be checked against the Red Book and the Particular Conditions.
- No legal effect of signatures is claimed.
- The hash chain is tamper-evident only.
- There is no offline mobile capture in this design.
- Email delivery depends on production mail setup.
- Odoo's server accepts any file type unless the upload helper refuses it.

All findings above come from reading the code under `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons` and `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons`. Nothing was run.