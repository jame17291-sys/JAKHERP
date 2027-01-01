# Getting started and daily work

[All chapters](README.md)

<a id="workspace"></a>
## Workspace, navigation and personal work

**What it is for.** Home lists the areas your designation can use. An area opens its sections; a record opens its own form. Documentation describes the available interface, while business records continue to follow company and project access.

### Steps

1. Choose the active company in your profile before entering transactions. Company selection also changes which records appear.
2. Open an area, then choose its section. Use the breadcrumb or Back to return without opening duplicate records.
3. Search a menu or document from the top search button. Ctrl+K then / starts menu search; po:, inv: and prj: narrow document search.
4. Filter a list before exporting it. Combine project, status and date; clear saved favourites when investigating missing records.
5. My Work contains approvals, activities and the report inbox. Employee learning and requests are in People & HR. A personal page can be empty while colleagues have records.
6. Use Sales & tenders for opportunities, quotations and estimating; Projects for delivery and timesheets; People & HR for employee services; Productivity for contacts, team discussions, calendar and personal tasks. A menu location never changes its access or approval rules.
7. Close an activity with Done and a short note on the outcome, or reschedule it. Activities, messages, notes and attachments are kept as history: only an administrator can delete them.

### Screens

<img src="../../../addons/jakh_core/static/documentation/home-en.webp" alt="The dashboard: what needs attention today and your own to-do list." width="900">

*The dashboard: what needs attention today and your own to-do list.*<br>Menu: **My work > Dashboard**. Shown for: Construction Director.

### Check this

- A missing menu may be outside the designation workspace even when a related model is readable. Ask the access administrator to review the designation, not to share another person’s login.
- A blank list is not proof of missing data: check company, project scope, dates, archived records, saved searches and personal ownership.
- In a marked demonstration database, the eye control opens an existing designation persona. Return to admin when finished; this control is not production user provisioning.
- A posted message or note cannot be edited or deleted: post a new note with the correction, and upload a corrected file as a new attachment. A file still waiting in the message box can be removed before posting.

### Words used

- Activity: a dated follow-up assigned to a person; completing it records feedback.
- Favourite: a saved search, not a copy of the records.
- Archived: removed from ordinary active lists, not deleted.
- Personal dashboard: a saved arrangement of allowed views; it does not grant new data access.

<a id="reference"></a>
## Reading any screen, tab, field or report

**What it is for.** Use the screen reference beside these articles for every menu available to your current designation. It reads the native interface definitions, including form tabs, sections, visible fields, selection values, buttons, list columns and search filters. It contains no business-record values.

### Steps

1. Search by screen title, menu path, topic or a documented field label. Choose Articles for explanation or Screens for exact interface reference.
2. Open a screen reference and inspect its purpose and linked workflow article first.
3. Read each form tab’s fields, including related line-item sections. Required/read-only status can be conditional on the record; the live form remains authoritative.
4. Review available buttons and workflow statuses. A listed button can still be hidden or blocked on your specific record until its prerequisites are met.
5. Inspect list columns and search filters, then use Open screen to enter the real application without changing its permissions.

### Screens

<img src="../../../addons/jakh_core/static/documentation/documentation-en.webp" alt="The documentation library inside the application." width="900">

*The documentation library inside the application.*<br>Menu: **My work > Documentation**. Shown for: Construction Director.

### Check this

- If the interface changes, reopen its reference to load the current definitions; a newly installed screen does not require copying a stale field list into a guide.
- Client dashboards, area pages and wizards can have a different interface from record forms; their workflow article and child-page links explain the available feature.
- If a view cannot be loaded, the reference reports the limitation rather than claiming its tabs were verified. Ask the responsible administrator to investigate.

### Words used

- Required means a value is needed when the form’s conditions apply.
- Read only means the field is calculated, server-assigned or protected in that state.
- Related field displays information from a linked record rather than a second independent value.
- A filter limits the visible result; it does not change or delete source records.

<a id="approvals"></a>
## Approvals, delegation and locked records

**What it is for.** Approval rules select a route by document, company, project and amount. When the price of a waiting requisition changes, the route is chosen again for the new amount; if that is another rule, approvals given before no longer count. Each step has eligible approvers, optional conditions and due dates. Submission and approval identities are preserved. A delegation lets a named stand-in decide, in My Approvals and between two dates, the steps waiting for someone who is away; it covers only documents routed through approval rules and grants no other permission.

### Steps

1. The authorized administrator configures a route with its document type, scope, amount band, sequence and eligible final step.
2. The originator completes the draft and submits it; My Approvals shows waiting steps the current person may decide.
3. Read the source document and evidence, then approve, reject or return using the available decision and a meaningful note.
4. Track the current step, deadline, earlier decisions and escalation rather than creating a second approval request manually.
5. For planned absence, open My Work → Delegations (or Delegate while away in My Approvals) and set who is away, who approves instead, and the first and last day. The stand-in gets a to-do at once and, while the delegation is active, a to-do for each step waiting for the away person; the history records each decision as on that person's behalf.
6. Check each delegation's status (Active now, Upcoming, Ended) and any warning: a stand-in without the document's own approval rights cannot give the final approval, does not see documents they may not open, and gets nothing from a company they are not in.
7. Respect project closeout, source immutability and accounting lock dates even after a route is approved.
8. Only an administrator deletes records. Cancel or archive a record you no longer need. While a document is still a draft you may remove its lines; once it is submitted, approved, posted or confirmed its lines stay and a correction is recorded instead.

### Screens

<img src="../../../addons/jakh_core/static/documentation/approvals-en.webp" alt="Everything that waits for your decision, in one list." width="900">

*Everything that waits for your decision, in one list.*<br>Menu: **My work > My approvals**. Shown for: Construction Director.

### Check this

- Self-approval or reusing one decider for separated steps can be rejected even when the user holds a broad group.
- A menu being visible is not proof that every button is allowed in the current state.
- If a step has no eligible independent approver, correct the route or assignments; do not disable separation to force the transaction.
- Delegation covers only documents routed through approval rules; time off, expenses, purchase order confirmation, posting and documents that keep their own route (such as payment certificates) are not delegated.
- Delegation is one hop: a stand-in's own stand-in never decides for the first person, the away person may still decide, and a stand-in never decides a document they submitted or raised.
- An uncharged timesheet line is its author’s draft time and can be removed; once the labour charge has charged it to project cost, record a correcting line instead.

### Words used

- Pending names the current decision, not a final approved transaction.
- Returned allows controlled revision; rejected records preserve their decision.
- Delegation is date-bounded substitution for approval steps only, not identity sharing or a grant of permissions.
- Active now, Upcoming and Ended describe a delegation's dates as of today; ended delegations stay findable under the Ended filter.
- Lock date limits financial posting/correction independently of business approval.
- Delete is for the administrator; cancel and archive keep the record and its history for everyone else.

<a id="communication"></a>
## Discuss, calendar, tasks and meeting records

**What it is for.** Use discussions for team communication, calendar for scheduled events, tasks for work ownership and activities for document follow-up. Meeting recording is a separately controlled consent and capture workflow; a calendar invitation is not recording consent.

### Steps

1. Choose the correct team/channel or record thread before sharing business context; membership and document permissions are different.
2. Create a calendar event with organizer, participants, dates/timezone and purpose; check recurrence before sending invitations.
3. Assign tasks and due dates, then record completion and supporting links rather than only sending a message.
4. For a document follow-up, schedule an activity for the responsible person and close it with the actual outcome.
5. Use recording only when the configured consent flow and approved capture mechanism are available; retain the actual consent records and stop when consent is withdrawn.

### Screens

<img src="../../../addons/jakh_core/static/documentation/calendar-en.webp" alt="Meetings and reminders of the week." width="900">

*Meetings and reminders of the week.*<br>Menu: **Productivity > Calendar > Calendar**. Shown for: Site Engineer.

### Check this

- Do not post confidential finance/HR data to a broader channel because a linked document is restricted.
- Call history and recording-consent screens show actual activity; empty histories are not missing master data.
- A failed capture permission request should be resolved by the user/device owner; it is not a reason to bypass browser security.

### Words used

- Participant visibility is not the same as document access.
- Recurring events create a series; inspect its edit scope.
- An activity is linked follow-up, while a task can be standalone work.
- Recording consent must correspond to the actual session and participants.
