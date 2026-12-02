# JAKH ERP handover for Claude

**Coverage** · November 28, 2026 at 14:19 through November 30, 2026 at 16:19, Dubai time (UTC+04)  
**Scope** · JAKH work recorded in the “Locate material request workflows” chat during this window, with earlier context only where it affects ongoing work. The handover covers the Arabic Training Library, live ERP and OPS changes, the project-handover rule, and scheduled verification.  
**Prepared for** · Claude or an operator taking over with authorized access to the repository, demo, and private backups.

## Start here

1. **Preserve the live demo.** The redesigned Arabic Training Library and OPS link were verified live. The scheduled handover rule was fixed and tested through the live scheduler path. Start with read-only checks and avoid redeploying a proven release.
2. **Run or collect the post-reset check.** The existing one-time check is scheduled for **December 1 at 02:30 Dubai**, after the **02:00 Dubai** nightly reset. Verify an **automatic** run of the handover rule after the reset and retain the signed-in Chrome checks for ERP and OPS. If taking over later, look for the recorded outcome before scheduling again.
3. **Use the latest receipt for deployment identity.** The active ERP release is `jakh-demo-20261130-learning-library` from the last recorded deployment. The later rule fix updated live configuration and the nightly golden without rebuilding ERP. Read the running identity and current golden pointer before making any release or rollback decision.
4. **Keep Dashboards last.** The released curriculum has **871 unique lessons**, **12:02:10** of unique material, **179 compiled editions**, **1,050 playable catalogue entries**, and **102 course pages** across **10 learning paths**. The same lesson can appear in a compilation. Use the unique duration for the 12-hour claim.
5. **For off-laptop use, distinguish the source code, backed-up application state, and media.** The code changes, release bundles, and review evidence have local paths in this file. Live media is on an attached GCP disk and the transfer shards used a private bucket. A current GitHub commit containing these changes and an offsite restore of the final media release were not verified in this window.

The live entry point is **JAKH ERP → Help & Product Information → Training Library**. In signed-in OPS, use **ERP Training Library**. [Live ERP Training Library](https://demo.jakh.net/jakh/help/training) · [OPS](https://ops.jakh.net/)

## State at handover

| Item | State and evidence |
| --- | --- |
| Arabic curriculum | Revised and saved to Downloads. 12:02:10 across 871 unique lessons. Automated speech and picture checks covered the corpus. Flagged shots and retakes received targeted review. |
| Arabic editorial repair | Three broken headings restored. Arabic vowel marks corrected with wording preserved. Thirteen lines retaken with the approved voice. Selected original footage retimed to match the spoken action. |
| Live ERP Training Library | Published and then reorganized into a learning portal with a featured course, topic browsing, bilingual search, and one player per course. Chrome audit covered all 102 course pages and 1,050 catalogue entries. |
| OPS entry | Staff-facing link deployed and clicked in signed-in Chrome. It opened the ERP Training Library. |
| Dashboard walkthrough | Final **22-chapter** Arabic walkthrough, roughly **13:59**, verified with both caption tracks. Dashboards remains the last learning path and the last item. |
| Project-handover scheduled rule | Permissions fix proved on an isolated restore and on live via manual invocation of the scheduler path. Live execution recorded at **15:55:52 Dubai** on November 30. Rule remained active with no permission error or new handover activities in that run. |
| Nightly reset persistence | Latest baseline was updated and verified when staged. Independent post-reset Chrome and automatic scheduler checks are pending in the available history. |
| Earlier Sandstone payroll reset check | Inconclusive November 28. The one-time check was removed. It does not form part of the scheduled December 1 checks. |

## Timeline and delivered work

All times below are Dubai time. These are checkpoints in one library build.

| When | What happened |
| --- | --- |
| Nov 28, 22:02 | The separate payroll reset check reached the public login page. Signed-in access and a reset receipt were unavailable, so it did not establish Fit-Out or Contracting payroll persistence. The one-time automation was removed. |
| Nov 28, 22:18 | Downloads contained 122 verified training clips totaling 2h34m. Added the excavator approval lesson and recorded the subcontract amendment from approval through reconciliation. Customs costing and narration were in production. |
| Nov 29, 13:14 | Customs cost walkthrough verified in Downloads and local ERP Help. It traces AED 45 from the supplier bill to posted project cost. Also finished the Fit-Out Excel cost-code workflow covering validation, correction, and import. Verified run time reached 5h48m. |
| Nov 29, 15:31 | Verified Arabic Designer PDF right-to-left layout and matched the exported row to the ERP preview. Finished the 17:20 supplier return and 10:50 method statement walkthroughs. Verified run time reached 6h28m. |
| Nov 29, 18:13 | Finished the 4:10 project-location import walkthrough. It previews the Excel file, imports three locations, and links the imported loading zone to a saved quality snag. Corrected two English field labels in the footage. The initial 12 planned modules and first 22-chapter Dashboards recording were complete. Verified run time reached 7h31m. |
| Nov 30, 01:21 | Reached 620 unique lessons and 9:28:33. Verified a warehouse receipt of three units on the assigned shelf. Site delivery, rejected material inspection, and customer return were still in production at this checkpoint. |
| Nov 30, 08:31 | Reached 871 unique lessons and 12:01:09 before the final Arabic review. Recorded a remaining inherited localization issue such as the English “Company Holidays” label in Arabic mode. |
| Nov 30, 10:34 | Completed targeted Dashboards Arabic repair. Reviewed all 119 caption cues, restored complete headings, revised pronunciation with the approved voice, and checked all 22 chapters and both tracks in Chrome. |
| Nov 30, 12:42 | Completed the full corpus review and delivered the revised 12:02:10 library in Downloads. Repaired three headings, retook 13 unclear lines, and corrected Arabic marks without changing wording. |
| Nov 30, 13:26 | Initial live backup had passed isolated restore and the approved media disk was mounted. Chrome file access temporarily blocked upload. The user enabled it and publication resumed. |
| Nov 30, 15:06 | Revised library published in live ERP and linked from OPS. Signed-in Chrome exercised real 1440p playback, Arabic and English captions, and Dashboards last. |
| Nov 30, 15:13 | Scheduled the December 1 post-reset check at 02:30 Dubai. |
| Nov 30, 15:33 | Deployed the learning portal redesign after a fresh backup and restore rehearsal. Live Chrome verified search, the OPS link, playback and both captions. Brief gateway errors during cutover cleared. |
| Nov 30, 15:42 | Completed the wider live audit. All 102 courses opened and exposed all 1,050 entries. Library requests showed zero server errors in the checked post-cutover window. Discovered repeated permission errors from the separate project-handover scheduled rule. |
| Nov 30, 15:56 | Fixed the scheduled rule after a third verified backup. Isolated rehearsal and live scheduler invocation succeeded. The config-only fix was captured in the updated nightly golden. |
| Nov 30, 16:03 | Updated the existing December 1 check to include evidence of the handover rule running automatically after reset. Retained the ERP and OPS Chrome checks. |

## Training content and production standard

- Follow the saved `jakh-erp-training-videos` skill for additions or retakes. Start on the ERP landing page, show real clicks and pointer movement, and let the learner see the page before narrowing attention. Capture the actual Arabic UI at **2560×1440** with enough screen context to read the form. Narration should describe the action or outcome visible at that moment.
- Use a connected synthetic Sandstone case. Show creation, which fields to complete and why, how to perform the actual job, the choices or exceptions that matter, and the saved downstream result. For maintenance, show the actual job and the difference between corrective and preventive paths. For financial and operational workflows, show the posted or reconciled outcome where the workflow supports it.
- Use the user-approved Arabic voice with original JAKH-specific wording. Retake unclear lines using the approved voice. Preserve wording when correcting vowel marks. Keep pronunciation cues separate from display captions, use quiet background music, add chapter markers, and include separate selectable Arabic and English tracks.
- Check for frozen footage under active narration, overly zoomed views, mixed-language labels, caption timing and line wrapping, broken RTL headings, and mismatched spoken amounts. Verify the chapter opens at the actual action. Use a targeted refilm when existing footage cannot show the claimed step.
- Add useful workflows before Dashboards and preserve its last position across the index, portal, and course navigation. Keep the overall ERP tour distinct from the 12-hour practical curriculum. [Saved training-video skill](/Users/jameelkhabaze/.codex/skills/jakh-erp-training-videos/SKILL.md)

### Examples to use as reference

| Lesson or export | Verification |
| --- | --- |
| Customs cost | AED 45 traced from the supplier bill to posted project cost. |
| Supplier return | One unit returned. Measurable trail through AED 42 supplier credit, AED 168 balance due, and AED 160 net project cost. |
| Method statement | Revision A progressed through consultant conditions, site verification, and final approval. |
| Fit-Out Excel cost code | Open example, validate the workbook, correct a rejected input, and import. |
| Project-location Excel | Previewed the filled sheet, imported three locations, then saved a site quality snag against the imported loading zone. |
| Arabic Designer PDF | File `TRN-RPT-061 - متابعة تكلفة لوحات الإرشاد.pdf` downloaded with its report identifier. The export used RTL and its row matched preview. |
| Dashboards | All 22 chapters checked in Chrome after the Arabic revision. |

[Training curriculum and lesson links](</Users/jameelkhabaze/Downloads/JAKH ERP - Arabic Training Library/End-to-End/Arabic Curriculum.md>) · [Arabic Designer PDF](</Users/jameelkhabaze/Downloads/JAKH ERP - Arabic Training Library/End-to-End/11 - Month-End Cutoff to Project Profitability/TRN-RPT-061 - متابعة تكلفة لوحات الإرشاد.pdf>) · [Dashboard MP4](</Users/jameelkhabaze/Downloads/JAKH ERP - Arabic Training Library/End-to-End/13 - All JAKH ERP Dashboards/13 - All JAKH ERP Dashboards - Complete Arabic Dashboard Walkthrough.mp4>)

### What the media QA proved

- The final review record counts 871 unique speech audits and 871 unique picture audits, including Dashboards. It records 16,446 Arabic cue adjustments across releases and compilations, representing 5,926 distinct adjusted cues. Seven source actions received picture retiming. Full-corpus automation and targeted human-readable evidence support the release.
- Local Chrome final evidence covers 1,056 entries and 36 replays, including Arabic and English Help, mobile layout, and guest access blocked. The local count includes six historical shorts excluded from the live curriculum. The publication JSON enumerates 1,049 reviewed assets because Dashboards has a separate revision and proof. The live manifest and catalogue include all 1,050.
- Live media verification covered **4,200 files** across the released items, four per item: MP4, Arabic VTT, English VTT, and JPEG poster. The live Chrome audit opened every course and checked its catalogue. It exercised playback and selectable captions on representative courses including Tender and Dashboards. A complete manual watch-through of every recording was outside the verified evidence.
- Some ERP-wide inherited English labels remain in Arabic mode. The user's requested spelling and vowel-mark repairs were made in the training delivery. An ERP-wide localization cleanup remains outside the verified scope. [Final review statistics](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/full-library-review/complete-review.json) · [Local Chrome audit](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/full-library-review/installed-chrome-verification.json) · [Dashboards Chrome proof](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/course-13-dashboards/arabic-revision/chrome-playback-verification.json)

## Live topology and deployment records

| Component | Authority from the release records |
| --- | --- |
| ERP | `https://demo.jakh.net` · GCP project `project-ac4b53c4-ae4e-44ca-a52` · zone `us-central1-a` · VM `instance-20261015-185136` · VM ID `2637596383652912407`. |
| ERP app | Latest recorded release `jakh-demo-20261130-learning-library` · container `jakh-demo-r47-learning-library-live` · `jakh_branding` version `20.0.1.22.2`. Read the exact active image digest in the live release receipt and compare it to the running Docker identity before a rollback. |
| ERP database | `jakh_prod` inside `jakh-access-presets-r1-a4-working-db` at verification. Reconfirm using reset configuration before issuing a database operation. |
| Media disk | Approved existing `20 GiB` `pd-standard` disk `jakh-arabic-training-media`. Host mount `/srv/jakh-training-media` · ext4 UUID `8bc4b636-71da-4f08-9294-895c41adf1d3` · app mount `/opt/jakh-training-media` read-only. Media is under the `jakh-training` directory on the host mount. The approval used an estimate of about **$0.80/month** before credits and tax. Billing was not measured for this release. |
| OPS | `https://ops.jakh.net` · container `jakh-crm-live` · image `sha256:e6779999afedab387cea844ca04956defc4c31e87319ff4544e0d927e4a99df6` · served entry script `/app.js?v=HDZVi2JSj6`. Receipt `/var/lib/jakh-ops-training-20261130/deployment.json`. |
| Reset | `jakh-demo-reset.service` · state `/var/lib/jakh-demo-reset` · reset launcher source `deploy/release/demo_reset.py`. The latest golden includes the redesigned library and the rule configuration. Read the active golden pointer for its exact stamp. |
| Source | Private GitHub repo `jame17291-sys/JAKHERP` · local release worktree `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-local-demo`. Release control archives and training review evidence were assembled under the active workspace. |

### ERP publishing and redesign

The initial publication moved from `jakh-demo-r47-document-control-live` (image `sha256:e91d4725ef6a6d29034742a365b3153ffb893e5c3aaa370cdad87c7b829a94f5`) to `jakh-demo-r47-arabic-training-live` (image `sha256:2ee26286e3894a252ff6ba8ffe477b1d53c4da8038416a5294ee5c65cba5bea0`, branding `20.0.1.22.1`). The initial accepted golden stamp was `arabic-training-2026-11-30T104644Z`. The later redesign superseded this initial release. Its host receipt is `/var/lib/jakh-learning-library-20261130-v2/deployment-result.json`.

The transfer used 13 staged shards under `gs://jakh-erp-backups-312916931539/training-stage-20261130/`. Host checks validated the transferred content. Temporary laptop copies were removed after verification, and the Downloads originals were kept. Treat the staging prefix according to its bucket lifecycle. Confirm a durable media copy before relying on it as the only disaster recovery source. Avoid reformatting the attached disk, rebuilding transfers, or uploading duplicate archives during verification. [Initial publication scripts and media manifest](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/live-publication)

The redesign kept `/jakh/help/training` as the stable entry. It has a featured **Tender to Handover** course, topic filters, bilingual search, pagination at 12 courses, no video elements on the catalogue, and a dedicated player and lesson list for each course. Course URL shape is `/jakh/help/training/course/<slug>?lesson=<slug>`. The authenticated media route is `/jakh/help/training/media/<lesson>/<asset>`. Arabic search tolerates diacritics and searches authored titles and descriptions, including lessons. An exact lesson result opens that lesson directly. The existing signed-in access guard applies to the course and assets. Chrome checked Help in both languages, RTL/LTR, topic pages, English and Arabic preventive-maintenance search, OPS navigation, and representative playback. The post-cutover audit observed 459 scoped HTTP responses and zero library 5xx. The 502 and 504 responses seen during app cutover cleared after the new container came up. [Redesign control bundle and patch](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/learning-library-release)

### Published learning paths

| Order | Path | Courses |
| --- | --- | ---: |
| 1 | Tenders & Sales | 6 |
| 2 | Projects & Site Operations | 9 |
| 3 | Contracts & Commercial | 12 |
| 4 | Procurement & Inventory | 18 |
| 5 | Quality, Safety & Documents | 5 |
| 6 | Plant & Maintenance | 6 |
| 7 | People, Time & Payroll | 11 |
| 8 | Finance & Project Cost | 26 |
| 9 | Administration & Configuration | 8 |
| 10 | Dashboards | 1 |

### OPS deployment and rollback reference

The staff OPS link was rehearsed offline against a checked backup. Two initial attempts rolled back cleanly. One failed the external HTTP check with 403. The next found differing bytes because OPS adds version hashes to the served imports. The successful check selected the versioned script from the served HTML and compared gateway-served bytes with candidate-served bytes. The final OPS app kept its previous startup configuration and database. Chrome confirmed the signed-in sidebar link opened the ERP library. Previous image `sha256:67e23293d0d17b454c1a72493b3e65c6bf66040188cc5b8a48fdb79ac90229d3`. Prior container `jakh-crm-before-arabic-training-20261130` was retained stopped at verification. [OPS rollout helper](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/live-publication/ops-rollout.py) · [Successful OPS archive](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/live-publication/jakh-training-ops-served.tgz)

## Backups and recovery

All stamps here are UTC. Each ERP backup listed below passed an isolated restore before the corresponding live change. Counts are restored validation counts.

| Backup | Change protected | Restore evidence |
| --- | --- | --- |
| `2026-11-30T090925Z` | Initial ERP library publication | 78 users, 2 companies, 166 installed modules, 2,095 attachment rows, 1,758 filestore entries. |
| `2026-11-30T100051Z` | OPS link deployment | Checked CRM backup used in isolated OPS rehearsal. |
| `2026-11-30T112346Z` | ERP learning portal redesign | 78 users, 2 companies, 166 modules, 2,095 attachment rows, 1,760 filestore entries. |
| `2026-11-30T114419Z` | Project-handover rule fix | 78 users, 2 companies, 166 modules, 2,095 attachment rows, 1,758 filestore entries. |

ERP backups use `gs://jakh-erp-backups-312916931539/daily/<stamp>/`. OPS uses `gs://jakh-erp-backups-312916931539/crm/daily/2026-11-30T100051Z/`. Treat the corresponding verified receipt, bucket version, and image identity as the authority for any restore. The host release directories are `/opt/jakh-arabic-training-20261130/`, `/opt/jakh-learning-library-20261130-v2/`, and `/opt/jakh-handover-rule-20261130-v2/`.

If recovery is needed, inventory the active ERP and OPS images, golden pointer, private object receipts and media mount. Rehearse with an isolated restore and verify database plus filestore before taking any live action. The attached media disk has its own recovery dependency. The app/database backup rehearsal does not prove a separate restoration of the complete media filesystem.

## Scheduled project-handover rule

| Detail | Verified state |
| --- | --- |
| Rule | `Plan the handover before a project ends` · rule ID `2` · cron ID `98` · delegated server action ID `1034`. |
| Scope | `project.project`, date trigger with offset `-30` days, company ID `2`. Existing owner was an active Settings Administrator with the company in scope. |
| Cause | With empty server-action `group_ids`, the Odoo execution gate tried to require model write access on the read-only `jakh.designer.automation` model and raised `AccessError`. Reproduced the original issue on an isolated backup restore. |
| Fix | Set only the delegated action's `group_ids` to existing `base.group_system`. Kept `model.run_rule_now(2)`, the existing owner and company guard, and normal business action permissions. Changed neither role membership nor model ACLs. ERP stayed up, with no rebuild for this fix. |
| Rehearsal | Actual scheduler path ran successfully at **15:53:53 Dubai** on the isolated copy. Its initial verification read a stale cursor snapshot. The corrected verifier checked the trigger result, committed and refreshed before asserting the final state. |
| Live proof | Scheduler lastcall **11:55:51 UTC**, rule last run **11:55:52 UTC** (15:55:52 Dubai) November 30. Rule remained active with the same owner, no last error, no blocked deliveries, and zero new receipts in this check. The scheduler path was invoked manually for the verification. |
| Golden | Restored the baseline again, applied the config-only change and captured a fresh verified golden. This kept rehearsal execution records out of the nightly baseline. |
| Host evidence | `/var/lib/jakh-learning-library-20261130-v2/handover-backup-verified.json` and `/var/lib/jakh-handover-rule-20261130-v2/{prepared.json,deployed.json}`. Services `jakh-handover-rehearsal-v2` and `jakh-handover-apply-v2` provide the rehearsal and deployment logs. |

This was a targeted fix to action 1034. The permission configuration and owner of another Designer rule require their own review. [Rule script and verified v2 control archive](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/handover-rule-fix)

## Next check after the nightly reset

**Automation** · `verify-arabic-training-library-after-nightly-reset` was active when last updated.  
**Reset** · December 1, **02:00 Dubai** (November 30, **22:00 UTC**).  
**Check** · December 1, **02:30 Dubai** (November 30, **22:30 UTC**).

1. Obtain the nightly reset completion record from `jakh-demo-reset.service` and the confirmed golden pointer. Record the completion timestamp and active ERP release. Identify the current OPS deployment using the receipt and served link.
2. Verify rule 2 and cron 98 are active after reset, with action 1034 still scoped to the existing Settings Administrators group and with the existing owner and company. Compare both the cron lastcall and the rule last run against the reset completion timestamp. Check the relevant logs and rule result for permission errors or blocked deliveries. Use the actual automatic run as evidence. If the scheduler has yet to reach its natural next call, record the next scheduled time in Dubai and continue observing.
3. In an authorized signed-in Chrome session, open ERP Help → Training Library. Confirm 10 learning paths, 102 courses and the published 1,050-entry catalogue or matching release manifest. Check that the index still reports **12:02:10 unique**. Exercise search and open the featured Tender course. Play actual 1440p media and switch Arabic then English captions, confirming both cues appear during playback.
4. Open signed-in OPS and click **ERP Training Library**. Confirm the target is the same ERP library. Open Dashboards, confirm it remains last, and play a chapter with both caption languages verified.
5. Record the reset receipt, automatic-run timestamp, scoped error count, and Chrome results. Report any inaccessible session or pending scheduler timing explicitly. If the one-time automation is still active after all checks pass, close it out through the automation tool.

The separate payroll check can be revisited if requested. Its evidence targets are Fit-Out's three employees and Contracting's July payslip linked to the two-hour Crescent Tower timesheet, AED 200 posted labour cost, and journal `SHLAB/2026/07/0001`. The November 28 check was inconclusive and its one-time automation was removed.

## Code, artifacts, and off-laptop use

- ERP library work is in `addons/jakh_branding/controllers/{branding.py,training.py,training_library.py}`, `addons/jakh_branding/views/branding_templates.xml`, and `addons/jakh_branding/static/src/branding.scss`. The final layout work includes an accessible featured CTA and a Sass change compatible with the installed compiler. Language, route, and navigation Node regression suites and `git diff --check` passed locally. A disposable local preview account and contact were cleaned up and the preview process stopped. The worktree already had separate edits in `addons/jakh_operations/views/{closeout_workflow_views.xml,operations_views.xml,project_control_views.xml}`. Keep those changes out of a training release commit unless they are independently reviewed. [Local worktree](/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-local-demo)
- The learning redesign archive `jakh-learning-control-v2.tgz` has SHA-256 `61935b131e1978c46dd2cb59ea0101cb24ea99bb1ecfe0caeb2fe91b89b09923`. It contains the release controls used in the later release. [Learning control archive](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/learning-library-release/jakh-learning-control-v2.tgz)
- The handover rule archive `jakh-handover-rule-fix-v2.tgz` has SHA-256 `af5c6fbee8c9d9a32d91960b0f32984f3cb18a1c6c018483eed32e7e4673b3d2`. Use the v2 outcome and its receipts for this fix. [Rule control archive](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/handover-rule-fix/jakh-handover-rule-fix-v2.tgz)
- Use the review directory for machine-readable corpus and Chrome evidence. `inventory.json`, `delivered-index.json`, `catalog-structure.json`, `complete-review.json`, `retake-final-selected.json`, and the timestamped Chrome checks are the most useful entry points. The release manifest ties those checks to the files deployed. [Review evidence](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/full-library-review) · [Live media manifest](/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/live-publication/media-manifest.json)
- No GitHub commit or push was recorded for these latest modifications during this window. For a durable off-laptop handoff, verify which exact commits or release artifacts are already in the private repository, obtain the current ERP and OPS receipts, and establish a durable verified media archive independent of the transfer-stage lifecycle. Confirm an isolated restore can play media and switch captions. Keep authentication material in its authorized credential store. Use the user's existing authorized access to private resources.

**Evidence boundary** · This handover uses the recorded Chrome and release results, local media review files, and deployment artifact checks. It does not claim that the December 1 reset ran, that a future automatic handover execution was observed, or that every JAKH screen is fully translated.
