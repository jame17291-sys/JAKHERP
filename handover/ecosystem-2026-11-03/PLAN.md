# Native capability integration — implementation checkpoint

Authorized on 3 November 2026 after the native feature audit. Scope: stores traceability, equipment repairs, employee expenses, internal induction/training, personal dashboards and runtime inventory reconciliation. No production deployment, external-service enrollment or payroll-master replacement.

## Design decisions

1. Preserve and extend JAKH's existing maintenance/parts workflow instead of introducing a second native Repair stock-consumption workflow. Its issues, returns, costs and equipment links already exist.
2. Native Expenses owns claim approval, accounting and reimbursement. JAKH adds company/project/WBS scope, posted-cost provenance, reversal handling and CVR reconciliation. No cost is recorded on claim submission/approval alone.
3. Training is internal course/assignment/evidence management with optional native Survey assessments. Completion is a reviewed event, not a manually writable status or an invented compliance certificate. Existing Jisr/P6 master boundaries remain.
4. Native My Dashboard joins Reports/Saved Dashboards; it does not replace the readable construction overviews or bypass permissions.
5. Advanced stores settings are surfaced to appropriate staff with traceable native lot/serial operations. Existing products' tracking and existing inventory are never silently rewritten. Test tracked issues and returns, not only menus.
6. Reconcile the declared runtime closure against actual installation. Country code availability does not reconfigure a company's country, chart or tax settings.

## Completion gates

- Source implementation, English/Arabic copy, native menus, designation visibility and RPC access boundaries.
- Isolated native tests for complete workflows, negative permissions/company/project scope, exact accounting/ledger reconciliation, retries and reversals.
- Portable/frontend/real RTL checks; representative browser workflows.
- Consistent private backup before retained-preview upgrade; existing ledger/accounting rows remain unchanged unless the normal, explicitly labeled demo workflow adds new entries.
- Document final evidence/limits, stage and publication scan, private GitHub commit/push verification.

Status: implemented and verified in the isolated native target and retained local preview. See [verification](VERIFICATION.md). Production/customer acceptance remains separate.
