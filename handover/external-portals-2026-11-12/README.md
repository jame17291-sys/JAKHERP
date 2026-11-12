# External portal workflows — source candidate, 12 November 2026

Portal version **20.0.3.0.0** is shared customer product code. It contains no fictional customer records, demo grants or transport credentials. Fresh customers install the same module through the full runtime inventory; they receive no supplier appointments or approvals until implementation.

## What changed

1. Subcontract certificates distinguish **Paid** from **Payment in progress**. Supplier bills use the native posted invoice/payment state and outstanding amount.
2. Live project membership now governs native invoice, purchase and sales document lists/details, parent lines, token-assisted portal pages, chatter access and binary downloads. Project revocation/expiry does not archive unrelated project access. Private evidence downloads use `no-store`; previously downloaded files cannot be recalled.
3. Explicit Supplier/Subcontractor project appointments use the existing Give portal access / Revoke workflow, dates, reviewer/viewer levels and audit. Supplier role does not grant subcontract applications or internal financial records.
4. `/my/jakh/supply` shows only the firm's project RFQs/orders. Suppliers submit immutable quotations with line quantities/rates, availability, delivery dates, validity and PDF/raster evidence. Procurement reviews and replies; rejected responses have one linked correction. Suppliers can send messages, with an internal follow-up assigned to the buyer/project manager. No outbound email is added.
5. An accepted quotation can update an ordinary draft RFQ through Procurement. A PO created from an approved JAKH requisition **cannot** be rewritten this way: its established revision/reapproval workflow remains required, using the supplier quote as evidence.
6. Suppliers submit dated invoice files and quantities/rates against confirmed orders. Finance reviews, prepares a draft native bill once, then performs the existing receipt/tax/posting/payment controls. Portal submissions never post bills or execute payment. Issued bills show native payment status; published remittance advice requires a posted supplier bill with a reconciled native payment and an explicit Finance-uploaded PDF/PNG/JPEG proof.
7. `/my/jakh/inspections` and My court include Engineer-assigned receipt/installation inspections. Each inspection identifies exactly one actual receipt movement or installation, its project/WBS/location, lot/serial and an explicit set of shared files. Other chatter/internal files are not exposed.
8. External Approved / Approved with comments / Rejected decisions are authenticated, append-only and audited. Comments are required for conditions/rejection. Conditional inspection approval cannot release stock or accept an installation: corrective work and a new linked inspection are required. Quality applies a final accepted/rejected result through the existing quality-review and evidence gates. Stock release and installation acceptance remain separate internal actions. Rejected installations require the existing linked NCR/snag and retain stock/cost history.
9. Submittal code B requires comments and an internal recorded action/acknowledgement before document control applies the code. Codes C/D retain the existing later-revision resubmission chain. No approval is inferred from an uploaded file.

## Operations and access review before deployment

**Not deployed.** No new live receipt, image or host resource check was produced in this task. The previously owner-run R27 attempt stopped at its 3 GiB recovery guard. Do not run an old R23–R27 command at this source revision as a portal deployment.

An automatic upgrade migration to recreate existing subcontract contacts' grants was rejected by automatic approval review because it could change access across customer databases without explicit migration authority. It was **not added**. Existing subcontract contacts whose access relied only on partner/company ownership must be reviewed and explicitly granted their appropriate project Supplier/Subcontractor membership using Give portal access. No existing sign-in, company scope or membership is automatically created/reactivated by this candidate. Preserve revoked/expired contacts.

Before rollout: obtain a fresh exact-parent identity and disk check; inventory existing external users and project appointments; approve the access mapping; prepare a new guarded transport including all portal files and pending material/visibility dependencies; rehearse on an isolated restored copy with native original roles and grants; verify matched off-host backups/restore, internal scope preservation plus the intentional external restrictions, PDF/RTL, response time and nightly golden/reset; then run fresh signed-in hosted supplier and Engineer acceptance. Preserve existing owner credentials and unrelated services.

The source regression tests use real native portal-group sign-ins in a marked isolated **synthetic local acceptance database**, not administrator View as and not real customer/vendor identities. They do not constitute external-user identity verification, hosted visual acceptance, independent penetration testing, accounting UAT or production sign-off. Token scope tests do not certify every upstream payment/identity integration.

## Staff usage

- Appoint Supplier or Subcontractor in **Contract administration → Project parties**, then Give portal access with a date and viewer/reviewer level.
- A governed order follows its approved requisition's project. For an ordinary RFQ, set **Supplier portal project** on the purchase form. Supplier visibility also requires its firm to match the order's supplier.
- Review submissions under **Contract administration → Supplier responses**. Write the reply before accepting/requesting corrections. Suppliers see that reply and can select the rejected response when correcting it.
- Finance publishes advice under **Supplier payment evidence**, after the native payment is reconciled to the posted bill. The advice does not change the bill's payment state.
- Quality selects the appointed Engineer and shared evidence on the actual inspection, then requests consultant inspection. The Engineer responds from the inbox/My court. Quality applies the final response and separately releases the receipt or records the installation decision. For rejection, link the native NCR/snag.

## Evidence

Native tests: `addons/jakh_portal/tests/test_external_workflows.py`, `test_external_inspections.py` and the existing complete portal suite. Shared native access changes also require the all-JAKH regression run. Safe aggregate evidence is in `verification.json`; private logs and synthetic credentials are not published.
