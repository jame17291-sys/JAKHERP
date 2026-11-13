> Historical handover: begin with [START-HERE](../../START-HERE.md) for the current
> repository, live/source distinction and pending combined-release status.

# Current JAKH ERP handover

This folder combines the latest local application source and the current
published website. Consolidation was completed on 20 October 2026 for Claude
Code. Production facts below are recorded release checkpoints, not a new cloud
inspection during cleanup.

## 5 November 2026 continuation

The owner-approved [project decisions and WIP/PDF workflows](../project-decisions-2026-11-05/README.md)
are the latest source/local-preview work. They add three bilingual articles
(42 total), preserve native approvals and leave WIP journals in draft until
Finance posts. Cloud ERP replacement remains pending; r16c built/exported but
predates these changes. Read that checkpoint and deploy/CURRENT-RELEASE.md before
continuing. Historical release facts below retain their original dates.

## ERP

Eight addons cover core/project control, estimating, operations, assurance,
workflow handover, CRM migration, branding and Designer. The connected fictional
scenario lives in the existing My Company on the server. Designation presets
and guided access setup were released on 19 October. The Project Command Centre
login was released on 20 October using the same live database and filestore.
The latest ERP release is r14 (`jakh-maintenance-20261030-r14`, live on 30 October 2026, 14:58
UTC, at `demo.jakh.net`; jakh.net is the website only). It has eleven addons including the
client/subcontractor portal, governed PDFs through the sandboxed PDF service and 3 worker
processes. r7 added time-limited demo accounts for leads, given out by JAKH CRM, with a nightly
02:00 UAE reset (it first completed on 25 October after `7bcfced`; the 24 October run failed
safely), and Excel export for every user; r8 added read-only AI connections (MCP,
`jakh_mcp`, `docs/MCP.md`) for leads with valid demo access; r9 added Excel templates and
imports (preview first, drafts only) for the first data-entry screens (`docs/EXCEL.md`); r10
makes the AI connection address show a how-to page (English/Arabic) when opened in a browser;
r11 lets AI apps prepare drafts when the person allows it: through the Excel import, and Designer
form drafts and private reports for Settings administrators (`docs/MCP.md`). r12 adds Studio
fields and conditions to the Form Designer: dropdown, link and amount fields, and showing or
requiring a field only when a condition holds (`addons/jakh_designer/README.md`). r13
adds Screen Builder: custom screens with their own list, form and menu.
r14 reviews every designation's access, retires the Financial Controller in favour of the CFO
(with a Lock dates screen), adds three plant designations, and adds plant slices 1 to 4
(`docs/PLANT.md`): equipment behind plant bookings, hour-meter servicing, spare parts on repairs
and a fixed asset register with straight-line depreciation; Studio slice 4 adds custom screens
to reports and automations.
`deploy/CURRENT-RELEASE.md` is the
authority for current container, image and volume identities; the checkpoint
table below is historical.

**Meeting recording (`jakh_meeting`, not released):** a twelfth addon records Discuss video
calls through an Odoo SFU media server, with consent from every participant, project and
company scope, retention and legal hold. It is off by default and does nothing until an SFU is
deployed and every readiness check passes. `docs/MEETING-RECORDING.md` lists what it does and
the owner's steps (SFU key file, internal upload listener, two administrators approving the
notice, release tooling) before it is switched on anywhere.

The ERP working tree preserves all later uncommitted/untracked files. The
retained Git remote is https://github.com/JameelKhab/JAKH.git (moved on 26 October 2026 from
https://github.com/jame17291-sys/JAKHERP.git, now an archive); its local
baseline is 437b1ea. Nothing was pushed as part of consolidation. A complete older
Git history bundle is retained privately, as is the separate review-controls
bundle. Current release details and exact image/source pins are in
`../erp/deploy/CURRENT-RELEASE.md`.

**Source reconciliation of 4bb0fe6 (20 October, local only):** the preserved
review fixes were merged hunk by hunk into `erp/` (not applied wholesale); see
`erp/requirements/REVIEW-FIXES.md`. Portable suite 246 tests/0 skips, nine
frontend suites, and 285 native tagged tests/0 failures on a new synthetic
database all passed. Not committed, pushed or deployed; the five changed modules
need an authorised backup-then-upgrade on production.

**PDF reports on Linux (found 20 October via CI):** the offline JAKH report
browser inherited Odoo's `limit_memory_hard` address-space cap (2.5 GB default)
and could not start on Linux, so construction-control, cash-forecast and
financial-control PDFs very likely fail in production too. Fixed in source
(`addons/jakh_operations/browser_launch.py`, sandbox kept on); it needs a
production ERP release, then one real PDF print to confirm.

## Website

R6 was published on 18 October: 56 canonical English/Arabic pages, 114 redirects,
ten practical guides per language, product tour, sample reports and form-based
contact/demo requests. The current offer is $7 USD per user/month, all apps
included; Google Cloud hosting is discussed separately and paid to Google.
Do not revive earlier 30% annual-support wording.

The owner has no public office/booking link. Keep the recipient email private.
The confirmed expectation is a reply within one business day, a 30-minute demo
and approximately three months for implementation subject to scope/complexity.
Avoid unsupported compliance promises. The website SMTP environment remains
private on the VM. No real enquiry email was sent during release validation.

The local website rebuild, after dead-source cleanup, matches all 56 published
HTML pages exactly. Intentional compatibility assets remain because cached
pages still use them. The gateway generator writes a separate candidate map;
its current output matches the published map.

## Production checkpoint

| Item | Recorded value |
|---|---|
| GCP project | project-ac4b53c4-ae4e-44ca-a52 |
| VM / zone | instance-20261015-185136 / us-central1-a |
| IP / SSH user | 136.71.184.203 / jame17291 |
| ERP | jakh-login-option1-r4-live |
| ERP image | sha256:fbbbd25b2c0680ece15224af83a5c52d76db000da557c47c5d3e340ecda19b88 |
| Active DB | jakh-access-presets-r1-a4-working-db |
| PostgreSQL volume | jakh-access-presets-r1-a4-working-pg |
| Application-data volume | jakh-access-presets-r1-a4-working-data |
| Gateway | jakh-public-gateway-1 |
| Website | jakh-public-website-1 |
| Website image | sha256:6c9a6b79878abb56045e5f34f461156f8f055841880a3ba9b9b9f53f0ca62a2c |

Use Cloud Shell directly for SSH:

```sh
gcloud compute ssh jame17291@instance-20261015-185136   --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
```

The owner handles the SSH passphrase. Do not paste commands into a hidden
passphrase prompt. Production configurations, SMTP settings and matched backups
remain on the VM. Latest ERP runtime:
`/home/jame17291/.jakh-releases/login-option1-20261020-r4-final-runtime`.
Website runtime:
`/home/jame17291/.jakh-releases/website-20261018-subscription-r6-runtime`.

The prior ERP container is stopped and retained. The current app runs one cron
thread and uses the existing app alias/private network. Do not resume an older
container against the same database. A source rollback does not revert database
changes. The login change has a tested bounded view rollback; never restore a
stale full database merely to undo its presentation.

## Verification and limits

Consolidated ERP source passed 240 Python checks without skips and nine frontend
suites using pinned native source and RTL tooling. Relocated framework checks
passed 11/11. Website build and 49 tests passed; 56 HTML files match R6. Gateway
has 14 passing checks; its optional local Nginx container check was unavailable.
These checks did not run new full native database regressions or change cloud
state. Evidence files record each scope.

Future work still needs finance/access UAT, appropriate country localization,
independent security review, monitored backups/recovery objectives, identity/MFA,
representative load and native database regression for new functional changes.
The latest login was checked anonymously and with invalid credentials; on 22 October
2026 the owner confirmed a successful sign-in with their existing password.
