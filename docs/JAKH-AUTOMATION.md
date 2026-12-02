# Studio: Automation Builder and Report Builder (R44, 18 November 2026)

Studio › Automation Builder and Studio › Report Builder (Settings administrators; addon `jakh_designer`
20.0.1.3.0). Owner request: "study the studio again, can it be improved? does it work correctly?" Benchmark:
NetSuite SuiteFlow. English and Arabic; every screen works right to left and at 390 px.

## Automation Builder

A rule belongs to one record type (the twelve supported business forms and the published custom screens) and
one company. It runs **as its owner, with the owner's own rights**, on that company's records and on records
every company shares (no company).

**When** (trigger) — a record is created; a record is saved (optionally only when one of up to eight chosen
fields changes); its status changes (optionally to a chosen status); it is approved or rejected (the document's
own approval or rejection completes, through JAKH approval routes); a date on it is due (optionally days before or
after the date; checked about every five minutes).

**Only if** (conditions) — all or any of up to eight comparisons on the record's own fields and on linked records
(project, client, vendor, the project's manager, …). Values are picked by type: choices from the field's list,
Yes/No, dates, numbers, linked records found by name, "within the next N days" and "at least N days ago".

**Then** (at most five actions):

| Action | What it does | Limits |
|---|---|---|
| Assign a to-do | To a person named on the record (e.g. project manager, salesperson, responsible), the people of a designation (up to five) or the owner; due in N days | Nobody named: goes to the owner, and the history says so |
| Post a note or notify followers | An internal note, or a message to the followers | Text only (escaped). On the demonstration database followers are never emailed |
| Send an email from a template | A reviewed template of the record type (sales quotation/confirmation; purchase RFQ, order, reminder) | Never on the demonstration database (its outgoing email is off): recorded as not sent |
| Set a field | A Form Designer field, or a reviewed native field (e.g. priority, buyer, salesperson, responsible, dates) | Never a status, approval, amount, currency, company or accounting field |
| Show a warning | A notification to the person saving | Create, save and status triggers only |
| Refuse the save with a message | A validation rule: the save is refused | Create, save and status triggers only; not on accounting |
| Create a task in its project | A task in the record's project (or in the project itself) for a person as above | |
| Submit it for approval | The record's own Submit, into its JAKH approval route | People still decide every step; not from an approval trigger |

Invoices and journal entries only take to-dos, notes and warnings. Rules never post, pay, approve, change
accounting or approval fields, run code or change security.

**Lifecycle** — *Draft* (being written; changeable) → *Testing* (runs only when the owner saves a record; a date
rule runs only when the owner presses Run now) → *Live* (runs for everyone; its five-minute schedule is active)
→ *Paused* (stopped, history kept, schedule stopped). A Live rule is paused before it is changed. **Dry run on one
record** (any stage) shows the trigger, each condition with ✓/✗, and what each action would do — and whether the
owner's rights allow it — without changing anything or notifying anyone.

**Failures pause the rule visibly**, with a translated reason: the owner is archived, lost Settings access or lost
the rule's company; a field, role or choice the rule uses was taken away; more than 1,000 records match; an action
was refused by permissions or the record's own controls.

**History** — every delivery is kept (immutable): on the record, an *Automation history* section (anyone who may
read the record sees what each rule did there), and per rule a *Run log* (record, event, outcome, what it did, who
started it, time) with its stage changes and runs from the audit trail.

**Limits** — 25 Live rules per administrator; a date rule's own population (its conditions and due dates) at most
1,000 records; when a date rule goes live, records already due are recorded as seen, unless "Also act on records
already due" is chosen (at most 50).

### How events are raised (and why not the engine's automated actions)

Record events come from ORM create/write hooks on record types that have a Testing or Live rule (a cached set,
refreshed when a rule changes stage), and from the approval engine's own approve/reject (`jakh.approval.mixin`).
Hooks never run while modules install or upgrade (`registry.ready`), a rule's own actions never start it again,
and actions start other rules at most one level deep. The engine's automated-actions module is not used: it is not
installed (installing it changes every user's menus, which the release compares exactly) and its actions can run
code.

### Compatibility (protected tables)

`jakh_designer_automation`, `…_receipt` and `jakh_designer_report` gain columns only (stage, failure reason,
delivery details, event, who started it, reason, report sharing). Rows saved before R44 are never rewritten: a
pre-R44 rule's stored definition (`created` / `changed` / `date`) is read as the equivalent R44 rule at run time,
and its stage is read from `enabled`. The upgrade step (`migrations/20.0.1.3.0/post-automation.py`) only switches
off the schedules (`ir_cron`) of rules that are not enabled.

## Report Builder

- **Columns people recognise**: the list offers what the record's own form and list show, with the screen's own
  labels (technical fields such as "Show Receive Button" are not offered; reports saved earlier keep working).
- **Linked columns and filters by name**: vendor, customer/client, project, buyer, salesperson, project manager,
  and for a project link also the project's manager and client. A linked record the reader may not open reads
  "Restricted" (never its name).
- **Totals** for number and amount columns, amounts per currency (never mixed), with subtotals per group.
- **Sort** by any stored column, ascending or descending. **Typed filter values**.
- **Preview before saving** (the definition as it is on screen). Exports and print need the saved definition.
- **Share with designations**: people of those designations find the report under Reports, *Shared with you*, and
  run it with their own access — each sees only the records and fields their rights allow; exports are audited
  under their name. Only administrators change reports.
- Excel keeps each currency's decimals (KWD, BHD, OMR: three); CSV writes status labels (not stored keys) and
  local times (not UTC); **HTML print and PDF are audited like CSV and Excel**.
- The **Saved report** and **Company** lists offer every company the person has, not only those selected in the
  company switcher; records shared by every company are included.

## Demonstration data

`scripts/demo_r44_automation.py` (KEY `jakh.sales_demo.r44_automation.v1`), in Sandstone Contracting LLC: the Live
rule "Plan the handover before a project ends" (N days before a project's end date, N the first of 30/60/90/180/365
that reaches one of his projects) gives the to-do "Plan the handover" to the project's manager (Omar Farouk,
`staff.project_manager`); saved reports "Purchase orders by vendor" (vendor, buyer, untaxed amount per currency,
shared with Procurement Officer and Purchasing Manager) and "Projects, clients and project managers" (shared with
Project Manager and Construction Director): each is shared with designations whose own rights read its records.

## Acceptance and tests

`deploy/release/r44_checks/automation.py`; native `addons/jakh_designer/tests/test_automation.py`,
`test_reporting.py` (and the earlier `test_designer.py`, `test_screens.py`); frontend
`tests/test_automation_frontend.mjs` and `tests/test_designer_frontend.mjs`.
