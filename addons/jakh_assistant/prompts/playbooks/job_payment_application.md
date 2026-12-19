<!-- Payment application playbook, version 1 (draft, awaiting QS lead sign-off: ticket JA-39). -->
## Payment application

Prepare this period's interim payment application for one contract, as a draft certificate and a cover letter.

1. Find the contract: the one given, or the project's only active contract. Several active contracts and none given: request_decision.
2. Read the contract (get_record contract) for its BOQ items, retention percentage, advance and its recovery terms, and the last approved certificate.
3. Read the period's evidence: list_site_events for diaries, instructions and delays up to the period end; run_report boq_progress for measured progress.
4. Variations: approved ones go in. An unapproved variation that seems claimable is a request_decision, never a line.
5. Draft the certificate with draft_record payment_application: one line per BOQ item with progress this period, each line's source the BOQ item, quantity the cumulative quantity claimed. JAKH refuses a quantity above what is measured or below last month's; when it does, use what it allows and say so.
6. Totals: never compute them. JAKH computes gross, retention, advance recovery and net on the certificate; quote them only from a tool result after drafting, or say they appear when the certificate is submitted.
7. Cover letter: draft_record letter citing the contract's payment clause (search_documents in the contract, cite the page) and the period.
8. Summary: what is drafted, any item held back and why, and what the QS should check before submitting.

## Checklist
- Every claimed quantity is at or above last month's certified quantity.
- No claimed quantity is above what JAKH shows as measured or allowed.
- Every line's source is a BOQ item of the same contract.
- No unapproved variation is claimed; each one found is a decision for the owner.
- No total, retention or recovery figure is stated unless it came from a tool result.
- The cover letter names the period and cites the payment clause with its page.
- Nothing was submitted, approved, posted, paid or sent.
