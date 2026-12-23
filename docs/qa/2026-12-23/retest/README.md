# Bilingual regression retest

**Deployment held** · 24 December 2026 · [PR #53](https://github.com/jame17291-sys/JAKHERP/pull/53) · [Baseline](../README.md)

The original run is preserved. Focused fixes were tested on `b4b7a56e` and search translations on `2b1e3927`. The follow-up revision adds Arabic validation and maintenance labels. Local browser runs used two isolated synthetic databases with cron disabled. No live company, live demo records, customer credentials or external delivery were used.

| Check | English | العربية |
| --- | --- | --- |
| Employee kanban and activity | PASS | PASS |
| Trial and signed-out kiosk paths | 2 PASS, LTR | 2 PASS, RTL |
| [Navigation defaults](labels.md) | 33 compared | 32 translated and finance heading corrected |
| [Previously empty forms](forms.md) | 20/20 PASS | 20/20 PASS |
| [All restricted forms and dialogs](forms.md) | 24 forms and 11 dialogs PASS | 24 forms and 11 dialogs PASS |
| Filter and grouping execution | 2,764 PASS | 2,764 PASS |
| Button handler or action-view checks | 337/955 PASS | 338/955 PASS |
| Browser button outcomes | 950/955 PASS | 950/955 PASS |

**950 of 955 controls passed in both languages. Five remain unavailable.** The [original snapshot](https://github.com/jame17291-sys/JAKHERP/tree/8384fb8b/docs/qa/2026-12-23/retest) had 362 bilingual passes. The 588 distinct updates in PR #53 through `e42e9af6` change click columns only. These are cumulative results. Optional integrations used expanded fixtures, offline substitutes and, for Hungarian EDI, a QA-only Arabic catalog.

| Unavailable in EN and AR | Supported path or boundary |
| --- | --- |
| CRM enrichment | Maintain lead details manually. External enrichment stays disabled. |
| Purchase Receive | Use the linked stock transfer. |
| Settings 584 | Use delivery methods where installed. The marketplace stays hidden. |
| Settings IAP account | Credits and portal shortcuts stay suppressed. No purchase tested. |
| Work calendar 96 | HR provides Employees and Materials instead. |

Visibility evidence earns no click credit. Owner acceptance is pending. See the [handover](https://github.com/jame17291-sys/JAKHERP/pull/53#issuecomment-8009931177) for outstanding diagnostics and release gates.

The server and click counts overlap. OPEN means no completed check, including cases without a matching record. HIDDEN means the sampled record did not expose the control. REVIEW identifies a response that still needs a business-specific check. A successful click verifies the indicated outcome only. Roles, validation, audit entries and reversals need separate evidence before release.

- Filter results by model and action — [1](filters-1.md) · [2](filters-2.md) · [3](filters-3.md) · [4](filters-4.md) · [5](filters-5.md) · [6](filters-6.md) · [7](filters-7.md)
- Button results by model, control and language — [1](buttons-1.md) · [2](buttons-2.md) · [3](buttons-3.md)

## Findings

- [x] **QA-01** The employee onboarding template omits seven unshipped optional app cards. Neither kanban nor activity requested missing assets on retest.
- [x] **QA-02** Both menu paths opened the expected language and direction. The trial path uses the authenticated user's language. The normal launch carries a supported language through the native logout. Direct kiosk links retain the company default. No check-in or check-out was submitted.
- [x] **QA-03** All 32 unchanged navigation labels and the finance heading were rechecked. Search views received 81 translated phrases across 174 filter entries. Only four numeric percentage thresholds remained identical. This checks for Arabic text. It does not certify linguistic quality.
- [x] **QA-04** The 11 native PDF checks passed. A separate invoice run also passed. Visual review and PDFKit text extraction showed the complete number in the heading and payment reference. The test now allows horizontal spacing around slashes while checking the full identifier.
- [x] **QA-05** All 20 missing existing-record screens opened in each language. The fixtures included connected construction records, a supplier submission followed by revocation, training, history and synthetic scheduler rows. Some read-only records were populated directly through the isolated ORM. Opening a record does not prove its entire parent workflow.
- [ ] **QA-06** Complete the remaining button cases. Hidden controls require matching roles, records or workflow states. A rejection or unverified modal stays open. Real external sends, payments, account changes and third-party connections were excluded.
- [ ] **QA-07** Broader role, responsive, accessibility, print, export and non-menu coverage is still incomplete. Keep release blocked until required evidence passes.

## Follow-up on the 684 unfinished controls

Each language was checked against the action inventory. A matching form was sampled with up to four records and the available notebook tabs. Controls embedded in other views require their own navigation. Visibility is recorded separately from execution. The same button can be available under more than one menu.

| Current browser result | English | العربية |
| --- | --- | --- |
| HIDDEN | 281 | 281 |
| OPEN fixture | 190 | 190 |
| OPEN other view | 66 | 66 |
| OPEN visible | 45 | 46 |
| PASS | 92 | 91 |
| REVIEW hire dates | 1 | 1 |
| REVIEW setup | 1 | 1 |
| REVIEW state | 3 | 3 |
| REVIEW target | 5 | 5 |

OPEN fixture needs an eligible record. OPEN other view needs a list, nested line, wizard or other entry point. OPEN visible needs an outcome check. HIDDEN needs different data, role or state. REVIEW and ERROR require investigation and are excluded from passes. The prior 271 completed controls remain in the full tables.

### Confirmed defect and retest

- [x] **QA-08** Owner payment certificates, subcontract payment certificates and subcontract cash documents offered payment on settled records. The native wizard refused because the balance was zero. Show the action only for a posted move with a nonzero residual, subject to the finance role and document state.
- [x] Confirmed the three controls were hidden, then temporarily unreconciled one matched synthetic journal pair per document. In English and Arabic the buttons opened the amount and journal fields with no payment submitted. Reconciled each original pair again, verified all three residuals were zero and rechecked all six hidden states.
- [x] The two native accounting suites passed all 13 tests with draft, outstanding and settled assertions. No accounting permission or posting rule changed.

### Additional workflow evidence

- Estimates moved through review, return, resubmission, approval and handover. Rate approval and retirement passed. The assigned project manager rejected separate equipment requests. Approval remains open because the request stayed submitted after the first decision.
- Separate synthetic supplier and subcontract submissions were accepted and rejected with review notes. The temporary supplier membership was revoked. Some application fixtures were created directly using the isolated ORM. The accepted state alone does not prove the quantities or downstream accounting.
- Both employment contract PDF options produced PDFs. The project export parsed as Microsoft Project XML with tasks and WBS codes. RFQ composition opened without delivery. Stock transfer locking was toggled and restored. Account and access wizards were opened without confirming account changes.
- The WIP adjustment requires an approved policy. The closed account and cash approval tests met reconciliation and advance-limit checks. Valid positive fixtures remain outstanding. The quotation action opened document setup. No message was sent.
- An initial service-worker console warning occurred with browser registration blocked by the harness. The browser was rerun with registration allowed for the message composer and transfer checks. The project burndown action passed with keyboard activation. These cases do not establish cross-browser or full accessibility coverage.

## Reproduction and scope

1. Use isolated native staging with synthetic owner accounts, a connected construction scenario, disposable suppliers and customers, and English and Arabic enabled. Keep scheduled work and external delivery disabled.
2. Open Employees in kanban and activity views. Inspect failed requests. Open Onboarding and Kiosk separately with reauthentication between paths. Check rendered text, document language and computed direction.
3. Open the forms linked above using existing record IDs. Check view type, active action, dialogs, browser exceptions and failed requests. The 20 previously empty forms are a subset of the 24.
4. Execute search domains, monthly ranges and grouped reads. The 23 property cases per language use temporary character properties and roll back. Both Late filters use the current-date context. Upcoming Closings was observed sending an undated-or-current-month-and-later condition with a successful grouped response in both languages.
5. For server button checks, load action views or run selected methods with individual rollback, commits blocked and network connections disabled. For browser checks, compare the resulting action or model, modal or persisted state. Purchase and sales orders were confirmed, cancelled and returned to draft. Purchase agreements were cancelled, reset and confirmed. Invoice posting, separate draft cancellation and CRM wins were read back in both languages. Journal-item group Edit dialogs opened for partner and journal entry without saving changes. The multi-team control was exercised on a synthetic team and the prior setting was restored after each test. Separate opportunities were used for bid, no-bid, submitted, won and lost outcomes.
6. Test required fields by omitting discipline and deadline from a draft RFI and equipment from a maintenance request. Both remained unchanged. With complete inputs, voiding the RFI and cancelling and resetting the maintenance request passed. Separate project changes passed pricing, submission, approval, rejection, close and reopen. These checks use internal state transitions only.
7. Settings on the seeded database displayed a native pricelist warning. It was dismissed without saving. A sample challenge with incomplete reward settings blocked Participants. A valid draft with automatic reports disabled opened Participants in both languages.

8. Prepare drafts with separate technical, procurement and director accounts. Submit, return, resubmit and approve site diaries. Test requisition release and cancellation, material demand, letter registration and revision decisions. Self-review was refused. An independent reviewer completed the decisions on separate drafts.
9. Verify guarantee status and inspection decisions with synthetic records and attachments. Exercise revisions, forecasts, variations, progress and schedule updates. Use an open project after confirming the closed project rejects updates. No bank instructions were issued.
10. Check file size, PDF header and end marker, XLSX workbook entry and CSV line breaks. Open the approved snapshot pack tab and download both files. Confirm pivots open in pivot view. These checks do not reconcile report values.

11. Select an approved WIP row and verify the exported workbook and PDF. Open the ten Excel list dialogs and the month-end dialog. Check the group or snapshot field and LTR or RTL direction. No files were imported in this step.

## Automated checks

All eight [checks on the preceding revision](https://github.com/jame17291-sys/JAKHERP/actions/runs/51407165304) passed before the payment fix. The latest PR checks apply to the revised code.

[Candidate CI for `0332bfb3`](https://github.com/jame17291-sys/JAKHERP/actions/runs/51404661075) was superseded by a checklist push. Use the current PR checks for the release decision.

The first eight [GitHub checks](https://github.com/jame17291-sys/JAKHERP/actions/runs/51400388136) passed on `2b1e3927`. The portable suite ran 1,603 tests with 14 skips and no failures before the final filter-label change. All 42 frontend scripts passed. The focused native language and workspace run passed all nine checks, including the new English–Arabic–English CRM domain regression. See [GitHub checks](https://github.com/jame17291-sys/JAKHERP/pull/53/checks) for CI status. No deployment was attempted.
