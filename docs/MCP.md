# AI connections (MCP)

Steps 2 and 4 of the AI/Excel/Studio plan in `ROADMAP.md`. Addon `jakh_mcp`. Any AI app that
supports remote MCP connectors (Claude, ChatGPT, Claude Code and others) can read JAKH ERP
as the signed-in person. It sees exactly what that person's role can see. It changes nothing,
unless the person also allows it to prepare drafts (below): then it can add and change drafts
through the reviewed Excel import, and still never approve, post, pay or delete.

## Who may connect

| System | Rule |
|---|---|
| Customer systems | Only while the subscription JAKH CRM last reported is `active` and today is on or before its `valid_until` (see the CRM contract below). Nothing reported means closed. |
| `demo.jakh.net` (Demonstration database and Demo accounts for leads both on) | Only leads whose demo access is valid. Staff and the owner are refused there; to try it, give a test address demo access from the CRM. |
| Any system | Internal users only. An administrator can switch it off: Settings, General, AI connections. |

When the rule says no, the consent page says why and offers no Allow button, refreshing a
token fails with that reason, and every tool call answers with the reason as a tool error.
The app can still list its tools.

## Connecting (for a person)

The address is the system's own: `https://<system>/jakh/mcp`, for example
`https://demo.jakh.net/jakh/mcp`. Preferences, AI connections shows it with a copy button.
It is for AI apps, not a web page: opened in a browser, it answers with a short English or
Arabic page (the browser's language, or `?lang=ar_001` / `?lang=en_US`) saying how to add it
to Claude or another app, and who may sign in on that system. Apps get the same 401 and
`WWW-Authenticate` challenge as before, with the JSON body; only a browser request (GET,
no token, `Accept` with `text/html`) gets the page.

- **Claude (claude.ai and the desktop app):** Settings, Connectors, Add custom connector,
  paste the address. Claude opens the JAKH sign-in, then the consent page.
- **ChatGPT:** add a custom connector (MCP) with the address where the plan offers it; the
  same sign-in follows.
- **Claude Code:** `claude mcp add --transport http jakh https://<system>/jakh/mcp`, then
  `/mcp` in a session to sign in.
- **Apps that send a header instead of signing in:** create an API key in Preferences,
  Security, with the scope "AI connections (MCP)", and send `Authorization: Bearer <key>`.
  Such a key works only at `/jakh/mcp`; an "RPC" key does not work there.

The consent page shows the name the app gave itself and where the browser returns to.
Preferences, AI connections lists each connection with Disconnect; administrators see all
of them under Administration, AI connections.

### Customer implementors

The customer owner creates a named internal account on that customer's ERP and
assigns the companies and existing roles needed for the agreed work. The
implementor signs in to that system's `/jakh/mcp` from a compatible client on
their laptop. The ERP uses its private database connection. The implementor's
account needs neither a hosting login nor a database or source credential.

Start with reads. If the customer approves draft import, enable and consent to
it for that connection, preview the rows, and have the customer review the
drafts through their usual workflow. The customer owner handles setup that
requires Settings access. This includes publishing Designer layouts and
configuring finance, security and specialist integrations. Use customer-approved
data and connection settings for the AI client.

At handoff, the implementor revokes any personal API keys used for the work.
The owner disconnects the account's AI grants and archives the implementation
account when its assignment ends. Capture the scope and completion in the
customer's implementation record. A dedicated setup-only role, automatic
assignment expiry and a hosted external-client acceptance test remain open.

## Tools

The read tools, all annotated read-only. Records come through the normal ORM as the person: record rules,
company scope, field groups (finance, HR) and designations apply.

| Tool | What it does |
|---|---|
| `get_context` | The person, designation, companies, language, today. |
| `list_models` | The business record types this person can read (49 offered: CRM leads, tender studies and estimate lines, sales orders, projects, tasks, WBS, cost codes, contracts and BOQ lines, variations, budget revisions, forecasts, bank guarantees, final accounts, purchase requests and orders, material requests and returns, site receipts and diaries, resources, subcontract applications, certificates, amendments and service entries, owner certificates and lines, invoices and journal items, payments, documents and revisions, quality/HSE cases, partners, products, transfers, stock, equipment, public employee directory, timesheets). |
| `describe_model` | Fields: name, label, type, status options, links. |
| `search_records` | Filters (=, !=, <, <=, >, >=, ilike, not ilike, in, not in), name search, fields, order, up to 200 records per call with offset. |
| `read_records` | Up to 50 records by id. |
| `summarize_records` | Counts and sums grouped by one or two fields (dates by day to year); amounts are grouped by currency, never added across currencies. |
| `get_role_centre` | The person's role centre: KPIs with the previous period and trend, reminders. |

Never offered: technical, binary, chatter, token- or password-like fields; models outside
the list (users, settings, security, audit, integrations, website enquiries). Text is cut at
4,000 characters, link lists at 100 ids, an answer at 400 KB.

## Drafts through the Excel import (step 4)

The owner's rule: AI may make drafts only. A connection may prepare drafts when all three hold:

1. the app asks for the scope `jakh.drafts` besides `jakh.read` (MCP clients ask for every scope
   in `scopes_supported`);
2. Settings, General, AI connections, **AI apps may prepare drafts** is on (the default; off keeps
   every AI connection read-only, at once);
3. the person leaves **Also let it prepare drafts** ticked on the consent page. Unticked, the
   connection only reads. The connection list shows each connection's access.

API keys always only read. Such a connection gets three more tools, which go through
jakh_core's Excel engine (`docs/EXCEL.md`) as a filled workbook would; the rows travel as JSON
(`models/excel_rows.py`):

| Tool | What it does |
|---|---|
| `list_import_screens` | The screens this person can create records on (tender studies, contracts and BOQ, WBS, cost codes, locations, disciplines, purchase requests…) with each sheet's columns: required ones, choices, how to type links. |
| `preview_import` | One screen's rows, `{"<sheet>": [{"<column>": value}]}`, checked by the engine and always rolled back: new, updated and unchanged per sheet, every row that cannot be imported (row numbers count the rows sent), notes on ignored columns. A `preview_id` when every row is valid. At most 500 rows per sheet. |
| `import_drafts` | Imports exactly the rows of that preview, all or none, as the Import button does: new records are drafts with the screen's defaults; only drafts change; workflow fields are never columns; the person's own rights. A preview is the person's own, used once, and lasts about an hour. |

The instructions the server sends ask the app to show the person the preview before importing.

### Designer drafts (Settings administrators)

On a drafts connection used by a Settings administrator (the Designer's own rule), on a
system with `jakh_designer`, four more tools go through the Designer's controlled API
(`addons/jakh_designer/README.md`). Nothing is ever published by an AI app:

| Tool | What it does |
|---|---|
| `list_designer_items` | The twelve forms the Form Designer can extend, plus each published custom screen's form (`custom_screen` true; Screen Builder, `addons/jakh_designer/README.md`), with each one's draft layout, version, whether it is published, the field types that can no longer change and the status steps a condition can use; the layout rules; your saved report definitions; the record types reports can use, custom screens among them (`custom_screen` true). |
| `describe_report_fields` | The fields a report on one record type can show, group or filter on, and the rules for a report definition. |
| `save_form_draft` | Saves a whole layout (extra tabs, sections and optional fields, dropdowns, links and amounts included, each optionally shown or required only when a condition holds; the original form stays) as the form's draft, version-checked so it never overwrites an administrator's newer change. The form people use does not change: no field or view exists until a Settings administrator previews and publishes it in Administration, Form Designer. |
| `save_report` | Saves a report definition private to the person (up to 12 columns, grouping, up to 8 filters, order) for one company and previews its first 20 records with the person's own rights. Exporting and printing stay in Administration, Report Builder. |

Other people, read-only connections and API keys do not see these tools. Automations are not
offered: enabling one acts on records, which is not a draft.

### Assigned form proposals

This development branch adds a customer setup workflow for WBS and Projects forms. The
implementor connects to the customer's ERP MCP address with a named account and allows
drafts. A Settings administrator opens **Administration → Form Draft Assignments** and
selects the implementor's exact AI connection, the form and an expiry. The account needs
read permission for that form. Each assignment covers a customer-wide form layout.

The implementor uses `list_form_assignments` to see the approved starting layout and
`submit_form_proposal` to send one complete proposed layout. The server validates its
structure and saves it for review. An identical retry returns the existing proposal.
The administrator compares the layouts and selects **Send to Form Designer** if approved.
The action refuses to replace a newer Designer draft. Publishing still requires a person
to open Form Designer and confirm the customer-wide change.

Expiry or disconnect removes the implementor's access to the assignment. An administrator
can review a proposal that was already submitted, or revoke its assignment to close it.
Assignments and review actions are recorded in Business Audit. Hosted acceptance with
two isolated customer deployments is pending.

## Audit

Business Audit records `mcp.connected`, `mcp.disconnected`, `mcp.<tool>` (client, model or
screen, record count, the preview's counts and error count, and `refused` when the tool
refused), `mcp.subscription` (each change of the reported state), `mcp.switched_on` /
`mcp.switched_off` and `mcp.drafts_switched_on` / `mcp.drafts_switched_off`. An AI import is
also recorded as `import.xlsx` with source `AI connection` and the app's name. No record
values are stored.

## Protocol and endpoints

MCP Streamable HTTP, stateless, JSON answers only (no event stream, no sessions; `GET`
answers 405). Protocol versions 2025-11-25, 2025-06-18 and 2025-03-26. OAuth 2.1 as the MCP
authorization specification asks:

| Address | Purpose |
|---|---|
| `POST /jakh/mcp` | The MCP endpoint. Without a valid token: 401 with `WWW-Authenticate: Bearer resource_metadata=…` |
| `GET /.well-known/oauth-protected-resource[/jakh/mcp]` | RFC 9728 resource metadata |
| `GET /.well-known/oauth-authorization-server` | RFC 8414 server metadata (issuer is the system's own address) |
| `POST /jakh/oauth/register` | RFC 7591 registration. Client IDs are signed with a per-database secret, not stored, so they survive the demo's nightly reset. Redirects: https, loopback http, or a reverse-domain private scheme |
| `GET/POST /jakh/oauth/authorize` | Consent after the normal JAKH sign-in; PKCE S256 required; `resource` must be this `/jakh/mcp`; scopes `jakh.read` and `jakh.drafts` |
| `POST /jakh/oauth/token` | Code (once, ten minutes) and refresh grants. Access tokens last one hour; refresh tokens 30 days and are replaced at every use |
| `POST /jakh/oauth/revoke` | RFC 7009 |
| `POST /jakh/subscription` | JAKH CRM's report (below) |

Only SHA-256 hashes of codes and tokens are stored, in `jakh.mcp.grant` (one row per
person and app). The gateway's external-API block (`/xmlrpc`, `/jsonrpc`, `/json/*`,
`/doc*`) does not cover these addresses; `tests/test_gateway_config.py` checks that.

## JAKH CRM contract: the subscription report

`POST https://<system>/jakh/subscription` with `Authorization: Bearer <key>`, the same
per-system key as `GET /jakh/usage` (`tenant.py usage-key`; only its SHA-256 is on the
ERP). JSON body of at most 2 KiB:

```json
{"status": "active", "valid_until": "2026-12-31"}
```

- `status`: `active` or `inactive`. `valid_until` (YYYY-MM-DD) is required when active and
  at most 400 days ahead: the last day AI connections may work without a newer report. Send
  the paid-through date plus any grace the agreement allows, so a CRM outage does not cut
  access early and an unpaid subscription closes on its own.
- Answer: `200 {"ok": true, "mcp": "open" | "closed", "valid_until": "YYYY-MM-DD" | null}`;
  `401 {"ok": false}` without the right key; `400 {"ok": false, "error": "invalid_json" |
  "invalid_request" | "invalid_valid_until" | "valid_until_required"}`.
- Send it with the daily usage round and whenever a subscription is activated, renewed,
  suspended or ended. The demo needs no report.

## Releasing

Ships with ERP r8 (`jakh-maintenance-20261024-r8`): `jakh_mcp` in `NEW_MODULES`, guarded at
`20.0.1.0.0`, and `jakh_branding` upgraded (the demo reset keeps AI connections and the
registration secret). Owner steps in `deploy/CURRENT-RELEASE.md`. On the demo the golden copy
is retaken right after the cut-over: the earlier copy predates `jakh_mcp`, and r8's guard
requires it. Customer systems get the addon with their own release; JAKH CRM then reports
their subscription (CRM side `a687eeb`). The browser page shipped with r10; drafts through the
Excel import ship with r11 (`jakh_mcp` upgraded: the new column `jakh_mcp_grant.access`, existing
connections `read`, the consent and Settings views), as do Designer drafts; the Studio rules for
form drafts (dropdowns, links, amounts, show/require conditions, status steps) ship with r12, and
custom screens' forms in `list_designer_items` with r13. Custom screens in `report_models` (report
drafts on them) are on `main`, not live yet.

## Not checked yet

- A real Claude, ChatGPT or Claude Code connection against a live system (the native tests
  play the clients' requests over HTTP). Live on demo.jakh.net since r8 (24 October 2026):
  discovery, registration, the token endpoint and the sign-in challenge answer through
  Cloudflare from outside (`deploy/CURRENT-RELEASE.md`).
- Whether Cloudflare's bot rules let every AI provider's servers through: checked only from
  a Mac, not from the providers' own servers.
- No request rate limit beyond the answer sizes above; add one at the gateway if needed.

## Shared implementation library (source candidate, 13 November 2026)

`list_import_screens` identifies the Data Centre/history actions and existing UI-only setup/specialist routes.
Module preview includes structured sheet/row/field corrections; successful authorised draft imports enter
the same private history as ordinary Excel imports. OAuth consent, company/record permissions, draft
confirmation and native approval/posting restrictions continue to apply. This does not establish a live
AI-provider connection or automate setup/specialist review. See the Data Centre handover.
