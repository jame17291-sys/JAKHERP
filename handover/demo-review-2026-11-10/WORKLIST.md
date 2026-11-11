# Consolidated owner review — 10 November 2026

Update, 11 November: owner-reported R23 deployment/restore checks succeeded at
`1d912265709ee59a0d929fc47908c7db32bf660e`. A fresh browser audit found remaining
readability, default-filter, currency, chart and demo-consistency defects. Read
`../release-audit-2026-11-11/verification.json`; the source checkboxes below are
implementation tracking, not full browser or managed-service acceptance. Today's
host inspection failed before returning data. No further deployment occurred.

All source items below are implemented and locally verified as recorded in README.md. Hosted execution, actual speed checks and browser acceptance remain pending. Source completion does not imply hosted deployment.

- [x] Portfolio Health: readable cards, focused table, full project names and amounts.
- [x] CVR: use available width, compact criteria/performance, secondary calculation guidance.
- [x] BOQ/building cost: compact filters, readable amounts and allocation exceptions.
- [x] Month-end cost history: dated, reconciled fictional snapshots.
- [x] Earned value/S-curve: populated native snapshot series.
- [x] Executive Portfolio: diagnose exception and remove duplicate navigation.
- [x] Saved dashboards: larger text, compact panels, red overdue indicators.
- [x] CRM forecast: complete dated sample opportunities, no unspecified month.
- [x] CRM activity analysis: native completed sample interactions without external mail.
- [x] Demo settings: inspect and enable compatible useful capabilities; record exact changes.
- [x] Carry forward form fixes: linked CRM records, secondary workflow, compact approval guidance, secondary map.
- [x] Hosted canonical navigation access preservation passed for all 38 internal users at c141f95.
- [x] Demo-completion failure identified as inherited owner company context in the access audit; corrected and reproduced with native cross-company regression.
- [ ] Hosted corrected demo completion and final public cutover/restore/browser acceptance still required.
- [ ] Hosted backup/restore, nightly reset, speed and signed-in browser acceptance of the combined release (guarded execution still required).

Earlier operational requirements also remain tracked in their existing handovers: pricing/activation, isolated customer provisioning and journey, one computer plus one mobile/tablet session, daily cloud recovery, centrally managed updates and preserved Studio customization. This visual/demo batch must not replace those acceptance requirements.
