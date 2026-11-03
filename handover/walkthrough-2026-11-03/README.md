# Full ERP regression and recorded walkthrough — 3 November 2026

Historical capture record. The videos and visual-spacing findings below are superseded by [the readability redesign and fully recaptured media](../readability-2026-11-03/README.md). Original test/continuity evidence is retained for provenance.

Reviewed source: `c57dd695e8f3025df2712a753b758a829c1b8ad5`. No application implementation or production deployment changed in this task.

The full new-database native run passed 845 tests across all 13 maintained addons, with zero failures, errors or skips. It includes the connected opportunity-to-settled-final-account test, real synthetic accounting posts/payments, CVR/ledger reconciliation, scheduled-report action execution, closure and negative checks. All 522 portable tests (with the reviewed RTL compiler) and 12 frontend suites passed. The first sandboxed portable attempt could not bind eight localhost HTTP fixtures; the entire permitted rerun passed.

A representative browser walkthrough followed fictional demonstration records through opportunity, estimate, project, released budgets, procurement, receipt, plant, mobilisation, site diary, certificate, paid invoice, CVR, final account, English/Arabic and designation views. It created one normal plant resource entry linking the new example excavator, generated a CVR, downloaded XLSX and left ordinary audit/preferences records. Existing practice data was not reset. All 1,018 original ledger rows remain unchanged, all 393 posted journals balance, and Palm Crest CVR actual cost reconciles to the ledger. See `verification.json` for scope and findings.

## Media handoff

Local deliverables are in the Codex task's `outputs/JAKH-walkthrough/` directory:

- `JAKH-ERP-captioned-walkthrough.mp4`: actual browser screencast, 18 explanatory chapters, approximately 3 minutes 22 seconds. Idle pauses are shortened and capture setup detours omitted.
- `JAKH-ERP-clean-screen-master.mp4`: the same edited screen sequence without the step captions, for future editing.
- `JAKH-ERP-promotional-screen-tour.mp4`: 87-second promotional screen tour assembled from real ERP still frames, with English navigation explanations and an Arabic interface example.
- `Walkthrough-captions.srt`, chapter/storyboard JSON, `Test-report.html`, `Test-results.json`, integrity receipt, example CVR XLSX and checksum list.

All videos are silent 1920×1080 H.264 at 30 fps and carry a fictional demonstration label. They were decoded for validation and visually reviewed. Their hashes are in `verification.json`. Video binaries and local demonstration data are not published to the source repository; transfer the output media separately when relocating. No public promotional publication was performed.

## Findings still open

The default plant register was initially empty because the example excavator had no site-resource link; the browser run added that link through the normal form and verified an available request candidate. Historical demonstration diaries/bookings still predate machine links, so the plant utilisation dashboard needs a populated machine-hours scenario in a separate marketing demo. Detailed monetary pivot columns on the new spreadsheet dashboards also need visual spacing/formatting improvement.

Engineering regression does not sign off business UAT, the broader SOW, hosting/container acceptance, real customer import files, actual hosted PDF execution, production scheduler delivery, second-environment restore or live cutover. The retained approved final account was inspected; final closure was executed in the isolated automated test, not forced on existing practice records.

## Corrected retained-preview RTL runtime

Final media review found that the retained preview's staging metadata lacked `rtlcssBin`. Its old Arabic stylesheet still had `.o_web_client { direction: ltr }`, although portable/native test environments used the verified compiler. While only this fictional preview was stopped, the reviewed compiler path was added to private staging metadata and two generated Arabic CSS attachments invalidated. The preview was restarted with the compiler on PATH. Refreshing stale generated browser CSS produced `direction: rtl` in both the served stylesheet and the rendered body, with the sidebar visibly on the right. The Arabic media segment was refreshed. All 1,018 original ledger rows and all 393 balanced journals were rechecked afterwards.

On another machine, prepare native staging with the verified `--rtlcss-bin` path and verify actual rendered direction as well as translated labels. Avoid treating a passing compiler test as proof that a retained server uses that compiler. Private staging metadata, credentials and raw logs remain outside Git.
